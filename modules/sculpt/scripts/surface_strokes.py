"""Rest-space strokes for the fine pass. Distances always use the same scene unit.
Plan in a white-model review, run on the accepted larger forms, then recheck the assembly.
NumPy only. Does not use render UVs or texture brightness.
"""
from dataclasses import dataclass
import numpy as np
from sculpt_guard import guard_displacement

def _s(x):
    t=np.clip(x,0.,1.)
    return t*t*(3.-2.*t)
def _unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-14)
def _dot(a,b):
    return np.einsum('...i,...i->...',a,b)
def _valid(x,shape):
    a=np.asarray(x,float)
    if a.shape!=shape or not np.all(np.isfinite(a)):raise ValueError('Invalid surface array')
    return a
def _mask(x,n):
    a=np.broadcast_to(np.asarray(x,float),(n,))
    if not (np.isfinite(a).all() and np.all((0<=a)&(a<=1))):raise ValueError('Invalid influence')
    return a

@dataclass(frozen=True)
class Fold:
    """Compression starts at the first pin and releases into the cloth at the other end.
    Positive depth forms a ridge with returning sides, negative creates a valley.
    """
    pin: tuple
    release: tuple
    width: float
    depth: float
    bow: float=0.
    skew: float=.15
    bias: float=.2
    def __post_init__(self):
        _valid(self.pin,(2,));_valid(self.release,(2,))
        _valid([self.width,self.depth,self.bow,self.skew,self.bias],(5,))
        if (self.width<=0 or np.linalg.norm(np.subtract(self.pin,self.release))<self.width
            or abs(self.skew)>.75 or abs(self.bias)>.75):raise ValueError('Degenerate fold or invalid asymmetry')

def folds(pattern,paths,*,pin=0.,clearance=np.inf,limit):
    """Strokes in an intrinsic pattern or an approved local cross-section.
    Both skins of a hem must share this field and the SAME displacement direction.
    """
    uv=_valid(pattern,(len(pattern),2))
    if not np.isfinite(limit) or limit<=0:raise ValueError('Positive cloth envelope required')
    free=1.-_mask(pin,len(uv))
    room=np.broadcast_to(np.asarray(clearance,float),free.shape)
    if np.isnan(room).any() or np.any(room<0):raise ValueError('Invalid clearance')
    out=np.zeros(len(uv))
    for f in paths:
        a=np.subtract(f.release,f.pin)
        d=uv-f.pin
        t=np.clip((d@a)/(a@a),0,1)
        peak=4*t*(1.-t)
        arc=f.bow*peak*(1.+f.skew*(2*t-1))
        r=(d@np.array([-a[1],a[0]])/np.linalg.norm(a)-arc)/(f.width*(.62+.66*t))
        # Offset and widen the returning shoulder. A valley cannot be a sine comb.
        y=r/(1.+f.bias*np.tanh(1.6*r))
        stroke=np.exp(-y*y)-.44*np.exp(-((y-1.48)*.89)**2)-.31*np.exp(-((y+1.68)*.84)**2)
        out+=f.depth*stroke*_s(t/.24)*_s((1.-t)/.42)*(1.-.22*t)
    # A full-size wrinkle does not fit under a stitch. Small secondary ridges
    # may still be supported by that much room. Compress by local amplitude.
    available=np.minimum(.415*room,limit)
    return available*np.tanh(out/np.maximum(available,1e-12))*free

