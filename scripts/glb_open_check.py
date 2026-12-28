"""Run with Blender -b --factory-startup --disable-autoexec -P glb_open_check.py -- path.glb [...]"""
import bpy, sys, struct, json, hashlib
from pathlib import Path

def check(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with path.open('rb') as f:
        f.seek(12)
        length=struct.unpack('<I',f.read(4))[0]
        f.seek(20)
        j=json.loads(f.read(length))
    result=bpy.ops.import_scene.gltf(filepath=str(path),import_pack_images=True)
    if 'FINISHED' not in result:
        raise RuntimeError('GLB import failed')
    objs=[o for o in bpy.context.scene.objects if o.type=='MESH']
    tris=sum(len(o.data.loop_triangles) for o in objs)
    mats={s.material for o in objs for s in o.material_slots if s.material}
    linked={n.image for m in mats if m.node_tree for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
    if not tris or not mats or not linked:
        raise RuntimeError('Expected geometry and textured PBR materials')
    for im in linked:
        if min(im.size)<=0 or not im.has_data or not im.packed_file:
            raise RuntimeError('Invalid embedded image '+im.name)
    # For ordinary static triangle meshes the default-scene count must match.
    def visit(i):
        n=j['nodes'][i]
        total=sum(visit(ch) for ch in n.get('children',[]))
        if 'mesh' in n:
            for p in j['meshes'][n['mesh']]['primitives']:
                total+=j['accessors'][p.get('indices',p['attributes']['POSITION'])]['count']//3
        return total
    if all(p.get('mode',4)==4 for m in j['meshes'] for p in m['primitives']) and 'EXT_mesh_gpu_instancing' not in j.get("extensionsUsed",[]) and len(j.get('scenes',[]))==1:
        expected=sum(visit(i) for i in j['scenes'][0].get('nodes',[]))
        if expected!=tris:
            raise RuntimeError(f'GLB triangle mismatch: {expected} expected, {tris} read')
    print('GLB_OPEN_OK',path.name,tris,len(mats),len(linked),hashlib.sha256(path.read_bytes()).hexdigest(),flush=True)

for file in sys.argv[sys.argv.index('--')+1:]:
    check(Path(file).resolve())
