"""Static surface response from local geometry and directional accessibility, with a controlled AO contribution."""
import math
import numpy as np

def controls(plan):
    v=dict(range=1.65,contrast=1.65,knee=.60,limit=.955)
    if set(plan.get('occlusion',{}))-set(v):raise ValueError('Unknown occlusion control')
    v.update(plan.get('occlusion',{}))
    if not (0<v['range']<=5 and 0<v['contrast']<=4 and 0<v['knee']<v['limit']<=1):raise ValueError('Invalid AO profile')
    return v

def occlude(visibility,strength,w,profile):
    darkness=strength*(1-w*visibility[:,:,0]-(1-w)*visibility[:,:,1])
    if profile is None or profile['contrast']==1:return 1-np.clip(darkness,0,1)
    x=darkness*profile['contrast']
    k=profile['knee']; span=profile['limit']-k
    # Maintain an exact gain at low / middle darkness. Compress the deepest cavities smoothly.
    y=np.minimum(x,k)+span*(-np.expm1(-np.maximum(x-k,0)/span))
    return 1-np.clip(y,0,1)

def neighborhood(me,xyz,n):
    idx=np.empty(len(me.edges)*2,dtype=np.int32)
    me.edges.foreach_get('vertices',idx)
    e=idx.reshape(-1,2)
    i=np.concatenate([e[:,0],e[:,1]])
    j=np.concatenate([e[:,1],e[:,0]])
    vec=xyz[j]-xyz[i]
    vec/=np.maximum(1.e-9,np.linalg.norm(vec,axis=1))[:,None]
    signed=np.einsum('ij,ij->i',vec,n[i])
    count=np.maximum(1,np.bincount(i,minlength=len(xyz)))
    curvature=np.clip(4*np.bincount(i,weights=signed,minlength=len(xyz))/count,-1,1)
    curvature[np.abs(curvature)<.001]=0  # suppress near-flat floating point residue
    return curvature

def variation(p,seed):
    # Trilinear interpolation on a 3D lattice. The same assembly has a continuous field across UV seams.
    base=np.floor(p).astype(np.int64); t=p-base;t=t*t*(3-2*t)
    out=np.zeros(len(p))
    for i in range(8):
        k=np.array([i&1,(i>>1)&1,(i>>2)&1])
        x,y,z=(base+k).T
        v=(x*1597334677+y*3812015801+z*1119791113+seed*13171)&0xffffffff
        v=((v^(v>>16))*2246822507)&0xffffffff;v=(v^(v>>13))&0xffffffff
        out+=np.where(k,t,1-t).prod(axis=1)*(v/2147483648-1)
    return out

def prepare(groups,meshes,plan,up,origin,extent):
    from mathutils.bvhtree import BVHTree
    if not plan.get('surfaces'):return None
    rows={}
    for reg in plan['surfaces']:
        if set(reg)-{'group','evidence','dust','shelf','recess','convex','wipe','scale','richness','stick','seed'}:
            raise ValueError('Unknown surface field')
        if not reg.get('evidence'):raise ValueError('State a material and a reason for the surface response')
        for name in groups[reg['group']]:
            if name in rows:raise ValueError('One surface rule per object. Combine overlapping groups')
            rows[name]=reg
    realism=float(plan.get('realism',.7))
    if not 0<=realism<=1:raise ValueError('realism outside 0..1')
    vs=[];tris=[]
    for points,_,_,_,faces in meshes.values():
        start=len(vs);vs.extend(points)
        tris.extend((a+start,b+start,c+start) for a,b,c in faces)
    tree=BVHTree.FromPolygons(vs,tris,all_triangles=True)
    a=up.orthogonal().normalized();b=up.cross(a)
    rays=[up]+[(up+(a*math.cos(i*math.pi/2)+b*math.sin(i*math.pi/2))*.52).normalized() for i in range(4)]
    return rows,realism,tree,rays,origin,extent,plan.get("seed",41)

def break_contact(ctx,ob,pts,masks):
    # Spatial breakup shared by both sides in asset space. The clearance/visibility tests still bound placement.
    rows,realism,tree,rays,origin,extent,seed=ctx
    row=rows.get(ob.name)
    if not row:return
    rich=row.get('richness',realism)
    active=np.flatnonzero((abs(masks[:,:2])>.001).any(axis=1))
    if len(active)==0:return
    p=(np.asarray(pts)[active]-np.array(origin))/extent
    field=.66*variation(p*19,seed+891)+.34*variation(p*68,seed+24)
    weight=(1-rich*.21+field*rich*.68).clip(.18,1.)
    masks[active,:2]*=weight[:,None]