def mesh_frame(xyz,tri):
    """Angle-weighted vertex frames. Convex turning excludes concave and open edges."""
    p=_valid(xyz,(len(xyz),3))
    t=np.asarray(tri)
    if t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in 'iu' or not len(t) or t.max()>=len(p) or t.min()<0:
        raise ValueError('Need indexed triangles')
    a,b,c=p[t].transpose(1,0,2)
    fn=_unit(np.cross(b-a,c-a))
    normals=np.zeros_like(p)
    for k in range(3):
        u,v,w=t[:,[k,(k+1)%3,(k+2)%3]].T
        e=_unit(p[v]-p[u]);f=_unit(p[w]-p[u])
        angle=np.arccos(_dot(e,f).clip(-1,1))
        np.add.at(normals,u,fn*angle[:,None])
    seq=np.arange(len(t)).repeat(3)
    v=t.ravel().astype('i8')
    w=np.roll(t,-1,axis=1).ravel().astype('i8')
    codes=np.minimum(v,w)*len(p)+np.maximum(v,w)
    order=np.argsort(codes,kind='stable')
    h=codes[order]
    ok=np.flatnonzero((h[1:]==h[:-1]) & np.r_[True,h[1:-1]!=h[:-2]] & np.r_[h[2:]!=h[1:-1],True])
    a,b=order[ok],order[ok+1]
    x,y=v[a],w[a]
    n0,n1=fn[seq[a]],fn[seq[b]]
    tangent=_unit(p[y]-p[x])
    # Counter-clockwise exterior winding. Inconsistent pairs cannot be worn edges.
    angle=np.arctan2(_dot(np.cross(n0,n1),tangent),_dot(n0,n1))
    bend=np.maximum(0.,angle)*((v[b]==y)&(angle<2.76))
    sharp=np.zeros(len(p));vec=np.zeros_like(p)
    for ids in (x,y):
        np.maximum.at(sharp,ids,bend)
    # Take a real adjoining edge as a brush guide, independent of atlas seams.
    for ids in (x,y):
        active=(bend==sharp[ids])&(bend>0)
        vec[ids[active]]=tangent[active]
    ends=np.column_stack((x,y))
    return _unit(normals),sharp,vec,ends

def pattern_frame(p,t,uv,radius):
    """Smooth in the *cloth pattern*, preserving the sign across a closed double skin."""
    p=_valid(p,(len(p),3)); uv=_valid(uv,(len(p),2))
    if radius<=0 or not np.isfinite(radius):raise ValueError('Invalid pattern radius')
    a,b,c=np.asarray(t).T
    r=uv[b]-uv[a];s=uv[c]-uv[a]
    signed=r[:,0]*s[:,1]-r[:,1]*s[:,0]
    area=np.cross(p[b]-p[a],p[c]-p[a])
    rectified=_unit(area)*signed[:,None]
    accum=np.zeros_like(p)
    for k in a,b,c:np.add.at(accum,k,rectified)
    key=(uv-uv.min(0))/radius+1.
    bounds=(np.ceil(key.max(0))+2).astype(int)
    if np.prod(bounds,dtype=float)>max(1000000,24*len(p)):raise ValueError('Pattern scale invalid')
    grid=np.zeros((*bounds,3));out=np.zeros_like(p)
    def taps():
        i=key.astype(int);u,v=(key-i).T
        for dx in (0,1):
            for dy in (0,1):
                yield (i[:,0]+dx,i[:,1]+dy),((u if dx else 1.-u)*(v if dy else 1.-v))[:,None]
    for idx,w in taps():np.add.at(grid,idx,accum*w)
    for idx,w in taps():out+=grid[idx]*w
    return _unit(out)

def groove(r,lip=.22):
    """A recessed track and two shallow displaced lips, in units of half-width."""
    return -np.exp(-2.6*r*r)+lip*np.exp(-((np.abs(r)-1.05)/.39)**2)

