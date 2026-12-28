"""Build a file:// comparison gallery from an output folder with manifest.json.

Usage: python build_gallery.py OUTPUT_ROOT [--projects PROJECTS.json] [--topology BY_GLB_SHA256.json] [--screenshots]
For release, map each manifest id to its finalized project directory, relative to
PROJECTS.json. Use category/id if ids repeat. Omitting --projects makes a preview.
The viewer needs Review.html, Review.assets and the original image/GLB folders.
Screenshots need Node, Playwright and Chromium. Viewing needs only a browser.
"""
from __future__ import annotations

import argparse
import base64
import os
import tempfile
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import struct
import subprocess
import sys
from urllib.parse import quote
import zlib


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
try:
    import release_guard
finally:
    sys.path.pop(0)

PREVIEW = '<span id="release" class="preview">未验收，仅供预览</span>'
RELEASED = '<span id="release" class="released">成品 GLB 已逐件验收</span>'
ASSETS = HERE.parents[1] / "assets"
LABELS = {
    "v2fun": "V2Fun 直生",
    "astra": "+ Astra 重建",
    "sculpt": "+ Astra · 雕刻",
    "material": "+ Astra · 材质",
    "full": "+ Astra · 雕刻和材质",
}
MODULES = {
    "three": "three.module.js", "core": "three.core.js", "orbit": "OrbitControls.js",
    "load": "GLTFLoader.js", "geo": "BufferGeometryUtils.js",
}


def text(path):
    return path.read_text(encoding="utf-8-sig")


def safe(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")


def modules(assets):
    imports = {}
    for key, name in MODULES.items():
        source = text(assets / "three" / name).replace("./three.core.js", "core")
        source = source.replace("../utils/BufferGeometryUtils.js", "geo")
        imports[key] = "data:text/javascript;charset=utf-8;base64," + base64.b64encode(source.encode()).decode()
    return safe({"imports": imports})


def check_glb(path, counts):
    size = path.stat().st_size
    with path.open("rb") as file:
        header = file.read(20)
        if len(header) != 20:
            return "GLB 文件不完整"
        magic, version, length, chunk_len, marker = struct.unpack("<4sIII4s", header)
        if (magic, version, length, marker) != (b"glTF", 2, size, b"JSON") or chunk_len > size - 20:
            return "GLB 文件头异常"
        try:
            data = json.loads(file.read(chunk_len))
            for record in data.get("buffers", []) + data.get("images", []):
                uri = record.get("uri")
                if uri and not uri.lower().startswith("data:"):
                    return "GLB 含外部资源"
            if any(re.search("meshopt|draco|basisu", x, re.I) for x in data.get("extensionsRequired", [])):
                return "GLB 需要附加解码器"
            if not data.get("meshes"):
                return "GLB 内没有网格"
            for mi, mesh in enumerate(data["meshes"]):
                for pi, primitive in enumerate(mesh["primitives"]):
                    if primitive.get("mode", 4) != 4:
                        return "请导出三角化 GLB"
                    index = primitive.get("indices", primitive["attributes"]["POSITION"])
                    count = data["accessors"][index]["count"]
                    if type(count) is not int or count <= 0 or count % 3:
                        return "GLB 三角面索引数量异常"
                    counts[f"{mi}:{pi}"] = count // 3
        except (AttributeError, ValueError, TypeError, IndexError, KeyError):
            return "GLB 场景描述异常"
    return None


def wire_data(record, counts):
    """Pack original Blender edges by glTF mesh and primitive. One inflate per model."""
    result = {key: record[key] for key in ("vertices", "edges", "tri", "quad", "ngon")}
    if any(type(n) is not int or n < 0 for n in result.values()):
        raise ValueError("Invalid vertex or face count")
    if not isinstance(record["masks"], dict):
        raise ValueError("Invalid edge mask list")
    result["evaluated"] = record.get("evaluated") is True
    # Each Blender mesh has one polygon table even if multiple scene nodes use it.
    tris = sum(counts.values())
    if record.get("triangles", tris) != tris:
        raise ValueError("Source triangle count differs from GLB")
    result["triangles"] = tris
    faces = result["tri"] + result["quad"] + result["ngon"]
    minimum = result["tri"] + result["quad"] * 2 + result["ngon"] * 3
    if not faces or minimum > tris or (not result["ngon"] and minimum != tris):
        raise ValueError("Source face counts differ from GLB")
    bits = 3 * tris
    block, ranges = bytearray(), {}
    for key, encoded in record["masks"].items():
        if key not in counts:
            raise ValueError("Invalid primitive id")
        expected = counts[key]
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(encoded, validate=True))) as stream:
            data = stream.read(expected + 1)
        if len(data) != expected or max(data) > 7:
            raise ValueError("Invalid triangle edge mask")
        bits -= sum((3 - n.bit_count()) * data.count(n) for n in range(7))
        ranges[key] = [len(block), len(data)]
        block.extend(data)
    if bits != tris + 2 * faces:
        raise ValueError("Source polygon boundaries differ from edge masks")
    result.update(ranges=ranges, size=len(block))
    if block:
        result["mask"] = base64.b64encode(gzip.compress(block, compresslevel=5, mtime=0)).decode()
    return result


