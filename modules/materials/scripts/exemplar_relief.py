"""Transfer properties from a measured, registered CC0 material, not the donor's paint.
Input and output positions in metres, linear RGB, linear data maps. No atlas reads.
Signed normal values are tangent slopes in the donor, then projected in world space.
The API is independent of Blender so a receiving baker can reuse the same method.
"""
import numpy as np
from dataclasses import dataclass
from functools import lru_cache
import hashlib

LUMA=np.array([.2126,.7152,.0722],'f')
#          dye stops, chroma stops, dG, normal, wear stops, dry pigment, pore depth (um)
RECIPES={
    'coated': (.245,.125,.042,.081,.42,.055,24.),
    'alloy':  (.22,.097,.050,.064,.27,.034,17.),
    'patina': (.34,.182,.061,.082,.44,.055,30.),
    'rubber': (.21,.070,.038,.075,.32,.032,25.),
    'hide':   (.33,.154,.061,.108,.46,.060,49.),
    'woven':  (.265,.119,.038,.121,.39,.086,42.),
    'timber': (.33,.131,.052,.126,.48,.075,69.),
    'stone':  (.32,.119,.046,.123,.35,.049,62.),
}

def _s(x):
    a=np.clip(x,0.,1.)
    return a*a*(3.-2.*a)
def _unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-10)
def _center(x):
    return x-np.median(x,axis=(0,1),keepdims=True)
def _low(data,r):
    """Separable periodic support. No edge padding introduced on tiled donors."""
    a=data
    for k in (0,1):
        n=a.shape[k]
        padded=np.take(a,np.arange(-r-1,n+r)%n,axis=k)
        run=np.cumsum(padded,dtype=np.float64,axis=k)
        a=((np.take(run,np.arange(2*r+1,2*r+1+n),axis=k)-
            np.take(run,np.arange(n),axis=k))/(2*r+1)).astype('f')
    return a
def _spread(d,floor):
    return np.maximum(floor,np.sqrt(np.mean(d*d,axis=(0,1),dtype=np.float64)).astype('f'))
def _limit(d,floor):
    return np.clip(d/_spread(d,floor),-3.2,3.2).astype('f')
def _check(value,shape,label='data',bounds=(0.,1.)):
    a=np.asarray(value,dtype='f')
    if a.shape!=shape or not np.isfinite(a).all() or (bounds and (np.min(a)<bounds[0] or np.max(a)>bounds[1])):
        raise ValueError('Invalid '+label)
    return a

@dataclass(frozen=True)
class Donor:
    key:str
    tile:np.ndarray
    stats:dict

def extract(key,color,rough,normal):
    """Remove DC, lighting scale and donor tint; keep the colocated residuals.
    Channel order: low luminance, meso luminance, high luminance, R,G,B chroma,
    roughness, signed slope along each projection axis. We do not transfer AO.
    """
    h,w=np.shape(rough)
    if min(h,w)<32:raise ValueError('Use a registered tile, not a thumbnail swatch')
    c=_check(color,(h,w,3),'linear RGB')
    g=_check(rough,(h,w),'roughness')
    n=_check(normal,(h,w,3),'NormalGL')*2.-1.
    if np.mean(n[:,:,2]>.15)<.90:raise ValueError('Verify tangent map and colour space')
    l=np.log2(.003+c@LUMA)
    hue=_center(np.log2(c+.006)-l[:,:,None])
    hue-=np.mean(hue,axis=2,keepdims=True)
    # Do not normalize a grey JPEG's compression noise into saturated flecks.
    hue=_low(hue,1)
    hue=np.clip(hue/max(.105,float(np.sqrt(np.mean(hue*hue)))),-2.2,2.2)
    r=max(1,round(min(h,w)/224))
    coarse=_low(l,7*r); mid=_low(l,r)
    bands=[_center(coarse),mid-coarse,l-mid]
    amp=[float(_spread(b,0.)) for b in bands]
    b0,b1,b2=(_limit(v,floor) for v,floor in zip(bands,(.135,.089,.052)))
    g0=_center(g)
    slope=n[:,:,:2]/np.maximum(.36,n[:,:,2:])
    slope=_center(slope)-.77*_low(_center(slope),r)
    energy=float(np.sqrt(np.mean(slope*slope)))
    frame=np.clip(slope/max(.097,energy),-2.4,2.4)
    pack=np.concatenate([np.stack((b0,b1,b2),-1),hue,_limit(g0,.045)[:,:,None],frame],axis=2).astype('f')
    pack.setflags(write=False)
    info=dict(source=key,size=[w,h],bands_rms=amp,roughness_median=float(np.median(g)),
              roughness_sigma=float(np.std(g)),slope_rms=energy,
              pigment_roughness_correlation=float(np.mean(_center(l)*g0)/max(1.e-9,np.sqrt(np.mean(_center(l)**2)*np.mean(g0*g0)))),
              signature=hashlib.sha256(pack.tobytes()).hexdigest())
    return Donor(key,pack,info)

