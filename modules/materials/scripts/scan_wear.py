"""Rank candidate rubs in corresponding local patches. Examine candidates before painting."""
from pathlib import Path
import argparse, json
import numpy as np
from PIL import Image
from wear_field import summary, patch, field_signal, blur, smooth

def scan(a,b,axis,limits):
    """Registered, same-surface RGB crops in the same orientation, art first."""
    h,w=a.shape[:2]
    if min(h,w,*b.shape[:2])<8 or not np.isfinite(limits).all() or limits[1]<=limits[0]:raise ValueError('Need usable samples and pigment limits')
    if b.shape!=a.shape:b=np.asarray(Image.fromarray(np.clip(b,0,255).astype('uint8')).resize((w,h),Image.Resampling.BOX),'f')
    def measure(crop):
        desc=summary(crop,axis)
        z=blur(field_signal(crop,axis),3)
        mask=smooth((z-limits[0])/(limits[1]-limits[0]))
        ys,xs=np.indices(z.shape)
        center=[float(np.sum(q*mask)/mask.sum()) for q in [(xs+.5)/w,(ys+.5)/h]] if mask.sum()>.01 else None
        desc.update(coverage=float(np.mean(mask>.5)),centroid=center,
                    columns=[round(float(v.mean()),4) for v in np.array_split(mask,8,axis=1)],
                    rows=[round(float(v.mean()),4) for v in np.array_split(mask,8,axis=0)])
        return desc,mask
    aa,ma=measure(a);bb,mb=measure(b)
    union=np.maximum(ma,mb).sum()
    result=dict(art=aa,cloud=bb,overlap=float(np.minimum(ma,mb).sum()/union) if union>.01 else None,candidates=[])
    # Evaluate overlapping windows. Keep an art-only candidate even if the cloud reconstruction lost it.
    d=max(8,min(h,w)//3)
    def steps(n):return sorted({*range(0,n-d+1,max(4,d//2)),n-d})
    for y in steps(h):
        for x in steps(w):
            sl=np.s_[y:y+d,x:x+d]
            mass=float(ma[sl].mean())
            if mass<.2:continue
            m=summary(a[sl],axis)
            if m['fine']<.5 or m['middle']<.35:continue
            c=summary(b[sl],axis);agreement=abs((m['angle']-c['angle']+90)%180-90)
            score=mass*np.sqrt(m['fine']*m['middle'])*(.35+m['coherence'])
            result['candidates'].append(dict(local_box=[x,y,x+d,y+d],score=float(score),art_angle=m['angle'],
                 fine=m['fine'],middle=m['middle'],coherence=m['coherence'],cloud_coverage=float(mb[sl].mean()),
                 angle_delta=agreement,paired=bool(mb[sl].mean()>.2 and min(m['coherence'],c['coherence'])>.14 and agreement<=25)))
    result['candidates'].sort(key=lambda r:-r['score'])
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('art',type=Path);ap.add_argument('cloud',type=Path)
    ap.add_argument('--art-box',type=int,nargs=4,required=True);ap.add_argument('--cloud-box',type=int,nargs=4,required=True)
    ap.add_argument('--axis',type=float,nargs=3,required=True);ap.add_argument('--limits',type=float,nargs=2,required=True)
    opts=ap.parse_args()
    result=scan(patch(opts.art,opts.art_box),patch(opts.cloud,opts.cloud_box),opts.axis,opts.limits)
    print(json.dumps(result,indent=2,allow_nan=False))
