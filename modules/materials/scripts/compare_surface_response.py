"""Paired appearance audit of two finished Skill bakes with routing controls.

Report material distributions and spatial contrasts, never a quality score.
Requires NumPy and Pillow. Reads actual embedded RGB8 maps one at a time.
"""
import argparse, hashlib, io, json, struct
from pathlib import Path
import numpy as np
from PIL import Image
from audit_ao_layer import confined,digest

LUMA=np.array([.2126,.7152,.0722],'f')
def require(cond,reason):
    if not cond:raise ValueError(reason)

def routes(a,k,limit=100000):
    """Uniform random supported samples within a node/zone. Exclude padding.
    A sampled offset is valid only if the entire intervening run is supported
    by the same receiver. No wrapping or interpolation through the gutter.
    """
    require(a.ndim==3 and a.shape[-1]==3 and a.dtype==np.uint8,'RGB8 node map required')
    h,w=a.shape[:2]
    rr=np.random.default_rng(int(hashlib.sha256(k.encode('utf8')).hexdigest()[:8],16))
    valid=(a[:,:,0]!=0)|(a[:,:,1]!=0)
    counts=np.count_nonzero(valid,axis=1)
    c=np.cumsum(counts);total=int(c[-1])
    require(total>0,'No live receiver '+k)
    seq=np.sort(rr.choice(total,min(limit,total),replace=False))
    y=np.searchsorted(c,seq,side='right')
    x=np.empty_like(y)
    base=np.r_[0,c[:-1]]
    for r in np.unique(y):
        start,end=np.searchsorted(y,[r,r+1])
        x[start:end]=np.flatnonzero(valid[r])[seq[start:end]-base[r]]
    anchor=a[y,x]
    # Trace each direction independently. A valid run along a thin edge strip
    # must survive even when the perpendicular offset falls outside the island.
    ok_x=np.ones(x.shape,bool)
    ok_y=ok_x.copy()
    spans={}
    for step in range(1,13):
        ok_x&=(x+step<w)
        ok_y&=(y+step<h)
        ix=np.flatnonzero(ok_x)
        iy=np.flatnonzero(ok_y)
        ok_x[ix]&=(a[y[ix],x[ix]+step]==anchor[ix]).all(axis=1)
        ok_y[iy]&=(a[y[iy]+step,x[iy]]==anchor[iy]).all(axis=1)
        if step in (1,4,12):
            spans[step]=((y[ok_x],x[ok_x]),(y[ok_y],x[ok_y]))
    return dict(texels=total,points=len(x),size=[w,h]),(y,x),spans

def measure(metrics,indices,spans,read):
    out=metrics.copy()
    out['spatial']={step:dict(n=len(h[0])+len(v[0]),nx=len(h[0]),ny=len(v[0]))
                    for step,(h,v) in spans.items()}
    for channel in ('Color','ORM','NormalGL'):
        q=read(channel)
        require(list(q.shape)==[out['size'][1],out['size'][0],3] and q.dtype==np.uint8,'Use equal-size RGB8 textures')
        a=q[indices].astype('f')
        if channel=='Color':
            values=a@LUMA
            out['median_rgb8']=np.median(a,axis=0).tolist()
            out['span_y8']=float(np.percentile(values,90)-np.percentile(values,10))
            out['clip_colour']=float(np.mean(np.max(a,axis=1)>=254))
        if channel=='ORM':
            out['ao_mean']=float(np.mean(a[:,0])/255)
            out['ao_p10']=float(np.percentile(a[:,0],10)/255)
            out['ao_black']=float(np.mean(a[:,0]<8))
            out['rough_p50']=float(np.median(a[:,1])/255)
            out['metal_fraction']=float(np.mean(a[:,2]>=180))
        if channel=='NormalGL':
            out['slope_rms']=float(np.sqrt(np.mean((a[:,:2]/127.5-1.)**2)))
            out['below_surface']=float(np.mean(a[:,2]<127))
        for step,((hy,hx),(vy,vx)) in spans.items():
            if not (len(hy) or len(vy)):continue
            dx=q[hy,hx].astype('f')-q[hy,hx+step]
            dy=q[vy,vx].astype('f')-q[vy+step,vx]
            dst=out['spatial'][step]
            for label,diff in [('x',dx),('y',dy),('',np.concatenate([dx,dy]))]:
                if not len(diff):continue
                group=dst.setdefault(label,{}) if label else dst
                if channel=='Color':
                    light=diff@LUMA
                    group.update(luma=float(np.mean(abs(light))),chroma=float(np.mean(abs(diff-light[:,None]))))
                if channel=='ORM':
                    for ix,key in enumerate(('ao','roughness','metallic')):
                        group[key]=float(np.mean(abs(diff[:,ix]))/255)
                if channel=='NormalGL':group['slope']=float(np.mean(abs(diff[:,:2]))/127.5)
        del q
    return out

