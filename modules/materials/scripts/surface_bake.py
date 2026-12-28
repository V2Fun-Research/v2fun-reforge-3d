"""UV as storage. World-space static metal/paint example baker, input from surface_charts.
Positions, edge segment endpoints and feature wavelengths must have matching metric units.
NumPy and Pillow. No application I/O, material guesses, scene edits or network calls.
"""
import numpy as np
from functools import lru_cache

def sat(x):return np.clip(x,0.,1.)
def smooth(x):
    t=sat(x)
    return t*t*(3.-2.*t)
def unit(x):return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1.e-12)
def dot(x,y):return (x*y).sum(1)

@lru_cache(maxsize=16)
def _lattice(seed):
    return np.random.default_rng(seed).standard_normal(64**3,dtype='f')
def noise(p,period,seed):
    """C1 continuous 3-D signal, independent of mesh sampling and sheet layout."""
    P=p/period
    ij=np.floor(P)
    x,y,z=smooth(P-ij).T
    a,b,c=ij.astype('i').T
    a0=(a&63);b0=(b&63)<<6;c0=(c&63)<<12
    a1=(a+1)&63;b1=((b+1)&63)<<6;c1=((c+1)&63)<<12
    lut=_lattice(seed)
    def row(k):
        v=lut[k+a0];return v+x*(lut[k+a1]-v)
    def plane(k):
        v=row(b0+k);return v+y*(row(b1+k)-v)
    v=plane(c0)
    return (v+z*(plane(c1)-v))*1.53

def edge_weight(p,n,edges,reach):
    """Finite length features. Inward-facing and back-side samples are rejected.
    Isolate unrelated nearby shells in caller. Use surface paths for folded/thin geometry.
    """
    if reach<=0 or not np.isfinite(reach):raise ValueError('Specify a positive physical reach')
    w=np.zeros(len(p),'f')
    if len(edges)==0:return w
    lo=p.min(0)-reach;hi=p.max(0)+reach
    hit=np.all((edges[:,:2].max(1)>=lo)&(edges[:,:2].min(1)<=hi),axis=1)
    for a,b,f,g in edges[hit]:
        # AABB then exact projection to a capped edge. Avoid distance to an infinite line.
        v=b-a;vv=float(v@v)
        if vv<=1.e-16:continue
        l=np.minimum(a,b)-reach;h=np.maximum(a,b)+reach
        x,y,z=p.T
        ids=np.where((x>=l[0])&(x<=h[0])&(y>=l[1])&(y<=h[1])&(z>=l[2])&(z<=h[2]))[0]
        if not len(ids):continue
        q=p[ids]-a
        q-=sat(dot(q,v)/vv)[:,None]*v
        distance=np.sqrt(dot(q,q))
        side=np.maximum(dot(n[ids],f),dot(n[ids],g))
        k=smooth((side-.04)/.52)*smooth(1-distance/reach)
        w[ids]=np.maximum(w[ids],k)
    return w

