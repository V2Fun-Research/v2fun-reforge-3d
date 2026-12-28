"""Freeze assembly evidence before modelling. Verify actual exported geometry, not design points."""
import math, os, subprocess, sys, tempfile, hashlib
from pathlib import Path
from flow import read, sha, need, write

def words(x):
    return isinstance(x,str) and x.strip().lower() not in ('','?','-','...','ok','todo','tbd','n/a','待定','待补','无')
def num(x):
    return type(x) in (int,float) and math.isfinite(x)
def vec(x,n):
    return isinstance(x,list) and len(x)==n and all(num(v) for v in x)
def unique(xs):
    return isinstance(xs,list) and xs and all(words(x) for x in xs) and len(set(xs))==len(xs)
def active(root):
    path=root/'evidence/inputs.json'
    if not path.is_file():
        need(not any((root/"evidence"/f).exists() for f in ("structure-v1","structure-plan.json")),"Missing inputs.json")
        return False
    v=read(path).get('structure_review')
    if (root/'evidence/structure-plan.json').exists() or (root/'evidence/structure-v1').exists():
        need(v==1,'Missing structure_review=1. Restore inputs.json or re-ingest in a fresh directory.')
    need(v is None or (type(v) is int and v==1),'Unknown structure review version')
    return v==1

