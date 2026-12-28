"""Collect object-space signed evidence across every raster chunk before adjusting a slot."""
import numpy as np
import hashlib
import rough_detail as rd

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

class Capture:
    def __init__(self,size):
        self.node=np.zeros(size,'u2')
        self.zone=np.zeros(size,'u1')
        self.signal=np.zeros(size,'f')
        self.profiles={}
        self.names={}

    def take(self,ids,*,node,name,profile,signal=None,protected=0.,seated=0.,sliding=0.,fold=0.):
        if not 1<=node<=65535 or node!=int(node) or profile not in rd.LIMITS:
            raise ValueError('Invalid node or material profile')
        if self.profiles.setdefault(node,profile)!=profile or self.names.setdefault(node,name)!=name:
            raise ValueError('Changing part identity across batches')
        if (self.node[ids]!=0).any():raise ValueError('Overlapping texel owners')
        self.node[ids]=node
        if profile=='protected' or signal is None:return
        signed=np.asarray(signal)
        if signed.shape!=ids.shape or not np.isfinite(signed).all():raise ValueError('Registered signed signal needed')
        for val in (protected,seated,sliding,fold):
            t=np.asarray(val)
            if not np.isfinite(t).all() or t.min(initial=0)<0 or t.max(initial=0)>1:raise ValueError('Invalid role mask')
        block=np.asarray(protected)>0
        moving=np.asarray(sliding)>.06
        seat=np.asarray(seated)>.06
        crease=np.asarray(fold)>.09
        # Finishes can overlap at a hinge. Avoid assigning a dry oxidized
        # response to the path of a sliding pair. Keep edge labels pristine.
        self.zone[ids]=np.where(block,0,np.where(moving,3,np.where(seat,2,np.where(crease,4,1))))
        self.signal[ids]=np.where(block,0.,np.where(moving,np.minimum(signed,0.),signed)).clip(-1.,1.)

    def finish(self,base,active,**opts):
        if not self.node.all():raise ValueError('Unclassified covered texels')
        r=rd.apply(base,active,self.node,self.zone,self.profiles,signal=self.signal,**opts)
        r.stats['parts']={k:{'name':v,'profile':self.profiles[k]} for k,v in self.names.items()}
        return r

def evidence(root,name):
    rec={}
    for key,suffix in [('detail','Rough_Detail'),('nodes','Rough_Nodes')]:
        p=root/'Textures'/'Controls'/(name+'_'+suffix+'.png')
        rec[key]=p.relative_to(root).as_posix()
        rec[key+'_sha256']=digest(p)
    return rec

def algorithm(span=.5,strength=1.):
    from pathlib import Path
    return dict(schema='rough-detail-v1',**rd.settings(span,strength),
                algorithm_sha256=digest(Path(rd.__file__)),capture_sha256=digest(Path(__file__)))
