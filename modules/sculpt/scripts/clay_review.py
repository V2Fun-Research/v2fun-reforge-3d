"""Four geometry-only views. Run in a separate background Blender process.
blender -b source.blend --disable-autoexec --python-exit-code 1 -P clay_review.py -- view.json OUT
center_m and span_m are world metres. view points from target to camera.
"""
import hashlib
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def need(ok, why):
    if not ok:
        raise ValueError(why)


def vec(v):
    need(isinstance(v, list) and len(v) == 3 and
         all(type(x) in (float, int) and math.isfinite(x) for x in v), "expected three finite components")
    return Vector(v)


def snapshot(obj, graph, scene, material, center, unit, span):
    """Copy evaluated positions, faces, face smoothing and sharp edges only.
    Normalize to a unit frame around the region of interest for small details.
    Exclude custom normals, UVs, original materials, cameras and modifiers.
    """
    ev = obj.evaluated_get(graph)
    me = ev.data
    need(len(me.polygons), "no evaluated faces on " + obj.name)
    mat = np.array(ev.matrix_world, dtype=np.float64)
    xyz = np.empty((len(me.vertices), 3), np.float32)
    me.vertices.foreach_get("co", xyz.ravel())
    world = (xyz @ mat[:3, :3].T + mat[:3, 3]) * unit
    xyz = ((world - np.asarray(center)) / span).astype(np.float32)
    need(np.isfinite(xyz).all(), "non-finite positions")
    proxy = bpy.data.meshes.new("Review surface")
    # Preserve the source face/edge indices for efficient bulk copy.
    for key, prop, width, dtype in (("vertices", "co", 3, "f"), ("edges", "vertices", 2, "i"),
                                    ("loops", "vertex_index", 1, "i"), ("polygons", "loop_start", 1, "i")):
        src, dst = getattr(me, key), getattr(proxy, key)
        dst.add(len(src))
        data = np.empty(width * len(src), dtype=dtype)
        if key == "vertices":
            data[:] = xyz.ravel()
        else:
            src.foreach_get(prop, data)
        dst.foreach_set(prop, data)
    inds = np.empty(len(me.loops), "i")
    me.loops.foreach_get("edge_index", inds)
    proxy.loops.foreach_set("edge_index", inds)
    for key, prop in [("polygons", "use_smooth"), ("edges", "use_edge_sharp")]:
        src = getattr(me, key)
        flags = np.empty(len(src), bool)
        src.foreach_get(prop, flags)
        getattr(proxy, key).foreach_set(prop, flags)
    proxy.update()
    if np.linalg.det(mat[:3, :3]) < 0:
        proxy.flip_normals()
    proxy.materials.append(material)
    scene.collection.objects.link(bpy.data.objects.new("Review " + obj.name, proxy))
    return float(np.max(np.abs(xyz))) * 1.74


