"""Rank from a reviewed art region, then compile only explicitly selected layers. Local files, no network."""
from pathlib import Path
import re
import numpy as np
from PIL import Image
import argparse,json,sys,hashlib,subprocess,shutil,math
import basecolor_layers as bc
import surface_detail as sd
import surface_weave as sw
import procedural
import cc0_library
from study_maps import metrics
HERE=Path(__file__).resolve().parent
LIB=HERE.parent/'assets'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False),encoding='utf-8')
def check(x,m):
    if not x:raise ValueError(m)
def stain_intent(spec):
    """A descriptive mention can rank options. Only explicit layers can paint."""
    text=' '.join([spec.get('surface',''),spec.get('evidence',''),*spec.get('tags',[])]).lower()
    allow=spec.get('allow_blood')
    check(allow is None or type(allow) is bool,'allow_blood must be a boolean')
    if allow is False:return False
    no=re.search(r'(?:不应|不加|不需|不要|不能|禁止|不得|避免|去掉|移除|清除|没有|无需|不含|不允许|未见|拒绝)[^，。；,;.\n]{0,10}血|无(?:任何|可见|明显|干|新鲜|多余的)?血|血(?:渍|迹|斑|液)?(?:禁止|去除|排除|不加|去掉|不需要)|\b(?:no|not|without|avoid|remove|exclude|never|forbid|don.t)\b[^,.;\n]{0,26}\bblood|\bblood[- ]?free\b',text)
    if no:return False
    if allow is True or re.search(r'血(?:迹|渍|斑|滴|液|痕|丝|块)|(?:干|溅|凝|流|鲜)血|\bblood',text):return True
    return None

def rank(spec,art,lib,assets):
    reason=spec.get('evidence','').strip()
    check(reason and spec.get('surface') and spec.get('boxes'),'Describe the visible surface and the evidence')
    features=[]
    for box in spec['boxes']:
        l,t,r,b=box
        check(0<=l<r-4 and 0<=t<b-4 and r<=art.width and b<=art.height,'Region outside reference or too narrow')
        patch=art.crop(box)
        check(np.asarray(patch.convert('RGBA'))[:,:,3].min()>=245,'Select an opaque region')
        features.append(metrics(patch)[0])
    tone=np.median([x['rgb_median'] for x in features],axis=0).astype(float)
    text=(' '.join([spec['surface'],reason,*spec.get('tags',[])])).lower()
    typ=spec.get('family',[])
    check(isinstance(typ,list) and set(typ).issubset({p['group'] for p in lib}),'Check catalog families')
    candidates=[];masks=[]
    def chroma(x):return x/(np.mean(x)+8)
    for p in lib:
        if typ and p['group'] not in typ:continue
        names=[p['id'],p['en'],p['name']]
        hits=[n for n in names+p['strong'] if len(n)>1 and n.lower() in text]
        weak=[n for n in p['weak'] if len(n)>1 and n.lower() in text]
        sem=10*any(n in hits for n in names)+5*bool(hits)+1.5*bool(weak)
        color=np.array(p['profile'][:3])
        # Tone ratios are tie-breakers only. Never identify a material by darkness.
        color_score=max(0,1-float(np.linalg.norm(chroma(color)-chroma(tone))))
        candidates.append(dict(id=p['id'],name=p['name'],family=p['group'],matches=sorted(set(hits+weak)),score=round(sem+color_score,3)))
    stain=stain_intent(spec)
    for a in assets:
        hits=[x for x in a['tags']+[a['name'],a['id']] if x.lower() in text and x not in ('金属','塑料','布料','表面','木材','纤维','材料','皮革','帆布','玻璃','织带','机械','手指','包边','紧固件','钢材','斧头','铝合金','颜料','五金','肩部','涂层')]
        if a.get('blood') and not stain:continue
        if a['id']=='knurl' and not any(key in text for key in ('knurl','滚花','菱形花纹')):continue
        if hits:masks.append(dict(id=a['id'],hits=hits,guidance=a['rule'],exact=a['name'].lower() in text or a['id'].lower() in text))
    order=sorted(candidates,key=lambda c:-c['score'])
    return dict(surface=spec['surface'],evidence=reason,features=features,top=order[:5],signals=sorted(masks,key=lambda a:(-a['exact'],-len(a['hits'])))[:8],status='review' if any(i['matches'] for i in order) else 'uncertain')
