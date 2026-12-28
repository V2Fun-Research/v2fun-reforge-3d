"""Measure and synthesize a localized, elongated wear field independently of the UV layout.
Reference strips exclude silhouettes, text, lighting edges and adjacent fittings.
Colour input/output sRGB 0..1, roughness, metal, tangent slopes and height (m)."""
import numpy as np
from PIL import Image, ImageOps

def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)

def blur(x,n=1):
    x=np.asarray(x,'f')
    for i in range(n):
        a=np.pad(x,((1,1),(1,1)),mode='reflect')
        b=(a[:-2]+2*a[1:-1]+a[2:])*.25
        x=(b[:,:-2]+2*b[:,1:-1]+b[:,2:])*.25
    return x

def patch(path,box):
    with Image.open(path) as im:
        im=ImageOps.exif_transpose(im).convert("RGB")
        x,y,r,b=box
        if not (0<=x<r<=im.width and 0<=y<b<=im.height and min(r-x,b-y)>=8):
            raise ValueError('Need at least 8 source pixels per dimension inside the registered surface')
        return np.asarray(im.crop(box),dtype='f')

def luma(rgb):return rgb@np.array([.2126,.7152,.0722],'f')

def field_signal(rgb,axis):
    vector=np.asarray(axis,'f')
    if vector.shape!=(3,) or not np.isfinite(vector).all() or np.linalg.norm(vector)<1.e-5:
        raise ValueError('Provide observed RGB change direction')
    return rgb@vector

def summary(rgb,axis,valid=None):
    y=luma(rgb); c=field_signal(rgb,axis)
    valid=np.ones(y.shape,bool) if valid is None else valid
    if valid.shape!=y.shape or valid.mean()<.85 or min(y.shape)<8:
        raise ValueError('Too little valid surface. Re-register or use separate clean strips')
    # Ignore outliers. Do not turn an object boundary into a scratch.
    y=np.clip(y,*np.percentile(y[valid],[1,99]))
    support=blur(valid.astype('f'),3)>.999
    if support.sum()<24:raise ValueError('Too few unbroken samples')
    y[~valid]=np.median(y[valid])
    sm=blur(y,1); mid=blur(y,5); wide=blur(y,23)
    a=sm-wide
    gy,gx=np.gradient(a)
    xx,yy,xy=[np.mean(v[support]) for v in [gx*gx,gy*gy,gx*gy]]
    energy=xx+yy
    direction=float((90+.5*np.degrees(np.arctan2(2*xy,xx-yy)))%180)
    return dict(median_rgb=np.median(rgb[valid],axis=0).round(2).tolist(),
      tone=float(np.median(c[valid])),span=float(np.ptp(np.percentile(y[valid],[10,90]))),
      fine=float(np.std((y-sm)[support])),middle=float(np.std((sm-mid)[support])),
      broad=float(np.std(wide[support])),angle=direction,
      coherence=float(np.hypot(xx-yy,2*xy)/max(energy,1.e-7)))

def lookup(a,u,v):
    h,w=a.shape[:2]
    i=np.clip(u,0,1)*(w-1);j=np.clip(v,0,1)*(h-1)
    x=i.astype('i');y=j.astype('i')
    x1=np.minimum(x+1,w-1);y1=np.minimum(y+1,h-1)
    return (a[y,x]*(1-(i-x))+a[y,x1]*(i-x))*(1-(j-y))+(a[y1,x]*(1-(i-x))+a[y1,x1]*(i-x))*(j-y)

def template(art,cloud,spec):
    """Use local chroma as evidence of layer loss, with high-frequency residuals.
    Avoid reprojecting raw lighting. Use the rest-surface basis for length and direction."""
    axis=spec['axis'];fields=[]
    for rgb in [art,cloud]:
        c=field_signal(rgb,axis)
        low,high=spec['tone_limits']
        if high<=low:raise ValueError('Check pigment ordering')
        mask=smooth((blur(c,3)-low)/(high-low))
        y=luma(rgb)
        residual=np.clip(y-blur(y,7),-12.,12.)
        fields.append((mask,residual))
    return fields

