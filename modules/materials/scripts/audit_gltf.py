"""Read-only glTF 2.0 material inventory. No URI is opened."""
import argparse
import json
import struct
import sys
from pathlib import Path

def read(path):
    with path.open("rb") as f:
        tag = f.read(4)
        f.seek(0)
        if tag == b"glTF":
            header = f.read(20)
            if len(header) != 20:
                raise ValueError("Truncated GLB")
            _, version, size, count, chunk = struct.unpack("<4sIII4s", header)
            if (version != 2 or path.stat().st_size != size or chunk != b"JSON"
                    or count > size - 20 or count % 4):
                raise ValueError("Invalid GLB v2 header or JSON chunk")
            raw = f.read(count)
        else:
            raw = f.read()
    data = json.loads(raw.decode("utf-8-sig"))
    if data.get("asset", {}).get("version") != "2.0":
        raise ValueError("Expected a glTF 2.0 document")
    return data

def slots(node, path=""):
    if not isinstance(node, dict):
        return
    for k, v in node.items():
        if not isinstance(v, dict):
            continue
        key = path + k
        if k.endswith("Texture") and "index" in v:
            yield key, v
        else:
            yield from slots(v, key + ".")

def storage(item):
    if "bufferView" in item:
        return "bufferView"
    uri = item.get("uri")
    if not uri:
        return "no_uri"
    return "inline" if uri.lower().startswith("data:") else "external"

def at(items, i):
    return type(i) is int and 0 <= i < len(items)

def audit(data):
    mats, tex, imgs = (data.get(k, []) for k in ("materials", "textures", "images"))
    issues, used, report = [], {i: [] for i in range(len(mats))}, []
    for mi, mesh in enumerate(data.get("meshes", [])):
        for pi, prim in enumerate(mesh.get("primitives", [])):
            if "material" not in prim:
                continue
            idx = prim["material"]
            if not at(mats, idx):
                issues.append(f"Mesh {mi}/{pi} invalid material index {idx}")
                continue
            used[idx].append((mi, pi, prim.get("attributes", {})))
    for i, mat in enumerate(mats):
        pbr = mat.get("pbrMetallicRoughness", {})
        rec = dict(index=i, name=mat.get("name"), primitives=len(used[i]),
                   alpha=mat.get("alphaMode", "OPAQUE"), double_sided=mat.get("doubleSided", False),
                   metallic_factor=pbr.get("metallicFactor", 1), roughness_factor=pbr.get("roughnessFactor", 1),
                   base_factor=pbr.get("baseColorFactor", [1,1,1,1]),
                   extensions=sorted(mat.get("extensions", {})), slots=[])
        for key, info in slots(mat):
            idx = info["index"]
            trans = info.get("extensions", {}).get("KHR_texture_transform", {})
            uv = trans.get("texCoord", info.get("texCoord", 0))
            entry = dict(slot=key, texture=idx, texcoord=uv, sources=[], transform=trans)
            rec["slots"].append(entry)
            label = f"material {i} {key}"
            if not at(tex, idx):
                issues.append(f"{label} invalid texture {idx}")
                continue
            t = tex[idx]
            for kind, body in [("core", t), *t.get("extensions", {}).items()]:
                if not isinstance(body, dict) or "source" not in body:
                    continue
                si = body["source"]
                if not at(imgs, si):
                    issues.append(f"{label} invalid image {si}")
                    continue
                image = imgs[si]
                loc = storage(image)
                entry["sources"].append(dict(kind=kind, image=si, storage=loc))
                if loc == "no_uri" or (loc == "bufferView" and not at(data.get("bufferViews", []), image["bufferView"])):
                    issues.append(f"{label} missing image payload reference")
            if not entry["sources"]:
                issues.append(f"{label} no recognized source")
            for m, p, attrs in used[i]:
                if f"TEXCOORD_{uv}" not in attrs:
                    issues.append(f"{label} mesh {m}/{p} missing TEXCOORD_{uv}")
        report.append(rec)
    return dict(materials=report, textures=len(tex), images=len(imgs),
                external_images=sum(storage(v) == "external" for v in imgs),
                external_buffers=sum(storage(v) == "external" for v in data.get("buffers", [])),
                required_extensions=data.get("extensionsRequired", []), findings=issues,
                scope="JSON bindings only. No external resources opened, no decoding or render test.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asset", type=Path)
    parser.add_argument("--strict", action="store_true", help="Return 2 for binding findings")
    args = parser.parse_args()
    try:
        report = audit(read(args.asset))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as err:
        parser.error(str(err))
    print(json.dumps(report, ensure_ascii=True, indent=2))
    return 2 if args.strict and report["findings"] else 0

if __name__ == "__main__":
    sys.exit(main())