def impact_pass(p,t,*,scale,seed,events,eligible=1.,clearance=np.inf,depth=.13,lip=.17,
                min_bend=.12,scratch=0.,grain=None,centers=None,profile="dent"):
    """Cluster chipped facets along exposed turns. Reject under-sampled events.
    Return a geometric proposal plus a scalar contact map for the material pass.
    scale is the local brush radius. It must be larger than the local sample pitch.
    """
    if (not np.isfinite([scale,depth,lip,min_bend,scratch]).all() or scale<=0 or depth<=0 or
        depth>.42 or lip<0 or lip>.55 or type(events)!=int or events<0 or min_bend<=0 or not 0<=scratch<=1):
        raise ValueError('Invalid exposure or brush')
    p=np.asarray(p,float)
    n,bend,direction,edges=mesh_frame(p,t)
    eligible=_mask(eligible,len(p))
    room=np.broadcast_to(np.asarray(clearance,float),eligible.shape)
    if np.isnan(room).any() or np.any(room<0):raise ValueError('Invalid contact distance')
    free=eligible*_s(room/(scale*depth*3.3))
    candidates=_s(bend/min_bend-.42)*free
    rng=np.random.default_rng(seed)
    # Prioritise rare local maxima without deterministic spacing or a full edge outline.
    order=np.argsort(-np.log(np.maximum(rng.random(len(p)),1e-10))/np.maximum(candidates,1.e-12))
    if centers is not None:
        marks=_valid(centers,(len(centers),3))
        if not 0<len(marks)<=150:raise ValueError('Review the exposed centres')
        # Give each refined centre the first chance to carry a visible event.
        # Subsequent fallback must still respect the originally selected zone.
        pending=[]
        for aim in marks:
            dist=np.linalg.norm(p-aim,axis=1)
            idx=np.flatnonzero((candidates>=.12)&(dist<scale*.72))
            if len(idx):
                sort=dist[idx]/scale-.19*candidates[idx]
                pending.append(idx[np.argsort(sort)[:8]])
        if pending:
            order=np.r_[np.concatenate(pending),order]
    if profile not in ('dent','facet','split'):raise ValueError('Choose a supported impact cross-section')
    if profile=='split' and grain is None:raise ValueError('Specify the observed growth direction')
    direction_sum=np.zeros_like(p)
    height=np.zeros(len(p));claimed=np.zeros(len(p),bool)
    marks=[]
    for idx in order:
        if len(marks)>=events:break
        if claimed[idx] or candidates[idx]<.12:continue
        rad=scale*rng.uniform(.67,1.32)
        long=rng.random()<scratch
        length=rad*rng.uniform(1.6,2.9) if long else rad*rng.uniform(.72,1.48)
        width=rad*(rng.uniform(.32,.49) if long else rng.uniform(.58,1.05))
        m=np.flatnonzero((np.max(abs(p-p[idx]),axis=1)<length*2.15+width)&(free>.01))
        if len(m)<6:continue
        nn=n[idx]
        tangent=direction[idx]
        if (long or profile=='split') and grain is not None:tangent=_unit(_valid(grain,(3,)))
        tangent=_unit(tangent-nn*(nn@tangent))
        lateral=np.cross(nn,tangent)
        if np.linalg.norm(lateral)<.7:continue
        yaw=rng.uniform(-.28,.28)
        tangent=_unit(tangent+yaw*lateral);lateral=np.cross(nn,tangent)
        d=p[m]-p[idx]
        u=(d@tangent)/length
        h=(d@nn)/width
        v=d@lateral/width+.15*np.sin(u*4.+rng.random()*3.)
        face=_s((n[m]@nn-.02)/.54)*_s(1.-abs(h)*.65)
        falloff=_s((1.25-abs(u))/.55)
        if long:
            stamp=groove(v/(1.02-.35*np.minimum(abs(u),1.)),lip=lip)*falloff
        else:
            r=np.sqrt((u+.22*v)**2+(v-.19*_s(1.+u))**2+.58*h*h)
            # A gouge has a flattened floor, a steeper lip and a secondary flake.
            stamp=-_s((1.14-r)/.81)+lip*np.exp(-((r-1.07)/.22)**2)
            stamp-=.46*np.exp(-((u-.84)**2+(v+.32)**2)*8.)
        if profile=='facet' and not long:
            # A small, oblique flattened chip. Its planes stay aligned across
            # the rollover instead of shrinking every point toward its centre.
            along=np.abs(u+.22*v+.075)
            cross=np.abs(v-.18*u)
            rho=np.maximum.reduce([.91*along,cross,.64*along+.71*cross])
            rho+=.135*np.maximum(0.,-h)
            floor=np.clip(.91-.32*u+.19*v,.47,1.26)
            stamp=-floor*_s((1.14-rho)/.71)
            stamp+=lip*.78*np.exp(-((rho-1.09)/.245)**2)
            nick=np.sqrt(((u-.78)*1.52)**2+((v+.54)*1.95)**2)
            stamp-=.45*_s((.89-nick)/.76)
        if profile=='split':
            # Fibres separate along their length. Make the emerging notch taper
            # and fork toward just one tip, without a metal-like rolled lip.
            r=(v+.07*np.sin(7.*u))/(.64-.18*np.minimum(1.,abs(u)))
            split=(v-.18-.33*u)/.28
            stamp=(groove(r,min(.08,lip))-.41*np.exp(-2.7*split**2)*_s((u+.14)*2.25))*falloff
        core=(stamp*face<-.08)
        if np.count_nonzero(core)<4 or np.ptp(u[core])<.41:continue
        # Restrict the brush to the connected side. Avoid jumping an air gap.
        allowed=m[(face>.001)&(abs(stamp)>.001)]
        if not len(allowed):continue
        local=np.zeros(len(p),bool);local[allowed]=True;local[idx]=True
        links=edges[local[edges].all(axis=1)]
        reach=np.zeros(len(p),bool);reach[idx]=True
        while True:
            adjacent=links[reach[links].any(axis=1)]
            if reach[adjacent].all():break
            reach[adjacent]=True
        if (reach[m]&core).sum()<4:continue
        amount=rad*depth*rng.uniform(.58,1.1)*(.60 if long else 1.)
        if profile=='facet' and not long:amount*=1.14
        signed=amount*stamp*face*reach[m]*free[m]
        height[m]+=signed
        if profile=='facet':
            direction_sum[m]+=np.abs(signed)[:,None]*(.81*nn+.19*n[m])
        claimed[m[np.linalg.norm(d,axis=1)<1.8*rad]]=True
        marks.append(dict(center=int(idx),radius=rad,width=width,length=length,cut=bool(long),
                            tangent=tangent.tolist(),outward=nn.tolist(),amplitude=amount))
    scalar=scale*depth*np.tanh(height/(scale*depth))
    field=_unit(direction_sum) if profile=='facet' else n
    return scalar[:,None]*field,-scalar/(scale*depth),marks

