"""Create and re-read a self-contained GLB distribution copy.
Keep the original source, check texture encoding first and optionally simplify complete loops.
"""
from pathlib import Path
from tempfile import NamedTemporaryFile
from hashlib import sha256
import argparse, copy, io, json, math, mmap, struct

DELIVERY = "exports/asset.delivery.glb"
REPORT = "evidence/glb-budget.json"
MASTER = "exports/asset.glb"
REFERENCE = "source-models/mesh.glb"
ASTRA = "source-models/astra-native.glb"
SOURCE_WIRE = "exports/asset.wire.json"
DELIVERY_WIRE = "exports/asset.delivery.wire.json"
MIN_Q = 43
# Per texture, decoded code values on 0..255. Errors also checked on all channels separately.
LIMITS = {"color":(5,26), "normal":(4,21), "data":(4,23), "exact":(0,0)}

def need(ok, message):
    if not ok:
        raise ValueError(message)

def digest(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda:f.read(1048576), b''):
            h.update(part)
    return h.hexdigest()

def ceiling(master, reference):
    return min((2*master)//5,(4*reference)//5,reference-1)

def check_open(log, expected):
    lines=Path(log).read_text(encoding='utf-8',errors='replace').splitlines()
    need(any(line.startswith('GLB_OPEN_OK ') and line.split()[-1]==expected for line in lines),
         "Blender did not re-open the current delivery GLB")

class GLB:
    def __init__(self, path):
        self.path=Path(path)
    def __enter__(self):
        with self.path.open("rb") as f:
            self.data=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
        try:
            magic,v,n,k,tag=struct.unpack_from("<4sIII4s",self.data,0)
            need((magic,v,n,tag)==(b"glTF",2,len(self.data),b"JSON") and k%4==0,"Bad GLB header")
            self.js=json.loads(self.data[20:20+k].decode("utf-8"))
            m,tag=struct.unpack_from("<I4s",self.data,20+k)
            self.begin=28+k
            need(tag==b'BIN\0' and self.begin+m==n and m%4==0,"Bad GLB binary chunk")
            buf=self.js['buffers']
            need(len(buf)==1 and not buf[0].get('uri') and 0<=m-buf[0]['byteLength']<=3,"Expected a single embedded buffer")
            self.views=self.js["bufferViews"]
            for b in self.views:
                o=b.get("byteOffset",0)
                need(b.get("buffer",0)==0 and o>=0 and b['byteLength']>0 and o+b['byteLength']<=buf[0]['byteLength'],"Invalid bufferView")
            return self
        except Exception:
            self.data.close()
            raise
    def __exit__(self,*args):
        self.data.close()
    def chunk(self,i):
        need(isinstance(i,int) and 0<=i<len(self.views),"Invalid view index")
        v=self.views[i]
        a=self.begin+v.get("byteOffset",0)
        return self.data[a:a+v["byteLength"]]

def layout(g):
    j=g.js
    need(not set(j.get("extensionsUsed",())) & {"EXT_meshopt_compression","KHR_draco_mesh_compression","KHR_texture_basisu","EXT_texture_webp","EXT_texture_avif","EXT_mesh_features","EXT_structural_metadata"},"Decode compressed/extension data into a core GLB first")
    need(j.get('meshes') and j.get('images'),"No embedded textures to compress. Return to export budgeting.")
    images={}
    for i,img in enumerate(j['images']):
        need('uri' not in img and img.get('mimeType') in ('image/png','image/jpeg'),"Use embedded PNG/JPEG")
        b=img['bufferView']
        need(0<=b<len(g.views),"Invalid image view")
        images.setdefault(b,[]).append(i)
    def inspect(obj):
        if isinstance(obj,dict):
            if 'bufferView' in obj:
                need(obj['bufferView'] not in images,"Image shares binary data with a non-image accessor")
            for v in obj.values():inspect(v)
        elif isinstance(obj,list):
            for v in obj:inspect(v)
    inspect({k:v for k,v in j.items() if k!='images'})
    role={b:set() for b in images}
    def roles(obj):
        if isinstance(obj,dict):
            for k,v in obj.items():
                if k.endswith("Texture") and isinstance(v,dict) and 'index' in v:
                    idx=j['textures'][v['index']]['source']
                    b=j['images'][idx]['bufferView']
                    role[b].add("normal" if "normal" in k.lower() else "color" if k in ("baseColorTexture","emissiveTexture","diffuseTexture") else "data")
                else:roles(v)
        elif isinstance(obj,list):
            for v in obj:roles(v)
    roles(j.get('materials',[]))
    return images,{b:next(iter(v)) if len(v)==1 else "exact" for b,v in role.items()}

def encode(raw,role,q):
    from PIL import Image
    mime='image/png' if raw[:4]==b'\x89PNG' else 'image/jpeg'
    # Preserve alpha, color profiles, indexed masks and >8-bit sources losslessly.
    if role=='exact' or (mime=='image/png' and raw[24]!=8):
        return raw,mime,0
    with Image.open(io.BytesIO(raw)) as img:
        if img.mode not in ('RGB','L') or any(k in img.info for k in ('icc_profile','transparency','exif')) or getattr(img,'n_frames',1)!=1:
            return raw,mime,0
        if mime=='image/jpeg' and q>=95:
            return raw,mime,0
        if max(img.size)>65500:
            return raw,mime,0
        out=io.BytesIO()
        quality=min(99,q+5 if role=='color' else q)
        # Independent RGB DCT for numeric maps avoids AO/R/M or XYZ color-space mixing.
        img.save(out,'JPEG',quality=quality,subsampling=0,optimize=True,
                 keep_rgb=role!='color' and img.mode=='RGB')
        data=out.getvalue()
        if len(data)>=len(raw):
            return raw,mime,0
        return data,'image/jpeg',quality

def aligned(n):
    return (n+3)&~3

def build(g,images,role,q,floors):
    j=copy.deepcopy(g.js)
    blocks=[]
    sizes=0
    dedup={}
    settings={}
    for i,b in enumerate(j['bufferViews']):
        payload=g.chunk(i)
        if i in images:
            ident=(sha256(payload).digest(),role[i],max(q,floors.get(i,0)))
            if ident not in dedup:
                data,kind,quality=encode(payload,role[i],ident[-1])
                dedup[ident]=(sizes,len(data),kind,quality)
                blocks.append(data)
                sizes+=aligned(len(data))
            off,length,kind,quality=dedup[ident]
            settings[i]=quality
            for num in images[i]:
                j['images'][num]['mimeType']=kind
        else:
            off,length=sizes,len(payload)
            blocks.append(payload)
            sizes+=aligned(length)
        b.update(byteOffset=off,byteLength=length)
    j['buffers'][0]['byteLength']=sizes
    info=json.dumps(j,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    info+=b' '*(-len(info)%4)
    size=28+len(info)+sizes
    header=struct.pack('<4sIII4s',b'glTF',2,size,len(info),b'JSON')+info+struct.pack('<I4s',sizes,b'BIN\0')
    return size,header,blocks,settings

def sanitized(j):
    x=copy.deepcopy(j)
    for b in x['bufferViews']:
        b.pop('byteOffset',None)
        del b['byteLength']
    del x['buffers'][0]['byteLength']
    for i in x['images']:del i['mimeType']
    return x

def metrics(a,b,role):
    from PIL import Image, ImageChops
    with Image.open(io.BytesIO(a)) as src, Image.open(io.BytesIO(b)) as dst:
        need(src.size==dst.size and src.mode==dst.mode,"Resolution/alpha changed")
        src.load()
        dst.load()
        mae=p99=0.
        if a!=b:
            need(src.mode in ("L","RGB") and role!="exact","Protected texture changed")
            h=ImageChops.difference(src,dst).histogram()
            for i in range(0,len(h),256):
                hist=h[i:i+256]
                count=sum(hist)
                mae=max(mae,sum(k*c for k,c in enumerate(hist))/count)
                running=0
                for k,c in enumerate(hist):
                    running+=c
                    if running>=count*.99:
                        p99=max(p99,k)
                        break
        m,t=LIMITS[role]
        return dict(width=src.width,height=src.height,mae_max_channel=round(mae,5),p99_max_channel=int(p99),passed=mae<=m and p99<=t)

def readback(g,candidate,images,role,settings):
    details=[]
    with GLB(candidate) as out:
        need(sanitized(g.js)==sanitized(out.js) and layout(out)==(images,role),"Structure or material bindings changed")
        for i in range(len(g.views)):
            if i not in images:
                need(g.chunk(i)==out.chunk(i),f"Geometry, UV or other data changed: {i}")
                continue
            raw,packed=g.chunk(i),out.chunk(i)
            kind=out.js["images"][images[i][0]]['mimeType']
            need(packed.startswith(b'\x89PNG\r\n\x1a\n' if kind=='image/png' else b'\xff\xd8'),"Incorrect image MIME")
            rec=metrics(raw,packed,role[i])
            details.append(dict(view=i,images=images[i],role=role[i],quality=settings[i],source_bytes=len(raw),bytes=len(packed),**rec))
    return details

def atomic_text(dest,record):
    dest.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile("w",encoding="utf-8",dir=dest.parent,delete=False) as f:
        json.dump(record,f,ensure_ascii=False,indent=2)
    Path(f.name).replace(dest)

def _pack_textures(master,reference,destination,report,_floors=None,_attempts=None):
    from PIL import __version__
    need(int(__version__.split('.')[0])>=11,"Pillow >= 11 is required for independent RGB channels")
    master,reference,destination,report=map(Path,(master,reference,destination,report))
    need(len({p.resolve() for p in (master,reference,destination,report)})==4,"Paths must be distinct")
    need(not destination.is_symlink() and not report.is_symlink(),"Unsafe output link")
    destination.parent.mkdir(exist_ok=True,parents=True)
    with GLB(reference) as ref:
        need(ref.js.get('meshes'),"Reference has no meshes")
        refsize=len(ref.data)
    hashes=[digest(p) for p in [master,reference]]
    with GLB(master) as g:
        images,roles=layout(g)
        before=len(g.data)
        cap=ceiling(before,refsize)
        fixed=sum(aligned(v['byteLength']) for i,v in enumerate(g.views) if i not in images)
        need(fixed<cap,"Non-image bytes alone exceed budget. Revisit export, retain the master.")
        image_bytes=sum(g.views[i]['byteLength'] for i in images)
        ratio=(cap-fixed-g.begin)/image_bytes
        floors=_floors or {}
        q=max(MIN_Q,min(98,round(87+20*math.log(max(.01,ratio)/.40,2))))
        lo,hi=MIN_Q,98
        best=0
        trials=list(_attempts or [])
        prior=len(trials)
        choice=None
        with NamedTemporaryFile(dir=destination.parent,suffix='.glb',delete=False) as tmp:
            candidate=Path(tmp.name)
        try:
            for iteration in range(11):
                if iteration==10 and not best:q=MIN_Q
                size,header,blocks,settings=build(g,images,roles,q,floors)
                print(f"{master.name}  q={q}  bytes={size}  limit={cap}",flush=True)
                trials.append([q,size])
                if size<=cap:
                    if q>best:
                        with candidate.open("wb") as fh:
                            fh.write(header)
                            for b in blocks:
                                fh.write(b)
                                fh.write(b'\0'*(-len(b)%4))
                        best,choice=q,settings
                    lo=q+1
                    if size>=cap*.965 or not any(settings.values()):
                        break
                else:
                    hi=q-1
                del blocks
                if lo>hi:
                    break
                factor=(cap-fixed)/max(1,size-fixed)
                q=max(lo,min(hi,q+round((29 if q<70 else 15 if q<85 else 8)*math.log(factor,2))))
                if any(q==k for k,s in trials[prior:]):q=(lo+hi)//2
            need(best and candidate.stat().st_size<=cap,"Cannot meet both byte ceilings without quality loss. Rebudget the source export.")
            details=readback(g,candidate,images,roles,choice)
            failed=[d for d in details if not d['passed']]
            if failed and len(trials)<20:
                for d in failed:
                    floors[d['view']]=min(98,max(best,floors.get(d['view'],0))+9)
                print("Protecting fine detail on views",list(floors),flush=True)
                return _pack_textures(master,reference,destination,report,floors,trials)
            need(not failed,"Image quality below limits, rebudget affected textures: "+str(failed[:3]))
            need(hashes==[digest(p) for p in [master,reference]],"Input changed while encoding")
            record=dict(version=1,master_sha256=hashes[0],reference_sha256=hashes[1],delivery_sha256=digest(candidate),
                master_bytes=before,reference_bytes=refsize,delivery_bytes=candidate.stat().st_size,
                limit_bytes=cap,source_texture_bytes=image_bytes,quality_level=best,attempts=trials,
                policy="40pct-master-80pct-reference",protected_quality=floors,
                geometry_identical=True,bindings_identical=True,same_resolution=True,images=details,passed=True,
                triangle_status='not_evaluated_no_astra')
            candidate.replace(destination)
            atomic_text(report,record)
            return record
        finally:
            candidate.unlink(missing_ok=True)

def pack(master,reference,destination,report,*,astra=None,source_wire=None):
    if astra is None:
        print("NO_ASTRA_REFERENCE: checking file size and textures only. Triangle interval not evaluated.")
        return _pack_textures(master,reference,destination,report)
    import loop_delivery
    return loop_delivery.pack(master,reference,destination,report,astra,
                              source_wire or Path(master).with_suffix('.wire.json'))

def publish_copy(root, folder, expected):
    """Bind the gallery download to the delivery hash in a verified release."""
    import shutil
    src=Path(root)/DELIVERY
    need(digest(src)==expected,"Unverified download source")
    dest=Path(folder)/('Skill-'+expected[:16]+'.glb')
    need(not dest.is_symlink() and dest.resolve().parent==Path(folder).resolve(),"Invalid distribution path")
    if not dest.exists() or digest(dest)!=expected:
        with NamedTemporaryFile(dir=folder,delete=False) as stream:
            temp=Path(stream.name)
        try:
            shutil.copyfile(src,temp)
            need(digest(temp)==expected,"GLB changed while copying")
            temp.replace(dest)
        finally:
            temp.unlink(missing_ok=True)
    cap=ceiling((Path(root)/MASTER).stat().st_size,(Path(root)/REFERENCE).stat().st_size)
    need(dest.stat().st_size<=cap and digest(dest)==expected,"Failed gallery download check")
    if (Path(root)/ASTRA).exists():
        import loop_delivery
        loop_delivery.check_copy(root,dest)
    return dest

def verify(root):
    base,ref,out,meta=[Path(root)/p for p in (MASTER,REFERENCE,DELIVERY,REPORT)]
    need(all(p.resolve().is_relative_to(Path(root).resolve()) and p.is_file() for p in (base,ref,out,meta)),"Missing/unsafe delivery files")
    record=json.loads(meta.read_text('utf-8'))
    if (Path(root)/ASTRA).exists() or record.get('version')==2 or 'triangles' in record:
        import loop_delivery
        return loop_delivery.verify(root,record)
    need(record['version']==1 and all(record[k] is True for k in ('passed','geometry_identical','bindings_identical','same_resolution')),"Missing readback proof")
    need(record.get('triangle_status','not_evaluated_no_astra')=='not_evaluated_no_astra',
         'Cannot certify triangle counts without an Astra reference')
    for k,p in (('master',base),('reference',ref),('delivery',out)):
        need(record[k+'_bytes']==p.stat().st_size and record[k+'_sha256']==digest(p),"Changed GLB: "+k)
    cap=ceiling(base.stat().st_size,ref.stat().st_size)
    need(out.stat().st_size<=cap==record['limit_bytes'],"GLB size exceeds budget")
    with GLB(base) as g, GLB(out) as h:
        images,roles=layout(g)
        need(sanitized(g.js)==sanitized(h.js) and layout(h)==(images,roles),"Delivery binding mismatch")
        need([d['view'] for d in record['images']]==list(sorted(images)),"Missing image checks")
        for i in range(len(g.views)):
            if i not in images:need(g.chunk(i)==h.chunk(i),"Geometry changed")
        for d in record['images']:
            i=d['view']
            a,b=LIMITS[roles[i]]
            need(d['passed'] is True and d['role']==roles[i] and d['mae_max_channel']<=a and d['p99_max_channel']<=b and
                 d['bytes']==h.views[i]['byteLength'] and d['source_bytes']==g.views[i]['byteLength'],"Invalid texture audit")
    return {DELIVERY:record['delivery_sha256'], REPORT:digest(meta)}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',type=Path)
    p.add_argument('--verify',action='store_true')
    p.add_argument('--astra',type=Path,help='Matching Astra native GLB, retained under source-models for projects')
    p.add_argument('--wire',type=Path,help='Verified master .wire.json for a standalone --master run')
    for arg in ('master','reference','output','report'):
        p.add_argument('--'+arg,type=Path)
    a=p.parse_args()
    if a.project:
        root=a.project.resolve()
        if a.wire or (a.verify and a.astra):
            p.error("Project verification uses its own registered source files")
        if not a.verify:
            import loop_delivery
            pack(*(root/p for p in (MASTER,REFERENCE,DELIVERY,REPORT)),astra=loop_delivery.register(root,a.astra))
        print(verify(root))
    else:
        if a.verify or not all((a.master,a.reference,a.output,a.report)):
            p.error("Provide --project, or --master --reference --output --report")
        if a.wire and not a.astra:p.error('--wire requires --astra')
        pack(a.master,a.reference,a.output,a.report,astra=a.astra,source_wire=a.wire)