def main():
    need(bpy.app.background, "run this file in a fresh background process")
    source = Path(bpy.data.filepath)
    need(source.is_file(), "open the source .blend first")
    config, out = (Path(x).resolve() for x in sys.argv[sys.argv.index("--") + 1:])
    raw = config.read_bytes()
    spec = json.loads(raw.decode("utf-8-sig"))
    names, pixels, span = spec["objects"], spec["pixels"], spec["span_m"]
    need(isinstance(names, list) and names and all(isinstance(n, str) and n for n in names)
         and len(names) == len(set(names)), "expected distinct object names")
    need(type(pixels) is int and 64 <= pixels <= 8192, "pixels must be 64 to 8192")
    need(type(span) in (float, int) and math.isfinite(span) and span > 0, "invalid span_m")
    center = vec(spec["center_m"])
    view = vec(spec["view"]).normalized()
    right = vec(spec["up"]).cross(view).normalized()
    need(view.length > .99 and right.length > .99, "view and up must be nonzero and independent")
    up = view.cross(right).normalized()
    unit = bpy.context.scene.unit_settings.scale_length
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    source_scene = bpy.context.scene
    meshes = []
    for key in names:
        ob = bpy.context.view_layer.objects.get(key)
        need(ob is not None and ob.type == "MESH", "missing mesh in current view layer: " + key)
        meshes.append(ob)
    out.mkdir(parents=True, exist_ok=True)
    paths = [out / f"{k}.png" for k in ("front", "left", "right", "oblique")] + [out / "clay.json"]
    need(all(not p.is_symlink() and p.resolve() not in (source.resolve(), config) for p in paths),
         "output paths must not alias the input")
    scene = bpy.data.scenes.new("Clay review")
    material = bpy.data.materials.new("Neutral diffuse")
    if material.node_tree is None:
        material.use_nodes = True
    nt = material.node_tree
    nt.nodes.clear()
    diffuse = nt.nodes.new("ShaderNodeBsdfDiffuse")
    diffuse.inputs["Color"].default_value = (.67, .67, .67, 1)
    diffuse.inputs["Roughness"].default_value = 0
    nt.links.new(diffuse.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    radius = max(snapshot(o, graph, scene, material, center, unit, span) for o in meshes)
    report = dict(schema="clay-1", blend_sha256=digest(source), view_sha256=hashlib.sha256(raw).hexdigest(),
                  objects=names, config=spec, frame=source_scene.frame_current,
                  m_per_unit=unit, images={}, passed=False)
    scene.world = bpy.data.worlds.new("No ambient")
    scene.world.color = (0, 0, 0)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.dither_intensity = 0
    scene.render.resolution_x = scene.render.resolution_y = pixels
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    cam = bpy.data.objects.new("Clay camera", bpy.data.cameras.new("Clay ortho"))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 1
    cam.data.clip_start = .001
    cam.data.clip_end = 2 * radius + 5
    def sun(name, energy):
        data = bpy.data.lights.new(name, type="SUN")
        data.energy = energy
        data.angle = math.radians(1)
        ob = bpy.data.objects.new(name, data)
        scene.collection.objects.link(ob)
        return ob
    key, fill = sun("Key", 2.1), sun("Fill", .38)
    bpy.context.window.scene = scene
    try:
        for name, yaw, angle in (("front", 0, 0), ("left", 0, -76), ("right", 0, 76), ("oblique", 28, -42)):
            f = view * math.cos(math.radians(yaw)) + right * math.sin(math.radians(yaw))
            r = up.cross(f).normalized()
            cam.location = f * (radius + 2)
            cam.rotation_euler = Matrix((r, up, f)).transposed().to_euler()
            fill.rotation_euler = cam.rotation_euler
            key_dir = f * math.cos(math.radians(angle)) + r * math.sin(math.radians(angle))
            key.rotation_euler = key_dir.to_track_quat("Z", "Y").to_euler()
            key.data.energy = 2.1 if name in ("front", "oblique") else 3.3
            file = out / (name + ".png")
            scene.render.filepath = str(file)
            done = bpy.ops.render.render(write_still=True, scene=scene.name)
            need("FINISHED" in done and file.is_file(), "render failed: " + name)
            im = bpy.data.images.load(str(file), check_existing=False)
            try:
                rgba = np.empty(pixels * pixels * 4, "f")
                im.pixels.foreach_get(rgba)
                visible = int(np.count_nonzero(rgba[3::4] > .5))
                need(visible > 0, "empty view: " + name)
            finally:
                bpy.data.images.remove(im)
            report["images"][name] = dict(file=file.name, sha256=digest(file), visible_pixels=visible,
                                          yaw_deg=yaw, light_deg=angle)
    finally:
        bpy.context.window.scene = source_scene
    report["passed"] = True
    (out / "clay.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False),
                                   encoding="utf8")
    print("Clay review ready", out)


if __name__ == "__main__":
    main()
