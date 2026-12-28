"""Bind optional metric sculpt & exemplar passes to the approved scene and export.
Works for either pass alone. A legacy project without either set is unaffected.
"""
from pathlib import Path
import json,hashlib,sys,math,re

MATERIAL=Path(__file__).resolve().parents[1]/'modules/materials/scripts'
RECEIVERS=('relief-plan','relief-result')
SCULPT=('metric-strokes','metric-strokes-result')
SUPPORT=('local-support','local-support-result')
HEX=re.compile('[0-9a-f]{64}')

def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def ensure(ok,label):
    if not ok:raise ValueError('Surface review: '+label)

def exact(n):return type(n)==int and n>=0
def unit(x):return type(x) in (float,int) and 0<=x<=1

def preflight(project):
    """Check declared surface work BEFORE starting a costly bake. No project writes."""
    root=Path(project).resolve()
    locks=verify(root,_sculpt_only=True)
    plan=root/'evidence/relief-plan.json'
    result=plan.with_name('relief-result.json')
    if not (plan.is_file() or plan.is_symlink()):
        ensure(not result.exists() and not result.is_symlink(),'orphan exemplar result')
        return locks
    ensure(plan==plan.resolve() and plan.is_file(),'linked or missing exemplar plan')
    raw=plan.read_bytes()
    if str(MATERIAL) not in sys.path:sys.path.insert(0,str(MATERIAL))
    import exemplar_pass,cc0_library
    doc=exemplar_pass.validate_plan(json.loads(raw.decode('utf-8-sig')))
    for key in sorted({item['source'] for item in doc['slots'].values()}):
        record=cc0_library.lookup(key,kind='pbr')
        ensure({'Color','NormalGL','Roughness'}<=set(record['channels']),'incomplete exemplar '+key)
    locks['evidence/relief-plan.json']=hashlib.sha256(raw).hexdigest()
    return locks

def after_bake(project,locks):
    """Require registration, coverage and identity of every planned layer."""
    if not locks:return
    current=verify(project,strict=True,register=True)
    ensure(all(current.get(k)==v for k,v in locks.items()),'approved form or exemplar recipe changed during bake')

