"""Per-texel inter-part surface response. Static evaluated metre-space, packed UV for storage.
Blender 4.3+ with NumPy. Pair classes and history are supplied by the caller, not inferred physics.
"""
import math
import numpy as np
from surface_bake import smooth,noise,unit,dot

def build(objects,uv_name='AssemblyAO'):
    from mathutils.bvhtree import BVHTree
    cache={}
    for ob in objects:
        if ob.type!='MESH' or ob.data.shape_keys or ob.modifiers:
            raise ValueError('Freeze modifiers and pose on a copy: '+ob.name)
        m=ob.data;mx=ob.matrix_world;mt=mx.to_3x3().inverted().transposed()
        if mt.determinant()<=0:raise ValueError('Apply negative scale first')
        pts=np.array([mx@v.co for v in m.vertices],'f')
        m.calc_loop_triangles()
        idx=np.array([t.loops[:] for t in m.loop_triangles],'i')
        records=np.array([[*pts[l.vertex_index],*(mt@m.corner_normals[l.index].vector).normalized(),*m.uv_layers[uv_name].data[l.index].uv] for l in m.loops],'f')
        tri=records[idx]
        if not np.all(np.isfinite(tri)) or np.min(tri[:,:,6:])<-.00001 or np.max(tri[:,:,6:])>1.00001:
            raise ValueError('Use a unique finite atlas in [0,1] for contact sampling')
        bvh=BVHTree.FromPolygons(pts,[t.vertices[:] for t in m.loop_triangles],all_triangles=True)
        cache[ob.name]=(pts.min(0),pts.max(0),bvh,tri)
    return cache

def sample(tris,size):
    xs=[];ys=[];rows=[];degenerate=0;subpixel=0
    for tri in tris:
        uv=tri[:,6:].astype(float)*size-.5
        a,b,c=uv
        u,v=b-a,c-a
        det=u[0]*v[1]-u[1]*v[0]
        if abs(det)<1.e-9:degenerate+=1;continue
        left,bot=np.maximum(np.ceil(uv.min(0)).astype(int),0);right,top=np.minimum(np.floor(uv.max(0)).astype(int),size-1)
        if right<left or top<bot:subpixel+=1;continue
        x=np.arange(left,right+1)[None,:]-a[0];y=np.arange(bot,top+1)[:,None]-a[1]
        s=(x*v[1]-y*v[0])/det;t=(y*u[0]-x*u[1])/det
        j,i=np.where((s>=-1.e-7)&(t>=-1.e-7)&(s+t<=1.0000001))
        if not len(j):subpixel+=1;continue
        s=s[j,i].astype('f');t=t[j,i].astype('f')
        xs.append(i+left);ys.append(j+bot)
        rows.append(tri[0,:6]+s[:,None]*(tri[1,:6]-tri[0,:6])+t[:,None]*(tri[2,:6]-tri[0,:6]))
    if not xs:return np.array([],int),np.array([],int),np.empty((0,6),'f'),degenerate,subpixel
    return np.concatenate(ys),np.concatenate(xs),np.concatenate(rows),degenerate,subpixel

def profile(d,cos_a,cos_b,facing,up,mode,width,scatter,local):
    """Facing, shoulder, seam and swept band. Inputs in consistent linear units.
    The values are artist settings for roughness, not an estimated pressure in pascals.
    """
    if mode not in ('fixed','pressed','sliding','gap','sheltered'):raise ValueError('Unknown pair type')
    if width<=0:raise ValueError('Need positive distance')
    r=d/width
    front=smooth((cos_a+.32)/.46)*smooth((cos_b+.33)/.47)
    front=np.where(d<1.e-6,1.,front)
    opposed=smooth((-facing-.36)/.6)
    seat=smooth(1.-r/.22)*opposed
    # The tight footprint may smooth while the exposed lip of the very same joint traps fines.
    lip=smooth(1.-r)*(.32+.68*smooth(r/.17))*(1.-.68*seat)
    ledge=.84+.24*np.maximum(up,0.)+.12*opposed
    dry=lip*ledge*scatter
    if mode=='sheltered':positive,negative=.07*dry*opposed,0.*r
    if mode=='gap':positive,negative=.18*dry,0.*r
    if mode=='fixed':positive,negative=.232*dry,.047*seat
    if mode=='pressed':positive,negative=.244*dry,.172*seat+.089*smooth(1.-r/.19)
    if mode=='sliding':positive,negative=.109*dry*smooth((r-.25)/.39),.191*smooth(1.-r/.72)*local
    return front*positive,front*negative

