"""Assembly adapter. A disposable face attribute transports identity across join.
Only expressly authorized receivers use the source UV0 roughness as detail evidence.
"""
import numpy as np
from rough_detail import settings,apply,middle,hist

def plan_for(plan,receivers):
    if 'rough_detail' not in plan:return None
    data=plan['rough_detail']
    if not isinstance(data,dict) or data.keys()-{'span','strength','receivers'}:raise ValueError('Unknown rough_detail option')
    config=settings(data.get('span',.5),data.get('strength',1.))
    allow=data.get('receivers',[])
    if not isinstance(allow,list) or not allow:raise ValueError('Identify approved textured receiver(s)')
    auth={}
    for row in allow:
        if not isinstance(row,dict) or row.keys()!={'receiver','evidence'}:raise ValueError('Specify receiver and evidence')
        i=row['receiver']
        if type(i)!=int or not 1<=i<=len(receivers) or i in auth:raise ValueError('Invalid receiver index')
        match=receivers[i-1]
        if match['profile']=='protected' or not isinstance(row['evidence'],str) or not row['evidence'].strip():
            raise ValueError('Authorize only confirmed texture variation')
        auth[i]=row['evidence']
    return dict(**config,auth=auth,parts={})

def tag(q,config):
    if not config:return
    me=q.data
    if me.color_attributes.get('RoughPart'):raise ValueError('Reserved RoughPart attribute')
    ids=np.empty(len(me.polygons),'i')
    lengths=np.empty_like(ids)
    me.polygons.foreach_get('material_index',ids)
    me.polygons.foreach_get('loop_total',lengths)
    mi=np.repeat(ids,lengths)
    codes=np.zeros((len(mi),4),'f');codes[:,2:]=1.
    for slot in np.unique(mi):
        i=len(config['parts'])+1
        if i>65535:raise ValueError('Split the assembly into atlases')
        config['parts'][i]=q.material_slots[slot].material.name
        codes[mi==slot,:2]=[(i&255)/255,(i>>8)/255]
    attr=me.color_attributes.new(name='RoughPart',type='FLOAT_COLOR',domain='CORNER')
    attr.data.foreach_set('color',codes.ravel())

def spread(values,covered,valid,limit=4):
    mask=covered.copy()
    for _ in range(limit):
        prev=mask.copy()
        for a,b in ((1,0),(-1,0),(0,1),(0,-1),(1,-1),(-1,1),(1,1),(-1,-1)):
            src=(slice(max(a,0),a if a<0 else None),slice(max(b,0),b if b<0 else None))
            dst=(slice(max(-a,0),-a if a>0 else None),slice(max(-b,0),-b if b>0 else None))
            take=prev[src]&valid[dst]&~mask[dst]
            values[dst][take]=values[src][take]
            mask[dst][take]=True
    return values

def finish(orm,valid,ctrl,planes,rows,spec):
    from collections import defaultdict
    source=planes['base'][:,:,1]
    raw=planes['micro']
    ids=raw[:,:,0].astype('i4')+256*raw[:,:,1].astype('i4')
    covered=valid&(raw[:,:,2]>240)
    ids[~covered]=0
    if not covered.any() or not ids[covered].min() or ids.max()>len(spec['parts']):raise ValueError('Bad part registration')
    guide=planes['receiver'][:,:,0]
    field=planes['fields']
    control=np.stack([orm[:,:,1],ctrl[:,:,1],np.zeros_like(ids,'u1')],2)
    routing=np.zeros_like(control)
    names=sorted(set(spec['parts'].values()))
    lookup=np.zeros(len(spec['parts'])+1,'i')
    for i,k in spec['parts'].items():lookup[i]=names.index(k)+1
    materials=lookup[ids]
    stats={}
    for j,name in enumerate(names,1):
        m=materials==j
        if not m.any():raise ValueError('Insufficient atlas registration for '+name)
        n=ids[m]
        z=np.zeros_like(n,'u1')
        signal=np.zeros_like(n,'f')
        profiles={}
        colors=guide[m]
        original=source[m]
        support=field[m]
        for number in np.unique(n):
            region=n==number
            codes=np.unique(colors[region])
            if codes.size!=1:raise ValueError('Ambiguous finish; separate by slot')
            key=int(codes[0]);profile='protected'
            if key in spec['auth']:
                profile=rows[key-1]['profile']
                initial=original[region]
                med=sum(middle(hist(initial)))*.5
                # Preserve the direction of authored surface variation. Uniform UV0
                # material constants and AO-only differences create no detail.
                val=initial.astype('f')-med
                turn=support[region,1]<124
                fixed=support[region,0]>131
                fold=planes['receiver'][:,:,1][m][region]>23
                z[region]=np.where(turn,3,np.where(fixed,2,np.where(fold,4,1)))
                signal[region]=np.where(turn,np.minimum(val,0.),val).clip(-44,44)/44.
            profiles[int(number)]=profile
        result=apply(ctrl[:,:,1][m],orm[:,:,1][m],n,z,profiles,signal=signal,
                     span=spec['span'],strength=spec['strength'])
        routing[m]=result.routing
        control[m]=result.control
        stats[name]=result.stats
    # Extend just the addend across guard texels, not the visibility, raw coating
    # or the painted material boundary. Never sample across a wrapping atlas.
    delta=np.zeros_like(ids,'i2')
    delta[covered]=control[:,:,1][covered].astype('i2')-ctrl[:,:,1][covered]
    spread(delta,covered,valid)
    spread(control[:,:,2],covered,valid)
    orig=ctrl[:,:,1].astype('i2')
    final=orm[:,:,1].astype('i2')
    delta=np.clip(delta,-np.minimum(orig,final),255-np.maximum(orig,final))
    control[:,:,1]=orig+delta
    orm[:,:,1]=final+delta
    return control,routing,dict(**spec,materials=stats,schema='rough-detail-v1')
