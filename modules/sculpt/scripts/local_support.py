"""Local, conforming support for edge strokes. Input metric positions (mm).
The same midpoint is introduced on both faces, while UVs use each face's
own barycentric map. Original closed caps and untouched quads stay intact.
"""
from dataclasses import dataclass
from pathlib import Path
import numpy as np
import sys

@dataclass
class Refined:
    p: np.ndarray
    tri: np.ndarray
    parent: np.ndarray
    levels: list
    affected: np.ndarray
    budget_hit: bool
    def interpolate(self,orig):
        x=np.asarray(orig)
        for ab in self.levels:x=np.concatenate((x,.5*(x[ab[:,0]]+x[ab[:,1]])))
        if len(x)!=len(self.p):raise ValueError('Vertex interpolation size')
        return x

def keys(a,b):
    return np.minimum(a,b).astype('i8')*(1<<32)+np.maximum(a,b).astype('i8')

def _split(t,m,parent,positions):
    """Split every tagged edge of every incident triangle, including transitions."""
    # Rotate by the only tagged edge (single) or the only untagged edge
    # (double). Keep a consistent winding in the transition triangles.
    counts=np.sum(m>=0,axis=1)
    out=[];labels=[]
    def add(q,source):
        out.append(np.column_stack(q));labels.append(source)
    for num in range(4):
        mask=counts==num
        if not mask.any():continue
        v=t[mask];mid=m[mask];source=parent[mask]
        if num==0:
            out.append(v);labels.append(source)
        elif num<3:
            where=np.argmax((mid>=0) if num==1 else (mid<0),axis=1)
            perm=(where[:,None]+np.arange(3))%3
            a,b,c=np.take_along_axis(v,perm,axis=1).T
            x,y,z=np.take_along_axis(mid,perm,axis=1).T
            if num==1:
                add((a,x,c),source);add((x,b,c),source)
            else:
                add((z,y,c),source)
                # Choose the shorter diagonal of the transition quadrilateral.
                left=np.sum((positions[a]-positions[y])**2,axis=1)<=np.sum((positions[b]-positions[z])**2,axis=1)
                for sel,group in [(left,((a,b,y),(a,y,z))),(~left,((a,b,z),(b,y,z)))]:
                    if sel.any():
                        for triple in group:add(tuple(col[sel] for col in triple),source[sel])
        else:
            a,b,c=v.T;x,y,z=mid.T
            for q in [(a,x,z),(x,b,y),(z,y,c),(x,y,z)]:add(q,source)
    return np.concatenate(out),np.concatenate(labels)

