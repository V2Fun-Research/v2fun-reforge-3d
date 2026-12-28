"""Non-interactive sculpting on a copy. Invoke in a fresh Blender process only."""
from pathlib import Path
import hashlib, json, math, sys
import bpy, numpy as np

SKILL=Path(__file__).resolve().parents[1]
V=SKILL/"vendor"

def require(cond, msg):
    if not cond: raise ValueError(msg)

def unique(items):
    row={}
    for k,v in items:
        require(k not in row, 'Duplicate key '+k)
        row[k]=v
    return row

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def num(v):
    require(type(v) in (int,float) and math.isfinite(v),'Expected finite number')
    return float(v)

def vec(v):
    require(isinstance(v,list) and len(v)==3,'Expected three coordinates')
    return np.array([num(x) for x in v])

def direction(v):
    length=np.linalg.norm(v)
    require(length>1e-9,'Zero direction')
    return v/length

def engines():
    sources=json.loads((V/'versions.json').read_text(encoding='utf-8-sig'))
    for folder, info in sources.items():
        for name, meta in info['files'].items():
            if name.endswith('.py'):
                require(digest(V/folder/name)==meta['sha256'],'Review changed upstream file '+name)
        sys.path.insert(0,str(V/folder/'scripts'))
    import sculpt_ops, bx_sculpt
    for mod in (sculpt_ops,bx_sculpt,sculpt_ops.bx):
        require(Path(mod.__file__).resolve().is_relative_to(V),'Unexpected module '+mod.__name__)
    return sculpt_ops,bx_sculpt

def check_ops(ops,obj):
    require(isinstance(ops,list),'Expected prep array')
    for op in ops:
        name,sep,arg=op.partition('=')
        require(name in ('remesh','symmetrize','inflate','smooth','apply','multires','detail'),'Invalid preparation '+name)
        if name=='apply':
            require(not sep,'apply takes no arguments')
        elif name=='symmetrize':
            require(arg in ('+X','-X','+Y','-Y','+Z','-Z'),'Specify a signed symmetry axis')
        elif name in ('smooth','multires'):
            require(int(arg)>0,'Specify positive iterations')
        else:
            nums=[num(float(t)) for t in arg.split(',')]
            require(len(nums)==(2 if name=='detail' else 1),'Wrong parameter count for '+name)
            if name in ('remesh','detail'):require(nums[-1]>0,'Use positive size')
    require(not ops or all(not o.startswith('multires') for o in ops[:-1]),'Use multires last to avoid silently losing subdivision levels')

