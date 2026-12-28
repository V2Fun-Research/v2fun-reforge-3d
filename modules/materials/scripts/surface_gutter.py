"""Pair texels on both copies of a technical seam. Opt in per continuous roughness surface.
Requires one shared, disjoint UV response atlas and the matching uncompressed static GLB.
Never use on layered materials, draw order boundaries, separate sheets or genuine finish changes.
"""
import numpy as np
from audit_surface_uv import read
def pairs(file,names,uv_set=1):
    doc,acc,_,_=read(file);result=[]
    for node in doc['nodes']:
        if 'mesh' not in node or node.get('name') not in names:continue
        parts=doc['meshes'][node['mesh']]['primitives']
        if len(parts)!=1:raise ValueError('Choose a single finish per mesh')
        q=parts[0]
        if q.get('mode',4)!=4 or 'targets' in q or 'skin' in node:raise ValueError('Static triangles only')
        mr=doc['materials'][q['material']]['pbrMetallicRoughness']['metallicRoughnessTexture']
        if mr.get('texCoord',0)!=uv_set or 'extensions' in mr:raise ValueError('Wrong assembly UV set')
        a=q['attributes'];raw=acc(a['POSITION']);uv=acc(a['TEXCOORD_'+str(uv_set)])
        _,v=np.unique(raw,axis=0,return_inverse=True)
        t=acc(q['indices']).reshape(-1,3)
        edges=np.stack([t,np.roll(t,-1,axis=1)],2).reshape(-1,2)
        verts=v.ravel()[edges]
        _,part,n=np.unique(np.sort(verts,axis=1),axis=0,return_inverse=True,return_counts=True)
        part=part.ravel()
        ok=np.flatnonzero((n[part]==2)&(verts[:,0]!=verts[:,1]))
        l,r=ok[np.argsort(part[ok])].reshape(-1,2).T
        x=uv[edges[l]];y=uv[edges[r][:,::-1]]
        match=(verts[l,0]==verts[r,1]) & (abs(x-y).max(axis=(1,2))>1.e-6)
        if match.any():result.append(np.stack((x[match],y[match]),1))
    if not result:raise ValueError('No eligible pairs')
    return np.concatenate(result)

def limit_jump(maps,segments,limit=.083,iterations=3):
    """Project paired bilinear residuals onto only green taps, with a bounded correction.
    Re-evaluate against the same spatial edges. Do not smooth across the rest of the texture.
    """
    h,w=maps.shape[:2]
    if not 0<limit<=.3 or not 0<iterations<=12:raise ValueError('Check limits')
    seg=segments*np.array([w,h],dtype='f')
    count=np.maximum(1,np.ceil(np.linalg.norm(seg[:,:,1]-seg[:,:,0],axis=2).max(1)*1.2).astype(int))
    idx=np.repeat(np.arange(len(seg)),count)
    t=((np.arange(len(idx))-.0-np.repeat(np.cumsum(count)-count,count))+.5)/count[idx]
    uv=seg[idx,:,0]+(seg[idx,:,1]-seg[idx,:,0])*t[:,None,None]-.5
    u,v=np.floor(uv).astype(int).transpose(2,0,1)
    if u.min()<0 or u.max()>=w-1 or v.min()<0 or v.max()>=h-1:raise ValueError('Need padded islands, no tiled UV')
    a=uv[:,:,0]-u;b=uv[:,:,1]-v
    indices=((v*w+u)[:,:,None]+np.array([0,1,w,w+1])).reshape(-1,8)
    weights=np.stack(((1-a)*(1-b),a*(1-b),(1-a)*b,a*b),axis=2)
    weights[:,1]*=-1
    weights=weights.reshape(-1,8).astype('f')
    unique,inverse=np.unique(indices,return_inverse=True);ix=inverse.reshape(-1,8)
    old=maps[:,:,1].ravel()[unique].astype('f')
    new=old.copy()
    norm=np.maximum(.05,np.bincount(ix.ravel(),weights=abs(weights.ravel())))
    for j in range(iterations):
        error=np.sum(new[ix]*weights,axis=1)
        correction=np.bincount(ix.ravel(),weights=(weights*error[:,None]).ravel())
        new=np.clip(new-.46*correction/norm,old-limit*255,old+limit*255)
    out=maps.copy()
    out.reshape(-1,out.shape[-1])[unique,1]=np.rint(new).clip(0,255)
    return out