def refine(p,t,centers,*,pitch,radius,locked=(),budget=2400,levels=12):
    """Longest-edge selection near registered points. No movement of the old vertices."""
    p=np.asarray(p,'d');t=np.asarray(t);c=np.asarray(centers,'d')
    if (p.ndim!=2 or p.shape[1]!=3 or t.ndim!=2 or t.shape[1]!=3 or
        t.dtype.kind not in 'iu' or not len(t) or t.min()<0 or t.max()>=len(p) or
        c.ndim!=2 or c.shape[1]!=3 or not len(c) or not np.isfinite(p).all() or not np.isfinite(c).all() or
        not 0<pitch<radius or type(budget)!=int or budget<=0 or type(levels)!=int or not 1<=levels<=20):
        raise ValueError('Invalid refinable surface or stroke support')
    cap=len(p)+budget
    protected=np.asarray(locked,'i').reshape(-1,2)
    banned=np.unique(keys(*protected.T))
    t=t.astype('i')
    owner=np.arange(len(t));affected=np.zeros(len(t),bool)
    history=[];hit=False
    for _ in range(levels):
        pts=p[t]
        lengths=np.sum((pts-np.roll(pts,-1,axis=1))**2,axis=-1)
        choice=np.argmax(lengths,axis=1)
        d2=np.max(lengths,axis=1)
        # Small altitudes amplify tiny differences between quantized positions
        # and corner UVs. Reject a split on both sides of the edge in advance.
        height=np.linalg.norm(np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0]),axis=1)/np.maximum(1.e-15,np.sqrt(d2))
        skinny=t[height<np.clip(.109*pitch,.157,.42)]
        reject=keys(skinny,np.roll(skinny,-1,axis=1)).ravel()
        use=np.flatnonzero(d2>pitch*pitch)
        if not len(use):break
        a=t[use,choice[use]];b=t[use,(choice[use]+1)%3]
        pairs,ix=np.unique(keys(a,b),return_index=True)
        a,b=a[ix],b[ix]
        r0=p[a];v=p[b]-r0
        v2=np.sum(v*v,axis=1)
        # Distance to an actual segment. Include a margin for large faces where
        # the desired centre lies inside, not on their longest edge.
        dmin=np.full(len(pairs),np.inf)
        for q in c:
            u=q-r0
            f=np.clip(np.sum(u*v,axis=1)/v2,0.,1.)
            dmin=np.minimum(dmin,np.sum((u-f[:,None]*v)**2,axis=1))
        close=(dmin<radius**2+.27*v2)&~np.isin(pairs,banned)&~np.isin(pairs,reject)
        if not np.any(close):break
        if np.sum(close)>cap-len(p):
            hit=True
            score=(dmin+radius**2*.11)/v2
            idx=np.flatnonzero(close)
            take=idx[np.argsort(score[idx],kind='stable')[:cap-len(p)]]
            close[:]=False;close[take]=True
        if not np.any(close):break
        split=pairs[close]
        ab=np.column_stack((a[close],b[close])).astype('i')
        tags=keys(t,np.roll(t,-1,axis=1))
        ids=np.searchsorted(split,tags)
        yes=split[np.minimum(ids,len(split)-1)]==tags
        mids=np.where(yes,len(p)+ids,-1).astype('i')
        affected[owner[yes.any(axis=1)]]=True
        history.append(ab)
        p=np.concatenate((p,.5*(p[ab[:,0]]+p[ab[:,1]])))
        t,owner=_split(t,mids,owner,p)
        if hit:break
    return Refined(p,t,owner,history,affected,hit)

def barycentric(x,triangle):
    a,b,c=triangle.transpose(1,0,2)
    h=np.cross(b-a,c-a);den=np.sum(h*h,axis=1)
    if np.any(den<=1.e-24):raise ValueError('Degenerate triangle at a proposed support patch')
    u=np.sum(np.cross(x-a,c-a)*h,axis=1)/den
    v=np.sum(np.cross(b-a,x-a)*h,axis=1)/den
    bc=np.column_stack((1.-u-v,u,v))
    if bc.min()<-1.e-5 or bc.max()>1.00001:raise ValueError('Support escaped its original triangle')
    return bc

def anchor_set(p,t,sign,spec,available,clearance):
    """Pick clusters on convex seams by exposed length. Importance is a prior,
    never an instruction to put marks on a flat, masked or inaccessible face."""
    folder=str(Path(__file__).resolve().parents[2]/'materials/scripts')
    if folder not in sys.path:sys.path.insert(0,folder)
    from bend_field import convex_segments
    cfg=spec['support']
    edges,n,turn=convex_segments(p,t,sign,threshold=cfg.get('turn',.065))
    if not len(edges):raise ValueError('No convex receiver. Recheck the registration.')
    a,b=p[edges].transpose(1,0,2)
    lengths=np.linalg.norm(a-b,axis=1)
    radius=float(spec['radius_mm'])
    # Sampling along the full ridge allows a very long, sparse trim to receive
    # one chip halfway down rather than at either endpoint.
    count=np.clip(np.ceil(lengths/(radius*2.2)),1,80).astype(int)
    ids=np.repeat(np.arange(len(a)),count)
    rng=np.random.default_rng(int(spec['seed'])+291)
    s=(np.arange(len(ids))-np.repeat(np.cumsum(count)-count,count)+rng.uniform(.15,.85,len(ids)))/count[ids]
    pts=a[ids]+(b-a)[ids]*s[:,None]
    w=np.minimum(1.,turn[ids]*4.25)*np.minimum(1.,lengths[ids]/count[ids]/(radius*.71))
    if 'view' in cfg:
        d=np.asarray(cfg['view'],'d')
        if d.shape!=(3,) or not np.isfinite(d).all() or np.linalg.norm(d)<.001:raise ValueError('Invalid view hint')
        w*=.16+.84*np.clip(n[ids]@(d/np.linalg.norm(d))+.12,0,1)
    w*=available(pts)
    w*=np.clip(clearance(pts)/(radius*.5),0.,1.)**2
    order=np.argsort(-np.log(np.maximum(1.e-10,rng.random(len(ids))))/np.maximum(w,1.e-14))
    out=[]
    for i in order:
        if w[i]<.013 or (out and np.min(np.linalg.norm(np.asarray(out)-pts[i],axis=1))<radius*2.53):continue
        out.append(pts[i])
        if len(out)==cfg['centers']:break
    if not out:raise ValueError('No exposed and supported stroke registration')
    return np.array(out)

