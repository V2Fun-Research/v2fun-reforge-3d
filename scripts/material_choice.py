"""Read-only, per-region decisions and CC0 application evidence for reference_pairs."""
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path
import struct

from PIL import Image, ImageChops
from flow import need, sha

LIBRARY = Path(__file__).resolve().parents[1] / 'modules/materials/scripts/cc0_library.py'


def library():
    spec = importlib.util.spec_from_file_location('_local_cc0_library', LIBRARY)
    lib = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lib)
    return lib


def local(root, name):
    p = Path(name)
    need(not p.anchor and '..' not in p.parts, 'Use a project-relative path')
    file = root/p
    need(file.resolve() == file and file.is_file(), 'Missing or linked project file: '+str(name))
    return file


def pairs(rows):
    obj = dict(rows)
    need(len(obj) == len(rows), 'Duplicate material field or region ID')
    return obj


def document(root, name):
    data = json.loads(local(root, name).read_text('utf-8-sig'), object_pairs_hook=pairs)
    need(isinstance(data, dict), 'Expected a JSON object: '+name)
    return data


def number(v):
    return type(v) in (int, float) and math.isfinite(v)


def note(row, field, key):
    v = row.get(field)
    need(isinstance(v, str) and v.strip().casefold() not in {
        '', '-', '...', '…', 'todo', 'tbd', 'n/a', 'pass', 'ok', '待补', '待定', '通过'
    }, f'{key}: record material {field}')
    return v.strip()


def bound_images(path):
    """Yield only embedded textures reachable via an active scene primitive."""
    data = path.read_bytes()
    magic, version, size, n, kind = struct.unpack_from('<4sIII4s', data)
    need((magic, version, size, kind) == (b'glTF', 2, len(data), b'JSON'), 'Expected exported binary glTF 2')
    model = json.loads(data[20:20+n])
    length, kind = struct.unpack_from('<I4s', data, 20+n)
    binary = memoryview(data)[28+n:28+n+length]
    need(kind == b'BIN\0' and len(binary)==length, 'Missing GLB binary data')
    def entry(group, index):
        need(type(index) is int and 0 <= index < len(model[group]), 'Invalid GLB '+group+' index')
        return model[group][index]
    stack = list(entry('scenes', model.get('scene', 0))['nodes'])
    visited, used = set(), set()
    while stack:
        i = stack.pop()
        if i in visited:
            continue
        visited.add(i)
        node = entry('nodes', i)
        stack.extend(node.get('children', []))
        if 'mesh' in node:
            for prim in entry('meshes', node['mesh'])['primitives']:
                if 'material' in prim and 'POSITION' in prim['attributes']:
                    used.add(prim['material'])
    for slot in sorted(used):
        mat = entry('materials', slot)
        pbr = mat.get('pbrMetallicRoughness', {})
        for ch, tex in [('Color',pbr.get('baseColorTexture')),('Roughness',pbr.get('metallicRoughnessTexture')),
                        ('NormalGL',mat.get('normalTexture'))]:
            if not tex or (ch=='NormalGL' and not tex.get('scale', 1)) or (ch=='Roughness' and not pbr.get('roughnessFactor', 1)):
                continue
            image = entry('images', entry('textures',tex['index'])['source'])
            view = entry('bufferViews', image['bufferView'])
            offset, length = view.get('byteOffset', 0), view['byteLength']
            need(view['buffer']==0 and 0 <= offset < offset+length <= len(binary), 'Invalid embedded image')
            yield slot, ch, binary[offset:offset+length]


def pixels(raw):
    with Image.open(raw, formats=['PNG','JPEG','WEBP']) as img:
        return img.convert('RGB')


def channel(im, ch):
    # Ignore unrelated packed channels, including metalness, occlusion and alpha.
    return im.getchannel('G') if ch=='Roughness' else im


def verify_custom(root, key, row, rec, images, sources):
    need(rec['id']==row['choice'] and rec['period_mm']==row['period_mm'], key+': bake source or scale changed')
    slot, ch = rec['slot'], rec['channel']
    need(type(slot) is int and (slot,ch) in images, key+': missing active GLB material channel')
    data = images[slot,ch]
    need(hashlib.sha256(data).hexdigest()==rec['embedded_sha256'], key+': final embedded image changed')
    mode = rec.get('mode','baked')
    if mode == 'direct':
        need(rec['embedded_sha256']==sources[rec['id']][ch],key+': direct image differs from approved source')
        return
    need(mode=='baked',key+': expected direct or baked mode')
    before = local(root, rec['without_layer'])
    need(sha(before)==rec['without_sha256'], key+': control changed')
    control = pixels(before)
    result = pixels(io.BytesIO(data))
    box = rec['box']
    need(result.size == control.size and isinstance(box,list) and len(box)==4 and all(type(x) is int for x in box)
         and 0<=box[0]<box[2]<=result.width and 0<=box[1]<box[3]<=result.height, key+': use matching maps and an atlas box')
    a, b = (channel(im.crop(box),ch) for im in (control,result))
    need(ImageChops.difference(a,b).getbbox() is not None, key+': layer has no pixel effect in the marked area')


