"""Two-range visibility on a registered static surface, with geometry-aware reconstruction.
All geometry is in metres. The atlas only determines where to store a sample.
The BVH contains the full approved assembly. Never cull real occluders by material.
"""
import numpy as np, math

def _dot(a,b):return np.einsum('ij,ij->i',a,b)
def _unit(x):return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1e-10)

def visibility(cast,p,n,radius,nrays,bias):
    """Deterministic cosine hemisphere with a distance falloff. Returns *occlusion*."""
    ax=np.zeros_like(n);ax[:,2]=1.;ax[abs(n[:,2])>.94]=[1,0,0]
    u=_unit(np.cross(n,ax));v=np.cross(n,u)
    origins=(p+bias*n).tolist()
    out=np.zeros((len(p),2),'f')
    for j in range(nrays):
        a=j*2.39996323
        r=math.sqrt((j+.5)/nrays)
        ray=u*(r*math.cos(a))+v*(r*math.sin(a))+n*math.sqrt(1-r*r)
        def hit(origin,direction):
            distance=cast(origin,direction,radius)[3]
            return radius if distance is None else distance
        dist=np.fromiter((hit(o,d) for o,d in zip(origins,ray.tolist())),dtype='f',count=len(origins))
        out[:,0]+=np.maximum(0.,1.-1.65*dist/radius)**1.35
        out[:,1]+=np.maximum(0.,1.-dist/radius)**1.35
    return out/nrays

def _at(ix,px,width,stride,p,n,owner,pitch,index,oc):
    """Return weighted 2-range values and a per-texel exact-fallback decision.
    Never wrap a row. Suppress adjacent islands, thin parallel sheet leakage,
    opposing sides, or a high-contrast contact crossing the reconstruction kernel.
    """
    y,x=np.divmod(px[ix],width)
    dx=(x-1)%stride;dy=(y-1)%stride
    accum=np.zeros((len(ix),2),'f')
    den=np.zeros(len(ix),'f')
    lo=np.ones(len(ix),'f');hi=np.zeros_like(lo)
    blocked=np.zeros(len(ix),bool)
    normal=n[ix];pt=p[ix];obj=owner[ix];tx=pitch[ix]
    for ox,oy in ((0,0),(1,0),(0,1),(1,1)):
        sx=ox*stride-dx;sy=oy*stride-dy
        cx=x+sx;cy=y+sy
        w=((stride-abs(sx))*(stride-abs(sy))).astype('f')/(stride*stride)
        safe=(cx>=0)&(cy>=0)&(cx<width)&(cy<width)&(w>0)
        ref=index[np.where(safe,cy*width+cx,0)]
        safe&=ref>=0
        ref=np.maximum(ref,0)
        delta=p[ref]-pt
        sq=_dot(delta,delta)
        # Stretch is allowed, stitching to unrelated matter is not. Any rejected
        # interface is re-evaluated with real rays on both sides, not inpainted.
        depth=np.abs(_dot(delta,normal))
        footprint=np.maximum(tx,pitch[ref])
        paired=((obj==owner[ref])&(_dot(normal,n[ref])>.945)&
                (sq <= (sx*sx+sy*sy+.5)*(2.2*footprint)**2)&
                (depth<.17*np.sqrt(sq)+.118*footprint))
        blocked|=(~safe|~paired)&(w>.015)
        good=safe&paired
        w*=good
        accum+=w[:,None]*oc[ref]
        lo=np.minimum(lo,np.where(good,oc[ref,0],1.))
        hi=np.maximum(hi,np.where(good,oc[ref,0],0.))
        den+=w
    uncertain=(den<.75)|blocked|(hi-lo>.31)
    return accum/np.maximum(den[:,None],1.e-8),uncertain

def sample(cast,p,n,px,size,owner,pitch,*,radius,nrays,bias,stride=4,block=75000):
    """Sample at a uniform lattice and resolve uncertain or boundary points directly."""
    if not (0<bias<radius and type(nrays)==int and nrays>0 and type(size)==int and
            size>0 and type(stride)==int and 1<=stride<=8 and 0<block<=1000000):
        raise ValueError('Review AO scale, ray count and grid')
    if (p.shape!=n.shape or p.shape!=(len(px),3) or px.ndim!=1 or px.dtype.kind not in 'iu'
        or not len(px) or px.min()<0 or px.max()>=size*size or owner.shape!=px.shape or
        pitch.shape!=px.shape or not np.isfinite(pitch).all() or pitch.min()<=0):
        raise ValueError('Need aligned world positions and positive texel pitches')
    # Keep all work in bounded strips. No full-size neighbour matrices.
    index=np.full(size*size,-1,'i')
    oc=np.zeros((len(px),2),'f')
    count=0;direct=0
    for i in range(0,len(px),block):
        rows=slice(i,i+block)
        if not np.isfinite(p[rows]).all() or not np.all(abs(_dot(n[rows],n[rows])-1.)<.003):
            raise ValueError('Use finite geometry and unit geometric normals')
        y,x=np.divmod(px[rows],size)
        anchor=i+np.flatnonzero(((x-1)%stride==0)&((y-1)%stride==0))
        if not len(anchor):continue
        index[px[anchor]]=anchor
        oc[anchor]=visibility(cast,p[anchor],n[anchor],radius,nrays,bias)
        count+=len(anchor)
    for i in range(0,len(px),block):
        ix=i+np.flatnonzero(index[px[i:i+block]]<0)
        if not len(ix):continue
        v,redo=_at(ix,px,size,stride,p,n,owner,pitch,index,oc)
        oc[ix]=v
        if redo.any():
            ix=ix[redo];direct+=len(ix)
            oc[ix]=visibility(cast,p[ix],n[ix],radius,nrays,bias)
    return oc,dict(grid=count,recast=direct,total=len(px),stride=stride,rays=nrays)

def ambient(scene,pos,face_n,px,size,samples,radius,strength,faces):
    if samples<=0 or strength<=0:return np.ones((len(px),3),'f')
    if radius<=0:raise ValueError('AO radius must be positive')
    uv=scene.atlas[scene.tri]
    e=(uv[:,1:]-uv[:,:1])*size
    sq=abs(e[:,0,0]*e[:,1,1]-e[:,0,1]*e[:,1,0])*.5
    pitch=np.sqrt(scene.areas/np.maximum(sq,1.e-12)).astype('f')
    stride=4 if size>=2048 else 3 if size>=256 else 2
    oc,stats=sample(scene.tree.ray_cast,pos,face_n,px,int(size),scene.owner[faces],pitch[faces],
                   radius=float(radius),nrays=int(samples),bias=scene.span*1.1e-5,stride=stride)
    print('[Visibility]',stats,flush=True)
    a=oc[:,1]*strength
    tone=1.-np.minimum(a,.58)-.28*(1.-np.exp(-np.maximum(a-.58,0.)/.28))
    return np.column_stack((1.-oc[:,0],1.-oc[:,1],tone))
