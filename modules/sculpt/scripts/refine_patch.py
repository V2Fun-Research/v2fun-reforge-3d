"""Locally subdivide a connected, masked high-poly patch before sculpting, in a fresh Blender process."""
import bpy,bmesh,math,sys,json
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def require(ok,message):
    if not ok:raise ValueError(message)

def check_intersections(me):
    """Reject non-neighbour triangle crossings on the realized target mesh."""
    me.calc_loop_triangles()
    faces=[tuple(t.vertices) for t in me.loop_triangles]
    tree=BVHTree.FromPolygons([v.co.copy() for v in me.vertices],faces,all_triangles=True)
    for i,j in tree.overlap(tree):
        if i<j and not set(faces[i]).intersection(faces[j]):
            raise ValueError(f'Intersecting target triangles {i} and {j}. Check the input, patch boundary and cut depth.')

def refine(o,points,normal,radius,cuts,budget):
    """points in world metres, outward surface normal; grows only from the first valid surface."""
    require(o.type=='MESH' and not o.library and not o.data.library and not o.modifiers and not o.data.shape_keys and not o.find_armature() and not o.constraints,'Use a realized local high mesh without rig, keys or modifiers')
    require(type(cuts)==int and 1<=cuts<=10 and type(budget)==int and budget>0,'Choose cuts between 1 and 10, and a vertex budget')
    require(math.isfinite(radius) and radius>0 and len(points)>0,'Provide path and positive radius')
    unit=bpy.context.scene.unit_settings.scale_length
    mat=o.matrix_world.copy()
    require(unit>0 and mat.to_3x3().determinant()>0,'Apply mirrored transforms first')
    world=mat.to_3x3()
    require(all(abs(c.length-1)<1e-5 for c in world.col) and abs(world.determinant()-1)<1e-5,'Apply scale and shear first')
    inv=mat.inverted()
    ns=world.transposed()@Vector(normal)
    require(len(ns)==3 and ns.length>1e-10,'Missing surface direction')
    ns.normalize()
    r=radius/unit
    pts=[inv@(Vector(p)/unit) for p in points]
    bm=bmesh.new()
    try:
        bm.from_mesh(o.data)
        bm.faces.ensure_lookup_table()
        tree=BVHTree.FromBMesh(bm)
        old=len(bm.verts);broken=sum(not e.is_manifold for e in bm.edges)
        anchors=[]
        def anchor(p):
            _,no,i,_=tree.find_nearest(p,r)
            require(i is not None and no.dot(ns)>.15,'Cannot project anchor on intended side. Check scale, point and normal.')
            anchors.append(bm.faces[i])
        anchor(pts[0])
        segments=[]
        for p,q in zip(pts,pts[1:]):
            vec=q-p
            if vec.length<1e-10:continue
            count=max(1,math.ceil(vec.length/(.55*r)))
            for j in range(1,count+1):anchor(p.lerp(q,j/count))
            segments.append((p,vec,vec.length_squared))
        def near(pos):
            if not segments:return (pos-pts[0]).length<r
            for p,v,den in segments:
                diff=pos-p
                if (diff-v*max(0,min(1,diff.dot(v)/den))).length<=r:return True
            return False
        area=set();seen=set();stack=[anchors[0]]
        while stack:
            face=stack.pop()
            if face in seen:continue
            seen.add(face)
            if face.normal.dot(ns)<.1:continue
            if face not in anchors and not near(face.calc_center_median()) and not any(near(v.co) for v in face.verts):continue
            area.add(face)
            for edge in face.edges:
                if edge.is_manifold:stack.extend(edge.link_faces)
        require(all(f in area for f in anchors),'Path bridges separate surfaces or a steep turn. Split the pass.')
        # Constrain triangles at the border to avoid re-tessellating a warped quad.
        require(all(len(f.verts) in (3,4) for f in area),'Use triangles or quads inside the high patch')
        edges=sorted({e for f in area for e in f.edges},key=lambda e:e.index)
        require(all(e.is_manifold for e in edges),'Keep a buffer to open or non-manifold edges. Retopologize the rim separately.')
        neighbors={g for e in edges for g in e.link_faces if g not in area}
        require(all(len(f.verts) in (3,4) for f in neighbors),'Triangulate boundary n-gons first')
        old_area=len(area)
        quads={f for f in area|neighbors if len(f.verts)==4}
        orig_verts={v for f in area for v in f.verts}
        orig_edges=set(edges)
        if quads:
            # Preserve Blender's visible diagonal for every quad.
            bm.faces.index_update()
            need_ids={f.index for f in quads}
            me=o.data;me.calc_loop_triangles()
            tris={}
            for tri in me.loop_triangles:
                if tri.polygon_index in need_ids:tris.setdefault(tri.polygon_index,set(tri.vertices)).intersection_update(tri.vertices)
            fixed=[];alternate=[]
            for f in quads:
                (fixed if f.verts[0].index in tris[f.index] else alternate).append(f)
            for group,method in [(fixed,'FIXED'),(alternate,'FIXED_ALTERNATE')]:
                if group:bmesh.ops.triangulate(bm,faces=group,quad_method=method)
            # Rebuild patch from the original boundary and the faces attached to it.
            area={f for e in edges for f in e.link_faces if all(v in orig_verts for v in f.verts) and sum(t in orig_edges for t in f.edges)>=2}
            edges=sorted({e for f in area for e in f.edges},key=lambda e:e.index)
        estimate=cuts*len(edges)+cuts*cuts*len(area)
        require(edges and estimate<=budget,'Local budget exceeded before subdivision. Reduce the patch or cuts.')
        bmesh.ops.subdivide_edges(bm,edges=edges,cuts=cuts,use_grid_fill=True,use_single_edge=True,smooth=0.)
        bm.normal_update()
        require(0<len(bm.verts)-old<=budget,'Actual added vertices exceed budget or subdivision empty')
        require(sum(not e.is_manifold for e in bm.edges)==broken and all(f.calc_area()>0 for f in bm.faces),'Nonmanifold edge count changed or face collapsed')
        if o.data.users>1:o.data=o.data.copy()
        bm.to_mesh(o.data);o.data.update()
        check_intersections(o.data)
        return dict(object=o.name,before=old,after=len(bm.verts),added=len(bm.verts)-old,original_patch_faces=old_area)
    finally:bm.free()

if __name__=='__main__':
    plan,out=map(Path,sys.argv[sys.argv.index('--')+1:])
    require(out.suffix=='.blend' and not out.exists() and bpy.data.filepath,'Open the pre-stroke copy. Use a new .blend destination.')
    cfg=json.loads(plan.read_text(encoding='utf-8-sig'))
    print(refine(bpy.data.objects[cfg['object']],cfg['points_m'],cfg['normal'],cfg['radius_m'],cfg['cuts'],cfg['max_added_vertices']))
    require('FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve()),compress=True,copy=True),'Failed to save patch')
