"""Read-only planning before a full bake. Uses linear UVs and transformed triangles.
Usable inside Blender with NumPy, no image libraries. Delivery still needs detail_budget.
"""
from collections import defaultdict
import numpy as np
from flow import need
from detail_budget import stats,validate
from texture_sampling import action

CHANNELS=('base','rough-metal','normal')

def _shape(size):
    if type(size) is int:size=[size,size]
    need(isinstance(size,(list,tuple)) and len(size)==2 and
         all(type(v) is int and v>0 for v in size),'Use positive integer map dimensions')
    return list(size)

def _measure(points_m,channels):
    p=np.asarray(points_m,dtype=np.float64)*1000
    need(p.ndim==3 and p.shape[1:]==(3,3) and len(p)>0 and np.isfinite(p).all(),'Expected finite N x 3 x 3 triangles in metres')
    a,b=(p[:,1:]-p[:,:1]).transpose(1,0,2)
    x=np.linalg.norm(a,axis=1)
    area2=np.linalg.norm(np.cross(a,b),axis=1)
    need((area2>0).all() and (x>0).all(),'Remove zero-area triangles before UV planning')
    y=(a*b).sum(axis=1)/x
    z=area2/x
    need(set(channels)==set(CHANNELS),'Cover base, rough-metal and normal for every receiver')
    for key in CHANNELS:
        uv,size=channels[key]
        size=_shape(size)
        uv=np.asarray(uv,dtype=np.float64)
        need(uv.shape==(len(p),3,2) and np.isfinite(uv).all(),'Expected N x 3 x 2 UV corners for '+key)
        u,v=((uv[:,1:]-uv[:,:1])*size).transpose(1,0,2)
        first=u/x[:,None]
        second=(v-first*y[:,None])/z[:,None]
        # Derive both principal lengths by SVD. Measuring absolute area alone
        # hides a narrow strip, particularly beside broad isotropic panels.
        tiny=np.linalg.svd(np.stack((first,second),axis=1),compute_uv=False)[:,1]
        footprint=np.abs(u[:,0]*v[:,1]-u[:,1]*v[:,0])*.5
        val=stats(area2*.5,footprint,tiny)
        val['collapsed']=int(np.count_nonzero((footprint==0)|(tiny<=1e-10)))
        yield key,size,val

def estimate(plan,receivers):
    """Receivers yield (part, slot, xyz_m, {channel: (uv, [width,height])}).
    Give each registered part/slot pair exactly once, with all its triangles.
    Use a planned slot name that identifies a single set of maps.
    """
    requested=validate(plan)
    specs={p:d for d in plan['detail_regions'] for p in d['parts']}
    seen=set();sizes={};queue={};rows=[];blocked=[];names=set()
    for part,slot,p,channels in receivers:
        if part not in requested:continue
        need(isinstance(slot,str) and slot.strip() and (part,slot) not in seen,'Missing slot or duplicate part/slot. Merge triangle batches')
        seen.add((part,slot));names.add(part)
        for key,size,val in _measure(p,channels):
            pair=(slot,key)
            need(sizes.setdefault(pair,size)==size,'A shared channel has conflicting resolutions')
            issue=action(specs[part],val['p10'],val['p10_short'],size)
            if val['collapsed']:
                issue.update(cause='collapsed-uv',size=None)
            rows.append(dict(part=part,slot=slot,channel=key,size=size,**val,
                             target=issue['required'],cause=issue['cause']))
            if not issue['size']:
                blocked.append([part,slot,key])
            elif issue['cause']!='capacity-ok':
                queue[pair]=[max(i,j) for i,j in zip(queue.get(pair,size),issue['size'])]
    need(names==requested,'Omitted close-up parts: '+', '.join(sorted(requested-names)))
    # A collapsed UV requires a new chart. Enlarging the very same texture is
    # ineffective until the UVs are repaired and this calculation is repeated.
    holds={(slot,key) for _,slot,key in blocked}
    changes=[dict(slot=s,channel=k,proposed_size=v) for (s,k),v in sorted(queue.items()) if (s,k) not in holds]
    return dict(kind='prebake-estimate',checks=rows,blocked=blocked,rebake=changes,ready=not (changes or blocked))

def shared_atlas(plan,scene,sizes):
    """Adapter for the packed scene_data arrays. World position is already in metres.
    Use estimate directly when channels differ in UV or resolution.
    """
    required=validate(plan)
    def slots():
        for index,item in enumerate(scene.parts):
            name=item.obj.name
            if name not in required:continue
            owner=scene.owner==index
            for m in np.unique(scene.tm[owner]):
                need(0<=m<len(scene.mats),'Unassigned material in '+name)
                slot=scene.mats[m].name
                need(slot in sizes,'No map size planned for '+slot)
                tris=scene.tri[owner&(scene.tm==m)]
                uv=scene.atlas[tris]
                yield name,slot,scene.p[scene.vi[tris]],{k:(uv,sizes[slot]) for k in CHANNELS}
    return estimate(plan,slots())