def decode(raw):
    with Image.open(raw,formats=['PNG']) as img:
        require(img.mode=='RGB','Expected lossless packed RGB8')
        return np.asarray(img)
def indexed(fp,total):
    magic,version,size,length,kind=struct.unpack('<4sIII4s',fp.read(20))
    require((magic,version,size,kind)==(b'glTF',2,total,b'JSON') and 0<length<total-28,'Invalid GLB header')
    doc=json.loads(fp.read(length))
    limit,typ=struct.unpack('<I4s',fp.read(8))
    start=fp.tell()
    require(typ==b'BIN\0' and limit+start==total,'Expect embedded image data')
    def member(key,n):
        require(type(n)==int and 0<=n<len(doc[key]),'Invalid '+key+' index')
        return doc[key][n]
    todo=list(member('scenes',doc.get('scene',0))['nodes'])
    used=set();seen=set()
    while todo:
        i=todo.pop()
        if i in seen:continue
        seen.add(i)
        node=member('nodes',i);todo.extend(node.get('children',[]))
        if 'mesh' not in node:continue
        for part in member('meshes',node['mesh'])['primitives']:
            if 'POSITION' in part['attributes']:used.add(part['material'])
    def location(ref):
        require('KHR_texture_transform' not in ref.get('extensions',{}),'Use original receiver UVs or explicitly remap the labels')
        src=member('textures',ref['index'])['source']
        bv=member('bufferViews',member('images',src)['bufferView'])
        offset=bv.get('byteOffset',0);n=bv['byteLength']
        require(bv['buffer']==0 and 0<=offset<offset+n<=limit,'Invalid map offset')
        return start+offset,n,ref.get('texCoord',0)
    slots={}
    for idx in sorted(used):
        mat=member('materials',idx);key=mat['name']
        require(key and key not in slots,'Need unique active material names')
        group=mat['pbrMetallicRoughness']
        orm=location(group['metallicRoughnessTexture'])
        require(orm==location(mat['occlusionTexture']),'Missing shared R/G/B semantics')
        slots[key]=dict(ORM=orm,Color=location(group['baseColorTexture']),NormalGL=location(mat['normalTexture']))
        require({r[2] for r in slots[key].values()}=={0},'Require the same registered primary UV set')
        slots[key]['response']={'ao':mat['occlusionTexture'].get('strength',1.),
            'normal':mat['normalTexture'].get('scale',1.), 'roughness':group.get('roughnessFactor',1.),
            'metal':group.get('metallicFactor',1.),'color':group.get('baseColorFactor',[1.,1.,1.,1.])[:3]}
    return slots

