"""Static assembly checks. The configuration maps geometry to semantic groups, independently of names or units."""
import bpy, math, re, json, itertools, fnmatch
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from pathlib import Path

def bound(objs):
    points=[ob.matrix_world@Vector(x) for ob in objs for x in ob.bound_box]
    return max(max(p[i] for p in points)-min(p[i] for p in points) for i in range(3))
def matches(o,test):
    if not isinstance(test,dict):raise ValueError('A selector must be an object')
    if not set(test).issubset({'names','materials','collections'}):raise ValueError('Unknown selector key')
    if not test or any(not isinstance(p,list) or not p or any(not isinstance(k,str) or not k for k in p) for p in test.values()):raise ValueError("Selectors require nonempty lists of glob strings")
    values={'names':[o.name],'materials':[m.name for m in o.data.materials if m],'collections':[c.name for c in o.users_collection]}
    return all(any(fnmatch.fnmatchcase(x,k) for x in values[field] for k in patterns) for field,patterns in test.items())
def classify(objs,plan):
    ids={k:{o.name for o in objs if matches(o,v)} for k,v in plan['groups'].items()}
    missing=[k for k,v in ids.items() if not v]
    if missing:raise ValueError('Empty selectors: '+', '.join(missing))
    allpairs={}
    for no,rule in enumerate(plan.get('relations',[])):
        if rule['type'] not in ('fixed','free','rub','shelter','embedded','continuous'):raise ValueError('Unknown relationship')
        n=0
        for a,b in itertools.product(ids[rule['a']],ids[rule['b']]):
            if a==b:continue
            pair=tuple(sorted([a,b]))
            if pair in allpairs and allpairs[pair][0]!=no:raise ValueError('Overlapping relationship declarations '+str(pair))
            allpairs[pair]=(no,rule,a,b);n+=1
        if not n:raise ValueError('Relationship with no distinct meshes')
    return ids,allpairs
def builds(objs):
    dg=bpy.context.evaluated_depsgraph_get()
    entries={}
    for ob in objs:
        obj=ob.evaluated_get(dg);me=obj.data
        vs=[obj.matrix_world@v.co for v in me.vertices]
        if not vs:raise ValueError('Empty object '+ob.name)
        a=np.asarray(vs)
        me.calc_loop_triangles()
        polys=[tuple(t.vertices) for t in me.loop_triangles]
        entries[ob.name]=(vs,BVHTree.FromPolygons(vs,polys,all_triangles=True),a.min(0),a.max(0),polys)
    return entries
