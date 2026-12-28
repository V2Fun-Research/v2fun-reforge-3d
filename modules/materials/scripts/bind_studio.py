"""Bind compiled UV0 color, roughness, metallic and tangent normals before an assembly bake in Blender."""
from pathlib import Path
import json,hashlib,bpy

def bind(mat,root,normal_scale=1.0):
    root=Path(root).resolve()
    entry=json.loads((root/'basecolor.json').read_text(encoding='utf-8-sig'))[mat.name]
    if not 0<normal_scale<=2:raise ValueError('Specify a nonzero normal scale')
    if not mat.node_tree:raise ValueError('Expected a basic Principled material')
    nt=mat.node_tree
    shader,=[n for n in nt.nodes if n.type=='BSDF_PRINCIPLED']
    maps={}
    for chan,field,h in [('Color','file','sha256'),('ORM','orm','orm_sha256'),('Normal','normal','normal_sha256')]:
        filename=root/entry[field]
        if filename.resolve().parent!=root or hashlib.sha256(filename.read_bytes()).hexdigest()!=entry[h]:
            raise ValueError('Unexpected or stale '+chan+' for '+mat.name)
        maps[chan]=filename
    def node(kind,x,y):
        n=nt.nodes.new(kind)
        n.location=(shader.location.x+x,shader.location.y+y)
        return n
    def tex(chan,y):
        t=node('ShaderNodeTexImage',-760,y);t.image=bpy.data.images.load(str(maps[chan]),check_existing=False)
        t.image.colorspace_settings.name='sRGB' if chan=='Color' else 'Non-Color'
        t.label='Studio / '+chan
        return t
    link=nt.links.new
    color=tex('Color',200)
    link(color.outputs[0],shader.inputs['Base Color'])
    channels=node('ShaderNodeSeparateColor',-340,-145)
    link(tex('ORM',-135).outputs[0],channels.inputs[0])
    link(channels.outputs[1],shader.inputs['Roughness'])
    link(channels.outputs[2],shader.inputs['Metallic'])
    n=node('ShaderNodeNormalMap',-315,-440)
    n.space='TANGENT';n.inputs['Strength'].default_value=normal_scale
    link(tex('Normal',-455).outputs[0],n.inputs['Color'])
    link(n.outputs['Normal'],shader.inputs['Normal'])
    return entry
