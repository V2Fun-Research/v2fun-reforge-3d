"""Check evaluated geometry in a Blender file. No rendering, materials or map sampling.

blender -b high.blend --python-exit-code 1 -P check_relief.py -- plan.json out.json

Each sections[] entry needs id, object, centers_m (at least 3 different points),
normal (towards the viewer), across (cross-feature direction), span_m, reach_m,
height_m (signed [min,max], positive for ridges or negative for cuts), width_m
([min,max] at half height). All points and directions are world-space. Optional
samples (odd, default 129), max_offset_m (default span/4), reference_object
(aligned pre-sculpt geometry in this view layer) and note. A centers_m item may
be a vector or a dict with center_m and local overrides of direction and limits.
Use a baseline mesh for curved supports. The highest viewport subdivision in
the evaluated view layer must match the geometry intended for examination.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree


LOCAL = {"normal", "across", "span_m", "reach_m", "samples",
         "height_m", "width_m", "max_offset_m", "note"}
GROUP = LOCAL | {"id", "object", "reference_object", "centers_m", "layer"}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def number(x):
    need(type(x) in (float, int) and math.isfinite(x), "expected a finite number")
    return float(x)


def vec(v):
    need(isinstance(v, list) and len(v) == 3, "expected three coordinates")
    return Vector([number(a) for a in v])


def direction(v):
    a = vec(v)
    need(1e-12 < a.length < math.inf, "direction has zero or invalid length")
    return a.normalized()


def limits(v, key):
    need(isinstance(v, list) and len(v) == 2, key + " needs [min,max]")
    lo, hi = map(number, v)
    need(lo <= hi, key + " interval reversed")
    return lo, hi


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "repeated key " + key)
        result[key] = value
    return result


def reject_constant(token):
    raise ValueError("invalid JSON number " + token)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


class Surface:
    """BVH of the actual viewport evaluation, including geometric modifiers."""

    def __init__(self, name, dg, unit):
        need(isinstance(name, str) and name.strip(), "missing object name")
        obj = bpy.context.view_layer.objects.get(name)
        need(obj is not None and obj.type == "MESH", "missing mesh " + name)
        ev = obj.evaluated_get(dg)
        need(len(ev.data.polygons) > 0, "empty mesh " + name)
        self.tree = BVHTree.FromObject(obj, dg, deform=True, cage=False)
        self.name = name
        self.origin = ev.matrix_world.translation * unit
        self.inverse = ev.matrix_world.to_3x3().inverted() * (1 / unit)
        self.normal_matrix = self.inverse.transposed()

    def sample(self, center, n, axis, reach, step, count):
        # Transform the world ray into local space. A non-uniform scale changes
        # the local ray length and requires inverse transpose for hit normals.
        direction_local = self.inverse @ (-n)
        factor = direction_local.length
        need(0 < factor < math.inf, "invalid transform " + self.name)
        direction_local.normalize()
        p = self.inverse @ (center - self.origin + reach * n)
        stride = self.inverse @ (step * axis)
        heights = []
        self.hit_faces = []
        self.hit_angles = []
        for i in range(count):
            start = p + (i - count // 2) * stride
            _, normal, idx, t = self.tree.ray_cast(start, direction_local, 2 * reach * factor)
            if idx is None:
                raise ValueError(f"{self.name} ray {i} missed inside +/- {reach:g} m")
            world_normal = (self.normal_matrix @ normal).normalized()
            facing = world_normal.dot(n)
            need(facing > 0.01, f"{self.name} ray {i} hit a back face or grazing face")
            h = reach - t / factor
            need(math.isfinite(h), "invalid surface depth")
            self.hit_faces.append(int(idx))
            self.hit_angles.append(math.degrees(math.atan2(-world_normal.dot(axis), facing)))
            heights.append(h)
        return heights


def measure(item, section, surface, reference, profile, planes):
    if isinstance(item, dict):
        need(set(item) <= LOCAL | {"center_m", "layer"}, "unknown center override")
        opts = dict(section, **item)
        item = item["center_m"]
    else:
        opts = section
    center = vec(item)
    n = direction(opts["normal"])
    axis = direction(opts["across"])
    axis = axis - axis.dot(n) * n
    need(axis.length > 1e-4, "normal and across must be independent")
    axis.normalize()
    span = number(opts["span_m"])
    reach = number(opts["reach_m"])
    count = opts.get("samples", 129)
    offset = number(opts.get("max_offset_m", span / 4))
    need(type(count) is int and 17 <= count <= 8193 and count % 2,
         "samples must be odd and between 17 and 8193")
    need(span > 0 and reach > 0 and 0 <= offset < span / 2, "invalid probe dimensions")
    hlow, hhigh = limits(opts["height_m"], "height_m")
    wlow, whigh = limits(opts["width_m"], "width_m")
    need(hlow > 0 or hhigh < 0, "height_m must exclude zero and use one sign")
    need(0 < wlow <= whigh <= span, "width_m must be positive and within span")
    step = span / (count - 1)
    need(wlow >= 2 * step, "insufficient sampling for minimum width, increase samples")
    tangent = axis.cross(n).normalized()
    for point, along, distance in planes:
        # Moving a ray's starting point along its normal or shifting it a few
        # samples along a section does not count as a different station.
        need((center - point).length > .25 * min(step, distance), "duplicate center")
        if abs(along.dot(tangent)) >= .999999:
            need(abs((center - point).dot(tangent)) > .25 * min(step, distance),
                 "repeated cross-section plane")
    planes.append((center, tangent, step))
    profile.update(center_m=item, normal=list(n), across=list(axis),
                   samples=count, step_m=step, reach_m=reach, span_m=span,
                   target_height_m=[hlow, hhigh], target_width_m=[wlow, whigh],
                   max_offset_m=offset)
    h = surface.sample(center, n, axis, reach, step, count)
    if reference:
        base = reference.sample(center, n, axis, reach, step, count)
        h = [a - b for a, b in zip(h, base)]
    # Fit a line through the two flanks, preserving the sign of the relief.
    delta = [v - (h[0] + (h[-1] - h[0]) * i / (count - 1)) for i, v in enumerate(h)]
    sign = 1 if hlow > 0 else -1
    y = [v * sign for v in delta]
    mid = count // 2
    peak = max(range(count), key=lambda i: (y[i], -abs(i-mid)))
    height = delta[peak]
    profile.update(height_m=height, offset_m=(peak - mid) * step,
                   flank_heights_m=[h[0], h[-1]], width_m=None,
                   signed_range_m=[min(delta), max(delta)],
                   relief_m=[float(f"{v:.7g}") for v in delta])
    errors = profile["errors"]
    if not hlow <= height <= hhigh:
        errors.append("height outside target")
    if abs(peak-mid) * step > offset:
        errors.append("peak offset exceeds limit")
    half = y[peak] * .5
    if half <= 2e-6 * reach:
        errors.append("missing signed relief")
        return
    def cross(s):
        i = peak
        while 0 <= i + s < count and y[i + s] >= half:
            i += s
        need(0 <= i + s < count, "no half-height crossing, increase span")
        frac = (y[i] - half) / (y[i] - y[i+s])
        return (i + s * frac - mid) * step

    left, right = cross(-1), cross(1)
    width = right - left
    profile.update(width_m=width, half_height_edges_m=[left, right])
    if not wlow <= width <= whigh:
        errors.append("half-height width outside target")


def inspect_section(section, report, seen, dg, unit):
    need(isinstance(section, dict), "section must be an object")
    key = section.get("id")
    need(isinstance(key, str) and key.strip() and key not in seen, "missing or duplicate id")
    seen.add(key)
    report.update(id=key, object=section.get("object"), reference_object=section.get("reference_object"))
    need(set(section) <= GROUP, "unknown section fields " + str(sorted(set(section) - GROUP)))
    items = section.get("centers_m")
    need(isinstance(items, list) and len(items) >= 3, "provide at least three stations")
    surface = Surface(section["object"], dg, unit)
    ref = Surface(section["reference_object"], dg, unit) if section.get("reference_object") is not None else None
    need(not ref or ref.name != surface.name, "reference and sculpt must differ")
    planes = []
    for i, item in enumerate(items):
        result = dict(index=i, passed=False, errors=[])
        report["profiles"].append(result)
        try:
            measure(item, section, surface, ref, result, planes)
            if "layer" in section and result.get("width_m"):
                # A reduced mesh may use fewer faces than the high-poly stage.
                helper = str(Path(__file__).resolve().parent)
                if helper not in sys.path: sys.path.insert(0, helper)
                from measure_layers import support
                override = item.get("layer", {}) if isinstance(item, dict) else {}
                layer = section["layer"] | override
                minimum = 2 if layer.get("profile") == "faceted" else 3
                layer["min_faces"] = max(minimum, layer.get("min_final_faces", minimum))
                result["min_faces"] = layer["min_faces"]
                support(result, layer, surface.hit_faces, surface.hit_angles, ref.hit_angles if ref else None)
        except Exception as exc:
            result["errors"].append(str(exc))
        result["passed"] = not result["errors"]
        if not result["passed"]:
            report["errors"].append(f"station {i} failed")
    for field in ("height_m", "width_m"):
        values = [p[field] for p in report["profiles"] if p.get(field) is not None]
        if values:
            report["measured_" + field] = [min(values), max(values)]
    report["passed"] = not report["errors"]


def inspect(plan, report, glb=None):
    if glb:
        need(glb.suffix.lower()=='.glb' and glb.is_file(), "need embedded GLB")
        with glb.open('rb') as f:
            import struct
            head=f.read(20)
            magic,v,size,n,code=struct.unpack('<4sIII4s',head)
            need(magic==b'glTF' and v==2 and n<size and size==glb.stat().st_size and code==b'JSON','invalid GLB')
            meta=json.loads(f.read(n))
            need(not any('uri' in item for k in ('buffers','images') for item in meta.get(k,[])), 'only self-contained GLBs')
        bpy.ops.wm.read_factory_settings(use_empty=True)
        need("FINISHED" in bpy.ops.import_scene.gltf(filepath=str(glb)),"GLB import failed")
        report["glb_sha256"]=digest(glb)
    else:
        blend = Path(bpy.data.filepath)
        need(blend.is_file(), "open a saved .blend")
        report["blend_sha256"] = digest(blend)
    raw = plan.read_bytes()
    report["plan_sha256"] = hashlib.sha256(raw).hexdigest()
    spec = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys,
                      parse_constant=reject_constant)
    need(isinstance(spec, dict) and isinstance(spec.get("sections"), list)
         and spec["sections"], "empty or missing sections")
    scene = bpy.context.scene
    unit = number(scene.unit_settings.scale_length)
    need(unit > 0, "invalid scene units")
    report.update(m_per_unit=unit, frame=scene.frame_current, view_layer=bpy.context.view_layer.name)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    seen = set()
    for section in spec["sections"]:
        row = dict(passed=False, profiles=[], errors=[])
        report["sections"].append(row)
        try:
            inspect_section(section, row, seen, dg, unit)
        except Exception as exc:
            row["errors"].append(str(exc))
        if not row["passed"]:
            report["errors"].append("failed section " + str(row.get("id", len(report["sections"]))))
    report["passed"] = not report["errors"]


def main():
    args=sys.argv[sys.argv.index("--")+1:]
    need(len(args) in (2,3),"expected PLAN REPORT [ASSET.glb]")
    plan, out = (Path(path).resolve() for path in args[:2])
    need(out.suffix.lower() == ".json" and out != plan, "use separate JSON output")
    report = dict(schema="relief-1", passed=False, sections=[], errors=[])
    try:
        inspect(plan, report,Path(args[2]).resolve() if len(args)==3 else None)
    except Exception as exc:
        report["errors"].append(str(exc))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, allow_nan=False, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Relief", "PASS" if report["passed"] else "FAIL", str(out))
    if not report["passed"]:
        for reason in report["errors"]:
            print(reason)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
