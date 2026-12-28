"""Compare two actual surfaces in registered orthographic views. Blender, separate process."""
from pathlib import Path
import sys, json, hashlib, math, struct
import numpy as np

def need(ok,msg):
    if not ok:raise ValueError(msg)

def limits_for(view,phase=None,explicit=False):
    """Validate before any sampling. Older plans inherit the final limits, never an empty check."""
    key=phase+'_limits' if phase else 'limits'
    limits=view.get(key,None if explicit else view.get('limits'))
    label=str(view.get('id','?'))+' / '+key
    need(isinstance(limits,dict) and bool(limits),'Missing or empty limits: '+label)
    structural={'depth_p90','new_steps','lost_steps'}
    need(set(limits)<=structural|{'iou','width_error'},'Unknown structural metric: '+label)
    need(bool(structural.intersection(limits)),'Include a depth or step target: '+label)
    need(all(type(v) in (int,float) and math.isfinite(v) and v>=0 for v in limits.values()),
         'Invalid tolerance: '+label)
    need(all(0<limits[k]<=1 for k in ('iou',) if k in limits) and
         all(limits[k]<1 for k in ('new_steps','lost_steps') if k in limits),
         'Use a meaningful fractional threshold: '+label)
    return limits

def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def unit(a):
    v=np.asarray(a,dtype=float)
    need(v.shape==(3,) and np.all(np.isfinite(v)) and np.linalg.norm(v)>1e-8,'Bad axis')
    return v/np.linalg.norm(v)

def shell_check(pts,faces):
    # Verify the selected continuous object as evaluated. GLB attribute seams split vertices.
    from collections import deque
    q=deque([0]);seen={0}; neighbors=[[] for _ in range(len(pts))]
    for a,b,c in faces.tolist():
        neighbors[a].extend((b,c));neighbors[b].extend((a,c));neighbors[c].extend((a,b))
    while q:
        for v in neighbors[q.popleft()]:
            if v not in seen:q.append(v);seen.add(v)
    need(len(seen)==len(pts),'Detached islands or loose vertices in a continuous material form')
    return len(seen)

def surface(path,settings,contracts=None):
    import bpy
    from mathutils.bvhtree import BVHTree
    verify=path=='@open' and contracts
    shells=set(n for item in (contracts or {}).values() for n in item.get('single_shell',[]))
    checks={}
    if path!='@open':
        path=Path(path).resolve()
        with path.open('rb') as f:
            magic,ver,size,n,typ=struct.unpack('<4sIII4s',f.read(20))
            need(magic==b'glTF' and ver==2 and n<size==path.stat().st_size and typ==b'JSON','Bad GLB')
            meta=json.loads(f.read(n))
            need(not any('uri' in item for key in ('images','buffers') for item in meta.get(key,[])), 'Embed GLB buffers and images first')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        need('FINISHED' in bpy.ops.import_scene.gltf(filepath=str(path)),'GLB load failed')
    else:
        path=Path(bpy.data.filepath)
        need(path.is_file(),'Use a saved file')
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    V=[];F=[];names=[];i=0
    allow=settings.get('objects',[])
    for obj in bpy.context.view_layer.objects:
        if obj.type!='MESH' or not obj.visible_get() or (allow and obj.name not in allow):continue
        ev=obj.evaluated_get(dg);mesh=ev.to_mesh()
        try:
            mesh.calc_loop_triangles()
            if not len(mesh.loop_triangles):continue
            pts=np.empty(len(mesh.vertices)*3,np.float32);mesh.vertices.foreach_get('co',pts)
            faces=np.empty(len(mesh.loop_triangles)*3,np.int32);mesh.loop_triangles.foreach_get('vertices',faces)
            M=np.array(ev.matrix_world)
            V.append(pts.reshape(-1,3)@M[:3,:3].T+M[:3,3])
            F.append(faces.reshape(-1,3)+i)
            if verify and obj.name in shells:
                checks[obj.name]=shell_check(V[-1],faces.reshape(-1,3))
            i+=len(mesh.vertices);names.append(obj.name)
        finally:ev.to_mesh_clear()
    if verify:
        for group in contracts.values():
            missing=set(group['objects'])-set(names)
            need(not missing,'Missing substrate mesh(es): '+str(missing))
    need(V and set(allow)<=set(names),'No visible mesh or missing object')
    v=np.vstack(V)*bpy.context.scene.unit_settings.scale_length
    f=np.vstack(F)
    R=np.array(settings.get('rotation',np.eye(3)))
    need(R.shape==(3,3) and np.allclose(R.T@R,np.eye(3),atol=1e-5) and np.linalg.det(R)>0,'Expected proper rotation matrix')
    v=v@R.T
    lo=v.min(0);hi=v.max(0)
    center=np.asarray(settings.get('center_m',(lo+hi)/2))
    scale=float(settings.get('scale',2/(hi[2]-lo[2])))
    need(center.shape==(3,) and scale>0 and np.isfinite(scale),'Bad registration')
    v=(v-center)*scale
    need(np.isfinite(v).all(),'Invalid positions')
    tree=BVHTree.FromPolygons(v.tolist(),f.tolist(),all_triangles=True)
    return (tree,float(np.linalg.norm(v,axis=1).max())),dict(sha256=digest(path),rotation=R.tolist(),center_m=center.tolist(),scale=scale,triangles=len(f),objects=names,connected_vertices=checks)

