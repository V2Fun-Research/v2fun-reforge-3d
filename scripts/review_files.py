"""Protect review sources and preserve stage-specific evidence."""
from pathlib import Path
import flow


def before_after(root,scripts,run):
    info=flow.read(root/'evidence/inputs.json')
    # A retained comparison registered at ingest may predate an approved mesh by many revisions.
    import texture_revision as locked
    if locked.active(root):
        before=locked.preflight(root)['before']
        info=dict(info,previous=str(root/locked.BASELINE),previous_info={'sha256':before['asset_sha256']})
    flow.need(info.get('previous') and info.get('previous_info'), 'Register the previous asset with flow.py --previous first')
    prev=Path(info['previous'])
    asset=root/'exports/asset.glb'
    out=root/'exports/BeforeAfter.html'
    flow.need(not out.is_symlink() and out.resolve().is_relative_to(root.resolve()), 'Unsafe comparison destination')
    before=flow.glb(prev,True)['sha256']
    after=flow.sha(asset)
    flow.need(before==info['previous_info']['sha256'] and before not in (after,info['mesh_info']['sha256']),
              'Previous GLB changed or matches current/cloud')
    run('node',scripts/'turntable.cjs',prev,asset,out)
    flow.need(out.stat().st_size>0 and before==flow.sha(prev) and after==flow.sha(asset), 'Comparison sources changed during build')


def assembly_records(root,meta):
    if 'assembly_fine' not in meta:
        return []
    out=[]
    for stage in ('secondary','fine'):
        token=meta['assembly_fine'] if stage=='fine' else flow.read(root/'evidence/forms-secondary/review.json')['links']['assembly']
        for name,tag in [('', 'report_sha256'),('-review','review_sha256')]:
            if tag in token:
                rel='evidence/assembly-'+stage+name+'.json'
                flow.need(flow.sha(root/rel)==token[tag], 'Assembly report changed after review')
                out.append(rel)
    return out


def destination(target,item):
    path=Path(item)
    # Each form phase has its own forms.json, depth.npz, review.json and images.
    parent=target/path.parent.name if path.parent.name.startswith('forms-') else target
    dst=parent/path.name
    flow.need(not dst.is_symlink() and not parent.is_symlink() and dst.resolve().is_relative_to(target.resolve()),
              'Unsafe delivery destination')
    parent.mkdir(parents=True,exist_ok=True)
    return dst