def source_for(path, topology, sha, counts):
    """Verify the current GLB, never infer original edges from the triangle mesh."""
    sibling = path.with_suffix(".wire.json")
    try:
        if sha in topology:
            record = topology[sha]
            if not isinstance(record, dict) or record.get("sha256", sha) != sha:
                raise ValueError("Invalid source SHA-256")
        elif sibling.is_file():
            if not sibling.resolve().is_relative_to(path.parent):
                raise ValueError("Topology outside GLB directory")
            record = json.loads(text(sibling))
            if (not isinstance(record, dict) or record.get("sha256") != sha or record.get("version") != 1
                    or not record.get("blend_sha256")):
                raise ValueError("Stale or unknown source format")
        elif path.with_suffix(".blend").is_file():
            blend = path.with_suffix(".blend")
            if blend.resolve().parent != path.parent:
                raise ValueError("Blend outside GLB directory")
            env = {k: v for k, v in os.environ.items() if not k.upper().startswith("V2FUN_")}
            with tempfile.TemporaryDirectory() as tmp:
                result = Path(tmp) / "topology.json"
                run = subprocess.run([env.get("REVIEW_BLENDER") or "blender", "-b", "--factory-startup",
                                      "--disable-autoexec", "--python-exit-code", "1", "-P",
                                      HERE.parent / "wire_source.py", "--", blend, path, result],
                                     env=env, stdout=subprocess.DEVNULL)
                if run.returncode:
                    raise ValueError("Blender source could not be matched")
                record = json.loads(text(result))
                if record.get("sha256") != sha or not record.get("blend_sha256"):
                    raise ValueError("Source files changed during extraction")
        else:
            return None
        if record.get("version", 1) != 1:
            raise ValueError("Unknown source format")
        if record.get("blend_sha256") is not None:
            if not re.fullmatch(r"[0-9a-f]{64}", record["blend_sha256"]):
                raise ValueError("Invalid Blender SHA-256")
            blend = path.with_suffix(".blend")
            if blend.is_file():
                if not blend.resolve().is_relative_to(path.parent):
                    raise ValueError("Blend outside GLB directory")
                source = hashlib.sha256()
                with blend.open("rb") as raw:
                    for chunk in iter(lambda: raw.read(1024 * 1024), b""):
                        source.update(chunk)
                if record["blend_sha256"] != source.hexdigest():
                    raise ValueError("Stale Blender source")
        return wire_data(record, counts)
    except (ValueError, KeyError, TypeError, OSError, EOFError, zlib.error) as exc:
        print(f"[{path.name}] {exc}. Using GLB triangles only.", file=sys.stderr)
        return None


def pack(path, resources, topology, counts):
    """Gzip in bounded chunks and emit a local sidecar reusable across entries."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    out = resources / ("model-" + digest.hexdigest()[:32] + ".js")
    # Regenerate each unique path once per build so a damaged or replaced
    # browser copy cannot be silently re-used alongside verified edge data.
    tmp = out.with_suffix(".part")
    stream = zlib.compressobj(level=1, wbits=31)
    verify = hashlib.sha256()
    with tmp.open("wb") as file, path.open("rb") as src:
        for chunk in iter(lambda: src.read(768 * 1024), b""):
            verify.update(chunk)
            data = stream.compress(chunk)
            if data:
                file.write(b'addChunk("' + base64.b64encode(data) + b'");\n')
        file.write(b'addChunk("' + base64.b64encode(stream.flush()) + b'");\n')
    if verify.digest() != digest.digest():
        raise ValueError("GLB changed during packing")
    tmp.replace(out)
    item = {"script": resources.name + "/" + out.name, "size": path.stat().st_size, "sha256": digest.hexdigest()}
    # Don't apply source edges if the exported geometry or index order has changed.
    source = source_for(path, topology, digest.hexdigest(), counts)
    if source is not None:
        item["topology"] = source
    return item


def thumbnail(path, resources):
    """Keep the thumbnail strip from decoding all the full-resolution art files."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return path
    with path.open("rb") as src:
        digest = hashlib.sha256()
        for part in iter(lambda: src.read(1024 * 1024), b""):
            digest.update(part)
    target = resources / ("thumb-" + digest.hexdigest()[:32] + ".png")
    if target.is_file() and target.stat().st_size:
        return target
    with Image.open(path) as source:
        preview = ImageOps.exif_transpose(source)
        preview.thumbnail((224, 204), Image.Resampling.LANCZOS)
        tmp = target.with_suffix(".part")
        preview.convert("RGBA").save(tmp, format="PNG")
        tmp.replace(target)
    return target


