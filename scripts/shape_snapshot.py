"""Blender background. Export evaluated meshes from a trusted, already-loaded review scene."""
import bpy, sys
from pathlib import Path
output=Path(sys.argv[sys.argv.index('--')+1])
if output.suffix!='.glb' or output.exists():
    raise ValueError('Require a fresh temporary output')
result=bpy.ops.export_scene.gltf(filepath=str(output),export_format='GLB',export_apply=True,
    export_materials='NONE',export_animations=False,export_cameras=False,export_lights=False,
    export_texcoords=False,export_normals=False,export_yup=True)
if 'FINISHED' not in result or not output.is_file():
    raise RuntimeError('Review export failed')