@lru_cache(maxsize=2)
def load_cc0(key):
    """Read only registered PBR maps through the library's licence and integrity check."""
    import bpy,cc0_library as cc
    row=cc.lookup(key,kind='pbr')
    def read(ch):
        img=bpy.data.images.load(str(cc.ROOT/row['channels'][ch]['path']),check_existing=False)
        try:
            img.colorspace_settings.name='sRGB' if ch=='Color' else 'Non-Color'
            w,h=img.size
            a=np.empty((h,w,4),'f')
            img.pixels.foreach_get(a.ravel())
            return a[:,:,:3].copy()
        finally:bpy.data.images.remove(img)
    return extract(key,read('Color'),read('Roughness')[:,:,0],read('NormalGL'))

def _sample(tile,x,y):
    h,w=tile.shape[:2]
    u=x*w-.5;v=y*h-.5
    a=np.floor(u).astype('i'); b=np.floor(v).astype('i')
    fx=(u-a.astype('f'))[:,None];fy=(v-b.astype('f'))[:,None]
    a0=a%w;b0=b%h;a1=(a0+1)%w;b1=(b0+1)%h
    return ((tile[b0,a0]*(1-fx)+tile[b0,a1]*fx)*(1.-fy)
            +(tile[b1,a0]*(1-fx)+tile[b1,a1]*fx)*fy)

def _axes(axis):
    x=_unit(_check(axis,(3,),'grain axis',None))
    if np.linalg.norm(x)<.99:raise ValueError('Use a real grain axis')
    up=np.eye(3,dtype='f')[np.argmin(abs(x))]
    y=_unit(np.cross(up,x))
    return np.stack((x,y,np.cross(x,y)),axis=1)

def project(donor,p,n,period,axis,seed,aspect):
    # The receiver is evaluated in an orthogonal frame. Every projection shares
    # metric coordinates and seed, including trimmed and mirrored atlas islands.
    basis=_axes(axis)
    q=np.einsum('ij,jk->ik',p,basis,dtype='d')/period
    w=np.abs(np.einsum('ij,jk->ik',n,basis))**2
    w=w/np.maximum(w.sum(axis=1,keepdims=True),1e-8)
    phase=np.random.default_rng(seed).uniform(.13,.93,(3,2)).astype('f')
    out=np.zeros((len(p),7),'f')
    slopes=np.zeros_like(p)
    for k,(a,b) in enumerate(((1,2),(0,2),(0,1))):
        sel=w[:,k]>.001
        if not sel.any():continue
        u=q[sel,a]/(aspect if a==0 else 1.)
        v=q[sel,b]
        part=_sample(donor.tile,u+phase[k,0],v+phase[k,1])*w[sel,k:k+1]
        out[sel]+=part[:,:7]
        slopes[sel,a]+=part[:,7]/(aspect**.5 if a==0 else 1.)
        slopes[sel,b]+=part[:,8]
    slopes=np.einsum('ij,kj->ik',slopes,basis)
    slopes-=n*np.sum(n*slopes,axis=1,keepdims=True)
    return out,slopes

def tracks(p,n,axis,seed,width,length):
    """Local rounded V profiles in rest space. The compact footprint vanishes
    before a cell edge. The two shoulders independently retain a specular rim.
    """
    basis=_axes(axis)
    q=np.einsum('ij,jk->ik',p,basis,dtype='d')
    norm=np.einsum('ij,jk->ik',n,basis,dtype='d')
    rng=np.random.default_rng(seed+53)
    score=np.zeros(len(q),'f');lip=np.zeros_like(score)
    # Three directions, sparse, finite and non-periodic over the asset.
    for i,(a,b) in enumerate(((1,2),(0,2),(0,1))):
        # Consume the same axis phases even if this tile contains no such faces.
        # Otherwise the next projection would move when the atlas was partitioned.
        off_u,off_v,phase_i=rng.uniform([-1,-1,-5],[1,1,5])
        weight=_s((abs(norm[:,i])-.4)*1.95)
        sel=weight>.001
        if not np.any(sel):continue
        u=q[sel,a]/length+off_u
        v=q[sel,b]/(width*12.)+off_v
        x=np.floor(u);y=np.floor(v)
        code=(x*543.313+y*152.115+phase_i).astype('d')
        phase=np.sin(code)*4628.625
        r=(phase-np.floor(phase)).astype('f')
        density=_s((r-.59)*4.4)
        along=u-x-.5
        cross=v-y-.5+.15*np.sin(7*code).astype('f')+along*(r-.74)*1.4
        end=_s((.41-abs(along))/.16)
        widthprofile=.48+.61*end+.16*np.cos(4*code).astype('f')
        distance=abs(cross)*12./widthprofile
        w=weight[sel]*density*end*_s((.5-abs(v-y-.5))/.07)
        score[sel]+=np.exp(-distance**2*2.64)*w
        lip[sel]+=np.exp(-((distance-1.04)/.39)**2)*w
    return np.clip(score,0,1),np.clip(lip,0,1)