def inspect(root,limit=100000):
    doc=json.loads(confined(root,'evidence/ao-response.json').read_text('utf-8-sig'))
    asset=confined(root,'exports/asset.glb')
    require(digest(asset)==doc['asset_sha256'],'Stale material controls')
    out={}
    with asset.open('rb') as fp:
        groups=indexed(fp,asset.stat().st_size)
        require(set(groups)==set(doc['controls']) and groups,'Control coverage mismatch')
        for key,maps in groups.items():
            rec=doc['controls'][key]
            labels=confined(root,rec['nodes'])
            require(digest(labels)==rec['nodes_sha256'],'Missing node labels for '+key)
            metrics,indices,spans=routes(decode(labels),key,limit)
            def read(kind):
                offset,count,_=maps[kind]
                fp.seek(offset)
                raw=fp.read(count)
                if kind=='ORM':
                    require(hashlib.sha256(raw).hexdigest()==digest(confined(root/'Textures',rec['orm'])),'Output not embedded')
                return decode(io.BytesIO(raw))
            out[key]=measure(metrics,indices,spans,read)
            out[key]['response']=maps['response']
    require(digest(asset)==doc['asset_sha256'],'Model changed during review')
    return dict(asset=doc['asset_sha256'],slots=out)

def concerns(x,y):
    # Diagnostic prompts, never quality targets. Compare only like-density slots.
    tags=[]
    if x.get('response')!=y.get('response'):tags.append('changed_shader_factors')
    if x['size']!=y['size'] or abs(x['texels']-y['texels'])>.03*min(x['texels'],y['texels']):return tags
    def register(d):
        return [d['spatial'][i] if i in d['spatial'] else d['spatial'][str(i)] for i in (1,4,12)]
    a,b=register(x),register(y)
    if min(t['n'] for t in a+b)<64:return tags+['sparse_long_runs']
    for k,floor in [('luma',.20),('chroma',.17),('slope',.003),('roughness',.003)]:
        delta=[v[k]-u[k] for u,v in zip(a,b)]
        if all(delta[j]<-max(floor,.22*a[j][k]) for j in (1,2)):
            tags.append('check_lost_scales_'+k)
        if delta[0]>max(2*floor,a[0][k]*.7) and all(delta[j]<max(floor,.07*a[j][k]) for j in (1,2)):
            tags.append('check_noise_only_'+k)
    return tags

def compare(left,right,limit=100000):
    require(type(limit)==int and 256<=limit<=1000000,'Choose 256..1000000 samples per slot')
    a,b=inspect(left,limit),inspect(right,limit)
    out={}
    for key in sorted(set(a['slots'])|set(b['slots'])):
        x,y=a['slots'].get(key),b['slots'].get(key)
        status=[]
        if not (x and y):status.append('unpaired')
        elif x['size']!=y['size']:status.append('different_resolution')
        elif abs(x['texels']-y['texels'])/min(x['texels'],y['texels'])>.03:status.append('check_density')
        if x and y:
            status.extend(concerns(x,y))
            if y['ao_black']>max(.001,x['ao_black']+.001):status.append('review_crushing')
            if y['clip_colour']>max(.01,x['clip_colour']+.01):status.append('review_highlights')
            if y['below_surface']>.001:status.append('review_normals')
            if min(x['spatial'][1]['n'],y['spatial'][1]['n'])<64:status.append('sparse')
        out[key]=dict(before=x,after=y,review=status)
    return {'schema':'paired-surface-v1','before':a['asset'],'after':b['asset'],'slots':out,
            'readme':'Raw texture codes at active slots. n counts in-zone directional pairs (nx+ny). response lists glTF shader factors. Compare distributions, not UV coordinates. Check scale and coverage with the actual artwork and a matching camera. Higher contrast alone is not a quality metric.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('previous',type=Path)
    p.add_argument('current',type=Path)
    p.add_argument('report',type=Path)
    p.add_argument('--samples',type=int,default=100000)
    args=p.parse_args()
    require(args.report.suffix.lower()=='.json' and not args.report.exists(),'Choose a new JSON report path')
    result=compare(args.previous.resolve(),args.current.resolve(),args.samples)
    with args.report.open('x',encoding='utf8') as dest:
        json.dump(result,dest,ensure_ascii=False,indent=2,allow_nan=False)
    print('Compared',len(result['slots']),'slots.')
    for k,rec in result['slots'].items():
        if rec['review']:print(k,rec['review'])

