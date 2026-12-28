"""Apply source-edge-aware simplification only after exact texture-stage readback."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import base64, copy, gzip, io, json, os, re, shutil, subprocess, sys
import glb_budget as b
from glb_budget import GLB, need, digest

def register(root, explicit=None):
    """Freeze a genuine same-item baseline. Never infer Astra identity from filename order."""
    root=Path(root).resolve()
    dst=root/b.ASTRA
    need(dst.resolve().is_relative_to(root) and not dst.is_symlink(),"Unsafe Astra path")
    if explicit is None and not dst.exists():
        return None
    src=Path(explicit) if explicit is not None else dst
    need(src.is_file() and src.suffix.lower()=='.glb',"Missing Astra native GLB")
    count(src)
    sig=digest(src)
    for name in (b.MASTER,b.REFERENCE,b.DELIVERY):
        prev=root/name
        need(not prev.exists() or digest(prev)!=sig,"Astra must be an independent native model")
    if not dst.exists():
        dst.parent.mkdir(parents=True,exist_ok=True)
        with TemporaryDirectory(dir=dst.parent) as tmp:
            candidate=Path(tmp)/'astra.glb'
            shutil.copyfile(src,candidate)
            need(digest(candidate)==sig,"Astra changed before registration")
            need(not dst.exists(),"Astra registration changed during copy")
            candidate.replace(dst)
    need(dst.is_file() and digest(dst)==sig,"Different Astra already registered. Use a separate project for a changed reference.")
    return dst

def _parts(g):
    parts={}
    for i,mesh in enumerate(g.js['meshes']):
        need(mesh['primitives'],"Empty mesh")
        for j,p in enumerate(mesh['primitives']):
            index=p.get('indices',p['attributes']['POSITION'])
            need(p.get('mode',4)==4 and type(index) is int and 0<=index<len(g.js['accessors']),
                 "Expected static triangle primitives")
            acc=g.js['accessors'][index]
            n=acc['count']
            need(type(n) is int and n>0 and n%3==0 and ('indices' not in p or acc['type']=='SCALAR'),
                 "Invalid triangle count")
            parts[f'{i}:{j}']=n//3
    need(parts,"No triangle geometry")
    return parts

def count(path):
    with GLB(path) as g:
        return sum(_parts(g).values())

def interval(native,ref,actual):
    need(0<native<actual<ref,"Astra native < delivered Skill < V2Fun required for stored triangle counts")

def wire(path,glb,glb_hash):
    """Verify source polygon counts and bounded masks in the actual exported triangle order."""
    rec=json.loads(path.read_text('utf-8-sig'))
    need(rec.get('version')==1 and rec.get('sha256')==glb_hash and
         re.fullmatch('[0-9a-f]{64}',rec.get('blend_sha256','')),"Stale GLB/Blender wire evidence")
    with GLB(glb) as g:
        parts=_parts(g)
    nt=sum(parts.values())
    need(all(type(rec[k]) is int and rec[k]>=0 for k in ('tri','quad','ngon','vertices','edges')) and
         rec['vertices']>0 and rec['triangles']==nt and nt>=rec['tri']+2*rec['quad']+3*rec['ngon'],
         "Invalid source-face statistics")
    hidden=0
    for key,encoded in rec['masks'].items():
        need(key in parts,"Unknown wire primitive")
        n=parts[key]
        with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(encoded,validate=True))) as f:
            masks=f.read(n+1)
        need(len(masks)==n and max(masks)<=7,"Malformed wire mask")
        hidden+=sum(3-k.bit_count() for k in masks)
    need(hidden==2*(nt-rec['tri']-rec['quad']-rec['ngon']),"Wire masks and face counts disagree")
    return rec

def _bindings(j):
    """Buffer offsets and element counts may change. Require all objects, materials and attributes."""
    data={k:copy.deepcopy(v) for k,v in j.items() if k not in ('accessors','buffers','bufferViews')}
    for image in data['images']:
        image.pop('bufferView')
        image.pop('mimeType')
    for mesh in data['meshes']:
        for p in mesh['primitives']:
            if 'indices' in p:p['indices']=True
            for name,idx in p['attributes'].items():
                acc=j['accessors'][idx]
                p['attributes'][name]=(acc['componentType'],acc['type'],acc.get('normalized',False))
    return data

def _verify(master,ref,native,out,source_wire,output_wire,record):
    need(record['version']==2 and record.get('triangle_status')=='passed_regular_loops' and
         all(record[k] is True for k in ('passed','texture_stage_geometry_identical','bindings_identical','same_resolution')),
         "Missing loop or texture evidence")
    for key,p in [('master',master),('reference',ref),('astra',native),('delivery',out)]:
        need(record[key+'_sha256']==digest(p) and record[key+'_bytes']==p.stat().st_size,"Changed GLB: "+key)
    need(len({record[k+'_sha256'] for k in ('master','astra','reference')})==3,"Independent sources required")
    cap=b.ceiling(master.stat().st_size,ref.stat().st_size)
    need(0<record['texture_stage_bytes']<=cap==record['limit_bytes'] and out.stat().st_size<=cap,"GLB exceeds byte limits")
    audit=record['triangles']
    before,na,nv,after=map(count,(master,native,ref,out))
    interval(na,nv,after)
    need(after<=before and audit['passed'] is True and
         (audit['input_triangles'],audit['astra_triangles'],audit['reference_triangles'],audit['output_triangles'])==
         (before,na,nv,after),"Unexpected triangle counts")
    need(audit['input_sha256']==record['texture_stage_sha256'] and audit['astra_sha256']==record['astra_sha256'] and
         audit['reference_sha256']==record['reference_sha256'] and audit['output_sha256']==record['delivery_sha256'] and
         audit['output_bytes']==out.stat().st_size,"Loop-stage receipt does not match GLBs")
    need(record['geometry_identical'] is audit['unchanged'] is (before==after),"Incorrect reduction status")
    need(record['source_wire_sha256']==digest(source_wire) and record['delivery_wire_sha256']==digest(output_wire),
         "Wire sidecar changed")
    original=wire(source_wire,master,record['master_sha256'])
    final=wire(output_wire,out,record['delivery_sha256'])
    need(final['blend_sha256']==original['blend_sha256'] and audit['wire_sha256']==record['delivery_wire_sha256'] and
         audit['method']=='closed-quad-rings' and audit['removed_triangles']==before-after and
         (audit['source_tri'],audit['output_tri'])==(original['tri'],final['tri']) and
         (audit['source_quad'],audit['output_quad'])==(original['quad'],final['quad']) and
         original['tri']==final['tri'] and original['ngon']==final['ngon'] and
         2*(original['quad']-final['quad'])==before-after,
         "Wire proof does not match the evaluated quad counts")
    if audit['unchanged']:
        need(audit['removed_loops']==0 and audit['input_sha256']==audit['output_sha256'] and
             original['masks']==final['masks'],"Unchanged topology was not retained")
    else:
        need(audit['removed_loops']>0 and final.get('evaluated') is True and
             final.get('source_wire_sha256')==record['texture_stage_wire_sha256'] and
             sum(p['triangles'] for p in audit['removed_by_primitive'].values())==before-after,
             "Invalid evaluated-loop provenance")
    with GLB(master) as g, GLB(out) as h:
        images,roles=b.layout(g)
        _,target_roles=b.layout(h)
        need(_bindings(g.js)==_bindings(h.js),"Scene, attributes or material bindings changed")
        if audit['unchanged']:
            need(b.sanitized(g.js)==b.sanitized(h.js),"Unexpected changes to the mesh layout")
            for i in range(len(g.views)):
                if i not in images:need(g.chunk(i)==h.chunk(i),"Unexpected changes to protected geometry")
        need([d['view'] for d in record['images']]==list(sorted(images)),"Missing texture checks")
        for d in record['images']:
            i=d['view']
            avg,p99=b.LIMITS[roles[i]]
            need(d['passed'] is True and d['images']==images[i] and d['role']==roles[i] and
                 d['mae_max_channel']<=avg and d['p99_max_channel']<=p99 and
                 d['source_bytes']==g.views[i]['byteLength'],"Invalid image quality evidence")
            for idx in images[i]:
                image=h.js['images'][idx]
                v=image['bufferView']
                data=h.chunk(v)
                need(target_roles[v]==roles[i] and len(data)==d['bytes'] and sha256(data).hexdigest()==d['sha256'] and
                     data.startswith(b'\x89PNG\r\n\x1a\n' if image['mimeType']=='image/png' else b'\xff\xd8'),
                     "Embedded image changed after texture verification")

def pack(master,reference,destination,report,astra,source_wire):
    master,ref,out,meta,native,src=map(Path,(master,reference,destination,report,astra,source_wire))
    side=out.with_suffix('.wire.json')
    paths=(master,ref,native,src,out,side,meta)
    need(len({p.resolve() for p in paths})==len(paths) and
         all(not p.is_symlink() for p in (out,side,meta)),"Delivery paths must be distinct, regular files")
    na,nv=count(native),count(ref)
    need(na+1<nv and count(master)>na,"No feasible interval. Check baselines and restore genuine structure upstream.")
    src_hash=digest(src)
    orig=wire(src,master,digest(master))
    blend=master.with_suffix('.blend')
    if blend.is_file():need(digest(blend)==orig['blend_sha256'],"Blender master and source wire mismatch")
    native_sig=digest(native)
    out.parent.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=out.parent,prefix='loops-') as temp:
        tmp=Path(temp)
        encoded=tmp/'encoded.glb'
        bound=tmp/'encoded.wire.json'
        target=tmp/'candidate.glb'
        wire_out=tmp/'candidate.wire.json'
        log=tmp/'loops.json'
        record=b._pack_textures(master,ref,encoded,tmp/'textures.json')
        # _pack_textures first verified every non-image byte with readback().
        need(orig['sha256']==record['master_sha256'] and digest(encoded)==record['delivery_sha256'] and
             record['geometry_identical'] is True,"Unverified texture-stage geometry")
        b.atomic_text(bound,dict(orig,sha256=record['delivery_sha256']))
        with GLB(encoded) as g:
            for d in record['images']:
                d['sha256']=sha256(g.chunk(d['view'])).hexdigest()
        subprocess.run([sys.executable,'-B',str(Path(__file__).with_name('regular_loops.py')),
                        *map(str,(encoded,ref,native,bound,target,wire_out,log))],check=True,
                       env={k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')})
        audit=json.loads(log.read_text('utf-8'))
        record.update(version=2,policy='40pct-master-80pct-reference-ordered-regular-loops',
                      triangle_status='passed_regular_loops',triangles=audit,
                      astra_sha256=native_sig,astra_bytes=native.stat().st_size,
                      texture_stage_sha256=record['delivery_sha256'],texture_stage_bytes=record['delivery_bytes'],
                      texture_stage_geometry_identical=True,geometry_identical=audit['unchanged'],
                      delivery_sha256=audit['output_sha256'],delivery_bytes=target.stat().st_size,
                      source_wire_sha256=src_hash,texture_stage_wire_sha256=digest(bound),delivery_wire_sha256=digest(wire_out))
        _verify(master,ref,native,target,src,wire_out,record)
        target.replace(out)
        wire_out.replace(side)
        b.atomic_text(meta,record)
    need(digest(out)==record['delivery_sha256'] and digest(side)==record['delivery_wire_sha256'],
         "Changed delivery after copy")
    return record

def verify(root,record):
    root=Path(root).resolve()
    names=(b.MASTER,b.REFERENCE,b.ASTRA,b.DELIVERY,b.SOURCE_WIRE,b.DELIVERY_WIRE)
    paths=[root/name for name in names]
    need(all(p.resolve().is_relative_to(root) and not p.is_symlink() and p.is_file() for p in paths),
         "Missing or unsafe model or wire file")
    _verify(*paths,record)
    return {b.DELIVERY:record['delivery_sha256'],b.REPORT:digest(root/b.REPORT),
            b.ASTRA:record['astra_sha256'],b.SOURCE_WIRE:record['source_wire_sha256'],
            b.DELIVERY_WIRE:record['delivery_wire_sha256']}

def check_copy(root,glb):
    root=Path(root)
    record=json.loads((root/b.REPORT).read_text('utf-8'))
    audit=record['triangles']
    na,nv,n=map(count,(root/b.ASTRA,root/b.REFERENCE,glb))
    interval(na,nv,n)
    need((na,nv,n)==(audit['astra_triangles'],audit['reference_triangles'],audit['output_triangles'])
         and digest(glb)==record['delivery_sha256'],"Final triangle audit failed")
    return n
