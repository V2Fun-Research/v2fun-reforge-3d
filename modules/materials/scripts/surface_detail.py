"""Compose tangent normals and color layers without projecting illumination into pigment."""
from pathlib import Path
import numpy as np
from PIL import Image
import basecolor_layers as bc

def unit(a):
    return a/np.maximum(.00001,np.sqrt(np.sum(a*a,axis=2,keepdims=True)))

def decode(raw):
    return unit(np.maximum(-1,(raw.astype('f')-128)/127))

def reorient(base,detail,weight):
    # RNM in blocks. +Z must be outward. Neutral pixels bypass conversion on output.
    for i in range(0,len(base),128):
        sl=slice(i,i+128)
        t=base[sl].copy();t[:,:,2]+=1
        d=detail[sl].copy()
        d[:,:,:2]*=-weight[sl,:,None]
        d[:,:,2]=np.maximum(.03,d[:,:,2])
        r=t*(np.sum(t*d,axis=2,keepdims=True)/np.maximum(.001,t[:,:,2:]))-d
        r[:,:,2]=np.maximum(.025,r[:,:,2])
        update=(weight[sl]>0)&((detail[sl,:,:2]!=0).any(axis=2))
        np.copyto(base[sl],unit(r),where=update[:,:,None])

def primary(s,src,f,w,h):
    key=s.get('normal')
    if key and Path(key).name!=key:raise ValueError('Normal requires a basename')
    automatic=f.stem.removesuffix('_BaseColor')+'_Normal.png'
    p=src/(key or automatic)
    if not key and not p.exists():
        return automatic,np.full((h,w,3),[128,128,255],np.uint8),None
    im=Image.open(p)
    if im.size!=(w,h) or im.mode!='RGB':raise ValueError('Expected matching RGB8 +Y primary normal')
    raw=np.asarray(im)
    if np.any(raw[:,:,2]<120):raise ValueError('Review inverted tangent normals or padding first')
    return p.stem+'.png',raw,bc.sha(p)

def base_layer(im,tiling,gain,normal,area):
    if gain==0:return
    if not 0<gain<=2:raise ValueError('Invalid library normal strength')
    rot=tiling['rot']
    if rot:im=im.transpose({90:Image.Transpose.ROTATE_270,180:Image.Transpose.ROTATE_180,270:Image.Transpose.ROTATE_90}[rot])
    a,b,w,h,phase=tiling['size']
    raw=np.asarray(im.resize((a,b),Image.Resampling.LANCZOS))
    raw=raw[(np.arange(h)+phase)%b,:][:,(np.arange(w)+3*phase)%a]
    t=decode(raw)
    # Clockwise image rotation maps +X onto -Y in tangent space.
    for _ in range(rot//90):
        x=t[:,:,0].copy();t[:,:,0]=t[:,:,1];t[:,:,1]=-x
    reorient(normal,t,gain*area)

def tint(texture,s,rich,strength,area):
    # All palette deltas in linear exposure stops. Red / blue can diverge from luma.
    for i,item in enumerate(s.get('variation_bands',[])):
        if not item.get('cause') or not set(item).issubset({'cause','cells','stops','seed'}):raise ValueError('Explain each pigment band')
        shift=np.asarray(item['stops'],dtype='f')
        if shift.shape!=(3,) or not np.all(abs(shift)<=.65):raise ValueError('Check pigment variation in stops')
        item.setdefault('seed',int(s.get('seed',0))+i*97+881)
        n=bc.noise(*area.shape,item['cells'],np.random.default_rng(item['seed']))
        n=np.tanh(n)*area*(.65+.35*rich)*strength
        texture*=np.exp2(n[:,:,None]*shift)

def get_png(folder,key,w,h):
    im=Image.open(folder/(key+'.png')).convert('RGB')
    return np.asarray(im if im.size==(w,h) else im.resize((w,h),Image.Resampling.BILINEAR))

def blood(item,mat,rgb,rough,metal,folder,key,area,normal,baseline):
    if not (item.get('zone') or mat.get('zone')):raise ValueError('Blood needs a registered footprint, even for unique UV')
    if any(x in item for x in ('stops','pigment','rough')):raise ValueError('Use the stain response controls instead of flat pigment')
    h,w=area.shape
    target=bc.lin(get_png(folder,key+'-pigment',w,h).astype('f')/255)
    state=get_png(folder,key+'-state',w,h).astype('f')/255
    amount=np.clip(state[:,:,0]*area,0,1)
    film=np.clip(state[:,:,2]*area,0,1)
    if type(item.get('coat_metal',False)) is not bool:raise ValueError('coat_metal requires a boolean')
    on_metal=(metal>.05)&(amount>.01)
    if on_metal.any() and not item.get('coat_metal',False):
        raise ValueError('Review metallic overlap and authorize dielectric coverage with coat_metal or protect it')
    if item.get('coat_metal',False):
        # Assumed surface film. Treat the optically covered fraction as dielectric.
        metal*=1-amount
    tint=np.asarray(item.get('stain_tint',[1.,1.,1.]),dtype='f')
    if tint.shape!=(3,) or not np.all((tint>=.2)&(tint<=2)):raise ValueError('Check stain_tint linear multipliers')
    wick=item['finish']['wick']
    # Retain the underlying structure more in absorbent regions, including dark cores.
    imprint=np.clip(np.mean(rgb,axis=2)/max(.015,baseline),.32,2.)
    target*=tint*(1+((.13+.54*wick)*(imprint-1))[:,:,None])
    rgb+=(target-rgb)*amount[:,:,None]
    rough+=(state[:,:,1]-rough)*np.maximum(film,amount*(.7-.41*wick))
    normal[:,:,:2]*=(1-.48*film)[:,:,None]
    normal[:]=unit(normal)
    return amount,dict(core_texels=int((amount>.78).sum()),fade_texels=int(((amount>.05)&(amount<.46)).sum()),
        film_texels=int((film>.2).sum()),over_metal=int(on_metal.sum()))

def save_normal(path,normal,raw,weight,review):
    out=np.rint(128+127*normal).clip(0,255).astype('uint8')
    for i in range(0,len(raw),128):
        sl=slice(i,i+128)
        hold=(weight[sl]<=.0001)|(np.max(abs(decode(raw[sl])-normal[sl]),axis=2)<.00001)
        np.copyto(out[sl],raw[sl],where=hold[:,:,None])
    Image.fromarray(out).save(path,compress_level=3)
    changed=int(np.any(out!=raw,axis=2).sum())
    mean=float(np.std(out[:,:,:2].astype('f')-raw[:,:,:2]))
    review.update(normal=path.name,normal_sha256=bc.sha(path),normal_changed=changed,normal_xy_delta_std=mean)