def _envelope(p,t,proposal):
    # Bound the directional derivative across the thinnest altitude. Propagate
    # the limit along chart-independent one-rings so a local cutback cannot
    # itself carve steps in a near-rigid moving patch.
    pts=p[t]
    vectors=np.roll(pts,-1,axis=1)-pts
    order=np.argmax(_dot(vectors,vectors),axis=1)
    a,b,c=np.take_along_axis(t,(order[:,None]+np.arange(3))%3,axis=1).T
    u=p[b]-p[a];v=p[c]-p[a]
    den=np.maximum(_dot(u,u),1e-24)
    f=(_dot(v,u)/den)[:,None]
    h=np.maximum(1e-12,np.linalg.norm(v-f*u,axis=1))
    d=proposal[b]-proposal[a]
    dy=proposal[c]-proposal[a]-f*d
    norm=np.sqrt(_dot(d,d)/den+_dot(dy,dy)/h**2)
    cap=np.minimum(1.,.345/np.maximum(norm,1e-12))
    level=np.ones(len(p))
    for row in a,b,c:np.minimum.at(level,row,cap)
    strength=np.linalg.norm(proposal,axis=1)
    step=.125*h/np.maximum(np.maximum(strength[a],strength[b]),np.maximum(strength[c],1e-12))
    for _ in range(100):
        lo=np.minimum(np.minimum(level[a],level[b]),level[c])+step
        affected=lo<np.maximum(np.maximum(level[a],level[b]),level[c])
        if not np.any(affected):break
        for row in a,b,c:np.minimum.at(level,row[affected],lo[affected])
    return proposal*level[:,None],level

def guarded(p,t,proposal,*,lock=0.,pickup=None):
    """Clamp while preserving the untouched source. Evaluate the assembled scene afterwards."""
    atten,level=_envelope(p,t,proposal*(1.-_mask(lock,len(p))[:,None]))
    safe,stats=guard_displacement(p,t,atten,min_area_ratio=.52,
                                  min_height_ratio=.66,max_shear=.47)
    stats['envelope_reduced']=int(np.sum((level<.9999)&(np.linalg.norm(proposal,axis=1)>1e-5)))
    if pickup is None:return safe,stats
    mask=_valid(pickup,(len(p),))
    frac=np.linalg.norm(safe,axis=1)/np.maximum(np.linalg.norm(proposal,axis=1),1e-14)
    return safe,stats,mask*np.clip(frac,0.,1.)
