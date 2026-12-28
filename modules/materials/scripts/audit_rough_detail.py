"""Recompute exact lower and upper median ranks, for both toggles, from the delivered codes.
An RGB8 routing pixel carries part ID (low + high), then the role on that part.
Part ID zero is padding or uncovered background, excluded from statistics.
"""
import numpy as np
from rough_detail import middle
from contextlib import ExitStack

class Meter:
    def __init__(self):
        self.h={}
        self.changed=0
        self.valid=0
        self.raised=0
        self.lowered=0
    def feed(self,p,full,ctl,nodes):
        if p.dtype!=np.uint8 or full.dtype!=np.uint8 or p.shape!=full.shape:raise ValueError('Invalid endpoints')
        if any(a.dtype!=np.uint8 or a.shape!=p.shape+(3,) for a in (ctl,nodes)):raise ValueError('Bad detail proof')
        a=ctl[...,0]
        d=full.astype('i2')-a
        if np.any(d!=ctl[...,1].astype('i2')-p):raise ValueError('Non-additive layer / AO changed')
        if np.any((d!=0)&(ctl[...,2]==0)):raise ValueError('Unlicensed roughness change')
        code=nodes[...,0].astype('i4')+256*nodes[...,1].astype('i4')
        zone=nodes[...,2]
        if np.any((code==0)&(zone!=0)):raise ValueError('Unknown part')
        valid=code!=0
        if np.any(valid&(zone==0)&(d!=0)):raise ValueError('Protected receiver changed')
        self.raised+=int(np.count_nonzero(valid&(d>0)))
        self.lowered+=int(np.count_nonzero(valid&(d<0)))
        self.valid+=int(np.count_nonzero(valid))
        self.changed+=int(np.count_nonzero(valid&(d!=0)))
        if not valid.any():return
        parts=(code[valid]<<8)+zone[valid]
        keys,ii=np.unique(parts,return_inverse=True)
        bins=ii.reshape(-1)*256
        arrays=[np.bincount(bins+x[valid],minlength=len(keys)*256).reshape(-1,256) for x in (p,ctl[...,1],a,full)]
        hist=np.stack(arrays,axis=1)
        for k,m in zip(keys,hist):
            if k not in self.h:self.h[k]=m.copy()
            else:self.h[k]+=m
    def result(self):
        if not self.h:raise ValueError('Missing geometry pixels')
        parts={}
        for key,counts in self.h.items():
            part=int(key)>>8
            if part not in parts:parts[part]=counts.copy()
            else:parts[part]+=counts
        slot=sum(parts.values())
        def delta(h):
            levels=np.array([middle(row) for row in h],dtype='i2')
            return int(np.abs(levels[::2]-levels[1::2]).max())
        drift=max(delta(slot),max(map(delta,self.h.values())),max(map(delta,parts.values())))
        if drift:raise ValueError('Roughness centre ranks moved by '+str(drift))
        def span(h):
            m=np.searchsorted(h.cumsum(),np.array([.01,.99])*h.sum())
            return round((int(m[1])-int(m[0]))/255,5)
        ranges=[]
        for key,h in self.h.items():
            if not np.array_equal(h[2],h[3]):
                ranges.append(dict(node=int(key)>>8,zone=int(key)&255,count=int(h[2].sum()),
                    before=span(h[2]),after=span(h[3]),p50_x2=sum(middle(h[2]))))
        return dict(ok=True,texels=self.valid,changed=self.changed,raised=self.raised,lowered=self.lowered,
                    slot_p50_x2=[sum(middle(row)) for row in slot],nodes=len(parts),
                    zones=len(self.h),max_p50_drift_codes=drift,active=ranges)

def measure(ctrl,orm,detail,nodes):
    from PIL import Image
    audit=Meter()
    with ExitStack() as stack:
        images=[stack.enter_context(Image.open(x)) for x in (ctrl,orm,detail,nodes)]
        w,h=images[0].size
        if not all(im.size==(w,h) and im.mode=='RGB' for im in images):raise ValueError('Misaligned roughness mask')
        for y in range(0,h,144):
            c,o,d,n=[np.asarray(im.crop((0,y,w,min(h,y+144)))) for im in images]
            audit.feed(c[:,:,1],o[:,:,1],d,n)
    return audit.result()