def take(path,base):
    check(Path(path).name==path and path not in ('.','..'),'Only basenames allowed')
    return base/path
# Patterns are swatches. A slot, a unique atlas, or a pattern name cannot locate a physical event.
def local_event(asset):
    return (asset['group'] in {'使用痕迹','沉积与侵蚀','颗粒与残留','油脂与水迹','软体压痕'}
            or asset['id'] in {'chip','oxide','shelf','powder','streak','smear','polish','arc','rub','fray',
                               'tide','wick','splash','finger'})

def location(item,s,asset):
    if 'physical' in item:
        p=item['physical']
        check(isinstance(p,dict) and set(p)<={'mask','normal','normal_gain','source','evidence','metal_target','medium'},
              'Use a physical footprint with evidence and optional tangent detail')
        check(s.get('unique_uv') is True,'Registered footprints require a verified unique destination')
        check(p.get('source') in ('geometry','projection','paint') and isinstance(p.get('evidence'),str)
              and p['evidence'].strip() and p.get('mask'),'Register the physical mask to the receiving surface')
        check(not asset.get('blood') and not set(item)&{'params','finish','zone','coat_metal','stain_tint'},
              'Use a physical mask directly, without a second procedural mask or stain settings')
        check('normal_gain' not in p or p.get('normal'),'Normal gain needs a registered tangent normal')
        check('normal' in p or 'pigment' in item or 'stops' in item or item.get('rough') or 'metal_target' in p,
              'Specify a response for the registered event')
        if 'metal_target' in p:
            check(type(p['metal_target']) in (int,float) and 0<=p['metal_target']<=1
                  and isinstance(p.get('medium'),str) and p['medium'].strip(),
                  'Metallic target needs evidence of changed outer medium')
        return
    zone=item.get('zone') or s.get('zone')
    if local_event(asset):
        check(zone and s.get('single_chart') is True and s.get('unique_uv') is True,
              'Physical event needs a registered physical mask, or a verified single unique chart and explicit zone')
    if asset['id'] in ('print','stripe'):
        check(zone,'Surface event requires a placement mask')
    if asset['mode']!='面内':
        check(zone or s.get('unique_uv') is True,'Local features require a registered location')

def footprint(item,root,w,h,valid,region,normal,metal,opacity,intensity):
    p=item['physical']
    def load(key,mode):
        file=p[key]
        check(isinstance(file,str) and file.strip() and not Path(file).is_absolute(),
              'Use a relative path to a registered PNG')
        path=(root/file).resolve()
        check(path.is_relative_to(root.resolve()) and path.is_file(),'Registered image must be inside the plan directory')
        with Image.open(path) as image:
            check(image.format=='PNG' and image.mode==mode and image.size==(w,h) and 'transparency' not in image.info,
                  'Use an aligned PNG at native resolution. Mask L8, tangent normal RGB8.')
            data=np.asarray(image)
        field=key+'_sha256'
        return data,{field:bc.sha(path)}
    raw,meta=load('mask','L')
    check(raw[valid].min()<raw[valid].max(),'Constant coverage cannot establish the spatial footprint')
    wgt=np.clip((raw.astype('f')/255)*region*opacity*intensity,0,1)
    if 'normal' in p:
        data,digest=load('normal','RGB')
        check(not np.any((data[:,:,2]<128)&(wgt>0)),'Registered normal must point out of the tangent plane (+Y convention)')
        gain=p.get('normal_gain',1)
        check(type(gain) in (float,int) and 0<=gain<=2,'Physical normal strength outside 0..2')
        sd.reorient(normal,sd.decode(data),gain*wgt)
        meta.update(digest)
    if 'metal_target' in p:
        metal+=(p['metal_target']-metal)*(np.rint(wgt*255)/255)
    return wgt,dict(physical={**p,**meta})

