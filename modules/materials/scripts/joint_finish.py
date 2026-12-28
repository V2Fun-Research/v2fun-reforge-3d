"""Local annular seating marks on explicitly approved receiving surfaces.
Inputs are in a shared rest frame, never UV. Not a baked contact shadow.
"""
import numpy as np
from surface_bake import smooth, unit, dot, noise

def apply(result, coords, rings, seed=15, *, pigment_linear=(.075,.046,.024), dry_roughness=.81, response=.46, buildup_m=.000012):
    """surface_bake.finish output (sRGB, R, M, slope U/V, height) and same-row loop frames.
    Limit each call to a reviewed pair of receivers. Radius, falloff and axial reach in metres.
    """
    if not rings: return result
    if result.shape!=(len(coords),8) or coords.shape[1]<10:raise ValueError('Missing physical frame or channels')
    tint=np.asarray(pigment_linear,float)
    if (tint.shape!=(3,) or not np.isfinite([*tint,dry_roughness,response,buildup_m]).all() or
        np.any(tint<0) or np.any(tint>1) or not 0<=dry_roughness<=1 or not 0<=response<=1 or buildup_m<0):
        raise ValueError('Review pigment and physical response')
    out=result.copy()
    p=coords[:,:3]
    n=unit(coords[:,3:6])
    best=np.zeros(len(p),'f')
    for ring in rings:
        c=np.asarray(ring['center'],float);v=np.asarray(ring['axis'],float)
        r,w,h=[float(ring[k]) for k in ('radius','width','reach')]
        strength=float(ring['strength'])
        if (c.shape!=(3,) or v.shape!=(3,) or not np.isfinite([*c,*v,r,w,h,strength]).all() or
            np.linalg.norm(v)<1.e-9 or min(r,w,h)<=0 or not 0<=strength<=1 or not ring.get('evidence','').strip()):
            raise ValueError('Need a calibrated contact, orientation and physical range')
        v=v/np.linalg.norm(v)
        ids=np.flatnonzero(np.all(abs(p-c)<r+w+h,axis=1))
        if not len(ids):continue
        delta=p[ids]-c
        a=delta@v
        radial=np.linalg.norm(delta-a[:,None]*v,axis=1)
        mask=smooth(1-abs(a)/h)*smooth(1-abs(radial-r)/w)
        # Reject the hidden back of a thin shell, retain the vertical socket wall.
        mask*=smooth((n[ids]@v+.38)/.49)
        grain=noise(p[ids],w*.44,seed+11)
        clusters=noise(p[ids],w*1.6,seed)
        best[ids]=np.maximum(best[ids],mask*strength*np.clip(.72+.32*clusters+.21*grain,.1,1.25))
    # Thin dielectric pigment only: no conductor transfer or cavity multiplication.
    w=np.clip(best,0,1)
    color=out[:,:3]
    linear=np.where(color<=.04045,color/12.92,((color+.055)/1.055)**2.4)
    linear=linear*(1-w[:,None])+tint*w[:,None]
    s=np.where(linear<=.0031308,linear*12.92,1.055*linear**(1/2.4)-.055)
    out[:,:3]=np.where(w[:,None]>0,s,color)
    out[:,3]+=(dry_roughness-out[:,3])*w*response
    out[:,4]*=1-w
    out[:,7]+=w*buildup_m
    return out