def verify_fit(root, key, row, evidence, images):
    cc = evidence['cc0']
    need(cc['id']==row['choice'] and cc['period_mm']==row['period_mm'],key+': fit_surface source or scale changed')
    c,r = evidence['base_variation']
    candidates = [('Color','file','sha256',c,'average_rgb_change'), ('Roughness','orm','orm_sha256',r,'roughness_changed'),
                  ('NormalGL','normal','normal_sha256',evidence['base_normal_gain'],'normal_changed')]
    for ch, field, digest, gain, change in candidates:
        if not (number(gain) and gain and number(evidence[change]) and evidence[change]>0):
            continue
        file = local(root,'Color/'+evidence[field])
        need(sha(file)==evidence[digest],key+': fit_surface output changed')
        for (_,kind), data in images.items():
            if ch==kind and hashlib.sha256(data).hexdigest()==evidence[digest]:
                return
    need(False,key+': no active changed fit_surface output embedded. For repacked maps record material-applied.json')


def verify_final(root, rows, wanted, lib, sources):
    receipt = 'evidence/cc0-usage.json'
    recorded = set()
    if (root/receipt).exists() or (root/receipt).is_symlink():
        recorded = set((lib or library()).validate_receipt(local(root,receipt)))
    # Keep the base-image application lock unchanged. Derived exemplars are
    # additional sources only after the independent asset, plan, active slots,
    # algorithms and library checks succeed. Never accept an unbound ID.
    expected = {rows[k]['choice'] for k in wanted}
    companions = ('evidence/relief-plan.json','evidence/relief-result.json')
    if any((root/p).exists() or (root/p).is_symlink() for p in companions):
        import relief_gate
        locks = relief_gate.verify(root, strict=True)
        plan = document(root,companions[0])
        need(sha(local(root,companions[0]))==locks[companions[0]],'Material donor plan changed during verification')
        expected |= {v['source'] for v in plan['slots'].values()}
    need(recorded == expected, 'CC0 receipt must exactly match approved sources')
    fit, custom = {}, {}
    if (root/'Color/basecolor.json').exists():
        fit = {k:v for k,v in document(root,'Color/basecolor.json').items() if isinstance(v,dict) and v.get('cc0')}
        for key, row in fit.items():
            need(key in wanted and row['cc0']['id']==rows[key]['choice'] and
                 row['cc0']['period_mm']==rows[key]['period_mm'], 'Undeclared or conflicting fit_surface CC0 region: '+key)
    if (root/'evidence/material-applied.json').exists():
        custom = document(root,'evidence/material-applied.json')['regions']
        need(isinstance(custom,dict), 'Expected material-applied regions')
    need(set(fit)|set(custom)==wanted, 'Provide material application evidence for exactly the approved CC0 regions')
    if wanted:
        images = {(slot,ch):data for slot,ch,data in bound_images(local(root,'exports/asset.glb'))}
        for k in wanted:
            if k in custom:
                verify_custom(root,k,rows[k],custom[k],images,sources)
            else:
                verify_fit(root,k,rows[k],fit[k],images)


def check(root, region_ids, final=False):
    """Return the same JSON-compatible decision lock at shape and final stages. Never write files."""
    root = Path(root).resolve()
    try:
        rows = document(root,'evidence/material-choice.json').get('regions')
        need(isinstance(rows,dict) and rows and set(rows)==set(region_ids), 'Material choices must cover all reference region IDs exactly')
        wanted, sources, lib = set(), {}, None
        for key,row in rows.items():
            need(isinstance(row,dict) and row.get('kind') in ('procedural','cc0'), key+': choose procedural or cc0')
            fields = [note(row,f,key) for f in ('choice','feature','alternative','reason','direction','protect')]
            need(len(set(fields[:4]))==4,key+': distinguish feature, rejected alternative, choice and reason')
            rgb = row.get('median_srgb')
            need(isinstance(rgb,list) and len(rgb)==3 and all(number(x) and 0<=x<=255 for x in rgb),key+': median_srgb needs 3 values in 0..255')
            size = row.get('period_mm')
            need(number(size) and size>0,key+': use positive material coverage in mm')
            if row['kind']=='cc0':
                wanted.add(key)
                ident = row['choice']
                if ident not in sources:
                    lib = lib or library()
                    item = lib.lookup(ident, kind='pbr')
                    sources[ident] = {k:v['sha256'] for k,v in item['channels'].items()}
        applications=dict(rows)
        for key,row in rows.items():
            extra=row.get('overlays',[])
            need(isinstance(extra,list),key+': overlays must be a list')
            for i,layer in enumerate(extra):
                alias=key+'#'+str(i+1)
                need(alias not in applications and isinstance(layer,dict),alias+': conflicting layer ID')
                for field in ('choice','feature','direction','protect','reason'):
                    note(layer,field,alias)
                need(number(layer['period_mm']) and layer['period_mm']>0,alias+': overlay scale')
                ident=layer['choice']
                lib=lib or library()
                item=lib.lookup(ident)
                sources[ident]={k:v['sha256'] for k,v in item['channels'].items()}
                applications[alias]=layer
                wanted.add(alias)
        if final:
            verify_final(root,applications,wanted,lib,sources)
        return dict(regions=rows,cc0_ids=sorted(sources),sources=sources)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError, struct.error) as exc:
        raise SystemExit('Material choice or application evidence: '+str(exc)) from exc

