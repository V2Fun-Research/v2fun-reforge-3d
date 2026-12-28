"""Read-only overlap candidates for the default static GLB scene. Units in the report are mm."""
import argparse, json, math
from pathlib import Path
import numpy as np
from audit_surface_uv import read, frame


def polygon_overlap(a, b, n):
    """Intersect two triangles in their dominant plane; edges touching have zero area."""
    k = np.argmax(abs(n))
    a2, b2 = np.delete(a, k, 1), np.delete(b, k, 1)
    orientation = np.sign(n[k]) * (-1 if k == 1 else 1)
    poly = list(a2)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        d = b2[j] - b2[i]
        normal = orientation * np.array([-d[1], d[0]])
        last = poly[-1]
        prev = (last - b2[i]) @ normal
        cut = []
        for p in poly:
            side = (p - b2[i]) @ normal
            if side * prev < 0:
                cut.append(last + (p - last) * prev / (prev - side))
            if side >= 0:
                cut.append(p)
            prev, last = side, p
        if len(cut) < 3:
            return 0., None
        poly = cut
    xy = np.asarray(poly)
    u, v = (xy - xy[:1]).T
    area = abs(u @ np.roll(v, 1) - v @ np.roll(u, 1)) * .5 / abs(n[k])
    pt = xy.mean(0)
    z = a[0, k] - (pt - a2[0]) @ np.delete(n, k) / n[k]
    return area, np.insert(pt, k, z)


def collect(doc, acc, report):
    nodes = doc.get('nodes', [])
    if doc.get('scenes'):
        roots = doc['scenes'][doc.get('scene', 0)].get('nodes', [])
    else:
        children = {i for node in nodes for i in node.get('children', [])}
        roots = sorted(set(range(len(nodes))) - children)
    stack = [(i, np.eye(4)) for i in reversed(roots)]
    seen = set()
    parts = []
    while stack:
        i, parent = stack.pop()
        if i in seen:
            raise ValueError('Invalid shared node or cycle')
        seen.add(i)
        obj = nodes[i]
        matrix = parent @ frame(obj)
        stack.extend((child, matrix) for child in reversed(obj.get('children', [])))
        if 'mesh' not in obj:
            continue
        name = obj.get('name') or 'node#' + str(i)
        trs = matrix[:3, :3]
        mesh = doc['meshes'][obj['mesh']]
        determinant = np.linalg.det(trs)
        if ('skin' in obj or 'EXT_mesh_gpu_instancing' in obj.get('extensions', {})
                or not np.isfinite(matrix).all() or abs(determinant) < 1e-25):
            report['skipped'].append(dict(node=i, name=name, reason='skin, instancing or singular transform'))
            continue
        triangles = []
        for j, prim in enumerate(mesh['primitives']):
            try:
                if (prim.get('mode', 4) != 4 or prim.get('targets') or
                        'KHR_draco_mesh_compression' in prim.get('extensions', {})):
                    raise ValueError('Requires uncompressed static triangles')
                pos = acc(prim['attributes']['POSITION'])
                idx = (acc(prim['indices']) if 'indices' in prim else np.arange(len(pos))).reshape(-1, 3)
                if not len(idx) or not np.isfinite(pos).all():
                    raise ValueError('Empty or nonfinite geometry')
                t = ((pos @ trs.T + matrix[:3, 3]) * 1000.)[idx]
                # Mirrored nodes reverse their front-face winding in the renderer.
                triangles.append(t if determinant > 0 else t[:, ::-1])
            except (ValueError, KeyError, IndexError) as exc:
                report['skipped'].append(dict(node=i, name=name, primitive=j, reason=str(exc)))
        if not triangles:
            continue
        t = np.concatenate(triangles)
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        length = np.linalg.norm(n, axis=1)
        ok = length > 1e-11
        report['triangles'] += len(t)
        if not ok.all():
            count = int((~ok).sum())
            report['zero_area'] += count
            report['degenerate_nodes'].append(dict(node=i, name=name, triangles=count))
        if not ok.any():
            continue
        t, n = t[ok], n[ok] / length[ok, None]
        lo, hi = t.min(1), t.max(1)
        parts.append(dict(id=i, name=name, t=t, n=n, lo=lo, hi=hi,
                          lower=lo.min(0), upper=hi.max(0)))
    return parts


def batches(a, b, i, j, eps, self_pair):
    # Recursively subdivide large mesh pairs. Both sets are filtered against the
    # opposite bounds, so a large spanning triangle stays eligible on either side.
    stack = [(i, j)]
    while stack:
        i, j = stack.pop()
        if len(i) * len(j) > 65536:
            if len(i) >= len(j):
                l, r, s, w = a, b, i, j
            else:
                l, r, s, w = b, a, j, i
            centers = l['lo'][s] + l['hi'][s]
            axis = np.argmax(np.ptp(centers, 0))
            mid = len(s) // 2
            order = np.argpartition(centers[:, axis], mid)
            for p in (s[order[:mid]], s[order[mid:]]):
                low, high = l['lo'][p].min(0) - eps, l['hi'][p].max(0) + eps
                keep = np.all((r['hi'][w] >= low) & (r['lo'][w] <= high), 1)
                q = w[keep]
                if len(q):
                    stack.append((p, q) if s is i else (q, p))
            continue
        mask = (i[:, None] < j[None, :]) if self_pair else np.ones((len(i), len(j)), bool)
        for axis in range(3):
            mask &= ((a['lo'][i, axis, None] - b['hi'][None, j, axis] <= eps) &
                     (b['lo'][None, j, axis] - a['hi'][i, axis, None] <= eps))
        u, v = np.nonzero(mask)
        if len(u):
            yield i[u], j[v]