def fields(ctx,ob,pts,normals,near,features):
    # Features share a location, never a response coefficient. No implicit dirt on unselected parts.
    rows,realism,tree,rays,origin,extent,seed_default=ctx
    data=np.zeros((len(pts),4),dtype='f');data[:,0]=.5;data[:,3]=1
    if ob.name in rows:
        rule=rows[ob.name]
        rich=rule.get('richness',realism)
        dust=rule.get('dust',0);stick=rule.get('stick',.05);scale=rule.get('scale',.075)
        wipe=rule.get('wipe',.85)
        if not (0<=rich<=1 and 0<=dust<=.42 and 0<=stick<=1 and 0<=wipe<=1 and 0<scale<=2):raise ValueError('Check surface profile')
        if any(abs(rule.get(k,0))>.35 for k in ('shelf','recess','convex')):raise ValueError('Structure delta too strong')
        p=(np.asarray(pts)-np.array(origin))/extent;n=np.asarray(normals)
        slope=np.clip(n@np.array(rays[0]),-1,1)
        signed=neighborhood(ob.data,p,n)
        concave=signed.clip(0,1);convex=(-signed).clip(0,1)
        vertical=np.clip((slope+.04)/1.04,0,1)
        shelf=vertical*(.42+.58*np.maximum(concave,convex))
        air=np.zeros(len(pts))
        if dust:
            for i,(point,normal) in enumerate(zip(pts,normals)):
                if slope[i]<=-.32:continue
                start=point+normal*(extent*.000021)
                access=0;total=0
                for j,d in enumerate(rays):
                    weight=2 if j==0 else 1
                    if d.dot(normal)<-.025:continue
                    total+=weight
                    if tree.ray_cast(start,d,extent*2)[0] is None:access+=weight
                air[i]=access/max(1,total)
        seed=int(rule.get('seed',seed_default))
        macro=variation(p/scale,seed);mid=variation(p*3.7/scale,seed+17);fine=variation(p*11/scale,seed+81)
        mod=np.clip(1+(.26+.52*rich)*macro+(.11+.62*rich)*mid+.41*rich*fine,.06,1.88)
        structure=(concave*rule.get('recess',0)+convex*rule.get('convex',0)+shelf*rule.get('shelf',0))
        structure*=np.clip(.88+.17*macro+.35*rich*mid,.36,1.4)
        surface=np.maximum(vertical**.82,stick*np.clip(1-abs(slope),0,1))
        removal=wipe*np.maximum(np.clip(np.abs(near[:,1])*9,0,1),np.clip(-near[:,0]*6,0,1))
        deposition=dust*air*surface*mod*(1+.42*concave)*(1-removal)
        data[:,0]+=(structure*(.72+.28*rich)).clip(-.45,.45)
        data[:,1]=np.clip(deposition,0,.46);data[:,2]=air
        features.update(signed_relief=[round(float(signed.min()),5),round(float(signed.max()),5)],
            structure_samples=int(np.sum(abs(data[:,0]-.5)>.005)),dust_samples=int(np.sum(data[:,1]>.005)),
            blocked_up=int(np.sum((slope>.5)&(air<.25))) if dust else None,clear_up=int(np.sum((slope>.5)&(air>.75))) if dust else None)
    layer=ob.data.color_attributes.new(name='SurfaceStructure',type='FLOAT_COLOR',domain='POINT')
    if layer.name!='SurfaceStructure':raise ValueError('Reserved color layer in use')
    layer.data.foreach_set('color',data.ravel())

def mix(standard,extra,visibility,base,realism):
    fixed,slide,legacy=[standard[:,:,c] for c in range(3)]
    # AO contributes as a bounded retention cue after path/shape. Tight dark cavities suppress deposition.
    short,wide=visibility[:,:,0],visibility[:,:,1]
    sheltered=np.clip(1-wide,0,1)
    root=1-short
    from ao_response import retention
    retain=retention(short,wide)
    clean=1-np.clip(abs(slide)*8,0,1)
    relief=extra[:,:,0]-.5
    relief[abs(relief)<.005]=0
    # Preserve structure sign. A shielded or concave region alone does not specify wear direction.
    region=(fixed+slide)*(.94+.19*realism)+relief
    region*=np.clip(1+.19*root+.13*sheltered,.9,1.32)
    region*=np.clip(1+realism*.38*(base-.52),.77,1.2)
    headroom=np.where(region>0,.974-base,base-.048).clip(0,1)
    region=np.sign(region)*headroom*(-np.expm1(-abs(region)/np.maximum(.0001,headroom)))
    dust=extra[:,:,1]*retain*clean
    # A dry layer approaches a matte finish. Avoid flat clipped highlights in an already matte substrate.
    first=base+region
    available=np.maximum(0,.975-first)
    dust=available*(-np.expm1(-dust/np.maximum(.0001,available)))
    return region,dust
