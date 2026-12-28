"""Blender background CLI. Save a signed displacement field on the fine mesh, never edit either source.
Static, aligned, outward-facing surfaces only. See references/sculpt-transfer.md.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np


def read(coll, prop, width=1, dtype='i'):
    a = np.empty(len(coll) * width, dtype)
    coll.foreach_get(prop, a)
    return a.reshape(-1, width) if width > 1 else a


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as file:
        for block in iter(lambda: file.read(1048576), b''):
            h.update(block)
    return h.hexdigest()


def surface(obj, scale):
    if obj.type != 'MESH' or obj.modifiers or obj.data.shape_keys:
        raise ValueError(obj.name + ': use a static evaluated copy with applied modifiers')
    mesh = obj.data
    matrix = np.asarray(obj.matrix_world, dtype='d')
    basis = matrix[:3,:3]
    if not len(mesh.polygons) or not np.linalg.det(basis) > 0:
        raise ValueError(obj.name + ': check scale, reflections, faces and outward normals')
    xyz = (read(mesh.vertices, 'co', 3, 'f') @ basis.T + matrix[:3,3]) * scale
    normal = read(mesh.vertices, 'normal', 3, 'f') @ np.linalg.inv(basis)
    length = np.linalg.norm(normal, axis=1)
    normal /= np.maximum(1.e-10, length)[:,None]
    if not (np.isfinite(xyz).all() and np.isfinite(normal).all()):
        raise ValueError('Non-finite geometry')
    corners = read(mesh.loops, 'vertex_index')
    start = read(mesh.polygons, 'loop_start')
    faces = read(mesh.polygons, 'material_index')
    slots = [slot.material.name if slot.material else '' for slot in obj.material_slots] or ['']
    labels = np.array(slots)[faces]
    # Vertices incident on two different finishes must not carry the same pigment across both.
    names, face_codes = np.unique(labels, return_inverse=True)
    ring = np.repeat(face_codes.ravel(), read(mesh.polygons, 'loop_total'))
    lo = np.full(len(xyz), len(names), 'i')
    hi = np.full(len(xyz), -1, 'i')
    np.minimum.at(lo, corners, ring)
    np.maximum.at(hi, corners, ring)
    ok = (lo == hi) & (length > 1.e-10)
    mesh.calc_loop_triangles()
    tri = read(mesh.loop_triangles, 'vertices', 3)
    face = read(mesh.loop_triangles, 'polygon_index')
    return dict(pos=xyz, normal=normal, tri=tri, tri_label=labels[face], ok=ok,
                label=names[np.maximum(hi, 0)], corners=corners, start=start)


def scene(path, names):
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    sc = bpy.context.scene
    return {key:surface(sc.objects[key], sc.unit_settings.scale_length) for key in names}


def generate(a, b, cfg, name):
    p, n = b['pos'], b['normal']
    same = len(a['pos']) == len(p) and all(
        np.array_equal(a[k], b[k]) for k in ('corners', 'start'))
    ok = b['ok'].copy()
    if same and not cfg.project_all:
        # Compare polygon loop order, not triangulation. A moved quad may change its diagonal.
        base, ref = a['pos'], a['normal']
        ok &= a['ok'] & (a['label'] == b['label'])
        method = 'indexed'
    else:
        if not (cfg.allow_projection or cfg.project_all):
            raise ValueError(name + ': topology changed. Check receiver and thickness before --allow-projection')
        method = 'nearest-face'
        tree = BVHTree.FromPolygons(a['pos'].tolist(), a['tri'].tolist(), all_triangles=True)
        base = p.copy()
        ref = n.copy()
        for i in np.flatnonzero(ok):
            point, normal, face, distance = tree.find_nearest(p[i], cfg.max_mm / 1000.)
            if point is None or a['tri_label'][face] != b['label'][i]:
                ok[i] = False
                continue
            base[i], ref[i] = point, normal
    delta = (p - base) * 1000.
    length = np.linalg.norm(delta, axis=1)
    cos = np.einsum('ij,ij->i', ref, n)
    signed = np.einsum('ij,ij->i', delta, ref)
    ok &= (cos >= cfg.min_cos) & (length <= cfg.max_mm)
    active = ok & (abs(signed) > cfg.deadband_mm)
    mm = np.where(active, signed, 0).astype('f')
    quantiles = np.percentile(signed[ok], [1, 50, 99]).tolist() if ok.any() else None
    record = dict(name=name, method=method, points=len(p), valid=int(ok.sum()),
                  missed=int((~ok).sum()), raised=int((mm>0).sum()), cut=int((mm<0).sum()),
                  raw_signed_mm_p01_p50_p99=quantiles)
    return record, dict(delta_mm=mm, valid=ok, position_m=p, object_name=np.array(name))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('secondary','fine','out'):
        p.add_argument(k, type=Path)
    p.add_argument('--object', action='append', required=True)
    p.add_argument('--max-mm', type=float, required=True)
    p.add_argument('--deadband-mm', type=float, default=0.)
    p.add_argument('--min-cos', type=float, default=.5)
    p.add_argument('--allow-projection', action='store_true')
    p.add_argument('--project-all', action='store_true')
    cfg = p.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not (np.isfinite(cfg.max_mm) and 0 <= cfg.deadband_mm < cfg.max_mm and 0 < cfg.min_cos <= 1):
        p.error('Check distance, deadband and normal limit')
    if len(set(cfg.object)) != len(cfg.object):
        p.error('Select each mesh once')
    paths = [cfg.secondary.resolve(), cfg.fine.resolve()]
    out = cfg.out.resolve()
    if out.exists():
        p.error('Use a new output directory')
    hashes = list(map(digest, paths))
    if hashes[0] == hashes[1]:
        p.error('Identical files cannot demonstrate a new sculpt')
    a, b = [scene(path, cfg.object) for path in paths]
    records, arrays = [], []
    for i,name in enumerate(cfg.object):
        record, data = generate(a[name], b[name], cfg, name)
        record['file'] = 'field_%03d.npz' % i
        records.append(record)
        arrays.append(data)
    out.mkdir(parents=True, exist_ok=False)
    for record, data in zip(records, arrays):
        np.savez_compressed(out / record['file'], **data)
    report = dict(secondary_sha256=hashes[0], fine_sha256=hashes[1], max_mm=cfg.max_mm,
                  deadband_mm=cfg.deadband_mm, min_cos=cfg.min_cos, objects=records)
    (out / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False,
                                                 allow_nan=False), encoding='utf8')
    print(json.dumps(records))
    if any(not r['valid'] for r in records):
        raise ValueError('No valid match for a selected object. Do not apply this output.')
    if not any(r['raised'] or r['cut'] for r in records):
        raise ValueError('No verified sculpt change beyond the deadband.')


if __name__ == '__main__':
    main()
