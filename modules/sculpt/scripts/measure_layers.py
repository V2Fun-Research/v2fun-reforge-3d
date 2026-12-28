"""Measure signed cross-section changes between saved Blender stages. No vertex correspondence required."""
from pathlib import Path
import hashlib,json,math,sys,os,subprocess

def need(ok,message):
    if not ok:raise ValueError(message)

def sha(path):
    with Path(path).open('rb') as f:
        h=hashlib.sha256()
        for part in iter(lambda:f.read(1048576),b''):h.update(part)
        return h.hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def validate(sec):
    s=sec.get('layer')
    prefix=str(sec.get('id','?'))+' / layer: '
    allowed={'stage','basis','profile','source_object','target_object','height_m','width_m','min_faces','max_flank_m','min_final_faces'}
    need(isinstance(s,dict) and set(s)<=allowed,prefix+'specify a layer for each measured feature')
    need(s.get('stage') in ('secondary','fine'),prefix+'choose secondary or fine')
    need(isinstance(s.get('basis'),str) and s['basis'].strip().lower() not in ('','ok','-','待定','…','todo','待补','无','通过','pass','...'),prefix+'locate the feature on the reference')
    kind=s.get('profile','curved')
    need(kind in ('curved','faceted'),prefix+'use curved or faceted')
    for name in ('source_object','target_object'):
        if name in s:need(isinstance(s[name],str) and s[name].strip(),prefix+name)
    if s['stage']=='fine':need(s.get('target_object',sec['object'])==sec['object'],prefix+'fine target must be the measured high mesh')
    def number(x):return type(x) in (int,float) and math.isfinite(x)
    for j,item in enumerate(sec['centers_m']):
        point=item if isinstance(item,dict) else {}
        override=point.get('layer',{})
        need(isinstance(override,dict) and set(override)<={'height_m','width_m','min_faces','max_flank_m','min_final_faces'},prefix+'unknown per-station settings')
        opts=s|override
        msg=prefix+str(j)+' '
        for key in ('height_m','width_m'):
            a=opts.get(key)
            need(isinstance(a,list) and len(a)==2 and all(map(number,a)) and a[0]<=a[1],msg+key)
        h,w=opts['height_m'],opts['width_m']
        span=(sec|point)['span_m'];samples=(sec|point).get('samples',129)
        need(h[0]*h[1]>0,msg+'signed change must exclude zero')
        faces=opts.get('min_faces')
        need(type(faces)==int and faces>=(3 if kind=="curved" else 2),msg+'set a real face budget across the half-height width')
        need(0<w[0]<=w[1]<=span and w[0]*(samples-1)/span>=max(4,faces),msg+'resolve the minimum width with enough rays')
        final=opts.get('min_final_faces',3 if kind=='curved' else 2)
        need(type(final)==int and final>=(3 if kind=='curved' else 2),msg+'insufficient final mesh support')
        final_width=(sec|point)['width_m'][0]
        need(final_width*(samples-1)/span>=final,msg+'increase sampling to verify final mesh support')
        if 'max_flank_m' in opts:need(number(opts['max_flank_m']) and opts['max_flank_m']>=0,msg+'max_flank_m')

def coverage(decisions,items,notes):
    """Address both scales in every measured region, without forcing invented geometry."""
    stages={s['id']:s['layer']['stage'] for s in items}
    need(isinstance(notes,dict),'unmeasured must map region IDs to reasons')
    missing={}
    for key,s in decisions.items():
        if s['mode']!='relief':continue
        remaining={'fine','secondary'}-{stages[i] for i in s['retain']+s['bake']}
        if remaining:missing[key]=remaining
    need(set(notes)==set(missing),'Plan both scales or explain each absent scale in unmeasured for '+str(list(missing)))
    for region,required in missing.items():
        reasons=notes[region]
        need(isinstance(reasons,dict) and set(reasons)==required,'Explain '+str(sorted(required))+' in '+region)
        for v in reasons.values():
            need(isinstance(v,str) and v.strip().lower() not in ('','ok','-','…','...','todo','待补','待定','无','通过','pass'),'Give reference evidence for omissions in '+region)

