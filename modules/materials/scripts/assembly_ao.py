"""Per-assembly UV1 occlusion baking. Call prepare(obj), bake(...) on a disposable evaluated copy."""
import bpy, math, sys, time, json
import numpy as np
from pathlib import Path
start=time.time()
def log(*v):print(round(time.time()-start,2),*v,flush=True)
def gpu(sc):
 sc.render.engine='CYCLES'
 try:
  pref=bpy.context.preferences.addons['cycles'].preferences
  for backend in ('OPTIX','CUDA','HIP','METAL','ONEAPI'):
   try:
    pref.compute_device_type=backend;pref.refresh_devices()
    for d in pref.devices:d.use=d.type==backend
    if any(d.use for d in pref.devices):
     sc.cycles.device='GPU';log(backend);return
   except Exception:pass
 except Exception:pass
 sc.cycles.device='CPU'
def evaluated(objs):
 bpy.ops.object.select_all(action='DESELECT')
 for ob in objs:
  ob.select_set(True)
 bpy.context.view_layer.objects.active=objs[0]
 bpy.ops.object.convert(target='MESH')
 log('converted')
 for o in objs:
  if len(o.data.uv_layers)!=1:raise ValueError('This helper expects exactly one existing UV set on '+o.name)
  o.data.uv_layers.new(name='AssemblyAO',do_init=False)
  o.data.uv_layers.active_index=1
  o.data.uv_layers[1].active_render=True
def atlas(objs,size):
 log('packing',len(objs),sum(len(o.data.polygons) for o in objs))
 bpy.ops.object.mode_set(mode='EDIT')
 bpy.ops.mesh.select_all(action='SELECT')
 bpy.ops.uv.smart_project(angle_limit=math.radians(66),margin_method='ADD',island_margin=3.5/size,area_weight=.35,correct_aspect=False,scale_to_bounds=False)
 bpy.ops.object.mode_set(mode='OBJECT')
 log('packed')
