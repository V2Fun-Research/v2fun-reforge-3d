"""Ingest a model already supplied to Codex. No website, API, plugin or background listener."""
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from flow import glb, image, need, read, sha, write

HERE = Path(__file__).resolve().parent
MARKER = 'evidence/local-source.json'
ORIGIN = 'codex-import'


def is_local(root):
    if (root / MARKER).is_file():
        return True
    inputs = root / 'evidence/inputs.json'
    return inputs.is_file() and read(inputs).get('provenance') == ORIGIN


def run(cmd):
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')}
    env['PYTHONUTF8'] = '1'
    try:
        result = subprocess.run(list(map(str, cmd)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env=env, encoding='utf-8', errors='replace', check=False)
    except OSError as e:
        raise SystemExit(f'无法启动本机工具 {cmd[0]}，请核对路径。{e}') from e
    need(result.returncode == 0, '本地模型检查失败，未派发任务。\n' + result.stdout[-1800:])
    return result.stdout


def validate(path):
    try:
        info = glb(path, True)
    except (ValueError, KeyError, IndexError, TypeError, AttributeError, struct.error) as e:
        raise SystemExit('GLB 结构损坏，请重新导出完整文件。') from e
    need(info['triangles_unique'] > 0, '输入模型没有三角面。请导出带网格的 GLB。')
    report = json.loads(run(['node', HERE / 'validate_source.cjs', path]))
    return info, report


def checked_picture(path):
    from PIL import Image
    ext = image(path)
    with Image.open(path) as im:
        im.verify()
    with Image.open(path) as im:
        im.load()
    return ext


def selection(a):
    return dict(collection=getattr(a, 'collection', None), objects=getattr(a, 'object', None))


def import_to(stage, a):
    if a.mesh:
        source, art = a.mesh.resolve(), None
    else:
        from model_folder import receive
        source, art = receive((a.inbox or Path.cwd() / 'V2Fun收件夹'))
    art = a.image.resolve() if a.image else art
    need(source.is_file(), '请将模型文件直接交给 Codex，或指定本地目录。')
    ext = source.suffix.lower()
    need(ext in ('.glb', '.blend', '.fbx', '.obj'), '请提供 GLB、FBX、OBJ 或已保存的 Blender 工程。')
    if ext == '.glb':
        need(not (a.collection or a.object), 'GLB 作为完整模型保留。需要选择物件时请用分件工程。')
    digest = sha(source)
    if a.sha256:
        need(a.sha256.lower() == digest, '本地输入模型校验值不符。')
    for directory in ('evidence','source-models','original','references','assembly','exports','delivery'):
        (stage / directory).mkdir()
    reference = stage / 'source-models/mesh.glb'
    if art:
        need(art.is_file(), '指定的原画文件不存在。')
        name = 'art.' + checked_picture(art)
        shutil.copyfile(art, stage / 'original' / name)
        need(sha(art) == sha(stage / 'original' / name), '原画在导入时发生变化。')
    else:
        name = 'art.png'
    if ext == '.glb':
        shutil.copyfile(source, reference)
        stats, validation = validate(reference)
        need(stats['sha256'] == digest, '输入模型在复制时发生变化。')
    converter = {}
    wire_hash = None
    if ext != '.glb' or not art:
        with tempfile.TemporaryDirectory(dir=stage) as tmp:
            out = Path(tmp)
            cmd = [a.blender, '-b', '--factory-startup', '--disable-autoexec', '--python-exit-code', '1',
                   '-P', HERE / 'import_model.py', '--', '--source', reference if ext == '.glb' else source,
                   '--out', out]
            if not art:
                cmd.append('--preview')
            if a.collection:
                cmd.extend(['--collection', a.collection])
            for obj in a.object or []:
                cmd.extend(['--object', obj])
            run(cmd)
            converter = read(out / 'import.json')
            if ext != '.glb':
                (out / 'mesh.glb').replace(reference)
                stats, validation = validate(reference)
            wire = out / 'mesh.wire.json'
            if wire.is_file():
                record = read(wire)
                need(ext == '.blend' and record['sha256'] == stats['sha256'] and
                     record['blend_sha256'] == digest, '源布线与输入模型不对应。')
                wire_hash = sha(wire)
                wire.replace(reference.with_suffix('.wire.json'))
            if not art:
                checked_picture(out / 'preview.png')
                (out / 'preview.png').replace(stage / 'original' / name)
    need(sha(source) == digest and sha(reference) == stats['sha256'], '导入期间模型发生变化，请重新执行。')
    previous = None
    if a.previous:
        prev = stage / 'source-models/previous.glb'
        shutil.copyfile(a.previous, prev)
        previous, _ = validate(prev)
        need(previous['sha256'] == sha(a.previous), '上一版模型在导入期间发生变化。')
    record = dict(version=1, provenance=ORIGIN, source_name=source.name, source_sha256=digest,
                  format=ext[1:], selection=selection(a), mesh_info=stats, validator=validation,
                  wire_sha256=wire_hash, conversion=converter, previous_info=previous,
                  reference_kind='original-art' if art else 'model-preview', independent_art=bool(art),
                  reference_file=name, art_sha256=sha(stage / 'original' / name),
                  v2fun_api_calls=0, v2fun_api_credits=0, website_credits=None)
    write(stage / MARKER, record)
    write(stage / 'references/design.txt', a.notes)


def verify(root, record, bound=None):
    need(record.get('version') == 1 and record.get('provenance') == ORIGIN, '缺少本地模型来源记录。')
    name = record['reference_file']
    kind = record['reference_kind']
    need(name in ('art.png','art.jpg') and kind in ('model-preview','original-art')
         and record['independent_art'] == (kind == 'original-art'), '参考图类型记录有误。')
    need(list((root / 'original').glob('art.*')) == [root / 'original' / name], '参考图数量或名称发生变化。')
    files = {'original/' + name:record['art_sha256'], 'source-models/mesh.glb':record['mesh_info']['sha256']}
    if record.get('previous_info'):
        files['source-models/previous.glb'] = record['previous_info']['sha256']
    if record.get('wire_sha256'):
        files['source-models/mesh.wire.json'] = record['wire_sha256']
    for rel, digest in files.items():
        path = root / rel
        need(path.is_file() and path.resolve().is_relative_to(root) and sha(path) == digest, '导入时的文件已变化或缺失。'+rel)
    if bound is not None:
        need(bound.get('source_record_sha256') == sha(root / MARKER)
             and bound.get('reference_kind') == kind and bound.get('provenance') == ORIGIN
             and bound.get('independent_art') == record['independent_art']
             and bound.get('source_sha256') == record['source_sha256']
             and bound.get('mesh_info') == record['mesh_info'] and bound.get('art_sha256') == record['art_sha256'],
             '当前来源与已登记任务不符。请换新项目，不覆盖旧验收。')


def prepare(root, a, brief_for):
    fresh = not is_local(root)
    if fresh:
        need(not root.exists() or (root.is_dir() and not any(root.iterdir())),
             '请指定独立的空项目目录。原模型和旧项目将保留。')
        root.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=root.parent) as scratch:
            stage = Path(scratch) / 'ready'
            stage.mkdir()
            import_to(stage, a)
            if root.exists():
                need(not any(root.iterdir()), '项目目录已被使用。')
                for folder in sorted(stage.iterdir(), key=lambda p:p.name == 'evidence'):
                    folder.rename(root / folder.name)
            else:
                stage.rename(root)
        a.notes = ''
    need((root / MARKER).is_file(), '本地来源记录缺失，不能转为云端任务。')
    record = read(root / MARKER)
    inputs = root / 'evidence/inputs.json'
    verify(root, record, read(inputs) if inputs.is_file() else None)
    if not fresh:
        need(not getattr(a, 'inbox', None), '已有任务直接使用 handoff 恢复。其他输入请换新项目。')
        if getattr(a, 'mesh', None):
            need(sha(a.mesh) == record['source_sha256'] and selection(a) == record['selection'],
                 '输入模型或分件选择改变，请换新项目。')
        elif any(selection(a).values()):
            raise SystemExit('已有任务不能改选物件，请换新项目。')
        if getattr(a, 'sha256', None):
            need(a.sha256.lower() == record['source_sha256'], '模型校验值不符。')
        if getattr(a, 'image', None):
            need(record['independent_art'] and sha(a.image) == record['art_sha256'], '原画改变，请换新项目。')
        if getattr(a, 'previous', None):
            need(record['previous_info'] and sha(a.previous) == record['previous_info']['sha256'], '上一版模型改变，请换新项目。')
    sources = {k:record[k] for k in ('provenance','reference_kind','independent_art','source_sha256',
                                       'art_sha256','mesh_info','v2fun_api_calls','v2fun_api_credits','website_credits')}
    sources.update(art=str(root / 'original' / record['reference_file']), mesh=str(root / 'source-models/mesh.glb'),
                   source_record_sha256=sha(root / MARKER), conversion_warnings=record['conversion'].get('warnings',[]))
    if record['previous_info']:
        sources.update(previous=str(root / 'source-models/previous.glb'), previous_info=record['previous_info'])
    notes = [(root/'references'/n).read_text(encoding='utf-8-sig').strip()
             for n in ('design.txt','review.txt') if (root/'references'/n).is_file()]
    result = brief_for(sources, notes)
    result.update(status='HANDOFF_READY', reference_kind=record['reference_kind'], v2fun_api_calls=0,
                  v2fun_api_credits=0, warnings=sources['conversion_warnings'], validator=record['validator'])
    return result