def enrich(o,spec,scene,unit,*,atlas=None):
    """Refine only selected static hard surfaces. External atlas is loop-aligned.
    Reject unsupported attributes rather than dropping information on export.
    """
    import bpy
    from sculpt_surface_pass import array,mask_at,clearance
    mesh=o.data
    if o.modifiers or mesh.shape_keys or mesh.users!=1 or len(o.vertex_groups) or o.animation_data:
        raise ValueError('Use an evaluated unrigged static receiver without linked mesh data')
    uvnames=set(x.name for x in mesh.uv_layers)
    extra={a.name for a in mesh.attributes if not a.is_internal}-uvnames-{
        'custom_normal','position','material_index','sharp_face','sharp_edge','RestPos','Loom','uv_seam'}
    if extra:raise ValueError('Support pass needs an attribute adapter for '+str(extra))
    if any(s.link!='DATA' for s in o.material_slots):raise ValueError('Use data-linked material slots')
    p,t,mat,local=scene[o.name]
    length=array(mesh.polygons,'loop_total',1,'i').ravel()
    count=len(local)
    lid=array(mesh.loop_triangles,'loops',3,'i')
    poly=array(mesh.loop_triangles,'polygon_index',1,'i').ravel()
    vi=array(mesh.loops,'vertex_index',1,'i').ravel()
    assert np.array_equal(vi[lid],t)
    def eligible(at):
        m=mask_at(at,spec.get('zones'))
        if spec.get('lock'):m=m*(1.-mask_at(at,spec['lock']))
        return m
    r=spec['radius_mm']
    def space(at):return np.maximum(0.,clearance(scene,o.name,at,r)-spec.get('pin_mm',.35))
    cfg=spec['support']
    if (spec['mode']!='impact' or type(cfg.get('centers'))!=int or not 1<=cfg['centers']<=150 or
            not .075<=cfg['pitch_mm']<=r*.72 or not .65<=cfg['reach']<=4. or not cfg.get('rationale')):
        raise ValueError('Review the local refinement plan')
    pts=anchor_set(p,t,np.sign(np.linalg.det(mat[:3,:3])),spec,eligible,space)
    # A polygon cap may be re-triangulated by a format exporter. Keep its
    # boundary exact and refine the supported adjacent areas only.
    ng=t[length[poly]>4]
    locked=np.column_stack((ng.ravel(),ng[:,[1,2,0]].ravel()))
    res=refine(p,t,pts,pitch=cfg['pitch_mm'],radius=r*cfg['reach'],budget=cfg['budget'],locked=locked)
    touched=np.unique(poly[res.affected])
    if not len(touched):return atlas,dict(added=0,centers=pts.tolist(),sufficient=True)
    if any(length[touched]>4):raise ValueError('Support entered a protected cap')
    active=np.zeros(len(length),bool);active[touched]=True
    untouched=np.where(~active)[0]
    saved=np.flatnonzero(np.repeat(~active,length))
    sel=active[poly[res.parent]]
    new_tri=res.tri[sel];new_parent=res.parent[sel]
    pos=res.p[new_tri.ravel()]
    original=np.repeat(new_parent,3)
    bc=barycentric(pos,p[t[original]])
    loops=lid[original]
    def corner(x):
        interp=np.einsum('ij,ijk->ik',bc,x[loops])
        return np.concatenate((x[saved],interp))
    # Preserve source positions and use barycentric arithmetic once per corner.
    coords=res.interpolate(local)
    poly_id=np.r_[untouched,poly[new_parent]]
    faces=[mesh.polygons[j].vertices[:] for j in untouched]
    faces.extend(new_tri.tolist())
    attrs={}
    for tag in ('RestPos','Loom'):
        a=mesh.attributes.get(tag)
        if a:
            if a.domain!='POINT' or a.data_type!='FLOAT_VECTOR':raise ValueError(tag)
            attrs[tag]=res.interpolate(array(a.data,'vector').astype('d'))
    uv={l.name:corner(array(l.data,'uv',2)) for l in mesh.uv_layers}
    was=mesh.uv_layers.active_index
    source_normals=corner(array(mesh.corner_normals,'vector'))
    source_normals/=np.maximum(1.e-15,np.linalg.norm(source_normals,axis=1)[:,None])
    new=bpy.data.meshes.new(mesh.name+' · support')
    new.from_pydata(coords.tolist(),[],faces)
    for m in mesh.materials:new.materials.append(m)
    for k,d in [('material_index','i'),('use_smooth','?')]:
        z=array(mesh.polygons,k,1,d).ravel()
        new.polygons.foreach_set(k,np.ascontiguousarray(z[poly_id]))
    for k,u in uv.items():
        la=new.uv_layers.new(name=k,do_init=False)
        la.data.foreach_set('uv',np.ascontiguousarray(u,'f').ravel())
    if uv:new.uv_layers.active_index=was
    for k,y in attrs.items():
        attr=new.attributes.new(k,'FLOAT_VECTOR','POINT')
        attr.data.foreach_set('vector',np.ascontiguousarray(y,'f').ravel())
    # Propagate pre-existing UV seams and hard-edge decisions along split paths.
    def key(a,b):return (min(a,b),max(a,b))
    flags={key(*e.vertices): (e.use_edge_sharp,e.use_seam) for e in mesh.edges if e.use_edge_sharp or e.use_seam}
    nxt=count
    for ab in res.levels:
        for a,b in ab.tolist():
            old=flags.pop(key(a,b),None)
            if old:
                flags[key(a,nxt)]=old;flags[key(b,nxt)]=old
            nxt+=1
    if flags:
        for e in new.edges:
            pair=flags.pop(key(*e.vertices),None)
            if pair:e.use_edge_sharp,e.use_seam=pair
        if flags:raise ValueError('Lost original flagged edges')
    if new.validate(clean_customdata=False):raise ValueError('Support pass generated invalid topology')
    new.update()
    new.normals_split_custom_set(source_normals.tolist())
    new.update()
    if count-len(mesh.edges)+len(mesh.polygons)!=len(new.vertices)-len(new.edges)+len(new.polygons):
        raise ValueError('Changed Euler characteristic')
    # Assert no lost surface, no inverted refinement and no new T-junctions.
    tr=res.p[new_tri]
    v=np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0])
    src=p[t[new_parent]]
    w=np.cross(src[:,1]-src[:,0],src[:,2]-src[:,0])
    if np.any(np.sum(v*w,axis=1)<=0):raise ValueError('Reversed subdivision')
    h=np.linalg.norm(v,axis=1)/np.maximum(1.e-18,np.max(np.linalg.norm(tr-np.roll(tr,1,axis=1),axis=2),axis=1))
    expected=p[t[active[poly]]]
    area=np.linalg.norm(np.cross(expected[:,1]-expected[:,0],expected[:,2]-expected[:,0]),axis=1).sum()
    if not np.isclose(area,np.sum(np.linalg.norm(v,axis=1)),rtol=1.e-8):raise ValueError('Lost face area')
    extra_uv=corner(atlas).astype('f') if atlas is not None else None
    o.data=new
    if not mesh.users:bpy.data.meshes.remove(mesh)
    info=dict(added=nxt-count,centers=pts.tolist(),replaced_faces=len(touched),new_faces=len(new_tri),
        steps=len(res.levels),minimum_altitude_mm=float(h.min()),budget_hit=res.budget_hit,
        original_vertices=count,triangles=len(new.loop_triangles))
    return extra_uv,info

