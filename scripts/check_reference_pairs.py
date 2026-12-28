"""Check the local evidence for a dual-reference reconstruction. No API calls."""
import argparse
import calibration_gate
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageOps
from check_repairs import bind, evaluate as check_repairs
from flow import glb, need, read, sha, write

STAGES = ('plan', 'shape', 'final')
FIELDS = ('art', 'cloud', 'shape', 'texture', 'anchor')
VIEWS = ('cloud_view', 'shape_view', 'final_view')


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def text(row, key):
    s = row.get(key)
    need(isinstance(s, str) and s.strip().lower() not in
         ('', '-', '...', '…', 'todo', 'tbd', 'n/a', 'pass', 'ok', '待补', '待定', '通过'),
         f"Record an observation or decision for {row.get('id', '?')} / {key}")
    return s.strip()


def check(project, stage='final', previous=None):
    root = Path(project).resolve()
    level = STAGES.index(stage)

    def inside(name):
        p = Path(name)
        need(not p.anchor and '..' not in p.parts, 'Use project-relative paths')
        f = (root / p).resolve()
        need(f.is_relative_to(root) and f.is_file(), 'Missing project file: ' + str(name))
        return f

    def picture(p):
        with Image.open(p, formats=['JPEG', 'PNG']) as im:
            return ImageOps.exif_transpose(im).convert('RGB')

    data = read(inside('evidence/reference-pairs.json'))
    need(isinstance(data, dict), 'Expected a JSON object')
    arts = list((root / 'original').glob('art.*'))
    need(len(arts) == 1, 'Need a single original/art.png or original/art.jpg')
    art = inside(arts[0].relative_to(root))
    art_hash = sha(art)
    cloud = glb(inside('source-models/mesh.glb'), True)
    need(cloud['triangles_unique'] > 0, 'No cloud triangles')
    need(data.get('cloud_sha256', '').lower() == cloud['sha256'] and
         data.get('art_sha256', '').lower() == art_hash, 'Reference hashes changed')
    bound = {}
    if (root / 'evidence/inputs.json').exists():
        bound = read(inside('evidence/inputs.json'))
        need(bound['art_sha256'] == art_hash and bound['mesh_info']['sha256'] == cloud['sha256'],
             'References differ from the task handoff')
    drawing = picture(art)
    report = dict(stage=stage, art_sha256=art_hash, cloud_sha256=cloud['sha256'],
                  art_size=list(drawing.size), cloud_triangles=cloud['triangles_unique'],
                  regions=[], views={}, locks={}, scope='files, observations, decisions and dependencies only')
    pixels = {hashlib.sha256(drawing.tobytes()).hexdigest(): 'original'}

    def evidence(row, field):
        name = text(row, field)
        if name not in report['views']:
            path = inside(name)
            im = picture(path)
            image_id = hashlib.sha256(im.tobytes()).hexdigest()
            need(pixels.setdefault(image_id, field) == field, 'Reused picture across stages: ' + name)
            report['views'][name] = dict(kind=field, sha256=sha(path), size=list(im.size))
        entry = report['views'][name]
        need(entry['kind'] == field, 'Reused evidence across stages: ' + name)
        return entry['sha256']

    rows = data.get('regions')
    need(isinstance(rows, list) and rows, 'List the visible and requested regions')
    seen = set()
    layers = [dict(art=art_hash, cloud=cloud['sha256'], regions={}), {}, {}]
    from codex_input import is_local, verify, MARKER
    if is_local(root):
        need(bool(bound), 'Local source is missing its handoff record')
        verify(root, read(inside(MARKER)), bound)
        source = {k:bound[k] for k in ('provenance','reference_kind','independent_art','source_record_sha256')}
        report.update(source)
        layers[0].update(source)
        if not bound['independent_art']:
            report['scope'] = 'single source: imported geometry and materials against reconstruction, no original artwork'
    if level >= 1:
        base = inside('assembly/base.blend')
        need(base.stat().st_size>0 and sha(base)==data.get('shape_sha256','').lower(),
             'Bind the approved clay review to the current assembly/base.blend')
        report['shape_sha256'] = sha(base)
    for row in rows:
        need(isinstance(row, dict), 'Each region must be an object')
        key = text(row, 'id')
        need(key not in seen, 'Duplicate region ' + key)
        seen.add(key)
        box = row.get('art_box')
        need(isinstance(box, list) and len(box) == 4 and all(type(x) is int for x in box) and
             0 <= box[0] < box[2] <= drawing.width and 0 <= box[1] < box[3] <= drawing.height,
             'Invalid original pixel box for ' + key)
        crop = hashlib.sha256(drawing.crop(box).tobytes()).hexdigest()
        notes = {k:text(row, k) for k in FIELDS}
        need(notes['art'] != notes['cloud'] and notes['shape'] != notes['texture'],
             'Record each source and each decision separately for ' + key)
        layers[0]['regions'][key] = dict(notes=notes, box=box, crop=crop, view=evidence(row, VIEWS[0]),
                                              calibration=calibration_gate.control(row,drawing,text))
        if level >= 1:
            need(row.get('approved') is True, 'Review the clay model before texturing ' + key)
            layers[1][key] = [text(row, 'shape_check'), evidence(row, VIEWS[1])]
        if level == 2:
            layers[2][key] = [text(row, 'final_check'), evidence(row, VIEWS[2])]
        report['regions'].append(dict(id=key, art_box=box, crop_rgb_sha256=crop,
                                      views=[row[v] for v in VIEWS[:level+1]]))
    if level == 2:
        asset = glb(inside('exports/asset.glb'), True)
        need(asset['sha256'] != cloud['sha256'] and asset['triangles_unique'] and asset['materials'],
             'Expected a separately rebuilt asset with materials')
        need(asset['sha256'] == data.get('asset_sha256', '').lower(), 'Final GLB changed since review')
        report['asset_sha256'] = asset['sha256']
    inside('evidence/repairs.json')
    try:
        report['repairs'] = check_repairs(root, stage)
    except (OSError, KeyError, TypeError, AttributeError, OverflowError, ValueError) as exc:
        raise SystemExit(f'Repair review failed. {exc}') from exc
    import sculpt_gate
    sculpt_gate.bind(root,rows,level,report,layers)
    calibration_gate.compare(root,rows,inside,art,level,report,layers)
    import structure_gate
    structure_gate.bind(root,seen,level,inside,picture,pixels,report,layers)
    report['controls']={k:v['calibration'] for k,v in layers[0]['regions'].items()}
    for i, phase in enumerate(STAGES[:level+1]):
        # The nested locks already include the current reference, clay and export hashes.
        report['locks'][phase] = digest([report['locks'], layers[i], report['repairs']['locks'][phase]])
    report['baseline'] = dict(report['repairs']['baseline'])
    if 'sculpt' in layers[0]:
        report['baseline'].update({'sculpt/'+key:digest(s) for key,s in layers[0]['sculpt']['regions'].items()})
        if 'forms_sha256' in layers[0]['sculpt']:
            forms=read(root/'evidence/sculpt-forms.json')
            report['baseline'].update({'forms/'+v['id']:digest(v) for v in forms['views']})
            report['baseline']['forms-registration']=digest([forms['cloud'],forms['candidate'],forms.get('materials')])
        if 'plan_sha256' in layers[0]['sculpt']:
            report['baseline'].update({'section/'+s['id']:digest(s) for s in read(root/'evidence/sculpt-plan.json')['sections']})
    if 'structure' in layers[0]:
        report['baseline']['structure']=digest(layers[0]['structure'])
    report['baseline'].update({'region/'+key:digest(value) for key,value in layers[0]['regions'].items()})
    try:
        report['baseline'].update({'plan/'+k:v for k,v in layers[0].items() if k in ('profiles','probes','marks','wear')})
        return bind(report, previous)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('project', type=Path)
    p.add_argument('--stage', choices=STAGES, default='final')
    p.add_argument('--previous', type=Path, help='Required for shape and final. On plan, append to an existing plan')
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    if a.out:
        protected = [(a.project / 'evidence' / f).resolve() for f in ('reference-pairs.json', 'repairs.json', 'inputs.json')]
        if a.previous:
            protected.append(a.previous.resolve())
        need(a.out.suffix.lower() == '.json' and a.out.resolve() not in protected, 'Use a separate report.json')
    try:
        prior = a.previous or (a.out if a.stage == 'plan' and a.out and a.out.is_file() else None)
        result = check(a.project, a.stage, prior)
    except (OSError, ValueError, AttributeError, IndexError, KeyError, TypeError) as exc:
        p.error(str(exc))
    if a.out:
        write(a.out, result)
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