def compile_region(name,s,pick,src,out,cfg,root,catalog,assets,node):
    if stain_intent(s) is False:
        check(not s.get('blood_events') and not any(assets.get(l.get('id'),{}).get('blood') for l in s.get('layers',[])),
            'Blood excluded in this region. Remove contradictory events or clarify the region evidence')
    chosen=s['choice']
    check(chosen in catalog,'Unknown library material')
    if chosen not in [x['id'] for x in pick['top']] or pick['status']=='uncertain':
        check(s.get('override_reason'),'Explain the manual choice, '+name)
    check(.5<=s.get('confidence',-1)<=1,'Explicitly review outer surface and assign confidence 0.5..1')
    f=take(s['color'],src);im=Image.open(f);w,h=im.size
    check(im.mode in ('RGB','RGBA') and w*h<=33554432,'Check sRGB map and size')
    old=np.array(im.convert('RGBA'));valid=old[:,:,3]>0
    if s.get('protect'):valid&=bc.mask(s['protect'],w,h,root,False)<.5
    check(valid.any(),'No editable pixels')
    region=bc.mask(s.get('zone'),w,h,root,False)*valid
    if not np.any(region>.05):raise ValueError('Check region mask')
    src_rgb=old[:,:,:3].astype('f')/255
    rgb=bc.lin(src_rgb)
    mr=take(s['orm'],src)
    mr_image=Image.open(mr)
    check(mr_image.mode=='RGB','Use a registered 8-bit RGB data ORM with no auxiliary alpha')
    orig_orm=np.array(mr_image)
    check(orig_orm.shape[:2]==(h,w),'Need registered UV0 RGB ORM of the same size')
    rough=orig_orm[:,:,1].astype('f')/255
    rich=float(s.get('richness',cfg['realism']))
    check(0<=rich<=1,'richness outside 0..1')
    review={'evidence':s['evidence'],'confidence':s['confidence'],'selected':chosen,'source_sha256':bc.sha(f),'source_file':f.name,'roughness_source_sha256':bc.sha(mr),'layers':[],'realism':rich}
    widths=s.get('radii',[2,max(5,min(w,h)*.04)])
    review['before']=bc.metrics(im,widths,valid,False)
    sw.rebalance(rgb,im,region,s,root,review)
    sw.recenter(rgb,region,s,root,review)
    tiling={}
    depth=s.get('color_depth',cfg.get('color_depth',1.27))
    check(0<=depth<=2.5,'Check color_depth')
    def residual(chn):
        mat=sheets[chn]
        a=mat.convert('L') if chn=='color' else mat.getchannel('G')
        rotation=s.get('base_rotation',0)
        check(rotation in (0,90,180,270),'Choose a quarter turn for periodic texture registration')
        if rotation:a=a.transpose({90:Image.Transpose.ROTATE_270,180:Image.Transpose.ROTATE_180,270:Image.Transpose.ROTATE_90}[rotation])
        span=s['span_mm']
        period=s.get('period_mm',catalog[chosen]['span'])
        check(len(span)==2 and min(span)>0 and period>0,'Set texture coverage and motif size in mm')
        # For rectangular CC0 sources period_mm is the physical width after rotation.
        x,y=[max(4,min(4096,round(n*t/d))) for n,d,t in zip((w,h),span,(period,period*a.height/a.width))]
        tiled=np.asarray(a.resize((x,y),Image.Resampling.LANCZOS),dtype='f')
        shift=int(s.get('seed',0))
        tiling.update(rot=rotation,size=(x,y,w,h,shift))
        tiled=tiled[(np.arange(h)+shift)%y,:][:,(np.arange(w)+3*shift)%x]
        return np.clip((tiled-tiled.mean())/max(4,float(tiled.std())),-2.75,2.75)
    projected=any('physical' in l for l in s.get('layers',[]))
    c,r=s.get('base_variation',[0.,0.] if projected else [.035,.013])
    check(0<=c<=.3 and 0<=r<=.18,'Check base residuals')
    normal_name,prior,nhash=sd.primary(s,src,f,w,h)
    gain=s.get('base_normal_gain',0. if projected else (.27 if nhash else .63))
    if 'cc0_id' in s:
        check(c or r or gain, 'Choose at least one active channel for the CC0 detail layer')
        check(s.get('period_mm',0)>0 and str(s.get('cc0_reason','')).strip(), 'Record the surface scale and reason for the CC0 choice')
        item=cc0_library.lookup(s['cc0_id'],kind='pbr')
        sheets={}
        for key,channel in [('color','Color'),('orm','Roughness'),('normal','NormalGL')]:
            entry=item['channels'][channel]
            with Image.open(cc0_library.ROOT/entry['path'],formats=['JPEG']) as img:
                sheets[key]=img.convert('RGB')
        review['cc0']={'id':item['id'],'source':item['asset'],'license':item['license'],
                       'reason':s['cc0_reason'],'period_mm':s['period_mm']}
    else:
        sheets=procedural.material(chosen,node) if c or r or gain else {}
    if c or gain:rgb*=np.exp2((region*residual('color')*c*depth*(.45+.55*rich))[:,:,None])
    if r:rough+=region*residual('orm')*r*(.25+.75*rich)
    if 'tint_srgb' in s:
        check(len(s['tint_srgb'])==3 and all(0<=v<=255 for v in s['tint_srgb']),'Check color')
        center=np.median(src_rgb[region>.05],axis=0)
        tint_gain=np.clip(bc.lin(np.array(s['tint_srgb'],dtype='f')/255)/np.maximum(.001,bc.lin(center)),.45,2.2)
        rgb*=1+region[:,:,None]*(tint_gain-1)
    normal=sd.decode(prior)
    review.update(base_variation=[c,r],registered_events=projected)
    sw.weave(rgb,normal,rough,region,s,root,review)
    if gain:sd.base_layer(sheets['normal'],tiling,gain,normal,region)
    metal=orig_orm[:,:,2].astype('f')/255
    sd.tint(rgb,s,rich,depth,region)
    review.update(source_normal_sha256=nhash,base_normal_gain=gain,variation_bands=s.get('variation_bands',[]),color_depth=depth,palette=[])
    baseline=float(np.median(np.mean(rgb[region>.05],axis=1)))
    for tone in s.get('palette',[]):
        check(tone.get('cause') and tone.get('zone') and set(tone)=={'zone','cause','stops'},'Anchor large color shifts to evidence and a registered area')
        shift=np.asarray(tone['stops'],dtype='f')
        check(shift.shape==(3,) and abs(shift).max()<=1,'Check regional color shift')
        wt=region*bc.mask(tone['zone'],w,h,root,False)
        check(wt.max()>.01,'Empty tint mask')
        rgb*=np.exp2(wt[:,:,None]*shift*depth)
        review['palette'].append(dict(**tone,mean_weight=float(wt[valid].mean())))
    physical_metal=any(isinstance(l.get('physical'),dict) and 'metal_target' in l['physical'] for l in s.get('layers',[]))
    if physical_metal:
        # Archive the actual unmodified input so the response auditor can replay every layer.
        snapshot=out/'coverage'/(review['roughness_source_sha256']+'-source-orm.png')
        if not snapshot.exists():shutil.copyfile(mr,snapshot)
        check(bc.sha(snapshot)==review['roughness_source_sha256'],'Source ORM snapshot conflict')
        review['metal_source']=snapshot.name
    used={}
    generated=sw.stain_layers(s)
    if generated:review['blood_events']=s['blood_events']
    for j,item in enumerate([*s.get('layers',[]), *generated]):
        ident=item['id']
        check(ident in assets and item.get('cause'),'Each layer needs a library id and a visible cause')
        check(set(item)<=set('id params cause zone rough opacity stops pigment intensity finish stain_tint coat_metal physical'.split()),'Unsupported layer setting')
        location(item,s,assets[ident])
        key=hashlib.sha256((name+str(j)).encode()).hexdigest()[:14]
        opacity=float(item.get('opacity',1));intensity=float(item.get('intensity',1))
        check(0<opacity<=1 and 0<intensity<=2,'Layer opacity or intensity outside range')
        if 'physical' in item:
            params,props={},{}
            weight,props_info=footprint(item,root,w,h,valid,region,normal,metal,opacity,intensity)
            save(out/'coverage'/(key+'.json'),props_info)
        else:
            params=dict(item.get('params',{}))
            tag=(ident,item['cause'])
            repeat=used.get(tag,0);used[tag]=repeat+1
            seed=int(hashlib.sha256(json.dumps([cfg['seed'],name,*tag,repeat]).encode()).hexdigest()[:7],16)
            params.setdefault('seed',seed)
            item['params']=params
            is_blood=assets[ident].get('blood',False)
            props=dict(item.get('finish',{}))
            if not is_blood:check(set(props)<={'relief'} and not (set(item)&{'stain_tint','coat_metal'}),'Stain settings on non-stain layer')
            props.setdefault('relief',assets[ident]['relief'])
            if is_blood:
                check(isinstance(item.get('coat_metal',False),bool),'coat_metal must be true or false')
                props.setdefault('age',.72);props.setdefault('wet',.13);props.setdefault('wick',.52)
            item['finish']=props
            job={'channels':'all' if is_blood else 'normal','finish':props,'name':key,'id':ident,'params':params,'width':min(w,2048),'height':min(h,2048)}
            if max(w,h)>2048:
                job.update(width=max(2,int(2048*w/max(w,h))),height=max(2,int(2048*h/max(w,h))))
            save(out/'coverage'/(key+'.json'),job)
            subprocess.run([node,str(HERE/'surface_masks.cjs'),str(out/'coverage'/(key+'.json')),str(out/'coverage')],check=True,stdout=subprocess.DEVNULL)
            m=Image.open(out/'coverage'/(key+'.png')).convert('L').resize((w,h),Image.Resampling.BILINEAR)
            scope=region*bc.mask(item.get('zone'),w,h,root,False)
            if local_event(assets[ident]):
                check(scope[valid].min()<scope[valid].max(),'Constant coverage cannot establish the spatial footprint')
            area=scope*opacity*intensity
            weight=np.clip((np.asarray(m,dtype='f')/255)*scope*opacity*intensity,0,1)
            detail=sd.decode(sd.get_png(out/'coverage',key+'-normal',w,h))
            props_info={}
            if is_blood:
                film=physical_metal and item.get('coat_metal',False)
                if film:before_metal=metal.copy()
                weight,props_info=sd.blood(item,s,rgb,rough,metal,out/'coverage',key,area,normal,baseline)
                if film:
                    metal[:]=before_metal*(1-np.rint(255*weight)/255)
                    props_info['dielectric_film']=True
            sd.reorient(normal,detail,area)
        check(weight.max()>.001,'No coverage, align the mask and location')
        saved=out/'coverage'/(key+'-placed.png')
        Image.fromarray(np.rint(weight*255).astype('uint8')).save(saved)
        props_info['coverage_sha256']=bc.sha(saved)
        check(not ('pigment' in item and 'stops' in item),'Choose pigment or stops')
        if 'pigment' in item:
            check(len(item['pigment'])==3 and all(0<=v<=255 for v in item['pigment']),'Invalid pigment')
            pigment=bc.lin(np.asarray(item['pigment'],dtype='f')/255)
            rgb+=(pigment-rgb)*weight[:,:,None]
        elif 'stops' in item:
            shift=np.asarray(item['stops'],dtype='f')
            check(shift.shape==(3,) and abs(shift).max()<=2,'Invalid stops')
            rgb*=np.exp2(weight[:,:,None]*shift*depth)
        dr=float(item.get('rough',0))
        check(abs(dr)<=.4,'Invalid roughness delta')
        rough+=(weight**1.18)*dr*(.36+.64*rich)
        review['layers'].append(dict(id=ident,params=params,finish=props,**props_info,evidence=item['cause'],coverage=key+'-placed.png',mean_coverage=float(weight[valid].mean()),delta_r=dr))
    review['linear_clip_fraction']=float((np.max(rgb[valid],axis=1)>1).mean())
    pixels=np.rint(bc.srgb(rgb)*255).astype('uint8')
    new=old.copy();new[:,:,:3]=pixels;new[~valid]=old[~valid]
    result=Image.fromarray(new).convert(im.mode)
    outpath=out/(f.stem+'.png')
    path=out/(mr.stem+'.png')
    check(not outpath.exists() and not path.exists() and path!=outpath,'Use fresh output filenames')
    norm_path=out/normal_name
    check(not norm_path.exists() and norm_path not in (outpath,path),'Check normal output path')
    sd.save_normal(norm_path,normal,prior,region,review)
    result.save(outpath,compress_level=3)
    # Keep the exact original when a non-standard working folder is used.
    if (root/'Textures').resolve()!=src.resolve():
        ctl=out/'controls'/f.name
        ctl.parent.mkdir(exist_ok=True)
        if not ctl.exists():shutil.copyfile(f,ctl)
        check(bc.sha(ctl)==review['source_sha256'],'Different control with the same name')
        review['control_file']=f.name
    orm=orig_orm.copy()
    orm[:,:,1]=np.rint(255*np.clip(rough,0,1)).astype('uint8')
    orm[:,:,2]=np.rint(metal*255).astype('uint8')
    review['dielectric_film']=any(i.get('coat_metal',False) for i in s.get('layers',[]))
    orm[~valid]=orig_orm[~valid]
    Image.fromarray(orm).save(path,compress_level=3)
    review.update(after=bc.metrics(result,widths,valid,False),file=outpath.name,sha256=bc.sha(outpath),orm=path.name,orm_sha256=bc.sha(path),
        average_rgb_change=float(np.abs(pixels.astype('f')-old[:,:,:3])[valid].mean()),metal_changed=int((orm[:,:,2]!=orig_orm[:,:,2]).sum()),
        roughness_changed=int((orm[:,:,1]!=orig_orm[:,:,1]).sum()),roughness_clipped=float(((rough[valid]<0)|(rough[valid]>1)).mean()))
    if generated:
        review['generated_stain_layers']=len(generated)
    return review
