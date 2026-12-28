"""Read-only study of annotated regions on PBR sheets or separate maps. Pixel codes describe the supplied image, not shader parameters."""
from pathlib import Path
import sys,json,math
import numpy as np
from PIL import Image, ImageFilter
def percentile(a):
    return np.round(np.percentile(a,[10,50,90]),2).tolist()
def corr(x,y):
    a=x.astype(float).ravel();b=y.astype(float).ravel()
    if a.std()<1 or b.std()<1:return None
    return round(float(np.corrcoef(a,b)[0,1]),3)
def metrics(im):
    x=np.asarray(im.convert('RGB'),dtype='f')
    y=np.asarray(im.convert('L'),dtype='f')
    d=[np.abs(np.diff(y,axis=k)).mean() for k in [0,1]]
    gy,gx=np.gradient(y)
    xx,yy,xy=[float(np.mean(q)) for q in (gx*gx,gy*gy,gx*gy)]
    coherence=math.hypot(xx-yy,2*xy)/max(1e-8,xx+yy)
    axis=(math.degrees(math.atan2(2*xy,xx-yy))/2+90)%180 if coherence>.08 and (xx+yy)>1 else None
    radius=max(1,min(im.size)/10)
    low=np.array(im.convert('L').filter(ImageFilter.GaussianBlur(radius)),dtype='f')
    return dict(axis_degrees_clockwise=None if axis is None else round(axis,1),directionality=round(coherence,3),rgb_median=np.round(np.median(x,axis=(0,1)),2).tolist(),luma_codes=percentile(y),
        red_minus_blue=percentile(x[:,:,0]-x[:,:,2]),large=percentile(low),
        high_std=round(float(np.std(y-low)),2),vertical_step=round(float(d[0]),3),horizontal_step=round(float(d[1]),3)),y
def run(cfg,base):
    imgs={k:Image.open(base/p) for k,p in cfg['sources'].items()}
    result=dict(note='Display-space codes 0..255, P10/P50/P90. The box coordinates and registrations are manual. No physical values inferred.',regions={})
    for reg in cfg['regions']:
        record=dict(comment=reg.get('note',''),channels={},registered_pairs={})
        planes={}
        for key,(src,x,y,x1,y1) in reg['boxes'].items():
            im=imgs[src]
            if not(0<=x<x1<=im.width and 0<=y<y1<=im.height and x1-x>2 and y1-y>2):raise ValueError('Bad box '+key)
            stats,z=metrics(im.crop((x,y,x1,y1)))
            record['channels'][key]=dict(source=src,box=[x,y,x1,y1],**stats)
            planes[key]=z
        for first,second in reg.get('registered',[]):
            a,b=planes[first],planes[second]
            if a.shape!=b.shape:raise ValueError('Registered shapes differ')
            record['registered_pairs'][first+'_'+second]=corr(a,b)
        result['regions'][reg['name']]=record
    return result
if __name__=='__main__':
    f,out=map(Path,sys.argv[1:])
    res=run(json.loads(f.read_text(encoding='utf-8-sig')),f.parent)
    out.write_text(json.dumps(res,indent=2,ensure_ascii=False),encoding='utf-8')
    for k,r in res['regions'].items():
        print(k,*[(n,v['rgb_median'],v['luma_codes'],v['vertical_step'],v['horizontal_step']) for n,v in r['channels'].items()],r['registered_pairs'])
