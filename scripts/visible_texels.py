"""First-hit texels/output-pixel and source limits of static opaque GLBs. Read only.
Camera coordinates are glTF metres in the declared viewer frame, with explicit up.
NumPy and Pillow. This is a sampling diagnostic, not a texture or lighting generator.
"""
from pathlib import Path
import argparse, hashlib, io, json, math, struct, sys
from functools import lru_cache
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'modules/materials/scripts'))
from audit_surface_uv import read,frame

def require(ok,reason):
    if not ok:raise ValueError(reason)

def unit(d):
    n=np.linalg.norm(d)
    require(d.shape==(3,) and np.isfinite(n) and n>1.e-12,'Invalid view direction or up')
    return d/n

def camera(spec):
    accepted={'width_px','height_px','grid','eye','target','up','projection','fov_y_deg','height_m','model_to_viewer'}
    require(isinstance(spec,dict) and set(spec)<=accepted,'Unknown camera property. Supply the effective full projection without crop or lens shift.')
    w=spec['width_px'];h=spec['height_px']
    nx,ny=spec.get('grid',[37,29])
    require(all(type(t)==int and 0<t<=65536 for t in (w,h)),'Specify native output dimensions')
    require(all(type(t)==int and 5<=t<=129 and t%2 for t in (nx,ny)) and nx<=w and ny<=h,'Choose an odd 5..129 sampling grid within the output')
    eye,target,up=[np.asarray(spec[k],float) for k in ('eye','target','up')]
    require(all(a.shape==(3,) and np.isfinite(a).all() for a in (eye,target,up)),'Use finite XYZ vectors')
    f=unit(target-eye);r=unit(np.cross(f,up));rotation=np.array([r,np.cross(r,f),f])
    mode=spec['projection']
    require(mode in ('perspective','orthographic'),'Specify perspective or orthographic')
    perspective=mode=='perspective'
    if perspective:
        deg=spec['fov_y_deg']
        require('height_m' not in spec and 0<deg<180,'Use the actual vertical FOV')
        scale=h/(2.*math.tan(math.radians(deg)*.5))
    else:
        size=spec['height_m']
        require('fov_y_deg' not in spec and size>0 and math.isfinite(size),'Use the actual vertical extent in metres')
        scale=h/size
    xf=np.asarray(spec.get('model_to_viewer',np.eye(4)),float)
    require(xf.shape==(4,4) and np.isfinite(xf).all() and np.array_equal(xf[3],[0,0,0,1]) and
            np.linalg.matrix_rank(xf)==4,'Invalid affine model_to_viewer')
    return dict(eye=eye,rotation=rotation,xf=xf,scale=scale,perspective=perspective,
                grid=np.array([nx,ny]),pitch=np.array([w/nx,h/ny]))