def field(p,n,edges,*,reach,seed,exposure,damage,oxidation=.6,scale=1.,patches=()):
    """Positions in metres, no UV inputs. Approved coated metal only. Returns separate layers."""
    if scale<=0 or not all(0<=a<=1 for a in (exposure,damage,oxidation)):raise ValueError('Check surface parameters')
    e=edge_weight(p,n,edges,reach)
    pos=p/scale
    cloud=noise(pos,.041,seed)
    cluster=noise(pos,.011,seed+1)
    grain=noise(pos,.0029,seed+2)
    micro=noise(pos,.00092,seed+3)
    # A shared loss history on both flanks. The envelope is continuous across cuts.
    shear=.62*cloud+.65*cluster+.44*grain+.26*micro
    val=.70*shear+.39*grain+.21*micro
    strength=val+exposure*e*(2.6+.44*cluster+.10*grain)
    # Reviewed local anchors in the same physical frame, never normalised UV.
    for patch in patches:
        center,radii,gain,reason=patch
        if not reason or len(center)!=3 or len(radii)!=3 or min(radii)<=0 or not np.isfinite([*center,*radii,gain]).all():
            raise ValueError('Invalid spatial anchor')
        v=(p-np.asarray(center,'f'))/np.asarray(radii,'f')
        strength+=gain*smooth(1.-dot(v,v))
    cut=3.33-2.64*damage
    loss=smooth((strength-cut+.13)/.39)
    margin=smooth((strength-cut+.50)/.57)
    stain=margin*(1-loss)
    rust=loss*smooth(.32+oxidation-.31*cluster+.47*grain+.20*micro-e*.75)
    # Colour and roughness of light scuffing survive where the coating is intact.
    polish=e*smooth((shear+1.)*.62)*(1.-rust)
    return dict(wear=loss,oxide=rust,iron=loss-rust,stain=stain,polish=polish,edge=e,
                grain=grain,micro=micro,cloud=cloud)

def bilinear(im,uv,repeat=True):
    h,w=im.shape[:2]
    x=uv[:,0]*w-.5;y=(1-uv[:,1])*h-.5
    u=np.floor(x).astype('i');v=np.floor(y).astype('i')
    a=(x-u).astype('f')[:,None];b=(y-v).astype('f')[:,None]
    if repeat:u,i,v,j=u%w,(u+1)%w,v%h,(v+1)%h
    else:u,i,v,j=u.clip(0,w-1),(u+1).clip(0,w-1),v.clip(0,h-1),(v+1).clip(0,h-1)
    return ((1-a)*im[v,u]+a*im[v,i])*(1-b)+((1-a)*im[j,u]+a*im[j,i])*b

def stock(base,orm,normal):
    from PIL import Image
    imgs=[np.asarray(Image.open(f).convert('RGB')) for f in (base,orm,normal)]
    if len({x.shape for x in imgs})!=1:raise ValueError('Expected registered stock maps')
    return np.concatenate((imgs[0],imgs[1][:,:,1:],imgs[2]),axis=2)

def project(p,n,source,span,offset):
    """Three fixed projection frames with smooth weights. Reorient tangent slopes."""
    a=np.zeros((len(p),5),'f');grad=np.zeros_like(n)
    co=p/span+np.asarray(offset,'f')
    # No whole-face projection switches. Eliminate projection normal flips.
    for k,(u,v) in enumerate(((1,2),(0,2),(0,1))):
        w=n[:,k]*n[:,k]
        idx=np.where(w>1.e-7)[0]
        if not len(idx):continue
        sm=bilinear(source,co[idx][:,[u,v]])/255.
        # Linear light, keep the positions of broad tint and wear independent of the weights.
        sm[:,:3]=np.where(sm[:,:3]>.04045,((sm[:,:3]+.055)/1.055)**2.4,sm[:,:3]/12.92)
        a[idx]+=w[idx,None]*sm[:,:5]
        d=w[idx]/np.maximum(sm[:,7]-.5,.06)
        grad[idx,u]+=(sm[:,5]-.5)*d;grad[idx,v]+=(sm[:,6]-.5)*d
    return a,grad