def validate(p,ids):
    kind=p['kind']
    need(kind in ('plain','layered','articulated') and words(p.get('basis')),'Classify observed construction and explain why')
    f=p['features']
    need(set(f)=={'moving','stacked','obscured','openings'} and all(type(b)==bool for b in f.values()),'List mechanical and overlapping features')
    need(kind==('articulated' if f['moving'] else 'layered' if any(f.values()) else 'plain'),'Construction conflicts with observed features')
    study=p['study']
    need(study['mode'] in ('generated','local','direct') and words(study['reason']),'Explain how structure was inferred')
    if f['obscured'] or kind=='articulated':
        need(study['mode']!='direct','Occluded or articulated object needs a structure study')
    if study['mode']!='direct':
        need(unique(study['images']) and words(study['findings']) and words(study['uncertain']),'Separate observed features from unconfirmed details')
        if study['mode']=='generated':need(words(study['prompt']),'Save study prompt')
        else:need(len(study['images'])>=2,'Use two independent local section/inspection views')
    else:need(not study.get('images'),'No study expected in direct mode')
    w,h=p['size']
    need(all(type(i)==int and 256<=i<=8192 for i in (w,h)),'Use native review resolution')
    cameras=p['cameras']
    need(len(cameras)>=(1 if kind=='plain' else 2) and all(words(x) for x in cameras),'Missing matching camera views')
    axes=[]
    for c in cameras.values():
        eye,t=c['eye'],c['target']
        need(vec(eye,3) and vec(t,3) and math.dist(eye[:2],t[:2])>1e-7,'Check Z-up camera')
        need(('fov' in c)!=('height' in c) and (num(c.get('height')) and c['height']>0 or num(c.get('fov')) and 1<c['fov']<160),'Specify vertical fov OR ortho height')
        axes.append([(a-b)/math.dist(eye,t) for a,b in zip(eye,t)])
    if kind!='plain':
        need(any(math.dist(axes[0],a)>.15 for a in axes[1:]),'Repeated view. Add an independent angle.')
    directions=dict(zip(cameras,axes))
    for name in ('cloud','candidate'):
        m=p[name]
        need(isinstance(m,list) and len(m)==4 and all(vec(v,4) for v in m) and m[3]==[0,0,0,1],'Provide a 4x4 registration in Blender coordinates')
        a,b,c=[v[:3] for v in m[:3]]
        s=math.hypot(*a)
        need(s>0 and all(abs(math.hypot(*v)-s)<1e-5*s for v in (b,c)) and
            all(abs(sum(i*j for i,j in zip(v,u)))<1e-5*s*s for v,u in ((a,b),(a,c),(b,c))) and
            sum(a[i]*(b[(i+1)%3]*c[(i+2)%3]-b[(i+2)%3]*c[(i+1)%3]) for i in range(3))>0,'Do not distort the reference registration')
    zones=p['zones']
    need(zones and set(zones)==set(ids),'Account for every reference region in zones')
    critical=set()
    for z,d in zones.items():
        need(d['role'] in ('surface','body','joint','interface') and words(d['construction']),'Describe real construction for '+z)
        if d['role']!='surface':critical.add(z)
        if d['role'] in ('joint','interface'):
            need(kind!='plain','Joints or layered interfaces need complex review')
            need(unique(d['chain']) and len(d['chain'])>=2 and words(d['fit']),'Name the connected parts in order and the fit for '+z)
            if d['role']=='joint':need(kind=='articulated' and words(d['axis']) and words(d['clearance']),'Record axis and moving clearance for '+z)
    need(critical,'Identify a body or structural region')
    need(kind!='articulated' or any(d['role']=='joint' for d in zones.values()),'Articulation needs a joint')
    need(not f['stacked'] or any(d['role'] in ('interface','joint') for d in zones.values()),'Document layer order')
    names=set(); probes=set(); by={z:[] for z in zones}
    def rect(r):
        return vec(r,4) and all(type(i)==int for i in r) and 0<=r[0]<r[2]<=w and 0<=r[1]<r[3]<=h and (r[2]-r[0])*(r[3]-r[1])<=400000
    for q in p['checks']:
        k,z=q['type'],q['zone']
        need(words(q['id']) and q['id'] not in names and q['view'] in cameras and z in zones,'Invalid probe ID, camera or zone')
        names.add(q['id']); by[z].append(q)
        need(k in ('exposed','pivot','gap','step','span') and rect(q['box']) and words(q['basis']),'Bound the local measurement window and cite the evidence')
        key=(k,q['view'],tuple(q['box']),tuple(q.get('parts',[])),tuple(q.get('support',[])),q.get('direction'))
        need(key not in probes,'Repeated structural check')
        probes.add(key)
        lo,hi=q['limits']
        need(num(lo) and num(hi) and lo<=hi,'Supply ordered finite limits')
        if 'face_part' in q or 'support_part' in q:
            need(k=='step' and words(q.get('face_part')) and words(q.get('support_part')),'Depth patches must name both surfaces')
        if 'min_each_px' in q:
            need(k in ('exposed','pivot') and type(q['min_each_px'])==int and q['min_each_px']>0,'Use a positive first-hit pixel floor per visible member')
            a,b,c,d=q['box']
            need(q['min_each_px']*len(q['parts'])<=(c-a)*(d-b)*hi,'Impossible per-part area budget')
        if k in ('exposed','pivot'):
            if k=='pivot':
                x,y,u,v=q['box']
                need(vec(q['center'],2) and x<q['center'][0]<u and y<q['center'][1]<v
                     and num(q['tolerance']) and 0<q['tolerance']<min(u-x,v-y)/2,'Lock a local projected axis centre and pixel tolerance')
            need(unique(q['parts']) and 0<lo<=hi<=1,'Require nonzero visible area for the intended parts')
        elif k=='step':
            need(num(q.get('min_fill',.6)) and .5<=q.get('min_fill',.6)<=1,'Choose complete depth patches')
            need(rect(q['support']) and q['support']!=q['box'] and lo*hi>0,'Check signed relief against a separate shoulder')
        else:
            need(q['direction'] in ('x','y') and 0<lo<=hi<=max(w,h),'Measure width in pixels')
        if k not in ('exposed','pivot'):
            need(num(q['cloud_delta']) and q['cloud_delta']>=0,'Specify absolute V2Fun tolerance')
            if 'override' in q:need(words(q['override']),'Document visible art conflict')
    if kind=='articulated':
        need(any(q['type'] in ('gap','span') for q in p['checks']),'Measure load-bearing shape or negative space at blockout')
    for z in critical:
        qs=by[z]; modes={q['type'] for q in qs}
        need(modes & {'gap','span','step'},'Measure shape, not just object existence for '+z)
        if zones[z]['role'] in ('joint','interface'):
            need('exposed' in modes and any(math.dist(directions[x['view']],directions[y['view']])>.15 for x in qs for y in qs),'Need exposed part and second-angle evidence for '+z)
            if zones[z]['role']=='joint':need({'step','pivot'}<=modes,'Check signed depth and axis centre for '+z)
    need(not f['openings'] or any(q['type']=='gap' for q in p['checks']),'Measure negative space')
    need(kind=='plain' or any(math.dist(directions[p['checks'][0]['view']],directions[q['view']])>.15 for q in p['checks']),'Measure both views')
    for z,d in zones.items():
        if 'drape' not in d:continue
        dr=d['drape']
        need(all(words(dr.get(k)) for k in ('panel','anchor','direction','return_edge')),'Describe the cloth support, gravity and turnback for '+z)
        need(unique(dr['contacts']) and unique(dr['free_of']) and unique([dr['panel']]+dr['contacts']+dr['free_of']+dr.get('finish_free_of',[])),'Declare distinct anchors and protected solids for '+z)
        qs=by[z]
        falls=[q for q in qs if q['type']=='step' and q.get('face_part')==q.get('support_part')==dr['panel']]
        need(len({(q['view'],tuple(q['box'])) for q in falls})>=2 and any(q['type']=='span' for q in qs)
             and any(math.dist(directions[x['view']],directions[y['view']])>.15 for x in qs for y in qs),
             'Use two cloth sections and an off-axis width or return view for '+z)
    if 'detail_regions' in p:
        import detail_budget
        detail_budget.validate(p)
    return kind

