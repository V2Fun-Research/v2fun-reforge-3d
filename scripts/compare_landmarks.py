"""Compare fixed-frame 2-D landmarks through consecutive modelling passes."""
import argparse
import hashlib
import json
import math
from pathlib import Path


def require(condition, what):
    if not condition:
        raise ValueError(what)


def record(obj, required, optional=()):
    require(isinstance(obj, dict), "Expected an object")
    need = set(required)
    require(need <= set(obj) <= need | set(optional),
            f"Missing {need - set(obj)}, unexpected {set(obj) - need - set(optional)}")


def label(value):
    require(isinstance(value, str) and value and value == value.strip(), "Use nonempty names")
    return value


def number(x):
    require(type(x) in (int, float) and math.isfinite(x) and x >= 0,
            f"Expected a finite nonnegative number, got {x!r}")
    return x


def size(s):
    require(type(s) is list and len(s) == 2 and
            all(type(n) is int and 1 < n <= 1000000 for n in s), "Invalid width or height")
    return s


def point(p, dims, ref):
    require(type(p) is list and len(p) == 2 and
            all(number(x) <= d for x, d in zip(p, dims)), f"Point outside image: {p!r}")
    return [x * r / d for x, d, r in zip(p, dims, ref)]


def diff(a, b):
    return [x - y for x, y in zip(a, b)]


def within(error, tolerance):
    return error <= tolerance or math.isclose(error, tolerance, rel_tol=1.e-12, abs_tol=1.e-12)


def summary(errors, failed):
    return dict(mean_px=sum(errors) / len(errors), max_px=max(errors),
                rms_px=math.sqrt(sum(x*x for x in errors) / len(errors)),
                count=len(errors), failures=failed, passed=not failed)


def region(plan, pts, dims, ref, prev):
    record(plan, ("limit_px", "points"), ("limits_px", "spans", "offsets"))
    target = plan["points"]
    limits = plan.get("limits_px", {})
    limit = number(plan["limit_px"])
    require(isinstance(target, dict) and target and isinstance(limits, dict) and
            set(limits) <= set(target), "Missing reference points or unknown point override")
    require(isinstance(pts, dict) and set(pts) == set(target),
            "Round must have exactly the reference points")
    p0 = {label(k): point(v, ref, ref) for k, v in target.items()}
    p1 = {k: point(v, dims, ref) for k, v in pts.items()}
    points, failures = {}, []
    for key in target:
        delta = diff(p1[key], p0[key])
        err = math.hypot(*delta)
        tol = number(limits.get(key, limit))
        points[key] = dict(reference=p0[key], measured=p1[key], delta_px=delta,
                           error_px=err, limit_px=tol, passed=within(err, tol))
        if prev:
            points[key]["improvement_px"] = prev["points"][key]["error_px"] - err
        if not points[key]["passed"]:
            failures.append(f"point {key}")
    checks = {"spans": [], "offsets": []}
    for kind, out in checks.items():
        pairs = plan.get(kind, [])
        require(type(pairs) is list, f"Expected a list for {kind}")
        seen = set()
        for row in pairs:
            require(type(row) is list and len(row) == 3, f"Malformed {kind} entry")
            a, b, tol = row
            number(tol)
            require(label(a) in target and label(b) in target and a != b, "Invalid endpoint")
            pair = frozenset((a, b))
            require(pair not in seen, f"Duplicate {kind} entry")
            seen.add(pair)
            v0, v1 = diff(p0[b], p0[a]), diff(p1[b], p1[a])
            result = dict(start=a, end=b)
            if kind == "spans":
                d0, d1 = math.hypot(*v0), math.hypot(*v1)
                require(d0 > 1.e-8, "Reference length is zero")
                err = abs(d1 - d0) / d0
                result.update(reference_px=d0, measured_px=d1, ratio=d1 / d0,
                              error_fraction=err, limit_fraction=tol)
            else:
                delta = diff(v1, v0)
                err = math.hypot(*delta)
                result.update(reference_px=v0, measured_px=v1, delta_px=delta,
                              error_px=err, limit_px=tol)
            result["passed"] = within(err, tol)
            out.append(result)
            if not result["passed"]:
                failures.append(f"{kind} {a} -> {b}")
    errors = [q["error_px"] for q in points.values()]
    return dict(points=points, **checks, **summary(errors, failures))


def compare(data):
    record(data, ("frame", "size", "regions", "rounds"))
    frame, ref = label(data["frame"]), size(data["size"])
    plans = data["regions"]
    require(isinstance(plans, dict) and plans, "No regions to check")
    require(isinstance(data["rounds"], list) and len(data["rounds"]) >= 2,
            "Supply a baseline and at least one revision")
    names, rounds = set(), []
    for view in data["rounds"]:
        record(view, ("name", "frame", "size", "points"))
        name, dims = label(view["name"]), size(view["size"])
        require(name not in names, "Duplicate pass name")
        names.add(name)
        require(view["frame"] == frame, "Changed frame, camera or crop")
        # A one-pixel raster rounding allowance on the smaller image only.
        w, h = dims
        require(abs(w * ref[1] - h * ref[0]) <= max(ref + dims),
                "Aspect ratio changed. Restore the original framing.")
        require(isinstance(view["points"], dict) and set(view["points"]) == set(plans),
                "Changed region set")
        reports, errors, failed = {}, [], []
        for key, plan in plans.items():
            last = rounds[-1]["regions"][key] if rounds else None
            stats = region(plan, view["points"][label(key)], dims, ref, last)
            reports[key] = stats
            errors.extend(p["error_px"] for p in stats["points"].values())
            if not stats["passed"]:
                failed.append(key)
        rounds.append(dict(name=name, size=dims, regions=reports, **summary(errors, failed)))
    return dict(frame=frame, size=ref, units="reference pixels, top left, +x right, +y down",
                passed=rounds[-1]["passed"], rounds=rounds,
                mean_improvement_px=rounds[0]["mean_px"] - rounds[-1]["mean_px"])


def unique(items):
    require(len(dict(items)) == len(items), "Duplicate key in JSON")
    return dict(items)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--report-only", action="store_true", help="Return zero for valid out-of-tolerance runs")
    a = p.parse_args()
    try:
        require(a.output.suffix.lower() == ".json" and
                a.input.resolve() != a.output.resolve() and
                not (a.output.exists() and a.input.samefile(a.output)), "Choose a separate JSON report")
        source = a.input.read_bytes()
        out = compare(json.loads(source.decode("utf-8-sig"), object_pairs_hook=unique))
        out["input_sha256"] = hashlib.sha256(source).hexdigest()
        a.output.write_text(json.dumps(out, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
                            encoding="utf-8")
    except (ValueError, OverflowError, OSError) as exc:
        p.exit(1, f"Invalid landmarks or paths: {exc}\n")
    for r in out["rounds"]:
        print(f"{r['name']}  mean {r['mean_px']:.3f} px  max {r['max_px']:.3f} px  "
              f"failed regions {r['failures']}")
    return 0 if out["passed"] or a.report_only else 2


if __name__ == "__main__":
    raise SystemExit(main())
