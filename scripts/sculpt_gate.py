"""Check optional legacy and declared new sculpture reviews. Only reads project evidence here."""
import json,math,subprocess,os,sys
from pathlib import Path
from flow import read,sha,write,need

def paths(r):
    return {'high':r/'assembly/high.blend','base':r/'assembly/base.blend','final':r/'exports/asset.glb'}

def review_version(r):
    src=r/'evidence/inputs.json'
    version=read(src).get('sculpt_review',0) if src.is_file() else 0
    need(type(version) is int and version in (0,1,2,3,4),'Unknown sculpt_review version')
    return version

def section_plan(path):
    """Match check_relief.py's JSON rules before committing the v3 baseline."""
    def unique(pairs):
        obj={}
        for key,value in pairs:
            need(key not in obj,'Repeated sculpt-plan.json field: '+key)
            obj[key]=value
        return obj
    def invalid(value):
        raise SystemExit('Invalid sculpt-plan.json number: '+value)
    data=json.loads(path.read_text(encoding='utf-8-sig'),object_pairs_hook=unique,parse_constant=invalid)
    items=data.get('sections') if isinstance(data,dict) else None
    need(isinstance(items,list) and all(isinstance(t,dict) and isinstance(t.get('id'),str) for t in items),
         'Use a list of named sections in sculpt-plan.json')
    return items

def layer_tools():
    helper=Path(__file__).resolve().parents[1]/'modules/sculpt/scripts'
    need((helper/'measure_layers.py').is_file(),'Restore bundled modules/sculpt/scripts/measure_layers.py')
    if str(helper) not in sys.path:sys.path.insert(0,str(helper))
    import measure_layers
    return measure_layers

def validate_section(section,layered=False):
    """Check each effective station like check_relief.measure, without Blender or a mesh."""
    local={'normal','across','span_m','reach_m','samples','height_m','width_m','max_offset_m','note'}
    label='Section '+section['id']
    unknown=set(section)-local-{'id','object','reference_object','centers_m'}
    if layered:unknown.discard('layer')
    need(not unknown,label+' has unknown fields '+str(sorted(unknown)))
    obj=section.get('object')
    ref=section.get('reference_object')
    need(isinstance(obj,str) and obj.strip(),label+' needs a target object')
    need(ref is None or (isinstance(ref,str) and ref.strip() and ref!=obj),
         label+' needs a distinct reference_object')
    centers=section.get('centers_m')
    need(isinstance(centers,list) and len(centers)>=3,label+' needs at least three centers_m')

    def finite(x):
        return type(x) in (float,int) and math.isfinite(x)
    def coords(key,value,n=3):
        need(isinstance(value,list) and len(value)==n and all(map(finite,value)),
             where+key+' needs '+str(n)+' finite numbers')
        return value
    def unit(key):
        v=coords(key,opts.get(key))
        length=math.hypot(*v)
        need(1e-12<length<math.inf,where+key+' needs a nonzero direction')
        return [x/length for x in v]

    planes=[]
    for i,item in enumerate(centers):
        where=f'{label} centers_m[{i}] '
        opts=section
        if isinstance(item,dict):
            need(set(item)<=local|({'center_m','layer'} if layered else {'center_m'}),where+'has unknown overrides')
            opts=section|item
            item=item.get('center_m')
        point=coords('center_m',item)
        x,y,z=unit('across')
        a,b,c=unit('normal')
        cross=(y*c-z*b,z*a-x*c,x*b-y*a)
        length=math.hypot(*cross)
        need(length>1e-4,where+'normal and across must be independent')
        tangent=[v/length for v in cross]
        span,reach=opts.get('span_m'),opts.get('reach_m')
        need(finite(span) and span>0 and finite(reach) and reach>0,where+'needs positive span_m and reach_m')
        offset=opts.get('max_offset_m',span/4)
        need(finite(offset) and 0<=offset<span/2,where+'max_offset_m must be in [0, span_m/2)')
        samples=opts.get('samples',129)
        need(type(samples) is int and 17<=samples<=8193 and samples%2,where+'samples must be odd, 17 to 8193')
        lo,hi=coords('height_m',opts.get('height_m'),2)
        need(lo<=hi and (lo>0 or hi<0),where+'height_m needs an ordered, strictly signed range')
        lo,hi=coords('width_m',opts.get('width_m'),2)
        step=span/(samples-1)
        need(0<lo<=hi<=span,where+'width_m needs a positive ordered range within span_m')
        need(lo>=2*step,where+'increase samples to resolve the minimum width_m')
        for prev,axis,spacing in planes:
            tolerance=.25*min(spacing,step)
            need(math.dist(point,prev)>tolerance,where+'duplicate center')
            if abs(sum(u*v for u,v in zip(tangent,axis)))>=.999999:
                gap=sum((u-v)*t for u,v,t in zip(point,prev,tangent))
                need(abs(gap)>tolerance,where+'repeated cross-section plane')
        planes.append((point,tangent,step))

