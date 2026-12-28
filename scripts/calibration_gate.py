"""Lock reference evidence and evaluate measurements from static deliverables."""
import math
from pathlib import Path
from PIL import ImageStat
from flow import need, sha, read, write

def bounded(box, area):
    return (isinstance(box,list) and len(box)==4 and all(type(x) is int for x in box)
            and area[0]<=box[0]<box[2]<=area[2] and area[1]<=box[1]<box[3]<=area[3])

def finite(x):
    return type(x) in (int,float) and math.isfinite(x)

def control(row, drawing, text):
    # Record the observed colour separately from the de-lit target. Never use a whole atlas median.
    key=row['id']
    c=row.get('calibration')
    need(isinstance(c,dict),key+' missing calibration')
    for k in ('section','material','extent','protect','tone_basis','depth_basis'):
        text(c,k)
    need(bounded(c.get('clean'),row['art_box']),key+' choose a clean patch in the marked region')
    levels=c.get('relief_um')
    need(isinstance(levels,list) and levels and all(finite(x) for x in levels),key+' missing signed relief levels')
    need(len(set(levels))==len(levels),key+' duplicated relief depths')
    for feature in c.get('effects',[]):
        for field in ('kind','body','boundary','micro','attachment'):
            text(feature,field)
        need(bounded(feature.get('box'),row['art_box']),key+' effect outside original region')
        need(len({feature[i] for i in ('body','boundary','micro')})==3,key+' duplicated layer')
        if feature.get('relief',True):
            need(len(levels)>=2 and any(levels),key+' distinguish relief amplitudes')
    names=c.get('wear_fields',[])
    need(isinstance(names,list) and len(set(names))==len(names) and all(isinstance(n,str) and n.strip() for n in names),key+' invalid wear field IDs')
    if any(f.get('kind')=='directional_wear' for f in c.get('effects',[])):
        need(names or (c.get('method')=='manual' and c.get('limitation')),key+' measure wear as a region or document missing support')
    mode=c.get('method')
    need(mode in ('static','manual'),key+' use static or manual')
    if mode=='manual':text(c,'limitation')
    ids=c.get('profiles',[])
    need(isinstance(ids,list) and len(ids)==len(set(ids)),key+' profile IDs')
    if c.get('straight_chamfer') is True:
        need(ids or (mode=='manual' and c.get('limitation')), key+' measure both chamfer boundaries')
    return dict(plan=c, art_median=ImageStat.Stat(drawing.crop(c['clean'])).median)

