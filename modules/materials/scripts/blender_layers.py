"""Inspect Blender material sharing or add reversible layers on named object slots."""
import argparse
import json
import math
from pathlib import Path
import sys
import bpy

def inventory():
    usage = {}
    for ob in bpy.context.scene.objects:
        for slot in ob.material_slots:
            if slot.material:
                usage.setdefault(slot.material.name_full, []).append(ob.name_full)
    result = []
    for mat in bpy.data.materials:
        if mat.name_full not in usage:
            continue
        nt = mat.node_tree
        maps, visited = [], set()
        def visit(tree):
            if not tree or tree.as_pointer() in visited:
                return
            visited.add(tree.as_pointer())
            for n in tree.nodes:
                if n.type == "GROUP":
                    visit(n.node_tree)
                if n.type in ("TEX_IMAGE", "TEX_ENVIRONMENT"):
                    im = n.image
                    maps.append(dict(node=n.name, image=im.name if im else None,
                                     space=im.colorspace_settings.name if im else None,
                                     packed=bool(im and im.packed_file)))
        visit(nt)
        result.append(dict(material=mat.name_full, objects=sorted(set(usage[mat.name_full])),
                           image_nodes=maps, nodes=[n.name for n in nt.nodes] if nt else []))
    return result

def unit(x, field):
    if type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 1:
        raise ValueError(field+" must be between zero and one")
    return x

def plan(edits):
    if not isinstance(edits, list) or not edits:
        raise ValueError("Expected a non-empty JSON array")
    allowed = {"objects","material","strength","mask_node","channel","roughness","metallic","base_linear"}
    result, used = [], set()
    for e in edits:
        if not isinstance(e, dict) or set(e)-allowed:
            raise ValueError("Check edit keys against the documented schema")
        unit(e.get("strength",1), "strength")
        if not any(key in e for key in ("roughness","metallic","base_linear")):
            raise ValueError("No target value supplied")
        for k in ("roughness","metallic"):
            if k in e:
                unit(e[k],k)
        if "base_linear" in e:
            c = e["base_linear"]
            if not isinstance(c,list) or len(c)!=3:
                raise ValueError("base_linear requires an RGB array")
            for v in c:
                unit(v,"base_linear")
        names = e["objects"]
        if not isinstance(names,list) or not names or not all(isinstance(n,str) for n in names):
            raise ValueError("List exact object names")
        mat = bpy.data.materials[e["material"]]
        tree = mat.node_tree
        if mat.library or not tree or mat.animation_data or tree.animation_data:
            raise ValueError("Use a local non-animated node material")
        outputs = [n for n in tree.nodes if n.type=="OUTPUT_MATERIAL" and n.is_active_output]
        if len(outputs)!=1 or not outputs[0].inputs["Surface"].links:
            raise ValueError("A unique, connected active output is required")
        surf = outputs[0].inputs["Surface"].links[0].from_node
        if surf.type!="BSDF_PRINCIPLED" or surf.mute:
            raise ValueError("Use a manual edit for custom shader chains")
        if "mask_node" in e:
            mask = tree.nodes[e["mask_node"]]
            if (mask.type!="TEX_IMAGE" or mask.mute or not mask.image
                    or mask.image.colorspace_settings.name!="Non-Color"):
                raise ValueError("Select an existing top-level Non-Color image node")
            if e.get("channel") not in ("R","G","B"):
                raise ValueError("Specify mask channel R, G or B")
        elif "channel" in e:
            raise ValueError("channel requires mask_node")
        slots = []
        for name in names:
            obj = bpy.context.scene.objects[name]
            if obj.library or obj.override_library or obj.type!="MESH":
                raise ValueError(f"{name} must be a local mesh")
            idxs = [i for i,s in enumerate(obj.material_slots) if s.material==mat]
            if not idxs:
                raise ValueError(f"{name} does not use {mat.name}")
            for i in idxs:
                if (name,i) in used:
                    raise ValueError("Repeated slot in edit plan")
                used.add((name,i))
                slots.append((obj,i))
        result.append((mat,surf.name,slots,e))
    return result

def apply(item):
    src, name, slots, edit = item
    mat = src.copy()
    mat.name = src.name+" · Layer"
    tree = mat.node_tree
    surf = tree.nodes[name]
    def add(kind, label, x, y):
        n = tree.nodes.new(kind)
        n.name = label
        n.label = label
        n.location = (surf.location.x+x, surf.location.y+y)
        return n
    strength = add("ShaderNodeValue","Layer strength",-850,300)
    factor = strength.outputs[0]
    factor.default_value = edit.get("strength",1.)
    if "mask_node" in edit:
        mask = tree.nodes[edit["mask_node"]]
        split = add("ShaderNodeSeparateColor","Mask channel",-850,110)
        tree.links.new(mask.outputs["Color"],split.inputs[0])
        mul = add("ShaderNodeMath","Masked strength",-620,240)
        mul.operation = "MULTIPLY"
        mul.use_clamp = True
        tree.links.new(factor,mul.inputs[0])
        tree.links.new(split.outputs["RGB".index(edit["channel"])],mul.inputs[1])
        factor = mul.outputs[0]
    for j,(key,title) in enumerate((("base_linear","Base Color"),("metallic","Metallic"),("roughness","Roughness"))):
        if key not in edit:
            continue
        target = surf.inputs[title]
        mix = add("ShaderNodeMix","Layer · "+title,-290,260-235*j)
        rgb = key=="base_linear"
        mix.data_type = "RGBA" if rgb else "FLOAT"
        mix.clamp_factor = True
        mix.clamp_result = False
        if rgb:
            mix.blend_type = "MIX"
        active = {s.name:s for s in mix.inputs if s.enabled and s.name in ("A","B","Factor")}
        first, second = active["A"],active["B"]
        tree.links.new(factor,active["Factor"])
        if target.is_linked:
            tree.links.new(target.links[0].from_socket,first)
        else:
            first.default_value = target.default_value
        second.default_value = [*edit[key],1.] if rgb else edit[key]
        result = next(s for s in mix.outputs if s.enabled)
        tree.links.new(result,target)
    for ob,i in slots:
        ob.material_slots[i].link = "OBJECT"
        ob.material_slots[i].material = mat
    return mat.name

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan",type=Path)
    parser.add_argument("--out",type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        parser.error("Use Blender in background mode with a saved file")
    if bool(args.plan)!=bool(args.out):
        parser.error("Both --plan and --out are required to edit")
    result = {"scene":bpy.context.scene.name,"materials":inventory()}
    if args.plan:
        dst = args.out.resolve()
        if dst.exists() or dst.suffix.lower()!=".blend" or dst==Path(bpy.data.filepath).resolve():
            parser.error("Choose a new .blend file")
        pending = plan(json.loads(args.plan.read_text(encoding="utf-8-sig")))
        result["layers"] = [apply(item) for item in pending]
        dst.parent.mkdir(parents=True,exist_ok=True)
        saved = bpy.ops.wm.save_as_mainfile(filepath=str(dst),copy=True,relative_remap=True)
        if "FINISHED" not in saved or not dst.is_file():
            raise RuntimeError("Save failed")
    print("SURFACE_REPORT",json.dumps(result, ensure_ascii=True))

if __name__=="__main__":
    main()