def verify(project,model_hash=None,strict=False,register=False,*,_sculpt_only=False):
    root=Path(project).resolve()
    sums={};docs={}
    def evidence(name):return 'evidence/'+name+'.json'
    def load(name):
        path=root/evidence(name)
        ensure(path.is_file() and path.resolve()==path and path.is_relative_to(root),'missing or linked '+name)
        raw=path.read_bytes()
        sums[evidence(name)]=hashlib.sha256(raw).hexdigest()
        docs[name]=json.loads(raw.decode('utf-8-sig'))
        return docs[name]
    def present(names):return any((root/evidence(k)).exists() or (root/evidence(k)).is_symlink() for k in names)
    def record(name):return sums[evidence(name)]
    if present(SCULPT+SUPPORT):
        plan,made=map(load,SCULPT)
        ensure(plan['schema']==made['schema']=='metric-strokes-v1','incompatible stroke record')
        ensure(record('metric-strokes')==made['plan_sha256'] and HEX.fullmatch(plan['source_sha256']) and
               made['source_sha256']==plan['source_sha256'],'stale strokes')
        out=made['output_sha256']
        ensure(out!=plan['source_sha256'] and HEX.fullmatch(out),'no new sculpt file')
        known=[root/'assembly'/x for x in ('base.blend','high.blend')]
        ensure(any(p.is_file() and p.resolve()==p and digest(p)==out for p in known),'sculpt not retained as the approved mesh')
        ensure(set(plan['parts'])==set(made['parts']) and plan['parts'],'missing sculpt receivers')
        for name,p in plan['parts'].items():
            s=made['parts'][name]
            ensure(s['mode']==p['mode'] and s['label']==p['material'] and s['reference']==p['observation'] and
                   s['label'].strip() and s['reference'].strip(),'missing material decision '+name)
            ensure(exact(s['active']) and s['active']>0 and math.isfinite(s['max_mm']) and
                   0<s['max_mm'] and 0<=s['median_mm']<=s['max_mm'] and
                   s['min_projected_area']>=.515 and s['min_height']>=.655 and s['max_shear']<=.475,
                   'review the guarded shape '+name)
            if p['mode']=='impact':
                ensure(0<len(s['marks'])<=p['events'] and s['max_mm']<=p['radius_mm']*p['depth']+1.e-4,
                       'unsupported or out-of-scale impact '+name)
            else:
                ensure(p['mode']=='drape' and p.get('paths') and s['max_mm']<=p['limit_mm']+1.e-4,
                       'check the fold envelope '+name)
        prepared={k for k,d in plan['parts'].items() if d.get('support')}
        if prepared or present(SUPPORT):
            initial,receipt=map(load,SUPPORT)
            ensure(receipt['schema']=='local-support-v1' and
                receipt['source']==initial['source_sha256'] and receipt['mesh']==plan['source_sha256'] and
                receipt['recipe']==record('local-support') and receipt['stroke_plan']==record('metric-strokes')
                and prepared==set(receipt['parts']) and set(initial['parts'])==set(plan['parts']),'stale refinement')
            for k,r in receipt['parts'].items():
                ensure(r['centers']==plan['parts'][k]['centers_mm'] and r['centers'] and exact(r['added']) and
                       r['added']<=plan['parts'][k]['support']['budget'],'support was not registered for '+k)
                if r['added']:ensure(r['minimum_altitude_mm']>0 and math.isfinite(r['minimum_altitude_mm']),'damaged support '+k)
        if present(('tangent-preflight',)):
            tangent=load('tangent-preflight')
            ensure(tangent.get('invalid')==0 and tangent['ready'] and tangent['corners']>0 and
                   tangent['base_sha256']==digest(known[0]),'tangent preflight is stale')
        cont=load('sculpt-continuity')
        ensure(cont['base']==out and set(cont['parts'])==set(made['parts']) and
               not any(x['connected_crossings'] or x.get('new_shell_pairs')
                       for x in cont['parts'].values()),'self-intersection or missing receiver')
        if 'continuity_sha256' in made or 'schema' in cont:
            ensure(cont['schema']=='stroke-continuity-v1' and record('sculpt-continuity')==made['continuity_sha256']
                and cont['source']==plan['source_sha256'],'missing post-sculpt proof')
            for q in cont['parts'].values():
                ensure(HEX.fullmatch(q['registration']) and exact(q['changed_diagonal']) and
                       q['new_shell_pairs']==[] and len(q['stretch'])==5 and
                       .5<q['stretch'][0]<=q['surface_ratio']+1.e-7 and
                       all(math.isfinite(v) for v in q['stretch']),'corners or shell continuity failed')
    if _sculpt_only:return sums
    if present(RECEIVERS):
        plan,result=map(load,RECEIVERS)
        ensure(result['schema']==plan['schema']=='exemplar-relief-v1' and
               result['plan']==record('relief-plan'),'stale exemplar assignment')
        if model_hash is None:model_hash=digest(root/'exports/asset.glb')
        ensure(HEX.fullmatch(model_hash) and result['asset']==model_hash,'review used a different asset')
        ensure(result['algorithms'].keys()=={'exemplar_pass.py','exemplar_relief.py','ao_response.py',
               'bend_field.py','metric_visibility.py'} and all(HEX.fullmatch(d) for d in result['algorithms'].values()),
               'missing surface algorithm receipt')
        ensure(set(plan['slots'])==set(result['slots']) and result['slots'] and unit(result['depth_gain']),'receiver mismatch')
        ids={a['source'] for a in plan['slots'].values()}
        ensure(ids==set(result['donors']),'unbound donor')
        for ident,v in result['donors'].items():
            ensure(v['source']==ident and HEX.fullmatch(v['signature']) and min(v['size'])>=32 and
                   len(v['bands_rms'])==3 and unit(v['roughness_median']) and
                   all(math.isfinite(x) and x>=0 for x in [v['roughness_sigma'],v['slope_rms'],*v['bands_rms']]),
                   'unregistered donor parameters '+ident)
        for name,d in result['slots'].items():
            cfg=plan['slots'][name]
            ensure(d['source']==cfg['source'] and d['objects'] and len(d['objects'])==len(set(d['objects'])) and
                   (not cfg.get('objects') or set(cfg['objects'])==set(d['objects'])) and
                   d['texels']>=d['eligible']>0 and d['pigment']>0 and d['relief']>0,'inactive channel '+name)
            ensure(len(d['patches'])==len(cfg.get('patches',[])) and all(d['patches']),'inactive patch '+name)
            for count in [d[k] for k in ('pigment','relief','metal','fine','tracks','lips','impacts','folds')]+d['patches']:
                ensure(exact(count) and count<=d['eligible'],'invalid coverage for '+name)
            ensure(d['texels']==result['visibility'][name]['texels'] if not cfg.get('objects') else
                   d['texels']<=result['visibility'][name]['texels'],'missing paired visibility '+name)
            if cfg['family'] not in ('coated','alloy','patina'):ensure(d['metal']==0,'conductivity changed '+name)
        for m,v in result['visibility'].items():
            ensure(all(exact(a) for a in v.values()) and v['open_changed']==0 and
                   v['darker']<=v['texels'] and v['shadow_count']<=v['texels'] and
                   v['shadow_after']<=v['shadow_before']<=v['shadow_count']*255 and
                   v['new_sum']<=v['old_sum']<=v['texels']*255 and
                   v['darker']<=v['old_sum']-v['new_sum']<=v['darker']*255,
                   'open surface leak or invalid AO pair '+m)
        if strict or register:
            if str(MATERIAL) not in sys.path:sys.path.insert(0,str(MATERIAL))
            import exemplar_pass,cc0_library
            exemplar_pass.validate_plan(plan)
            ensure(all(digest(MATERIAL/name)==val for name,val in result['algorithms'].items()),
                   'surface implementation changed. Re-bake using the reviewed version')
            if register:
                # Append only these verified secondary sources, retaining the primary list.
                cc0_library.record(root,ids)
            checked=cc0_library.validate_receipt(root/'evidence/cc0-usage.json')
            ensure(ids<=set(checked),'missing verified donor source')
        cc0=load('cc0-usage')
        ensure(cc0.get('license')=='CC0-1.0' and ids<={i['id'] for i in cc0['assets']},'missing CC0 source')
    return sums

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('project',type=Path)
    ap.add_argument('--register',action='store_true',help='Append donors from the verified plan to the source receipt')
    args=ap.parse_args()
    print(json.dumps(verify(args.project,strict=True,register=args.register),indent=2))
