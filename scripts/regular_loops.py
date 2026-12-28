"""Remove only closed, redundant rows of real Blender quads on static GLB copies.
No free edge collapse. Every retained corner is one exact original attribute tuple.
The mask follows the edited polygons and never infers quads from a triangle mesh.
"""
from pathlib import Path
import sys, math, json, struct, hashlib, base64, gzip, copy
from collections import Counter
import numpy as np

def require(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def read_file(p):
    b=Path(p).read_bytes()
    magic,ver,s,n,tag=struct.unpack_from('<4sIII4s',b)
    require((magic,ver,s,tag)==(b'glTF',2,len(b),b'JSON'),'Malformed GLB')
    j=json.loads(b[20:20+n])
    size,tag=struct.unpack_from('<I4s',b,20+n)
    require(tag==b'BIN\0' and size+28+n==s and len(j['buffers'])==1 and j['buffers'][0]['byteLength']<=size,'Missing binary')
    return j,memoryview(b)[28+n:],sha(b)
def triangles(j):
    total=0
    for m in j['meshes']:
        for p in m['primitives']:
            n=j['accessors'][p.get('indices',p['attributes']['POSITION'])]['count']
            require(p.get('mode',4)==4 and n>0 and n%3==0,'Expected triangle mesh')
            total+=n//3
    return total
def piece(doc,buf,k):
    view=doc['bufferViews'][k]
    off=view.get('byteOffset',0);end=off+view['byteLength']
    require(view.get('buffer')==0 and 0<=off<end<=len(buf) and not view.get('extensions'),'Invalid or compressed view')
    return buf[off:end]
def attr(doc,buf,k):
    a=doc['accessors'][k];bv=a['bufferView']
    require(not a.get('sparse') and not a.get('extensions'),'Unpack sparse or extended data first')
    dtype=np.dtype({5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
    width={'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1}[a['type']]
    return np.ndarray((a['count'],width),dtype,buffer=piece(doc,buf,bv),offset=a.get('byteOffset',0),
                      strides=(doc['bufferViews'][bv].get('byteStride',width*dtype.itemsize),dtype.itemsize))
def length(z):return np.linalg.norm(z,axis=-1)
def dot(x,y):return np.sum(x*y,axis=-1)
def unit(x):return x/np.maximum(1e-28,length(x)[...,None])
def signed(x,y):return x[...,0]*y[...,1]-x[...,1]*y[...,0]
def pair_edges(a,b):
    # Reject ambiguous, unmatched or same-direction edges.
    radix=max(int(a.max()),int(b.max()))+1
    key=np.minimum(a,b).astype('i8')*radix+np.maximum(a,b)
    order=np.argsort(key);s=key[order]
    ii=np.flatnonzero((s[1:]==s[:-1]) & np.r_[True,s[1:-1]!=s[:-2]] & np.r_[s[1:-1]!=s[2:],True])
    l,r=order[ii],order[ii+1];good=(a[l]==b[r])&(b[l]==a[r])&(a[l]!=b[l])
    l,r=l[good],r[good];out=np.full(len(a),-1,'i4');out[l]=r;out[r]=l
    return out
def cyclic(i,step):return (i//4)*4+(i+step)%4

class Part:
    def __init__(self,j,blob,key,p,wire):
        self.key=key;self.p=p;self.name=j['meshes'][int(key.split(':')[0])].get('name',key)
        self.t=attr(j,blob,p['indices']).reshape(-1,3).astype('i4')
        self.arr={n:attr(j,blob,k) for n,k in p['attributes'].items()}
        self.pos=self.arr['POSITION'].astype('f8')
        require(np.isfinite(self.pos).all() and len(self.t)>0 and self.t.max()<len(self.pos) and self.t.min()>=0,'Invalid geometry')
        packed=wire['masks'].get(key)
        self.mask=np.frombuffer(gzip.decompress(base64.b64decode(packed)),'u1') if packed else np.full(len(self.t),7,'u1')
        require(len(self.mask)==len(self.t) and self.mask.max()<=7,'Invalid edge data')
        self.selected=[]
    def candidates(self):
        # A 2-triangle polygon has a single source-hidden diagonal with both
        # triangles carrying two boundary bits. A fan's internal sides cannot qualify.
        mask=self.mask
        hit=np.flatnonzero((mask==3)|(mask==5)|(mask==6))
        if len(hit)<32:return []
        corner=np.array([0,0,0,2,0,1,0,0])[mask[hit]]
        a,b,c=(self.t[hit,(corner+i)%3] for i in (1,2,0))
        twin=pair_edges(a,b)
        x=np.flatnonzero(twin>np.arange(len(twin)))
        if len(x)<12:return []
        y=twin[x]
        q=np.stack([a[x],c[y],b[x],c[x]],1)
        face=np.stack([hit[x],hit[y]],1)
        _,v=np.unique(self.pos,axis=0,return_inverse=True);v=v.reshape(-1)
        # A point touching even one non-quad, material end or cap cannot be removed.
        not_quad=np.ones(len(self.t),bool);not_quad[face]=False
        valid=np.bincount(v[q].ravel(),minlength=int(v.max())+1)==4
        valid[v[self.t[not_quad]]]=False
        vert=q.reshape(-1);geo=v[vert];eid=np.arange(len(vert),dtype='i4')
        nxt=cyclic(eid,1);opp=pair_edges(geo,geo[nxt])
        ok=(opp>=0)&valid[geo]&valid[geo[nxt]]&(vert==vert[nxt[opp]])&(vert[nxt]==vert[opp])
        # Across each longitudinal seam the two chart copies stay separate.
        # Along the removed edge both sides must use the exact same attributes.
        step=nxt[opp[nxt]];ok &= (opp[nxt]>=0)&(geo[step]==geo[nxt])
        loops=[];seen=bytearray(len(vert));forward=step.tolist();other=opp.tolist();good=ok.tolist()
        for start in np.flatnonzero(ok).tolist():
            if seen[start]:continue
            e=start;chain=[]
            while good[e] and not seen[e]:
                chain.append(e);seen[e]=seen[other[e]]=1;e=forward[e]
            if e==start and len(chain)>=6:loops.append(chain)
        if not loops:return []
        self.face=face
        sel=np.array([k for l in loops for k in l],dtype='i4');opp2=opp[sel]
        # (A,B,C,D) and (B,A,E,F) -> (C,D,E,F).
        combined=np.stack([vert[cyclic(k,d)] for k in (sel,opp2) for d in (2,3)],1)
        left=np.stack([vert[sel],vert[nxt[sel]]],1)
        one=combined[:,[1,0]];two=combined[:,[2,3]]
        p0,p1,p2=self.pos[one],self.pos[left],self.pos[two]
        u=p1-p0;d=p2-p0;w=p2-p1
        frac=dot(u,d)/np.maximum(dot(d,d),1e-25)
        drift=length(u-d*frac[...,None])
        bend=1-dot(unit(u),unit(w))
        extent=max(float(np.max(np.ptp(self.pos,axis=0))),1e-9)
        # Reject detail ridges, cap edges, doubled-back folds and extreme row spacing.
        accept=(frac>.075)&(frac<.925)&(bend<.118)&(drift<extent*.0045)
        uv_err=np.zeros_like(drift)
        for name,data in self.arr.items():
            if name.startswith('TEXCOORD_'):
                tex=data.astype('f8');x0,x1,x2=tex[one],tex[left],tex[two]
                delta=length((x1-x0)-(x2-x0)*frac[...,None])
                uv_err=np.maximum(uv_err,delta)
                accept &= delta<np.maximum(.00012,np.minimum(.0016,.14*length(x2-x0)))
                c0,c1,c2,c3=tex[combined].transpose(1,0,2)
                da=signed(c1-c0,c2-c0);db=signed(c2-c0,c3-c0)
                dc=signed(c1-c0,x1[:,0]-c0)
                accept &= ((da*db>1e-26)&(dc*da>0))[:,None]
            if name=='NORMAL':
                nx=unit(data[one]*(1-frac[...,None])+data[two]*frac[...,None])
                accept &= dot(data[left],nx)>.975
        p=self.pos[combined]
        g1=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]);g2=np.cross(p[:,2]-p[:,0],p[:,3]-p[:,0])
        accept &= (dot(unit(g1),unit(g2))>.65)[:,None]
        if 'NORMAL' in self.arr:
            nn=self.arr['NORMAL'][combined]
            accept &= ((dot(g1,nn[:,[0,1,2]].mean(1))>0)&(dot(g2,nn[:,[0,2,3]].mean(1))>0))[:,None]
        lens=length(p-np.roll(p,1,axis=1));asp=lens.max(1)/np.maximum(lens.min(1),1e-14)
        score=(drift/extent*2+bend*.02+uv_err*2).max(1)
        sizes=np.array([len(z) for z in loops]);starts=np.r_[0,sizes.cumsum()[:-1]]
        batches=[]
        for k,(st,size) in enumerate(zip(starts,sizes)):
            end=st+size;t=slice(st,end)
            if not accept[t].all():continue
            faces=np.stack([sel[t]//4,opp2[t]//4],1)
            if np.unique(faces).size!=2*size or np.unique(geo[sel[t]]).size!=size:continue
            # Penalize elongated patches. A closed strip may not cross itself.
            cost=score[t].mean()+score[t].max()*.24+max(0,np.median(asp[t])-3)*.0003
            batches.append((float(cost),self,faces.copy(),combined[t].copy(),float(drift[t].max()/extent),float(uv_err[t].max())))
        return batches
    def output(self):
        if not self.selected:return self.t,self.mask
        keep=np.ones(len(self.t),bool)
        extra=[]
        for faces,c in self.selected:
            keep[self.face[faces]]=False
            extra.append(c[:,[0,1,2,0,2,3]].reshape(-1,3))
        n=sum(len(u) for u in extra)//2
        require((~keep).sum()==n*4,'Intersecting strips')
        return np.vstack([self.t[keep],*extra]),np.r_[self.mask[keep],np.tile(np.array([5,3],'u1'),n)]

def encode(j,blob,parts,masks):
    doc=copy.deepcopy(j);data=bytearray()
    doc['bufferViews']=[];doc['accessors']=[]
    def view(x,target=None):
        v=dict(buffer=0,byteOffset=len(data),byteLength=len(x))
        if target:v['target']=target
        data.extend(x);data.extend(b'\0'*(-len(data)%4))
        doc['bufferViews'].append(v)
        return len(doc['bufferViews'])-1
    shared={}
    def store(k,values,target):
        key=(k,target,values.shape,sha(values.tobytes()))
        if key in shared:return shared[key]
        a=copy.deepcopy(j['accessors'][k]);a['count']=len(values);a['byteOffset']=0
        a['bufferView']=view(values.tobytes(),target)
        for n,fun in [('min',np.min),('max',np.max)]:
            if n in a:a[n]=np.atleast_1d(fun(values,axis=0)).tolist()
        doc['accessors'].append(a)
        shared[key]=len(doc['accessors'])-1
        return len(doc['accessors'])-1
    for mi,m in enumerate(doc['meshes']):
        for pi,p in enumerate(m['primitives']):
            key=f'{mi}:{pi}'
            part=parts[key];t,bits=part.output()
            if np.any(bits!=7):
                masks[key]=base64.b64encode(gzip.compress(bits.tobytes(),compresslevel=5,mtime=0)).decode()
            used,remap=np.unique(t.ravel(),return_inverse=True)
            dtype=attr(j,blob,p['indices']).dtype
            require(len(used)<=np.iinfo(dtype).max,'Index width mismatch')
            for n,k in part.p['attributes'].items():
                p['attributes'][n]=store(k,part.arr[n][used],34962)
            p['indices']=store(p['indices'],remap.astype(dtype).reshape(-1,1),34963)
    cache={}
    for img in doc.get('images',[]):
        k=img['bufferView']
        if k not in cache:cache[k]=view(piece(j,blob,k))
        img['bufferView']=cache[k]
    doc['buffers'][0]['byteLength']=len(data)
    h=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode()
    h+=b' '*(-len(h)%4)
    return struct.pack('<4sIII4s',b'glTF',2,28+len(h)+len(data),len(h),b'JSON')+h+struct.pack('<I4s',len(data),b'BIN\0')+data

def process(src,ref,astra,source,out,side,report):
    paths=[src,ref,astra,source,out,side,report]
    require(len(set(p.resolve() for p in paths))==7 and all(not p.exists() for p in paths[-3:]),'Use distinct paths with fresh outputs')
    j,blob,signature=read_file(src)
    w=json.loads(source.read_text('utf-8-sig'))
    vdoc,_,vsha=read_file(ref);adoc,_,asha=read_file(astra)
    n=triangles(j);low=triangles(adoc);high=triangles(vdoc)
    require(low<n and high>low+1 and asha!=vsha,'No valid reduction interval. Review both references and original geometry.')
    require(w.get('sha256')==signature and w.get('triangles')==n and w.get('version')==1 and len(w.get('blend_sha256',''))==64,'Unverified Blender source mask')
    require(not any(j.get(k) for k in ('skins','animations','extensions')) and not any(nd.get('extensions',{}).get('EXT_mesh_gpu_instancing') for nd in j['nodes']),'Unsupported rigged or instanced asset')
    parts={};options=[]
    for mi,m in enumerate(j['meshes']):
        for pi,p in enumerate(m['primitives']):
            require('indices' in p and not p.get('targets') and not p.get('extensions'),'Static indexed Blender export required')
            key=f'{mi}:{pi}'
            part=parts[key]=Part(j,blob,key,p,w)
            options.extend(part.candidates())
    # Moderate default. Prefer a few percent on suitable forms, respect the open interval.
    desired=max(low+1,min(math.ceil(.94*n),high-1,max(int(high*.987),low+1)))
    used={};hist=Counter();rows=0;lost=0;max_uv=0;max_geo=0
    for cost,part,faces,combined,geo_err,uv_err in sorted(options,key=lambda c:c[0]):
        if n-lost<=desired:break
        prev=used.setdefault(part,set())
        ids=set(faces.ravel().tolist())
        if prev&ids or n-lost-len(ids)<=low:continue
        prev.update(ids);part.selected.append((faces,combined))
        lost+=len(ids);rows+=1;hist[part.key]+=len(ids)
        max_uv=max(max_uv,uv_err);max_geo=max(max_geo,geo_err)
    require(low<n-lost<high,'Not enough safe closed quad loops. Rebuild the dense patch without breaking seams.')
    masks={}
    encoded=encode(j,blob,parts,masks) if lost else src.read_bytes()
    osha=sha(encoded);revised=dict(w)
    if lost:
        removed=lost//2
        revised.update(sha256=osha,triangles=n-lost,quad=w['quad']-removed,vertices=w['vertices']-removed,
                       edges=w['edges']-2*removed,masks=masks,evaluated=True,
                       source_wire_sha256=sha(source.read_bytes()),derived_by='regular-quad-loop-removal-v1')
    require(revised['quad']>=0 and revised['vertices']>0 and revised['edges']>0,'Inconsistent polygon counts')
    for f in (out,side,report):f.parent.mkdir(parents=True,exist_ok=True)
    out.write_bytes(encoded)
    target,packed,digest=read_file(out)
    require(sha(encoded)==digest and triangles(target)==n-lost,'Readback failed')
    for name in ('materials','samplers','textures','nodes','scenes'):
        require(j.get(name)==target.get(name),'Changed '+name)
    for a,b in zip(j.get('images',[]),target.get('images',[])):
        require(piece(j,blob,a['bufferView'])==piece(target,packed,b['bufferView']),'Changed image')
    hidden=0
    for key,part in parts.items():
        mi,pi=map(int,key.split(':'));p=target['meshes'][mi]['primitives'][pi]
        t,bits=part.output()
        new=attr(target,packed,p['indices']).reshape(-1,3)
        require(new.shape==t.shape and len(new)==len(bits),'Index count')
        for a,v in p['attributes'].items():
            require(np.array_equal(attr(target,packed,v)[new],part.arr[a][t]),'Vertex attributes changed')
        h=revised['masks'].get(key)
        require((not h and (bits==7).all()) or (h and gzip.decompress(base64.b64decode(h))==bits.tobytes()),'Incorrect wire')
        hidden+=int(np.bincount(bits,minlength=8)@np.array([3,2,2,1,2,1,1,0]))
    require(hidden==2*(n-lost-revised['tri']-revised['quad']-revised['ngon']),'Invalid diagonal count')
    side.write_text(json.dumps(revised,separators=(',',':')),encoding='utf8')
    record=dict(version=1,method='closed-quad-rings',input_sha256=signature,reference_sha256=vsha,astra_sha256=asha,output_sha256=osha,
                input_triangles=n,reference_triangles=high,astra_triangles=low,output_triangles=n-lost,
                output_bytes=out.stat().st_size,passed=True,unchanged=lost==0,removed_triangles=lost,
                wire_sha256=sha(side.read_bytes()),removed_loops=rows,source_quad=w['quad'],output_quad=revised['quad'],
                source_tri=w['tri'],output_tri=revised['tri'],max_loop_uv_drift=max_uv,max_loop_relative_deviation=max_geo,
                removed_by_primitive={k:dict(mesh=parts[k].name,triangles=v) for k,v in hist.items()})
    report.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf8')
    print('REGULAR_LOOPS_OK',low,n-lost,high,rows,record['output_bytes'],flush=True)
    return record

if __name__=='__main__':
    require(len(sys.argv)==8,'INPUT.glb V2FUN.glb ASTRA.glb SOURCE.wire.json OUTPUT.glb OUTPUT.wire.json AUDIT.json')
    process(*map(Path,sys.argv[1:]))
