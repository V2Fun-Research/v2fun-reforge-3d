"""Sample embedded base color images without accessing external files."""
import base64
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
from PIL import Image

def collect(path):
    raw = path.read_bytes()
    signature, version, size, count, tag = struct.unpack_from("<4sIII4s", raw)
    if signature != b"glTF" or version != 2 or tag != b"JSON" or size != len(raw):
        raise ValueError("Expected GLB 2")
    data = json.loads(raw[20:20+count])
    start = 28 + count
    result, cache = {}, {}
    for i, mat in enumerate(data.get("materials", [])):
        ref = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if ref is None:
            continue
        source = data["textures"][ref["index"]].get("source")
        if source is None:
            continue
        if source not in cache:
            im = data["images"][source]
            if "bufferView" in im:
                view = data["bufferViews"][im["bufferView"]]
                at = start + view.get("byteOffset", 0)
                encoded = raw[at:at+view["byteLength"]]
            elif im.get("uri", "").startswith("data:image/"):
                encoded = base64.b64decode(im["uri"].split(",", 1)[1], validate=True)
            else:
                continue
            with Image.open(BytesIO(encoded), formats=("PNG","JPEG","WEBP")) as picture:
                cut = picture.convert("RGB").resize((64,64), Image.Resampling.NEAREST)
                cache[source] = base64.b64encode(cut.tobytes()).decode("ascii")
        result[i] = cache[source]
    return result

if __name__ == "__main__":
    src, dest = map(Path, sys.argv[1:])
    samples = collect(src)
    with dest.open("x", encoding="utf-8") as output:
        json.dump(samples, output)
    print(len(samples), "base color samples")
