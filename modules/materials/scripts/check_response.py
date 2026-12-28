"""Read back a static GLB produced by assembly_ao. Compare actual decoded textures, UV bindings and controls."""
from pathlib import Path
import argparse,hashlib,json,io,struct
import numpy as np
from PIL import Image

def need(cond,msg):
    if not cond:raise ValueError(msg)
def read(f):
    return json.loads(f.read_text(encoding='utf-8-sig'))
def decoded(f):
    with Image.open(f) as im:return np.array(im.convert('RGB'))
def replay_metal(color,record):
    """Rebuild the UV0 metallic plane from the archived source and ordered coverage maps."""
    def verified(parent,name,expected):
        need(isinstance(name,str) and Path(name).name==name and name not in ('.','..'),'Use a local audit basename')
        f=(parent/name).resolve()
        need(f.is_relative_to(parent.resolve()) and f.is_file(),'Missing replay control')
        need(hashlib.sha256(f.read_bytes()).hexdigest()==expected,'Stale metal control '+name)
        return f
    coverage=color/'coverage'
    original=decoded(verified(coverage,record['metal_source'],record['roughness_source_sha256']))
    target=decoded(verified(color,record['orm'],record['orm_sha256']))
    need(target.shape==original.shape and np.array_equal(target[:,:,0],original[:,:,0]),'Changed UV0 AO or ORM size')
    plane=original[:,:,2].astype('f')/255
    count=0
    for layer in record['layers']:
        p=layer.get('physical',{})
        film=layer.get('dielectric_film')
        if 'metal_target' in p:
            value=p['metal_target']
            need(not film and type(value) in (int,float) and 0<=value<=1
                 and p.get('source') in ('geometry','projection','paint')
                 and all(isinstance(p.get(q),str) and p[q].strip() for q in ('medium','evidence','mask'))
                 and len(p.get('mask_sha256',''))==64,'Unverified physical medium change')
            count+=1
        elif film:
            need(record.get('dielectric_film') and 'film_texels' in layer,'Unexpected dielectric film')
        else:continue
        f=verified(coverage,layer['coverage'],layer['coverage_sha256'])
        with Image.open(f) as im:
            need(im.mode=='L' and im.size==plane.shape[::-1],'Unexpected placement image format')
            weight=np.asarray(im,dtype='f')/255
        if film:plane*=1-weight
        else:plane+=(value-plane)*weight
    need(count>0,'No physical medium evidence')
    need(np.array_equal(np.rint(plane*255).astype('uint8'),target[:,:,2]),'Metal changed outside the registered response')
    need(np.count_nonzero(target[:,:,2]!=original[:,:,2])==record['metal_changed'],'Incorrect metal delta count')
    return count

