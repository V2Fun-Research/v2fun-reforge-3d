"""Metric distance to bona fide convex transitions in a static mesh.
No UV coordinates. Signed dihedrals, independent of a planar face's triangulation.
"""
import numpy as np

def normalized(x):
    return x / np.maximum(1.e-15, np.linalg.norm(x, axis=1, keepdims=True))

def convex_segments(positions, triangles, orientation=1, threshold=.044):
    """Extract shared, consistently wound ridges, ignoring nonmanifold or flat cuts.
    The two faces must agree on the winding. Reflections invert the sign.
    """
    p=np.asarray(positions,'d')
    t=np.asarray(triangles)
    if p.ndim!=2 or p.shape[1]!=3 or t.ndim!=2 or t.shape[1]!=3 or t.dtype.kind not in 'iu' or not np.isfinite(p).all():
        raise ValueError('Expected metric positions and triangle indices')
    if orientation not in (-1,1) or (t.size and (t.max()>=len(p) or t.min()<0)):raise ValueError('Invalid orientation or topology')
    if not 0.<threshold<1.:raise ValueError('Supply a positive ridge threshold in radians')
    a,b,c=p[t].transpose(1,0,2)
    raw=np.cross(b-a,c-a)
    ok=np.linalg.norm(raw,axis=1)>1.e-14
    n=normalized(raw)*orientation
    i=t.ravel().astype(np.int64);j=t[:,[1,2,0]].ravel().astype(np.int64)
    code=np.minimum(i,j)*max(1,len(p))+np.maximum(i,j)
    order=np.argsort(code,kind='stable')
    code=code[order]
    pairs=np.nonzero(code[:-1]==code[1:])[0]
    first=order[pairs];second=order[pairs+1]
    keep=(i[first]==j[second])&(i[second]==j[first])&ok[first//3]&ok[second//3]
    if len(pairs)>1:
        # Drop every incidence if an edge has >2 triangles, even if two agree.
        consecutive=np.diff(pairs)==1
        keep[:-1]&=~consecutive
        keep[1:]&=~consecutive
    first=first[keep];second=second[keep]
    u=n[first//3];v=n[second//3]
    edge=np.column_stack((i[first],j[first]))
    tangent=normalized(p[edge[:,1]]-p[edge[:,0]])
    sine=np.sum(np.cross(u,v)*tangent,axis=1)*orientation
    cosine=np.sum(u*v,axis=1)
    angle=np.arctan2(sine,cosine)
    keep=(angle>=threshold)&(cosine>-.965)
    return edge[keep],normalized(u[keep]+v[keep]),angle[keep]

class MetricBends:
    """One BVH for all islands on a receiving part. The micron-thin search
    strips exist only in the accelerator, never in a scene or exported model.
    """
    def __init__(self,p,t,sign=1):
        from mathutils.bvhtree import BVHTree
        edges,bisector,angle=convex_segments(p,t,sign)
        self.tree=None
        if not len(edges):return
        p0,p1=np.asarray(p,'d')[edges].transpose(1,0,2)
        self.bisector=bisector.astype('f')
        # Rounding may split a right angle over several adjacent surfaces.
        self.bias=np.minimum(1.,np.maximum(0.,(angle-.044)/.26)**.63).astype('f')
        offset=bisector*min(3.e-6,max(.4e-6,np.ptp(p,axis=0).max()*5e-6))
        v=np.stack((p0-offset,p1-offset,p1+offset,p0+offset),axis=1).reshape(-1,3)
        q=np.arange(len(v),dtype='i').reshape(-1,4)
        faces=q[:,[0,1,2,0,2,3]].reshape(-1,3)
        self.tree=BVHTree.FromPolygons(v.tolist(),faces.tolist(),all_triangles=True)
    def sample(self,p,n,width):
        out=np.zeros(len(p),'f')
        if not self.tree or width<=0 or not len(p):return out
        closest=self.tree.find_nearest
        dist=float(width)
        # A candidate on the back of a thin plate must not stain the front face.
        hits=[(k,h[2]//2,h[3]) for k,loc in enumerate(p.tolist())
              if (h:=closest(loc,dist))[2] is not None]
        if hits:
            k,h,r=zip(*hits)
            k=np.asarray(k);h=np.asarray(h)
            a=np.clip(1.-np.asarray(r,'f')/width,0,1)
            b=np.clip((np.sum(self.bisector[h]*n[k],axis=1)-.035)/.53,0,1)
            out[k]=a*a*(3.-2.*a)*b*b*(3.-2.*b)*self.bias[h]
        return out
