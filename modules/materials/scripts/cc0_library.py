"""Offline ambientCG index, verification and project receipts. Python 3.10+, no network."""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import tempfile

ROOT = Path(__file__).resolve().parents[1] / 'assets' / 'cc0'
TEXT = 'CC0-1.0.txt'
LICENSE_HASH = 'a2010f343487d3f7618affe54f789f5487602331c0a8d03f49e9a7c547cf0499'
PROOF = 'https://docs.ambientcg.com/license/'
TERMS = 'https://creativecommons.org/publicdomain/zero/1.0/'
FIELDS = {'Color','NormalGL','Roughness','Metalness','AmbientOcclusion','Displacement','Opacity'}
CORE = {'Color','NormalGL','Roughness'}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as src:
        for block in iter(lambda:src.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def validsha(value):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value)


def verify_csv(items):
    """Fail if the separately readable license ledger and the machine catalog disagree."""
    expected = {}
    for item in items.values():
        for ch,c in item['channels'].items():
            row = [item['id'],item['category'],item['kind'],'ambientCG','CC0-1.0',item['asset'],PROOF,TERMS,
                   item['url'],item['archive_sha256'],ch,*c['pixels'],c['path'],c['size'],c['sha256']]
            expected[c['path']] = list(map(str,row))
    with (ROOT/'licenses.csv').open('r',encoding='utf-8-sig',newline='') as f:
        data = csv.reader(f)
        require(len(next(data,[]))==16, 'Missing license ledger header')
        for r in data:
            require(len(r)==16 and expected.pop(r[13],None)==r,'Incorrect or duplicate license record')
    require(not expected,'Missing channel in license ledger')


def inventory():
    """Parse the shared offline browser index as data. Do not execute JavaScript."""
    f = ROOT / 'catalog.js'
    require(sha(ROOT/TEXT) == LICENSE_HASH, 'CC0 legal text missing or changed')
    require(sha(f) == (ROOT/'catalog.sha256').read_text('ascii').strip(), 'Catalog has changed')
    text = f.read_text(encoding='utf8').strip()
    prefix = 'window.CC0_LIBRARY='
    require(text.startswith(prefix) and text.endswith(';'), 'Unknown catalog format')
    doc = json.loads(text[len(prefix):-1])
    require(doc['version']==1 and doc['license']=='CC0-1.0' and doc['items'], 'Empty or unlicensed inventory')
    require(doc.get('publisher')=='ambientCG' and doc.get('source_license')==PROOF and doc.get('legal')==TERMS,
            'Missing or unsupported licensing authority')
    result = {}
    archives = set()
    for item in doc['items']:
        ident = item['id']
        require(re.fullmatch('[A-Za-z]+[0-9]+[A-Za-z0-9]*',ident) and ident not in result, 'Invalid or duplicate ID')
        require(item['license']=='CC0-1.0' and item['license_url']==PROOF, 'Missing permission for '+ident)
        require(item['asset']=='https://ambientcg.com/a/'+ident and
                item['url']=='https://ambientcg.com/get?file='+ident+'_1K-JPG.zip', 'Unexpected source '+ident)
        key = item['archive_sha256']
        require(validsha(key) and key not in archives and item['archive_size']>0, 'Invalid or duplicate archive '+ident)
        archives.add(key)
        ch = item['channels']
        require(ch and set(ch)<=FIELDS and item['kind'] in ('pbr','effect'), 'Invalid channels '+ident)
        require(item['kind']!='pbr' or (CORE<=set(ch) and len({tuple(x['pixels']) for x in ch.values()})==1),
                'Incomplete PBR set '+ident)
        for name,entry in ch.items():
            expected = 'maps/'+ident+'/'+ident+'_1K-JPG_'+name+'.jpg'
            require(entry['path']==expected and entry['filename']==Path(expected).name and
                    validsha(entry['sha256']) and entry['size']>0, 'Invalid channel '+expected)
        result[ident] = item
    verify_csv(result)
    return result


def verify_item(item):
    for ch,info in item['channels'].items():
        p = ROOT / info['path']
        require(p.is_file() and not p.is_symlink() and p.resolve()==p and
                p.stat().st_size==info['size'] and sha(p)==info['sha256'], 'File missing or changed: '+info['path'])
    return item


def lookup(ident,kind=None):
    items = inventory()
    require(ident in items,'No approved asset with ID '+ident)
    item = items[ident]
    require(kind is None or item['kind']==kind,'Cannot use this asset as '+str(kind))
    return verify_item(item)