def material_maps(source, target, mode, near, far, samples):
 m=source.copy();nt=m.node_tree;new=nt.nodes.new
 shader=next((n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'),None)
 output=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
 em=new('ShaderNodeEmission')
 # Explicitly bind source images to layer zero. Do not rebake an earlier result.
 uv=new('ShaderNodeUVMap');uv.uv_map='SurfacePrimary'
 for n in list(nt.nodes):
  if n.type=='TEX_IMAGE' and not n.inputs['Vector'].is_linked:nt.links.new(uv.outputs['UV'],n.inputs['Vector'])
 rgb=new('ShaderNodeCombineColor')
 if mode=='base':
  if not shader:raise ValueError('Supply a Principled surface')
  rgb.inputs[0].default_value=1.
  for i,ch in [(1,'Roughness'),(2,'Metallic')]:
   src=shader.inputs[ch]
   if src.is_linked:nt.links.new(src.links[0].from_socket,rgb.inputs[i])
   else:rgb.inputs[i].default_value=src.default_value
  nt.links.new(rgb.outputs[0],em.inputs[0])
 if mode=='ao':
  for i,dist in enumerate((near,far)):
   node=new('ShaderNodeAmbientOcclusion');node.inputs['Distance'].default_value=dist;node.samples=samples
   nt.links.new(node.outputs['AO'],rgb.inputs[i])
  rgb.inputs[2].default_value=1.
  nt.links.new(rgb.outputs[0],em.inputs[0])
 if mode in ('fields','structure','receiver','micro'):
  vc=new('ShaderNodeVertexColor');vc.layer_name=dict(fields='AssemblyResponse',structure='SurfaceStructure',receiver='AOReceiver',micro='RoughPart')[mode]
  nt.links.new(vc.outputs['Color'],em.inputs[0])
 nt.links.new(em.outputs[0],output.inputs['Surface'])
 im=new('ShaderNodeTexImage');im.image=target;im.select=True;nt.nodes.active=im
 return m
def store_map(img,data,file):
 img.pixels.foreach_set(data.astype(np.float32,copy=False).ravel());img.update()
 img.filepath_raw=str(file);img.file_format='PNG';img.save()
def bake(objs,size,near,far,out,samples=32,strength=.79,local_weight=.445,plan=None):
 import surface_fields as sf
 import ao_receivers as ar
 from assembly_check import classify
 plan=plan or {};profile=sf.controls(plan);expanded=profile['range']
 if not 0<=strength<=1 or not 0<=local_weight<=1:raise ValueError('AO weights range from 0 to 1')
 receivers=ar.parse(plan)
 import rough_uv1 as rd
 detail=rd.plan_for(plan,receivers)
 hits=set()
 if receivers:groups,_=classify(objs,plan)
 sc=bpy.context.scene
 gpu(sc);samples_before=sc.cycles.samples;denoise=sc.cycles.use_denoising
 sc.cycles.samples=1;sc.cycles.use_denoising=False
 img=bpy.data.images.new('AssemblyORM',width=size,height=size,alpha=False,float_buffer=False,is_data=True)
 img.colorspace_settings.name='Non-Color';img.generated_color=(0,0,0,1)
 bpy.ops.object.select_all(action='DESELECT')
 tmp=[]
 for o in objs:
  q=o.copy();q.data=o.data.copy();sc.collection.objects.link(q);q.select_set(True)
  if receivers:ar.tag(q,o,groups,receivers,hits)
  rd.tag(q,detail)
  o.hide_render=True;tmp.append(q)
 if len(hits)!=len(receivers):raise ValueError('AO receiver has no matching faces')
 bpy.context.view_layer.objects.active=tmp[0];bpy.ops.object.join()
 q=bpy.context.object;q.data.uv_layers.active_index=1;q.data.uv_layers[1].active_render=True
 original=list(q.data.materials)
 data=np.empty((size,size,4),np.float32)
 planes={}
 for mode in ['base','fields','ao']+(['wide'] if expanded!=1 else [])+(['structure'] if plan.get('surfaces') else [])+(['receiver'] if receivers else [])+(['micro'] if detail else []):
  scale=expanded if mode=='wide' else 1.
  slots=[material_maps(m,img,'ao' if mode=='wide' else mode,near*scale,far*scale,samples) for m in original]
  for i,m in enumerate(slots):q.data.materials[i]=m
  log('bake',mode,size)
  bpy.ops.object.bake(type='EMIT',margin=0 if mode=='micro' else 4,margin_type='EXTEND',use_clear=True,use_selected_to_active=False,uv_layer='AssemblyAO')
  img.pixels.foreach_get(data.ravel())
  planes[mode]=np.rint(data[:,:,:3]*255).astype(np.uint8)
  for i,m in enumerate(original):q.data.materials[i]=m
  for m in slots:bpy.data.materials.remove(m)
 bpy.data.objects.remove(q,do_unlink=True)
 base,field,ao=(planes[k] for k in ['base','fields','ao'])
 before=ao;ao=planes.get('wide',ao)
 valid=(base[:,:,0]>240)&(ao[:,:,2]>240)
 if not valid.any():raise RuntimeError('Empty assembly atlas')
 log('coverage',float(valid.mean()))
 combined=np.ones_like(base)*255
 aoabc=np.full_like(base,255)
 roughabc=np.zeros_like(base)
 delta=np.zeros((size,size),np.float32)
 for i in range(0,size,256):
  sl=slice(i,i+256)
  visible=ao[sl,:,:2].astype(np.float32)/255
  masks=(field[sl].astype(np.float32)-127.5)/255
  masks[abs(masks)<.005]=0
  # Dry deposition is interrupted by motion. A protected cavity is not intrinsically a wear mark.
  static,sliding,dust=[masks[:,:,c] for c in range(3)]
  g=base[sl,:,1].astype(np.float32)
  if 'structure' in planes:
   structure=planes['structure'][sl].astype(np.float32)/255
   z,extra=sf.mix(masks,structure,visible,g/255,plan.get('realism',.7))
   extra+=dust*visible[:,:,1]*np.clip(1-np.abs(sliding)*6.,0,1)
  else:
   z=static+sliding
   extra=dust*visible[:,:,1]*np.clip(1-np.abs(sliding)*6.,0,1)
  for chan,vis,curve in [(0,before[sl,:,:2].astype(np.float32)/255,None),(1,visible,None),(2,visible,profile)]:
   aoabc[sl,:,chan]=np.rint(255*sf.occlude(vis,strength,local_weight,curve))
  combined[sl,:,0]=aoabc[sl,:,2]
  def adjust(t):
   return np.where(abs(t)>.003,np.minimum(np.maximum(np.rint(g+t*255),np.minimum(g,12)),np.maximum(g,249)),g)
  combined[sl,:,1]=adjust(z+extra)
  roughabc[sl,:,0]=g
  roughabc[sl,:,1]=adjust(z)
  roughabc[sl,:,2]=combined[sl,:,1]
  combined[sl,:,2]=base[sl,:,2]
  delta[sl]=(combined[sl,:,1].astype(np.float32)-g)/255
 spatial=None
 local_support=None
 if 'spatial_contacts' in plan:
  import surface_contacts as sp
  values,covered=sp.from_plan(objs,plan,size,out)
  if not np.any(covered & valid):raise ValueError('No valid intersection with baked UV1')
  prior=(field[:,:,:2].astype(np.float32)-127.5)/255.
  prior[np.abs(prior)<.005]=0.
  before_g=combined[:,:,1].copy()
  combined=sp.apply_contact(combined,values,covered & valid,prior.sum(2),3)
  change=combined[:,:,1].astype(np.int16)-before_g
  roughabc[:,:,1]=np.clip(roughabc[:,:,1].astype(np.int16)+change,0,255)
  roughabc[:,:,2]=combined[:,:,1]
  delta[:]=(combined[:,:,1].astype(np.float32)-base[:,:,1])/255.
  spatial=dict(brighter=int(np.count_nonzero(valid & (change>1))),darker=int(np.count_nonzero(valid & (change<-1))))
  if not sum(spatial.values()):raise ValueError('No effective spatial response in output')
  local_support=np.rint(np.clip(values*7.5,0.,1.)*255).astype('u1')
  local_support[~(covered & valid)]=0
  del values,covered,prior,before_g,change
 combined[~valid]=[255,180,0];delta[~valid]=0
 aoabc[~valid]=255;roughabc[~valid]=180
 # All previous layers are complete. This adapter is the sole last-stage writer.
 control,layer=ar.finish(combined,valid,ao,field,receivers,planes.get('receiver'),plan.get('ao_response',{}),local_support)
 aux=[]
 if detail:
  marks,ids,summary=rd.finish(combined,valid,control,planes,receivers,detail)
  layer['rough_detail']=summary
  aux=[(marks,'RoughDetail'),(ids,'RoughNodes')]
 aoabc[:,:,2]=combined[:,:,0]
 roughabc[:,:,2]=combined[:,:,1]
 delta[valid]=(combined[valid,1].astype('f')-base[valid,1])/255.
 report={'ao_response':layer,'strength':strength,'near_weight':local_weight,'distance_scene_units':[near,far],'samples':samples,'size':size,'coverage_including_padding':float(valid.mean()),'percentiles':[1,10,25,50,75,90,99]}
 report.update(occlusion=profile,expanded_distances=[near*expanded,far*expanded],realism=plan.get('realism',.7),surface_rules=len(plan.get('surfaces',[])))
 def diffcount(a,b):return int(np.count_nonzero(a!=b))
 report['pre_dust_changes']=diffcount(roughabc[:,:,1],roughabc[:,:,0])
 report['dust_changes']=diffcount(control[:,:,1],roughabc[:,:,1])
 report['ao_changes']=diffcount(aoabc[:,:,2],aoabc[:,:,0])
 for key,m in [('baseline_ao',aoabc[:,:,0]),('extended_ao',aoabc[:,:,1]),('near',ao[:,:,0]),('far',ao[:,:,1]),('ambient',combined[:,:,0]),('before',base[:,:,1]),('after',combined[:,:,1])]:
  report[key]=[round(float(v/255),4) for v in np.percentile(m[valid],report['percentiles'])]
 report['metal_changes']=int(np.count_nonzero(combined[valid,2]!=base[valid,2]))
 report['rougher_pixels']=int(np.count_nonzero(delta>.015))
 report['smoother_pixels']=int(np.count_nonzero(delta<-.015))
 report['valid_pixels']=int(valid.sum())
 report['difference_range']=[float(delta.min()),float(delta.max())]
 report['mean_abs_change']=float(np.mean(np.abs(delta[valid])))
 for j,key in enumerate(('fixed','sliding','exposed')):
  mask=valid&(abs(field[:,:,j].astype(np.float32)-127.5)>4)
  report[key]=dict(pixels=int(mask.sum()),mean_abs_final_delta=float(np.mean(np.abs(delta[mask]))) if mask.any() else 0)
 if spatial is not None:
  import hashlib
  spatial['evidence_sha256']=hashlib.sha256((out/'SpatialContacts.json').read_bytes()).hexdigest()
  report['spatial_contacts']=spatial
 (out/'response.json').write_text(json.dumps(report,indent=2))
 data[:,:,3]=1
 for value,key in [(aoabc,'AOCompare'),(roughabc,'RoughCompare'),(control,'AOLayer')]+aux:
  for c in range(3):data[:,:,c]=value[:,:,c]/255.
  store_map(img,data,out/(key+'.png'))
 for j in range(3):data[:,:,j]=combined[:,:,0]/255.
 store_map(img,data,out/'AO.png')
 for j in range(3):data[:,:,j]=field[:,:,j]/255.
 data[~valid,:3]=.5
 store_map(img,data,out/'Fields.png')
 data[:,:,0]=combined[:,:,0]/255.
 data[:,:,1]=np.where(valid,base[:,:,1],combined[:,:,1])/255.
 data[:,:,2]=combined[:,:,2]/255.
 store_map(img,data,out/'ControlORM.png')
 data[:,:,1]=combined[:,:,1]/255.
 store_map(img,data,out/'AssemblyORM.png');img.pack()
 for o in objs:
  o.hide_render=False;o.data.uv_layers.active_index=0;o.data.uv_layers[0].active_render=True
  o.data.color_attributes.remove(o.data.color_attributes['AssemblyResponse'])
  if plan.get('surfaces'):o.data.color_attributes.remove(o.data.color_attributes['SurfaceStructure'])
 sc.cycles.samples=samples_before;sc.cycles.use_denoising=denoise
 return img
def attach(img,materials):
 group=bpy.data.node_groups.get('glTF Material Output')
 if not group:
  group=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
  group.interface.new_socket(name='Occlusion', in_out='INPUT', socket_type='NodeSocketFloat')
  group.nodes.new('NodeGroupInput')
 for mat in materials:
  nt=mat.node_tree
  p=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
  oc=next((q for q in nt.nodes if q.type=='GROUP' and q.node_tree==group),None)
  if oc is None:oc=nt.nodes.new('ShaderNodeGroup');oc.node_tree=group
  oc.location=(-40,-565)
  uv=nt.nodes.new('ShaderNodeUVMap');uv.uv_map='AssemblyAO';uv.location=(-1030,-630)
  tex=nt.nodes.new('ShaderNodeTexImage');tex.image=img;tex.location=(-790,-630);tex.width=245;tex.label='Assembly ORM  /  UV 1'
  sep=nt.nodes.new('ShaderNodeSeparateColor');sep.location=(-436,-635)
  nt.links.new(uv.outputs['UV'],tex.inputs['Vector']);nt.links.new(tex.outputs['Color'],sep.inputs[0])
  for i,socket in enumerate((oc.inputs['Occlusion'],p.inputs['Roughness'],p.inputs['Metallic'])):nt.links.new(sep.outputs[i],socket)
def prepare(objs,out,near,far,size=4096,samples=32,plan=None):
 from assembly_check import response,classify
 if not (0<near<far and 64<=size<=8192 and 1<=samples<=128):raise ValueError('Invalid bake parameters')
 if any(obj.type!='MESH' or obj.data.shape_keys or any(m.type=='ARMATURE' for m in obj.modifiers) for obj in objs):raise ValueError('Use static mesh copies only')
 if any(obj.data.color_attributes.get('AssemblyResponse') or len(obj.data.uv_layers)!=1 for obj in objs):raise ValueError('Need a fresh single-UV copy')
 if not objs or not isinstance(plan,dict):raise ValueError('Supply meshes and a relation plan')
 Path(out).mkdir(exist_ok=True,parents=True)
 ids,_=classify(objs,plan)
 levels={}
 for group,value in plan.get('refine',{}).items():
  if type(value)!=int or not 0<=value<=6:raise ValueError('Simple subdivision level must be 0 to 6')
  for name in ids[group]:levels[name]=max(levels.get(name,0),value)
 if levels:
  dg=bpy.context.evaluated_depsgraph_get()
  if sum(len(o.evaluated_get(dg).data.loops)*4**max(0,levels.get(o.name,0)-1) for o in objs)>8000000:raise ValueError('Refine locally, estimated mesh too large')
 for ob in objs:
  if ob.hide_get() or ob.hide_render or not ob.visible_get():raise ValueError('Pass visible meshes only: '+ob.name)
  if not ob.data.materials or any(m is None or not m.node_tree or sum(n.type=='BSDF_PRINCIPLED' for n in m.node_tree.nodes)!=1 for m in ob.data.materials):raise ValueError('Require one Principled shader per material on '+ob.name)
  if ob.data.users>1:ob.data=ob.data.copy()
  n=levels.get(ob.name,0)
  if n:
   mod=ob.modifiers.new('Sampling','SUBSURF');mod.subdivision_type='SIMPLE';mod.levels=n;mod.render_levels=n;mod.uv_smooth='NONE'
 evaluated(objs)
 for o in objs:
  old=o.data.uv_layers[0].name
  if old=='AssemblyAO':raise ValueError('Reserved UV name')
  o.data.uv_layers[0].name='SurfacePrimary'
  for m in o.data.materials:
   for n in m.node_tree.nodes:
    if n.type in {'UVMAP','NORMAL_MAP'} and n.uv_map==old:n.uv_map='SurfacePrimary'
 response(objs,plan,out)
 log('contact masks ready')
 atlas(objs,size)
 materials=set(m for o in objs for m in o.data.materials if m)
 img=bake(objs,size,near,far,Path(out),samples,plan.get('ao_strength',.79),plan.get('ao_near_weight',.445),plan)
 attach(img,materials)
 if objs[0].data.color_attributes.get('SurfacePigment'):
  dyed={m for o in objs if any(o.data.color_attributes['SurfacePigment'].data[i].color[j]<.999 for i in range(len(o.data.vertices)) for j in range(3)) for m in o.data.materials}
  for mat in dyed:
   nt=mat.node_tree;new=nt.nodes.new
   node=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
   base=node.inputs['Base Color']
   mul=new('ShaderNodeMix');mul.data_type='RGBA';mul.blend_type='MULTIPLY';mul.inputs[0].default_value=1
   mul.location=(-287,650);mul.label='Contact pigment • linear'
   if base.is_linked:nt.links.new(base.links[0].from_socket,mul.inputs[6])
   else:mul.inputs[6].default_value=base.default_value
   col=new('ShaderNodeVertexColor');col.layer_name='SurfacePigment';col.location=(-582,674)
   nt.links.new(col.outputs[0],mul.inputs[7]);nt.links.new(mul.outputs[2],base)
  for o in objs:
   if any(m in dyed for m in o.data.materials):o.data.color_attributes.active_color_index=0
   else:o.data.color_attributes.remove(o.data.color_attributes['SurfacePigment'])
 return img