def sculpt(obj,config,prep,engine):
    require(obj.type=='MESH' and obj.visible_get() and not obj.library and not obj.data.library,'Need visible local mesh')
    require(not obj.data.shape_keys and not obj.find_armature() and not obj.modifiers and not obj.constraints,
            'Use a separate evaluated, unrigged working copy without modifiers or shape keys')
    require(set(config)<={'object','prep','strokes','symmetry_x','simple_levels'},'Unknown object setting')
    if obj.data.users>1:obj.data=obj.data.copy()
    M=np.asarray(obj.matrix_world,dtype=float)
    R=M[:3,:3]
    require(np.allclose(R.T@R,np.eye(3),atol=1e-5) and np.linalg.det(R)>0,'Apply scale/shear on a copy first')
    unit=num(bpy.context.scene.unit_settings.scale_length)
    require(unit>0,'Bad scene unit scale')
    active=bpy.context.view_layer.objects
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True);active.active=obj
    cfg=config.get('prep',[]);ops=config.get('strokes',[])
    check_ops(cfg,obj)
    levels=config.get('simple_levels',0)
    require(type(levels)==int and levels>=0 and isinstance(ops,list) and (ops or cfg or levels),'No steps or invalid simple_levels')
    info={'name':obj.name,'before_vertices':len(obj.data.vertices)}
    if cfg:info['preparation']=prep.run(objects=[obj.name],ops=cfg)['objects'][obj.name]
    if ops or levels:
        # Work on evaluated coordinates. The input remains the editable base.
        if levels:
            subdiv=obj.modifiers.new('Local sculpt density','SUBSURF')
            subdiv.subdivision_type='SIMPLE';subdiv.levels=levels;subdiv.render_levels=levels
            require(subdiv.levels==levels,'Subdivision outside Blender range')
        if obj.modifiers:
            bpy.context.view_layer.update()
            dg=bpy.context.evaluated_depsgraph_get()
            data=bpy.data.meshes.new_from_object(obj.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
            obj.modifiers.clear();obj.data=data
            info['realized']=True
    info['vertices_for_strokes']=len(obj.data.vertices);info['changes']=[]
    if not ops:return info
    symmetry=config.get('symmetry_x',False)
    require(type(symmetry)==bool,'symmetry_x must be boolean')
    brush=engine.Sculptor(obj,symmetry_x=symmetry,front_faces_only=True)
    for step in ops:
        method=step['type']
        if method=='profile':
            sys.path.insert(0,str(SKILL/'scripts'))
            from profile_brush import sculpt_profile
            old=brush.co.copy()
            report=sculpt_profile(brush,step,R,M[:3,3],unit)
            change=np.linalg.norm(brush.co-old,axis=1)*unit
            require(np.isfinite(brush.co).all() and change.max()>1e-10,'Empty or non-finite profile')
            info['changes'].append(dict(type=method,moved=int((change>1e-10).sum()),max_m=float(change.max()),**report))
            continue
        extra={'crease':{'depth_m','pinch'},'plane':{'normal','offset_m','hardness','strength'},
               'grab':{'delta_m'},'mask':{'value'},'smooth':{'strength','iterations'}}
        grid={'draw','clay','inflate','scrape','flatten','pinch','fill','layer'}
        require(method in extra or method in grid,'Unknown stroke '+method)
        allowed={'type','points_m','radius_m','ray','reach_m'}|extra.get(method,{'strength','height_m','spacing'})
        require(not set(step)-allowed,'Unexpected stroke fields '+repr(set(step)-allowed))
        radius=num(step['radius_m'])/unit
        require(radius>0,'Positive radius required')
        pts=[R.T@(vec(p)/unit-M[:3,3]) for p in step['points_m']]
        require(pts and (method!='crease' or len(pts)>1),'Missing anchor points')
        ray=direction(R.T@vec(step['ray'])) if 'ray' in step else None
        reach=num(step['reach_m'])/unit if 'reach_m' in step else radius
        require(reach>0,'Positive reach required')
        def snap(p):
            q=brush.surface_point(p-ray*reach,ray) if ray is not None else brush.nearest(p)
            require(q is not None and np.linalg.norm(q-p)<=reach,'Missed surface. Recheck view, target, reach and anchors')
            return q
        path=[snap(pts[0])]
        for a,b in zip(pts,pts[1:]):
            count=max(1,math.ceil(np.linalg.norm(b-a)/(.45*radius)))
            for k in range(1,count+1):
                q=snap(a+(b-a)*k/count)
                require(np.linalg.norm(q-path[-1])<=2*radius,'Discontinuous projected path')
                path.append(q)
        strength=num(step.get('strength',.45))
        old=brush.co.copy()
        if method=='crease':
            brush.crease_line(path,radius,num(step['depth_m'])/unit,pinch=num(step.get('pinch',.22)),project=False)
        elif method in grid:
            spacing=num(step.get('spacing',.4))
            require(spacing>0,'Invalid stroke spacing')
            height=num(step['height_m'])/unit if 'height_m' in step else None
            if len(path)==1:brush.dab(method,path[0],radius,strength,height)
            else:brush.stroke(method,[snap(p) for p in pts],radius,strength,spacing,height,project=True)
        else:
            require(len(pts)==1,'Use one center for '+method)
            center=path[0]
            if method=='mask':
                val=num(step.get('value',1))
                require(0<=val<=1,'Mask value outside 0 to 1')
                brush.paint_mask(center,radius,val);continue
            if method=='plane':
                brush.plane_cut(center,direction(R.T@vec(step['normal'])),radius,offset=num(step['offset_m'])/unit,
                                hardness=num(step.get('hardness',.55)),strength=strength,region='sphere')
            if method=='smooth':
                count=step.get('iterations',1)
                require(type(count)==int and count>0,'Invalid smooth iterations')
                brush.smooth(center,radius,strength,count,preserve_volume=True)
            if method=='grab':brush.grab(center,radius,R.T@vec(step['delta_m'])/unit)
        brush._normals()
        change=np.linalg.norm(brush.co-old,axis=1)*unit
        require(np.isfinite(brush.co).all() and change.max()>1e-10,'Empty or non-finite change for '+method)
        info['changes'].append({'type':method,'moved':int((change>1e-10).sum()),'max_m':float(change.max())})
    require(info['changes'],'Mask only. Specify the intended geometry change')
    brush.commit(remember_mask=False)
    bpy.context.view_layer.update()
    if any(step['type']=='profile' for step in ops):
        from refine_patch import check_intersections
        check_intersections(obj.data)
        info['disjoint_triangle_crossings']=0
    return info

def main():
    plan,out=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:]]
    src=Path(bpy.data.filepath).resolve()
    report=out.with_suffix('.sculpt.json')
    require(src.is_file() and out.suffix=='.blend' and not out.exists() and not report.exists(),'Open a base blend and use a new output filename')
    spec=json.loads(plan.read_text(encoding='utf-8-sig'),object_pairs_hook=unique)
    require(set(spec)=={'objects'} and isinstance(spec['objects'],list) and spec['objects'],'Specify objects')
    seen=set();log={'source_sha256':digest(src),'actions_sha256':digest(plan),'objects':[]}
    prep,engine=engines()
    for row in spec['objects']:
        name=row['object'];require(name not in seen and name in bpy.context.view_layer.objects,'Missing or duplicate mesh '+str(name));seen.add(name)
        log['objects'].append(sculpt(bpy.context.view_layer.objects[name],row,prep,engine))
    out.parent.mkdir(parents=True,exist_ok=True)
    bpy.context.preferences.filepaths.save_version=0
    require('FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(out),copy=True,compress=True),'Cannot save sculpt')
    log['high_sha256']=digest(out)
    report.write_text(json.dumps(log,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')
    print('SCULPTED',out)
if __name__=='__main__':main()
