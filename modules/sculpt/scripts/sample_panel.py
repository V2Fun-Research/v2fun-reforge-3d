import bpy,sys
from pathlib import Path
root=Path(sys.argv[sys.argv.index('--')+1]).resolve()
if not root.is_dir() or (root/'blockout.blend').exists():
    raise ValueError("Provide a fresh sample directory")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1)
o=bpy.context.object;o.name='Panel';o.dimensions=(.11,.11,.02)
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.subdivide(number_cuts=23)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.save_as_mainfile(filepath=str(root/'blockout.blend'))