def pair_hits(a, b, eps, min_cosine, min_area):
    i = np.where(np.all((a['lo'] <= b['upper'] + eps) & (a['hi'] >= b['lower'] - eps), 1))[0]
    j = np.where(np.all((b['lo'] <= a['upper'] + eps) & (b['hi'] >= a['lower'] - eps), 1))[0]
    if not len(i) or not len(j):
        return
    for i, j in batches(a, b, i, j, eps, a is b):
        keep = np.sum(a['n'][i] * b['n'][j], 1) >= min_cosine
        if not keep.any():
            continue
        i, j = i[keep], j[keep]
        t, u = a['t'][i], b['t'][j]
        n, m = a['n'][i], b['n'][j]
        gap = np.maximum(abs(np.sum((t - u[:, :1]) * m[:, None], 2)).max(1),
                         abs(np.sum((u - t[:, :1]) * n[:, None], 2)).max(1))
        keep = gap <= eps
        # Reject non-overlap and shared edges with the separating-axis test.
        for tri, other, normal in ((t, u, n), (u, t, m)):
            for k in range(3):
                ids = np.where(keep)[0]
                if not len(ids):
                    break
                p = tri[ids, k]
                inward = np.cross(normal[ids], tri[ids, (k + 1) % 3] - p)
                side = np.sum((other[ids] - p[:, None]) * inward[:, None], 2)
                keep[ids] &= side.max(1) > 0
        for k in np.where(keep)[0]:
            area, point = polygon_overlap(t[k], u[k], n[k])
            if area >= min_area and area > 0:
                yield float(area), point, n[k], float(gap[k])


def audit(asset, exact_mm=.0003, near_mm=0., min_area_mm2=.001, angle_deg=.01, cross_only=False):
    if not all(math.isfinite(v) and v >= 0 for v in (exact_mm, near_mm, min_area_mm2, angle_deg)) or angle_deg > 1:
        raise ValueError('Use nonnegative finite limits and an angular tolerance of at most one degree')
    doc, acc, _, sha = read(Path(asset))
    report = dict(sha256=sha, partial=False, skipped=[], mesh_nodes=0, triangles=0, zero_area=0, degenerate_nodes=[],
                  exact_mm=exact_mm, near_mm=near_mm, min_area_mm2=min_area_mm2, angle_deg=angle_deg,
                  cross_only=cross_only, pose='default', animations=len(doc.get('animations', [])),
                  candidate_count=0, candidates=[])
    parts = collect(doc, acc, report)
    report['mesh_nodes'] = len(parts)
    report['partial'] = bool(report['skipped'] or not parts)
    if not parts:
        return report
    limit = max(exact_mm, near_mm)
    min_cosine = math.cos(math.radians(angle_deg)) - 1e-14
    lower, upper = (np.stack([a[key] for a in parts]) for key in ('lower', 'upper'))
    for idx, a in enumerate(parts):
        mask = np.all((upper + limit >= a['lower']) & (lower <= a['upper'] + limit), 1)
        mask[:idx + int(cross_only)] = False
        for j in np.where(mask)[0]:
            b = parts[j]
            groups = {}
            for area, point, normal, gap in pair_hits(a, b, limit, min_cosine, min_area_mm2):
                kind = 'coplanar' if gap <= exact_mm else 'near'
                entry = groups.setdefault(kind, dict(a=a['name'], b=b['name'], nodes=[a['id'], b['id']],
                    within_node=a is b, kind=kind, area_mm2=0., triangle_pairs=0, max_gap_mm=0., peak_mm2=0.))
                entry['area_mm2'] += area
                entry['triangle_pairs'] += 1
                entry['max_gap_mm'] = max(entry['max_gap_mm'], gap)
                if area > entry['peak_mm2']:
                    entry['peak_mm2'] = area
                    entry['example_mm'] = point.round(6).tolist()
                    entry['normal_gltf'] = normal.round(7).tolist()
            report['candidates'].extend(groups.values())
    report['candidates'].sort(key=lambda r: -r['area_mm2'])
    report['candidate_count'] = len(report['candidates'])
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('asset', type=Path)
    ap.add_argument('out', type=Path)
    ap.add_argument('--exact-mm', type=float, default=.0003)
    ap.add_argument('--near-mm', type=float, default=0.)
    ap.add_argument('--min-area-mm2', type=float, default=.001)
    ap.add_argument('--angle-deg', type=float, default=.01)
    ap.add_argument('--cross-only', action='store_true', help='Exclude within-node face pairs')
    args = ap.parse_args()
    if args.asset.resolve() == args.out.resolve() or args.out.suffix.lower() != '.json':
        ap.error('Choose a separate JSON report')
    result = audit(args.asset, args.exact_mm, args.near_mm, args.min_area_mm2, args.angle_deg, args.cross_only)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    print('Nodes', result['mesh_nodes'], 'triangles', result['triangles'], 'candidates', result['candidate_count'],
          'degenerate triangles', result['zero_area'], 'partial', result['partial'])
    if result['partial']:
        raise SystemExit('Incomplete geometry review. Check the default scene and skipped nodes.')


if __name__ == '__main__':
    main()

