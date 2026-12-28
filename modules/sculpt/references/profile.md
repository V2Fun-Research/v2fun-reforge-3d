# Sculpt a variable-width, variable-depth profile

Identify the secondary form's start, turns, contact, branches and end in the artwork and real clay. Establish transitions with broad shallow ridges, valleys and asymmetric shoulders. Save the reviewed secondary stage before adding shorter, narrower strokes at supported stress, fracture or pressure sites. Leave pigment-only features to material work. Keep one untouched side or nearby plane as a control. Use solid modeling for missing silhouette chunks, through-holes, large steps, overhangs and independent parts.

## Define a stroke

Use [profile.json](profile.json) in place of the action file in the [run_sculpt.py instructions](operations.md). Replace Panel anchors, units and dimensions with project values. Retain the same input preparation and new-output policy. Set `type` to `profile`. Place anchors along the surface with extra points at turns.

| Field | Contract |
|---|---|
| `points_m` | At least two world points in meters. No consecutive duplicates |
| `ray`, `reach_m` | Required observer-to-surface direction. Search distance either side of each anchor defaults to maximum radius. Cover relief and planned displacement without skipping the front or hitting an intervening layer |
| `radius_m` | Untapered core radius. A smooth profile approaches half height at half radius on each side. Combine both sides for full width at half height |
| `depth_m` | Positive for grooves, negative for ridges. Nonzero with consistent sign per stroke. Actual measured height follows the outward normal, so grooves measure negative |
| `left_lip_m`, `right_lip_m` | Independent banks, positive outward and negative inward, default 0. Left is outward normal crossed with forward tangent. Lip peak sits about 1.17 radii from center and the outer edge about 1.69 |
| `taper_m` | Start and end fade lengths along the surface arc. Give one shared value or two positive numbers. Defaults to first and last radii. Leave a measurable core |
| `min_segments` | Minimum transverse sampling across core half-height width. Integer default 4, minimum 3. For narrow side lips try 8 or more, increase lateral mesh density and inspect lips directly |
| `protect` | Optional spheres each with only `center_m` and positive `radius_m`. Inner 75% fully protected then fading outward. Existing object masks and preceding mask strokes also apply |

Radius, depth and both lips accept a scalar or one value per anchor, interpolated over anchor distance. Express changes to the main groove in one stroke where possible. Each vertex uses only its nearest segment. Equivalent collinear anchors do not stamp repeatedly. Separate strokes still add. Taper branches and check accumulated displacement. Local-X mirrored overlap uses the larger absolute contribution once. Define separate paths on asymmetric objects.

## Review the stroke

1. Rays land on the current object's actual geometry. Direction filtering, obscured-layer rejection, collision probes along the cut and flip checks apply only to that object and sampled rays. Check other parts, self-intersection, walls, contact and backs separately.
2. The script compares expected full width at half height to actual transverse triangle span in the core and wider tapered areas. If undersampled, return to the pre-stroke mesh, protect boundaries and subdivide locally. More measurement rays, repeated stamps or relaxed targets cannot repair insufficient geometry.
3. On unmasked core sections compare before and after meshes along the outward normal. Read arc length and target and measured width and height under `cross_sections`. Saving fails outside a measured-to-target width ratio of 0.58–1.52 or height ratio of 0.57–1.44. Keep stricter predeclared project limits. Inspect lips, fading ends, mask transitions and branch voids separately.
4. If too little core remains, split the path or reposition bends and taper. Review obliquely, under grazing light and at actual viewing size. Secondary turns must survive with fine detail off. Remeasure retained geometry from original views and coordinates after production. Verify baked details with normals off and on.