def paths(root,stage):
    a=root/'assembly';e=root/'evidence'
    return (e/'sculpt-plan.json',a/('primary.blend' if stage=='secondary' else 'secondary.blend'),
            a/('secondary.blend' if stage=='secondary' else 'high.blend'),e/('layers-'+stage+'.json'))

def targets(plan,stage):
    sections=read(plan)['sections']
    for row in sections:validate(row)
    return [s for s in sections if s['layer']['stage']==stage]

def link(root,stage,blender=None):
    """Only v4 jobs with measured features require layer evidence. Previous project locks remain intact."""
    plan,src,dst,out=paths(root,stage)
    info=root/'evidence/inputs.json'
    if not info.is_file() or read(info).get('sculpt_review',0)<4:return None
    if not plan.exists():
        pairs=info.with_name('reference-pairs.json')
        if pairs.exists():
            need(not any(row.get('sculpt',{}).get('mode')=='relief' for row in read(pairs)['regions']),'Missing layer plan')
        return None
    selected=targets(plan,stage)
    if not selected:return None
    if blender:
        root=root.resolve()
        plan,src,dst,out=paths(root,stage)
        env={k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')}
        cmd=[str(blender),'-b','--factory-startup','--disable-autoexec','--python-exit-code','1','-P',str(Path(__file__).resolve()),'--',str(plan),stage,str(src),str(dst),str(out)]
        need(subprocess.run(cmd,env=env,cwd=root).returncode==0,'Repair the '+stage+' layer before continuing. Inspect '+str(out))
    need(out.is_file(),'Missing layer measurements '+str(out))
    report=read(out)
    need(report.get('stage')==stage and report.get('passed') is True and
         all(report.get(k)==sha(f) for k,f in [('plan',plan),('before',src),('after',dst)]),'Stale or failed layer check: '+stage)
    records=report.get('sections',[])
    need([r['id'] for r in records]==[r['id'] for r in selected],'Missing measurements '+stage)
    for r,sec in zip(records,selected):
        need(len(r['profiles'])==len(sec['centers_m']) and all(p.get('passed') is True for p in r['profiles']),'Incomplete layer: '+r['id'])
    return sha(out)

def support(profile,layer,hit,angles,before_angles=None):
    """Check projected normals inside this peak, not off-target slopes or tessellation alone."""
    step=profile['step_m'];half=len(hit)//2
    a,b=profile['half_height_edges_m']
    first=max(0,math.ceil(half+a/step))
    last=min(len(hit)-1,math.floor(half+b/step))
    need(last>first,'Unresolved half-height interval')
    # dz/dx = -dot(n,across)/dot(n,view). Subtract slopes, not angles.
    # Use the same two-bank detrending as the measured incremental relief.
    lo,hi=profile['flank_heights_m']
    trend=(hi-lo)/((len(hit)-1)*step)
    prior=before_angles if before_angles is not None else [0.]*len(hit)
    need(len(prior)==len(angles)==len(hit),'Plan and surface samples do not correspond')
    values=[math.degrees(math.atan(math.tan(math.radians(angles[i]))-
             math.tan(math.radians(prior[i]))-trend)) for i in range(first,last+1)]
    profile['slope_source']='increment' if before_angles is not None else 'surface'
    profile['faces_at_half_height']=len(set(hit[first:last+1]))
    if profile['faces_at_half_height']<layer['min_faces']:
        profile['errors'].append('too few intersected faces. Subdivide locally before sculpting')
    # Resolve shallow relief without magnifying floating-point ripples.
    band=min(2.,max(.1,.25*math.degrees(math.atan2(abs(profile['height_m']),b-a))))
    groups=[]
    for angle in sorted(values):
        if not groups or angle-groups[-1]>=band:groups.append(angle)
    count=len(groups)
    profile['slope_band_deg']=band
    profile['slope_groups']=count
    profile['profile']=layer.get('profile','curved')
    if profile['profile']=='curved' and count<3:
        profile['errors'].append('insufficient changes of slope. Recut on a refined surface or verify an intentional facet against the source')
    y=profile['relief_m'][first:last+1]
    profile['max_slope_deg']=round(math.degrees(math.atan(max(abs(a-b) for a,b in zip(y,y[1:]))/step)),3)

def run(plan,stage,before,after,out):
    import bpy
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    import check_relief as probe
    need(stage in ('secondary','fine') and out.suffix.lower()=='.json' and out.resolve() not in [f.resolve() for f in (before,after,plan)],'Use a separate output report')
    chosen=targets(plan,stage)
    need(chosen,'No features declared in '+stage)
    result=dict(stage=stage,plan=sha(plan),before=sha(before),after=sha(after),sections=[],passed=True)
    need(before.resolve()!=after.resolve(),'Specify distinct files')
    def open_scene(file):
        need(file.suffix.lower()=='.blend' and file.is_file(),'Expected saved blend')
        bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False,use_scripts=False)
        bpy.context.view_layer.update()
        return bpy.context.evaluated_depsgraph_get(),float(bpy.context.scene.unit_settings.scale_length)
    # Cache only a few lists of floating point heights, never a live datablock across file opens.
    dg,unit=open_scene(before)
    reference={}
    for sec in chosen:
        surface=probe.Surface(sec['layer'].get('source_object',sec['object']),dg,unit)
        stations=[]
        for j,item in enumerate(sec['centers_m']):
            opts=sec|(item if isinstance(item,dict) else {})
            n=probe.direction(opts['normal'])
            vec=probe.direction(opts['across']);axis=(vec-vec.dot(n)*n).normalized()
            count=opts.get('samples',129)
            center=probe.vec(item['center_m'] if isinstance(item,dict) else item)
            try:
                heights=surface.sample(center,n,axis,opts['reach_m'],opts['span_m']/(count-1),count)
                stations.append((heights,surface.hit_angles))
            except Exception as ex:
                raise ValueError(f"{sec['id']} / before / {j}: {ex}") from ex
        reference[sec['id']]=stations
    del surface,dg
    dg,unit=open_scene(after)
    class Previous:
        def __init__(self,h):self.h=h
        def sample(self,*args):return self.h
    for sec in chosen:
        spec=sec['layer']; ident=sec['id']
        surface=probe.Surface(spec.get('target_object',sec['object']),dg,unit)
        section=dict(id=ident,stage=stage,object=surface.name,basis=spec['basis'],profiles=[])
        result['sections'].append(section)
        planes=[]
        for j,item in enumerate(sec['centers_m']):
            point=dict(item) if isinstance(item,dict) else {'center_m':item}
            layer=spec|point.pop('layer',{})
            point.update(height_m=layer['height_m'],width_m=layer['width_m'])
            profile=dict(index=j,errors=[],min_faces=layer['min_faces'])
            section['profiles'].append(profile)
            base,prior=reference[ident][j]
            try:
                probe.measure(point,sec,surface,Previous(base),profile,planes)
                if 'max_flank_m' in layer and max(map(abs,profile['flank_heights_m']))>layer['max_flank_m']:
                    profile['errors'].append('protect the quiet flanks or fix registration')
                if profile.get('width_m'):
                    support(profile,layer,surface.hit_faces,surface.hit_angles,prior)
            except Exception as ex:profile['errors'].append(str(ex))
            profile['passed']=not profile['errors']
            if not profile['passed']:
                print(ident,j,profile['errors'])
                result['passed']=False
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')
    print('Layer',stage,out,result['passed'])
    if not result['passed']:raise SystemExit(2)

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    plan,stage,before,after,out=args
    run(Path(plan),stage,Path(before),Path(after),Path(out))
