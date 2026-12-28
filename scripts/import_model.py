"""Read a static model already supplied to Codex in a disposable Blender process.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
    -P import_model.py -- --source asset.blend --out EMPTY_DIR \
    --collection "Asset" --preview

Choose a collection (including children), or repeat --object for exact mesh
names. A .blend with multiple visible meshes requires a deliberate choice.
FBX/OBJ start in an empty scene. GLB is inspected in place, never re-exported.
"""
import argparse
import json
import shutil
import struct
import sys
import tempfile
from pathlib import Path, PureWindowsPath

import bpy
from mathutils import Vector


def check(ok, message):
    if not ok:
        raise ValueError(message)


def done(result):
    check("FINISHED" in result, "Blender operator failed")


def inspect_glb(path):
    with path.open("rb") as f:
        magic, version, length, size, kind = struct.unpack("<4sIII4s", f.read(20))
        check((magic, version, length, kind) == (b"glTF", 2, path.stat().st_size, b"JSON")
              and 0 < size <= length - 20, "Invalid GLB header")
        doc = json.loads(f.read(size))
    for resource in doc.get("buffers", []) + doc.get("images", []):
        uri = resource.get("uri")
        check(uri is None or uri.startswith("data:"), "GLB must have embedded resources")
    check(doc.get("meshes"), "GLB contains no meshes")
    return doc


def import_obj(path):
    """Rewrite sidecar references in a private copy. Never search for files."""
    root = path.parent

    def local(base, name, extensions):
        name = name.strip().strip('"')
        check(name and not PureWindowsPath(name).anchor and ":" not in name,
              "OBJ resources must use relative paths")
        resource = (base / name.replace("\\", "/")).resolve()
        check(resource.is_relative_to(root) and resource.suffix.lower() in extensions,
              "OBJ resource outside the asset folder or unsupported file type")
        check(resource.is_file(), "Missing OBJ resource: " + resource.name)
        return resource

    def records(file):
        with file.open(encoding="utf-8-sig") as stream:
            for line in stream:
                line = line.partition("#")[0].strip()
                if not line:
                    continue
                check("\0" not in line and not line.endswith("\\"),
                      "Malformed or continued OBJ/MTL directive")
                parts = line.split(None, 1)
                yield parts[0], parts[1] if len(parts) > 1 else ""

    def remap_texture(material, value):
        # Handle common exporter options without splitting filenames on spaces.
        options = []
        while value.startswith("-"):
            key, value = value.split(None, 1)
            options.append(key)
            if key in {"-o", "-s", "-t"}:
                for _ in range(3):
                    number, _, rest = value.partition(" ")
                    try:
                        float(number)
                    except ValueError:
                        break
                    options.append(number)
                    value = rest.lstrip()
            else:
                check(key in {"-blendu", "-blendv", "-boost", "-mm", "-texres", "-clamp",
                              "-bm", "-imfchan", "-type", "-cc", "-colorspace"},
                      "Unsupported MTL texture option: " + key)
                for _ in range(2 if key == "-mm" else 1):
                    arg, value = value.split(None, 1)
                    check(not any(x in arg for x in ":/\\"), "Invalid MTL option")
                    options.append(arg)
        tex = local(material.parent, value, {".jpg", ".jpeg", ".png", ".webp", ".tga",
                                             ".exr", ".bmp", ".tiff", ".tif", ".hdr"})
        if tex not in images:
            images[tex] = f"texture{len(images)}{tex.suffix}"
            shutil.copyfile(tex, tmp / images[tex])
        return " ".join(options + [images[tex]])

    with tempfile.TemporaryDirectory(prefix="model_obj_") as tmpdir:
        tmp, images, libs = Path(tmpdir), {}, []
        obj = tmp / "asset.obj"
        with obj.open("w", encoding="utf8") as dest:
            for key, value in records(path):
                if key.lower() == "mtllib":
                    libs.append(local(root, value, {".mtl"}))
                    value = f"material{len(libs)}.mtl"
                elif key.lower() not in {"v", "vn", "vt", "vp", "vc", "f", "l", "p",
                                         "o", "g", "s", "usemtl"}:
                    continue
                print(key, value, file=dest)
            if not libs and path.with_suffix(".mtl").is_file():
                libs.append(local(root, path.with_suffix(".mtl").name, {".mtl"}))
                print("mtllib material1.mtl", file=dest)
        for i, lib in enumerate(libs, start=1):
            with (tmp / f"material{i}.mtl").open("w", encoding="utf8") as dest:
                for key, value in records(lib):
                    k = key.lower()
                    if k.startswith("map_") or k in {"bump", "disp", "norm", "refl", "decal"}:
                        value = remap_texture(lib, value)
                    elif k not in {"newmtl", "ka", "kd", "ks", "ke", "ns", "ni", "tf", "illum",
                                   "d", "tr", "pr", "pm", "ps", "pc", "pcr", "aniso", "anisor"}:
                        continue
                    print(key, value, file=dest)
        done(bpy.ops.wm.obj_import(filepath=str(obj)))
        for image in bpy.data.images:
            if image.source == "FILE" and not image.packed_file:
                check(all(image.size), "Unreadable OBJ texture: " + image.name)
                image.pack()


