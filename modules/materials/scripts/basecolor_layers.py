"""Build authored Base Color layers. Python 3, Pillow, NumPy. Inputs are sRGB PBR maps, never shaded photographs."""
from pathlib import Path
import argparse,json,hashlib,math
import numpy as np
from PIL import Image,ImageFilter

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def lin(x):
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def srgb(x):
    x=np.clip(x,0,1)
    return np.where(x<=.0031308,12.92*x,1.055*x**(1/2.4)-.055)
def blur(a,r,tile):
    if r<=0:return a
    n=int(np.ceil(3*r)) if tile else 0
    b=np.pad(a,n,mode='wrap') if n else a
    b=np.array(Image.fromarray(b).filter(ImageFilter.GaussianBlur(r)))
    return b[n:-n,n:-n] if n else b
def metrics(img,radii,valid,tile):
    y=np.array(img.convert('L'))
    mid,wide=[filtered(y,r,tile,valid) for r in radii]
    def stats(x):
        q=x[valid]
        return [round(float(z),3) for z in [*np.percentile(q,[10,50,90]),q.std()]]
    a=np.array(img.convert('RGB'),dtype=np.int16)
    return dict(field=stats(wide),meso=stats(mid-wide),micro=stats(y-mid),red_minus_blue=stats(a[:,:,0]-a[:,:,2]))
def noise(h,w,cells,rng):
    x,y=(int(c) for c in cells)
    if not(1<=x<=4096 and 1<=y<=4096):raise ValueError('Check cell counts')
    g=rng.standard_normal((y,x),dtype='f')
    # Interpolate from wrapped neighbors for periodic UVs.
    src=Image.fromarray(np.pad(g,2,mode='wrap'))
    return np.array(src.resize((w,h),Image.Resampling.BICUBIC,box=(2,2,x+2,y+2)),dtype='f')
def mask(data,w,h,root,tile):
    if isinstance(data,str):
        im=Image.open(root/data).convert('L')
        if im.size!=(w,h):raise ValueError('Mask must use the same original UV resolution')
        return np.asarray(im,dtype='f')/255
    if not data:return np.ones((h,w),'f')
    u=(np.arange(w,dtype='f')+.5)/w
    v=1-(np.arange(h,dtype='f')[:,None]+.5)/h
    m=np.zeros((h,w),'f')
    for spot in data:
        cx,cy,rx,ry,angle,opacity=spot
        if rx<=0 or ry<=0 or not 0<=opacity<=1:raise ValueError('Check stroke')
        dx=u-cx;dy=v-cy
        if tile:dx-=np.round(dx);dy-=np.round(dy)
        a=math.radians(angle);co=math.cos(a);si=math.sin(a)
        q=((dx*co+dy*si)/rx)**2+((dy*co-dx*si)/ry)**2
        np.maximum(m,opacity*np.exp(-q),out=m)
    return m
def filtered(y,r,tile,allowed):
    if allowed.all():return blur(y,r,tile).astype('f')
    den=blur(allowed.astype('uint8')*255,r,tile).astype('f')
    num=blur(np.where(allowed,y,0).astype('uint8'),r,tile).astype('f')
    return np.where(den>8,255*num/np.maximum(den,1),y)

