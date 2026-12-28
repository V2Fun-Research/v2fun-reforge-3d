"""Measure actual post-sculpt geometry in Blender, independently of the brush.
Same connected sheet and separated shells are intentionally distinguished.
Cross-object assembly checks still run via assembly_delta after this pass.
"""
from pathlib import Path
import sys,hashlib,json
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from sculpt_surface_pass import array,geometry,_hash

def components(count,t):
    parent=list(range(count))
    def root(i):
        while i!=parent[i]:
            parent[i]=parent[parent[i]]
            i=parent[i]
        return i
    for x,y,z in t.tolist():
        v=root(x)
        parent[root(y)]=v
        parent[root(z)]=v
    return np.fromiter((root(i) for i in range(count)),np.int64,count=count)

def classify(t,groups,hits):
    linked=[]
    separate=set()
    for a,b in hits:
        if a>=b:continue
        u,v=t[a],t[b]
        if not set(u).isdisjoint(v):continue
        x,y=int(groups[u[0]]),int(groups[v[0]])
        if x==y:linked.append((int(a),int(b)))
        else:separate.add((min(x,y),max(x,y)))
    return linked,separate

def collisions(p,t,groups):
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
    return classify(t,groups,tree.overlap(tree))

def normals(p,t):
    x,y,z=p[t].transpose(1,0,2)
    return np.cross(y-x,z-x)

def registration(mesh):
    h=hashlib.sha256()
    for data,key in [(mesh.loops,'vertex_index'),(mesh.polygons,'loop_start'),
                      (mesh.polygons,'loop_total'),(mesh.polygons,'material_index')]:
        h.update(array(data,key,1,'i').tobytes())
    names=([m.name_full if m else None for m in mesh.materials],mesh.uv_layers.active_index)
    h.update(json.dumps(names,ensure_ascii=False).encode())
    for layer in mesh.uv_layers:
        h.update(layer.name.encode())
        uv=array(layer.data,'uv',2)
        if not np.isfinite(uv).all():raise ValueError('Nonfinite UV on '+mesh.name)
        h.update(uv.tobytes())
    return h.hexdigest()

def capture(names):
    import bpy
    sc=bpy.context.scene
    out={}
    for key in names:
        o=sc.objects[key]
        if o.type!='MESH' or o.modifiers or o.data.shape_keys:
            raise ValueError('Use static evaluated shapes for '+key)
        p,t,_,_=geometry(o,sc.unit_settings.scale_length)
        if not np.isfinite(p).all() or not len(t):raise ValueError('Missing surface '+key)
        out[key]=(p,t,registration(o.data))
    return out

def measure(before,after):
    if before.keys()!=after.keys() or not before:raise ValueError('Missing stroke targets')
    stats={}
    for k,(p0,t0,sig) in before.items():
        p,t,s=after[k]
        if sig!=s or p0.shape!=p.shape or t0.shape!=t.shape:
            raise ValueError('Corner, UV, polygon or material drift on '+k)
        prev,cur=normals(p0,t0),normals(p,t0)
        a0=np.linalg.norm(prev,axis=1)
        a1=np.linalg.norm(cur,axis=1)
        if not np.all(a0>0):raise ValueError('Degenerate input '+k)
        ratios=a1/a0
        if (not np.isfinite(ratios).all() or ratios.min()<=.5 or
            (np.einsum('ij,ij->i',prev,cur)<=0.).any() or
            (np.linalg.norm(normals(p,t),axis=1)<=0).any()):
            raise ValueError('Collapsed or reversed face on '+k)
        groups=components(len(p),t0)
        linked,separate=collisions(p,t,groups)
        original=collisions(p0,t0,groups)[1] if separate else set()
        stats[k]=dict(connected_crossings=len(linked),examples=linked[:4],
                      new_shell_pairs=sorted(separate-original),existing_shell_pairs=len(separate&original),
                      registration=sig,stretch=np.percentile(ratios,[0,2,50,98,100]).tolist(),
                      surface_ratio=float(a1.sum()/a0.sum()),
                      changed_diagonal=int(np.sum((t0!=t).any(1))))
    return stats

def confirm(original,modified,first,last,dest):
    stats=measure(original,modified)
    doc=dict(schema='stroke-continuity-v1',source=first,base=last,parts=stats)
    with dest.open('w',encoding='utf8') as f:json.dump(doc,f,ensure_ascii=False,indent=2,allow_nan=False)
    bad=[k for k,v in stats.items() if v['connected_crossings'] or v['new_shell_pairs']]
    if bad:raise ValueError('Review intersections before baking: '+', '.join(bad))
    return doc

def run(src,out,report,dest):
    import bpy
    if (len({src,out,report,dest})!=4 or out.suffix!='.blend' or src.suffix!='.blend' or
        report.suffix!='.json' or dest.suffix!='.json' or dest.exists()):
        raise ValueError('Use sources, their stroke report and a new output JSON')
    obj=json.loads(report.read_text('utf8'))
    first,last=_hash(src),_hash(out)
    if first!=obj['source_sha256'] or last!=obj['output_sha256']:raise ValueError('Scene mismatch')
    def load(p):
        bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
        bpy.context.view_layer.update()
        return capture(obj['parts'])
    return confirm(load(src),load(out),first,last,dest)

if __name__=='__main__':
    doc=run(*(Path(s).resolve() for s in sys.argv[sys.argv.index('--')+1:]))
    print('Continuity OK',len(doc['parts']))
