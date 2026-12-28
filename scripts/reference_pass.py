"""Render material inputs on a static GLB without scene illumination. Runs inside Blender."""
import bpy,sys,math,json,argparse
from pathlib import Path
from mathutils import Vector,Quaternion
from math import sin,cos,radians
ap=argparse.ArgumentParser()
ap.add_argument('asset',type=Path);ap.add_argument('target',type=Path)
ap.add_argument('--views',type=float,nargs='+',default=[-50,0,-90,180])
ap.add_argument('--pitch',type=float,default=9);ap.add_argument('--roll',type=float,default=0)
ap.add_argument('--center',type=float,nargs=3);ap.add_argument('--size',type=float)
ap.add_argument('--pixels',type=int,default=1100);ap.add_argument('--modes',nargs='+',default=['color'],choices=['color','roughness','metallic','ao','ao_base','ao_range','rough_base','rough_structure','ao_pre_grade','rough_isolated','ao_support','rough_ao_only','rough_detail_only','rough_detail_mask'])
ap.add_argument('--controls',type=Path)
a=ap.parse_args(sys.argv[sys.argv.index('--')+1:])
a.target.parent.mkdir(parents=True,exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(a.asset.resolve()))
sc=bpy.context.scene
sc.render.engine='CYCLES';sc.cycles.samples=3;sc.cycles.use_denoising=False
sc.cycles.max_bounces=0;sc.render.film_transparent=True;sc.render.image_settings.color_mode='RGBA'
sc.view_settings.view_transform='Standard';sc.view_settings.look='None'
sc.render.resolution_x=sc.render.resolution_y=a.pixels
sc.render.resolution_percentage=100
try:
 pref=bpy.context.preferences.addons['cycles'].preferences
 pref.compute_device_type='OPTIX';pref.refresh_devices()
 for dev in pref.devices:dev.use=dev.type=='OPTIX'
 if any(dev.use for dev in pref.devices):sc.cycles.device='GPU'
except Exception:pass
bpy.context.view_layer.update()
corn=[o.matrix_world@Vector(c) for o in sc.objects if o.type=='MESH' for c in o.bound_box]
lo,hi=[Vector(f(v[i] for v in corn) for i in range(3)) for f in (min,max)]
center=Vector(a.center) if a.center else (lo+hi)*.5
scale=a.size or (hi-lo).length*1.04
cam=bpy.data.objects.new('Readback',bpy.data.cameras.new('Readback'))
sc.collection.objects.link(cam);sc.camera=cam;cam.data.type='ORTHO'
cam.data.ortho_scale=scale;cam.data.clip_start=scale*.002;cam.data.clip_end=scale*8
mats=[]
for mat in bpy.data.materials:
 if not mat.use_nodes:continue
 nt=mat.node_tree
 out=next((n for n in nt.nodes if n.type=='OUTPUT_MATERIAL'),None)
 shader=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
 if not out or not shader:continue
 em=nt.nodes.new('ShaderNodeEmission');nt.links.new(em.outputs[0],out.inputs['Surface'])
 oc=next((n.inputs.get('Occlusion') for n in nt.nodes if n.type=='GROUP' and n.inputs.get('Occlusion') is not None),None)
 mats.append((mat,em,{'color':shader.inputs['Base Color'],'roughness':shader.inputs['Roughness'],'metallic':shader.inputs['Metallic'],'ao':oc}))
if a.controls:
 meshes=[o.data for o in sc.objects if o.type=='MESH']
 if any(len(m.uv_layers)<2 for m in meshes) or len({m.uv_layers[1].name for m in meshes})!=1:
  ap.error('Controls require one common atlas on TEXCOORD_1')
 for mat,em,channels in mats:
  nt=mat.node_tree
  uv=nt.nodes.new('ShaderNodeUVMap');uv.uv_map=meshes[0].uv_layers[1].name
  for fn,modes in [('AOCompare',('ao_base','ao_range')),('RoughCompare',('rough_base','rough_structure')),('AOLayer',('ao_pre_grade','rough_isolated','ao_support')),('RoughDetail',('rough_ao_only','rough_detail_only','rough_detail_mask'))]:
   if not set(modes).intersection(a.modes):continue
   tex=nt.nodes.new('ShaderNodeTexImage')
   tex.image=bpy.data.images.load(str((a.controls/(fn+'.png')).resolve()),check_existing=True)
   tex.image.colorspace_settings.name='Non-Color'
   nt.links.new(uv.outputs[0],tex.inputs[0])
   sep=nt.nodes.new('ShaderNodeSeparateColor');nt.links.new(tex.outputs[0],sep.inputs[0])
   for idx,key in enumerate(modes):
    tmp=nt.nodes.new('ShaderNodeMath')
    nt.links.new(sep.outputs[idx],tmp.inputs[0]);channels[key]=tmp.inputs[0]
elif set(a.modes)-{'ao','color','roughness','metallic'}:
 ap.error('--controls is required for control maps')
for mode in a.modes:
 missed=[]
 for mat,em,channels in mats:
  nt=mat.node_tree;dst=em.inputs[0];src=channels[mode]
  for l in list(dst.links):nt.links.remove(l)
  if src is None:missed.append(mat.name);dst.default_value=(1,1,1,1)
  elif src.is_linked:nt.links.new(src.links[0].from_socket,dst)
  elif mode=='color':dst.default_value=src.default_value
  else:dst.default_value=(src.default_value,)*3+(1,)
 if missed:print('Not available',mode,missed,flush=True)
 if len(missed)==len(mats):continue
 sc.view_settings.view_transform='Standard' if mode=='color' else 'Raw'
 for i,ang in enumerate(a.views):
  t,p=radians(ang),radians(a.pitch)
  cam.location=center+Vector((sin(t)*cos(p),-cos(t)*cos(p),sin(p)))*scale*3
  cam.rotation_euler=((center-cam.location).to_track_quat('-Z','Y')@Quaternion((0,0,1),radians(a.roll))).to_euler()
  sc.render.filepath=str(a.target.resolve())+'-'+mode+'-'+str(i)+'.png'
  bpy.ops.render.render(write_still=True)
