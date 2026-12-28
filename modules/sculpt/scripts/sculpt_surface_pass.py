"""Blender adapter for a reviewed, metric stroke plan. No edit-mode operators.
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P sculpt_surface_pass.py
  -- source.blend strokes.json result.blend report.json
Keep a separate source and inspect the full assembly afterwards.
"""
import sys,json,hashlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
import surface_strokes as brush

def _hash(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def array(seq,k,w=3,dt='f'):
    out=np.empty((len(seq),w),dt)
    seq.foreach_get(k,out.ravel())
    return out

def geometry(o,unit):
    m=o.data
    mat=np.array(o.matrix_world,dtype=float)
    v=array(m.vertices,'co').astype(float)
    p=(v@mat[:3,:3].T+mat[:3,3])*unit
    t=array(m.loop_triangles,'vertices',3,'i')
    return p,t,mat,v

def clearance(scene,key,points,radius):
    """Cull by bounds then measure the exact nearest surface of *other* parts."""
    from mathutils.bvhtree import BVHTree
    l=points.min(0)-radius
    h=points.max(0)+radius
    verts=[];tris=[];ofs=0
    for k,(p,t,_,_) in scene.items():
        if key==k or (p.min(0)>h).any() or (p.max(0)<l).any():continue
        f=p[t]
        ok=~((f.min(1)>h).any(1)|(f.max(1)<l).any(1))
        if ok.any():
            idx,iv=np.unique(t[ok].ravel(),return_inverse=True)
            verts.append(p[idx]);tris.append(iv.reshape(-1,3)+ofs);ofs+=len(idx)
    if not verts:return np.full(len(points),radius)
    tree=BVHTree.FromPolygons(np.vstack(verts).tolist(),np.vstack(tris).tolist(),all_triangles=True)
    def nearest(pt):
        d=tree.find_nearest(pt,radius)[3]
        return radius if d is None else d
    return np.fromiter(map(nearest,points.tolist()),dtype='d',count=len(points))

def mask_at(p,boxes):
    if not boxes:return 1.
    w=np.zeros(len(p))
    for center,extent,feather in boxes:
        if np.min(extent)<=0 or not 0<feather<=1:raise ValueError('Invalid box falloff')
        w=np.maximum(w,brush._s((1.-np.max(np.abs((p-center)/extent),axis=1))/feather))
    return w

def cloth_map(o,p,t,spec,free,room):
    c=spec['pattern']
    if 'attribute' in c:
        a=o.data.attributes[c['attribute']]
        if a.domain!='POINT' or a.data_type!='FLOAT_VECTOR':raise ValueError('Use point-space pattern coordinates')
        coords=array(a.data,'vector').astype(float)*float(c['to_mm'])
        uv=coords[:,:2]
        direction=brush.pattern_frame(p,t,uv,float(c['support_mm']))*c.get('side',1.)
        # Equal distances on the two skins must come from the same pattern.
        if c.get('seam_mm',0)>0:free=free*brush._s(coords[:,2]/c['seam_mm'])
    else:
        axes=brush._unit(brush._valid(c['plane'],(2,3)))
        if abs(axes[0]@axes[1])>.005:raise ValueError('Use orthogonal pattern axes')
        uv=(p-c.get('origin',[0.,0.,0.]))@axes.T
        direction=brush._unit(brush._valid(c['out'],(3,)))
    amp=float(spec['limit_mm'])
    field=brush.folds(uv,[brush.Fold(*row) for row in spec['paths']],pin=1.-free,clearance=room,limit=amp)
    return direction*field[:,None],-field/amp

def _frames_after(mesh,old_pos,old_t,old_loops,old_norm,new_pos):
    # Transport the prior split normal by the shortest rotation of its parent
    # vertex frame. Planar panels retain their original weighted normal treatment.
    a=brush.mesh_frame(old_pos,old_t)[0][old_loops]
    b=brush.mesh_frame(new_pos,old_t)[0][old_loops]
    v=np.cross(a,b);d=(1.+brush._dot(a,b))[:,None]
    if (d<.5).any():raise ValueError('Excessive frame rotation')
    rot=old_norm+np.cross(v,old_norm)+np.cross(v,np.cross(v,old_norm))/d
    mesh.normals_split_custom_set(brush._unit(rot).tolist())

def apply_scene(plan):
    import bpy
    if plan.get('schema')!='metric-strokes-v1':raise ValueError('Unknown stroke plan version')
    scene=bpy.context.scene
    unit=1000.*float(scene.unit_settings.scale_length)
    objects={o.name:o for o in scene.objects if o.type=='MESH' and len(o.data.polygons)}
    if not objects or not plan['parts']:raise ValueError('No editable parts')
    cache={name:geometry(o,unit) for name,o in objects.items()}
    result={}
    for key,spec in plan['parts'].items():
        if not spec.get('observation') or not spec.get('material'):raise ValueError('Record the material and the evidence for '+key)
        o=objects[key];mesh=o.data
        if o.modifiers or mesh.shape_keys or mesh.users!=1:
            raise ValueError('Apply the approved evaluated copy and separate instances before sculpting '+key)
        if any(mesh.attributes.get(k) for k in ['ImpactHeight','FoldHeight']):
            raise ValueError('Rebuild from untouched source, not a previous stroke pass')
        p,t,mat,local=cache[key]
        free=mask_at(p,spec.get('zones'))
        if spec.get('lock'):free=free*(1.-mask_at(p,spec['lock']))
        if 'support' in spec and not spec.get('centers_mm'):
            raise ValueError('Prepare the requested support pass before sculpting')
        cloth=spec['mode']=='drape'
        # Large closure polygons are re-tessellated by the exporter after any
        # vertex motion. Pin the boundary unless the artist explicitly modeled
        # the support topology. Never sacrifice a tangent to a microscopic fold.
        caps=[np.asarray(f.vertices,dtype=int) for f in mesh.polygons if f.loop_total>4]
        if caps:
            held=np.unique(np.concatenate(caps))
            free=np.broadcast_to(free,(len(p),)).copy()
            free[held]=0.
        scale=float(spec['limit_mm'] if cloth else spec['radius_mm']*spec['depth'])
        gap=float(spec.get('pin_mm',.35))
        if scale<=0 or gap<0:raise ValueError('Invalid scales')
        room=np.maximum(0.,clearance(cache,key,p,5*scale+gap)-gap)
        if cloth:
            raw,mask=cloth_map(o,p,t,spec,free,room)
            marks=[]
        elif spec['mode']=='impact':
            raw,mask,marks=brush.impact_pass(p,t,scale=float(spec['radius_mm']),seed=spec['seed'],
                 events=spec['events'],eligible=free,clearance=room,depth=spec['depth'],lip=spec.get('lip',.16),
                 min_bend=spec.get('min_bend',.12),scratch=spec.get('scratch',.24),grain=spec.get('axis'),centers=spec.get('centers_mm'),profile=spec.get('profile','dent'))
        else:raise ValueError('Expected drape or impact')
        safe,stats,mask=brush.guarded(p,t,raw,pickup=mask)
        stats['pinned_polygons']=len(caps)
        mm=np.linalg.norm(safe,axis=1)
        # Do not author an inert layer or invent evidence on an undersampled part.
        active=mm>1.e-4
        stats.update(active=int(active.sum()),max_mm=float(mm.max()),median_mm=float(np.median(mm[active])) if active.any() else 0.,
                     pin_mm=gap,marks=marks,mode=spec['mode'],label=spec['material'],reference=spec['observation'])
        result[key]=stats
        if not active.any():continue
        if (mm>room*.55+1.e-6).any():raise AssertionError('Exceeded contact envelope '+key)
        updated=local+safe@np.linalg.inv(mat[:3,:3].T)/unit
        custom=mesh.has_custom_normals
        if custom:
            old_norm=array(mesh.corner_normals,'vector').astype('d')
            old_loops=array(mesh.loops,'vertex_index',1,'i').ravel()
        if not mesh.attributes.get('RestPos'):
            rest=mesh.attributes.new('RestPos','FLOAT_VECTOR','POINT')
            rest.data.foreach_set('vector',np.ascontiguousarray(local,'f').ravel())
        attr=mesh.attributes.new('FoldHeight' if cloth else 'ImpactHeight','FLOAT','POINT')
        attr.data.foreach_set('value',np.ascontiguousarray(mask,'f'))
        mesh.vertices.foreach_set('co',np.ascontiguousarray(updated,'f').ravel())
        mesh.update()
        if custom:
            _frames_after(mesh,local,t,old_loops,old_norm,updated)
            mesh.update()
    return result

def run(src,recipe,out,report):
    import bpy,stroke_continuity
    continuity=report.with_name('sculpt-continuity.json' if report.name=='metric-strokes-result.json'
                                else report.stem+'-continuity.json')
    if (len({src,recipe,out,report,continuity})!=5 or out.suffix!='.blend' or report.suffix!='.json'
        or continuity.is_symlink() or src.suffix!='.blend' or recipe.suffix!='.json'):
        raise ValueError('Provide unique input and output paths')
    plan=json.loads(recipe.read_text('utf-8-sig'))
    if plan['source_sha256']!=_hash(src):raise ValueError('Recalibrate on the actual source')
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.context.view_layer.update()
    original=stroke_continuity.capture(plan['parts'])
    result=apply_scene(plan)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,relative_remap=False)
    data=dict(schema=plan['schema'],source_sha256=_hash(src),plan_sha256=_hash(recipe),output_sha256=_hash(out),parts=result)
    # Reopen the actual written file. Polygon triangulation may change on save.
    bpy.ops.wm.open_mainfile(filepath=str(out),load_ui=False,use_scripts=False)
    bpy.context.view_layer.update()
    stroke_continuity.confirm(original,stroke_continuity.capture(plan['parts']),
                              data['source_sha256'],data['output_sha256'],continuity)
    data['continuity_sha256']=_hash(continuity)
    report.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
    return data

if __name__=='__main__':
    run(*(Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]))
