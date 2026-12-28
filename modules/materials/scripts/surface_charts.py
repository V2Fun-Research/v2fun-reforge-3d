"""Chart helpers for static, bevelled hard surfaces in Blender. No material inference."""
import math
from collections import defaultdict
import numpy as np

def creases(obj, min_angle=24):
    """Finite convex pre-bevel segments and their two outward normals, in world metres."""
    import bmesh
    bm=bmesh.new()
    try:
        bm.from_mesh(obj.data)
        bm.transform(obj.matrix_world)
        bm.normal_update()
        out=[]
        for e in bm.edges:
            if not e.is_manifold or not e.is_contiguous: continue
            angle=e.calc_face_angle_signed(0)
            if angle<math.radians(min_angle) or e.calc_length()<1.e-7:continue
            out.append([tuple(v.co) for v in e.verts]+[tuple(f.normal) for f in e.link_faces])
        return np.array(out,'f').reshape(-1,4,3)
    finally:bm.free()

def smooth_bevel(mesh,max_dihedral=51,respect_sharp=True):
    """Opt-in for known rounded surfaces. Preserve sharp markings and planar support.
    Clear stale sharp flags only on individually approved, low-angle rounded shoulders.
    Use before baking normals. Do not run on tangent-baked meshes without rebaking.
    """
    from mathutils import Vector
    around=defaultdict(dict)
    halves=defaultdict(list)
    for p in mesh.polygons:
        for i in p.loop_indices:
            l=mesh.loops[i]
            around[l.vertex_index][p.index]=i
            halves[l.edge_index].append(p.index)
    cutoff=math.cos(math.radians(max_dihedral))
    links=defaultdict(list)
    faces=mesh.polygons
    for e in mesh.edges:
        pair=halves[e.index]
        if len(pair)!=2:continue
        a,b=pair
        if faces[a].normal.dot(faces[b].normal)<cutoff:continue
        if e.use_edge_sharp:
            if respect_sharp:continue
            e.use_edge_sharp=False
        for v in e.vertices:links[v,a].append(b);links[v,b].append(a)
    normals=[None]*len(mesh.loops)
    for v,slots in around.items():
        todo=set(slots)
        while todo:
            fan=[todo.pop()]
            for i in fan:
                for j in links[v,i]:
                    if j in todo:todo.remove(j);fan.append(j)
            limit=max(faces[q].area for q in fan)
            n=Vector((0,0,0))
            for i in fan:
                if faces[i].area>=limit*.14:n+=faces[i].normal*faces[i].area
            for i in fan:normals[slots[i]]=tuple(n.normalized()) if n.length>1.e-14 else tuple(faces[i].normal)
    for p in faces:p.use_smooth=True
    mesh.normals_split_custom_set(normals)
    mesh.update()

def charts(obj):
    """Connected, orientation-preserving charts on the dominant plane. Check final overlaps."""
    m=obj.data
    pts=np.array([obj.matrix_world@v.co for v in m.vertices],float)
    transform=obj.matrix_world.to_3x3().inverted().transposed()
    if transform.determinant()<=0:raise ValueError('Apply reflected scales before charting')
    normals=np.array([(transform@p.normal).normalized() for p in m.polygons])
    axis=np.argmax(abs(normals),1)
    code=2*axis+(normals[np.arange(len(axis)),axis]<0).astype(int)
    lists=defaultdict(list)
    graph=defaultdict(set)
    for p in m.polygons:
        for k in p.edge_keys:lists[k].append(p.index)
    for a in lists.values():
        if len(a)==2 and code[a[0]]==code[a[1]]:
            graph[a[0]].add(a[1]);graph[a[1]].add(a[0])
    rest=set(range(len(code)));result=[]
    while rest:
        a=min(rest);rest.remove(a);pending=[a];ids=[]
        while pending:
            b=pending.pop()
            ids.extend(m.polygons[b].loop_indices)
            for j in sorted(graph[b]&rest):
                pending.append(j);rest.remove(j)
        i=axis[a]
        uv=pts[[m.loops[k].vertex_index for k in ids]][:,[int((i+1)%3),int((i+2)%3)]]
        if code[a]%2:uv[:,0]*=-1
        uv-=uv.min(0)
        result.append((obj.name,ids,uv,uv.max(0)))
    return result

def pack(charts,res,pad=12):
    """Height-sorted rows with a fixed texel gutter. One density for all axes."""
    if not 4<=pad<=res//12:raise ValueError('Check UV margin')
    order=sorted(charts,key=lambda q:-min(q[3]))
    def fit(density):
        rows=[];top=0;locations=[]
        for name,ids,uv,wh in order:
            rot=wh[1]>wh[0]
            w,h=np.ceil(np.sort(wh)[::-1]*density).astype(int)+2*pad
            if w>res:return None
            matches=[(res-r[0]-w,j) for j,r in enumerate(rows) if r[2]>=h and r[0]+w<=res]
            if matches:row=rows[min(matches)[1]]
            else:
                if top+h>res:return None
                row=[0,top,h];rows.append(row);top+=h
            locations.append((row[0]+pad,row[1]+pad,rot))
            row[0]+=w
        return locations
    lo=0;hi=res/math.sqrt(sum(w[0]*w[1] for _,_,_,w in order))
    for i in range(19):
        mid=(lo+hi)/2
        if fit(mid):lo=mid
        else:hi=mid
    if not lo:raise ValueError('Cannot fit margins. Use another page or combine charts.')
    result=defaultdict(dict)
    for (name,ids,uv,wh),(x,y,rot) in zip(order,fit(lo)):
        if rot:uv=np.stack((uv[:,1],wh[0]-uv[:,0]),1)
        for idx,pt in zip(ids,(uv*lo+[x,y])/res):result[name][idx]=pt
    return result,lo

def encode(o,table):
    """Install only the primary UV and get MikkTSpace loop frames for the final mesh."""
    m=o.data;uv=m.uv_layers[0]
    if len(table)!=len(m.loops):raise ValueError('Not all loops are covered')
    uv.data.foreach_set('uv',np.asarray([table[j] for j in range(len(table))],'f').ravel())
    if any(p.loop_total>4 for p in m.polygons):raise ValueError('Triangulate with preserved normals on a copy first')
    m.update();m.calc_loop_triangles();m.calc_tangents(uvmap=uv.name)
    mat=o.matrix_world.to_3x3()
    nm=mat.inverted().transposed()
    records=np.array([[*(o.matrix_world@m.vertices[l.vertex_index].co),*(nm@l.normal).normalized(),
                       *(mat@l.tangent).normalized(),l.bitangent_sign,*uv.data[l.index].uv] for l in m.loops],'f')
    if len(m.uv_layers)>1:records=np.c_[records,np.array([q.uv for q in m.uv_layers[1].data],'f')]
    tris=np.array([t.loops[:] for t in m.loop_triangles],int)
    if not np.isfinite(records).all() or np.any(np.linalg.norm(records[:,6:9],axis=1)<.8):
        raise ValueError('Invalid tangent frame: '+o.name)
    return records[tris]
