"""Measure selective GLB sampling budgets. Density is a capacity check, not a sharpness score."""
from pathlib import Path
from collections import defaultdict
import sys,math
from flow import need
from texture_sampling import view_mm,diagnose,target

def validate(plan):
    from structure_gate import words,num,unique
    specs=plan['detail_regions']
    need(type(specs) is list and specs,'Specify a nonempty set of verified close-ups')
    named=set()
    for d in specs:
        need(d['zone'] in plan['zones'] and unique(d['parts']) and words(d['reason']),'Provide existing parts, zone and a feature justification')
        need(num(d['feature_mm']) and d['feature_mm']>0 and num(d['minimum_px']) and d['minimum_px']>=2,'Specify feature size in mm and at least two texels per feature')
        need(not named.intersection(d['parts']),'One registered budget per part')
        if 'view' in d:
            view_mm(d['view'])
        if 'probe_mm' in d:
            need(num(d['probe_mm']) and 0<d['probe_mm']<=d['feature_mm'],'Invalid physical probe step')
        named.update(d['parts'])
    return named

def stats(areas,texels,short=None):
    import numpy as np
    aa,tt=map(lambda x:np.asarray(x,dtype=float),(areas,texels))
    need(len(aa)>0 and aa.shape==tt.shape and np.isfinite(aa).all() and np.isfinite(tt).all()
         and np.min(aa)>0 and np.min(tt)>=0,'Invalid triangle area or texture footprint')
    rho=np.sqrt(tt/aa)
    ix=np.argsort(rho)
    mark=np.searchsorted(np.cumsum(aa[ix]),aa.sum()*.1)
    out=dict(p10=float(rho[ix[mark]]),mean_area_density=float(math.sqrt(tt.sum()/aa.sum())),
                area_mm2=float(aa.sum()),triangles=int(len(aa)))
    if short is not None:
        sd=np.asarray(short,dtype=float)
        need(sd.shape==aa.shape and np.isfinite(sd).all() and np.min(sd)>=0,'Invalid texture stretch')
        ix=np.argsort(sd)
        k=np.searchsorted(np.cumsum(aa[ix]),aa.sum()*.1)
        out['p10_short']=float(sd[ix[k]])
    return out

def evaluate(path,plan):
    import numpy as np
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'modules/materials/scripts'))
    from audit_surface_uv import read,frame
    from closeup_texture import shortest
    required=validate(plan)
    shots={n:d['view'] for d in plan['detail_regions'] if 'view' in d for n in d['parts']}
    g,acc,picture,digest=read(path)
    roots=g['scenes'][g.get('scene',0)]['nodes']
    q=[(n,np.eye(4)) for n in roots]
    seen=set()
    by={}
    sizes={}
    while q:
        index,parent=q.pop()
        need(index not in seen,'Scene cycle or multi-parented node')
        seen.add(index)
        node=g['nodes'][index];world=parent@frame(node)
        q.extend((child,world) for child in node.get('children',[]))
        name=node.get('name')
        if name not in required or 'mesh' not in node:continue
        need(name not in by and 'skin' not in node and 'EXT_mesh_gpu_instancing' not in node.get('extensions',{}),'Expected unique static part '+name)
        areas=[];samples=[];short=[];channels=[]
        for pr in g['meshes'][node['mesh']]['primitives']:
            need(pr.get('mode',4)==4 and not pr.get('targets'),'Expected baked triangle mesh '+name)
            attr=pr['attributes']
            mat=g['materials'][pr['material']]
            pbr=mat['pbrMetallicRoughness']
            xyz=acc(attr['POSITION']).astype(float)@world[:3,:3].T*1000
            tri=(acc(pr['indices']) if 'indices' in pr else np.arange(len(xyz))).reshape(-1,3)
            pos=xyz[tri]
            a=.5*np.linalg.norm(np.cross(pos[:,1]-pos[:,0],pos[:,2]-pos[:,0]),axis=1)
            sizes_primitive=[];widths=[]
            for key,info in [('base',pbr.get('baseColorTexture')),('rough-metal',pbr.get('metallicRoughnessTexture')),('normal',mat.get('normalTexture'))]:
                need(info and not info.get('extensions'),'Use baked base, normal, metallic-roughness maps and static UVs on '+name)
                tex=g['textures'][info['index']]
                need('source' in tex and not tex.get('extensions'),'Expected embedded PNG/JPEG texture')
                pic=tex['source']
                if pic not in sizes:
                    sizes[pic]=picture(pic).shape[1::-1]
                    picture.cache_clear()
                uv=acc(attr['TEXCOORD_'+str(info.get('texCoord',0))])[tri].astype(float)
                d=(uv[:,1:]-uv[:,:1])*sizes[pic]
                if name in shots:widths.append(shortest(pos,uv*sizes[pic]))
                sizes_primitive.append(.5*np.abs(d[:,0,0]*d[:,1,1]-d[:,0,1]*d[:,1,0]))
                if name in shots:
                    channels.append(dict(slot=mat.get('name') or str(pr['material']),slot_index=pr['material'],channel=key,size=list(sizes[pic]),**stats(a,sizes_primitive[-1],widths[-1])))
            areas.append(a);samples.append(np.minimum.reduce(sizes_primitive))
            if widths:short.append(np.minimum.reduce(widths))
        by[name]=stats(np.concatenate(areas),np.concatenate(samples),np.concatenate(short) if short else None)
        if name in shots:
            v=shots[name]
            by[name]['texels_per_pixel']=by[name]['p10_short']*view_mm(v)/v['height_px']
            by[name]['channels']=channels
    result=dict(asset_sha256=digest,parts=by)
    if shots:result['diagnosis']=diagnose(plan,result)
    return result

def failed(plan,result,digest):
    issues=[]
    if result.get('asset_sha256')!=digest:return ['detail-map-binding']
    for d in plan['detail_regions']:
        for name in d['parts']:
            r=result.get('parts',{}).get(name,{})
            density=r.get('p10')
            if type(density) not in (float,int) or not math.isfinite(density) or density*d['feature_mm']<d['minimum_px']:
                issues.append('sampling/'+name)
            if 'view' in d:
                v=d['view']
                short=r.get('p10_short')
                if type(short) not in (float,int) or not math.isfinite(short) or short<=0 or (
                        short*view_mm(v)<v['height_px']*v['texels_per_pixel'] or
                        short*d['feature_mm']<d['minimum_px']):
                    issues.append('closeup/'+name)
                channels=r.get('channels',[])
                if channels and any(type(q.get('p10_short')) not in (float,int) or not math.isfinite(q['p10_short']) or q['p10_short']<target(d) for q in channels):
                    issues.append('channel/'+name)
    return issues

if __name__=='__main__':
    from flow import read,write
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('plan',type=Path);ap.add_argument('model',type=Path);ap.add_argument('out',type=Path)
    ap.add_argument('--viewer',type=Path,help='Optional device report for this GLB and reviewed panel')
    a=ap.parse_args()
    p=read(a.plan)
    r=evaluate(a.model,p)
    if a.viewer:r['diagnosis']=diagnose(p,r,read(a.viewer))
    r['failures']=failed(p,r,r['asset_sha256'])
    need(a.out.resolve() not in {x.resolve() for x in (a.plan,a.model,a.viewer) if x},'Choose a separate output path')
    write(a.out,r)
    need(not r['failures'],'Check local texel coverage: '+', '.join(r['failures']))
