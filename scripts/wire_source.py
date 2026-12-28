r"""Extract verified polygon boundaries for a static Blender/GLB pair.

blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
    -P wire_source.py -- INPUT.blend INPUT.glb OUT.json

Only consume the atomic output on success, with both input digests checked.
We match coordinates in local mesh space, before node placement and UV splits.
"""
import base64
import collections
import gzip
import hashlib
import json
import struct
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    with path.open('rb') as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
        return digest.hexdigest()


def glb_meshes(raw):
    magic, version, length, size, kind = struct.unpack_from('<4sIII4s', raw)
    require((magic, version, length, kind) == (b'glTF', 2, len(raw), b'JSON'), 'Invalid GLB')
    doc = json.loads(raw[20:20 + size])
    n, kind = struct.unpack_from('<I4s', raw, 20 + size)
    buf = memoryview(raw)[28 + size:]
    require(kind == b'BIN\0' and len(buf) == n and len(doc['buffers']) == 1 and
            'uri' not in doc['buffers'][0] and n - 3 <= doc['buffers'][0]['byteLength'] <= n,
            'Expected one embedded GLB buffer')
    require(not doc.get('animations') and not doc.get('skins'), 'Static meshes only')

    def accessor(index, vector):
        require(0 <= index < len(doc['accessors']), 'Invalid accessor index')
        a = doc['accessors'][index]
        require(not a.get('normalized') and 'sparse' not in a and
                0 <= a['bufferView'] < len(doc['bufferViews']), 'Unsupported accessor')
        view = doc['bufferViews'][a['bufferView']]
        require(view['buffer'] == 0 and 'EXT_meshopt_compression' not in view.get('extensions', {}),
                'Unsupported compressed or external view')
        formats = {5126: '<f4'} if vector else {5121: 'u1', 5123: '<u2', 5125: '<u4'}
        require(a['type'] == ('VEC3' if vector else 'SCALAR') and a['componentType'] in formats,
                'Expected float positions and unsigned indices')
        dtype = np.dtype(formats[a['componentType']])
        count, width = a['count'], 3 if vector else 1
        start, offset = view.get('byteOffset', 0), a.get('byteOffset', 0)
        step = view.get('byteStride', dtype.itemsize * width)
        require(start >= 0 and offset >= 0 and count > 0 and step >= width * dtype.itemsize and
                offset + (count - 1) * step + width * dtype.itemsize <= view['byteLength'] and
                start + view['byteLength'] <= doc['buffers'][0]['byteLength'], 'Accessor out of range')
        return np.ndarray((count, width), dtype, buf, start + offset, (step, dtype.itemsize))

    def primitive(p):
        require(p.get('mode', 4) == 4 and not p.get('targets') and
                'KHR_draco_mesh_compression' not in p.get('extensions', {}), 'Expected static triangles')
        pos = accessor(p['attributes']['POSITION'], True)
        require(np.isfinite(pos).all(), 'Nonfinite positions')
        if 'indices' in p:
            indices = accessor(p['indices'], False).reshape(-1)
            require(int(indices.max()) < len(pos), 'Index out of range')
            pos = pos[indices]
        name = None
        if 'material' in p:
            require(0 <= p['material'] < len(doc['materials']), 'Invalid GLB material')
            name = doc['materials'][p['material']].get('name')
        return name, pos.reshape(-1, 3, 3)

    objects = collections.defaultdict(list)
    names = set()
    for node in doc['nodes']:
        if 'mesh' not in node:
            continue
        name = node.get('name')
        require(name and name not in names and 'EXT_mesh_gpu_instancing' not in node.get('extensions', {}),
                'Expected unique named mesh nodes without GPU instancing')
        names.add(name)
        objects[node['mesh']].append(name)
    require(objects and set(objects) == set(range(len(doc['meshes']))), 'Unmapped GLB mesh')
    for mi, mesh in enumerate(doc['meshes']):
        require(mesh['primitives'], 'Empty GLB mesh')
        yield mi, objects[mi], [primitive(p) for p in mesh['primitives']]


def field(collection, attr, width=1, dtype=np.int32):
    a = np.empty(len(collection) * width, dtype)
    collection.foreach_get(attr, a)
    return a if width == 1 else a.reshape(-1, width)


