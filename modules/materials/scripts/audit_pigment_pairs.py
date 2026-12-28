"""Compare matched clean material patches. See audit_pigment_pairs.md."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image


def lab(rgb):
    """sRGB 8-bit to CIELAB D65."""
    x = np.asarray(rgb, dtype=float) / 255
    x = np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
    xyz = np.array([[.4124564, .3575761, .1804375],
                    [.2126729, .7151522, .0721750],
                    [.0193339, .1191920, .9503041]]) @ x
    q = xyz / [.95047, 1., 1.08883]
    d = 6/29
    a, b, c = np.where(q > d**3, np.cbrt(q), q / (3*d*d) + 4/29)
    return np.array([116*b-16, 500*(a-b), 200*(b-c)])


def patch(image, roi):
    """Box edges are exclusive on right/bottom. Polygon includes pixel centers."""
    if len(roi) == 4 and all(type(n) is int for n in roi):
        x0, y0, x1, y1 = roi
        mask = None
    else:
        poly = np.asarray(roi, dtype=float)
        if poly.ndim != 2 or poly.shape[1] != 2 or len(poly) < 3 or not np.isfinite(poly).all():
            raise ValueError("Expected a box [l,t,r,b] or a polygon [[x,y],...]")
        x0, y0 = np.floor(poly.min(axis=0)).astype(int)
        x1, y1 = np.ceil(poly.max(axis=0)).astype(int)
        mask = poly
    if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
        raise ValueError(f"Invalid or clipped ROI {roi} in {image.size}")
    rgba = np.asarray(image.crop((x0, y0, x1, y1)).convert("RGBA"))
    keep = rgba[..., 3] == 255
    if mask is not None:
        y, x = np.ogrid[y0:y1, x0:x1]
        y, x = y + .5, x + .5
        inside = np.zeros_like(keep)
        for (u, v), (s, t) in zip(mask, np.roll(mask, 1, axis=0)):
            if v != t:
                inside ^= ((v > y) != (t > y)) & (x < u + (s-u)*(y-v)/(t-v))
        keep &= inside
    rgb = rgba[..., :3].astype(float)
    luma = rgb @ [.2126, .7152, .0722]
    # Require every pixel in the convolution support to be in the same patch.
    h, w = luma.shape
    if min(h, w) < 5 or keep.sum() < 64:
        raise ValueError("Too few opaque interior pixels")
    valid = keep[2:-2, 2:-2].copy()
    blur = np.zeros(valid.shape)
    for j, r in enumerate([1, 4, 6, 4, 1]):
        for i, c in enumerate([1, 4, 6, 4, 1]):
            sl = np.s_[j:j+h-4, i:i+w-4]
            valid &= keep[sl]
            blur += luma[sl] * (r*c/256.)
    if valid.sum() < 25:
        raise ValueError("Not enough interior samples with 5 x 5 context")
    detail = (luma[2:-2, 2:-2] - blur)[valid]
    low, high = np.percentile(luma[keep], [10, 90])
    return dict(n=int(keep.sum()), n_detail=int(valid.sum()),
                median_rgb=np.median(rgb[keep], axis=0).tolist(),
                y10=float(low), y90=float(high), span=float(high-low),
                hf=float(detail.std()))


def errors(sample, ref):
    return dict(delta_e76=float(np.linalg.norm(lab(sample["median_rgb"])-lab(ref["median_rgb"]))),
                span=abs(sample["span"]-ref["span"]), hf=abs(sample["hf"]-ref["hf"]))


def compare(samples, target, thresholds):
    result = {}
    for role in ("before", "after"):
        if role in samples:
            result[role] = errors(samples[role], samples[target])
    if "after" not in result:
        return dict(errors=result, change="baseline")
    gain = {k: result["before"][k]-result["after"][k] for k in thresholds}
    better = [k for k, v in gain.items() if v > thresholds[k]]
    worse = [k for k, v in gain.items() if v < -thresholds[k]]
    return dict(errors=result, gain=gain, better=better, worse=worse,
                change=("mixed" if worse else "improved") if better else
                       ("regressed" if worse else "unchanged"))


def audit(path, baseline=False):
    path = Path(path)
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    tolerance = {"delta_e76": .5, "span": .5, "hf": .1}
    tolerance.update(cfg.get("tolerance", {}))
    if set(tolerance) != {"delta_e76", "span", "hf"} or not all(
            np.isfinite(v) and v >= 0 for v in tolerance.values()):
        raise ValueError("Invalid tolerance")
    report = dict(mode="baseline" if baseline else "comparison", tolerance=tolerance,
                  units="display sRGB 0-255, Rec.709 luma Y', 5x5 highpass std, D65 CIE76",
                  note="Relative patch distances only. Art may include lighting. No automatic approval.",
                  measurements=[])
    if not cfg["patches"] or not cfg["passes"]:
        raise ValueError("Need patches and passes")
    roles = ("art", "cloud", "before") if baseline else ("art", "cloud", "before", "after")
    for draw in cfg["passes"]:
        mode = draw["mode"]
        if mode not in ("unlit", "lit"):
            raise ValueError("Expected unlit or lit")
        if mode == "lit" and not draw.get("light_setup"):
            raise ValueError("Describe the shared lighting and exposure before comparing lit renders")
        if not draw.get("view"):
            raise ValueError("Specify the shared view and sampling scale")
        if mode == "unlit" and draw.get("art_kind", "lit") != "unlit":
            targets = ["cloud"]
        else:
            targets = ["art", "cloud"]
        files = {role: draw["files"][role] for role in roles}
        images = {}
        for role, filename in files.items():
            with Image.open(path.parent / filename) as tmp:
                expected = draw.get("sizes", {}).get(role, draw.get("size"))
                if expected is not None and list(tmp.size) != expected:
                    raise ValueError(f"Recheck {role} coordinates for size {tmp.size}")
                images[role] = tmp.convert("RGBA")
        for item in cfg["patches"]:
            if mode not in item.get("modes", ["unlit", "lit"]):
                continue
            boxes = item.get("per_mode", {}).get(mode, item.get("roi", {}))
            values = {role: patch(images[role], boxes[role]) for role in roles}
            tests = {t: compare(values, t, tolerance) for t in targets}
            report["measurements"].append(dict(name=item["name"], material=item["material"],
                    mode=mode, view=draw["view"], light_setup=draw.get("light_setup"),
                    art_kind=draw.get("art_kind", "lit"), files=files,
                    roi={r: boxes[r] for r in roles}, samples=values, compared_to=tests))
    if not report["measurements"]:
        raise ValueError("No matching patches")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    report = audit(args.plan, args.baseline)
    if args.out.resolve() == args.plan.resolve() or args.out.suffix.lower() != ".json":
        parser.error("Use a separate .json file for the report")
    args.out.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    for row in report["measurements"]:
        print(row["mode"], row["name"], "Y90-10", *(f"{r}={s['span']:.2f}" for r, s in row["samples"].items()),
              *(f"vs {t}={x['change']}" for t, x in row["compared_to"].items()))


if __name__ == "__main__":
    main()
