"""Blender helper. Make one independent, editable PBR material without touching existing slots."""
from pathlib import Path
import math
import sys

import bpy

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import cc0_library as library


def make_material(ident, project, *, uv_name=None, repeats=(1.0,1.0), angle_degrees=0.0,
                  normal_strength=1.0, metallic_if_absent=None, pack=True):
    """Use only on a verified UV channel. User assigns the returned material to appropriate faces."""
    row = library.lookup(ident, kind='pbr')
    images = row['channels']
    if 'Metalness' not in images and metallic_if_absent is None:
        raise ValueError('No Metalness channel. Specify metallic_if_absent based on the exposed surface.')
    if metallic_if_absent is not None and not 0<=metallic_if_absent<=1:
        raise ValueError('Metallicity must be in [0, 1]')
    if len(repeats)!=2 or not all(math.isfinite(v) and v>0 for v in repeats):
        raise ValueError('Use two positive UV repeat counts')
    if not 0<=normal_strength<=10 or not math.isfinite(angle_degrees):
        raise ValueError('Check normal strength and UV rotation')
    # Reorienting sampled tangent directions would require a corresponding change of frame.
    if angle_degrees % 360 != 0:
        raise ValueError('Align direction in the UV map and recalculate tangents before binding.')
    material = bpy.data.materials.new('ambientCG · '+ident)
    material.use_nodes = True
    material['cc0_id'] = ident
    material['source'] = row['asset']
    material['source_license'] = 'CC0-1.0'
    nt = material.node_tree
    nt.nodes.clear()
    loaded = []

    def node(typ, x, y, label=''):
        n = nt.nodes.new(typ)
        n.location = (x,y)
        if label:
            n.label = label
        return n

    try:
        output = node('ShaderNodeOutputMaterial',530,210)
        shader = node('ShaderNodeBsdfPrincipled',155,210)
        nt.links.new(shader.outputs[0],output.inputs['Surface'])
        coords = node('ShaderNodeUVMap',-1080,140)
        coords.uv_map = uv_name or ''
        mapping = node('ShaderNodeMapping',-870,140)
        mapping.inputs['Scale'].default_value = (*repeats,1)
        nt.links.new(coords.outputs['UV'], mapping.inputs['Vector'])

        def texture(key,y):
            entry = images[key]
            source = library.ROOT/entry['path']
            tex = node('ShaderNodeTexImage',-575,y,key)
            img = bpy.data.images.load(str(source),check_existing=False)
            loaded.append(img)
            img.colorspace_settings.name = 'sRGB' if key=='Color' else 'Non-Color'
            img['source_sha256'] = entry['sha256']
            img['cc0_id'] = ident
            if pack:
                img.pack()
            tex.image = img
            nt.links.new(mapping.outputs['Vector'],tex.inputs['Vector'])
            return tex.outputs['Color']

        nt.links.new(texture('Color',500),shader.inputs['Base Color'])
        nt.links.new(texture('Roughness',220),shader.inputs['Roughness'])
        if 'Metalness' in images:
            nt.links.new(texture('Metalness',-60),shader.inputs['Metallic'])
        else:
            shader.inputs['Metallic'].default_value = metallic_if_absent
        normal = node('ShaderNodeNormalMap',-185,-310,'Tangent +Y')
        normal.space = 'TANGENT'
        normal.uv_map = uv_name or ''
        normal.inputs['Strength'].default_value = normal_strength
        nt.links.new(texture('NormalGL',-340),normal.inputs['Color'])
        nt.links.new(normal.outputs['Normal'],shader.inputs['Normal'])
        if 'Opacity' in images:
            nt.links.new(texture('Opacity',-620),shader.inputs['Alpha'])
        # Displacement and tile AO remain available separately. Neither supplies assembly occlusion.
        library.record(project,[ident])
        return material
    except Exception:
        bpy.data.materials.remove(material)
        for img in loaded:
            if not img.users:
                bpy.data.images.remove(img)
        raise
