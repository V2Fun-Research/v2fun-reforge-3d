"""Texture-space diagnostic for arbitrary static props, assemblies and cloth.
All world measurements refer to the actual GLB, with explicit viewer normalization."""
import math
from flow import need

def pos(x):
    return type(x) in (int,float) and math.isfinite(x) and x>0

def view_mm(view):
    """Height at the inspection plane in authored mm. Accept either a direct
    measurement OR the viewer camera, never a stack of ambiguous scale factors."""
    from math import tan,radians,dist
    need(type(view) is dict and type(view.get('height_px')) is int and view['height_px']>0 and
         pos(view.get('texels_per_pixel')) and view['texels_per_pixel']>=1.,
         'Set output pixels and a minimum of one texel per output pixel')
    if 'camera' not in view:
        need(pos(view.get('height_mm')) and 'model_to_viewer' not in view,'Supply height_mm in model space or a camera with its transform')
        return view['height_mm']
    import numpy as np
    c=view['camera']
    need(isinstance(c,dict) and 'height_mm' not in view and 'model_to_viewer' not in view,'Set one camera and its transform only')
    t=c.get('model_to_viewer')
    need(type(t) is list and len(t)==16 and all(type(v) in (int,float) and math.isfinite(v) for v in t),
         'Include a column-major 4x4 transform. Use identity for an unscaled GLB.')
    m=np.asarray(t,float).reshape(4,4).T
    need(np.allclose(m[3],[0,0,0,1],rtol=0,atol=1.e-7),'Expected an affine gallery transform')
    sv=np.linalg.svd(m[:3,:3],compute_uv=False)
    need(sv[-1]>1.e-9,'Singular model transform')
    # Worst direction remains conservative for a non-uniform positive scale or reflection.
    if c.get('projection')=='perspective':
        for k in ('eye','target'):
            v=c.get(k)
            need(type(v) is list and len(v)==3 and all(type(x) in (int,float) and math.isfinite(x) for x in v),'Missing finite camera vectors')
        f=c.get('fov_y_deg')
        need(pos(f) and f<180.,'Use effective vertical FOV after zoom and aspect adjustment')
        height=2.*dist(c['eye'],c['target'])*tan(radians(f)*.5)
    else:
        need(c.get('projection')=='orthographic' and pos(c.get('height_m')),'Invalid orthographic camera')
        height=c['height_m']
    v=1000.*height/float(sv[0])
    need(pos(v),'Invalid camera or target depth')
    return v

def target(d):
    physical=d['minimum_px']/d['feature_mm']
    if 'view' not in d:return physical
    v=d['view']
    return max(physical,v['height_px']*v['texels_per_pixel']/view_mm(v))

def action(d,p10,short,wh):
    goal=target(d)
    ok=pos(short) and short>=goal
    if not pos(short):
        return dict(cause='collapsed-uv',required=goal,size=None)
    if ok:return dict(cause='capacity-ok',required=goal,size=list(wh))
    cause='directional-stretch' if p10>=goal else (
        'feature-density' if p10*d['feature_mm']<d['minimum_px'] else 'display-density')
    # Exact unsnapped minimum plus 8% reserve on the changed slot. Never automatically
    # enlarge flat slots. A renderer memory ceiling still needs an explicit check.
    size=[int(math.ceil(v*goal/short*1.08/128))*128 for v in wh]
    return dict(cause=cause,required=goal,size=size)

def diagnose(plan,sampling,viewer=None):
    """Produce a repair queue from the measured weakest axes. Never guess content
    blur from pixel dimensions. Visible source and decoded-map checks are separate."""
    need(isinstance(sampling.get('asset_sha256'),str),'Unbound sampling results')
    if viewer is not None:
        need(isinstance(viewer,dict) and viewer.get('asset_sha256')==sampling['asset_sha256'],'Wrong viewer/model binding')
        need(pos(viewer.get('max_texture_size')) and pos(viewer.get('framebuffer_height')),'Missing device or draw-buffer dimensions')
    rows=[];targets={};review=[];blocked=[];display=[]
    for d in plan['detail_regions']:
        if 'view' not in d:continue
        v=d['view']
        for part in d['parts']:
            res=sampling['parts'].get(part)
            need(res and res.get('channels'),'Missing per-material channel measurements for '+part)
            for m in res['channels']:
                wh=m['size']
                issue=action(d,m['p10'],m['p10_short'],wh)
                slot=m['slot'];channel=m['channel']
                key=(slot,channel)
                todo=issue['cause']
                if not issue['size']:blocked.append(part)
                elif todo!='capacity-ok':
                    prior=targets.get(key,wh)
                    targets[key]=[max(p,q) for p,q in zip(prior,issue['size'])]
                if viewer is not None:
                    if max(wh)>viewer['max_texture_size']:display.append([part,channel,'texture-limit'])
                    if viewer['framebuffer_height']<v['height_px']:display.append([part,channel,'drawing-buffer'])
                rows.append(dict(part=part,channel=channel,slot=slot,physical_height_mm=view_mm(v),
                    measured=m['p10_short'],size=wh,target=issue['required'],cause=todo))
                if todo=='capacity-ok':review.append(part)
    queue=[dict(slot=s,channel=k,proposed_size=v) for (s,k),v in sorted(targets.items())]
    return dict(asset_sha256=sampling['asset_sha256'],checks=rows,rebake=queue,
                blocked=sorted(set(blocked)),display=display,inspect_signal=sorted(set(review)),
                viewer_checked=viewer is not None,
                note='Proposals assume frozen UVs. Check source detail and memory before resizing. Capacity alone cannot certify fidelity.')


def source_limits(plan,choices,usage,applied):
    # Attribute each CC0 layer using real receiving parts. The region name alone
    # is insufficient: an assembly can contain many different surfaces.
    lookup={it['id']:it for it in usage.get('assets',[])}
    by_part={part:d for d in plan['detail_regions'] for part in d['parts']}
    out=[];sampled=set()
    for key,e in applied.get('regions',{}).items():
        preset=choices.get('regions',{}).get(key,{})
        if preset.get('kind')!='cc0':continue
        item=lookup.get(preset.get('choice'))
        if not item or e.get('id')!=preset.get('choice'):continue
        mm=e.get('period_mm')
        if not pos(mm) or mm!=preset.get('period_mm'):continue
        for row in e.get('samples',[]):
            member=row.get('object')
            if member not in by_part or not pos(row.get('texels')):continue
            d=by_part[member]
            sampled.add(member)
            for name,v in item.get('channels',{}).items():
                if name not in ('Color','Roughness','NormalGL','Metalness','Metallic'):continue
                shape=v.get('pixels',[])
                if len(shape)!=2 or not all(pos(x) for x in shape):continue
                native=min(shape)/mm
                status='source-sufficient'
                if native*d['feature_mm']<d['minimum_px']:status='source-too-small-for-feature'
                elif native<target(d):status='source-below-display-density'
                out.append(dict(part=member,layer=key,id=e['id'],channel=name,period_mm=mm,
                    native_texels_per_mm=native,goal=target(d),action=status))
    return dict(verified_layers=out,unattributed=sorted(set(by_part)-sampled),
        note='Only registered tiled CC0 contributions with part receipts. Verify procedural detail, anisotropic projections and unrecorded layers separately.')