def match(obj, prims):
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangles = mesh.loop_triangles
    sides = field(mesh.polygons, 'loop_total')
    require(len(triangles) == int(sides.sum()) - 2 * len(sides) ==
            sum(len(pos) for _, pos in prims), 'Triangle count mismatch')
    faces = field(triangles, 'polygon_index')
    slots = field(mesh.polygons, 'material_index')[faces]
    xyz = field(mesh.vertices, 'co', 3, np.float32)[:, [0, 2, 1]]
    xyz[:, 2] *= -1  # Blender XYZ to glTF Y-up
    positions = xyz[field(triangles, 'vertices', 3)]

    # The exporter may split by material and duplicate vertices at UV seams.
    # Compare every triangle corner, preserving order within each material.
    if len(prims) == 1 and prims[0][0] is None:
        groups = {None: np.arange(len(triangles))}
    else:
        by_name = collections.defaultdict(list)
        for index in np.unique(slots):
            mat = obj.material_slots[int(index)].material if 0 <= index < len(obj.material_slots) else None
            by_name[mat.name if mat else None].append(index)
        groups = {name: np.flatnonzero(np.isin(slots, indices)) for name, indices in by_name.items()}
    order = []
    for name, pos in prims:
        matches = [key for key, idx in groups.items() if (name is None or key == name) and
                   len(idx) == len(pos) and np.array_equal(positions[idx], pos)]
        require(len(matches) == 1, 'Material, vertex positions or corner order mismatch')
        order.append(groups.pop(matches[0]))
    require(not groups, 'Missing material groups')

    # Bit i describes the side opposite corner i. Adjacent loop indices,
    # including the last-to-first wrap, are the original polygon boundary.
    loops = field(triangles, 'loops', 3)
    sizes = sides[faces]
    mask = np.zeros(len(triangles), np.uint8)
    for i in range(3):
        gap = np.abs(loops[:, (i + 1) % 3] - loops[:, (i + 2) % 3])
        mask |= ((gap == 1) | (gap == sizes - 1)).astype('u1') << i
    require(np.array([i.bit_count() for i in range(8)], np.uint8)[mask].sum() == sides.sum(),
            'Polygon boundary count mismatch')
    stats = dict(vertices=len(xyz), edges=len(mesh.edges), tri=int((sides == 3).sum()),
                 quad=int((sides == 4).sum()), ngon=int((sides > 4).sum()), triangles=len(triangles))
    return stats, [mask[idx] for idx in order]


def extract(raw):
    scene = bpy.context.scene
    graph = bpy.context.evaluated_depsgraph_get()
    totals, masks, evaluated = collections.Counter(), {}, False
    for mi, names, prims in glb_meshes(raw):
        original = original_stats = None
        for name in names:
            obj = scene.objects.get(name)
            require(obj is not None and obj.type == 'MESH', f'No matching mesh object: {name}')
            try:
                stats, bits = match(obj, prims)
            except ValueError as reason:
                if not obj.modifiers:
                    raise ValueError(f'{name}: {reason}') from reason
                try:
                    stats, bits = match(obj.evaluated_get(graph), prims)
                except ValueError as failure:
                    raise ValueError(f'{name} (evaluated): {failure}') from failure
                evaluated = True
            if original is not None:
                require(stats == original_stats and all(np.array_equal(a, b) for a, b in zip(original, bits)),
                        'Instances disagree on original edges')
            else:
                # One mask and one set of counts per stored mesh, even if the
                # scene places it more than once. Validate every instance above.
                original, original_stats = bits, stats
                totals.update(stats)
        for pi, mask in enumerate(original):
            if not (mask == 7).all():
                packed = gzip.compress(mask.tobytes(), compresslevel=5, mtime=0)
                masks[f'{mi}:{pi}'] = base64.b64encode(packed).decode('ascii')
    return dict(totals, masks=masks, evaluated=evaluated)


def main():
    blend, glb, out = (Path(path).resolve() for path in sys.argv[sys.argv.index('--') + 1:])
    require(out.suffix.lower() == '.json' and out not in (blend, glb), 'Expected separate JSON output')
    source_hash = digest(blend)
    raw = glb.read_bytes()
    result = bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False, use_scripts=False)
    require('FINISHED' in result, 'Could not open Blender source')
    record = dict(version=1, sha256=hashlib.sha256(raw).hexdigest(), blend_sha256=source_hash,
                  **extract(raw))
    require(digest(blend) == source_hash and digest(glb) == record['sha256'], 'Inputs changed during read')
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False, mode='w', encoding='utf8') as f:
        tmp = Path(f.name)
        json.dump(record, f, separators=(',', ':'))
    tmp.replace(out)
    print('WIRE_SOURCE_OK', record['sha256'], record['triangles'], len(record['masks']))


if __name__ == '__main__':
    main()