def locate(root, value, image=False):
    if not isinstance(value, str) or not value.strip():
        return None
    path = (root / value.replace("\\", "/")).resolve()
    if not path.is_relative_to(root):
        raise ValueError("Manifest path escapes output folder")
    if image and path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".avif", ".bmp", ".gif"):
        return None
    return path if path.is_file() and path.stat().st_size else None


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def vector(value, length):
    return isinstance(value, list) and len(value) == length and all(map(number, value))


def write_page(dest, html):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=dest.parent, delete=False) as tmp:
        tmp.write(html)
    Path(tmp.name).replace(dest)


def status(record):
    # Status text in a reused manifest cannot certify a model.
    value = str(record.get("status") or "")
    return "" if re.search(r"验收|认证|已通过|verified|approved|certified|released", value, re.I) else value


def build(root, assets=ASSETS, topology_path=None, projects_path=None):
    for std in (sys.stdout, sys.stderr):
        if hasattr(std, "reconfigure") and std.encoding.lower() not in ("utf8", "utf-8"):
            std.reconfigure(encoding="utf-8")
    root = Path(root).resolve()
    dest = root / "Review.html"
    if dest.is_file() and not dest.is_symlink():
        # A failed rebuild must not leave an old certification on the visible page.
        previous = text(dest)
        if RELEASED in previous:
            write_page(dest, previous.replace(RELEASED, PREVIEW, 1))
        del previous
    source = release_guard.read(root / "manifest.json")
    topology = json.loads(text(Path(topology_path))) if topology_path is not None else {}
    if not isinstance(topology, dict) or any(not re.fullmatch(r"[0-9a-f]{64}", k) for k in topology):
        raise ValueError("--topology requires a map keyed by GLB SHA-256")
    if not source.get("items"):
        raise ValueError("No entries in manifest")
    projects = release_guard.projects(projects_path, source["items"]) if projects_path is not None else None
    if projects is None:
        print("未验收，仅供预览。正式交付请提供 --projects 项目映射。", file=sys.stderr)
    resources = root / "Review.assets"
    if resources.resolve() != resources:
        raise ValueError("Review.assets outside output folder")
    resources.mkdir(exist_ok=True)
    (resources / "THREE-LICENSE.txt").write_bytes((assets / "three" / "LICENSE").read_bytes())
    used, items, packed = set(), [], {}
    custom = source.get("labels") or {}
    present = dict.fromkeys(k for entry in source["items"] for k in (entry.get("stages") or {}))
    keys = list(dict.fromkeys([*custom, *(k for k in LABELS if k in present), *present])) or list(LABELS)
    labels = [str(custom.get(k) or LABELS.get(k, k)) for k in keys]

    def link(path):
        return quote(path.relative_to(root).as_posix()) if path else None

    for index, entry in enumerate(source["items"]):
        ident = str(entry["id"])
        cat = str(entry.get("category") or "未分类")
        if (ident, cat) in used:
            raise ValueError(f"Duplicate item {cat}/{ident}")
        used.add((ident, cat))
        art = locate(root, entry.get("art"), True)
        item = dict(id=ident, category=cat, name=str(entry.get("name") or ident),
                    status=status(entry), art=link(art), stages=[])
        item["artLabel"] = "模型参考视图" if entry.get("reference_kind") == "model-preview" else "原画"
        if not art:
            print(f"[{index+1}] {ident}: missing reference image", file=sys.stderr)
        else:
            item["thumb"] = link(thumbnail(art, resources))
        if entry.get("detail"):
            item["detail"] = str(entry["detail"])
        cam = entry.get("camera")
        if cam:
            eye, target, fov = cam.get("eye"), cam.get("target"), cam.get("fov", 36)
            if not (vector(eye, 3) and vector(target, 3) and number(fov) and 0 < fov < 179 and eye != target):
                raise ValueError(f"Invalid camera for {ident}")
            item["camera"] = dict(eye=eye, target=target, fov=fov)
        # An optional detail camera is a full pose, not a crop of the displayed model.
        if "cameraAspect" in entry:
            aspect = entry["cameraAspect"]
            if not cam or not number(aspect) or not .2 <= aspect <= 5.0:
                raise ValueError(f"Invalid photo aspect for {ident}")
            item["cameraAspect"] = aspect
        if "closeup" in entry:
            near = entry["closeup"]
            if not cam or not isinstance(near, dict):
                raise ValueError(f"Missing registered camera for {ident}")
            eye, target, fov, aspect = (near.get(k) for k in ("eye", "target", "fov", "aspect"))
            if not (vector(eye, 3) and vector(target, 3) and eye != target and number(fov) and
                    .1 < fov < 179 and number(aspect) and .2 <= aspect <= 5):
                raise ValueError(f"Invalid closeup for {ident}")
            item["closeup"] = dict(eye=eye, target=target, fov=fov, aspect=aspect)
        for key in keys:
            stage = (entry.get("stages") or {}).get(key) or {}
            data = {"status": status(stage)}
            if key == "v2fun" and entry.get("provenance") == "codex-import":
                data["label"] = "V2Fun 导入"
            for field in ("seconds", "tokens", "credits"):
                if number(stage.get(field)):
                    data[field] = stage[field]
            image = locate(root, stage.get("image"), True)
            if image:
                data["image"] = link(image)
            elif stage.get("image"):
                data["imageError"] = "静态图缺失"
            closeup = locate(root, stage.get("zoom"), True)
            if closeup: data["zoom"] = link(closeup)
            glb = locate(root, stage.get("glb"))
            if stage.get("glb") and (not glb or glb.suffix.lower() != ".glb"):
                data["error"] = "GLB 文件缺失"
            elif glb:
                data["file"] = link(glb)
                counts = {}
                error = check_glb(glb, counts)
                if error:
                    data["error"] = error
                else:
                    if glb not in packed:
                        packed[glb] = pack(glb, resources, topology, counts)
                    data.update(packed[glb])
                    if stage.get("transform") is not None:
                        if not vector(stage["transform"], 16):
                            raise ValueError(f"Invalid transform for {ident}/{key}")
                        data["transform"] = stage["transform"]
            for field in ("error", "imageError"):
                if data.get(field):
                    print(f"[{ident}/{key}] {data[field]}", file=sys.stderr)
            item["stages"].append(data)
        if projects is not None:
            # release_guard imports validators lazily. Resolve against this skill
            # even when the CLI runs in the user's project directory.
            sys.path[:0]=[str(HERE),str(HERE.parent)]
            try:
                receipt=release_guard.exhibit(projects[index], entry, art, dict(zip(keys, item["stages"])))
                # Render and compare the reviewed master. Download only its verified derivative.
                import glb_budget
                if glb_budget.DELIVERY in receipt["sha256"]:
                    stage=item["stages"][keys.index("full")]
                    lightweight=glb_budget.publish_copy(projects[index],resources,receipt["sha256"][glb_budget.DELIVERY])
                    import loop_delivery
                    stage.update(file=link(lightweight),deliveryBytes=lightweight.stat().st_size,
                                 deliveryTriangles=loop_delivery.count(lightweight),
                                 intervalChecked=glb_budget.ASTRA in receipt["sha256"],
                                 deliverySha256=receipt["sha256"][glb_budget.DELIVERY])
                if entry.get('rough_layers') is True:
                    import rough_layers
                    stage=item['stages'][keys.index('full')]
                    stage['roughLayers']=rough_layers.pack(projects[index],resources,stage['sha256'])
            finally:
                del sys.path[:2]
        items.append(item)
    studio = re.search(r"function softboxes\(\)\s*\{[\s\S]*?\n\}", text(assets / "review.html.in"))
    if packed and not studio:
        raise ValueError("Missing softbox environment in review.html.in")
    values = {
        "RELEASE": RELEASED if projects is not None else PREVIEW,
        "DATA": safe(dict(labels=labels, items=items, stageKeys=keys)),
        "IMPORTS": modules(assets) if packed else '{"imports":{}}',
        "STUDIO": studio.group(0) if packed else "",
        "VIEWER": text(HERE / "viewer.js").replace("__TEXINFO__", text(ASSETS / "texture-inspection.js")) if packed else "",
    }
    values["VIEWER"] = values["VIEWER"].replace("__STUDIO__", values["STUDIO"])
    html = re.sub(r"__([A-Z]+)__", lambda match: values[match[1]], text(HERE / "gallery.html"))
    write_page(dest, html)
    verified = sum("topology" in row for row in packed.values())
    print(f"{dest}  |  {len(items)} items, {len(packed)} model files, "
          f"{verified} Blender sources, {len(packed)-verified} GLB only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--assets", type=Path, default=ASSETS)
    parser.add_argument("--projects", type=Path, help="JSON map of item id to finalized project root, relative to this JSON file")
    parser.add_argument("--topology", type=Path, help="optional mask records keyed by exact GLB SHA-256")
    parser.add_argument("--screenshots", action="store_true", help="capture each original and its renders at 1680x1020")
    args = parser.parse_args()
    build(args.root, args.assets, args.topology, args.projects)
    if args.screenshots:
        subprocess.run(["node", str(HERE / "screenshots.cjs"), str(args.root.resolve())], check=True)
