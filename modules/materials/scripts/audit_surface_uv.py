"""Read-only static GLB audit for UV scale and cross-edge continuity. Python 3, NumPy, Pillow."""
import argparse, io, json, struct, fnmatch, hashlib, math
from pathlib import Path
from functools import lru_cache
from collections import defaultdict, Counter
import numpy as np
from PIL import Image

def read(path):
    raw=path.read_bytes()
    magic,v,n,j,t=struct.unpack_from('<4s4I',raw)
    if (magic,v,n,t)!=(b'glTF',2,len(raw),0x4e4f534a):raise ValueError('Expected GLB 2.0')
    g=json.loads(raw[20:20+j])
    if len(g['buffers'])!=1 or 'uri' in g['buffers'][0] or struct.unpack_from('<I',raw,24+j)[0]!=0x004e4942:
        raise ValueError('Expected one internal binary chunk')
    buf=memoryview(raw)[28+j:]
    def view(i):
        d=g['bufferViews'][i]
        if d.get('extensions',{}).keys() & {'EXT_meshopt_compression','KHR_meshopt_compression'}:raise ValueError('Compressed view')
        o=d.get('byteOffset',0)
        return buf[o:o+d['byteLength']]
    def acc(i):
        a=g['accessors'][i]
        if 'sparse' in a:raise ValueError('Sparse accessor')
        v=a['bufferView']
        dt=np.dtype({5120:'i1',5121:'u1',5122:'<i2',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
        w={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]
        stride=g['bufferViews'][v].get('byteStride',w*dt.itemsize)
        if stride<w*dt.itemsize:raise ValueError('Invalid stride')
        vals=np.ndarray((a['count'],w),dt,view(v),a.get('byteOffset',0),(stride,dt.itemsize))
        if a.get('normalized'):return np.maximum(-1,vals.astype(float)/np.iinfo(dt).max)
        return vals
    @lru_cache(maxsize=16)
    def picture(i):
        img=g['images'][i]
        if img.get('mimeType') not in ['image/png','image/jpeg'] or 'bufferView' not in img:raise ValueError('External or unsupported image')
        im=Image.open(io.BytesIO(view(img['bufferView'])))
        if im.format not in ['PNG','JPEG']:raise ValueError('Unsupported image')
        return np.asarray(im.convert('RGB'))
    return g,acc,picture,hashlib.sha256(raw).hexdigest()

def frame(n):
    if 'matrix' in n:return np.array(n['matrix'],float).reshape(4,4).T
    x,y,z,w=n.get('rotation',[0,0,0,1])
    m=np.eye(4)
    m[:3,:3]=np.array([[1-2*y*y-2*z*z,2*x*y-2*z*w,2*x*z+2*y*w],
                      [2*x*y+2*z*w,1-2*x*x-2*z*z,2*y*z-2*x*w],
                      [2*x*z-2*y*w,2*y*z+2*x*w,1-2*x*x-2*y*y]])*n.get('scale',[1,1,1])
    m[:3,3]=n.get('translation',[0,0,0])
    return m

def fetch(pic,uv,wrap,rgb):
    h,w=pic.shape[:2]
    p=uv*[w,h]-.5
    a=np.floor(p).astype(np.int64)
    f=p-a
    def pix(b,size,mode):
        if mode==10497:return b%size
        if mode==33071:return np.clip(b,0,size-1)
        if mode==33648:return np.minimum(b%(2*size),2*size-1-b%(2*size))
        raise ValueError('Unknown sampler wrap')
    v=0.
    for dx in (0,1):
        for dy in (0,1):
            t=pic[pix(a[...,1]+dy,h,wrap[1]),pix(a[...,0]+dx,w,wrap[0])]/255.
            if rgb:t=np.where(t<=.04045,t/12.92,((t+.055)/1.055)**2.4)
            weight=(f[...,0] if dx else 1-f[...,0])*(f[...,1] if dy else 1-f[...,1])
            v=v+weight[...,None]*t
    return v

def metric(x,uv):
    dp=x[:,1:]-x[:,:1]
    dx,dy=dp[:,0],dp[:,1]
    area=np.linalg.norm(np.cross(dx,dy),axis=1)
    d=uv[:,1:]-uv[:,:1]
    a,b=d[:,0],d[:,1]
    det=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
    valid=(area>1e-18)&(det>1e-10)
    length=np.linalg.norm(dx,axis=1)
    prop=(dx*dy).sum(1)/np.maximum(length**2,1e-36)
    j0=a/np.maximum(length[:,None],1e-18)
    j1=(b-a*prop[:,None])*(length/np.maximum(area,1e-18))[:,None]
    q=(j0*j0+j1*j1).sum(1)
    dens2=det/np.maximum(area,1e-18)
    ratio=(q+np.sqrt(np.maximum(q*q-4*dens2**2,0)))/np.maximum(2*dens2,1e-30)
    return np.where(valid,np.sqrt(dens2),np.nan),np.where(valid,ratio,np.nan),int(sum(area<=1e-18)),int(sum((area>1e-18)&~valid))

def stats(x):
    finite=np.asarray(x).ravel()
    finite=finite[np.isfinite(finite)]
    if not finite.size:return {'samples':0}
    return dict(samples=len(finite),mean=round(float(finite.mean()),7),p50=round(float(np.median(finite)),7),
                p95=round(float(np.percentile(finite,95)),7),peak=round(float(np.max(finite)),7))

def run(opts):
    g,acc,picture,sha=read(opts.asset)
    alias=dict(p.split('=',1) for p in opts.alias)
    report=dict(sha256=sha,alias=alias,points_per_edge=opts.samples,weld_grid_m=opts.grid,skipped=[],meshes=[],totals={},anchors={})
    ref=json.loads(opts.track.read_text(encoding='utf-8-sig')) if opts.track else {}
    if opts.track and (opts.samples!=ref.get('points_per_edge') or opts.grid!=ref.get('weld_grid_m')):
        raise ValueError('Match --samples and --grid to the reference')
    report['seam_anchors']={}
    anchors=ref.get('anchors',{})
    seam_anchors=ref.get('seam_anchors',{})
    report['tracked_source_sha256']=ref.get('sha256')
    totals=defaultdict(lambda:defaultdict(list))
    parents={c:i for i,n in enumerate(g['nodes']) for c in n.get('children',[])}
    @lru_cache(None)
    def world(i):
        m=frame(g['nodes'][i])
        return world(parents[i])@m if i in parents else m
    def material(i):
        return g['materials'][i] if i>=0 else {}
    def name(i):
        return material(i).get('name',f'mat#{i}')
    def pbr(i):
        return material(i).get('pbrMetallicRoughness',{})
    def tex(info):
        t=g['textures'][info['index']]
        if 'source' not in t or t.get('extensions'):raise ValueError('Unsupported texture extension')
        sampler=g['samplers'][t['sampler']] if 'sampler' in t else {}
        return picture(t['source']),[sampler.get('wrapS',10497),sampler.get('wrapT',10497)]
    def prep(info,attrs,idx):
        if info is None:return np.full(idx.shape+(2,),np.nan),(1,1)
        ext=info.get('extensions',{}).get('KHR_texture_transform',{})
        channel='TEXCOORD_'+str(ext.get('texCoord',info.get('texCoord',0)))
        uv=acc(attrs[channel])[idx].astype(float)
        a=ext.get('rotation',0)
        c,s=math.cos(a),math.sin(a)
        uv=(uv*ext.get('scale',[1,1]))@np.array([[c,s],[-s,c]])+ext.get('offset',[0,0])
        return uv,tex(info)[0].shape[1::-1]
    def unpack(p,mat):
        if p.get('mode',4)!=4 or 'targets' in p or p.get('extensions'):
            raise ValueError('Non-triangle, morph or extended primitive')
        if material(mat).get('extensions',{}).keys() & {'KHR_materials_pbrSpecularGlossiness','KHR_materials_unlit'}:
            raise ValueError('Non metallic-roughness material')
        a=p['attributes']
        pos=acc(a['POSITION'])
        idx=(acc(p['indices']) if 'indices' in p else np.arange(len(pos))).reshape(-1,3)
        x=pos[idx]@m[:3,:3].T+m[:3,3]
        vc=acc(a['COLOR_0'])[idx,...][:,:,:3] if 'COLOR_0' in a else np.ones_like(x)
        base,bsize=prep(pbr(mat).get('baseColorTexture'),a,idx)
        orm,osize=prep(pbr(mat).get('metallicRoughnessTexture'),a,idx)
        bd,ba,flat,bu=metric(x,base*bsize)
        od,oa,_,ou=metric(x,orm*osize)
        rec=dict(slot=name(mat),faces=len(idx),zero_area=flat)
        for tag,d,r,t,size,info in [('base',bd,ba,bu,bsize,'baseColorTexture'),('mr',od,oa,ou,osize,'metallicRoughnessTexture')]:
            if info in pbr(mat):
                rec[tag]=dict(tex_size=size,degenerate_uv=t,px_per_m=stats(d),anisotropy=stats(r))
        return rec,(x,vc,base,orm,bd,od,np.full(len(x),mat))
    def values(side,vc,base,orm,slots):
        ta,tb=side[:,0],side[:,1:]
        vals=np.empty((len(ta),opts.samples,5))
        t=((np.arange(opts.samples)+.5)/opts.samples)[None,:,None]
        for mat in np.unique(slots[ta]):
            k=np.flatnonzero(slots[ta]==mat)
            def mix(v):
                pair=v[ta[k,None],tb[k]]
                return pair[:,:1]*(1-t)+pair[:,1:]*t
            p=pbr(mat)
            rgb=mix(vc)*p.get('baseColorFactor',[1]*4)[:3]
            if 'baseColorTexture' in p:
                pic,wrap=tex(p['baseColorTexture'])
                rgb*=fetch(pic,mix(base),wrap,True)
            vals[k,:,:3]=rgb
            mr=np.array([p.get('roughnessFactor',1),p.get('metallicFactor',1)])
            if 'metallicRoughnessTexture' in p:
                pic,wrap=tex(p['metallicRoughnessTexture'])
                mr=mr*fetch(pic,mix(orm),wrap,False)[:,:,1:]
            vals[k,:,3:]=mr
        return vals
    def analyse(parts,node):
        x,vc,base,orm,bd,od,slots=(np.concatenate(c) for c in zip(*parts))
        pts=x.reshape(-1,3)
        key=np.rint(pts/opts.grid) if opts.grid else pts
        _,idx=np.unique(key,axis=0,return_inverse=True)
        idx=idx.reshape(-1,3)
        ed=np.stack([idx,np.roll(idx,-1,axis=1)],axis=2).reshape(-1,2)
        fw=ed[:,0]<ed[:,1]
        _,inv,count=np.unique(np.sort(ed,axis=1),axis=0,return_inverse=True,return_counts=True)
        inv=inv.ravel()
        perm=np.flatnonzero((ed[:,0]!=ed[:,1])&(count[inv]==2))
        pair=perm[np.argsort(inv[perm])].reshape(-1,2)
        opposing=fw[pair[:,0]]!=fw[pair[:,1]]
        out=dict(name=node,open=int(sum(count==1)),nonmanifold=int(sum(count>2)),same_winding=int(sum(~opposing)),groups={})
        if not opposing.any():return out
        def side(ids):
            ti,a=divmod(ids,3)
            b=(a+1)%3
            return np.stack((ti,np.where(fw[ids],a,b),np.where(fw[ids],b,a)),axis=1)
        l,r=(side(row) for row in pair[opposing].T)
        def ends(k,v):return v[k[:,0,None],k[:,1:]]
        def split(v):
            a,b=ends(l,v),ends(r,v)
            return (np.abs(a-b)>1e-6).any(axis=(1,2))
        uvb,uvm=split(base),split(orm)
        a,b=l[:,0],r[:,0]
        if np.any(slots[a]!=slots[b]):
            classes={int(s):alias.get(name(s),name(s)) for s in np.unique(slots)}
            regions=np.array([classes[s] for s in slots])
            same=regions[a]==regions[b]
        else:same=np.ones(len(a),bool)
        bound=slots[a]!=slots[b]
        same_mat_seam=~bound&(uvb|uvm)
        tagged=bound&same
        segments=ends(l,x)
        def keys(lines):
            return [','.join(str(x) for x in q) for q in np.rint(lines.reshape(-1,6)*1e6).astype(np.int64)]
        if tagged.any():
            report['anchors'][node]=keys(segments[tagged])
        if opts.seams and same_mat_seam.any():
            report['seam_anchors'][node]=keys(segments[same_mat_seam])
        def match(bucket,tag):
            if node not in bucket:return np.zeros(len(l),bool)
            wanted=set(bucket[node])
            tracked_here=np.array([q in wanted for q in keys(segments)])
            out[tag+'_expected']=len(bucket[node])
            out[tag+'_hits']=int(tracked_here.sum())
            return tracked_here
        track=match(anchors,'track')
        seam_track=match(seam_anchors,'seam_track')
        out.update(paired=len(l),base_seams=int(uvb.sum()),mr_seams=int(uvm.sum()),
                   material_boundaries=int(bound.sum()),alias_boundaries=int(tagged.sum()))
        for group,mask in [('alias',tagged),('same_slot_uv',same_mat_seam),('other_material',bound&~same),('tracked',track),('tracked_uv',seam_track)]:
            if not mask.any():continue
            first,second=l[mask],r[mask]
            delta=np.abs(values(first,vc,base,orm,slots)-values(second,vc,base,orm,slots))
            def density_ratio(d):
                x,y=d[a[mask]],d[b[mask]]
                return np.maximum(x,y)/np.minimum(x,y)
            items=dict(base_rgb_abs_max=delta[:,:,:3].max(axis=2),rough_abs=delta[:,:,3],metal_abs=delta[:,:,4],
                       base_density_ratio=density_ratio(bd),mr_density_ratio=density_ratio(od))
            for key,v in items.items():totals[group][key].append(v.ravel())
            out['groups'][group]=dict(edges=int(mask.sum()),**{key:stats(v) for key,v in items.items()})
        return out
    for i,n in enumerate(g['nodes']):
        if 'mesh' not in n:continue
        node=n.get('name','node#'+str(i))
        if opts.node and not any(fnmatch.fnmatchcase(node,q) for q in opts.node):continue
        try:
            if 'skin' in n or 'EXT_mesh_gpu_instancing' in n.get('extensions',{}):raise ValueError('Skinned or GPU instanced')
            m=world(i)
            records,parts=zip(*(unpack(p,p.get('material',-1)) for p in g['meshes'][n['mesh']]['primitives']))
            entry=analyse(parts,node)
            entry['id']=i
            entry['primitives']=records
            report['meshes'].append(entry)
        except (ValueError,IndexError,KeyError,OSError,TypeError) as e:
            report['skipped'].append({'name':node,'id':i,'reason':str(e)})
    for group,items in totals.items():
        report['totals'][group]={key:stats(np.concatenate(values)) for key,values in items.items()}
        report['totals'][group]['edges']=sum(x['groups'].get(group,{}).get('edges',0) for x in report['meshes'])
    rows=report['meshes']
    counts=Counter(x['name'] for x in rows)
    report['duplicate_names']=[s for s,num in counts.items() if num>1]
    report['tracked_expected']=sum(len(q) for q in anchors.values())
    report['tracked_found']=sum(x.get('track_hits',0) for x in rows)
    report['tracked_uv_expected']=sum(len(q) for q in seam_anchors.values())
    report['tracked_uv_found']=sum(x.get('seam_track_hits',0) for x in rows)
    report['partial']=bool(not rows or report['skipped'] or report['tracked_expected']!=report['tracked_found']
                           or report['tracked_uv_expected']!=report['tracked_uv_found']
                           or (opts.track and not (anchors or seam_anchors))
                           or (report['duplicate_names'] and (anchors or seam_anchors or report['anchors'] or report['seam_anchors'])))
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('asset',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('--alias',action='append',default=[],metavar='EDGE=BODY',help='Equivalent surface slots, repeatable, exact names')
    p.add_argument('--node',action='append',default=[],help='Case-sensitive glob, repeatable')
    p.add_argument('--samples',type=int,default=7,help='Interior samples per edge')
    p.add_argument('--seams',action='store_true',help='Also store same-slot UV seam anchors for later comparison')
    p.add_argument('--grid',type=float,default=0.,help='World weld grid in metres, default exact')
    p.add_argument('--track',type=Path,help='Earlier JSON to match former alias edges by geometry')
    args=p.parse_args()
    if args.samples<1 or args.grid<0 or not math.isfinite(args.grid):p.error('Require samples>=1 and grid>=0')
    if any(t.count('=')!=1 or not all(t.split('=')) for t in args.alias):p.error('Expected EDGE=BODY')
    if args.output.resolve() in [args.asset.resolve(),args.track and args.track.resolve()]:p.error('Use a new output path')
    result=run(args)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print('Meshes',len(result['meshes']),'skipped',len(result['skipped']),'tracked',result['tracked_found'],'/',result['tracked_expected'])
    for typ,fields in result['totals'].items():
        print(typ,fields['edges'],'edges, mean deltas RGBmax, R, M',*[fields[k]['mean'] for k in ('base_rgb_abs_max','rough_abs','metal_abs')])
    if result['partial']:raise SystemExit('Partial audit. Check skipped nodes and tracked edges.')