def scan(objs,plan,output,cache=None):
    bpy.context.view_layer.update()
    groups,pairs=classify(objs,plan)
    fields=cache or builds(objs)
    span=bound(objs)
    if not span>0:raise ValueError('Degenerate bounds')
    radius=span*plan.get('search',.02)
    rows=[];unclassified=[];issues=[];bvh=0
    for a,b in itertools.combinations(sorted(fields),2):
        rel=pairs.get((a,b));kind=rel[1]['type'] if rel else 'unclassified'
        A,B=fields[a],fields[b]
        gap=float(np.linalg.norm(np.maximum(0,np.maximum(A[2]-B[3],B[2]-A[3]))))
        if gap>radius and not rel:continue
        collide=0
        if gap<=1e-8:
            collide=len(A[1].overlap(B[1]));bvh+=1
        dist=None
        if rel and not collide:
            dist=1e30
            for p,q in [(A,B),(B,A)]:
                for v in p[0][::max(1,len(p[0])//4500)]:
                    hit=q[1].find_nearest(v,dist)
                    if hit[0] is not None:dist=min(dist,float(hit[3]))
        if collide:
            dist=0
            if not rel:unclassified.append([a,b])
            elif kind not in ('embedded','continuous'):issues.append([a,b,'overlap'])
        if dist is not None and rel and 'max_gap' in rel[1] and dist>span*rel[1]['max_gap']:issues.append([a,b,'sampled_gap'])
        if rel or collide:rows.append(dict(a=a,b=b,relation=kind,triangle_pairs=collide,sampled_min=dist,box_separation=gap))
    self_checked=[]
    for group in plan.get('self_check',[]):
        for name in groups[group]:
            if name in self_checked:continue
            self_checked.append(name);f=fields[name];polys=f[4]
            n=sum(1 for i,j in f[1].overlap(f[1]) if i<j and set(polys[i]).isdisjoint(polys[j]))
            if n:issues.append([name,name,'self_overlap',n])
    data=dict(span=span,objects=len(fields),groups={k:sorted(v) for k,v in groups.items()},box_pairs=len(fields)*(len(fields)-1)//2,bvh_pairs=bvh,self_checked=self_checked,issues=issues,other_intersections=unclassified,results=rows)
    Path(output).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    return data
def falloff(distance,limit):
    return max(0.,1.-distance/limit)**2
def response(objs,plan,target):
    groups,rules=classify(objs,plan)
    meshes=builds(objs);report=scan(objs,plan,Path(target)/'pairs.json',meshes)
    if report['issues'] and not plan.get('diagnostic_only',False):raise ValueError('Fix intersections or clearance. See pairs.json')
    extent=report['span']
    incoming=Vector(plan.get('up',[0,0,1])).normalized()
    stats={}
    if not incoming.length:raise ValueError('up vector cannot be zero')
    failures=[];observed=[]
    origin=Vector(np.min([m[2] for m in meshes.values()],axis=0))
    import surface_fields as sf
    ctx=sf.prepare(groups,meshes,plan,incoming,origin,extent)
    for ob in objs:
        me=ob.data;pts=meshes[ob.name][0];N=len(pts)
        if len(me.vertices)!=N:raise ValueError('Pass evaluated objects for response')
        dye=np.ones((N,4),np.float32)
        masks=np.zeros((N,4),np.float32)
        unit=(ob.matrix_world.to_3x3().inverted_safe().transposed())
        normals=[(unit@v.normal).normalized() for v in me.vertices]
        for (a,b),(idx,rule,A,B) in rules.items():
            if ob.name not in (a,b) or rule['type'] not in ('fixed','rub'):continue
            other=a if ob.name==b else b
            shape=meshes[other];cfg=rule.get('first' if ob.name==A else 'second',{})
            reach=rule['width']*extent
            if reach<=0:raise ValueError('Contact radius must be positive')
            # Do not convert separated, merely projected objects into contact.
            limit=rule.get('clearance',rule['width']*.28)*extent
            dist=next(row['sampled_min'] for row in report['results'] if row['a']==a and row['b']==b)
            if dist is None or dist>limit:
                observed.append(dict(source=ob.name,target=other,kind=rule['type'],status='outside_clearance'))
                continue
            aged=cfg.get('color')
            if aged:
                if not aged.get('evidence'):raise ValueError('Missing contact color evidence')
                r0=aged.get('root',[1,1,1]);r1=aged.get('lip',[1,1,1])
                if len(r0)!=3 or len(r1)!=3 or not all(.05<=q<=1 for q in r0+r1):raise ValueError('Contact transmission must be linear 0.05..1')
            affected=0;painted=0
            for i,(p,n) in enumerate(zip(pts,normals)):
                q,jn,_,d=shape[1].find_nearest(p,reach)
                if q is None:continue
                ray=(q-p).normalized()
                if d>1e-7 and (n.dot(ray)<-.18 or jn.dot(ray)>.35):continue
                t=max(0,d-min(dist,limit))
                root=falloff(t,reach*.66)
                lip=math.exp(-((t/reach-.42)/.235)**2)
                if t/reach>.75:lip*=falloff(t/reach-.75,.25)
                val=float(cfg.get('root',0))*root+float(cfg.get('lip',0))*lip
                if aged:
                    # Color absorption is a separate authored response. Never use occlusion or roughness pixels.
                    fade=.83+.10*math.sin((p.x-origin.x)*91/extent+(p.z-origin.z)*47/extent)+.07*math.cos((p.y-origin.y)*153/extent)
                    for k in range(3):
                        ink=((1-r0[k])*root+(1-r1[k])*lip)*fade
                        dye[i,k]=min(dye[i,k],max(.05,1-ink))
                    if ink>.005 or min(dye[i,:3])<.995:painted+=1
                if abs(val)>.005:affected+=1
                c=1 if rule['type']=='rub' else 0
                if abs(val)>abs(masks[i,c]):masks[i,c]=val
            needs_response=abs(cfg.get('root',0))+abs(cfg.get('lip',0))>.005
            missed=(needs_response and not affected) or (aged and not painted)
            status='undersampled_or_rejected' if missed else ('measured' if affected or painted else 'unchanged_by_design')
            observed.append(dict(source=ob.name,target=other,kind=rule['type'],status=status,vertices=affected,pigment_vertices=painted))
            if missed:failures.append([ob.name,other])
        # The up axis and smooth object-space variation modulate roughness only with evidence.
        for reg in ([] if ctx and ob.name in ctx[0] else plan.get('exposure',[])):
            if ob.name not in groups[reg['group']]:continue
            for i,(p,n) in enumerate(zip(pts,normals)):
                u,v,w=(p-origin)/extent
                modulation=.68+.2*math.sin(u*28+v*17+w*10)+.12*math.cos(w*34-u*22)
                masks[i,2]=max(0,n.dot(incoming))*float(reg.get('delta',0))*modulation
        if ctx:sf.break_contact(ctx,ob,pts,masks)
        stats[ob.name]={'vertices':N,'fixed':int(np.count_nonzero(abs(masks[:,0])>.002)),'rub':int(np.count_nonzero(abs(masks[:,1])>.002)),'exposure':int(np.count_nonzero(abs(masks[:,2])>.002))}
        if np.any(abs(masks[:,:3])>.48):raise ValueError('Response range too large')
        masks[:,:3]+=.5;masks[:,3]=1
        layer=me.color_attributes.new(name='AssemblyResponse',type='FLOAT_COLOR',domain='POINT')
        if layer.name!='AssemblyResponse':raise ValueError('Reserved color attribute already exists')
        layer.data.foreach_set('color',masks.ravel())
        if any(rule.get(side,{}).get('color') for rule in plan.get('relations',[]) for side in ('first','second')):
            if len(me.color_attributes)!=1:raise ValueError('Existing vertex colors need an explicit merge. Work on a separate copy.')
            color=me.color_attributes.new(name='SurfacePigment',type='FLOAT_COLOR',domain='POINT')
            color.data.foreach_set('color',dye.ravel())
            stats[ob.name]['pigmented']=int(np.count_nonzero(np.min(dye[:,:3],axis=1)<.995))
        if ctx:sf.fields(ctx,ob,pts,normals,masks[:,:3]-.5,stats[ob.name])
        me.update()
    Path(target,'fields.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
    Path(target,'contacts.json').write_text(json.dumps(dict(sides=observed,unresolved=failures),ensure_ascii=False,indent=2),encoding='utf-8')
    if failures and plan.get('strict_sampling',True):raise ValueError('Unresolved contact. Review distances, normals or sampling in contacts.json')
    return stats
if __name__=='__main__':
    import sys
    blend,recipe,out=sys.argv[sys.argv.index('--')+1:]
    bpy.ops.wm.open_mainfile(filepath=str(Path(blend).resolve()),load_ui=False,use_scripts=False)
    plan=json.loads(Path(recipe).read_text(encoding='utf-8-sig'))
    meshes=[o for o in bpy.context.scene.objects if o.type=='MESH']
    report=scan(meshes,plan,out)
    print('Geometry',len(report['issues']),'flagged;',len(report['other_intersections']),'unclassified intersections')
    if report['issues']:raise RuntimeError('Declared collision or clearance check failed')
