"""Check evaluated geometry between two actual sculpt stages, before UV baking."""
from pathlib import Path
import hashlib
import itertools
import json
import os
import subprocess
import sys

STAGES = {"secondary": ("primary", "secondary"), "fine": ("secondary", "high")}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def snapshot(path):
    import bpy
    import bmesh
    import numpy as np
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    scene = bpy.context.scene
    dg = bpy.context.evaluated_depsgraph_get()
    objects, bounds, trees, pairs, skipped = {}, {}, {}, [], []
    for obj in sorted(scene.objects, key=lambda item: item.name):
        if obj.type != 'MESH' or not obj.visible_get():
            if obj.type in {'MESH','CURVE','SURFACE','META','FONT'} or obj.is_instancer:
                skipped.append(obj.name)
            continue
        ev = obj.evaluated_get(dg)
        mesh = ev.to_mesh()
        name = obj.name
        try:
            mesh.calc_loop_triangles()
            count = len(mesh.loop_triangles)
            if not count:
                skipped.append(name)
                continue
            p = np.empty((len(mesh.vertices),3), 'f')
            mesh.vertices.foreach_get('co',p.ravel())
            matrix = np.asarray(ev.matrix_world, dtype=float)
            p = p @ matrix[:3,:3].T + matrix[:3,3]
            need(np.isfinite(p).all(), "Nonfinite position in " + name)
            tri = np.empty((count,3), 'i')
            mesh.loop_triangles.foreach_get('vertices',tri.ravel())
            bm = bmesh.new()
            try:
                bm.from_mesh(mesh)
                border = sum(e.is_boundary for e in bm.edges)
                bad = sum(not e.is_boundary and (not e.is_manifold or not e.is_contiguous) for e in bm.edges)
            finally:
                bm.free()
            bounds[name] = (p.min(0),p.max(0))
            x,y,z = (p[tri[:,j]] for j in range(3))
            area2 = np.linalg.norm(np.cross(y-x,z-x),axis=1)
            deg = np.flatnonzero(area2 <= 0)
            uv_count = None
            if mesh.uv_layers:
                uv = np.empty((len(mesh.loops),2),'f')
                mesh.uv_layers[0].uv.foreach_get('vector',uv.ravel())
                indices = np.empty_like(tri)
                mesh.loop_triangles.foreach_get('loops',indices.ravel())
                a,b,c = (uv[indices[:,j]].astype(float) for j in range(3))
                b -= a
                c -= a
                area = b[:,0]*c[:,1]-b[:,1]*c[:,0]
                uv_count = int(np.count_nonzero((area==0)|~np.isfinite(area)))
            tree = trees[name] = BVHTree.FromPolygons(p.tolist(),tri.tolist(),all_triangles=True)
            hits = 0
            examples = []
            for i,j in tree.overlap(tree):
                if i>=j or not set(tri[i]).isdisjoint(tri[j]):
                    continue
                hits += 1
                if len(examples)<5:
                    examples.append(dict(triangles=[i,j], first_triangle_center=p[tri[i]].mean(0).tolist()))
            objects[name] = dict(triangles=count, boundary=border, invalid_edges=bad, self_hits=hits,
                                 self_examples=examples, zero_area=len(deg), uv0_invalid=uv_count)
        finally:
            ev.to_mesh_clear()
    need(objects,"No visible evaluated mesh in "+str(path))
    for a,b in itertools.combinations(objects,2):
        if np.any(bounds[a][1]<bounds[b][0]) or np.any(bounds[b][1]<bounds[a][0]):
            continue
        hits = trees[a].overlap(trees[b])
        if hits:
            pairs.append(dict(objects=[a,b], triangle_pairs=len(hits), witness=list(hits[0])))
    return dict(objects=objects, pairs=pairs, skipped=skipped, unit_scale=scene.unit_settings.scale_length)


