"""Lock an accepted static GLB, diagnose focal surfaces, verify a texture-only revision.
This is opt-in. It neither rebuilds geometry nor alters an existing structure plan."""
import json,argparse,shutil
from pathlib import Path
from flow import need,read,write,sha,glb
from release_guard import checked

BASELINE='source-models/confirmed-texture.glb'
REQUEST='evidence/texture-lock.json'
REVIEW='evidence/texture-review.json'
EXPORTED='exports/asset.glb'
BLEND='assembly/base.blend'

def active(root):
    return checked(root,REQUEST).exists()

def request(root,source,plan):
    from closeup_texture import geometry
    from detail_budget import evaluate,validate
    root=root.resolve()
    dest=checked(root,BASELINE);lock=checked(root,REQUEST)
    need(not lock.exists() and not dest.exists(),'Existing baseline. For another revision use a new working copy.')
    need(checked(root,BLEND).is_file() and lock.parent.is_dir() and dest.parent.is_dir(),'Choose a project with an approved base.blend')
    glb(source,True)
    validate(plan)
    need(all('view' in d for d in plan['detail_regions']),'Include a physical or camera view for each inspected surface')
    before=geometry(source)
    sampling=evaluate(source,plan)
    need(sampling['asset_sha256']==before['asset_sha256'],'Input changed during evaluation')
    # Store a private, immutable copy in this project. Never operate on a source file in place.
    with source.open('rb') as src,dest.open('xb') as target:shutil.copyfileobj(src,target)
    need(sha(dest)==before['asset_sha256'],'Baseline copy mismatch')
    record=dict(version=1,before=before,base_sha256=sha(checked(root,BLEND)),plan=plan,initial=sampling)
    write(lock,record)
    return sampling['diagnosis']

def preflight(root,stage='finish'):
    need(stage=='finish','Confirmed geometry is locked. Run only the material finish in this project.')
    lock=read(checked(root,REQUEST))
    need(lock.get('version')==1 and sha(checked(root,BASELINE))==lock['before']['asset_sha256']
         and sha(checked(root,BLEND))==lock['base_sha256'],'Stale texture baseline or reviewed assembly')
    need(lock['initial']['asset_sha256']==lock['before']['asset_sha256'],'Mismatched initial sampling')
    return lock

def verify(root):
    from closeup_texture import locked,probe_asset
    from detail_budget import evaluate,failed
    from texture_sampling import source_limits
    start=sha(checked(root,REQUEST))
    lock=preflight(root)
    before=checked(root,BASELINE);asset=checked(root,EXPORTED)
    pair=locked(before,asset)
    need(pair['before']==lock['before'],'Baseline geometry record changed')
    plan=lock['plan'];new=evaluate(asset,plan)
    old_id=pair['before']['asset_sha256'];new_id=pair['after']['asset_sha256']
    need(new['asset_sha256']==new_id and new_id!=old_id,'Expected a new texture export with unchanged geometry')
    faults=failed(plan,new,new_id)
    before_signal=probe_asset(before,plan)
    after_signal=probe_asset(asset,plan)
    need(before_signal['asset_sha256']==old_id and after_signal['asset_sha256']==new_id,'Model changed during texture probes')
    need(sha(checked(root,REQUEST))==start and sha(asset)==new_id,'Texture lock or asset changed')
    result=dict(version=1,lock_sha256=start,model_sha256=new_id,base_sha256=lock['base_sha256'],
        unchanged=pair['unchanged'],geometry=pair,sampling=new,changes=signal_summary(before_signal,after_signal),
        issues=faults,passed=not faults)
    inputs=[checked(root,'evidence/'+k+'.json') for k in ('material-choice','cc0-usage','material-applied')]
    if all(path.is_file() for path in inputs):
        result['sources']=source_limits(plan,*(read(path) for path in inputs))
    write(checked(root,REVIEW),result)
    need(not faults,'Rebake only failing receivers. See '+REVIEW+' '+str(faults))
    return result

def signal_summary(before,after):
    # Directional capacity and content are different tests. Flat materials can be correct.
    out=[]
    need(before['parts'].keys()==after['parts'].keys(),'Focal receivers changed')
    for name,a in before['parts'].items():
        b=after['parts'][name]
        need(len(a)==len(b),'Different receiver primitives')
        for x,y in zip(a,b):
            need(x['slot']==y['slot'] and x['step_mm']==y['step_mm'],'Different surface probes')
            row=dict(part=name,slot=x['slot'],step_mm=x['step_mm'],interior_fraction=x['interior_fraction'],channels={})
            if min(x['interior_fraction'],y['interior_fraction'])<.01:
                row['inspect']='insufficient-interior'
            for c in ['base','normal','rough']:
                if c not in x or c not in y:continue
                old,new=x[c],y[c]
                message='inspect-render'
                if max(old['p90'],new['p90'])<=1.e-6:message='verify-intentional-flatness'
                elif any(a>b for a,b in zip(new['dimensions'],old['dimensions'])) and new['p90']<=1.02*old['p90']:
                    message='check-native-source-and-filtering'
                elif new['p90']>2.5*old['p90']:message='check-for-grain-halos-and-shimmer'
                row['channels'][c]=dict(before=old,after=new,inspect=message)
            out.append(row)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',type=Path,required=True)
    sb=p.add_subparsers(dest='op',required=True)
    a=sb.add_parser('lock')
    a.add_argument('--before',type=Path,required=True);a.add_argument('--plan',type=Path,required=True)
    sb.add_parser('verify')
    cfg=p.parse_args()
    root=cfg.project.resolve()
    if cfg.op=='lock':
        q=request(root,cfg.before,read(cfg.plan))
        print(json.dumps({k:q[k] for k in ('rebake','blocked','display')},ensure_ascii=False))
    else:
        report=verify(root)
        print('Verified geometry and close-up budgets',report['model_sha256'],len(report['changes']))