def nearest(tree,points,reach):
    finder=tree.find_nearest
    values=[]
    for p in points.tolist():
        q,n,idx,d=finder(p,reach)
        values.append((*q,*n,d) if q is not None else (0,0,0,0,0,0,reach+1))
    return np.array(values,'f')

def support(cache,a,b,tolerance):
    """Use actual overlap or near surface evidence. A negative test is conservative."""
    la,ha,ta,pa=cache[a];lb,hb,tb,pb=cache[b]
    if np.any((la>hb+tolerance)|(lb>ha+tolerance)):return False
    if ta.overlap(tb):return True
    for tris,tree in ((pa,tb),(pb,ta)):
        for p in np.unique(tris[:,:,:3].reshape(-1,3),axis=0).tolist():
            if tree.find_nearest(p,tolerance)[0] is not None:return True
    return False

def solve(cache,size,pair_rule,seed=153,scale=1.,tolerance=.0005):
    """pair_rule(A,B) -> (mode, physical reach, source-side gain) or None. Inspect both directions."""
    values=np.zeros((size,size,2),'f');mask=np.zeros((size,size),bool)
    if tolerance<=0 or scale<=0:raise ValueError("Invalid metric scale or tolerance")
    log={};pairs=[];checked={};uncertain=[]
    for a,(lo,hi,tree,tris) in cache.items():
        y,x,rec,zero,tiny=sample(tris,size)
        rec_log=log[a]=dict(samples=len(y),degenerate=zero,subpixel=tiny,effective=0)
        if not len(y):continue
        if mask[y,x].any():raise ValueError('Cross-object overlap in response atlas: '+a)
        mask[y,x]=True
        pos=rec[:,:3];normal=unit(rec[:,3:])
        candidates=[]
        for b,(blo,bhi,other,_) in cache.items():
            if b==a:continue
            rule=pair_rule(a,b)
            if not rule:continue
            mode,reach,gain=rule
            if not (math.isfinite(reach) and reach>0 and 0<=gain<=2):raise ValueError('Check contact plan')
            if np.any((blo>hi+reach)|(bhi<lo-reach)):continue
            if mode in ('pressed','fixed','sliding'):
                pair=tuple(sorted((a,b)))
                if pair not in checked:checked[pair]=support(cache,a,b,tolerance)
                if not checked[pair]:
                    uncertain.append((a,b,mode))
                    continue  # Air gap is not mechanical contact. Author a gap rule if justified.
            candidates.append((b,blo,bhi,other,mode,reach,gain))
        if not candidates:continue
        dry=np.zeros(len(y),'f');rub=dry.copy()
        cloud=noise(pos,.018*scale,seed);dust=noise(pos,.0035*scale,seed+1)
        scatter=np.clip(1.+.17*cloud+.14*dust,.52,1.42)
        local=np.clip(1.+.115*cloud-.108*dust,.57,1.34)
        for b,l,h,other,mode,reach,gain in candidates:
            pick=np.where(np.all((pos>=l-reach)&(pos<=h+reach),axis=1))[0]
            if not len(pick):continue
            for batch in np.array_split(pick,(len(pick)+89999)//90000):
                q=nearest(other,pos[batch],reach)
                ok=q[:,6]<reach
                ids=batch[ok]
                if not len(ids):continue
                q=q[ok];direction=unit(q[:,:3]-pos[ids]);n=normal[ids]
                plus,minus=profile(q[:,6],dot(n,direction),-dot(q[:,3:6],direction),dot(n,q[:,3:6]),n[:,2],mode,reach,scatter[ids],local[ids])
                dry[ids]=np.maximum(dry[ids],gain*plus)
                rub[ids]=np.maximum(rub[ids],gain*minus)
                k=int(((plus+minus)*gain>.01).sum())
                if k:pairs.append((a,b,mode,k))
        # Saturate repeated neighbours, never add a full increment per bolt.
        values[y,x,0]=dry;values[y,x,1]=rub
        rec_log['effective']=int((abs(dry-rub)>.01).sum())
    return values,mask,dict(objects=log,samples_by_pair=pairs,unconfirmed=uncertain,tolerance=tolerance)

def apply_contact(orm,values,valid,prior=None,padding=3):
    """Top-down RGB8 arrays. Pass a signed prior to avoid double coating older seam fields.
    The output keeps red AO, blue metal and alpha exactly unchanged.
    """
    from surface_bake import pad
    if (orm.dtype!=np.uint8 or orm.ndim!=3 or orm.shape[2] not in (3,4)
        or orm.shape[:2]!=valid.shape or valid.dtype!=bool or values.shape!=valid.shape+(2,)):
        raise ValueError('Use aligned RGB8/valid/paired fields')
    if not np.isfinite(values).all() or np.min(values)<0 or padding<0:raise ValueError('Invalid response')
    dry,rub=values.transpose(2,0,1)
    delta=dry-rub
    if prior is not None:
        if prior.shape!=valid.shape or not np.isfinite(prior).all():raise ValueError('Check old field')
        delta-=np.sign(delta)*np.minimum(np.abs(delta),np.maximum(0,prior*np.sign(delta)))
    old=orm[:,:,1].astype('f')/255.
    room=np.maximum(0.,np.where(delta>=0,.969-old,old-.065))
    bounded=room*(-np.expm1(-np.abs(delta)/np.maximum(.0001,room)))*np.sign(delta)
    bounded[~valid]=0
    if padding:pad(bounded,valid,padding)
    out=orm.copy()
    out[:,:,1]=np.rint((old+bounded)*255).clip(0,255).astype('uint8')
    return out

def from_plan(objs,plan,size,out):
    """Opt-in extra block for assembly_ao.prepare. Require evidence and explicitly named participants."""
    import json
    from assembly_check import classify
    spec=plan['spatial_contacts']
    groups,_=classify(objs,plan)
    lookup={}
    for rule in spec['pairs']:
        if not rule.get('evidence','').strip():raise ValueError('Describe the contact history')
        typ=rule['mode']
        if typ not in ('fixed','pressed','sliding','gap','sheltered'):raise ValueError('Invalid contact mode')
        for a in groups[rule['a']]:
            for b in groups[rule['b']]:
                if a==b:continue
                if (a,b) in lookup:raise ValueError('Conflicting spatial rules: '+a+' '+b)
                for i,j,key in ((a,b,'first'),(b,a,'second')):
                    lookup[i,j]=(typ,float(rule['width']),float(rule[key]))
    if not lookup:raise ValueError('No target pairs')
    data,mask,summary=solve(build(objs),size,lambda a,b:lookup.get((a,b)),
                            seed=int(plan.get('seed',53)),scale=float(spec.get('scale',1)),
                            tolerance=float(spec['tolerance']))
    summary['requested_sides']=len(lookup)
    hits={(a,b) for a,b,_,n in summary['samples_by_pair'] if n}
    summary['no_response']=[(a,b) for (a,b),(_,_,gain) in lookup.items() if gain and (a,b) not in hits]
    (out/'SpatialContacts.json').write_text(json.dumps(summary,ensure_ascii=False,indent=1),encoding='utf-8')
    if not hits:raise ValueError('No spatial response; check scale, contact evidence, gaps and UV coverage')
    return data,mask
