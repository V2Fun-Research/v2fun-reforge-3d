"""Create an editable Blender review copy after the standard GLB has been baked.
Use blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ao_mix_blender.py -- PROJECT OUT.blend
"""
from pathlib import Path
import bpy, hashlib, sys, json

GROUP='AO Roughness | 独立修正'
def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def group(detailed=False):
    if GROUP in bpy.data.node_groups:raise ValueError('Start with the unmodified baked project')
    tree=bpy.data.node_groups.new(GROUP,'ShaderNodeTree')
    for name in (('基础','AO 与细节','只开 AO','只开细节') if detailed else ('原粗糙度','含修正')):
        tree.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocketFloat')
    tree.interface.new_socket(name='粗糙度',in_out='OUTPUT',socket_type='NodeSocketFloat')
    raw=tree.nodes.new('NodeGroupInput');raw.location=(-395,35)
    gauge=tree.nodes.new('ShaderNodeValue');gauge.name='Strength'
    gauge.label='独立联动强度   0 关闭   /   1 全开';gauge.width=250;gauge.location=(-445,206)
    gauge.outputs[0].default_value=1.
    mix=tree.nodes.new('ShaderNodeMix');mix.data_type='FLOAT';mix.clamp_factor=True;mix.location=(-72,130)
    result=tree.nodes.new('NodeGroupOutput');result.location=(200,124)
    tree.links.new(gauge.outputs[0],mix.inputs[0])
    tree.links.new(raw.outputs[0],mix.inputs[2])
    tree.links.new(raw.outputs[1],mix.inputs[3])
    if detailed:
        tree.links.new(raw.outputs[2],mix.inputs[3])
        gauge.label='接缝 AO 强度    0 关闭   /   1 全开'
        raw.location=(-670,28)
        gauge.location=(-670,202)
        mix.location=(-307,178)
        mix.label='仅 AO 联动'
        fine=tree.nodes.new('ShaderNodeValue')
        fine.name='DetailStrength'
        fine.label='局部纹理强度    0 关闭   /   1 全开'
        fine.width=245
        fine.location=(-307,326)
        fine.outputs[0].default_value=1.
        def blend(x,y,u,v,fac):
            m=tree.nodes.new('ShaderNodeMix')
            m.data_type='FLOAT'
            m.clamp_factor=True
            m.location=(x,y)
            tree.links.new(fac,m.inputs[0])
            tree.links.new(u,m.inputs[2])
            tree.links.new(v,m.inputs[3])
            return m.outputs[0]
        both=blend(-307,-68,raw.outputs[3],raw.outputs[1],gauge.outputs[0])
        end=blend(-38,122,mix.outputs[0],both,fine.outputs[0])
        tree.links.new(end,result.inputs[0])
    else:tree.links.new(mix.outputs[0],result.inputs[0])
    return tree

def insert(mat,path,tree,detail=None):
    nt=mat.node_tree
    bs=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    dst=bs.inputs['Roughness']
    if not dst.is_linked:raise ValueError('Bind the baked roughness before adding the review control')
    origin=dst.links[0].from_socket
    if origin.node.type!='SEPARATE_COLOR' or origin!=origin.node.outputs[1]:
        raise ValueError('Expected a packed ORM green channel on '+mat.name)
    baked=origin.node.inputs[0].links[0].from_node
    if baked.type!='TEX_IMAGE' or not baked.image or list(baked.image.size[:])==[0,0]:
        raise ValueError('Missing ORM')
    im=bpy.data.images.load(str(path),check_existing=True)
    im.colorspace_settings.name='Non-Color'
    if list(im.size[:])!=list(baked.image.size[:]):raise ValueError('Mismatched control')
    if not im.packed_file:im.pack()
    im.buffers_free()
    def node(kind,x,y):
        n=nt.nodes.new(kind)
        n.location=(bs.location.x+x,bs.location.y+y)
        return n
    img=node('ShaderNodeTexImage',-855,-1050);img.image=im;img.label='G 原粗糙度   /   B 授权范围'
    img.interpolation=baked.interpolation;img.extension=baked.extension;img.projection=baked.projection
    if baked.inputs[0].is_linked:nt.links.new(baked.inputs[0].links[0].from_socket,img.inputs[0])
    split=node('ShaderNodeSeparateColor',-541,-1060)
    nt.links.new(img.outputs[0],split.inputs[0])
    ctrl=node('ShaderNodeGroup',-310,-900);ctrl.node_tree=tree;ctrl.width=233;ctrl.label='AO 粗糙度 · Tab 调强度'
    nt.links.new(split.outputs[1],ctrl.inputs[0])
    nt.links.new(origin,ctrl.inputs[1])
    if detail is not None:
        aux=bpy.data.images.load(str(detail),check_existing=True)
        aux.colorspace_settings.name='Non-Color'
        if list(aux.size[:])!=list(im.size[:]):raise ValueError('Mismatched roughness maps')
        if not aux.packed_file:aux.pack()
        aux.buffers_free()
        tex=node('ShaderNodeTexImage',-855,-1430)
        tex.image=aux
        tex.label='R 仅 AO   /   G 仅细节'
        tex.interpolation=baked.interpolation;tex.extension=baked.extension;tex.projection=baked.projection
        if baked.inputs[0].is_linked:nt.links.new(baked.inputs[0].links[0].from_socket,tex.inputs[0])
        ch=node('ShaderNodeSeparateColor',-541,-1400)
        nt.links.new(tex.outputs[0],ch.inputs[0])
        nt.links.new(ch.outputs[0],ctrl.inputs[2]);nt.links.new(ch.outputs[1],ctrl.inputs[3])
        ctrl.label='接缝与细节 · Tab 分别调节'
    nt.links.new(ctrl.outputs[0],dst)
    for n in nt.nodes:n.select=n==ctrl
    nt.nodes.active=ctrl
    baked.image.buffers_free()

