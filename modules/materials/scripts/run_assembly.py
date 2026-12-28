"""Blender CLI for a static, already authored, single-UV mesh assembly. Source is never saved in place."""
from pathlib import Path
import bpy, sys, argparse, json, hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
import assembly_check as checks, assembly_ao as ao

def execute(meshes,dst,plan,size,samples):
    dst=Path(dst).resolve()
    dst.mkdir(exist_ok=True,parents=True)
    if any((dst/f).exists() for f in ['asset.blend','asset.glb','Textures/AssemblyORM.png']):raise ValueError('Use a new destination')
    if not meshes or any(o.animation_data or o.data.shape_keys or o.library or o.constraints or any(m.type=='ARMATURE' for m in o.modifiers) for o in meshes):
        raise ValueError('Use independent static copies only')
    if any(o.type not in ('MESH','LIGHT','CAMERA','EMPTY') and not o.hide_render for o in bpy.context.scene.objects):raise ValueError('Convert other geometry on a working copy')
    if any(o.type=='EMPTY' and o.instance_type!='NONE' for o in bpy.context.scene.objects):raise ValueError('Realize instances first')
    bpy.context.view_layer.update()
    span=checks.bound(meshes)
    near,far=plan['ao_radii']
    if not 0<near<far<=1:raise ValueError('AO radii must be fractions of the longest dimension')
    tex=dst/'Textures'
    ao.prepare(meshes,tex,span*near,span*far,size,samples,plan)
    (tex/'recipe-assembly.json').write_text(json.dumps(plan,indent=2,ensure_ascii=False),encoding='utf-8')
    bpy.ops.file.pack_all()
    bpy.ops.object.select_all(action='DESELECT')
    for obj in meshes:obj.select_set(True)
    bpy.context.view_layer.objects.active=meshes[0]
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/'asset.blend'),compress=True)
    for obj in meshes:
        tri=obj.modifiers.new('Temporary export triangulation','TRIANGULATE')
        tri.keep_custom_normals=True
    bpy.ops.export_scene.gltf(filepath=str(dst/'asset.glb'),export_format='GLB',export_apply=True,use_selection=True,
        export_normals=True,export_tangents=True,export_texcoords=True,export_animations=False,export_materials='EXPORT',
        export_lights=False,export_cameras=False,export_image_format='AUTO')
    return json.loads((tex/'response.json').read_text())
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('scene',type=Path);p.add_argument('plan',type=Path);p.add_argument('out',type=Path)
    p.add_argument('--size',default=2048,type=int);p.add_argument('--samples',default=32,type=int)
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
    plan=json.loads(a.plan.read_text(encoding='utf-8-sig'))
    if plan.get('diagnostic_only'):raise ValueError('Use assembly_check.py for diagnostics')
    bpy.ops.wm.open_mainfile(filepath=str(a.scene.resolve()),load_ui=False,use_scripts=False)
    objects=[o for o in bpy.context.scene.objects if o.type=='MESH']
    print(json.dumps(execute(objects,a.out,plan,a.size,a.samples),indent=2))