def compare(before, after):
    old,new = before["objects"],after["objects"]
    pa,pb = ({tuple(pair["objects"]) for pair in state["pairs"]} for state in (before,after))
    review = {
        "added_objects":sorted(new.keys()-old.keys()),
        "lost_objects":sorted(old.keys()-new.keys()),
        "added_pairs":sorted(pb-pa),
        "lost_pairs":sorted(pa-pb),
        "opened":[name for name in new if new[name]["boundary"] and not old.get(name,{}).get("boundary")],
        "closed":[name for name in old if old[name]["boundary"] and name in new and not new[name]["boundary"]],
        "self_hits":[name for name,v in new.items() if v["self_hits"]],
        "invalid_edges":[name for name,v in new.items() if v["invalid_edges"]],
        "uv0_changed":[name for name,v in new.items() if name in old and
                       old[name]["uv0_invalid"]==0 and v["uv0_invalid"]!=0],
        "visibility_changed":sorted(set(before["skipped"])^set(after["skipped"])),
    }
    errors = {"zero_area":[name for name,v in new.items() if v["zero_area"]]}
    if before["unit_scale"]!=after["unit_scale"]:
        errors["scale"] = [before["unit_scale"],after["unit_scale"]]
    return ({k:v for k,v in review.items() if v}, {k:v for k,v in errors.items() if v})


def run(src, dst, output, stage):
    need(stage in STAGES and src!=dst and output.suffix=='.json' and output not in (src,dst),
         "Specify distinct input blends and a JSON report.")
    inputs = [digest(src),digest(dst)]
    a,b = snapshot(src),snapshot(dst)
    need(inputs==[digest(src),digest(dst)], "Inputs changed during audit")
    review, errors = compare(a,b)
    data = dict(stage=stage, inputs=inputs, before=a, after=b, review=review, errors=errors)
    output.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
    print(stage, "assembly",len(b["objects"]),len(b["pairs"]), "pairs", list(review), list(errors), digest(output))


def verify(src,dst,path,stage):
    data = read(path)
    need(data["stage"]==stage and data["inputs"]==[digest(src),digest(dst)],"Stale assembly evidence. Rerun "+stage)
    need(data["before"]["objects"] and data["after"]["objects"],"Empty assembly evidence")
    changes,errors = compare(data['before'],data['after'])
    need(not errors and not data["errors"], "Repair invalid geometry or units and remeasure: "+str(path))
    token = {"report_sha256":digest(path)}
    need(json.loads(json.dumps(changes))==data["review"],"Inconsistent assembly report")
    if changes:
        review = path.with_name(path.stem+'-review.json')
        need(review.is_file(), "Inspect "+str(path)+" and explain intended changes in "+str(review))
        response = read(review)
        reasons = response.get("reasons")
        need(response.get("report_sha256")==token["report_sha256"] and isinstance(reasons,dict)
             and set(reasons)==set(changes) and all(isinstance(v,str) and v.strip().lower() not in
             ('','ok','todo','pass','无','通过','待定','...','-') for v in reasons.values()),
             "Review changed pairs or topology for this exact report: "+str(review))
        token["review_sha256"] = digest(review)
    return token


def link(root,stage,blender=None):
    root = Path(root).resolve()
    e = root/'evidence'
    info = e/'inputs.json'
    if not info.is_file() or not read(info).get("sculpt_integrity"):
        return None
    src,dst = (root/'assembly'/(name+'.blend') for name in STAGES[stage])
    path = e/('assembly-'+stage+'.json')
    if blender:
        cmd = [str(blender),'-b','--factory-startup','--disable-autoexec','--python-exit-code','1',
               '-P',str(Path(__file__).resolve()),'--',str(src),str(dst),str(path),stage]
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith('V2FUN_')}
        subprocess.run(cmd,cwd=root,env=env,check=True)
        # Leave the comparison images and report available before collecting the assessment.
        return path
    return verify(src,dst,path,stage)


if __name__ == '__main__':
    a,b,out,phase = sys.argv[sys.argv.index('--')+1:]
    run(Path(a).resolve(),Path(b).resolve(),Path(out).resolve(),phase)
