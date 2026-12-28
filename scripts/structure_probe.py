"""Blender background process. Trace opaque geometric first hits, without materials or shadows."""
import bpy, numpy as np
import json,sys,math,statistics as st
from collections import Counter
from itertools import groupby
from pathlib import Path
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree

def geometry(path,transform,colliders=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if path.suffix.lower()=='.blend':
        bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    else:
        bpy.ops.import_scene.gltf(filepath=str(path))
    deps=bpy.context.evaluated_depsgraph_get()
    vs=[]; fs=[]; owners=[];offset=0
    for inst in deps.object_instances:
        obj=inst.object
        if obj.type!='MESH' or obj.hide_render or not inst.show_self:continue
        me=obj.data
        if not me.polygons:continue
        v=np.empty((len(me.vertices),3),np.float32)
        me.vertices.foreach_get('co',v.ravel())
        mat=np.array(Matrix(transform)@inst.matrix_world)
        vs.append(v@mat[:3,:3].T+mat[:3,3])
        f=np.empty((len(me.loop_triangles),3),np.int32)
        me.loop_triangles.foreach_get('vertices',f.ravel())
        if colliders is not None and obj.original.name in colliders:
            n=obj.original.name
            if colliders[n] is not None:raise ValueError('Duplicate contact name '+n)
            colliders[n]=BVHTree.FromPolygons(vs[-1].tolist(),f.tolist(),all_triangles=True)
        fs.append(f+offset);offset+=len(v)
        owners.extend([obj.original.name]*len(f))
    if not fs:raise ValueError('No evaluated triangle geometry')
    return BVHTree.FromPolygons(np.vstack(vs).tolist(),np.vstack(fs).tolist(),all_triangles=True),owners

def samples(tree,names,cam,rect,size,parts=()):
    eye=Vector(cam['eye']); front=(Vector(cam['target'])-eye).normalized()
    right=front.cross(Vector((0,0,1))).normalized(); up=right.cross(front)
    w,h=size
    pixel=(cam['height'] if 'height' in cam else 2*math.tan(math.radians(cam['fov'])*.5))/h
    x0,y0,x1,y1=rect
    across=[right*((x+.5-w/2)*pixel) for x in range(x0,x1)]
    hits=[]; depths=[]; counts=Counter(); xy=[]
    for y in range(y0,y1):
        line=[]; dv=up*((h/2-y-.5)*pixel)
        for x,dx in enumerate(across,x0):
            delta=dx+dv
            pt,_,i,_=tree.ray_cast(eye+delta,front) if 'height' in cam else tree.ray_cast(eye,front+delta)
            line.append(i is not None)
            if i is not None:
                if names[i] in parts:xy.append((x+.5,y+.5))
                counts[names[i]]+=1
                depths.append(float((pt-eye).dot(front)))
        hits.append(line)
    return hits,depths,counts,xy

def scan(path,key,plan):
    # No cloud object names are assumed. Only candidate contact pairs are semantic.
    pairs={name:r['drape'] for name,r in plan['zones'].items() if key=='candidate' and 'drape' in r}
    colliders={x:None for d in pairs.values() for x in [d['panel']]+d['contacts']+d['free_of']+d.get('finish_free_of',[])}
    tree,names=geometry(path,plan[key],colliders)
    interfaces={}
    for name,d in pairs.items():
        panel=colliders[d['panel']]
        interfaces[name]={}
        for other in d['contacts']+d['free_of']+d.get('finish_free_of',[]):
            body=colliders[other]
            interfaces[name][other]=None if body is None or panel is None else len(panel.overlap(body))

    out={}
    for q in plan['checks']:
        typ=q['type'];cam=plan['cameras'][q['view']]
        if key=='cloud' and typ in ('pivot','exposed'):continue
        def at(box):return samples(tree,names,cam,box,plan['size'],q.get('parts',()))
        hits,depths,counts,xy=at(q['box'])
        total=len(hits)*len(hits[0])
        result={'pixels':total,'foreground':len(depths),'front':dict(counts.most_common(6))}
        if typ in ('exposed','pivot'):
            if typ=='pivot':
                result.update(center=None,clipped=True)
                if xy:
                    a,b,c,d=q['box']
                    u,v=zip(*xy)
                    result.update(center=[(min(u)+max(u))/2,(min(v)+max(v))/2],
                        clipped=min(u)<=a+.5 or max(u)>=c-.5 or min(v)<=b+.5 or max(v)>=d-.5)
            parts={x:counts[x] for x in q['parts']}
            result['part_pixels']=parts
            value=sum(parts.values())/total
        elif typ=='step':
            _,base,support_counts,_=at(q['support'])
            if 'face_part' in q and key=='candidate':
                result['observed_face']=counts[q['face_part']]
                result['observed_support']=support_counts[q['support_part']]
            a,b,c,d=q['support']
            result['support_pixels']=(c-a)*(d-b)
            value=st.median(depths)-st.median(base) if depths and base else None
            result['support_hits']=len(base)
        else:
            if q['direction']=='y':hits=list(zip(*hits))
            widths=[]
            for line in hits:
                runs=[(fg,len(list(g))) for fg,g in groupby(line)]
                if typ=='gap':
                    widths.append(max((n for fg,n in runs[1:-1] if not fg),default=0))
                else:
                    widths.append(max((n for fg,n in runs if fg),default=0))
            value=st.median(widths)
            result['rows_with_feature']=sum(v>0 for v in widths)
        if q['zone'] in interfaces and typ=='span':
            result['cloth_pairs']=interfaces[q['zone']]
        result['value']=value
        out[q['id']]=result
    return out

def main():
    spec,cloud,model,dest=map(Path,sys.argv[sys.argv.index('--')+1:])
    plan=json.loads(spec.read_text('utf-8-sig'))
    baseline=scan(cloud,'cloud',plan)
    results=scan(model,'candidate',plan)
    for id,v in baseline.items():
        results[id]['cloud']=v['value']
        results[id]['cloud_foreground']=v['foreground']
        if 'support_hits' in v:results[id]['cloud_support_hits']=v['support_hits']
    dest.write_text(json.dumps(dict(measurements=results),ensure_ascii=False,allow_nan=False),'utf8')

if __name__=='__main__':main()