def project(mesh,view):
    from mathutils import Vector
    tree,rad=mesh
    eye=unit(view['view']);x=unit(np.cross(unit(view['up']),eye));y=unit(np.cross(eye,x))
    center=np.array(view['center'],float)
    span=float(view['span']);h=int(view.get('pixels',320));w=round(h*float(view.get('aspect',1.)))
    need(48<=h<=2048 and 32<=w<=2048 and span>0 and center.shape==(3,),'Bad framing')
    base=Vector(center)
    delta=Vector(x*(span/h));to_cam=Vector(eye);cast=-to_cam
    origin=base+to_cam*(rad+base.length+1)
    out=np.full((h,w),np.nan,dtype=np.float32)
    for j in range(h):
        p=origin+Vector(y*((h/2-j-.5)*span/h))-delta*((w-1)/2)
        for i in range(w):
            hit=tree.ray_cast(p+delta*i,cast)[0]
            if hit is not None:out[j,i]=(hit-base).dot(to_cam)
    return out

def compare(a,b,cfg):
    A=np.isfinite(a);B=np.isfinite(b);both=A&B
    h,w=a.shape;span=cfg['span']
    need(min(A.sum(),B.sum(),both.sum())>64,'Empty or unregistered view '+cfg['id'])
    dz=(b[both]-a[both])/span
    z=np.median(dz)
    def jumps(d):
        flag=np.zeros_like(d,bool)
        for axis in (0,1):
            s=np.abs(np.diff(d,axis=axis))>float(cfg.get('jump',.022))*span
            if axis==0:flag[1:]|=s
            else:flag[:,1:]|=s
        return flag
    JA,JB=jumps(a),jumps(b)
    result=dict(iou=float(both.sum()/(A|B).sum()),depth_p90=float(np.percentile(abs(dz-z),90)),
                offset=float(z),new_steps=float((JB & both & ~JA).sum()/both.sum()),
                lost_steps=float((JA & both & ~JB).sum()/both.sum()),
                width_error=float(np.abs(A.sum(1)-B.sum(1)).sum()/A.sum()),
                sections=[])
    for y in cfg.get('stations',[.2,.35,.5,.65,.8]):
        need(0<y<1,'Bad station')
        j=min(int(y*h),h-1)
        def line(d):
            row=d[j];vis=np.isfinite(row);idx=np.flatnonzero(vis)
            if not idx.size:return dict(width=0,segments=0,depth=[])
            a0,a1=idx[[0,-1]]
            vals=row[np.rint(np.linspace(a0,a1,17)).astype(int)]
            return dict(width=float(vis.sum()/h),segments=int(1+(np.diff(idx)>1).sum()),depth=[None if not np.isfinite(v) else round(float(v/span),5) for v in vals])
        result['sections'].append(dict(y=y,cloud=line(a),candidate=line(b)))
    fail=[]
    for name,value in limits_for(cfg).items():
        need(name in ('iou','width_error','depth_p90','new_steps','lost_steps'),'Unknown limit')
        if (result[name]<value if name=='iou' else result[name]>value):fail.append(name)
    result['out_of_band']=fail
    return result

def main():
    plan,cloud,candidate,out,*extra=sys.argv[sys.argv.index('--')+1:]
    phase=extra[0] if extra else None
    plan=Path(plan);out=Path(out)
    out.mkdir(exist_ok=True,parents=True)
    data=json.loads(plan.read_text(encoding='utf-8-sig'))
    views=data['views']
    need(views and len(set(v['id'] for v in views))==len(views),'Empty or duplicate views')
    report={'plan_sha256':digest(plan),'views':{},'passed':True}
    if phase:
        need(phase in ('primary','secondary'),'Unknown phase')
        report.update(phase=phase,previous=extra[1] if len(extra)>1 else '')
    report['criteria']={v['id']:limits_for(v,phase) for v in views}
    for v in views:v['limits']=report['criteria'][v['id']]
    arrays={}; contracts={}
    if 'materials' in data:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from substrate import materials
        contracts=materials(data)
        if phase:
            for rec in contracts.values():
                rec['objects']=rec.get(phase+'_objects',rec['objects'])
                rec['single_shell']=rec.get(phase+'_single_shell',rec.get('single_shell',[]))
    for label,file in [('candidate',candidate),('cloud',cloud)]:
        mesh,meta=surface(file,data[label],contracts if label=='candidate' else None)
        report[label]=meta
        for i,v in enumerate(views):
            arrays[label+str(i)]=project(mesh,v)
        del mesh
    need(report['cloud']['sha256']!=report['candidate']['sha256'],'Use separate builds')
    for i,v in enumerate(views):
        row=compare(arrays['cloud'+str(i)],arrays['candidate'+str(i)],v)
        report['views'][v['id']]=row
        if row['out_of_band']:report['passed']=False
    np.savez_compressed(out/'depth.npz',**arrays)
    report['depth_sha256']=digest(out/'depth.npz')
    (out/'forms.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    print('Dual geometry comparison',out,report['passed'])
    if not report['passed']:raise SystemExit(2)

if __name__=='__main__':main()