def _rays(xy,z,c,twosided):
    """Yield grid indices, triangle IDs, depths and d(barycentrics)/d(screen).
    Candidates are bounded in batches. Perspective interpolation uses the quotient rule."""
    dim=c['grid'];pitch=c['pitch']
    g=xy/pitch+(dim-1)*.5
    lo=np.ceil(np.clip(g.min(1)-1.e-8,0,dim)).astype('i4')
    hi=np.floor(np.clip(g.max(1)+1.e-8,-1,dim-1)).astype('i4')
    extent=np.maximum(0,hi-lo+1)
    counts=extent[:,0]*extent[:,1]
    if not counts.any():return
    if counts.sum()>300000:
        mid=len(xy)//2
        yield from _rays(xy[:mid],z[:mid],c,twosided)
        for k,t,d,j in _rays(xy[mid:],z[mid:],c,twosided):yield k,t+mid,d,j
        return
    t=np.repeat(np.arange(len(xy)),counts)
    ix=np.arange(len(t))-(np.cumsum(counts)-counts)[t]
    width=extent[t,0]
    points=lo[t]+np.stack((ix%width,ix//width),axis=-1)
    center=(points-(dim-1)*.5)*pitch
    k=points[:,1]*dim[0]+points[:,0]
    edges=xy[t,1:]-xy[t,:1]
    det=edges[:,0,0]*edges[:,1,1]-edges[:,0,1]*edges[:,1,0]
    ok=(abs(det) if twosided else det)>1.e-11
    if not ok.any():return
    t=t[ok];k=k[ok]
    inv=np.linalg.inv(edges[ok])
    b=np.einsum('ni,nij->nj',center[ok]-xy[t,0],inv)
    b=np.column_stack((1.-b.sum(axis=1),b))
    ok=np.min(b,axis=1)>=-1.e-8
    if not ok.any():return
    t=t[ok];b=b[ok];inv=inv[ok]
    jac=np.concatenate((-inv.sum(axis=2,keepdims=True),inv),axis=2)
    if c['perspective']:
        q=b/z[t];total=q.sum(axis=1)
        depth=1./total
        d=jac/z[t,None,:]
        jac=(d-d.sum(axis=2,keepdims=True)*(q/total[:,None])[:,None,:])/total[:,None,None]
    else:depth=np.sum(b*z[t],axis=1)
    yield k[ok],t,depth,jac

class Grid:
    def __init__(self,spec):
        self.c=camera(spec)
        n=int(np.prod(self.c['grid']))
        self.z=np.full(n,np.inf);self.which=np.full(n,-1,dtype='i4')
        self.face=np.zeros(n,'i4');self.jac=np.zeros((n,2,3))
    def feed(self,tag,p,tri,double):
        c=self.c
        q=(p-c['eye'])@c['rotation'].T
        depth=q[:,2];front=depth>1.e-8
        if not front.any():return
        xy=q[:,:2]*c['scale']
        if c['perspective']:xy[front]/=depth[front,None]
        for base in range(0,len(tri),24000):
            faces=tri[base:base+24000]
            z=depth[faces]
            require(not ((z.min(axis=1)<=1.e-8)&(z.max(axis=1)>1.e-8)).any(),
                    'A triangle crosses the camera plane. Move the camera clear of the mesh.')
            visible=np.flatnonzero(z[:,0]>1.e-8)
            if not len(visible):continue
            for k,t,d,j in _rays(xy[faces[visible]],z[visible],c,double):
                a=np.lexsort((d,k))
                a=a[np.r_[True,np.diff(k[a])!=0]]
                a=a[d[a]<self.z[k[a]]]
                self.z[k[a]]=d[a];self.which[k[a]]=tag
                self.face[k[a]]=visible[t[a]]+base
                self.jac[k[a]]=j[a]

def maps(mat):
    p=mat.get('pbrMetallicRoughness',{})
    return {'base':p.get('baseColorTexture'),'normal':mat.get('normalTexture'),
            'orm_gb':p.get('metallicRoughnessTexture'),'ao':mat.get('occlusionTexture')}

def dimensions(src,g):
    with src.open('rb') as f:
        f.seek(12);binary=28+struct.unpack('<I',f.read(4))[0]
    @lru_cache(maxsize=None)
    def size(idx):
        pic=g['images'][idx]
        require(pic.get('mimeType') in ('image/png','image/jpeg') and 'bufferView' in pic,'Use core embedded PNG/JPEG maps')
        loc=g['bufferViews'][pic['bufferView']]
        with src.open('rb') as f:
            f.seek(binary+loc.get('byteOffset',0))
            with Image.open(io.BytesIO(f.read(loc['byteLength']))) as im:
                require(im.format in ('JPEG','PNG'),'Unexpected image data')
                return im.size
    return size

def describe(a):
    keep=np.isfinite(a)
    values=a[keep]
    if not len(values):return dict(n=0,missing=int(len(a)))
    mid=float(np.median(values))
    # Linear diagnostic at the current anisotropy. Never recommend scaling a collapsed UV.
    if abs(mid-1)<1.e-7:mid=1.
    factor=max(1.,1./mid) if mid>1.e-9 else None
    return dict(n=int(keep.sum()),missing=int((~keep).sum()),p10=float(np.quantile(values,.1)),p50=mid,to_one=factor,
                p90=float(np.quantile(values,.9)),below_one=float(np.mean(values<1.-1.e-7)))

def sample(g,acc,sizes,prims,grid):
    hits=np.flatnonzero(grid.which>=0)
    used=grid.which[hits]
    fields={k:np.full(len(hits),np.nan) for k in maps({})}
    center=None
    parts={}
    for tag in np.unique(used):
        local=np.flatnonzero(used==tag)
        ids=hits[local]
        part,attr,tri,slot,node_id,mat_id=prims[tag]
        name=slot.get('name','(unnamed)')
        if len(grid.z)//2 in ids:center={'part':part,'node':node_id,'material':mat_id,'slot':name,'depth':float(grid.z[len(grid.z)//2])}
        group=parts.setdefault((part,name,node_id,mat_id),[]);group.extend(local.tolist())
        for channel,info in maps(slot).items():
            if not info:continue
            tex=g['textures'][info['index']]
            ext=info.get('extensions',{})
            require(not tex.get('extensions') and 'source' in tex and set(ext)<={'KHR_texture_transform'},'Resolve compressed or alternate textures first')
            transform=ext.get('KHR_texture_transform',{})
            uvkey='TEXCOORD_'+str(transform.get('texCoord',info.get('texCoord',0)))
            require(uvkey in attr,'Missing '+uvkey)
            uv=acc(attr[uvkey])[tri[grid.face[ids]]].astype(float)
            a=float(transform.get('rotation',0))
            scale=np.asarray(transform.get('scale',[1.,1.]),float)
            R=np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
            # UV translation does not alter derivatives. Center within each triangle for precision.
            coords=((uv-uv[:,:1])*scale)@R.T*np.array(sizes(tex['source']))
            der=grid.jac[ids]@coords
            require(np.isfinite(der).all(),'Nonfinite UV differential')
            fields[channel][local]=np.linalg.svd(der,compute_uv=False)[:,-1]
    return dict(attempted=len(grid.z),hits=len(hits),center=center,
                state=('sampled' if any(np.isfinite(t).any() for t in fields.values()) else 'no_mapped_hits' if len(hits) else 'no_hits'),
                channels={k:describe(a) for k,a in fields.items()},
                parts=[dict(part=p,slot=m,node=node_id,material=mat_id,n=len(idx),channels={k:describe(a[idx]) for k,a in fields.items()})
                       for (p,m,node_id,mat_id),idx in parts.items()])

def audit(model,views):
    source=Path(model)
    require(views and isinstance(views,dict),'Supply named cameras')
    grids={k:Grid(v) for k,v in views.items()}
    g,acc,_,sha=read(source)
    sizes=dimensions(source,g)
    require(not g.get('skins') and not g.get('animations'),'Use the static evaluated mesh')
    prims=[];seen=set()
    stack=[(i,np.eye(4)) for i in g['scenes'][g.get('scene',0)]['nodes']]
    while stack:
        idx,parent=stack.pop()
        require(idx not in seen,'Repeated node or cyclic graph')
        seen.add(idx)
        node=g['nodes'][idx]
        require('EXT_mesh_gpu_instancing' not in node.get('extensions',{}),'Expand GPU instances')
        xf=parent@frame(node)
        stack.extend((child,xf) for child in node.get('children',[]))
        if 'mesh' not in node:continue
        for pr in g['meshes'][node['mesh']]['primitives']:
            require(pr.get('mode',4)==4 and not pr.get('targets') and 'KHR_draco_mesh_compression' not in pr.get('extensions',{}),
                    'Use static uncompressed triangles')
            a=pr['attributes']
            raw=acc(a['POSITION']).astype(float)
            require(np.isfinite(raw).all(),'Invalid positions')
            tri=(acc(pr['indices']) if 'indices' in pr else np.arange(len(raw))).reshape(-1,3)
            require(tri.dtype.kind in 'ui' and tri.size and tri.min()>=0 and tri.max()<len(raw),'Invalid triangles')
            mat=g['materials'][pr['material']] if 'material' in pr else {}
            require(mat.get('alphaMode','OPAQUE')=='OPAQUE' and not set(mat.get('extensions',{}))&
                    {'KHR_materials_transmission','KHR_materials_diffuse_transmission'},'Masked or transmitting surface requires a separate visibility check')
            tag=len(prims)
            prims.append((node.get('name','node_'+str(idx)),a,tri,mat,idx,pr.get('material')))
            for grid in grids.values():
                transform=grid.c['xf']@xf
                p=raw@transform[:3,:3].T+transform[:3,3]
                require(np.isfinite(p).all(),'Invalid placement')
                negative=np.linalg.det(transform[:3,:3])<0
                # Preserve attribute winding when testing reflected single-sided geometry.
                if negative and not mat.get('doubleSided',False):
                    tri2=tri[:,[0,2,1]]
                    grid.feed(tag,p,tri2,False)
                    swap=grid.which==tag
                    grid.jac[swap]=grid.jac[swap][:,:,[0,2,1]]
                else:grid.feed(tag,p,tri,mat.get('doubleSided',False))
    return dict(schema='visible-texels-v1',sha256=sha,cameras=views,
                views={k:sample(g,acc,sizes,prims,grid) for k,grid in grids.items()})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    parser.add_argument('cameras',type=Path)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    require(a.output.suffix.lower()=='.json' and a.output.resolve() not in (a.model.resolve(),a.cameras.resolve()),'Use a separate JSON output')
    raw=a.cameras.read_bytes()
    report=audit(a.model,json.loads(raw.decode('utf-8-sig')))
    report['camera_sha256']=hashlib.sha256(raw).hexdigest()
    a.output.parent.mkdir(exist_ok=True,parents=True)
    body=json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)
    with a.output.open('x',encoding='utf8') as out:out.write(body)
    for k,v in report['views'].items():
        print(k,v['hits'],'of',v['attempted'],'hits', {ch:res.get('p50') for ch,res in v['channels'].items()})
if __name__=='__main__':main()
