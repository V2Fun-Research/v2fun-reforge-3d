"""Bind optional custom atlas isolation proofs to the actual project, without relying on the scene name."""
from pathlib import Path
import hashlib,json,re

REQUEST='evidence/ao-response.json'
AUDIT='evidence/ao-isolation.json'

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for part in iter(lambda:f.read(1<<20),b''):h.update(part)
    return h.hexdigest()

def verify(root,model_hash=None,strict=False):
    root=Path(root).resolve()
    def check(ok,msg):
        if not ok:raise ValueError('AO isolation: '+msg)
    def file(name):
        path=root/name
        check(path.is_file() and path.resolve()==path and path.is_relative_to(root),'missing/unsafe '+name)
        return path
    exists=[(root/k).exists() for k in (REQUEST,AUDIT)]
    if not any(exists):return {}
    check(all(exists),'audit both the registered response and its pre-layer comparison')
    raw={k:file(k).read_bytes() for k in (REQUEST,AUDIT)}
    manifest=json.loads(raw[REQUEST].decode('utf-8-sig'))
    audit=json.loads(raw[AUDIT].decode('utf-8-sig'))
    sums={k:hashlib.sha256(v).hexdigest() for k,v in raw.items()}
    check(manifest['schema']=='ao-response-v1' and audit['manifest_sha256']==sums[REQUEST],'stale evidence')
    if model_hash is None:model_hash=digest(file('exports/asset.glb'))
    check(audit['ok'] is True and model_hash==audit['asset_sha256']==manifest['asset_sha256'],'changed model')
    check(all(audit['unchanged'][k] is True for k in ('Color','Normal')),'other PBR layers changed')
    if 'material_choice_sha256' in manifest:
        check(digest(file('evidence/material-choice.json'))==manifest['material_choice_sha256'],'art zone changed')
    if strict:
        check(manifest['algorithm_sha256']==digest(Path(__file__).resolve().parents[1]/'modules/materials/scripts/ao_response.py'),'unreviewed algorithm')
    for k in ('amount','strength'):check(0<=manifest[k]<=1,'invalid layer settings')
    lift=manifest.get('contact_lift',0.)
    check(type(lift) in (int,float) and 0<=lift<=.35,'invalid contact_lift')
    micro=manifest.get('rough_detail')
    if 'rough_detail' in manifest:
        check(isinstance(micro,dict) and micro.get('schema')=='rough-detail-v1','invalid rough detail')
        for k,cap in [('span',.5),('strength',1.)]:
            check(type(micro.get(k)) in (int,float) and 0<=micro[k]<=cap,'invalid micro '+k)
        if strict:
            for field,script in [('algorithm','rough_detail'),('capture','rough_capture')]:
                check(micro[field+'_sha256']==digest(Path(__file__).resolve().parents[1]/'modules/materials/scripts'/(script+'.py')),'changed '+script)
    entries=manifest['controls']
    check(entries and set(entries)==set(audit['materials']),'coverage differs from audit')
    controls=set()
    for name,rec in entries.items():
        p=rec['control']
        check(p.startswith('Textures/Controls/') and p.endswith('_AO_Layer.png') and p.casefold() not in controls,'invalid control')
        controls.add(p.casefold())
        sums[p]=digest(file(p))
        check(sums[p]==rec['sha256'],'stale control '+name)
        result=audit['materials'][name]
        if micro is None:check(not ({'detail','nodes'}&rec.keys()) and 'rough_detail' not in result,'missing detail metadata')
        else:
            ev=result['rough_detail']
            check(ev['ok'] is True and ev['max_p50_drift_codes']==0 and ev['nodes']>0 and ev['texels']>0 and ev['zones']>=ev['nodes'],'unproven centre ranks')
            check(0<=ev['changed']==ev['raised']+ev['lowered']<=ev['texels']<=result['pixels'],'inconsistent coverage')
            if micro['strength']*micro['span']==0:check(ev['changed']==0,'disabled detail changed')
            for fld,sfx in [('detail','_Rough_Detail.png'),('nodes','_Rough_Nodes.png')]:
                key=rec[fld]
                check(key.startswith('Textures/Controls/') and key.endswith(sfx) and key.casefold() not in controls,'unsafe detail control')
                controls.add(key.casefold())
                sums[key]=digest(file(key))
                check(sums[key]==rec[fld+'_sha256'],'stale '+fld)
        check(result['ok'] is True and result['pixels']>0 and re.fullmatch('[a-f0-9]{64}',result['prior_orm_sha256']),'missing baseline')
        for key in ('outside_changed','off_mismatch','metal_changed','prior_mismatch','white_changed'):
            check(result[key]==0,'leaked '+key+' on '+name)
        if manifest['strength']==0:check(result['more_rough']==result['less_rough']==0,'disabled roughness changed')
        if manifest['amount']==0:check(result['ao_darker']==result['ao_lighter']==0,'disabled AO grade changed')
    return sums
