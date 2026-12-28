"""Pack 8-bit numeric channels. No resizing, color conversion or output replacement."""
import argparse
from contextlib import ExitStack
from pathlib import Path
from PIL import Image, ImageOps

def pack(sources, out):
    size = None
    channels = []
    with ExitStack() as done:
        for spec in sources:
            invert = spec.startswith("!")
            value = spec[1:] if invert else spec
            if value.isdecimal():
                n = int(value)
                if n > 255:
                    raise ValueError("Literal values must be between 0 and 255")
                channels.append(255-n if invert else n)
                continue
            filename, sep, band = value.rpartition("#")
            if not sep or band not in ("L", "R", "G", "B", "A"):
                raise ValueError("Specify a source as path#L, #R, #G, #B or #A")
            path = Path(filename)
            with path.open("rb") as f:
                header = f.read(26)
            if len(header) < 26 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[24] != 8:
                raise ValueError(f"{path} must be an 8-bit PNG")
            im = done.enter_context(Image.open(path))
            if im.mode not in ("L", "LA", "RGB", "RGBA") or getattr(im, "n_frames", 1) != 1:
                raise ValueError("Expected a single non-palette numeric image")
            if band not in im.getbands():
                raise ValueError(f"{band} not present in {path}")
            if size and im.size != size:
                raise ValueError(f"Size mismatch for {path}")
            size = im.size
            layer = im.getchannel(band)
            channels.append(ImageOps.invert(layer) if invert else layer)
        if not size or out.suffix.lower() != ".png":
            raise ValueError("Supply at least one image channel and a .png output")
        planes = [Image.new("L", size, c) if isinstance(c, int) else c for c in channels]
        mode = "RGB" if len(planes) == 3 else "RGBA"
        with out.open("xb") as f:
            Image.merge(mode, planes).save(f, format="PNG")
        with Image.open(out) as result:
            if result.size != size or result.mode != mode:
                raise RuntimeError("Output metadata mismatch")
            for source, actual in zip(planes, result.split()):
                if source.tobytes() != actual.tobytes():
                    raise RuntimeError("Output samples changed")
    print(f"Verified {mode} {size[0]} x {size[1]}")

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("r","g","b","a"):
        p.add_argument("--"+key, required=key!="a")
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    try:
        pack([args.r,args.g,args.b]+([] if args.a is None else [args.a]), args.out)
    except (OSError, ValueError, RuntimeError, Image.DecompressionBombError) as err:
        p.error(str(err))
