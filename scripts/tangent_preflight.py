"""Check the exact Blender export tangent frames before spending time baking maps.
Call after installing the real normal-map UV on the evaluated export meshes.
No smoothing, UV rewrite, normalization, or editing of the artist's source.
"""
import numpy as np

def check_vectors(normal, tangent, sign):
    """Return one boolean failure mask per check, including non-finite components."""
    n, t, w = map(np.asarray, (normal, tangent, sign))
    if n.ndim != 2 or n.shape[1] != 3 or n.shape != t.shape or w.shape != (len(n),) or not len(n):
        raise ValueError("Expected a normal, tangent and sign for every nonempty mesh corner")
    if any(a.dtype.kind not in "fiu" for a in (n, t, w)):
        raise ValueError("Tangent frame arrays must be real numbers")
    n = n.astype(np.float64, copy=False)
    t = t.astype(np.float64, copy=False)
    w = w.astype(np.float64, copy=False)
    with np.errstate(invalid="ignore",over="ignore"):
        return {
            "normal_length": ~(np.abs(np.linalg.norm(n,axis=1)-1.) <= .001),
            "tangent_length": ~(np.abs(np.linalg.norm(t,axis=1)-1.) <= .001),
            "not_orthogonal": ~(np.abs(np.einsum("ij,ij->i",n,t)) <= .001),
            "handedness": np.abs(w) != 1.,
        }

def _array(seq, key, columns, dtype=np.float32):
    a = np.empty((len(seq), columns), dtype=dtype)
    seq.foreach_get(key, a.ravel())
    return a

def inspect(geometries):
    """Consume (object name, prepared export mesh, normal-map UV layer name) triples.
    Use the same triangulation, split normals and UV set as your GLB exporter.
    For multiple tangent spaces on one object, supply each relevant UV set.
    """
    import bpy
    records = []
    for name, source, uv_name in geometries:
        if not name or not uv_name or source.uv_layers.get(uv_name) is None:
            raise ValueError(f"Missing normal-map UV for {name!r} on {uv_name!r}")
        mesh = source.copy()
        try:
            mesh.calc_tangents(uvmap=uv_name)
            n = _array(mesh.corner_normals, "vector", 3)
            t = _array(mesh.loops, "tangent", 3)
            w = _array(mesh.loops, "bitangent_sign", 1).ravel()
            failures = check_vectors(n,t,w)
            bad = np.flatnonzero(np.logical_or.reduce(list(failures.values())))
            row = dict(part=str(name), uv=str(uv_name), corners=len(n), invalid=len(bad))
            if len(bad):
                starts = _array(mesh.polygons,"loop_start",1,np.int32).ravel()
                examples = []
                for j in bad[:12]:
                    poly = int(np.searchsorted(starts,j,side="right")-1)
                    examples.append(dict(corner=int(j), face=poly,
                        vertex=mesh.loops[int(j)].vertex_index,
                        errors=[key for key,mask in failures.items() if mask[j]]))
                row["examples"] = examples
            records.append(row)
        finally:
            bpy.data.meshes.remove(mesh)
    if not records:
        raise ValueError("No normal-mapped export meshes supplied")
    invalid = sum(r["invalid"] for r in records)
    return dict(kind="blender-tangent-preflight", ready=invalid==0,
        corners=sum(r["corners"] for r in records), invalid=invalid, checks=records)
