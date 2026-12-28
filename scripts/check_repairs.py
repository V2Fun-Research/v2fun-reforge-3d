"""Track local repairs against measured targets. Geometry precedes paint."""
import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path

from PIL import Image, ImageOps

STAGES = ('plan', 'shape', 'final')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def words(value, label):
    require(isinstance(value, str) and value.strip().casefold() not in
            ('', '-', '...', '…', 'ok', 'pass', 'todo', 'tbd', '待补', '通过', '待定', '无', 'n/a'),
            f'Write a concrete {label}')
    return value.strip()


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def sha(path):
    require(path.stat().st_size, f'Empty file {path.name}')
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def bind(report, previous):
    """Continue a checked chain, or append new findings without dropping older ones."""
    stage = report['stage']
    level = STAGES.index(stage)
    require(not level or previous is not None, f'{stage} requires --previous {STAGES[level-1]} report')
    if previous is not None:
        prior = json.loads(Path(previous).read_text(encoding='utf-8-sig'))
        require(isinstance(prior, dict) and isinstance(prior.get('baseline'), dict),
                '旧报告缺少基线。请归档旧报告，保留原始证据，依次重做 plan、shape、final，无需重调云端。')
        require(('repairs' in prior) == ('repairs' in report) and prior.get('passed') is True
                and prior.get('stage') == STAGES[max(0, level-1)], 'Wrong predecessor report')
        if not level:
            require(all(prior.get(k) == report[k] for k in ('art_sha256', 'cloud_sha256')),
                    'Changed sources. Start a fresh review with the new references')
            for key, value in prior['baseline'].items():
                require(report['baseline'].get(key) == value, 'Changed or removed existing plan item: ' + key)
        else:
            require(level < 2 or (prior.get('previous_checked') is True
                                   and prior.get('previous_lock') == report['locks']['plan']),
                    'Shape has no plan check or the plan is stale. Recheck shape with --previous plan first')
            phase = STAGES[level-1]
            require(prior.get('locks', {}).get(phase) == report['locks'][phase],
                    'Predecessor stale. Append new findings to plan and repeat affected reviews')
        report['previous_lock'] = prior['locks'][prior['stage']]
    report.update(passed=True, previous_checked=previous is not None)
    if 'repairs' in report:
        report['repairs'].update(passed=True, previous_checked=previous is not None)
    return report


def check(project, stage='final', previous=None):
    return bind(evaluate(project, stage), previous)