def apply(a,p,settings,fields):
    """p is Nx3 in metres. Apply only to the intended material and receiver."""
    from surface_bake import noise
    origin=np.asarray(settings['origin_m'],'f')
    matrix=np.asarray(settings['frame'],'f')
    scale=np.asarray(settings['size_m'],'f')
    if matrix.shape!=(3,3) or not np.allclose(matrix@matrix.T,np.eye(3),atol=1.e-5) or not np.isfinite(matrix).all():
        raise ValueError('Specify transverse, along-travel and normal axes')
    if not np.isfinite([origin,scale]).all() or np.min(scale)<=0:raise ValueError('Positive field size required')
    q=(p-origin)@matrix.T; u,v,d=(q/scale).T
    # Fade out before the patch edge and across the support thickness.
    env=smooth(u/.12)*smooth((1-u)/.15)*smooth((v+.18)/.3)*smooth((1-v)/.29)*smooth((1-np.abs(d))/.4)
    ix=np.where(env>0)[0]
    if not len(ix):return a
    q=q[ix];u=u[ix];v=v[ix];env=env[ix]
    if "fade_u" in settings:
        start,end=settings["fade_u"]
        if not 0<=start<end<=1:raise ValueError("fade_u needs two ordered UV-independent patch fractions")
        env=env*smooth((end-u)/(end-start))
    k=settings['seed'];L=settings['wavelength_m'];stretch=settings['elongation']
    if not (L>0 and 1<=stretch<=80 and 0<settings['strength']<=1):raise ValueError('Invalid wear frequency or opacity')
    # Different correlation lengths along/across the direction of travel.
    def band(scale,ratio,seed):
        return noise(q/np.array([1.,ratio,1.],'f'),scale,k+seed)
    g=band(3.7*L,2.8,1);grain=band(.51*L,1.35,2);strip=band(L,stretch,3)
    hair=band(.34*L,stretch*1.75,4);flake=band(.72*L,2.2,5)
    def ref(i):
        w=settings.get('art_weight',.8)
        if not .5<w<=1:raise ValueError('Give visible art precedence')
        return lookup(fields[0][i],u,v)*w+lookup(fields[1][i],u,v)*(1-w)
    wear=ref(0);residual=ref(1)
    body=smooth(.105+wear*.94+.084*g+.106*strip+.072*grain)
    active=env*settings['strength']
    contact=body*active
    a1=a[ix].copy()
    def coat(mask,pigment,roughness,metallic,depth):
        w=np.clip(mask,0,1)
        a1[:,:3]+=w[:,None]*(np.asarray(pigment,'f')/255.-a1[:,:3])
        a1[:,3]+=w*(roughness-a1[:,3])
        a1[:,4]+=w*(metallic-a1[:,4])
        a1[:,7]+=depth*1e-6*w
    fog,base,oxide,burnish,pit=settings['colors']
    rough=settings['roughness'];metal=settings['metallic'];height=settings['depth_um']
    def layer(i,w,col):coat(w,col,rough[i],metal[i],height[i])
    layer(0,active*(.16+.54*wear+.12*g),fog)
    layer(1,contact,base)
    dark=smooth(.10+.31*flake+.2*grain+.16*g-.12*strip)
    layer(2,contact*dark*.375,oxide)
    stroke=smooth(-.28+.62*hair+.25*strip+.13*g)
    layer(3,contact*stroke*.185,burnish)
    chips=smooth(-.65+.55*grain+.24*g+.23*flake)
    layer(4,contact*chips*.29,pit)
    tone=np.zeros_like(u)
    for cx,cy,rx,ry,delta in settings.get('tone_patches',[]):
        if min(rx,ry)<=0 or not np.isfinite([cx,cy,rx,ry,delta]).all():raise ValueError('Invalid pigment patch')
        tone+=delta*np.exp(-((u-cx)/rx)**2-((v-cy)/ry)**2)
    a1[:,:3]+=contact[:,None]*(tone+residual*.94+g*3.75+strip*2.1+hair*1.25+grain*1.35)[:,None]/255.
    a1[:,3]+=contact*(.028*g-.032*hair+.018*flake)
    a1[:,7]+=contact*(.000009*grain-.000014*hair-.000024*strip)
    a1[:,:5]=np.clip(a1[:,:5],0,1)
    a[ix]=a1
    return a
