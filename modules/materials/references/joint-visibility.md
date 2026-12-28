# Joint visibility, intersections and surface transitions

For hard assemblies, soft-to-hard contact, overlaps or straps, inspect artwork, the V2Fun reference, actual mesh, exported asset and delivery viewer in order. Apply the same physical rules regardless of node names.

## Validate the assembly

1. Record the artwork crop, visible relationship, confidence, part pair, joint type, support, thickness, opening, motion, tolerance and evidence per region. Inspect mirrored and repeated parts individually. Preserve visible silhouettes and negative space. Infer hidden details conservatively. Separate dirt and shadows from grooves.
2. Distinguish integral forms, inserts, pressed fasteners, sliding fits, strap routing and suspended gaps. Blend integral parts continuously. Provide supported openings, seats, folded edges or bushings where separate parts meet. Avoid rods piercing solid sheets and invented hardware. Show soft compression and recovery. Preserve strap thickness through holes and loops. Check layer order, turn radii and extreme poses.
3. Apply parent transforms and nonuniform scaling in assembly space. Use the measured receiver normal as axis. Project the section tangent into the perpendicular plane and normalize. Replace degenerate basis vectors. Parallel transport sections along curved parts. Check ends, axes and sloped seating. Measure evaluated geometry for clamped bevels, softened corners and wavy flats.
4. Find neighbors in a broad pass. Inspect sections and local triangles for penetration, gaps, duplicate shells, flipped faces and enclosure. Review front, back, grazing and exploded views. Separate intentional fit from breakthrough. Fix geometry directly. Use [coplanar checks](coplanar.md) for flicker. Check angled intersections, gaps and camera even with zero candidates.

## Repeatable fit measurements

For small planar patches use NumPy and the companion audit scripts on static GLB. Supply measured values in `evidence/joint-plan.json`. Convert separately from bake coordinates in meters to glTF scene millimeters, Y up.

```json
{"interfaces":[{"from":"Support","to":"Spacer","center_mm":[2,11,4],"axis":[0,1,0],"probe_radius_mm":1.3,"window_mm":0.35,"target_mm":0.0,"tolerance_mm":0.02}]}
```

```powershell
python scripts/audit_interfaces.py exports/asset.glb evidence/joint-plan.json evidence/joints.json
```

- `from` and `to` identify unique node names or indices. Center on a measured support point with axis toward the supported part. List every interface including shims. Choose a solid disk on both faces away from holes, rounds and edges. Probe multiple azimuths around annular contacts. Set window half-width to include expected clearance and error while excluding unrelated layers.
- Each patch uses 25 normal probes at the center and two radii. Compare the support's outermost point with the neighbor's innermost point in the window. Positive means gap and negative means insertion. Check anchor drift separately from spacing. Derive targets from design and tolerances from scale, quantization and intended use. Investigate misses, skips or deviations instead of relaxing tolerances. Sampled static checks do not prove complete clearance. Section broad curves, soft bodies and cavities and inspect collisions and motion.

### Radial fits

For sleeves, holes and rims, identical nominal radii with different polygon counts can intersect. Align axes, check actual radii, angular phase and segments and include justified microclearance. Sample multiple axial sections away from bevels and broken slots. Use `mode: radial`, `center_mm` at the section axis, `axis` along the shaft, `from` for the inner part, `to` for the outer ring, `probe_radius_mm` for nominal outer radius of the inner part and `samples` for ray count around the circumference. Include polygon sagitta in tolerance and verify minimum clearance against design. For irregular profiles or rotational offsets add triangle checks and side views. Axial sampling alone misses radial fit errors.

## Treat both sides of one event

- Construct visible regions from assembled positions, facing, openings, pressure or motion evidence. Follow [surface continuity](surface-continuity.md). Internal mating faces must leave no external dark ring. Suspended gaps may occlude but cannot create pressure marks.
- Separate compressed core, seam mouth, shoulder and clean area. Allow compaction, expelled dust or polishing at the core. Vary dust at the opening by orientation, access, recess, moisture and shelter. Add broken polish, scratching or chips to shoulders according to contact frequency. Follow travel, keeping dust out of wiped tracks. Match intensity to style, condition and scale.
- Match substrate and source parameters to artwork. Calibrate broad color and directional grain, intermediate variation and a few focal marks in order. Share event position and scale. Derive hue, exposure, roughness, metalness and normals separately per side. Avoid duplicating noise. Metalness changes only with exposure or coverage. Recompute AO from visibility and check reach and contrast separately. Keep dark outlines out of BaseColor and avoid substituting AO for roughness.
- For confirmed dry ring deposits call `scripts/joint_finish.py` function `apply` after `surface_bake.finish` on approved rows only. `result` is a float N×8 array of sRGB, roughness, metalness, two slopes and height. Align `coords` with positions and normals in rest assembly space. Supply `center`, `axis`, `radius`, `width`, `reach`, `strength` and `evidence` for each ring, distances in meters. Set `pigment_linear`, `dry_roughness`, `response`, `buildup_m` and `seed` from reference. Treat pressure wear, oil and dry powder separately. Recompute height gradients and combine with grain normals. Preserve unsupported areas.
- After shape edits rebuild pairs, fields and affected UVs, tangents, AO and maps. Read back the export with matched camera, normals toggle, roughness, color, metalness, isolated AO and moving lights. Inspect continuity across bevels and adjoining planes, real material borders, padding and distant mip levels. Report geometry, channel and viewer results and omissions separately.