def render(name,s,src,dst,root):
    path=src/s['file']
    im=Image.open(path)
    if im.mode not in ('RGB','RGBA') or im.format not in ('PNG','JPEG'):raise ValueError('Use standard sRGB PNG or JPEG maps.')
    w,h=im.size
    if w*h>33554432:raise ValueError('Use tiled processing for larger maps')
    if not s.get('evidence'):raise ValueError('Explain the reference and material for '+name)
    rgba=np.array(im.convert('RGBA'))
    allowed=(rgba[:,:,3]>0)
    if s.get('protect'):allowed&=mask(s['protect'],w,h,root,False)<.5
    if not allowed.any():raise ValueError('No editable surface')
    radii=s.get('radii',[2,max(4,min(w,h)*.03)])
    if not 0<radii[0]<radii[1]<min(w,h)*.4:raise ValueError('Check band widths in texels')
    tile=bool(s.get('periodic',False))
    report=dict(source_file=path.name,evidence=s['evidence'],source_sha256=sha(path),radii=radii,statistics=['p10','p50','p90','std'],before=metrics(im,radii,allowed,tile),layers=[])
    original=np.asarray(im.convert('RGB'),dtype='f')/255
    # Perceptual residuals keep the original weave/engraving. Use linear light for pigment mixing.
    raw=np.asarray(im.convert('L'))
    middle,wide=[filtered(raw,r,tile,allowed) for r in radii]
    factors=s.get('gains',[1,1,1])
    if len(factors)!=3 or any(not 0<=g<=3 for g in factors):raise ValueError('Check band gains')
    residual=((wide-np.median(wide[allowed]))*(factors[0]-1)+(middle-wide)*(factors[1]-1)+(raw-middle)*(factors[2]-1))/255
    rgb=lin(np.clip(original+residual[:,:,None],0,1))
    rng=np.random.default_rng(s.get('seed',0))
    for li,layer in enumerate(s.get('layers',[])):
        if not layer.get('cause'):raise ValueError('Each layer needs a cause')
        if set(layer)-{'cause','mask','cells','amount','pigment','opacity','grain','breakup','tail','seed','exclude','save_mask'}:raise ValueError('Unknown layer property')
        weight=mask(layer.get('mask'),w,h,root,tile)
        if layer.get('exclude'):weight*=1-mask(layer['exclude'],w,h,root,tile)
        if 'cells' in layer:
            n=noise(h,w,layer['cells'],np.random.default_rng(layer['seed']) if 'seed' in layer else rng)
            if 'tail' in layer:
                cut,rolloff=layer['tail']
                if not rolloff>0:raise ValueError('Positive rolloff required')
                a=np.clip((n-cut)/rolloff,0,1)
                weight*=a*a*(3-2*a)
            else:weight*=np.clip(1+layer.get('breakup',.3)*n,0,2)
        if 'grain' in layer:weight*=np.clip(1+layer['grain']*(raw-middle)/32,0,1.75)
        weight=np.clip(weight*layer.get('opacity',1),0,1)
        weight[~allowed]=0
        if np.max(weight)<.001:raise ValueError('Empty layer '+layer['cause'])
        if layer.get('save_mask'):
            if Path(layer['save_mask']).name!=layer['save_mask'] or not layer['save_mask'].endswith('.png'):raise ValueError('Use a PNG basename')
            md=dst/'coverage';md.mkdir(exist_ok=True)
            mf=md/layer['save_mask']
            if mf.exists():raise FileExistsError(mf)
            Image.fromarray(np.rint(weight*255).astype('uint8')).save(mf)
        if 'pigment' in layer and 'amount' in layer:raise ValueError('Choose one response per layer')
        if 'pigment' in layer:
            target=lin(np.array(layer['pigment'],dtype='f')/255)
            if target.shape!=(3,) or np.min(target)<0 or np.max(target)>1:raise ValueError('sRGB pigment range')
            rgb+=(target-rgb)*weight[:,:,None]
        else:
            stops=np.asarray(layer['amount'],dtype='f')
            if stops.shape!=(3,) or np.max(abs(stops))>3:raise ValueError('Use three RGB stop offsets')
            rgb*=np.exp2(weight[:,:,None]*stops)
        report['layers'].append(dict(cause=layer['cause'],coverage=float(np.mean(weight[allowed]>.05)),mean=float(weight[allowed].mean()),peak=float(weight.max())))
    if not np.all(np.isfinite(rgb)):raise ValueError('Invalid channel values')
    report['linear_clip_fraction']=float(np.mean((np.max(rgb,axis=2)>1)&allowed))
    pixels=np.rint(srgb(rgb)*255).astype('uint8')
    pixels[~allowed]=rgba[~allowed,:3]
    after=Image.fromarray(pixels)
    if im.mode=='RGBA':after.putalpha(Image.fromarray(rgba[:,:,3]))
    filename=path.stem+'.png'
    fn=dst/filename
    if fn.exists():raise FileExistsError(fn)
    after.save(fn,compress_level=4)
    report.update(after=metrics(after,radii,allowed,tile),file=filename,sha256=sha(fn),
        average_rgb_change=round(float(np.abs(pixels.astype('f')-rgba[:,:,:3])[allowed].mean()),3),
        protected_pixels=int((~allowed).sum()))
    return report
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for x in ['recipe','source','dest']:ap.add_argument(x,type=Path)
    a=ap.parse_args()
    cfg=json.loads(a.recipe.read_text(encoding='utf-8-sig'))
    if a.dest.resolve()==a.source.resolve():raise ValueError('Always use a separate output')
    a.dest.mkdir(parents=True,exist_ok=True)
    reports={}
    for name,s in cfg['materials'].items():
        if Path(s['file']).name!=s['file']:raise ValueError('file is a basename')
        reports[name]=render(name,s,a.source,a.dest,a.recipe.parent)
        print(name,reports[name]['average_rgb_change'],flush=True)
    if not reports:raise ValueError('Empty recipe')
    (a.dest/'basecolor.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__':main()