def run(src,recipe,out,report,out_recipe,atlas=None,out_atlas=None):
    """Prepare BEFORE sculpting, on a copy. Atlas optional, e.g. external atlas
    with per-mesh loop UV and '.loops/<mesh>' vertex registration arrays."""
    import bpy,json,hashlib
    from sculpt_surface_pass import geometry,array,_hash
    if ((atlas is None)!=(out_atlas is None) or len({src,recipe,out,report,out_recipe})!=5 or
        src.suffix!='.blend' or out.suffix!='.blend' or atlas is not None and
        (out_atlas==atlas or out_atlas.suffix!='.npz' or atlas.suffix!='.npz')):
        raise ValueError('Provide distinct support and source paths')
    plan=json.loads(recipe.read_text('utf-8-sig'))
    if plan['schema']!='metric-strokes-v1' or plan['source_sha256']!=_hash(src):raise ValueError('Review the original source')
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.context.view_layer.update()
    sc=bpy.context.scene
    objects={o.name:o for o in sc.objects if o.type=='MESH' and len(o.data.polygons)}
    scale=float(sc.unit_settings.scale_length)*1000.
    scene={k:geometry(o,scale) for k,o in objects.items()}
    uvs={}
    if atlas:
        with np.load(atlas,allow_pickle=False) as z:
            if 'source' in z and str(z['source'])!=_hash(src):raise ValueError('Atlas belongs to another source')
            for key,o in objects.items():
                vi=array(o.data.loops,'vertex_index',1,'i').ravel()
                tex=z[key]
                if (not np.array_equal(vi,z['.loops/'+key].ravel()) or tex.shape!=(len(vi),2) or
                    tex.dtype.kind!='f' or not np.isfinite(tex).all()):raise ValueError('Atlas not indexed to '+key)
                uvs[key]=tex
                uvs['.loops/'+key]=z['.loops/'+key]
    parts={}
    for key,spec in plan['parts'].items():
        if not spec.get('support'):continue
        ob=objects[key]
        tex,parts[key]=enrich(ob,spec,scene,scale,atlas=uvs.get(key))
        if atlas:
            uvs[key]=tex
            uvs['.loops/'+key]=array(ob.data.loops,'vertex_index',1,'i').ravel()
        spec['centers_mm']=parts[key]['centers']
        print('SUPPORT',key,parts[key].get('added'),parts[key].get('minimum_altitude_mm'),flush=True)
    if not parts:raise ValueError('Request at least one local patch')
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True,relative_remap=False)
    plan['source_sha256']=_hash(out)
    out_recipe.write_text(json.dumps(plan,indent=2,ensure_ascii=False,allow_nan=False),'utf8')
    d=dict(schema='local-support-v1',source=_hash(src),recipe=_hash(recipe),mesh=_hash(out),stroke_plan=_hash(out_recipe),parts=parts)
    if atlas:
        np.savez_compressed(out_atlas,source=_hash(out),**uvs)
        d.update(atlas=_hash(atlas),prepared_atlas=_hash(out_atlas))
    report.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
    return d

if __name__=='__main__':
    run(*(Path(x).resolve() for x in sys.argv[sys.argv.index('--')+1:]))