def finish(data,lines,source,recipe,delta=None):
    """Output a linear intermediate and a compact common-space height for edge relief."""
    p=data[:,:3];n=unit(data[:,3:6])
    cfg=dict(recipe)
    mat=cfg.pop('surface')
    fields=cfg.pop('wear_fields',())
    layers=cfg.pop('layers',[])
    pigment=cfg.pop('pigment',None)
    tint=np.array(cfg.pop('linear_multiplier',[1,1,1]),'f')
    shift=float(cfg.pop('roughness_shift',0.))
    if tint.shape!=(3,) or not np.isfinite(tint).all() or tint.min()<0 or tint.max()>3 or not -.4<=shift<=.4:
        raise ValueError('Check explicit art correction')
    if mat not in ('coated_steel','steel'):raise ValueError('This recipe is for ferrous substrates only')
    a,grad=project(p,n,source,cfg.pop('span'),cfg.pop('offset'))
    a[:,:3]*=tint;a[:,3]+=shift
    if pigment:
        from material_layers import median_shift,linear,srgb
        a[:,:3]=linear(median_shift(srgb(a[:,:3]),**pigment))
    f=field(p,n,lines,**cfg)
    rust=f['oxide'];stain=f['stain'];chip=f['wear'];bare=f['iron']
    variance=f['grain']*.12+f['micro']*.065+f['cloud']*.13
    def layer(mask,col):
        a[:,:3]+=mask[:,None]*(np.array(col,'f')*(1+variance[:,None])-a[:,:3])
    if mat=='coated_steel':
        layer(stain*.81,[.117,.079,.055])
        layer(chip,[.26,.235,.209])
        layer(rust,[.082,.049,.034])
        a[:,4]=a[:,4]*(1-chip)+bare*.975
        a[:,3]+=(.336+variance*.11-a[:,3])*chip
        a[:,3]+=rust*.393+stain*.079
        height=-.000070*chip+.000023*rust+.000012*stain
    else:
        # Bare steel: maintain the conductor, allow a thin oxide and bright rubs.
        layer(bare*.42,[.29,.26,.23]);layer(rust*.73,[.084,.058,.043])
        a[:,4]*=1-rust*.95
        a[:,3]+=rust*.18
        height=-.000018*bare+.000017*rust
    a[:,3]-=f['polish']*.073
    if layers:
        from material_layers import stratify
        a,height=stratify(a,p,f,mat,layers,height)
    if delta is not None:
        # Only transfer the response delta. Do not import old bevel pigment or metal.
        if data.shape[1]!=14:raise ValueError('UV1 needed for response transfer')
        a[:,3]+=bilinear(delta,data[:,12:14],False)[:,0]
    a[:,3]=np.clip(a[:,3],.11,.94)
    t=unit(data[:,6:9]-n*dot(data[:,6:9],n)[:,None])
    b=np.cross(n,t)*np.sign(data[:,9:10])
    slopes=np.stack((dot(grad,t),dot(grad,b)),1)
    rgb=sat(a[:,:3])
    rgb=np.where(rgb>.0031308,1.055*rgb**(1/2.4)-.055,rgb*12.92)
    result=np.column_stack((rgb,sat(a[:,3:5]),slopes,height))
    if fields:
        from wear_field import apply
        for spec,reference in fields:apply(result,p,spec,reference)
    return result,f
def raster(tris,size):
    """Rasterise texel centres. Reject overlapping interiors, count subpixel triangles separately."""
    ix=[];jx=[];rec=[];zero=0;subpixel=0;inside=[]
    for tri in tris:
        uv=tri[:,10:12].astype(float)*size-.5
        a,b,c=uv
        u,v=b-a,c-a
        det=u[0]*v[1]-u[1]*v[0]
        if det<1.e-11:
            zero+=1
            continue
        left,bot=np.ceil(uv.min(0)).astype(int);right,top=np.floor(uv.max(0)).astype(int)
        if min(left,bot)<0 or max(top,right)>=size:raise ValueError('UV outside atlas')
        if right<left or top<bot:subpixel+=1;continue
        x=np.arange(left,right+1)[None,:]-a[0];y=np.arange(bot,top+1)[:,None]-a[1]
        s=(x*v[1]-y*v[0])/det;t=(y*u[0]-x*u[1])/det
        j,i=np.where((s>=-1.e-7)&(t>=-1.e-7)&(s+t<=1.0000001))
        if len(j)==0:subpixel+=1;continue
        s=s[j,i].astype('f');t=t[j,i].astype('f')
        inside.append((s>1e-6)&(t>1e-6)&(s+t<.999999))
        ix.append(i+left);jx.append(j+bot)
        rec.append(tri[0]+s[:,None]*(tri[1]-tri[0])+t[:,None]*(tri[2]-tri[0]))
    if zero or not ix:raise ValueError('Degenerate/negative UV or no visible samples: '+str(zero))
    x=np.concatenate(ix);y=np.concatenate(jx);idx=(y*size+x)[np.concatenate(inside)]
    if len(np.unique(idx))!=len(idx):raise ValueError('Chart overlap at texel centres')
    return y,x,np.concatenate(rec),subpixel