def build(root,dst):
    root=root.resolve()
    if dst.exists() or dst.suffix.lower()!='.blend':raise ValueError('Choose a new .blend output path')
    manifest=root/'evidence/ao-response.json'
    export=root/'exports' if (root/'exports/asset.blend').is_file() else root
    if manifest.is_file():
        info=json.loads(manifest.read_text('utf-8-sig'))
        if sha(export/'asset.glb')!=info['asset_sha256']:raise ValueError('Mismatched export')
    else:
        receipt=next((f for f in (root/'evidence/verification.json',root/'readback.json') if f.is_file()),None)
        if not receipt:raise ValueError('Run check_response.py to readback.json first')
        check=json.loads(receipt.read_text('utf8'))
        if sha(export/'asset.glb')!=check['sha256']:raise ValueError('Stale assembly verification')
        if sha(root/'Textures/AOLayer.png')!=check['controlled']['AOLayer_sha256']:raise ValueError('Wrong UV1 controls')
    bpy.ops.wm.open_mainfile(filepath=str(export/'asset.blend'),load_ui=False,use_scripts=False)
    if not manifest.is_file():
        record=dict(control='Textures/AOLayer.png',sha256=check['controlled']['AOLayer_sha256'])
        if 'RoughDetail_sha256' in check['controlled']:
            record.update(detail='Textures/RoughDetail.png',detail_sha256=check['controlled']['RoughDetail_sha256'])
        info=dict(controls={mat.name:record for ob in bpy.context.scene.objects if ob.type=='MESH' for mat in ob.data.materials if mat})
    if not info['controls']:raise ValueError('No receivers')
    detailed=all('detail' in r for r in info['controls'].values())
    if any('detail' in r for r in info['controls'].values())!=detailed:raise ValueError('Incomplete details')
    g=group(detailed)
    for name,r in info['controls'].items():
        file=(root/r['control']).resolve()
        if not file.is_relative_to(root) or sha(file)!=r['sha256']:raise ValueError('Missing control for '+name)
        extra=None
        if detailed:
            extra=(root/r['detail']).resolve()
            if not extra.is_relative_to(root) or sha(extra)!=r['detail_sha256']:raise ValueError('Invalid detail '+name)
        insert(bpy.data.materials[name],file,g,extra)
    text=bpy.data.texts.new('阅读我 - AO 粗糙度')
    if detailed:
        text.write('在任意材质选择「接缝与细节」节点并按 Tab。所有材质共用两个独立强度开关。AO 强度控制接触区与褶谷对粗糙度的影响，纹理强度控制磨光点、划痕和粗糙细点。两项设 0 可还原初始粗糙度，两项设 1 为交付状态。两项仅控制粗糙度，AO 图本身和其他贴图不变。GLB 使用已烘焙的 ORM。更改后重新导出前需把新结果烘回 G。')
    else:text.write('在着色器编辑器里选择任一材质的「AO 粗糙度」节点，按 Tab，修改「独立联动强度」。所有材质共享此开关。0 还原原粗糙度，1 为交付状态。AO、颜色、法线、金属度不跟随此开关。GLB 使用预先烘焙的标准 ORM。需要重新导出时把指定强度烘焙回 G 通道。')
    for im in bpy.data.images:
        if im.source=='FILE' and im.users and not im.packed_file:im.pack()
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(dst),compress=True,relative_remap=True)
    bpy.ops.wm.open_mainfile(filepath=str(dst),load_ui=False,use_scripts=False)
    check=bpy.data.node_groups[GROUP]
    assert check.nodes['Strength'].outputs[0].default_value==1.
    if detailed:
        assert check.nodes['DetailStrength'].outputs[0].default_value==1.
        assert sum(n.type=='MIX' for n in check.nodes)==3
    for name in info['controls']:
        nodes=bpy.data.materials[name].node_tree.nodes
        bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
        ctrl=bs.inputs['Roughness'].links[0].from_node
        assert ctrl.node_tree==check and all(s.is_linked for s in ctrl.inputs[:4 if detailed else 2])
        assert all(n.image and n.image.packed_file for n in nodes if n.type=='TEX_IMAGE')
        assert bs.inputs['Metallic'].links[0].from_node==ctrl.inputs[1].links[0].from_node
    print('Verified embedded AO review controller',len(info['controls']),dst.stat().st_size,flush=True)

if __name__=='__main__':
    a=sys.argv[sys.argv.index('--')+1:]
    build(Path(a[0]),Path(a[1]).resolve())
