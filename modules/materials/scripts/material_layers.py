"""Paint and ferrous metal only. No UV or view-space coordinates in evaluation."""
import numpy as np

def srgb(x):
    x=np.clip(x,0,1)
    return np.where(x>.0031308,1.055*x**(1/2.4)-.055,x*12.92)
def linear(x):
    x=np.clip(x,0,1)
    return np.where(x>.04045,((x+.055)/1.055)**2.4,x/12.92)
def median_shift(rgb, measured, target, mask=1, strength=1):
    """rgb and return value are 0..1 sRGB. Reference and prior clean medians in sRGB8.
    Use medians of registered clean patches, never a raster chunk or the whole atlas."""
    a,b=np.asarray(measured,'f'),np.asarray(target,'f')
    if any(v.shape!=(3,) or not np.isfinite(v).all() or v.min()<0 or v.max()>255 for v in (a,b)) or not 0<=strength<=1:
        raise ValueError('Bad RGB medians or confidence')
    w=np.asarray(mask,'f')
    if not np.isfinite(w).all() or w.min()<0 or w.max()>1:raise ValueError('Bad material mask')
    return np.clip(rgb+(b-a)*(strength/255.)*w[...,None],0,1)

def stratify(a,p,f,mat,settings,height):
    """Linear RGB, roughness, metallic. Signed relief in metres. No effect outside envelopes."""
    from surface_bake import noise,smooth,sat
    if mat not in ('steel','coated_steel'):raise ValueError('Use a recipe for this substrate')
    kinds={'rust','wear','deposit'}
    for row in settings:
        kind=row['kind']
        c,r=(np.asarray(row[k],'f') for k in ('center','radii'))
        if kind not in kinds or any(v.shape!=(3,) or not np.isfinite(v).all() for v in [c,r]) or min(r)<=0 or not str(row.get('evidence','')).strip():
            raise ValueError('Need a physical footprint, effect and evidence')
        strength=float(row['strength']);scale=float(row['scale']);depth=float(row['depth_um'])*1.e-6
        if not (0<strength<=1 and scale>0 and depth>0 and np.isfinite(scale+depth)):raise ValueError('Bad layer dimensions')
        frame=np.asarray(row.get('frame',np.eye(3)),'f')
        if frame.shape!=(3,3) or not np.allclose(frame@frame.T,np.eye(3),atol=1.e-4):raise ValueError('Rotated local axes must be orthonormal')
        seed=int(row['seed'])
        q=(p-c)@frame.T/r
        d=(q*q).sum(1)
        ix=np.where(d<1)[0]
        if not len(ix):continue
        g=smooth((1-d[ix])/.65)*strength
        s=p[ix]
        if 'elongation' in row:
            ratio=float(row['elongation'])
            if not 1<=ratio<=80:raise ValueError('Bad layer elongation')
            s=(s-c)@frame.T/np.array([1,ratio,1],'f')
        broad=noise(s,scale,seed);mid=noise(s,scale*.31,seed+1);fine=noise(s,scale*.095,seed+2)
        flake=smooth(.54+.36*broad+.29*mid+.21*fine)
        top=smooth(.1+.47*mid+.29*fine)
        # Separate application history, pigmentation, specular response and height per state.
        al=a[ix].copy();h=height[ix].copy()
        def mix(mask,color,rough,metal,dz):
            w=sat(mask*g)
            pigment=linear(np.array(color,'f')/255.)
            al[:,:3]+=w[:,None]*(pigment-al[:,:3])
            al[:,3]+=w*(rough-al[:,3])
            if metal is not None:al[:,4]+=w*(metal-al[:,4])
            h[:]+=depth*w*dz
        if kind=='rust':
            # Stained paint outside the break. No rust-through on intact paint without evidence.
            bare=np.ones_like(g) if mat=='steel' or row.get('through') is True else f['wear'][ix]
            mix(.46*flake,[120,83,56],.69,None,.06)
            mix(bare*flake,[72,48,37],.76,.015,-.68)
            mix(bare*flake*(.46+.54*top),[148,79,43],.84,.01,.44+.19*fine)
            mix(bare*flake*smooth(.55*fine+.32*mid-.58),[47,39,33],.81,0.,-1.18)
        elif kind=='wear':
            # Burnish, exposed primer, broken paint, directional rub and incised mark.
            mix(.42+.18*mid,[165,157,131],.41,None,-.065)
            if mat=='coated_steel':mix(.73*flake,[126,113,92],.61,0.,-.42)
            if mat=='steel' or row.get('through') is True:
                mix(flake*(.35+.65*top),[134,130,124],.36,.96,-.68)
                mix(flake*top*smooth(.36+.69*fine),[184,176,165],.29,.99,-.53)
        else:
            mix(.25+flake*.57,[102,88,69],.78,.015,.31)
            mix(flake*top,[154,139,115],.86,0.,.56+.12*fine)
        a[ix]=al;height[ix]=h
    return a,height
