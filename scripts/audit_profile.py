"""Audit straight, broad chamfers on a static GLB. Run with GLB PLAN.json REPORT.json.
Each profile supplies a unique node, parallel inner_m and outer_m line endpoints
in world metres, an image measurement axis and a positive [min,max] width_px.
A perspective camera uses eye_m,target_m,up,focal_px,size. Measurements come
from connected triangle sections, never vertex snaps or the design endpoints.
Flat core width is reported separately from the virtual sharp-to-sharp span
obtained by extending the measured flat to its two measured support faces.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

norm = np.linalg.norm


def vector(x, shape):
    a = np.asarray(x, dtype=float)
    if a.shape != shape or not np.isfinite(a).all():
        raise ValueError('Invalid vector or endpoints')
    return a


def unit(a):
    if norm(a) < 1e-10:
        raise ValueError('Zero axis or degenerate geometry')
    return a / norm(a)


def projector(c):
    eye = vector(c['eye_m'], (3,))
    f = unit(vector(c['target_m'], (3,)) - eye)
    right = unit(np.cross(f, vector(c['up'], (3,))))
    screen = np.column_stack([right, np.cross(f, right)])
    size = vector(c['size'], (2,))
    focal = float(c['focal_px'])
    if not (np.isfinite(focal) and focal > 0 and np.all(size > 0)):
        raise ValueError('Invalid camera')

    def project(points):
        d = points - eye
        z = d @ f
        if np.any(z <= 0):
            raise ValueError('Feature behind camera')
        return size / 2 + (d @ screen) * focal / z[:, None]
    return project


def sections(t, origin, tangent, across, n):
    """Clip triangles to a plane. Return oriented 3-D segments and normal errors."""
    d = (t - origin) @ tangent
    keep = np.flatnonzero((d.min(1) <= 0) & (d.max(1) >= 0))
    segments = []
    for i in keep:
        a, b, c = t[i]
        normal = unit(np.cross(b - a, c - a))
        hits = []
        for j in range(3):
            u, v = d[i, j - 1], d[i, j]
            if u == 0:
                hits.append(t[i, j - 1])
            elif u * v < 0:
                hits.append(t[i, j - 1] + u / (u - v) * (t[i, j] - t[i, j - 1]))
        if len(hits) != 2 or norm(hits[1] - hits[0]) <= 1e-9:
            continue
        if (hits[1] - hits[0]) @ across < 0:
            hits.reverse()
        err = float(np.degrees(np.arccos(np.clip(abs(normal @ n), 0, 1))))
        segments.append((*hits, err))
    return sorted(segments, key=lambda s: s[0] @ across)


def support(segments, start, direction, n, width, eps):
    """Follow connected micro-bevels only, until reaching a substantial flank."""
    p = start
    used = set()
    for _ in range(len(segments)):
        candidates = []
        for j, (a, b, _) in enumerate(segments):
            if j in used:
                continue
            if norm(b - p) < norm(a - p):
                a, b = b, a
            if norm(a - p) > eps:
                continue
            v = unit(b - a)
            if v @ direction < -.05:
                continue
            candidates.append((norm(b - a), j, a, b, v))
        if not candidates:
            break
        length, j, a, b, v = max(candidates, key=lambda x: x[0])
        used.add(j)
        bend = float(np.degrees(np.arccos(np.clip(v @ direction, -1, 1))))
        if bend >= 22 and length > .045 * width:
            # Intersect the measured core and support line within the cut plane.
            transverse = unit(n - direction * (direction @ n))
            if abs(v @ transverse) < .1:
                break
            corner = a - v * (((a - start) @ transverse) / (v @ transverse))
            if norm(corner - start) <= .15 * width and norm(corner - a) <= .15 * width:
                return corner, bend
            break
        if norm(b - start) > .20 * width:
            break
        p = b
    raise ValueError('Missing connected support face or oversized roundover')


def measure(t, spec, project):
    inner, outer = (vector(spec[key], (2, 3)) for key in ('inner_m', 'outer_m'))
    tangent = unit(inner[1] - inner[0])
    span = outer[0] - inner[0]
    width, across = norm(span), unit(span)
    if norm(outer[1] - inner[1] - span) > width * 1e-4 or abs(tangent @ across) > 1e-4:
        raise ValueError('Requires parallel edges with paired perpendicular stations')
    n = unit(np.cross(tangent, across))
    axis = unit(vector(spec['axis_px'], (2,)))
    low, high = vector(spec['width_px'], (2,))
    if not 0 < low <= high:
        raise ValueError('Invalid pixel limits')
    eps = min(width * .0001, 2e-6)
    rows = []
    for station in np.linspace(.08, .92, 7):
        start = inner[0] + station * (inner[1] - inner[0])
        row = dict(station=round(float(station), 4), passed=False)
        rows.append(row)
        segments = sections(t, start, tangent, across, n)
        runs = []
        for a, b, error in segments:
            if error > 3 or max(abs((a - start) @ n), abs((b - start) @ n)) > width * .08:
                continue
            if runs and norm(runs[-1][1] - a) <= eps:
                runs[-1][1] = b
                runs[-1][2] = max(runs[-1][2], error)
            elif not runs or norm(runs[-1][1] - b) > eps:
                runs.append([a, b, error])
        valid = [(a, b, err) for a, b, err in runs
                 if norm(a - start) <= .16 * width and norm(b - start - span) <= .16 * width
                 and norm(b - a) >= .78 * width]
        if len(valid) != 1:
            row['reason'] = 'Expected one continuous planar facet at this station'
            continue
        a, b, error = valid[0]
        direction = unit(b - a)
        core = project(np.array([a, b]))
        row.update(core_px=float(abs((core[1] - core[0]) @ axis)),
                   core_m=float(norm(b - a)), normal_error_deg=error)
        try:
            left, angle_a = support(segments, a, -direction, n, width, eps)
            right, angle_b = support(segments, b, direction, n, width, eps)
        except ValueError as exc:
            row['reason'] = str(exc)
            continue
        points = np.array([left, right])
        uv = project(points)
        pixels = float(abs((uv[1] - uv[0]) @ axis))
        row.update(edges_m=points.tolist(), edges_px=uv.tolist(), width_px=pixels,
                   width_m=float(norm(right - left)), flank_angles_deg=[angle_a, angle_b])
        if max(norm(left - start), norm(right - start - span)) > .10 * width:
            row['reason'] = 'Measured crease misplaced'
        elif not low <= pixels <= high:
            row['reason'] = 'Projected width out of range'
        else:
            row['passed'] = True
    spans = [r['width_px'] for r in rows if 'width_px' in r]
    return dict(samples=rows, min_px=min(spans, default=None), max_px=max(spans, default=None),
                passed=all(r['passed'] for r in rows))


def audit(asset, plan, material_scripts=None):
    paths = ([Path(material_scripts)] if material_scripts else
             [Path(__file__).resolve().parents[1] / 'modules/materials/scripts'])
    lib = next((p for p in paths if all((p / f).is_file()
                for f in ('audit_surface_uv.py', 'audit_coplanar.py'))), None)
    if lib is None:
        raise ValueError('Supply --material-scripts path to modules/materials/scripts')
    sys.path.insert(0, str(lib))
    from audit_surface_uv import read
    from audit_coplanar import collect
    raw = Path(plan).read_bytes()
    data = json.loads(raw)
    doc, acc, _, digest = read(Path(asset))
    report = dict(sha256=digest, plan_sha256=hashlib.sha256(raw).hexdigest(), passed=False,
                  profiles=[], frame=data['frame'], camera=data['camera'])
    project = projector(data['camera'])
    stats = dict(skipped=[], triangles=0, degenerate_nodes=[], zero_area=0)
    parts = collect(doc, acc, stats)
    if data['frame'] not in ('blender_z_up', 'gltf_y_up'):
        raise ValueError('Invalid frame')
    names = [p['id'] for p in data['profiles']]
    if not names or len(names) != len(set(names)):
        raise ValueError('Expected unique nonempty profile list')
    for spec in data['profiles']:
        entry = dict(id=spec['id'], node=spec['node'], limits_px=spec['width_px'], passed=False)
        report['profiles'].append(entry)
        selected = [p for p in parts if p['name'] == spec['node']]
        if len(selected) != 1 or any(k['name'] == spec['node'] for k in stats['skipped']):
            entry['reason'] = 'Missing, duplicate or unsupported node'
            continue
        t = selected[0]['t'] * .001
        if data['frame'] == 'blender_z_up':
            t = t[:, :, [0, 2, 1]] * [1., -1., 1.]
        entry.update(measure(t, spec, project))
    report['passed'] = all(p['passed'] for p in report['profiles'])
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('asset', 'plan', 'output'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--material-scripts', type=Path)
    args = parser.parse_args()
    if args.output.resolve() in (args.asset.resolve(), args.plan.resolve()):
        parser.error('Output would overwrite an input')
    try:
        result = audit(args.asset, args.plan, args.material_scripts)
    except Exception as exc:
        result = dict(passed=False, error=str(exc))
        for key, path in [('sha256', args.asset), ('plan_sha256', args.plan)]:
            if path.is_file():
                result[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in result.items() if k not in ('profiles', 'camera')}))
    raise SystemExit(0 if result['passed'] else 1)