def compare(root,rows,inside,art,level,report,layers):
    import sys
    e=root/'evidence'
    scripts=Path(__file__).resolve().parents[1]/'modules/materials'/'scripts'
    if str(scripts) not in sys.path:sys.path.insert(0,str(scripts))
    wanted={p for r in rows for p in r['calibration'].get('profiles',[])}
    static={r['id']:r for r in rows if r['calibration']['method']=='static'}
    if wanted:
        path=inside('evidence/profiles.json')
        plan=read(path)
        need(wanted=={v['id'] for v in plan['profiles']},'Link all declared profile IDs')
        layers[0]['profiles']=sha(path)
        if level==2:
            from audit_profile import audit
            stats=audit(inside('exports/asset.glb'),path,scripts if (scripts/'audit_coplanar.py').exists() else None)
            write(e/'profile-result.json',stats)
            need(stats['sha256']==report['asset_sha256'] and stats['passed'],'Measured chamfer failed. Return to the section and re-bake')
            report['profiles']={p['id']:[p.get('min_px'),p.get('max_px')] for p in stats['profiles']}
            layers[2]['profile_result']=sha(e/'profile-result.json')
    if static:
        path=inside('evidence/probes.json')
        spec=read(path)
        need(set(static)=={p['region'] for p in spec['probes']},'Every static region needs a clean material probe')
        for p in spec['probes']:
            need(bounded(p.get('box'),static[p['region']]['art_box']),'Probe outside original region')
            need('span_range' in p and 0 < p.get('min_coverage',.8)<=1, 'Lock contrast spread and visible area')
            need(0<p['max_error']<255 and len(p['target_rgb'])==3 and all(finite(v) and 0<=v<=255 for v in p['target_rgb']),'Declare de-lit RGB and tolerance')
        layers[0]['probes']=sha(path)
        if level==2:
            import probe_surface
            stats=probe_surface.run(inside('exports/asset.glb'),art,path)
            write(e/'probes-result.json',stats)
            need(stats['sha256']==report['asset_sha256'] and stats['art_sha256']==report['art_sha256'] and stats['passed'],'Check visibility, pigment and tone spread per patch. Review probes-result.json')
            layers[2]['probe_result']=sha(e/'probes-result.json')
            report['probe_count']=len(stats['probes'])
    if (e/'marks.json').exists():
        path=inside('evidence/marks.json')
        marks=read(path)
        need(marks.get('marks') and len({m['id'] for m in marks['marks']})==len(marks['marks']),'Declare unique local marks')
        if static:need(marks['camera']==spec['camera'],'Lighting and mark probes require the same camera')
        layers[0]['marks']=sha(path)
        if level==2:
            from check_marks import audit
            stats=audit(inside('exports/asset.glb'),art,path)
            write(e/'marks-result.json',stats)
            need(stats['sha256']==report['asset_sha256'] and stats['art_sha256']==report['art_sha256'] and stats['passed'],'Local mark shifted, overfilled or missing. Check marks-result.json')
            layers[2]['mark_result']=sha(e/'marks-result.json')
            report['mark_count']=len(stats['marks'])
    links=[(n,r['id']) for r in rows for n in r['calibration'].get('wear_fields',[])]
    if links or (e/'wear.json').exists():
        import audit_wear
        path=inside('evidence/wear.json')
        wear=read(path)
        ids=audit_wear.verify(wear)
        need(len(ids)==len(links) and set(links)=={(ev['id'],ev['region']) for ev in wear['events']},'Link every wear field to its reviewed region')
        need(wear['camera']['size']==report['art_size'],'Incorrect wear camera resolution')
        if static:need(wear['camera']==spec['camera'],'Use the reviewed camera for pigment and wear')
        layers[0]['wear']=sha(path)
        scans={}
        for ev in wear['events']:
            key=ev['region']
            box=next(r['art_box'] for r in rows if r['id']==key)
            need(bounded(ev['art_box'],box) and all(bounded(s['art_box'],box) and bounded(s['box'],box) for s in ev['strips']),key+' wear sample outside reviewed area')
            img=inside(Path('evidence')/ev['cloud_view'])
            need(img.is_relative_to(e.resolve()),'Use local cloud evidence')
            ref=layers[0]['regions'][key]
            need(sha(img)==ref['view'],key+' lock wear to the reviewed V2Fun view')
            audit_wear.reference_fields(art,img,ev)
            from scan_wear import scan
            from wear_field import patch
            scans[ev['id']]=scan(patch(art,ev['art_box']),patch(img,ev['cloud_box']),ev['axis'],ev['tone_limits'])
        write(e/'wear-candidates.json',dict(plan_sha256=sha(path),art_sha256=sha(art),cloud_sha256=report['cloud_sha256'],events=scans))
        if level==2:
            wr=audit_wear.audit(inside('exports/asset.glb'),art,path)
            write(e/'wear-result.json',wr)
            need(wr['sha256']==report['asset_sha256'] and wr['art_sha256']==report['art_sha256'] and wr['passed'],'Wear receiver, scale, contrast or clean reserve failed. Inspect wear-result.json')
            layers[2]['wear_result']=sha(e/'wear-result.json')
            report['wear_fields']=sorted(ids)
    for row in rows:
        if row['calibration']['method']!='manual':continue
        for index,key in [(1,'section_test'),(2,'colour_test')]:
            if level<index:continue
            rec=row.get(key,{})
            limits=rec.get('range',[])
            need(len(limits)==2 and all(finite(n) for n in limits) and finite(rec.get('value')) and limits[0]<=rec['value']<=limits[1] and str(rec.get('metric','')).strip(),row['id']+' missing or failed manual measurement '+key)
            layers[index][row['id']].append(rec)
