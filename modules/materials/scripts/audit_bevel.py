"""Blender: inspect real dihedral and corner-normal discontinuities on evaluated mesh objects."""
import bpy,math,json,sys
from pathlib import Path
from collections import defaultdict

def measure(o,dg,split_degrees=8,sharp_degrees=60):
    t=o.evaluated_get(dg)
    m=t.to_mesh(preserve_all_data_layers=True,depsgraph=dg)
    try:
        mat=o.matrix_world.to_3x3().inverted().transposed()
        def N(a):return (mat@a).normalized()
        def angle(a,b):return math.degrees(math.acos(max(-1.,min(1.,a.dot(b)))))
        ns=[N(a.vector) for a in m.corner_normals]
        fs=[N(p.normal) for p in m.polygons]
        sides=defaultdict(list)
        for p in m.polygons:
            ids=list(p.loop_indices)
            for i,j in zip(ids,ids[1:]+ids[:1]):
                a,b=m.loops[i].vertex_index,m.loops[j].vertex_index
                sides[tuple(sorted((a,b)))].append((p.index,i,j) if a<b else (p.index,j,i))
        sharp=[];split=[];open_edge=0
        for (a,b),faces in sides.items():
            if len(faces)!=2:
                open_edge+=1;continue
            (i,p,q),(j,u,v)=faces
            theta=angle(fs[i],fs[j])
            gap=max(angle(ns[p],ns[u]),angle(ns[q],ns[v]))
            mlen=(o.matrix_world.to_3x3()@(m.vertices[a].co-m.vertices[b].co)).length
            record=[round(mlen,7),a,b,round(theta,3),round(gap,3)]
            if theta>=sharp_degrees:sharp.append(record)
            elif theta>1 and gap>=split_degrees:split.append(record)
        return dict(name=o.name,polygons=len(m.polygons),nonmanifold=open_edge,
                    zero_area=sum(p.area<1.e-15 for p in m.polygons),
                    sharp=len(sharp),longest_sharp=sorted(sharp,reverse=True)[:6],
                    split=len(split),longest_split=sorted(split,reverse=True)[:6],
                    bevels=[dict(width=b.width,segments=b.segments,clamped=b.use_clamp_overlap) for b in o.modifiers if b.type=='BEVEL'])
    finally:t.to_mesh_clear()

if __name__=='__main__':
    src,out=map(Path,sys.argv[sys.argv.index('--')+1:])
    if src.resolve()==out.resolve():raise ValueError('Use a distinct report file')
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    dg=bpy.context.evaluated_depsgraph_get()
    data=[measure(o,dg) for o in bpy.context.scene.objects if o.type=='MESH']
    out.write_text(json.dumps(data,indent=1,ensure_ascii=False),encoding='utf8')
    print('Evaluated',len(data),'objects. Entries are candidates for review, not automatic modelling errors.')