def judge(plan,results):
    need(set(results)=={q['id'] for q in plan['checks']},'Missing measured checks')
    bad=[]
    for q in plan['checks']:
        rec=results[q['id']]
        v=rec['value']; ref=rec.get('cloud')
        lo,hi=q['limits']
        ok=num(v) and lo<=v<=hi
        if 'min_each_px' in q:
            ok=ok and all(rec.get('part_pixels',{}).get(part,0)>=q['min_each_px'] for part in q['parts'])
        if q['type']=='pivot':
            ok=ok and rec['clipped'] is False and vec(rec['center'],2) and math.dist(rec['center'],q['center'])<=q['tolerance']
        if q['type']=='step':
            fill=q.get('min_fill',.6)
            ok=ok and rec['foreground']>=fill*rec['pixels'] and rec['support_hits']>=fill*rec['support_pixels']
            if 'face_part' in q:
                ok=ok and rec.get('observed_face',0)>=fill*rec['pixels'] and rec.get('observed_support',0)>=fill*rec['support_pixels']
            if 'override' not in q:
                ok=ok and rec['cloud_foreground']>=fill*rec['pixels'] and rec['cloud_support_hits']>=fill*rec['support_pixels']
        if q['type'] not in ('exposed','pivot') and 'override' not in q:
            ok=ok and num(ref) and abs(ref-v)<=q['cloud_delta']
        dr=plan.get('zones',{}).get(q.get('zone'),{}).get('drape')
        if dr and q['type']=='span':
            pairs=rec.get('cloth_pairs',{})
            ok=ok and all(type(pairs.get(n)) is int and pairs[n]>0 for n in dr['contacts']) and all(pairs.get(n)==0 for n in dr['free_of']+dr.get('finish_free_of',[]))
        if not ok:bad.append(q['id'])
    return bad