def spec(r,rows):
    e=r/'evidence'
    version=review_version(r)
    fresh=version>0
    refs=e/'sculpt-plan.json'
    if not fresh and not any('sculpt' in row for row in rows) and not refs.exists() and not (e/'sculpt-forms.json').exists():
        return None
    marks={}; decisions={}
    for row in rows:
        s=row.get('sculpt')
        keys=({'basis','retain','bake','forms','mode'},) if version>=3 else ({'basis','retain','bake'},{'basis','retain','bake','forms'})
        need(isinstance(s,dict) and set(s) in keys and isinstance(s['basis'],str) and s['basis'].strip(),
             row['id']+' needs sculpt '+('{mode,basis,retain,bake,forms}' if version>=3 else '{basis,retain,bake}')+'. Give the design basis for smooth regions too.')
        if version>=3:
            mode=s['mode']
            need(mode in ('surface','volume','relief'),row['id']+' needs sculpt.mode surface, volume or relief')
            need(s['basis'].strip().lower() not in ('-','...','…','ok','todo','pass','待补','待定','无','通过'),
                 row['id']+' needs a concrete rationale')
            need(isinstance(s['forms'],list) and bool(s['forms'])==(mode!='surface'),
                 row['id']+' needs paired forms for volume/relief and none for surface')
            need(bool(s['retain'] or s['bake'])==(mode=='relief'),
                 row['id']+' needs measured sections for relief only')
        decisions[row['id']]=s
        for key in ('retain','bake'):
            need(isinstance(s[key],list),'Sculpt lists must contain section IDs')
            for n in s[key]:
                need(isinstance(n,str) and n.strip() and n not in marks,'Missing or duplicate section id')
                marks[n]=key
    if not marks:
        need(not refs.exists(),'Unclaimed sculpt plan. Link each section.')
        return decisions,[],[]
    need(refs.is_file(),'Measure the real mesh with evidence/sculpt-plan.json')
    items=section_plan(refs) if version>=3 else read(refs)['sections']
    need(isinstance(items,list) and len(items)==len(marks) and {t['id'] for t in items}==set(marks),'Sculpt IDs differ from the checked regions')
    keep=[t for t in items if marks[t['id']]=='retain']
    for t in items:
        if version>=3:
            validate_section(t,version>=4)
            if version>=4:
                try:layer_tools().validate(t)
                except ValueError as ex:raise SystemExit(str(ex)) from ex
        else:need(len(t['centers_m'])>=3 and t['object'].strip(),'Assign start/middle/end sections and target mesh')
    if version>=4:
        tools=layer_tools()
        try:tools.coverage(decisions,items,read(refs).get('unmeasured',{}))
        except ValueError as ex:raise SystemExit(str(ex)) from ex
    for t in keep:
        need(not t.get('reference_object'),'Use direct profiles for retained details. The reference-only base must not ship in GLB.')
    return decisions,items,keep

def active(r):
    return spec(r,read(r/'evidence/reference-pairs.json')['regions'])

def form_plan(r,rows):
    e=r/'evidence'
    plan=e/'sculpt-forms.json'
    version=review_version(r)
    required=version>=2 or plan.is_file() or any('forms' in row.get('sculpt',{}) for row in rows)
    if not required:return None
    linked=set()
    for row in rows:
        s=row['sculpt']
        views=s.get('forms')
        need(isinstance(views,list) and len(set(views))==len(views) and all(isinstance(v,str) and v for v in views),'Define forms per region')
        if s['retain'] or s['bake']:need(views,'Cannot accept isolated stroke measurements. Add structural views')
        linked.update(views)
    if not linked:
        need(not plan.exists(),'Unclaimed form plan')
        return None
    need(plan.is_file(),'Plan the calibrated structural views first')
    data=read(plan)
    helper=Path(__file__).resolve().parents[1]/'modules/sculpt/scripts'
    if str(helper) not in sys.path:sys.path.insert(0,str(helper))
    from substrate import materials
    from compare_forms import limits_for
    materials(data)
    byid={v['id']:v for v in data['views']}
    need(len(byid)==len(data['views']) and linked==set(byid),'Link every structural view once in the plan')
    for entry in ('candidate','cloud'):
        cfg=data[entry]
        need(len(cfg.get('center_m',[]))==3 and cfg.get('scale',0)>0,'Freeze scale and center in the rotated frame before rebuilding')
    for v in byid.values():
        need(v.get('basis','').strip(),'Record structural intent for '+v['id'])
        for phase in (None,'primary','secondary'):
            try:limits_for(v,phase,explicit=version>=3)
            except ValueError as exc:raise SystemExit(str(exc)) from exc
    for row in rows:
        ids=row['sculpt']['forms']
        if not ids:continue
        poses=[byid[n] for n in ids]
        roles={v['role'] for v in poses}
        need('art' in roles and roles.intersection({'end','oblique','side','reverse'}),'Require original view and a second revealing angle for '+row['id'])
        def angle(a,b):
            denom=math.hypot(*a)*math.hypot(*b)
            return sum(x*y for x,y in zip(a,b))/denom if denom else 1
        need(any(angle(a['view'],b['view'])<.94 and (version<3 or set(a['materials']) & set(b['materials']))
                 for a in poses if a['role']=='art' for b in poses if b['role'] in ('end','oblique','side','reverse')),
             'Use a distinct second camera observing the same material')
        if version>=3 and row['sculpt']['mode']=='relief':
            visible={obj for a in poses if a['role']=='art'
                     for b in poses if b['role'] in ('end','oblique','side','reverse') and angle(a['view'],b['view'])<.94
                     for name in set(a['materials']) & set(b['materials']) for obj in data['materials'][name]['objects']}
            sections={item['id']:item for item in read(e/'sculpt-plan.json')['sections']}
            for key in row['sculpt']['retain']+row['sculpt']['bake']:
                need(sections[key]['object'] in visible,'Section target missing in region material groups: '+key)
    return plan

