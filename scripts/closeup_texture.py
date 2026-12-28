"""Static GLB texture checks at actual surface scale. Never change the asset."""
import argparse,hashlib,json,math,sys
from pathlib import Path
import numpy as np
from flow import need
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'modules/materials/scripts'))
from audit_surface_uv import read,frame,metric,fetch

def shortest(pos,uv_pixels):
    # Geometric mean density hides severe stretching along one principal axis.
    rho,ratio,_,_=metric(pos,uv_pixels)
    out=rho/np.sqrt(ratio)
    return np.where(np.isfinite(out),out,0.)

def geometry(path):
    """Conservative lock. All evaluated arrays must match in the same order.
    Ignores image bytes, generator metadata, material coefficients and layout padding."""
    g,acc,_,digest=read(path)
    need(not g.get('animations') and not g.get('skins'),'Texture lock supports static sources only')
    hasher=hashlib.sha256()
    def add(obj):
        data=json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
        hasher.update(len(data).to_bytes(8,'little'));hasher.update(data)
    add([g.get('scene',0),[s.get('nodes',[]) for s in g['scenes']]])
    meshes=triangles=0
    for node in g['nodes']:
        need('EXT_mesh_gpu_instancing' not in node.get('extensions',{}),'Resolve instancing first')
        add([node.get('name'),frame(node).tolist(),node.get('children',[]),'mesh' in node])
        if 'mesh' not in node:continue
        meshes+=1
        mesh=g['meshes'][node['mesh']]
        add([mesh.get('name'),len(mesh['primitives'])])
        for p in mesh['primitives']:
            need(p.get('mode',4)==4 and not p.get('targets'),'Expected static triangles')
            a=p['attributes'].copy()
            if 'indices' in p:a['indices']=p['indices']
            need('POSITION' in a and 'TEXCOORD_0' in a,'Expected UV mapped mesh')
            material=g['materials'][p['material']] if 'material' in p else {}
            add([material.get('name'),p.get('material'),sorted(a)])
            triangles+=len(acc(a.get('indices',a['POSITION'])))//3
            for attr,idx in sorted(a.items()):
                values=np.ascontiguousarray(acc(idx))
                add([attr,values.shape,values.dtype.str])
                hasher.update(values.tobytes())
    need(meshes>0 and triangles>0,'Empty geometry')
    return dict(asset_sha256=digest,geometry_uv_sha256=hasher.hexdigest(),meshes=meshes,triangles=triangles)

def locked(before,after):
    first,second=geometry(before),geometry(after)
    need(first['geometry_uv_sha256']==second['geometry_uv_sha256'],
         'Texture-only revision broke the mesh, transforms, primitive assignments, tangents or UV lock. Check export order too.')
    return dict(before=first,after=second,unchanged=True)

def probes(pos,step,count=4096):
    """Stratified interior samples. Stay off triangle borders, silhouettes and atlas gutters.
    At equal geometry the physical sample coordinates are identical for every map resolution."""
    ab=pos[:,1]-pos[:,0];ac=pos[:,2]-pos[:,0]
    area2=np.linalg.norm(np.cross(ab,ac),axis=1)
    lens=np.linalg.norm(pos[:,[1,2,0]]-pos[:,[2,0,1]],axis=2)
    margin=(step*lens)/np.maximum(area2[:,None],1.e-30)
    remaining=1.-margin.sum(1)
    weights=area2*np.maximum(remaining,0)**2
    total=weights.sum()
    if total<=0:return None
    ids=np.searchsorted(np.cumsum(weights),total*((np.arange(count)+.5)/count))
    rng=np.random.default_rng(5201)
    coords=rng.dirichlet((1.,1.,1.),count)
    bary=coords*remaining[ids,None]+margin[ids]
    theta=rng.uniform(0,2*math.pi,count)
    dx,dy=step*np.cos(theta),step*np.sin(theta)
    le=np.linalg.norm(ab[ids],axis=1)
    v=dy*le/area2[ids]
    u=(dx-v*np.sum(ac[ids]*ab[ids],axis=1)/le)/le
    dv=np.column_stack((-u-v,u,v))
    ray=np.stack((bary-dv,bary,bary+dv),axis=1)
    need(ray.min()>-1.e-6 and ray.max()<1.000001,'Out-of-triangle texture probe')
    return ids,ray,float(total/area2.sum())

