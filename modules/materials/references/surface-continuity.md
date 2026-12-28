# Texture continuity across parts and joints

## Diagnose before repainting

Lock reference camera, pose, framing and units. Register clay, unlit base color, neutral shading without normal maps and complete PBR to shared landmarks. Inspect the silhouette and major negative spaces before marked crops. Return to modeling for proportion, bevel, thickness, pivot, layer order or occlusion errors. If scope is materials only, preserve the mesh and report structural issues. Keep initial, revised and exported comparisons, including backs and assemblies.

| Symptom | Isolate | Expected result |
|---|---|---|
| Narrow glints or broken clay shading | Disable normals, check sections, overlap clamping, sharp flags and corner normals | Flat planes, continuous curves, clear intentional edges |
| Wear confined to bevel strips | Display slots, islands, projection weights and masks. Repack and rebake | Same physical location on both shoulders with intentional interruptions |
| Uniform mottling at joints | Disable grain, inspect contact differences and sections on both parts | Distinct core, mouth, rim and distant response |
| Good front view, poor relighting | Move light and inspect base color, AO, roughness, metallic, normals and reflection separately | No baked highlights, reflection width and type match the surface |

For every major part, visible joint and critical small feature record the reference patch or landmark, receiver, top medium, local and neighboring colors, direction and physical period, clean patch, dominant mark location and coverage, gloss evidence, structural role, confidence, exported location and error. Distinguish subject images, style examples and issue screenshots. Use inspected source geometry and libraries to fill gaps. Mark uncertain rear, dark and reflective regions as inferences.

1. Confirm camera and part identity. On registered masks compare silhouette overlap, coating area, corrosion overspill, grain direction and mark distance to landmarks. Report missing and unauthorized marks separately. Use overlays or annotations when segmentation is unreliable.
2. Sample several unclipped, nonreflective midtone patches per surface. Preserve warm/cool and brightness order and range. Distinguish sRGB from linear. Calibrate broad color and quiet areas before clusters and rare accents. Exclude illumination, AO and specular highlights from base color.
3. Derive metallic from the outer medium. Only exposed conductors justify a metal response. Infer roughness from process, reflection width, friction and deposits, then relight. Treat realism and age independently. A single image cannot determine every channel.
4. Compare the matched final view, isolated channels and relighting per region. Return each critical error to its originating stage, even when global statistics look acceptable.

## Verify edge geometry