def main():
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(errors='backslashreplace')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('plan',type=Path);ap.add_argument('out',type=Path)
    ap.add_argument('--apply',action='store_true');ap.add_argument('--node',default='node')
    ap.add_argument('--project',type=Path,help='Project with an evidence directory when applying CC0 sources')
    a=ap.parse_args();root=a.plan.parent
    plan=read(a.plan)
    lib=read(LIB/'catalog.json')['items'];masks=read(LIB/'surface-index.json')['items']
    art=Image.open(root/plan['art'])
    check(plan.get('regions') and plan.get('style_evidence') and 0<=plan['realism']<=1,'Provide reference, style evidence and realism')
    picks={n:rank(s,art,lib,masks) for n,s in plan['regions'].items()}
    a.out.mkdir(exist_ok=True,parents=True)
    if (a.out/'basecolor.json').exists():raise FileExistsError('Keep existing results, use a fresh directory')
    save(a.out/'matches.json',dict(art_sha256=bc.sha(root/plan['art']),style_evidence=plan['style_evidence'],regions=picks))
    if not a.apply:return
    ids={s['cc0_id'] for s in plan['regions'].values() if 'cc0_id' in s}
    if ids:
        check(a.project and (a.project/'evidence').is_dir(),'Use --project for CC0 provenance')
        check(all(s.get('choice') for s in plan['regions'].values() if 'cc0_id' in s),'Review the surface family for every CC0 region')
        for ident in ids:cc0_library.lookup(ident,kind='pbr')
    (a.out/'coverage').mkdir(exist_ok=True)
    catalog={c['id']:c for c in lib};assets={c['id']:c for c in masks}
    results={}
    for name,s in plan['regions'].items():
        if not s.get('choice'):continue
        results[name]=compile_region(name,s,picks[name],root/plan['source'],a.out,plan,root,catalog,assets,a.node)
        print(name,results[name]['selected'],results[name]['roughness_changed'],flush=True)
    check(results,'No reviewed material choices to apply')
    if ids:cc0_library.record(a.project,ids)
    save(a.out/'resolved-plan.json',plan)
    save(a.out/'basecolor.json',results)
if __name__=='__main__':main()
