"""Local, median-locked perceptual roughness. Both input endpoints are immutable.
No image coordinates are used. Supply one slot, physical part IDs, response zones
and a registered signed detail source. Thin post-assembly adapters live separately.
"""
import numpy as np
from typing import NamedTuple

SPAN=.50
# Envelope for new details only, and maximum admissible *total* span. Art defaults.
LIMITS=dict(paint=(.16,.93,.50),metal=(.11,.91,.50),stone=(.36,.97,.44),
            wood=(.24,.96,.47),textile=(.56,.98,.26),leather=(.28,.94,.44),
            rubber=(.29,.95,.30),ceramic=(.16,.88,.38),neutral=(.23,.93,.32),
            protected=(0.,1.,0.))
class Result(NamedTuple):
    roughness:np.ndarray
    control:np.ndarray
    routing:np.ndarray
    stats:dict

def settings(span=SPAN,strength=1.):
    for x,cap in ((span,.5),(strength,1.)):
        if type(x) not in (int,float) or not 0<=x<=cap:raise ValueError('span must be 0..0.5 and strength 0..1')
    return dict(span=float(span),strength=float(strength))

def hist(v):
    return np.bincount(v,minlength=256)

def middle(h):
    n=int(h.sum())
    if n==0:raise ValueError('Empty median population')
    lo,hi=np.searchsorted(h.cumsum(),[(n-1)//2+1,n//2+1])
    return int(lo),int(hi)

def split(values):
    """Index complete populations once, independent of atlas layout and chipping density."""
    idx=np.argsort(values,kind='stable')
    start=0
    for value,count in enumerate(np.bincount(values)):
        if count:
            yield value,idx[start:start+count]
            start+=count

def _span(g):
    if not g.size:return None
    c=hist(g).cumsum()
    lo,hi=np.searchsorted(c,[.01*g.size,.99*g.size])
    return round((int(hi)-int(lo))/255,5)

def _gate(v,a,b):
    t=np.clip((v-a)/(b-a),0,1)
    return t*t*(3.-2.*t)

def _limits(a,core,signal):
    # Quantized plateaus can legitimately carry a single scratch. Only release
    # tied codes when even *all* potential events leave both central ranks intact.
    lo,hi=core
    if lo!=hi or signal is None:return (lo,hi,False,False)
    spare=(len(a)-1)//2
    equal=a==lo
    down=np.count_nonzero(a<lo)+np.count_nonzero(equal & (signal<0))<=spare
    up=np.count_nonzero(a>hi)+np.count_nonzero(equal & (signal>0))<=spare
    return lo,hi,down,up

def _preserve(g,d,centres):
    # Between the two centre ranks it is safe to move neither. A value outside
    # may move up to, never through, its nearest centre rank. No mean correction.
    for lo,hi,down,up in centres:
        low=g<lo
        high=g>hi
        d=np.where(low,np.minimum(d,lo-g),np.where(high,np.maximum(d,hi-g),np.where(d<0,d if down else 0,d if up else 0)))
    return d

def apply(prior,approved,node,zone,profiles,*,signal=None,span=SPAN,strength=1.):
    """Process a complete slot, never individual UV islands or raster batches.
    prior = G0, approved = G after AO. zone 0 = protected, node 0 = uncovered.
    signal is optional signed physical evidence in [-1,1]. Negative = polished
    cut, positive = pit/oxidation. Use None only on already textured zones.
    Returns G1+D, RGB=(G1,G0+D,support), RGB=(node_lo,node_hi,zone).
    """
    cfg=settings(span,strength)
    shape=prior.shape
    if any(a.shape!=shape for a in (approved,node,zone)) or any(a.dtype!=np.uint8 for a in (prior,approved,zone)):
        raise ValueError('Aligned RGB8 endpoints and byte response classes required')
    if node.dtype.kind not in 'iu' or node.min(initial=0)<0 or node.max(initial=0)>65535 or not node.any():
        raise ValueError('Expected real part IDs in [1,65535], zero reserved for empty samples')
    if np.any((node==0)&(zone>0)):raise ValueError('Unregistered events')
    if signal is not None:
        if signal.shape!=shape or signal.dtype.kind!='f' or not np.isfinite(signal).all() or (np.abs(signal)>1).any():
            raise ValueError('Signed evidence must be finite in [-1,1]')
        signal=signal.ravel()
    p,g,n,z=(x.ravel() for x in (prior,approved,node,zone))
    out=g.copy()
    ctl=np.empty((g.size,3),'u1')
    ctl[:,0]=g;ctl[:,1]=p;ctl[:,2]=0
    routing=np.empty_like(ctl)
    routing[:,0]=n&255;routing[:,1]=n>>8;routing[:,2]=z
    slot=[middle(hist(a[n>0])) for a in (p,g)]
    whole=[_limits(a[n>0],c,None if signal is None else signal[n>0]) for a,c in zip((p,g),slot)]
    stats=dict(schema='rough-detail-v1',**cfg,nodes=0,zones=0,eligible=0,rougher=0,smoother=0,
               texels=int(np.count_nonzero(n)),p50_x2=[sum(v) for v in slot],active=[])
    for key,ids in split(n):
        if key==0:continue
        if key not in profiles or profiles[key] not in LIMITS:raise ValueError('Missing material profile for node '+str(key))
        stats['nodes']+=1
        low,high,cap=LIMITS[profiles[key]]
        amount=min(cap,span)
        part=[middle(hist(a[ids])) for a in (p,g)]
        parent=[_limits(a[ids],c,None if signal is None else signal[ids]) for a,c in zip((p,g),part)]
        for region,ii in split(z[ids]):
            stats['zones']+=1
            if not (region and strength and amount) or len(ii)<32:continue
            samples=ids[ii]
            stats['eligible']+=len(samples)
            ph,gh=hist(p[samples]),hist(g[samples])
            pc,gc=middle(ph),middle(gh)
            centre=.5*sum(gc)
            # No automatic movement into a new finish for exceptional materials.
            if not (low*255<centre<high*255):continue
            width=round(255*amount)
            bottom=max(int(np.ceil(low*255)),min(int(np.floor(high*255))-width,int(round(centre-width*.5))))
            top=min(int(np.floor(high*255)),bottom+width)
            # Measure tails on the unmodified signal. AO has no role in finding scratches.
            floors=np.searchsorted(ph.cumsum(),np.array([.012,.11,.89,.988])*len(samples))
            center0=.5*sum(pc)
            cuts=[max(3.,center0-floors[1]),max(3.,floors[2]-center0)]
            peak=[max(cuts[0]+4.,center0-floors[0]),max(cuts[1]+4.,floors[3]-center0)]
            sub=[_limits(a[samples],c,None if signal is None else signal[samples]) for a,c in zip((p,g),(pc,gc))]
            before=0
            for start in range(0,len(samples),196608):
                k=samples[start:start+196608]
                prior16=p[k].astype('i2')
                active16=g[k].astype('i2')
                residual=prior16.astype('f')-center0
                hi=_gate(residual,cuts[1],peak[1])
                lo=_gate(-residual,cuts[0],peak[0])
                if signal is not None:
                    # The signed mask is a prerequisite. An arbitrary shadow, AO
                    # trough, bright logo or UV margin cannot seed detail.
                    evidence=signal[k]
                    hi=np.maximum(hi*_gate(evidence,.015,.23),_gate(evidence,.47,.97))
                    lo=np.maximum(lo*_gate(-evidence,.015,.23),_gate(-evidence,.47,.97))
                # Only widen tails. Existing wider variation is never compressed.
                desired=hi*np.maximum(0,top-active16)-lo*np.maximum(0,active16-bottom)
                d=np.rint(desired*strength).astype('i2')
                # Same integer delta is applied before and after AO. Lock both
                # medians at material, node, and sub-node scales simultaneously.
                d=_preserve(prior16,d,[whole[0],parent[0],sub[0]])
                d=_preserve(active16,d,[whole[1],parent[1],sub[1]])
                d=np.maximum(d,np.minimum(0,int(np.ceil(low*255))-np.minimum(prior16,active16)))
                d=np.minimum(d,np.maximum(0,int(np.floor(high*255))-np.maximum(prior16,active16)))
                out[k]=active16+d
                ctl[k,1]=prior16+d
                ctl[k,2]=np.rint(255*np.maximum(hi,lo)).astype('u1')
                if np.any((d!=0)&(ctl[k,2]==0)):raise ValueError('Unsupported motion')
                stats['rougher']+=int(np.sum(d>0))
                stats['smoother']+=int(np.sum(d<0))
                before+=int(np.count_nonzero(d))
            if before:
                if middle(hist(ctl[samples,1]))!=pc or middle(hist(out[samples]))!=gc:raise ValueError('Zone drift')
                stats['active'].append(dict(node=int(key),zone=int(region),count=int(len(samples)),changed=before,
                    profile=profiles[key],p50_x2=sum(gc),target=round(width/255,5),
                    before=_span(g[samples]),after=_span(out[samples])))
        if any(middle(hist(a[ids]))!=b for a,b in zip((ctl[:,1],out),part)):raise ValueError('Node drift')
    if any(middle(hist(a[n>0]))!=b for a,b in zip((ctl[:,1],out),slot)):raise ValueError('Material drift')
    return Result(out.reshape(shape),ctl.reshape(shape+(3,)),routing.reshape(shape+(3,)),stats)