def audit():
    items = inventory()
    paths = {entry['path'] for x in items.values() for entry in x['channels'].values()}
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT/'maps').rglob('*') if p.is_file()}
    require(paths==actual,'Files missing or not registered: '+str(sorted(paths^actual)[:4]))
    for p in ROOT.parent.rglob('*'):
        if not p.is_file():
            continue
        if p.suffix.lower() in {'.js','.in','.html','.json','.css'}:
            require(p.name!='previews.json' and not re.search(rb'data:(?:image|model)/[^,]{1,70};base64,',p.read_bytes(),re.I),
                    'Embedded image or demo asset requires a separate license review: '+p.name)
        if p.suffix.lower() in {'.png','.jpg','.jpeg','.webp','.tif','.tiff','.bmp','.tga','.exr','.hdr','.svg','.ktx2','.glb','.blend','.psd','.dds','.avif','.gif','.zip'}:
            require(p.is_relative_to(ROOT) and p.relative_to(ROOT).as_posix() in paths, 'Unlisted image or asset: '+str(p))
    for x in items.values():
        verify_item(x)
    full = sum(x['kind']=='pbr' for x in items.values())
    return dict(license='CC0-1.0',pbr=full,effects=len(items)-full,files=len(paths),
                bytes=sum(x['size'] for item in items.values() for x in item['channels'].values()))


def record(project, ids):
    """Only include recorded source information. Never copy local paths or arbitrary text."""
    project = Path(project).resolve()
    directory = project/'evidence'
    require(directory.is_dir() and directory.resolve()==directory, 'Expected a local project/evidence directory')
    target = directory/'cc0-usage.json'
    require(not target.is_symlink(), 'Unexpected receipt link')
    items = inventory()
    keep = set(ids)
    if target.exists():
        keep.update(validate_receipt(target))
    require(keep and keep<=items.keys(), 'Unregistered source requested')
    data = dict(license='CC0-1.0',legal=TERMS,source_license=PROOF,
                assets=[verify_item(items[x]) for x in sorted(keep)])
    with tempfile.NamedTemporaryFile('w',dir=directory,encoding='utf8',delete=False) as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write('\n')
    Path(f.name).replace(target)
    return target


def validate_receipt(path):
    require(path.resolve()==path and path.is_file(), 'Expected an in-project receipt')
    report = json.loads(path.read_text('utf8'))
    items = inventory()
    expected = dict(license='CC0-1.0',legal=TERMS,source_license=PROOF,assets=report['assets'])
    require(expected==report and isinstance(report['assets'],list) and report['assets'], 'Invalid CC0 receipt')
    keep = []
    for entry in report['assets']:
        ident = entry['id']
        require(ident not in keep and entry==items.get(ident),'Unknown or changed receipt item '+ident)
        verify_item(entry)
        keep.append(ident)
    return keep


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cmds = parser.add_subparsers(dest='op',required=True)
    q = cmds.add_parser('list')
    q.add_argument('query',nargs='?',default='')
    q.add_argument('--kind',choices=['pbr','effect'])
    cmds.add_parser('verify')
    cmds.add_parser('show').add_argument('id')
    q = cmds.add_parser('copy')
    q.add_argument('id')
    q.add_argument('destination',type=Path)
    q = cmds.add_parser('record')
    q.add_argument('project',type=Path)
    q.add_argument('ids',nargs='+')
    q = cmds.add_parser('check-receipt')
    q.add_argument('project',type=Path)
    a = parser.parse_args()
    if a.op=='list':
        for row in inventory().values():
            words = (row['id']+' '+row['category']+' '+row['group']).casefold()
            if a.query.casefold() in words and (not a.kind or row['kind']==a.kind):
                # A catalog entry alone does not guarantee a readable texture set.
                try:
                    verify_item(row)
                except (ValueError, OSError) as err:
                    import sys
                    print('Skipped '+row['id']+' | '+str(err), file=sys.stderr)
                    continue
                print(row['id'],row['category'],row['kind'],','.join(row['channels']),row['asset'],sep='\t')
        return
    if a.op=='verify':
        data = audit()
    elif a.op=='record':
        data = str(record(a.project,a.ids))
    elif a.op=='check-receipt':
        data = validate_receipt(a.project.resolve()/'evidence/cc0-usage.json')
    else:
        data = lookup(a.id)
        if a.op=='copy':
            folder = a.destination.resolve()
            require(not folder.is_relative_to(ROOT.parents[3]), 'Choose an output outside the skill')
            folder.mkdir(parents=True,exist_ok=False)
            for entry in data['channels'].values():
                p = ROOT/entry['path']
                dst = folder/p.name
                shutil.copyfile(p,dst)
                require(sha(dst)==entry['sha256'], 'Copy verification failed')
                entry['library_path']=entry['path']
                entry['path']=dst.name
            shutil.copyfile(ROOT/TEXT,folder/TEXT)
            (folder/'source.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(data,ensure_ascii=False,indent=2))


if __name__=='__main__':
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(str(e))
