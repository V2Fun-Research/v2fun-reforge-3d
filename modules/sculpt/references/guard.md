# Guard triangles before writing a stroke

For custom NumPy brushes validate candidate displacements before mesh writeback. Freeze triangle topology, space, units, vertex order and winding. Apply object scale and include neighboring faces connected to protected areas. Use Blender `loop_triangles` for actual triangle indices. Resample after topology changes.

```python
from sculpt_guard import guard_displacement  # Add this module scripts directory to sys.path first
safe, report = guard_displacement(vertices, triangles, delta, protect=mask)
candidate = vertices + safe
```

- `vertices` and `delta` have shape N×3. Zero this stroke's displacement outside its support. `triangles` is an F×3 integer array. Optional `mask` has N entries in [0,1], where 1 locks and 0 permits motion. Transitions scale by 1 minus mask. Avoid multiplying an existing soft mask twice.
- For every affected face constrain signed area projected onto its original normal throughout linear motion. `min_area_ratio` defaults to 0.10. The final-to-original shortest altitude ratio `min_height_ratio` defaults to 0.25. `max_shear` defaults to 0.82 and limits the third vertex's displacement relative to the interpolated displacement at its perpendicular foot on the longest edge, normalized by original altitude. All thresholds are dimensionless. Apply rigid transforms separately.
- Only movable vertices of failing faces are reduced. `decay` defaults to 0.7 per iteration and `max_steps` to 32. No displacement spreads outside the stroke. Inputs remain unchanged. The result contains floating-point displacement and statistics. On error stop writeback and inspect degeneracy, narrow edges and density. Many `reduced_vertices`, tiny `min_scale` or failed sections require refinement before recutting and measuring again. Keep the limits intact.
- The function checks deformation of supplied triangles only. Use BVH before and after writing for self-intersection and interference. Check original fits, thin walls, occlusion, protected regions, precision loss, topology, tangents and UVs after export. Reducing displacement cannot restore lost detail or repair existing slivers.