def read_asset(path):
    ext = path.suffix.lower()
    if ext == ".blend":
        done(bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False))
        return
    done(bpy.ops.wm.read_factory_settings(use_empty=True))
    if ext == ".fbx":
        done(bpy.ops.import_scene.fbx(filepath=str(path), use_image_search=False,
                                      use_anim=False, use_custom_props=False))
    elif ext == ".obj":
        import_obj(path)
    elif ext == ".glb":
        inspect_glb(path)
        done(bpy.ops.import_scene.gltf(filepath=str(path), import_pack_images=True))
    else:
        raise ValueError("Expected .blend, .fbx, .obj or .glb")


def select_meshes(ext, collection, names, warnings):
    scene = bpy.context.scene
    root = scene.collection
    scope = root
    if collection and collection not in {"Scene Collection", root.name}:
        matches = [c for c in root.children_recursive if c.name == collection]
        check(len(matches) == 1, "Unknown or ambiguous collection in active scene: " + collection)
        scope = matches[0]
    # Object.visible_get() accounts for exclusions and viewport settings,
    # but not the parent collection's render switch.
    renderable = set()

    def visit(c):
        if not c.hide_render:
            renderable.update(c.objects)
            for child in c.children:
                visit(child)

    visit(root)
    meshes = [m for m in scope.all_objects if m.type == "MESH"]
    visible = [m for m in meshes if m in renderable and m.visible_get() and not m.hide_render]
    if names:
        missing = set(names) - {m.name for m in visible}
        check(not missing, "Missing, hidden or non-mesh --object: " + ", ".join(sorted(missing)))
        visible = [m for m in visible if m.name in names]
    elif len(meshes) != len(visible):
        warnings.append(f"Excluded {len(meshes) - len(visible)} hidden meshes")
    check(visible, "No visible renderable mesh found in the selected scope")
    if ext == ".blend" and len(visible) > 1 and not (collection or names):
        raise ValueError(f"{len(visible)} visible meshes. Specify --collection NAME or repeat "
                         '--object NAME. Use --collection "Scene Collection" only for a clean asset scene.')
    return visible


def material_images(meshes):
    seen, images = set(), set()

    def scan(tree):
        if tree and tree not in seen:
            seen.add(tree)
            for node in tree.nodes:
                if node.type == "GROUP":
                    scan(node.node_tree)
                elif node.type in {"TEX_IMAGE", "TEX_ENVIRONMENT"} and node.image:
                    images.add(node.image)

    for mesh in meshes:
        for slot in mesh.material_slots:
            if slot.material:
                scan(slot.material.node_tree)
    missing = [im.name for im in images if not all(im.size)]
    check(not missing, "Missing or unreadable texture images: " + ", ".join(missing))
    return images


def export(meshes, path):
    for obj in bpy.context.view_layer.objects:
        obj.select_set(obj in meshes)
    check(set(bpy.context.selected_objects) == set(meshes), "Selected meshes could not be isolated")
    done(bpy.ops.export_scene.gltf(
        filepath=str(path), export_format="GLB", use_selection=True, use_active_scene=True,
        export_apply=True, export_animations=False, export_skins=False, export_morph=False,
        export_materials="EXPORT", export_texcoords=True, export_normals=True, export_tangents=True,
        export_cameras=False, export_lights=False, export_extras=False))
    doc = inspect_glb(path)
    exported = [node.get("name") for node in doc["nodes"] if "mesh" in node]
    check(sorted(exported) == sorted(m.name for m in meshes),
          "Exported mesh set differs from selection. Check empty meshes, aliases or instancing.")
    return doc