Choose exposed radii from thickness, manufacturing, reference glints and close-up pixels. Preserve original oriented ridges and grooves. Apply scale and units on a copy. Check doubles, knife tips, nonmanifold geometry, self-intersections and reversed faces. Measure the evaluated roundover in section. Overlap clamps can shrink an entire bevel. Repair tips before grouped beveling. Avoid stacked bevels and protect grooves, material breaks, thin overlays and intentional sharp edges.

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/audit_bevel.py -- model.blend edges.json
```

The report covers evaluated dihedrals, endpoint corner-normal differences, world lengths, nonmanifold candidates and degenerate faces. `longest_sharp` and `longest_split` list length, two vertex IDs, dihedral and maximum endpoint deviation. Default screening identifies edges above 60° and normal jumps of at least 8° in the 1°–60° range. Sweep light over clay to check arc resolution, shoulders, plane bulging and normals split on smooth faces.

For confirmed continuous segments use `surface_charts.smooth_bevel(mesh, max_dihedral=51)` for area-weighted corner normals by fan. Select a per-part angle. Keep sharp flags unless reviewed individually. Duplicate shared meshes before using `respect_sharp=False`. Lock triangulation, UVs and tangents before baking. Compare the exported GLB with normals enabled and disabled.

## Anchor events in physical space

Use UVs for storage. Keep position, size, direction and medium independent of island margin, slot ID, bevel strip width and island-specific seeds.

- Use common assembly space for interactions and rest-local coordinates for inherent texture. Use bind pose, surface parameters or yarn-aligned fields for deformations. Check for swimming. Share events and seeds across faces. Restrict thin shells and overlaps by connectivity, orientation, receiver and visibility.
- Extend a continuous coating across bevel and both planes. Use distance from finite physical ridges, use history and reference marks. Establish permitted and protected regions. Modulate coverage at low frequencies, intermittent clusters at medium frequencies and sparse pits or scratches at high frequencies. Separate scratches, exposure, oxidation, deposits and polish. Align base color, roughness, metallic and height with different strengths. Preserve trim, labels and genuine changes of medium.
- Use [registered masks](surface-library.md) for multiple islands. A unique atlas can still contain disconnected pieces. Reuse UV0 for stock where appropriate but use unique coordinates for singular events. Resample the same spatial points after mirroring, repacking or resizing.
- Check density, overlap, winding, stretch and narrow strips. Reallocate UV area, join charts or supersample unresolved edges. Set padding by target mips, filtering and island spacing. Convert normals to a common frame, then the final triangle tangent basis, including mirror sign and green-axis conventions. Compare decoded directions across charts.

### Offline reference implementation

Import `scripts/surface_charts.py` and `surface_bake.py`. The sample recipes cover static steel and painted steel. Replace medium and response for other substrates. Never apply ferrous rust to aluminum, wood, skin or fabric.

1. Work in meters. Before modifiers capture `lines = surface_charts.creases(source)` and filter nonphysical features and adjacent shells. Combine `charts(obj)` lists from triangulated copies. Run `table, density = pack(rects, res, pad=12)` and `encode(obj, table[obj.name])` for UV0. Save position, normal, tangent, sign, UV0 and optional UV1 in NPZ keyed by object name, with `lines_` plus name for edges. Keep the original. Inspect projected charts for overlap and use manual or surface coordinates for directional curves.
2. For `surface_bake.sheet(npz, config, recipes, stock_for, output, delta=None)` supply `res`, `density` and `parts` mapping object names to stock keys. Return aligned same-size maps with `stock(base, orm, normal)`. Per object set `surface`, positive physical `span`, XYZ `offset`, `seed`, edge `reach`, `scale`, and `exposure`, `damage`, `oxidation` in 0–1. Optional `linear_multiplier`, `roughness_shift` and `patches` customize the region. Patches need center, XYZ radii, gain and evidence. Optional `delta` accepts top-first H×W×1 signed UV1 roughness changes. Apply once.
3. Inspect `subpixel_triangles` and three rows of `samples_loss_oxide` for sample, coating loss and oxidation counts on ridge, shoulders and distant surface. Check masks, storage and scale when expected shoulder samples are absent. Output BaseColor, MR and tangent Normal. Bind independent AO to its actual UVs.

## Derive contact from the assembly

Review [assembly contacts](assembly-contacts.md). Use evaluated geometry. Bounding boxes only narrow candidates. Distinguish designed insertion from erroneous intersection and correct interference first. For each received texel inspect nearest neighbor, direction, relative normals, distance, vertical orientation, accessibility and first blocking surface on both sides. Sparse vertex sampling can miss contact. Check stacked layers for bleed.

| Relationship | Interior | Exterior |
|---|---|---|
| fixed | Check seals, occlusion and cleaning | Intermittent dry dust or oxidation at open mouths |
| pressed | Supported compaction, polish or oil can smooth the core | Rougher retention band outside, excluding wipes |
| sliding | Follow actual stroke and direction | Separate lubricant ends and side dust |
| gap | No compression | Supported dust or shelter only |
| sheltered | Verify clearance, no friction | Weak orientation-dependent deposits without transfer through walls |

Tune broad variation, seam response and fine texture independently. Avoid saturation. Share coordinates but allow different strengths and widths. Change metallic only with the medium. Bake AO separately. Use unamplified occlusion and orientation as evidence only. Prepare unique UV1 through [assembly verification](assembly-verification.md). Add a measured contact plan to `assembly_ao.prepare` when needed.

```json
{"spatial_contacts":{"scale":1,"tolerance":0.0005,"pairs":[
 {"a":"base","b":"cap","mode":"pressed","width":0.015,"first":1.0,"second":0.8,"evidence":"Assembly section shows clamping and polished shoulders."}
]}}
```

`a` and `b` reference existing groups. `tolerance` is near-contact tolerance and `width` the response radius in meters. `first` and `second` are gains, with zero protecting a side. `scale` controls spatial texture scale. Inspect `SpatialContacts.json` for `samples_by_pair`, `no_response`, unresolved pairs and coverage. By default change only G. Static appearance cannot establish load, friction coefficient or history. Supplement missed edge contacts with sections, denser samples or geometry queries. Inspect sliding endpoints and travel.

## Inspect the export

Use [physical edge readback](audit-surface-uv.md) for paired base color, roughness and metallic means, tails and worst parts. Inspect AO, normals, tangents, near and distant mips and grazing light. Rebuild the baseline after topology changes. Track unmatched areas with anchors and sections. Never count missing edges as zero error.

Only for a single continuous medium on one shared, non-overlapping atlas use `surface_gutter.pairs(glb, names, uv_set=1)` and `limit_jump(rgb8, pairs)` to bound bilinear G residuals. Correct spatial fields first. Protect true material breaks, independent wear and decals. Retain the original and report gaps and uncertainty after rechecking seams and local contrast.
