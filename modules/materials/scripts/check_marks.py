"""Verify narrow, contrasting marks on a visible surface. Compare to local clean surroundings."""
import argparse, json, hashlib
from pathlib import Path
import numpy as np
import probe_surface as probe
from audit_surface_uv import read

def measure(luma,visible,target,threshold,sign):
    if sign not in (-1,1) or not 0<threshold<255:raise ValueError('Specify dark -1 or bright +1 and absolute code threshold')
    x,y,w,h=target
    if not (0<=x<w<=visible.shape[1] and 0<=y<h<=visible.shape[0]):raise ValueError('Target outside context')
    box=np.zeros(visible.shape,bool)
    box[y:h,x:w]=True
    inside=visible & box
    outside=visible & ~box
    if outside.sum()<12 or not inside.any():raise ValueError('Missing visible surface for mark or surroundings')
    middle=float(np.median(luma[outside]))
    response=sign*(luma-middle)
    hits=(response>=threshold)&visible
    weights=np.where(hits,response,0)
    yy,xx=np.indices(visible.shape)
    return dict(clean=round(middle,3),peak=round(float(response[inside].max()),3),
        inside_px=int((hits&inside).sum()),outside_px=int((hits&outside).sum()),
        coverage=float(hits[inside].mean()),spill=float(hits[outside].mean()),
        visible=float(inside.sum()/box.sum()),center=[float(((v+.5)*weights).sum()/weights.sum()) for v in (xx,yy)] if weights.sum()>0 else None)

def audit(asset,art,plan):
    cfg=json.loads(Path(plan).read_text(encoding='utf-8-sig'))
    cam=cfg['camera']
    if cfg['frame']!='blender_z_up' or not cfg['marks']:raise ValueError('Expected a static camera and local targets')
    with probe.Image.open(art) as im:
        if list(im.size)!=cam['size']:raise ValueError('Camera and art sizes differ')
        ref=np.asarray(im.convert('RGB'))
    g,acc,pic,sha=read(Path(asset))
    scene=list(probe.geometry(g,acc,cam))
    output=[]
    for m in cfg['marks']:
        x,y,w,h=m['context']
        if not (0<=x<w<=cam['size'][0] and 0<=y<h<=cam['size'][1]):raise ValueError('Invalid context')
        target=np.asarray(m['box'])-[x,y,x,y]
        if len({idx for node,idx,*_ in scene if node==m['node']})!=1:raise ValueError('Name a single surface')
        owner,tri,weights=probe.first_hits(scene,m['context'])
        rgb=np.zeros(weights.shape);valid=np.zeros(owner.shape,bool)
        for k in np.unique(owner):
            if k<0 or scene[k][0]!=m['node']:continue
            sel=owner==k
            _,_,mat,attrs,idx,*_=scene[k]
            rgb[sel]=probe.color(g,acc,pic,mat,attrs,idx[tri[sel]],weights[sel])
            valid |= sel
        a,b=[measure(image@[.2126,.7152,.0722],valid,target,m['threshold'],m['sign']) for image in (ref[y:h,x:w],rgb)]
        d=float(np.linalg.norm(np.subtract(a['center'],b['center']))) if a['center'] and b['center'] else None
        lo,hi=m['coverage_ratio']
        if not (0<lo<=hi and 0<=m['max_spill']<1 and 0<m['min_visible']<=1 and m['max_shift_px']>=0):
            raise ValueError('Bad limits')
        ok=(a['inside_px']>0 and b['inside_px']>0 and b['visible']>=m['min_visible'] and
            d is not None and d<=m['max_shift_px'] and b['spill']<=m['max_spill']
            and lo*a['coverage']<=b['coverage']<=hi*a['coverage'])
        output.append(dict(id=m['id'],art=a,asset=b,shift_px=d,passed=bool(ok)))
    return dict(sha256=sha,art_sha256=hashlib.sha256(Path(art).read_bytes()).hexdigest(),
        plan_sha256=hashlib.sha256(Path(plan).read_bytes()).hexdigest(),marks=output,passed=all(x['passed'] for x in output))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('asset','art','plan','out'):parser.add_argument(arg,type=Path)
    a=parser.parse_args()
    if a.out.suffix!='.json' or a.out.resolve() in [p.resolve() for p in (a.art,a.plan,a.asset)]:parser.error('Choose a separate JSON')
    result=audit(a.asset,a.art,a.plan)
    a.out.write_text(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    raise SystemExit(0 if result['passed'] else 1)