def evaluate(project, stage):
    root = Path(project).resolve()
    level = STAGES.index(stage)

    def local(name):
        p = Path(name)
        f = (root / p).resolve()
        require(not p.anchor and '..' not in p.parts and f.is_relative_to(root) and f.is_file(),
                f'Expected a project file: {name}')
        return f

    def read(name):
        data = json.loads(local('evidence/' + name).read_text(encoding='utf-8-sig'))
        require(isinstance(data, dict), 'Expected JSON object in ' + name)
        return data

    pairs, log = read('reference-pairs.json'), read('repairs.json')
    rows = pairs.get('regions')
    require(isinstance(rows, list) and rows, 'No dual-reference regions')
    regions = [words(r.get('id'), 'region id') for r in rows]
    checks, issues = log.get('checks'), log.get('issues')
    require(isinstance(checks, dict) and len(regions) == len(checks) and set(regions) == set(checks),
            'Inspect and name each dual-reference region once')
    for k, obs in checks.items():
        words(obs, 'regional observation for ' + k)
    require(isinstance(issues, list), 'List issues, or [] after an actual clear review')
    arts = list((root / 'original').glob('art.*'))
    require(len(arts) == 1, 'Expected one original/art.*')
    sources = [('art_sha256', arts[0].relative_to(root)), ('cloud_sha256', 'source-models/mesh.glb'),
               ('shape_sha256', 'assembly/base.blend'), ('asset_sha256', 'exports/asset.glb')]
    report = dict(stage=stage, issues=[], checks=checks, locks={},
                  scope='Evidence, file identity and recorded measurements. Inspect visual accuracy separately.')
    for key, name in sources[:2 + level]:
        actual = sha(local(name))
        require(actual == pairs.get(key, '').lower(), 'Stale reference-pairs.json ' + key)
        if key in ('art_sha256', 'cloud_sha256'):
            require(actual == log.get(key, '').lower(), 'Stale repairs.json ' + key)
        report[key] = actual

    pictures, roles = {}, {}

    def pixels(name):
        if name not in pictures:
            with Image.open(local(name), formats=['JPEG', 'PNG']) as im:
                image = ImageOps.exif_transpose(im).convert('RGBA')
                require(image.getchannel('A').getbbox() is not None, f'Invisible evidence: {name}')
                image = Image.alpha_composite(Image.new('RGBA', image.size, '#888888'), image).convert('RGB')
                pictures[name] = hashlib.sha256(image.tobytes()).hexdigest()
                require(any(a < b for a, b in image.getextrema()), f'empty view: {name}')
        return pictures[name]

    forbidden = {pixels(sources[0][1])}
    for row in rows:
        forbidden.add(pixels(words(row.get('cloud_view'), 'cloud view')))
    for row in rows:
        for phase in STAGES[1:level+1]:
            view = pixels(words(row.get(phase + '_view'), phase + ' view'))
            require(view not in forbidden and roles.setdefault(view, phase) == phase, 'Reused shape or export view')
    plan = {'checks': checks, 'art': report['art_sha256'], 'cloud': report['cloud_sha256'], 'issues': {}}
    layers = [plan, {}, {}]
    for item in issues:
        key = words(item.get('id'), 'issue id')
        region, kind = item.get('region'), item.get('kind')
        require(key not in plan['issues'] and region in checks, f'{key}: duplicate or unknown region')
        require(kind in ('geometry', 'material'), f'{key}: expected geometry or material')
        for field in ('basis', 'cause', 'metric'):
            words(item.get(field), key + ' ' + field)
        target, rounds = item.get('target'), item.get('rounds', [])
        require(isinstance(target, list) and len(target) == 2 and all(map(number, target))
                and target[0] <= target[1], f'{key}: enter finite ordered target limits')
        require(isinstance(rounds, list), f'{key}: expected rounds array')
        used = forbidden.copy()

        def sample(row, label):
            require(isinstance(row, dict) and number(row.get('value')), f'{key}: missing {label} measurement')
            view = words(row.get('view'), key + ' ' + label + ' image')
            fingerprint = pixels(view)
            require(fingerprint not in used, f'{key}: repeated image at {label}')
            role = 'before' if label == 'before' else 'final' if label == 'export' or kind == 'material' else 'shape'
            require(roles.setdefault(fingerprint, role) == role, f'{key}: reused picture across stages')
            used.add(fingerprint)
            value = row['value']
            error = max(0, target[0] - value, value - target[1])
            return dict(view=view, pixels_sha256=fingerprint, value=value, error=error)

        baseline = sample(item.get('before'), 'before')
        require(baseline['error'] > 0, f'{key}: baseline already meets target, select a discriminating metric')
        plan['issues'][key] = [region, kind, item['basis'], item['cause'], item['metric'], target, baseline]
        milestone = 1 if kind == 'geometry' else 2
        summary = dict(id=key, region=region, kind=kind, metric=item['metric'], target=target,
                       before=baseline, state='pending', rounds=[])
        report['issues'].append(summary)
        if level < milestone:
            continue
        best = baseline['error']
        for index, row in enumerate(rounds, 1):
            point = sample(row, 'round ' + str(index))
            point['action'] = words(row.get('action'), key + ' corrective action')
            source = row.get('sha256', '').lower()
            require(re.fullmatch(r'[a-f0-9]{64}', source), f'{key}: record the measured model hash')
            point['sha256'] = source
            if 'rejected' in row:
                point['rejected'] = words(row['rejected'], key + ' reason for discarding this round')
            else:
                require(point['error'] <= best, f'{key}: regression in round {index}, reject and repair again')
                best = point['error']
            summary['rounds'].append(point)
        require(rounds and 'rejected' not in rounds[-1] and best == 0,
                f'{key}: unresolved. Correct locally and append a new measured round')
        model = report[sources[milestone + 1][0]]
        require(summary['rounds'][-1]['sha256'] == model, f'{key}: remeasure the current source model')
        layers[milestone][key] = summary['rounds']
        if level == 2 and kind == 'geometry':
            export = item.get('export')
            result = sample(export, 'export')
            require(result['error'] == 0 and export.get('sha256', '').lower() == report['asset_sha256'],
                    f'{key}: export changed or out of range, return to geometry')
            layers[2][key] = summary['export'] = result
        summary['state'] = 'verified'
    for i in range(level + 1):
        report['locks'][STAGES[i]] = digest([report['locks'], layers[i], report[sources[i + 1][0]]])
    report['baseline'] = {kind+'/'+key: digest(value) for kind in ('checks', 'issues')
                          for key, value in plan[kind].items()}
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('project', type=Path)
    p.add_argument('--stage', choices=STAGES, default='final')
    p.add_argument('--previous', type=Path)
    p.add_argument('--out', type=Path)
    a = p.parse_args()
    try:
        prior = a.previous or (a.out if a.stage == 'plan' and a.out and a.out.is_file() else None)
        result = check(a.project, a.stage, prior)
        text = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
        if not a.out:
            print(text)
            return
        forbidden = [(a.project / 'evidence' / n).resolve() for n in
                     ('repairs.json', 'reference-pairs.json', 'inputs.json')]
        if a.previous:
            forbidden.append(a.previous.resolve())
        require(a.out.suffix.lower() == '.json' and a.out.resolve() not in forbidden,
                'Choose a separate JSON report')
        tmp = a.out.with_name(a.out.name + f'.{os.getpid()}.tmp')
        tmp.write_text(text, encoding='utf-8')
        tmp.replace(a.out)
    except (OSError, KeyError, TypeError, AttributeError, OverflowError, ValueError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