def audit(asset,folder,color=None):
    raw=asset.read_bytes()
    magic,v,total,n,k=struct.unpack_from('<4sIII4s',raw)
    need(magic==b'glTF' and v==2 and len(raw)==total and k==b'JSON','Bad GLB')
    g=json.loads(raw[20:20+n])
    need(raw[n+24:n+28]==b'BIN\0','Missing binary chunk')
    def view(i):
        bv=g['bufferViews'][i]
        need(bv['buffer']==0,'External buffer')
        p=28+n+bv.get('byteOffset',0)
        return memoryview(raw)[p:p+bv['byteLength']]
    def source(x):
        need('KHR_texture_transform' not in x.get('extensions',{}),'Check texture transform explicitly')
        return g['textures'][x['index']]['source']
    def image(i):
        return decoded(io.BytesIO(view(g['images'][i]['bufferView'])))
    packed=set();mapped={};normals={};vertices=0;used=set()
    for mesh in g['meshes']:
        for p in mesh['primitives']:
            attr=p['attributes']
            need({'TEXCOORD_0','TEXCOORD_1'}<=set(attr),'Both surface and assembly UVs required')
            material=g['materials'][p['material']]
            name=material.get('name','')
            used.add(p['material'])
            info=material.get('pbrMetallicRoughness',{})
            mr=info.get('metallicRoughnessTexture',{});ao=material.get('occlusionTexture',{})
            need(ao.get('texCoord',0)==mr.get('texCoord',0)==1,'Wrong or absent assembly UV on '+name)
            need(ao.get('strength',1)==1 and info.get('metallicFactor',1)==info.get('roughnessFactor',1)==1,'Non-unit assembly factors')
            packed.update([source(ao),source(mr)])
            for item in [info.get('baseColorTexture'),material.get('normalTexture')]:
                if item:need(item.get('texCoord',0)==0,'Changed primary UV')
            if 'normalTexture' in material:
                normal_info=material['normalTexture']
                idx=source(normal_info)
                need(name not in normals or normals[name][0]==idx,'Ambiguous normal '+name)
                normals[name]=(idx,normal_info.get('scale',1),'TANGENT' in attr and normals.get(name,(None,None,True))[2])
            if 'baseColorTexture' in info:
                idx=source(info['baseColorTexture'])
                need(name not in mapped or mapped[name]==idx,'Ambiguous material name')
                mapped[name]=idx
            if 'COLOR_0' in attr:
                a=g['accessors'][attr['COLOR_0']];t=a['componentType']
                dt=np.dtype({5126:'<f4',5121:'u1',5123:'<u2'}[t])
                width={'VEC4':4,'VEC3':3}[a['type']]
                bv=g['bufferViews'][a['bufferView']]
                values=np.ndarray((a['count'],width),dt,buffer=view(a['bufferView']),offset=a.get('byteOffset',0),strides=(bv.get('byteStride',width*dt.itemsize),dt.itemsize))
                full=1 if t==5126 else np.iinfo(dt).max
                vertices+=int((values[:,:3].min(1)<full*.995).sum())
    need(len(packed)==1,'Expected one shared assembly ORM')
    x=image(next(iter(packed)))
    original=decoded(folder/'AssemblyORM.png')
    need(np.array_equal(x,original),'Packed ORM differs from the baked map')
    ctrl=decoded(folder/'ControlORM.png')
    need(ctrl.shape==x.shape,'Wrong control dimensions')
    changes=[int(np.count_nonzero(x[:,:,i]!=ctrl[:,:,i])) for i in range(3)]
    need(changes[0]==changes[2]==0,'Unexpected AO or metal changes')
    diff=x[:,:,1].astype(np.int16)-ctrl[:,:,1]
    r=read(folder/'response.json')
    need((diff>=4).sum()==r['rougher_pixels'] and (diff<=-4).sum()==r['smoother_pixels'],'Wrong roughness differences')
    pairs=read(folder/'pairs.json');contacts=read(folder/'contacts.json')
    need(not pairs['issues'] and not contacts['unresolved'],'Open declared collision or sampling issue')
    stats=read(folder/'fields.json')
    if any(s['fixed'] or s['rub'] for s in stats.values()):need(changes[1]>0,'Missing roughness response')
    if any(s.get('pigmented') for s in stats.values()):need(vertices>0,'Missing contact pigment')
    entries={}
    if color:
        for name,record in read(color/'basecolor.json').items():
            need(name in mapped,'Missing material '+name)
            target=color/record['file']
            need(hashlib.sha256(target.read_bytes()).hexdigest()==record['sha256'],'Stale base color '+name)
            need(np.array_equal(decoded(target),image(mapped[name])),'Different Base Color pixels '+name)
            replayed=0
            if record.get('orm_sha256'):
                need(hashlib.sha256((color/record['orm']).read_bytes()).hexdigest()==record['orm_sha256'],'Stale roughness source '+name)
                if record.get('metal_source') or any('metal_target' in l.get('physical',{}) for l in record['layers']):
                    replayed=replay_metal(color,record)
                else:need(record['metal_changed']==0 or record.get('dielectric_film'),'Unplanned substrate change '+name)
            need(record['average_rgb_change']>0 or record.get('roughness_changed',0)>0 or record.get('normal_changed',0)>0 or (replayed and record.get('metal_changed',0)>0),'Empty correction '+name)
            entries[name]={'layers':len(record['layers']),'average_rgb_change':record['average_rgb_change'],'linear_clip_fraction':record['linear_clip_fraction']}
            if replayed:entries[name]['replayed_metal_layers']=replayed
            if record.get('normal'):
                ref=color/record['normal']
                need(hashlib.sha256(ref.read_bytes()).hexdigest()==record['normal_sha256'],'Stale normal '+name)
                need(name in normals,'Missing normal '+name)
                idx,scale,tangent=normals[name]
                need(scale>0 and tangent,'Normal disabled or tangents absent '+name)
                need(np.array_equal(decoded(ref),image(idx)),'Different normal map '+name)
                entries[name].update(normal_verified=True,normal_gain=scale,normal_delta=record['normal_changed'])
    controlled={}
    if 'occlusion' in r:
        from audit_occlusion import measure
        ao_metrics=measure(folder)
        ao=decoded(folder/'AOCompare.png')
        curve=decoded(folder/'RoughCompare.png')
        need(np.array_equal(x[:,:,0],ao[:,:,2]) and np.array_equal(x[:,:,1],curve[:,:,2]) and np.array_equal(ctrl[:,:,1],curve[:,:,0]),'Component control does not match GLB')
        def changed(a,b):return int(np.count_nonzero(a!=b))
        prior_rough=decoded(folder/'AOLayer.png')[:,:,1] if 'ao_response' in r else curve[:,:,2]
        controlled=dict(occlusion_audit=ao_metrics,ao_sample_range=r['occlusion']['range'],ao_mid_gain=r['occlusion']['contrast'],ao_changes=changed(ao[:,:,2],ao[:,:,0]),dust_changes=changed(prior_rough,curve[:,:,1]),pre_dust_changes=changed(curve[:,:,1],curve[:,:,0]))
        for label in (('AOCompare','RoughCompare','AOLayer') if 'ao_response' in r else ('AOCompare','RoughCompare')):
            controlled[label+'_sha256']=hashlib.sha256((folder/(label+'.png')).read_bytes()).hexdigest()
        if r.get('ao_response',{}).get('rough_detail'):
            for label in ('RoughDetail','RoughNodes'):
                controlled[label+'_sha256']=hashlib.sha256((folder/(label+'.png')).read_bytes()).hexdigest()
        for k in ['ao_changes','dust_changes','pre_dust_changes']:need(controlled[k]==r[k],'Stale '+k)
        if any(s.get('dust_samples',0)>0 for s in stats.values()):need(controlled['dust_changes']>0,'Dust has no visible texel response')
    if 'spatial_contacts' in r:
        evidence=folder/'SpatialContacts.json'
        rec=read(evidence)
        sig=hashlib.sha256(evidence.read_bytes()).hexdigest()
        measured=rec.get('samples_by_pair',[])
        need(bool(measured) and all(v>0 for _,_,_,v in measured),'Empty spatial evidence')
        need(r['spatial_contacts']['brighter']+r['spatial_contacts']['darker']>0,'No spatial roughness change')
        if 'evidence_sha256' in r['spatial_contacts']:
            need(r['spatial_contacts']['evidence_sha256']==sig,'Stale spatial evidence')
        controlled['spatial_contacts']=dict(evidence_sha256=sig,measured_sides=len(measured),
            unconfirmed=rec['unconfirmed'],no_response=rec['no_response'],requested_sides=rec['requested_sides'])
    return dict(controlled=controlled,sha256=hashlib.sha256(raw).hexdigest(),meshes=len(g['meshes']),materials=len(used),assembly_uv=1,
        assembly_orm_matches=True,ao_changed=changes[0],roughness_changed=changes[1],metal_changed=changes[2],
        rougher_above_3_codes=r['rougher_pixels'],smoother_above_3_codes=r['smoother_pixels'],
        contact_color_vertices=vertices,measured_sides=sum(s['status']=='measured' for s in contacts['sides']),
        ignored_by_clearance=sum(s['status']=='outside_clearance' for s in contacts['sides']),
        unclassified_intersections=len(pairs['other_intersections']),declared_issues=pairs['issues'],basecolor=entries)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('asset','folder','out'):p.add_argument(k,type=Path)
    p.add_argument('--color',type=Path)
    a=p.parse_args()
    result=audit(a.asset,a.folder,a.color)
    a.out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Read back',result['meshes'],'meshes,',len(result['basecolor']),'layered colors,',result['roughness_changed'],'roughness texels. Other intersections:',result['unclassified_intersections'])
