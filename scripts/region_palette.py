"""Read-only paired ROI measurements. No asset/image edits. Python 3, Pillow, NumPy."""
import argparse, json, math
from pathlib import Path
from PIL import Image
import numpy as np
def linear(x):
    return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def encoded(x):
    return np.clip(np.where(x<=.0031308,12.92*x,1.055*np.maximum(x,0)**(1/2.4)-.055),0,1)
def stats(img, boxes):
    regions=[]
    for x0,y0,x1,y1 in boxes:
        if not (0<=x0<x1<=img.shape[1] and 0<=y0<y1<=img.shape[0]):raise ValueError('Outside reference')
        v=img[y0:y1,x0:x1,:].reshape(-1,4)
        v=v[v[:,3]>235,:3]/255
        if len(v):regions.append(v)
    if not regions:raise ValueError('No foreground samples')
    raw=np.concatenate(regions)
    y=raw@np.array([.2126,.7152,.0722])
    p10,p25,p50,p75,p90=np.quantile(y,[.1,.25,.50,.75,.9])
    center=np.median(raw[(y>=p25)&(y<=p75)],axis=0)
    return dict(rgb=np.round(center*255,2).tolist(),value=np.round(np.array([p10,p50,p90])*255,1).tolist(),count=len(y))
def read(q):
    with Image.open(q) as im:return np.asarray(im.convert('RGBA'))
def run(config,out):
    doc=json.loads(config.read_text(encoding='utf-8-sig'))
    images={k:read(config.parent/v) for k,v in doc['sources'].items()}
    result={}
    for name,reg in doc['regions'].items():
        data={k:stats(images[k],v) for k,v in reg['boxes'].items()}
        mark=reg.get('case','visible')
        if mark not in {'visible','conflict','hidden'}:raise ValueError(mark)
        w=float(reg.get('art_weight',doc.get('art_weight',.78)))
        if not .5<w<=1:raise ValueError('For visible features the original must have higher confidence.')
        if mark=='conflict' or 'cloud' not in data:w=1.
        if mark=='hidden':w=0.
        if w and 'art' not in data:raise ValueError('Need visible original evidence')
        if w<1 and 'cloud' not in data:raise ValueError('Need cloud evidence')
        # Input art is a lit image. Estimate chromaticity independently and retain an artist-set diffuse value.
        ratio=np.zeros(3)
        for key,weight in [('art',w),('cloud',1-w)]:
            if not weight:continue
            v=linear(np.array(data[key]['rgb'])/255)
            ratio+=weight*v/max(.00001,v@[.2126,.7152,.0722])
        l=float(reg['diffuse_value_srgb'])/255.
        if not .0<l<=1:raise ValueError('Diffuse value')
        hue=encoded(ratio*linear(l))
        result[name]=dict(evidence=data,art_weight=w,reference_case=mark,estimated_srgb=np.rint(hue*255).astype(int).tolist(),intent=reg.get('intent',''))
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('config',type=Path);ap.add_argument('out',type=Path)
    a=ap.parse_args()
    for k,v in run(a.config,a.out).items():print(k, v['estimated_srgb'],v['art_weight'],*[e['rgb'] for e in v['evidence'].values()])