def wire(source, glb, warnings):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import wire_source
        record = dict(version=1, sha256=wire_source.digest(glb), blend_sha256=wire_source.digest(source),
                      **wire_source.extract(glb.read_bytes()))
    except Exception as exc:
        warnings.append(f"Source edges unavailable ({type(exc).__name__}: {str(exc)[:160]}). Use GLB triangles.")
        return None
    target = glb.with_suffix(".wire.json")
    target.write_text(json.dumps(record, separators=(",", ":")), encoding="utf8")
    return target.name


def preview(path):
    # Always render a newly imported GLB. Never render the user's .blend
    # scene, compositor, scripts, lights, file outputs or camera.
    scene = bpy.context.scene
    meshes = [obj for obj in scene.objects if obj.type == "MESH" and obj.visible_get() and not obj.hide_render]
    corners = [obj.matrix_world @ Vector(co) for obj in meshes for co in obj.bound_box]
    check(corners, "No visible meshes in preview")
    center = Vector((min(axis) + max(axis)) / 2 for axis in zip(*corners))
    radius = max((co - center).length for co in corners)
    check(radius > 0, "Empty bounds")
    cam = bpy.data.objects.new("ModelPreview", bpy.data.cameras.new("ModelPreview"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = center + Vector((0.55, -1, 0.42)).normalized() * (radius * 4)
    rot = (center - cam.location).to_track_quat("-Z", "Y")
    cam.rotation_euler = rot.to_euler()
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.15 * max(max(abs(p.x), abs(p.y)) for p in
                                      (rot.inverted() @ (co - center) for co in corners))
    cam.data.clip_start, cam.data.clip_end = radius * 0.01, radius * 10
    for light in list(scene.objects):
        if light.type == "LIGHT":
            light.hide_render = True
    for direction, energy in [((-2, -3, 4), 320), ((3, 1, 2), 145)]:
        data = bpy.data.lights.new("Softbox", "AREA")
        light = bpy.data.objects.new("Softbox", data)
        scene.collection.objects.link(light)
        data.energy, data.size = energy * radius ** 2, radius * 3
        light.location = center + Vector(direction) * radius
        light.rotation_euler = (center - light.location).to_track_quat("-Z", "Y").to_euler()
    scene.world = bpy.data.worlds.new("Neutral")
    scene.world.color = (0.18, 0.18, 0.18)
    scene.render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.max_bounces = 6, 3
    scene.cycles.use_denoising = True
    scene.render.resolution_x = scene.render.resolution_y = 896
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(path)
    done(bpy.ops.render.render(write_still=True))
    check(path.is_file(), "No preview written")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--collection")
    group.add_argument("--object", action="append")
    p.add_argument("--preview", action="store_true")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    check("--disable-autoexec" in sys.argv[:sys.argv.index("--")], "Launch with --disable-autoexec")
    source, out = args.source.resolve(strict=True), args.out.resolve()
    check(out.is_dir() and not any(out.iterdir()), "Output must be an empty directory")
    ext = source.suffix.lower()
    check(ext != ".glb" or not (args.collection or args.object), "Cannot filter a pass-through GLB")
    warnings = []
    read_asset(source)
    meshes = select_meshes(ext, args.collection, args.object, warnings)
    images = material_images(meshes)
    if ext == ".glb":
        glb, doc = source, inspect_glb(source)
    else:
        glb = out / "mesh.glb"
        doc = export(set(meshes), glb)
    embedded = len(doc.get("images", []))
    check(not images or embedded, "Source textures were not exported. Bake or reconnect the PBR images.")
    if embedded < len(images):
        warnings.append(f"{len(images)} source images, {embedded} GLB images. Verify channel packing and shader export.")
    if not embedded:
        warnings.append("No image textures. Inspect material factors or vertex colors before texturing.")
    info = dict(format=ext[1:], meshes=len(meshes), materials=len(doc.get("materials", [])),
                images=embedded, selection=args.collection or args.object or "visible",
                warnings=warnings, wire=wire(source, glb, warnings) if ext == ".blend" else None,
                preview="preview.png" if args.preview else None)
    if args.preview:
        if ext != ".glb":
            read_asset(glb)
        preview(out / "preview.png")
    (out / "import.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
