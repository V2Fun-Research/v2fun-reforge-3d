"""Blender-only, run in a clean background process with --disable-autoexec."""
import bpy, sys, json, hashlib
from pathlib import Path
from mathutils import Vector
r=Path(sys.argv[sys.argv.index('--')+1]).resolve()
def inspect():
    objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    corners=[o.matrix_world@Vector(v) for o in objs for v in o.bound_box]
    images=[i for i in bpy.data.images if i.source=='FILE' and i.users]
    return {'meshes':len(objs),'without_uv':[o.name for o in objs if not o.data.uv_layers],
            'dimensions':[round(max(v[k] for v in corners)-min(v[k] for v in corners),6) for k in range(3)],
            'materials':sorted(m.name for m in bpy.data.materials if m.users),
            'unpacked':[i.name for i in images if not i.packed_file],
            'missing':[i.name for i in images if not i.packed_file and not Path(bpy.path.abspath(i.filepath)).is_file()],
            'packed':sum(1 for i in images if i.packed_file)}
bpy.ops.wm.open_mainfile(filepath=str(r/'exports/asset.blend'),load_ui=False,use_scripts=False)
report={'blend':inspect()}
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(r/'exports/asset.glb'))
bpy.context.view_layer.update()
report['glb']=inspect()
report['glb_sha256']=hashlib.sha256((r/'exports/asset.glb').read_bytes()).hexdigest()
(r/'evidence/readback.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=False))
if any(info['missing'] or not info['meshes'] for info in (report['blend'],report['glb'])):raise ValueError('Readback failed')
