"""Compare two signed, identically registered per-slot bakes when only contact_lift changes.
Never uses a render's brightness for roughness. The whole atlas, including borders,
is measured. Use controlled close-up renders alongside these numeric checks.
"""
from pathlib import Path
import argparse, json, math
import numpy as np
from PIL import Image
from contextlib import ExitStack
from audit_ao_layer import digest, embedded, confined

def read(file):
    return json.loads(file.read_text('utf-8-sig'))

def registered(root):
    path=confined(root,'evidence/ao-response.json')
    cfg=read(path)
    asset=confined(root,'exports/asset.glb')
    manifest=read(confined(root,'evidence/ao-isolation.json'))
    if not manifest.get('ok') or manifest.get('manifest_sha256')!=digest(path):
        raise ValueError('Missing or stale isolation check')
    if digest(asset)!=manifest['asset_sha256'] or cfg['asset_sha256']!=manifest['asset_sha256']:
        raise ValueError('Unbound model')
    signatures=embedded(asset)
    if set(signatures)!=set(cfg['controls']):raise ValueError('Receiver coverage mismatch')
    slots={}
    for k,item in cfg['controls'].items():
        ctrl=confined(root,item['control'])
        tex=confined(root/'Textures',item['orm'])
        if digest(tex)!=signatures[k] or digest(ctrl)!=item['sha256']:raise ValueError('Ungrounded control '+k)
        files=[tex,ctrl]
        if cfg.get('rough_detail'):
            d=confined(root,item['detail'])
            if digest(d)!=item['detail_sha256'] or not manifest['materials'][k]['rough_detail']['ok']:raise ValueError('Stale layer evidence')
            files.append(d)
        slots[k]=tuple(files)
    return cfg,slots

def summary(hist):
    n=int(hist.sum())
    if n==0:return dict(n=0,p50=None,p90=None,p99=None,peak=None)
    def q(p):
        code=np.searchsorted(np.cumsum(hist),n*p)
        return round(int(code)/255,5)
    return dict(n=n,p50=q(.5),p90=q(.9),p99=q(.99),peak=q(1.))

def inspect_maps(older,newer,limit):
    stats={k:0 for k in ('pixels','rounding_edge','outside','weakened','changed_motion','other_channels','changed_base','too_strong','white','exceeds_white')}
    hist={k:np.zeros(256,np.int64) for k in ('old_support','new_support','gain','dark_gain','middle_gain','light_gain')}
    with ExitStack() as stack:
        op=lambda f:stack.enter_context(Image.open(f))
        old,oc,new,nc=map(op,older[:2]+newer[:2])
        od=op(older[2]) if len(older)>2 else None
        nd=op(newer[2]) if len(newer)>2 else None
        if any(x.size!=old.size or x.mode!='RGB' for x in (old,oc,new,nc)):
            raise ValueError('Mismatched atlas')
        w,h=old.size
        for y in range(0,h,192):
            b=(0,y,w,min(h,y+192))
            last,lc,now,control=[np.asarray(f.crop(b)) for f in (old,oc,new,nc)]
            g0=control[:,:,1];g=now[:,:,1];before=last[:,:,1]
            if od is not None:before=np.asarray(od.crop(b))[:,:,0]
            if nd is not None:g=np.asarray(nd.crop(b))[:,:,0]
            a=now[:,:,0]
            delta=g.astype('i2')-before
            pos=delta>0
            stats['pixels']+=g.size
            stats['changed_base']+=int(np.count_nonzero(np.any(lc[:,:,:2]!=control[:,:,:2],2)))
            stats['other_channels']+=int(np.count_nonzero(np.any(last[:,:,::2]!=now[:,:,::2],2)))
            stats['outside']+=int(np.count_nonzero(((lc[:,:,2]==0)|(control[:,:,2]==0))&(delta!=0)))
            stats['white']+=int(np.count_nonzero((a==255)&(delta!=0)))
            stats['weakened']+=int(np.count_nonzero(delta<0))
            stats['changed_motion']+=int(np.count_nonzero((before<g0)&(delta!=0)))
            # Two independent round-to-nearest-even samples each have <=1/2
            # code error. 74.5 -> 74 and 125.5 -> 126 despite an exact 51-code difference.
            # Report (rather than hide) that single-code quantization edge.
            stats['rounding_edge']+=int(np.count_nonzero(delta==limit+1))
            stats['too_strong']+=int(np.count_nonzero(delta>limit+1))
            stats['exceeds_white']+=int(np.count_nonzero((g==255)&(before!=255)))
            for key,values in [('old_support',(before.astype('i2')-g0)[lc[:,:,2]>0]),
                               ('new_support',(g.astype('i2')-g0)[control[:,:,2]>0]),
                               ('gain',delta[pos]),('dark_gain',delta[pos&(a<85)]),
                               ('middle_gain',delta[pos&(a>=85)&(a<170)]),('light_gain',delta[pos&(a>=170)])]:
                hist[key]+=np.bincount(np.abs(values),minlength=256)
    return stats,hist

def compare(older,newer):
    a,left=registered(older)
    b,right=registered(newer)
    if set(left)!=set(right) or any(a.get(f)!=b.get(f) for f in ('guidance','amount','strength','material_choice_sha256')):
        raise ValueError('Only change contact_lift. Keep masks, AO, strength and art evidence fixed')
    extra=b['contact_lift']-a.get('contact_lift',0.)
    if not 0<extra<=.35:raise ValueError('Expected a positive lift increase')
    unchanged={}
    for suffix in ('Color','Normal'):
        def checks(r):return {f.name:digest(f) for f in (r/'Textures').glob('*_'+suffix+'.png')}
        old=checks(older)
        unchanged[suffix]=bool(old) and old==checks(newer)
    rows={}
    total={}
    counts={}
    for name,files in left.items():
        stats,hist=inspect_maps(files,right[name],math.floor(255*extra*b['strength']+1e-7))
        for k,v in stats.items():total[k]=total.get(k,0)+v
        for k,h in hist.items():counts[k]=counts.get(k,0)+h
        rows[name]=dict(stats=stats,**{k:summary(h) for k,h in hist.items()})
    ok=all(unchanged.values()) and not any(v for k,v in total.items() if k not in ('pixels','rounding_edge'))
    return dict(ok=ok,previous=a['asset_sha256'],current=b['asset_sha256'],contact_lift_change=round(extra,6),
                unchanged=unchanged,totals=total,distribution={k:summary(h) for k,h in counts.items()},materials=rows)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('previous',type=Path)
    ap.add_argument('current',type=Path)
    ap.add_argument('output',type=Path)
    args=ap.parse_args()
    report=compare(args.previous,args.current)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    print(report['ok'],report['totals'],report['distribution'])
    if not report['ok']:raise SystemExit(1)