def compare_forms(r,rows,blender,stage):
    plan=form_plan(r,rows)
    if not plan:return
    from sculpt_phases import signed
    signed(r,'secondary')
    import assembly_delta
    if stage=='shape':assembly_delta.link(r,'fine',blender)
    assembly_delta.link(r,'fine')
    tool=Path(__file__).resolve().parents[1]/'modules/sculpt/scripts/compare_forms.py'
    need(tool.is_file(),'Missing bundled modules/sculpt/scripts/compare_forms.py')
    for key in (('high','base') if stage=='shape' else ('final',)):
        src=paths(r)[key]
        need(src.is_file(),'Missing structural comparison source '+str(src))
        out=r/'evidence'/('forms-'+key)
        args=[str(blender),'-b','--factory-startup','--disable-autoexec']
        if key!='final':args.append(str(src))
        args+=['--python-exit-code','1','-P',str(tool),'--',str(plan),str(r/'source-models/mesh.glb'),str(src) if key=='final' else '@open',str(out)]
        status=subprocess.run(args,cwd=r,env={k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')})
        need(status.returncode==0,'Compare the actual forms in '+str(out)+' before proceeding. Correct registration or volume, then remeasure.')

def bind_forms(r,rows,level,layers,meta):
    plan=form_plan(r,rows)
    if not plan:return
    layers[0]['sculpt']['forms_sha256']=sha(plan)
    meta['forms']={}
    if not level:return
    from sculpt_phases import signed
    meta['phases']=layers[1]['volume_phases']=signed(r,'secondary')
    import assembly_delta
    integrity=assembly_delta.link(r,'fine')
    if integrity:layers[1]['assembly/fine']=meta['assembly_fine']=integrity
    if review_version(r)>=3:
        for phase in ('primary','secondary'):
            record=read(r/'evidence'/('forms-'+phase)/'forms.json')
            targets={v['id']:v[phase+'_limits'] for v in read(plan)['views']}
            need(record.get('criteria')==targets and all(not result['out_of_band'] for result in record['views'].values()),
                 'Remeasure with phase criteria: '+phase)
    cloud=sha(r/'source-models/mesh.glb')
    for key in (('high','base') if level==1 else ('high','base','final')):
        folder=r/'evidence'/('forms-'+key)
        out=folder/'forms.json'
        need(out.is_file() and (folder/'depth.npz').is_file(),'Run sculpt_gate.py before accepting structural views: '+key)
        report=read(out)
        need(report['plan_sha256']==sha(plan) and report['candidate']['sha256']==sha(paths(r)[key]) and
             report['cloud']['sha256']==cloud and report['depth_sha256']==sha(folder/'depth.npz'),'Stale form captures: '+key)
        need(report['passed'] is True and set(report['views'])=={v['id'] for v in read(plan)['views']} and all(not v['out_of_band'] for v in report['views'].values()),'Unresolved structural discrepancy: '+key)
        layers[2 if key=='final' else 1]['forms/'+key]=meta['forms'][key]=sha(out)

def execute(r,blender,stage):
    specdata=active(r)
    if not specdata:return
    compare_forms(r,read(r/'evidence/reference-pairs.json')['regions'],blender,stage)
    if not specdata[1]:return
    if stage=='shape' and review_version(r)>=4:layer_tools().link(r,'fine',blender)
    e=r/'evidence'
    _,items,keep=specdata
    tool=Path(__file__).resolve().parents[1]/'modules/sculpt/scripts/check_relief.py'
    need(tool.is_file(),'Missing bundled modules/sculpt/scripts/check_relief.py')
    if keep:write(e/'sculpt-retained.json',dict(sections=keep))
    for key in (('high','base') if stage=='shape' else ('final',)):
        if key!='high' and not keep:continue
        src=paths(r)[key]
        need(src.is_file(),'Missing sculpt asset '+str(src))
        plan=e/('sculpt-plan.json' if key=='high' else 'sculpt-retained.json')
        out=e/('sculpt-'+key+'.json')
        args=[str(blender),'-b','--factory-startup','--disable-autoexec']
        if key!='final':args.append(str(src))
        args+=['--python-exit-code','1','-P',str(tool),'--',str(plan),str(out)]
        if key=='final':args.append(str(src))
        result=subprocess.run(args,cwd=r,env={k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')})
        need(result.returncode==0,'Inspect '+str(out)+' and revise mesh or registration. Do not relax the target.')

def check_clay(value,region,version):
    if version<3:
        need(isinstance(value,str) and bool(value.strip()),'Record a clay and grazing-light assessment: '+region)
        return
    fields=('reference','planes','flow','contact','review')
    need(isinstance(value,dict) and value.get('accepted') is True,
         'Inspect clay under grazing light and repair before accepting: '+region)
    answers=[]
    for key in fields:
        answer=value.get(key)
        need(isinstance(answer,str) and answer.strip().lower() not in
             ('','-','...','…','ok','todo','pass','待补','待定','无','通过'),
             'Missing sculpt_check.'+key+' for '+region)
        answers.append(answer.strip().casefold())
    need(len(set(answers))==len(answers),'Record separate clay observations for '+region)

def bind(r,rows,level,report,layers):
    s=spec(r,rows)
    if not s:return
    e=r/'evidence'
    decisions,items,keep=s
    meta=report['sculpt']={'decisions':decisions,'sections':len(items),'retained':len(keep)}
    layers[0]['sculpt']={'regions':decisions}
    bind_forms(r,rows,level,layers,meta)
    if items:layers[0]['sculpt']['plan_sha256']=sha(e/'sculpt-plan.json')
    elif 'forms' not in meta:return
    if not level:return
    if items and review_version(r)>=4:
        meta['measurements']={}
        for phase in ('secondary','fine'):
            token=layer_tools().link(r,phase)
            if token:layers[1]['layers/'+phase]=meta['measurements'][phase]=token
    for key in ('high','base','final'):
        if not items or (key!='high' and not keep) or (key=='final' and level<2):continue
        src=paths(r)[key]
        plan=e/('sculpt-plan.json' if key=='high' else 'sculpt-retained.json')
        result=e/('sculpt-'+key+'.json')
        need(src.is_file() and result.is_file() and plan.is_file(), 'Run sculpt_gate.py PROJECT --stage '+('final' if key=='final' else 'shape')+' --blender BLENDER before signing '+key)
        check=read(result)
        target=items if key=='high' else keep
        need(read(plan)['sections']==target and check['plan_sha256']==sha(plan) and check['passed'] is True and
             check['glb_sha256' if key=='final' else 'blend_sha256']==sha(src),'Stale sculpt evidence '+key)
        need([v['id'] for v in check['sections']]==[t['id'] for t in target],'Incomplete sculpt measurements')
        for v,t in zip(check['sections'],target):
            need(v['object']==t['object'] and v['passed'] is True and len(v['profiles'])==len(t['centers_m']) and all(p['passed'] is True for p in v['profiles']),'Sculpt section failed '+t['id'])
        layers[2 if key=='final' else 1]['sculpt/'+key]=meta[key]=sha(result)
    for row in rows:
        if not row['sculpt']['retain'] and not row['sculpt']['bake'] and not row['sculpt'].get('forms'):continue
        value=row.get('sculpt_check')
        check_clay(value,row['id'],review_version(r))
        layers[1]['clay/'+row['id']]=value
        if level==2 and row['sculpt']['bake']:
            review=row.get('bake_check')
            need(isinstance(review,str) and bool(review.strip()),'Review the baked normal on/off and low silhouette: '+row['id'])
            layers[2]['bake/'+row['id']]=review
    meta['scope']='View and section results only cover declared targets. Only retained section IDs are probed on base and GLB. Baked appearance and light sweeps require visual review.'

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('project',type=Path)
    p.add_argument('--stage',choices=['shape','final'],required=True)
    p.add_argument('--blender',default='blender')
    a=p.parse_args()
    execute(a.project.resolve(),a.blender,a.stage)