def patch_field(p, receiver, zones):
    """Author a few broad, registered, irregular accumulations in rest space.
    The fields are permission masks for different mechanisms, never lighting."""
    weights=np.zeros((len(p),3),'f')
    for item in zones:
        if item['object']!=receiver:continue
        center=np.asarray(item['center_mm'],'f')*.001
        radius=np.asarray(item['radii_mm'],'f')*.001
        index=('fade','deposit','rub').index(item['mode'])
        q=(p-center)/radius
        # Flattened super-elliptic support avoids hard boxes.
        distance=np.sqrt(np.einsum('ij,ij->i',q,q))
        w=_s((1.-distance)/.74)*item['strength']
        weights[:,index]=np.maximum(weights[:,index],w)
    return weights.T

def apply(donor,cfg,p,n,*,color,g,metal,valid=1.,dent=0.,fold=0.,edge=0.,seat=0.,sliding=0.,zone=1.,receiver=None):
    """Return independent deltas. No lighting, UV, camera, random batch or AO input.
    Roughness residual feeds the per-node median-preserving detail layer. Metal
    transitions require explicit substrate evidence. valid=0 is a hard exclusion.
    """
    if cfg.get('source')!=donor.key or not cfg.get('evidence'):raise ValueError('Match a donor and give the source observation')
    kind=cfg['family']
    tint,chroma,dg,nscale,wear,dust,pore=RECIPES[kind]
    amp=float(cfg['amount']); period=float(cfg['period_mm'])*.001; seed=cfg['seed']
    aspect=float(cfg.get('aspect',1.))
    axis=cfg.get('axis',[1,0,0]); expose=cfg.get('expose_metal',False)
    if type(expose)!=bool or (expose and not str(cfg.get('substrate_note') or '').strip()):
        raise ValueError('Require an explicit substrate decision')
    if cfg.get('tracks_mm') and not str(cfg.get('track_note') or '').strip():
        raise ValueError('Explain the observed scratch direction and scale')
    if expose and kind!='coated':raise ValueError('Only an identified metallic substrate may be revealed')
    if not (0.<=amp<=1.5 and .004<=period<=100 and 1<=aspect<=5 and type(seed)==int and seed>=0):
        raise ValueError('Invalid evidence or material scale')
    size=len(p)
    p=_check(p,(size,3),'rest position',None)
    n=_unit(_check(n,(size,3),'normals',None))
    if np.any(np.linalg.norm(n,axis=1)<.99):raise ValueError('Missing receiver normal')
    color=_check(color,(size,3),'base colour',None)
    base=_check(g,(size,),'roughness')
    m=_check(metal,(size,),'metal')
    def mask(x,lo=0.):
        return _check(np.broadcast_to(x,(size,)),(size,),'coverage',(lo,1.))
    strength=amp*mask(valid)*mask(zone)
    cavity=mask(dent,-1.)
    wrinkle=mask(fold,-1.)
    rest=mask(seat); rub=mask(sliding)
    rim=mask(edge)
    samples,slope=project(donor,p,n,period,axis,seed,aspect)
    low,mid,high=samples[:,:3].T
    grain=samples[:,6]
    cuts=np.zeros(size,'f');lips=cuts.copy()
    if cfg.get('tracks_mm'):
        width,length=cfg['tracks_mm']
        if kind=='woven' or not (.025<=width<=10 and 4*width<length<=500):raise ValueError('Invalid receiver for linear cut')
        cuts,lips=tracks(p,n,axis,seed,width*.001,length*.001)
        clusters=_s((low+.47*mid+.86)*.64)
        cuts*=clusters;lips*=clusters
    fade,deposited,scuffed=patch_field(p,receiver,cfg.get('patches',()))
    # Registered extent stops the process. The exemplar breaks up boundaries
    # and internal density. The receiver's base roughness and median survive.
    cloud=.33+.67*_s((.63*low+.34*mid-.12*grain+.72)*.76)
    fade*=cloud
    scuffed*=np.maximum(.33,_s((high+.38*mid+.66)*.84))
    deposited*=1.-.67*scuffed
    deposited*=.28+.72*_s((-.74*low+.27*mid+.20*grain+.65)*.84)
    # A protected valley takes deposits; scraped peaks and rubbing remove them.
    knocked=_s((cavity-.03)*2.1)
    face=_s((rim-.015)*1.85)
    spots=_s((-.64*mid-.57*high+.51*grain-.70)*1.48)
    dirt=np.maximum(.6*rest,.58*np.maximum(0,wrinkle))*(1.-rub)*(1.-.58*scuffed)
    # Chipping should be grouped at a collision, not a uniform outline.
    flake=_s((.64*mid-.32*grain+.63*high+.19)*1.31)
    loss=np.clip(knocked*(.70+.30*flake)+.24*face*flake*scuffed,0.,1.)
    old=_s((.42*low+.72*mid+.19*high-.31)*1.32)*(.09+.42*face+.23*knocked)+.49*dirt
    wear_patch=np.clip(loss*.91+face*(.053+.35*spots)+.67*cuts+.14*rub+.24*scuffed,0.,1.)
    fibre=kind in ('woven','hide','timber')
    exposed=wear_patch*(1.-np.minimum(1.,.67*old))
    # White balance stays with the receiver. Transfer hue departures and preserve
    # registered pigment/roughness covariance without multiplying by visibility.
    stops=tint*(.55*low+.62*mid+.46*high)+wear*(exposed-.82*old-.21*spots)
    if fibre:stops+=.108*high-.13*wrinkle+.14*lips
    else:stops+=.085*lips-.13*cuts-.058*grain
    stops+=.335*fade-.78*deposited+.29*scuffed+.11*loss+.20*loss*high
    tone=np.array([.65,-.14,-1.],'f')
    hue=chroma*(samples[:,3:6]+(old+.4*spots-.34*exposed+.54*deposited-.43*fade)[:,None]*tone)
    log_delta=np.clip((stops[:,None]+hue)*strength[:,None],-1.45,1.38)
    col=color*np.exp2(log_delta)
    # A thin impurity is distinct from bare conductive metal under worn paint.
    fraction=np.clip((old*.44+dirt*.4+.23*spots*old)*strength,0,1)
    conduct=m.copy()
    if expose:
        reveal=np.clip(_s((exposed-.382)/.44)*strength,0.,1.)
        conduct=conduct+reveal*(1.-conduct)
        alloy=np.array([.36,.324,.286],'f')
        col+=reveal[:,None]*(alloy-col)*.91
    if kind in ('coated','alloy','patina'):
        conduct*=1.-.80*fraction
    if kind in ('coated','alloy','patina'):
        # Opaque deposits are dielectric; a polished contact does not turn
        # intact paint or leather into conductive metal.
        conduct*=1.-np.minimum(.82,.56*deposited*strength)
    col+=dust*(dirt*strength)[:,None]*(np.array([.23,.162,.088],'f')-col)
    col=np.where((strength>0)[:,None],np.clip(col,0,1),color)
    dh=(.41*high-.36*spots-.21*mid+.25*lips-1.14*cuts+.34*old)*pore*1e-6
    dh+=(.22*deposited-.28*scuffed+.52*loss*high)*pore*1e-6
    ds=(slope*nscale*strength[:,None])*(1.+.22*spots-.31*rub+.38*loss+.08*deposited-.20*scuffed)[:,None]
    # Never adjust the old contact stack here. This signed evidence is consumed
    # once by the bounded median-preserving micro-detail solver or used separately.
    signal=np.clip((grain*.42+.25*spots+.53*old-.37*exposed+.37*cuts-.42*lips-.21*rub+.48*deposited-.38*scuffed+.13*fade)*strength,-1.,1.)
    return dict(color=col,metal=conduct,height=dh*strength,relief=ds,signal=signal,
                candidate_g=np.where(strength>0,np.clip(base+signal*dg,0.,1.),base),
                painted=np.maximum.reduce([fade,deposited,scuffed])*strength,worn=exposed*strength,oxide=old*strength,track=cuts*strength,shoulder=lips*strength)