def pad(a,valid,amount):
    """Extend the closest occupied ring, never wrapping around sheet edges."""
    mask=valid.copy()
    for _ in range(amount):
        old=mask.copy()
        for i,j in ((0,1),(1,0),(0,-1),(-1,0),(1,1),(-1,-1),(1,-1),(-1,1)):
            shifted=np.roll(old,(j,i),axis=(0,1))
            if i:shifted[:,0 if i>0 else -1]=False
            if j:shifted[0 if j>0 else -1,:]=False
            v,u=np.where(shifted&~mask)
            a[v,u]=a[v-j,u-i];mask[v,u]=True
    return a

def save(maps,valid,density,dest,padding=10):
    # Height only describes the new physical loss. An atlas-derived derivative across a
    # cut would invent a rim: extend height first, then take local in-chart derivatives.
    if padding<2:raise ValueError('Need a gutter for derivatives')
    from PIL import Image
    pad(maps,valid,1)
    dy,dx=np.gradient(maps[:,:,7])
    # +U,+V are aligned to the chart. These derivatives approximate shallow relief only.
    slopes=maps[:,:,5:7]
    slopes[:,:,0]-=dx*density;slopes[:,:,1]-=dy*density
    n=np.empty((*valid.shape,3),'f')
    n[:,:,:2]=slopes;n[:,:,2]=1
    n/=np.linalg.norm(n,axis=2,keepdims=True)
    maps[:,:,5:]=.5+.5*n
    del n
    data=np.rint(sat(maps)*255).astype('uint8')
    data[~valid]=[0,0,0,160,0,128,128,255]
    pad(data,valid,padding)
    for key,part in [('BaseColor',data[:,:,:3]),('Normal',data[:,:,5:8]),
                     ('MR',np.dstack([np.full_like(data[:,:,3],255),data[:,:,3:5]]))]:
        Image.fromarray(np.ascontiguousarray(part[::-1])).save(str(dest)+'_'+key+'.png',compress_level=3)

def sheet(npz,config,recipes,stock_for,output,delta=None):
    size=config['res']
    valid=np.zeros((size,size),bool)
    maps=np.zeros((size,size,8),'f')
    log={}
    for name,mat in config['parts'].items():
        tris=npz[name]
        y,x,data,tiny=raster(tris,size)
        if valid[y,x].any():raise ValueError('Overlapping chart for '+name)
        valid[y,x]=True
        source=stock_for(mat)
        lines=npz['lines_'+name];cfg=recipes[name]
        for event,_ in cfg.get('wear_fields',()):
            if name not in event['receivers']:raise ValueError('Unexpected wear receiver '+name)
        zones=np.zeros((3,3),np.int64)
        for i in range(0,len(y),100000):
            r=slice(i,i+100000)
            result,f=finish(data[r],lines,source,cfg,delta)
            maps[y[r],x[r]]=result
            for k,v in enumerate((f['edge']>.78,(f['edge']>.04)&(f['edge']<=.78),f['edge']<=.04)):
                zones[k]+=[v.sum(),(v&(f['wear']>.5)).sum(),(v&(f['oxide']>.5)).sum()]
        log[name]=dict(subpixel_triangles=tiny,triangles=len(tris),convex_segments=len(lines),samples_loss_oxide=zones.tolist())
    save(maps,valid,config['density'],output)
    return dict(coverage=float(valid.mean()),parts=log)
