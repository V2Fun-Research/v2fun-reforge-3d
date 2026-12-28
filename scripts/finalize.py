"""Local verification and an allowlisted delivery. No remote access or credential requirements."""
import argparse,os,sys,shutil,subprocess,json,hashlib
from pathlib import Path
import flow
from repair_tangents import repair
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--project',type=Path,required=True)
p.add_argument('--astra',type=Path,help='Register the matching original Astra GLB for ordered whole-loop reduction')
p.add_argument('--blender',default='blender')
p.add_argument('--material-skill',type=Path,default=Path(__file__).resolve().parents[1]/'modules/materials')
p.add_argument('--title',default='模型审阅')
p.add_argument('--compact',action='store_true')
p.add_argument('--fix-zero-tangents',action='store_true')
p.add_argument('--skip-viewer',action='store_true')
p.add_argument('--batch-wire',action='store_true',help='Extract bound Blender wire data even without a standalone viewer')
p.add_argument('--before-after',action='store_true',help='Also compare the registered previous GLB with this revision')
p.add_argument('--assembly',action='store_true',help='Require assembly maps and decoded channel audit')
a=p.parse_args()
import review_files
flow.need(not (a.before_after and a.skip_viewer),'Choose --before-after or --skip-viewer')
r=a.project.resolve()
scripts=Path(__file__).resolve().parent
flow.r=r
asset=r/'exports/asset.glb'
e=r/'evidence'
env={k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')}
env['PYTHONUTF8']='1'
env['REVIEW_BLENDER']=a.blender
def run(*command,log=None):
    opt={'cwd':r,'env':env,'check':True}
    if log:
        with (e/log).open('wb') as f:subprocess.run(command,stdout=f,**opt)
    else:subprocess.run(command,**opt)
import relief_gate
surface_records=relief_gate.verify(r,strict=True,register=True)
if 'evidence/relief-result.json' in surface_records:
    run(a.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',
        scripts.parent/'modules/materials/scripts/replay_relief.py','--',e/'relief-result.json')
cc0_receipt=e/'cc0-usage.json'
cc0_check=scripts.parent/'modules/materials/scripts/cc0_library.py'
if cc0_receipt.exists() or cc0_receipt.is_symlink():
    run(sys.executable,'-B',cc0_check,'check-receipt',r)
color_layers=r/'Color/basecolor.json'
if color_layers.is_file():
    detail=flow.read(color_layers)
    declared={v['cc0']['id'] for v in detail.values() if isinstance(v,dict) and v.get('cc0')} if isinstance(detail,dict) else set()
    if declared:
        flow.need(cc0_receipt.is_file() and declared<={i['id'] for i in flow.read(cc0_receipt)['assets']},
                  'Missing CC0 source record for an applied material layer')
import structure_gate
guarded=structure_gate.active(r)
if guarded:
    finish=flow.read(e/'finish-source.json')
    flow.need(finish.get('status')=='complete' and finish['shape_sha256']==flow.sha(r/'assembly/base.blend') and
              finish['script_sha256']==flow.sha(r/'assembly/finish.py') and finish['asset_sha256']==flow.sha(asset),
              'Bake provenance changed. Run flow.py build --only finish with the reviewed scene.')
import texture_revision
locked_texture=texture_revision.active(r)
if locked_texture:
    flow.need(not a.fix_zero_tangents,'Texture-only revision cannot alter the approved tangents')
    texture_revision.verify(r)
if a.fix_zero_tangents:
    tmp=r/'exports/checked.glb'
    repair(asset,tmp)
    if flow.sha(asset)!=flow.sha(tmp):
        backup=e/('raw-'+flow.sha(asset)[:16]+'.glb')
        if not backup.exists():shutil.copy2(asset,backup)
        tmp.replace(asset)
        if guarded:
            finish.update(before_tangent_repair=finish['asset_sha256'],asset_sha256=flow.sha(asset))
            flow.write(e/'finish-source.json',finish)
    else:tmp.unlink()
import sculpt_gate
sculpt_gate.execute(r,a.blender,'final')
structure_gate.measure(r,a.blender,'final')
run(sys.executable,'-B',scripts/'check_reference_pairs.py',r,'--stage','final','--previous',e/'reference-shape.json','--out',e/'reference-result.json')
review=flow.read(e/'reference-result.json')
flow.need(review['passed'] and review['asset_sha256']==flow.sha(asset),'Stale paired comparison')
shape=e/'shape-review.json'
if shape.exists():
    run(sys.executable,'-B',scripts/'compare_landmarks.py',shape,e/'shape-result.json')
    flow.need(flow.read(e/'shape-result.json')['passed'],'Shape review failed')
audit=a.material_skill/'scripts/audit_gltf.py'
flow.need(audit.is_file(),'Check modules/materials/scripts/audit_gltf.py or the explicit --material-skill override.')
run(sys.executable,'-B',audit,asset,'--strict',log='maps.json')
run('node',scripts/'validate.cjs',r)
# Metrics supplement manual inspection. Static assets are checked by default.
uv_tool=audit.parent/'audit_surface_uv.py'
uvplan=e/'surface-audit.json'
spec=flow.read(uvplan) if uvplan.exists() else {}
uvargs=['--samples',str(spec.get('samples',7)),'--grid',str(spec.get('grid',0))]
for edge,body in spec.get('aliases',{}).items():uvargs+=['--alias',edge+'='+body]
if spec.get('before'):
    before=(r/spec['before']).resolve()
    flow.need(before.is_relative_to(r) and before.is_file() and before!=(e/'surface-uv.json').resolve(),'Missing or invalid local baseline')
    uvargs+=['--track',before]
if spec.get('seams',False):uvargs+=['--seams']
if uv_tool.exists():
    run(sys.executable,'-B',uv_tool,asset,e/'surface-uv.json',*uvargs)
    uv=flow.read(e/'surface-uv.json')
    flow.need(uv['sha256']==flow.sha(asset) and not uv['partial'],'Incomplete UV readback')
    for group,limits in spec.get('max_mean',{}).items():
        data=uv['totals'].get(group,{})
        for channel,limit in limits.items():
            flow.need(data.get('edges',0)>0 and channel in data and data[channel]['mean']<=limit,'UV continuity requires review: '+group+'/'+channel)
elif uvplan.exists():raise RuntimeError('Restore the bundled UV audit tool')
assembly=a.assembly or (r/'Textures/ControlORM.png').is_file() or (r/'Textures/response.json').is_file()
if assembly:
    run(sys.executable,'-B',audit.parent/'check_response.py',asset,r/'Textures',e/'verification.json',*(['--color',r/'Color'] if (r/'Color/basecolor.json').is_file() else []))
coplanar=audit.parent/'audit_coplanar.py'
interfaces=audit.parent/'audit_interfaces.py'
jointplan=e/'joint-plan.json'
if coplanar.is_file():
    run(sys.executable,'-B',coplanar,asset,e/'coplanar.json')
    visibility=flow.read(e/'coplanar.json')
    flow.need(visibility['sha256']==flow.sha(asset) and not visibility['partial'],'Incomplete coplanar review')
    if visibility['candidate_count'] or visibility['zero_area']:
        print('REVIEW_REQUIRED: inspect overlap candidates and degenerate triangles in evidence/coplanar.json')
if jointplan.is_file():
    flow.need(interfaces.is_file(),'Restore the interface probe tool')
    run(sys.executable,'-B',interfaces,asset,jointplan,e/'joints.json')
    signed=flow.read(e/'joints.json')
    flow.need(signed['sha256']==flow.sha(asset) and signed['passed'],'Joint review failed')
bevel_tool=audit.parent/'audit_bevel.py'
if bevel_tool.is_file():
    run(a.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',bevel_tool,'--',r/'exports/asset.blend',e/'bevels.json',log='bevel-readback.log')
    cases=flow.read(e/'bevels.json')
    flow.need(bool(cases),'No evaluated mesh in bevel review')
    print('Inspect intentional edges separately. Objects with split normal candidates:',sum(bool(q['split']) for q in cases))
run(a.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',scripts/'readback.py','--',r,log='readback.log')
report=flow.read(e/'readback.json')
flow.need(report['glb_sha256']==flow.sha(asset),'Stale Blender import')
flow.need(not report['blend']['unpacked'],'Pack external texture files in Blender before portable delivery')
import glb_budget,loop_delivery
native=loop_delivery.register(r,a.astra)
wire_path=None
if not a.skip_viewer or a.batch_wire or native is not None:
    # Extract once for every output view. Only a verified GLB+blend pair
    # can supply source edges. A failed extraction must not reuse old data.
    wire_path=asset.with_suffix('.wire.json')
    flow.need(not wire_path.is_symlink() and wire_path.resolve().is_relative_to(r),'Unsafe wire destination')
    try:
        run(a.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',
            scripts/'wire_source.py','--',asset.with_suffix('.blend'),asset,wire_path,log='wire.log')
        record=flow.read(wire_path)
        flow.need(record.get('sha256')==flow.sha(asset) and record.get('blend_sha256')==flow.sha(asset.with_suffix('.blend')),'Stale source edges')
        print('WIRE_SOURCE_READY',record['quad'],'quads')
    except subprocess.CalledProcessError:
        if native is not None:
            raise RuntimeError('Astra comparison needs verified Blender edges. Repair the master export and repeat.')
        print('WIRE_GLB_ONLY: inspect evidence/wire.log and check the export before accepting GLB-only topology')
        env['REVIEW_WIRE_FALLBACK']=str(asset)
        wire_path=None
if not a.skip_viewer:
    if a.before_after:review_files.before_after(r,scripts,run)
    run('node',scripts/'triview.cjs',r,a.title)
    run('node',scripts/'viewer.cjs',r,a.title,*(['--compact'] if a.compact else []))
    for page in ['Review','Compare']+(['BeforeAfter'] if a.before_after else []):
        with (r/'exports'/(page+'.html')).open('rb') as fh:
            header=fh.read(131072)
        flow.need(b'data-wire="v1"' in header and b'id="wireToggle"' in header,'Missing topology interface in '+page)
m=flow.check()
flow.need(m['sha256']==review['asset_sha256']==flow.sha(asset),'Export changed after review, repeat final checks')
flow.write(e/'check.json',m)
dist=r/glb_budget.DELIVERY
dist_wire=dist.with_suffix('.wire.json')
for extra_file in [dist,dist_wire,r/glb_budget.REPORT,e/'glb-open.log',e/'delivery-wire.log',e/'delivery-validation.json']:
    flow.need(not extra_file.is_symlink() and extra_file.resolve().is_relative_to(r),'Unsafe GLB budget path')
stats=glb_budget.pack(asset,r/glb_budget.REFERENCE,dist,r/glb_budget.REPORT,astra=native,source_wire=wire_path)
flow.need(stats['master_sha256']==m['sha256'],'Master changed during packaging')
run('node',scripts/'validate.cjs',r,'--delivery')
flow.need(flow.read(e/'delivery-validation.json')['summary']['sha256']==stats['delivery_sha256'],'Wrong GLB validated')
run(a.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',
    scripts/'glb_open_check.py','--',dist,log='glb-open.log')
glb_budget.check_open(e/'glb-open.log',stats['delivery_sha256'])
if wire_path:
    if native is None:
        run(a.blender,'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',
            scripts/'wire_source.py','--',asset.with_suffix('.blend'),dist,dist_wire,log='delivery-wire.log')
    dist_rec=flow.read(dist_wire)
    flow.need(dist_rec.get('sha256')==stats['delivery_sha256'] and
              dist_rec.get('blend_sha256')==flow.sha(asset.with_suffix('.blend')),'Stale delivery wire data')
glb_budget.verify(r)
target=r/'delivery'/(m['sha256'][:12]+'-'+stats['delivery_sha256'][:12])
target.mkdir(exist_ok=True,parents=True)
files=['exports/asset.glb','exports/asset.blend','exports/manifest.json','exports/hero.png','exports/reverse.png','source-models/mesh.glb','assembly/reference-review.md','evidence/materials.md','evidence/readback.json','evidence/validation.json']
if cc0_receipt.exists():
    run(sys.executable,'-B',cc0_check,'check-receipt',r)
    files.append('evidence/cc0-usage.json')
if m.get('provenance')=='codex-import':
    files+=['evidence/local-source.json',flow.reference().relative_to(r).as_posix()]
    if flow.read(e/'local-source.json').get('wire_sha256'):
        files.append('source-models/mesh.wire.json')
files+=['evidence/reference-result.json','evidence/repairs.json','evidence/reference-pairs.json']
for fn in ['profiles.json','probes.json','profile-result.json','probes-result.json','marks.json','marks-result.json','profiles-before-paint.json','wear.json','wear-before-paint.json','wear-result.json','wear-candidates.json']:
    if (e/fn).is_file():files.append('evidence/'+fn)
if bevel_tool.exists():files+=['evidence/bevels.json']
if shape.exists():files+=['evidence/shape-result.json']
if uv_tool.exists():files+=['evidence/surface-uv.json']
if assembly and (r/'Textures/SpatialContacts.json').is_file() and flow.read(r/'Textures/response.json').get('spatial_contacts'):files+=['Textures/SpatialContacts.json']
if assembly:files+=['evidence/verification.json','Textures/response.json','Textures/pairs.json','Textures/contacts.json']
if (r/'Color/basecolor.json').is_file():files+=['Color/basecolor.json']
if coplanar.is_file():files+=['evidence/coplanar.json']
if jointplan.is_file():files+=['evidence/joint-plan.json','evidence/joints.json']
if not a.skip_viewer:
    files+=['exports/Review.html','exports/Compare.html']
    if wire_path:files.append('exports/asset.wire.json')
    if a.before_after:files.append('exports/BeforeAfter.html')
    if (e/'review-profile.json').is_file():files+=['evidence/review-profile.json']
if locked_texture:files+=[texture_revision.REQUEST,texture_revision.REVIEW]
import ao_gate
files+=list(ao_gate.verify(r,strict=True))
files+=[name for name in surface_records if name not in files]
if a.batch_wire and a.skip_viewer and wire_path is not None:files+=['exports/asset.wire.json']
if assembly and flow.read(r/'Textures/response.json').get('ao_response',{}).get('rough_detail'):
    files+=['Textures/RoughDetail.png','Textures/RoughNodes.png']
if assembly and (r/'Textures/AOLayer.png').is_file():files+=['Textures/AOLayer.png']
if (r/'exports/detail.png').exists():files+=['exports/detail.png']
if review.get('sculpt',{}).get('forms'):
    files+=['evidence/sculpt-forms.json','assembly/primary.blend','assembly/secondary.blend']
    files+=review_files.assembly_records(r,review['sculpt'])
    for phase in ('primary','secondary'):
        files+=['evidence/forms-'+phase+'/'+name for name in ('forms.json','review.json','depth.npz')]
        files+=['evidence/forms-'+phase+'/view-'+str(i)+'.png' for i,_ in enumerate(flow.read(e/'sculpt-forms.json')['views'])]
    if not review['sculpt']['sections']:files+=['assembly/high.blend']
    for key in ('high','base','final'):
        files+=['evidence/forms-'+key+'/'+name for name in ('forms.json','depth.npz')]
if review.get('sculpt',{}).get('sections'):
    files+=['assembly/high.blend','evidence/sculpt-plan.json','evidence/sculpt-high.json']
    for phase in review['sculpt'].get('measurements',{}):
        flow.need(phase in ('secondary','fine'),'Invalid sculpt measurement phase')
        files+=['evidence/layers-'+phase+'.json']
    if review['sculpt']['retained']:
        files+=['evidence/sculpt-retained.json','evidence/sculpt-base.json','evidence/sculpt-final.json']
if guarded:
    files+=['evidence/'+s+'.json' for s in ('structure-plan','structure-shape','structure-final','material-choice','finish-source','reference-plan','reference-shape')]
    if review['structure']['kind']=='articulated':
        files+=['evidence/structure-primary.json','evidence/structure-secondary.json']
    if (e/'material-applied.json').exists():files.append('evidence/material-applied.json')
    if shape.exists():files.append('evidence/shape-review.json')
# Review assets and the full-resolution working master stay bound to the master.
# Only the separately verified, budget-compliant Skill GLB ships as a model.
files=[name for name in files if name not in (glb_budget.MASTER,'exports/asset.wire.json')]
files += [glb_budget.DELIVERY,glb_budget.REPORT,'evidence/glb-open.log','evidence/delivery-validation.json']
if wire_path:files.append('exports/asset.delivery.wire.json')
for item in files:
    path=r/item
    flow.need(path.resolve().is_relative_to(r),'Source outside the project')
    fn=review_files.destination(target,item)
    if fn.exists() and flow.sha(fn)==flow.sha(path):continue
    shutil.copy2(path,fn)
    flow.need(flow.sha(fn)==flow.sha(path),'Copy check failed')
if guarded:
    import release_guard
    release_guard.issue(r)
    shutil.copy2(e/'release.json',review_files.destination(target,'evidence/release.json'))
    print('VERIFIED_STRUCTURE_V1',e/'release.json')
else:print('LEGACY_PREVIEW_ONLY: no structure-v1 receipt')
shipped=review_files.destination(target,glb_budget.DELIVERY)
flow.need(flow.sha(shipped)==stats['delivery_sha256'] and shipped.stat().st_size<=stats['limit_bytes'],
          'Final GLB copy failed the byte or hash check')
print('GLB_BUDGET_OK',shipped,stats['delivery_bytes'],stats['limit_bytes'])
if native is not None:
    n=loop_delivery.check_copy(r,shipped)
    flow.need(flow.sha(shipped.with_suffix('.wire.json'))==stats['delivery_wire_sha256'],'Changed delivery edges')
    print('REGULAR_LOOPS_OK',stats['triangles']['astra_triangles'],'<',n,'<',stats['triangles']['reference_triangles'])
    print('Re-render the delivery wire from',shipped,'and its own evaluated wire mask')
else:
    print('NO_ASTRA_REFERENCE: texture and file-size checks only. Triangle interval not evaluated.')
print('DELIVERY_READY',target)