def subset(p,stage):
    if stage not in ('primary','secondary'):return p
    zones={}
    for z,d in p.get('zones',{}).items():
        zones[z]=d
        if 'drape' in d:
            dr=dict(d['drape']);dr.pop('finish_free_of',None)
            zones[z]=dict(d,drape=dr)
    qs=p['checks']
    if stage=='primary':qs=[q for q in qs if q['type'] in ('gap','span')]
    return dict(p,checks=qs,zones=zones)

def closeup_policy(inputs,p):
    # Retain signed legacy projects. No artist is asked to invent damage or fabric.
    if 'closeup_review' not in inputs:return
    need(type(inputs['closeup_review']) is int and inputs['closeup_review'] in (1,2),'Unknown close-up review version')
    if inputs['closeup_review']==2 and p.get('detail_regions'):
        import detail_budget
        detail_budget.validate(p)
        need(all('view' in d for d in p['detail_regions']),'Record the nearest delivery view in every detail budget')
    focused={z for z,d in p['zones'].items() if 'drape' in d or d.get('focus') is True}
    if p['kind']=='articulated' or focused:
        need(p.get('detail_regions'),'Budget the actual focal surfaces in detail_regions')
        budgeted={d['zone'] for d in p['detail_regions']}
        need(focused<=budgeted,'Budget every identified focal or draped region')
        if p['kind']=='articulated':
            need(any(p['zones'][z]['role']=='joint' for z in budgeted),'Register the exposed joint with the highest inspection priority')
    for q in p['checks']:
        if q['type']=='exposed' and len(q['parts'])>1:
            need('min_each_px' in q,'Inspect each visible part or split views for '+q['id'])
        if q['zone'] in focused and q['type']=='step':
            need('face_part' in q and 'support_part' in q,'Name both first-hit surfaces for '+q['id'])

def prior_scans(root,p,stages):
    e=root/'evidence'
    ids={}
    for step in stages:
        f=e/('structure-'+step+'.json')
        need(f.is_file(),'Run structure_gate.py at '+step+' before continuing')
        v=read(f)
        need(v['stage']==step and v['plan_sha256']==sha(e/'structure-plan.json') and
             v['model_sha256']==sha(root/('assembly/'+step+'.blend')) and v['cloud_sha256']==sha(root/'source-models/mesh.glb')
             and v['passed'] is True and not judge(subset(p,step),v['measurements']),'Stale or failed '+step+' geometry')
        if step=='secondary':
            need(v['previous']==ids,'Primary structure changed. Remeasure secondary.')
        ids[step]=sha(f)
    return ids

def measure(root,blender,stage):
    if not active(root):return
    e=root/'evidence'
    cfg=e/'structure-plan.json'
    need(cfg.is_file(),'Missing evidence/structure-plan.json')
    p=read(cfg)
    validate(p,{r['id'] for r in read(e/'reference-pairs.json')['regions']})
    closeup_policy(read(e/'inputs.json'),p)
    early=('primary','secondary')
    need(stage in early+('shape','final'),'Bad measurement stage')
    prev={}
    if p['kind']=='articulated':
        prev=prior_scans(root,p,early[:early.index(stage)] if stage in early else early)
    p=subset(p,stage)
    need(p['checks'],'No blockout measurement in this plan')
    model=root/('assembly/'+stage+'.blend' if stage in early else 'assembly/base.blend' if stage=='shape' else 'exports/asset.glb')
    cloud=root/'source-models/mesh.glb'
    for f in (model,cloud,cfg):
        need(f.resolve().is_relative_to(root.resolve()) and f.is_file(),'Missing local evidence '+str(f))
    record=dict(stage=stage,previous=prev,model_sha256=sha(model),plan_sha256=sha(cfg),cloud_sha256=sha(cloud))
    env={k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')}
    with tempfile.TemporaryDirectory(dir=e) as td:
        dest=Path(td).resolve()/'scan.json'
        scan_plan=Path(td).resolve()/'plan.json'
        write(scan_plan,p)
        cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',
             str(Path(__file__).resolve().with_name('structure_probe.py')),'--',str(scan_plan),str(cloud.resolve()),str(model.resolve()),str(dest)]
        with (e/('scan-'+stage+'.log')).open('wb') as log:
            subprocess.run(cmd,check=True,stdout=log,stderr=subprocess.STDOUT,env=env)
        record.update(read(dest))
    need(record['model_sha256']==sha(model) and record['plan_sha256']==sha(cfg) and record['cloud_sha256']==sha(cloud),'Changed inputs during measurement')
    bad=judge(p,record['measurements'])
    if stage=='final' and p.get('detail_regions'):
        import detail_budget
        record['detail_sampling']=detail_budget.evaluate(model,p)
        bad.extend(detail_budget.failed(p,record['detail_sampling'],record['model_sha256']))
    record.update(passed=not bad,failures=bad)
    write(e/('structure-'+stage+'.json'),record)
    need(not bad,'Review actual geometry in structure-'+stage+'.json: '+', '.join(bad))

