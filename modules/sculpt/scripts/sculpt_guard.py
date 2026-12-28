"""Local safety pass for proposed displacements on a fixed triangle mesh. NumPy only."""
import numpy as np


def _dot(u, v):
    return np.einsum('ij,ij->i', u, v)


def _longest2(a, b):
    return np.maximum(np.maximum(_dot(a, a), _dot(b, b)), _dot(b-a, b-a))


def guard_displacement(vertices, triangles, delta, protect=None, *, min_area_ratio=.1,
                       min_height_ratio=.25, max_shear=.82, max_steps=32, decay=.7):
    """Return (safe_delta, stats). No input is modified. 1 = locked, 0 = editable.

    Ratios are relative to each affected triangle's pre-stroke geometry. This
    conservative mesh-local check cannot detect collisions between surfaces.
    """
    v = np.asarray(vertices, dtype=np.float64)
    t = np.asarray(triangles)
    d = np.asarray(delta, dtype=np.float64)
    if v.ndim != 2 or v.shape[1] != 3 or d.shape != v.shape or not len(v):
        raise ValueError("vertices and delta must have matching nonempty (N,3) shapes")
    if not np.isfinite(v).all() or not np.isfinite(d).all():
        raise ValueError("Non-finite coordinates or displacements")
    if (t.ndim != 2 or t.shape[1] != 3 or not len(t) or t.dtype.kind not in 'iu'
            or t.min() < 0 or t.max() >= len(v)):
        raise ValueError("triangles must be valid (F,3) integer indices")
    if not (0 < min_area_ratio < 1 and 0 < min_height_ratio < 1
            and 0 < max_shear < np.inf and 0 < decay < 1
            and type(max_steps) is int and max_steps >= 0):
        raise ValueError("Invalid displacement guard limits")
    m = np.zeros(len(v)) if protect is None else np.asarray(protect, dtype=np.float64)
    if m.shape != (len(v),) or not np.isfinite(m).all() or m.min() < 0 or m.max() > 1:
        raise ValueError("protect must have shape (N,) in [0,1]")
    d = d * (1.-m[:, None])
    moved = (d != 0).any(axis=1)
    stats = dict(tested_faces=0, protected_vertices=int((m==1).sum()),
                 moved_vertices=int(moved.sum()), reduced_vertices=0, steps=0,
                 initial_flips=0, initial_narrow=0, initial_shear=0, min_scale=1.)
    if not moved.any():
        return d, stats
    # Keep the original incident set, including edges across the mask boundary.
    ids = np.flatnonzero(moved[t].any(axis=1))
    faces = t[ids].astype(np.intp, copy=False)
    if not np.all(np.isin(np.flatnonzero(moved), faces)):
        raise ValueError("Moved isolated vertex without incident triangles")
    stats['tested_faces'] = len(faces)
    p = v[faces]
    # Rotate each triangle cyclically so AB is its longest side. The distance
    # from C to AB is the shortest altitude, even on a thin UV sliver.
    e = np.roll(p, -1, axis=1)-p
    longest = np.argmax(np.einsum('ijk,ijk->ij', e, e), axis=1)
    faces = np.take_along_axis(faces, (longest[:,None]+np.arange(3))%3, axis=1)
    ia, ib, ic = faces.T
    a, b = v[ib]-v[ia], v[ic]-v[ia]
    n = np.cross(a, b)
    area2 = _dot(n, n)
    length2 = _dot(a, a)
    invalid = (area2 <= 1.e-24*length2**2) | ~np.isfinite(area2)
    if invalid.any():
        raise ValueError("Rebuild degenerate source triangles "+str(ids[invalid][:10].tolist()))
    foot = (_dot(a,b)/length2)[:,None]
    h2 = area2/length2
    scale = np.ones(len(v))
    for step in range(max_steps+1):
        safe = d*scale[:,None]
        da, db = safe[ib]-safe[ia], safe[ic]-safe[ia]
        new_a, new_b = a+da, b+db
        new_n = np.cross(new_a, new_b)
        # Projection of oriented area along the original normal is quadratic
        # during a straight displacement. Test interior minima as well.
        end = _dot(n, new_n)/area2
        quad = _dot(n, np.cross(da, db))/area2
        linear = end-1.-quad
        inside = (quad > 0) & (linear < 0) & (linear > -2*quad)
        area = np.minimum(1.,end)
        area[inside] = 1.-.25*linear[inside]**2/quad[inside]
        height = np.sqrt(_dot(new_n,new_n) / np.maximum(
            _longest2(new_a,new_b),np.finfo(float).tiny) / h2)
        diff = db-foot*da
        shear = np.sqrt(_dot(diff,diff)/h2)
        if not (np.isfinite(area).all() and np.isfinite(height).all() and np.isfinite(shear).all()):
            raise ValueError("Rescale input to a numerically usable coordinate range")
        if step == 0:
            stats.update(initial_flips=int((area<=0).sum()),
                         initial_narrow=int((height<min_height_ratio).sum()),
                         initial_shear=int((shear>max_shear).sum()))
        bad = (area<min_area_ratio) | (height<min_height_ratio) | (shear>max_shear)
        if not bad.any():
            stats.update(steps=step, reduced_vertices=int((scale<1.).sum()),
                         min_scale=float(scale.min()), min_projected_area=float(area.min()),
                         min_height=float(height.min()), max_shear=float(shear.max()))
            return safe, stats
        if step == max_steps:
            raise ValueError("Unresolved triangle limits. Subdivide before sculpting or "
                             "reduce stroke amplitude near faces "+str(ids[bad][:10].tolist()))
        affected = np.unique(faces[bad])
        scale[affected[moved[affected]]] *= decay

