"""Audit the isolated roughness addend against a frozen pre-layer bake and the embedded GLB."""
from pathlib import Path
from PIL import Image
import numpy as np
import hashlib, argparse, json, struct
import ao_response as ar
from contextlib import ExitStack

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for buf in iter(lambda:f.read(1048576),b''):h.update(buf)
    return h.hexdigest()

def confined(root,rel):
    path=(root/rel).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_file():
        raise ValueError('Missing or unsafe layer evidence '+str(rel))
    return path

def compare(prior,active,authorization,detail=None,nodes=None):
    # The frozen baseline must be independent of the new layer. Compare every code, including UV gutters.
    keys=['pixels','masked','outside_changed','prior_mismatch','metal_changed','off_mismatch','more_rough',
          'less_rough','ao_darker','ao_lighter','white_changed','max_delta','max_absolute_ao']
    stats=dict.fromkeys(keys,0)
    hist={k:np.zeros(256,np.int64) for k in ('within_support','increased','decreased')}
    with ExitStack() as stack:
        old,new,ctl=[stack.enter_context(Image.open(t)) for t in (prior,active,authorization)]
        if detail is not None:
            from audit_rough_detail import Meter
            gauge=Meter()
            mark,route=[stack.enter_context(Image.open(t)) for t in (detail,nodes)]
            if any(x.size!=old.size or x.mode!='RGB' for x in (mark,route)):raise ValueError('Invalid detail proof')
        if old.size!=new.size or old.size!=ctl.size or any(im.mode!='RGB' for im in (old,new,ctl)):
            raise ValueError('Use lossless matching RGB8 inputs')
        w,h=old.size
        for y in range(0,h,192):
            box=(0,y,w,min(h,y+192))
            a,b,c=[np.asarray(im.crop(box)) for im in (old,new,ctl)]
            full=b[:,:,1]
            if detail is not None:
                pair=np.asarray(mark.crop(box))
                gauge.feed(c[:,:,1],full,pair,np.asarray(route.crop(box)))
                full=pair[:,:,0]
            before=c[:,:,1]
            applied=full.astype('i2')-before
            delta=b[:,:,0].astype('i2')-a[:,:,0]
            for k,x in [('within_support',np.abs(applied[c[:,:,2]>0])),('increased',applied[applied>0]),('decreased',-applied[applied<0])]:
                hist[k]+=np.bincount(x,minlength=256)
            stats['pixels']+=int(full.size)
            stats['masked']+=int(np.count_nonzero(c[:,:,2]))
            stats['prior_mismatch']+=int(np.sum(np.any(a[:,:,:2]!=c[:,:,:2],axis=2)))
            stats['outside_changed']+=int(np.sum((c[:,:,2]==0)&(applied!=0)))
            stats['metal_changed']+=int(np.sum(a[:,:,2]!=b[:,:,2]))
            stats['off_mismatch']+=int(np.sum(ar.compose8(before,full,0.)!=a[:,:,1]))
            stats['more_rough']+=int(np.sum(applied>0))
            stats['less_rough']+=int(np.sum(applied<0))
            stats['white_changed']+=int(np.sum((b[:,:,0]==255)&(applied!=0)))
            stats['ao_darker']+=int(np.sum(delta<0))
            stats['ao_lighter']+=int(np.sum(delta>0))
            stats['max_delta']=max(stats['max_delta'],int(np.max(np.abs(applied))))
            stats['max_absolute_ao']=max(stats['max_absolute_ao'],int(np.max(np.abs(delta))))
    if detail is not None:stats['rough_detail']=gauge.result()
    stats['ok']=not any(stats[k] for k in ['prior_mismatch','outside_changed','metal_changed','off_mismatch','white_changed'])
    def measure(values):
        count=int(values.sum())
        q=lambda f:round(int(np.searchsorted(np.cumsum(values),count*f))/255.,5) if count else None
        return dict(n=count,p50=q(.50),p90=q(.90),p99=q(.99))
    stats['absolute_change']={k:measure(x) for k,x in hist.items()}
    return stats

def embedded(path):
    out={}
    with path.open('rb') as f:
        magic,version,size,length,typ=struct.unpack('<4sIII4s',f.read(20))
        if magic!=b'glTF' or version!=2 or size!=path.stat().st_size or typ!=b'JSON':raise ValueError('Invalid GLB')
        data=json.loads(f.read(length))
        start=28+length
        for mat in data['materials']:
            t=mat['pbrMetallicRoughness']['metallicRoughnessTexture']['index']
            source=data['textures'][t]['source']
            if data['textures'][mat['occlusionTexture']['index']]['source']!=source:raise ValueError('Supply a shared ORM')
            view=data['bufferViews'][data['images'][source]['bufferView']]
            f.seek(start+view.get('byteOffset',0))
            out[mat['name']]=hashlib.sha256(f.read(view['byteLength'])).hexdigest()
    return out

def audit(root,prior):
    manifest=json.loads((root/'evidence/ao-response.json').read_text('utf-8-sig'))
    glb=root/'exports/asset.glb'
    if digest(glb)!=manifest['asset_sha256']:raise ValueError('Stale GLB')
    maps=embedded(glb)
    if set(maps)!=set(manifest['controls']):raise ValueError('Incomplete receiver coverage')
    results={}
    for key,record in manifest['controls'].items():
        ctrl=confined(root,record['control'])
        now=confined(root/'Textures',record['orm'])
        prev=confined(prior/'Textures',record['orm'])
        if digest(now)!=maps[key] or record['sha256']!=digest(ctrl):raise ValueError('Texture identity failure for '+key)
        aux=[]
        if 'rough_detail' in manifest:
            for label in ('detail','nodes'):
                q=confined(root,record[label])
                if digest(q)!=record[label+'_sha256']:raise ValueError('Stale evidence '+label)
                aux.append(q)
        elif 'detail' in record or 'nodes' in record:raise ValueError('Missing rough detail settings')
        results[key]=compare(prev,now,ctrl,*aux)
        results[key]['prior_orm_sha256']=digest(prev)
        results[key]['orm_sha256']=maps[key]
    unchanged={}
    for ext in ('Color','Normal'):
        files=sorted((root/'Textures').glob('*_'+ext+'.png'))
        unchanged[ext]=bool(files) and all(digest(p)==digest(confined(prior/'Textures',p.name)) for p in files)
    ok=all(m['ok'] for m in results.values()) and all(unchanged.values())
    totals={k:sum(r[k] for r in results.values()) for k in next(iter(results.values())) if type(next(iter(results.values()))[k])==int and not k.startswith('max_')}
    return dict(ok=ok,asset_sha256=manifest['asset_sha256'],manifest_sha256=digest(root/'evidence/ao-response.json'),
                unchanged=unchanged,totals=totals,materials=results)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project',type=Path)
    parser.add_argument('prior',type=Path,help='Frozen, identically parameterized pre-layer project')
    a=parser.parse_args()
    report=audit(a.project,a.prior)
    (a.project/'evidence/ao-isolation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(report['ok'],report['totals'])
    if not report['ok']:raise SystemExit('AO isolation failed')