def bind(root,ids,level,inside,picture,pixels,report,layers):
    if not active(root):return
    cfg=inside('evidence/structure-plan.json'); p=read(cfg)
    kind=validate(p,ids)
    closeup_policy(read(root/'evidence/inputs.json'),p)
    need(not set(ids).intersection({'structure_scan','structure_phases','material_choice','shape_review'}),'Reserved structural review region id')
    if not read(root/'evidence/inputs.json').get('independent_art',True):
        need(not any('override' in q for q in p['checks']),'No independent artwork to override a cloud measurement')
    stamp={'plan':sha(cfg),'studies':{}}
    for name in p['study'].get('images',[]):
        f=inside(name)
        need(f.is_relative_to(root/'evidence/study'),'Put studies in evidence/study')
        pix=hashlib.sha256(picture(f).tobytes()).hexdigest()
        need(pix not in pixels,'Do not reuse a study as evidence')
        pixels[pix]='study'
        stamp['studies'][name]=sha(f)
    layers[0]['structure']=stamp
    report['structure']={'kind':kind,'checks':len(p['checks']),'study':p['study']['mode']}
    for i,s in enumerate(('shape','final')[:level],1):
        f=inside('evidence/structure-'+s+'.json'); v=read(f)
        need(v['stage']==s and v['plan_sha256']==stamp['plan'] and v['model_sha256']==report['shape_sha256' if i==1 else 'asset_sha256']
             and v['cloud_sha256']==report['cloud_sha256'] and v['passed'] is True and not judge(p,v['measurements']),'Invalid or stale assembly scan '+s)
        if s=='final' and p.get('detail_regions'):
            import detail_budget
            need(not detail_budget.failed(p,v.get('detail_sampling',{}),v['model_sha256']),'Stale or insufficient surface sampling')
        if kind=='articulated':
            scans=prior_scans(root,p,('primary','secondary'))
            need(v.get('previous')==scans,'Changed blockout or mid-level check')
            layers[1]['structure_phases']=scans
        need('structure_scan' not in layers[i],'Reserved region ID: structure_scan')
        layers[i]['structure_scan']=sha(f)
    if level:
        import material_choice
        selection=material_choice.check(root,ids,level==2)
        layers[1]['material_choice']=selection
        report['material_choice']={'cc0_ids':selection['cc0_ids'],'zones':len(selection['regions'])}
        if kind!='plain':
            path=inside('evidence/shape-review.json')
            from compare_landmarks import compare
            need(compare(read(path))['passed'],'Correct failed pose or outline first')
            layers[1]['shape_review']=sha(path)

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--project',required=True,type=Path)
    ap.add_argument('--blender',default='blender')
    ap.add_argument('--stage',required=True,choices=['primary','secondary','shape','final'])
    a=ap.parse_args()
    project=a.project.resolve()
    need(active(project),'Re-ingest into a new project for structure review v1')
    measure(project,a.blender,a.stage)
    print('MEASURED',a.stage)