def response(pic,coords,wrap,key):
    # Midpoint residual, no tone mapping. Linear luminance for color, roughness G,
    # tangent-space slope for normals. Never mix AO, shadows or a background mask.
    p=fetch(pic,coords,wrap,key=='base')
    if key=='base':x=p@np.array([.2126,.7152,.0722])
    elif key=='normal':
        y=p*2-1
        x=y/np.maximum(np.linalg.norm(y,axis=-1,keepdims=True),1.e-10)
    else:x=p[...,1]
    band=x[:,1]-.5*(x[:,0]+x[:,2])
    if key=='normal':band=np.linalg.norm(band,axis=1)
    a=np.abs(band)
    return dict(p90=float(np.percentile(a,90)),mean=float(a.mean()))

def probe_asset(path,plan):
    from detail_budget import validate
    validate(plan)
    registry={part:d for d in plan['detail_regions'] for part in d['parts']}
    g,acc,picture,digest=read(path)
    samples={}
    todo=[(j,np.eye(4)) for j in g['scenes'][g.get('scene',0)]['nodes']]
    seen=set()
    while todo:
        idx,xf=todo.pop()
        need(idx not in seen,'Invalid static scene hierarchy')
        seen.add(idx)
        n=g['nodes'][idx]
        xf=xf@frame(n)
        todo.extend((j,xf) for j in n.get('children',[]))
        name=n.get('name')
        if name not in registry or 'mesh' not in n:continue
        need(name not in samples,'Duplicate part name '+name)
        samples[name]=[]
        step=float(registry[name].get('probe_mm',registry[name]['feature_mm']/5))
        need(math.isfinite(step) and step>0,'Invalid probe size')
        for pr in g['meshes'][n['mesh']]['primitives']:
            need(pr.get('mode',4)==4 and not pr.get('targets'),'Expected static triangles')
            attr=pr['attributes'];xyz=acc(attr['POSITION']).astype(float)@xf[:3,:3].T*1000.
            tri=(acc(pr['indices']) if 'indices' in pr else np.arange(len(xyz))).reshape(-1,3)
            sampling=probes(xyz[tri],step)
            slot=g['materials'][pr['material']]
            item={'slot':slot.get('name',pr['material']),'step_mm':step}
            samples[name].append(item)
            if sampling is None:
                item['interior_fraction']=0.
                continue
            ids,ray,fraction=sampling
            item['interior_fraction']=fraction
            pbr=slot['pbrMetallicRoughness']
            for key,info in [('base',pbr.get('baseColorTexture')),('normal',slot.get('normalTexture')),
                             ('rough',pbr.get('metallicRoughnessTexture'))]:
                need(info and not info.get('extensions'),'Resolve missing or transformed textures')
                tex=g['textures'][info['index']]
                need('source' in tex and not tex.get('extensions'),'Use static baked core textures')
                sam=g['samplers'][tex['sampler']] if 'sampler' in tex else {}
                wrap=(sam.get('wrapS',10497),sam.get('wrapT',10497))
                uv=acc(attr['TEXCOORD_'+str(info.get('texCoord',0))])[tri[ids]]
                coords=np.einsum('ijk,ikl->ijl',ray,uv)
                pic=picture(tex['source'])
                item[key]=dict(dimensions=list(pic.shape[1::-1]),**response(pic,coords,wrap,key))
                picture.cache_clear()
    need(set(samples)==set(registry),'Some close-up receivers are missing')
    return dict(asset_sha256=digest,parts=samples)

def compare(plan,before,after):
    out=locked(before,after)
    for key,path in [('before',before),('after',after)]:
        result=probe_asset(path,plan)
        need(result['asset_sha256']==out[key]['asset_sha256'],'Changed file during sampling')
        out[key]['parts']=result['parts']
    out['note']='Same physical probes, diagnostic only. Inspect 1:1 crops for new noise, halos and changes in wear location. Zero interior area is unmeasured.'
    return out

if __name__=='__main__':
    from flow import read as read_json,write
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('before',type=Path);ap.add_argument('after',type=Path)
    ap.add_argument('out',type=Path);ap.add_argument('--plan',type=Path)
    a=ap.parse_args()
    need(a.out.resolve() not in {v.resolve() for v in (a.before,a.after,a.plan) if v},'Choose a separate report path')
    result=compare(read_json(a.plan),a.before,a.after) if a.plan else locked(a.before,a.after)
    write(a.out,result)
