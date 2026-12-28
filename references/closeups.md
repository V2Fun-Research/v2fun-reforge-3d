# Close-ups, joints and draped layers

Use the same `evidence/structure-plan.json` for [structure](structure.md), [material selection](material-choice.md), local reconstruction, complex joints and close-up delivery. Record user-selected regions and reference scale before fixing inspection positions. Use artwork for visible design, imported mesh views for sections and generated studies only as hypotheses. Preserve prior strengths at matched framing.

## Recover secondary forms

For each uncertain part lock an artwork crop, front and side clay sections and the assembled view. Follow force transfer from one solid to the next. Locate widening, narrowing, interrupted contours, recesses and axes. Inspect hidden and rear faces on the real mesh. Label unresolved inferences.

Examine bearings and forks where arms widen, sliders and guards where they narrow, sockets, washers and stops at supports. Match actual count and placement. Assign each visible pin its own `pivot` check. Build supports before housings and recheck exposure after assembly. Never substitute a single strip for an articulated chain or fill uncertainty with extra screws.

Distinguish continuous material, detachable rigid joints, rotating or sliding links and compressed soft overlaps. Check transition normals and texture continuity on one-piece forms, steps and rear seating on rigid links, pins, walls and static gaps on moving joints. Claim travel only with motion evidence. Tighten fabric and cables at clamps, apply gravity to spans and redirect contact against supports.

Compare clay, unlit color and grazing light separately. Resolve missing silhouettes and turns in secondary geometry, misplaced color in masks and viewer-only blur in filtering or display. Avoid hiding floating, penetration or flush seams under painted lines, AO or accessories.

### Verify each visible part

Set `zones[id].focus=true` for requested regions. When several parts are visible add `min_each_px` to the `exposed` check. This enforces a minimum first-hit pixel count per part as well as total coverage. Derive the floor from the smallest supported visible part. Use different angles for occluding parts. Specify both `face_part` and `support_part` for depth steps. Use separate boxes and signed geometric distance. Record mesh fusion, registration error or conflicts against the same source region.

```json
[
  {"id":"paired","type":"exposed","zone":"hinge","view":"front","box":[140,130,260,240],"parts":["LeftSeat","RightSeat"],"min_each_px":72,"limits":[0.06,0.82],"basis":"Each bearing shoulder must be visible"},
  {"id":"lip","type":"step","zone":"hinge","view":"front","box":[199,182,202,186],"support":[210,182,214,186],"face_part":"Channel","support_part":"RightSeat","min_fill":0.75,"limits":[0.002,0.01],"cloud_delta":0.003,"basis":"Inspect the inner recess against the adjacent seat"}
]
```

## Hanging cloth and returns

1. Mark fixed, hanging, returning, supported and free-edge zones of one panel. Infer weight, bend radius and thickness at scale. Use tension between supports, gravity at hems and compression around collision or bunching. Establish large arcs and layer lengths before uneven valleys, minor edge variation and micro-normals. Avoid unsupported bulges above fixings.
2. Measure peak-to-valley depth at least at the loaded end and free span of each main fold. Check hem returns, overlaps and occlusion obliquely. For multiple layers on a ray, model each layer and edge thickness separately. Shape splines and displacement from sections, preserving clearance through reversals. End folds where loading changes. Avoid cylindrical ridges, pin spikes and periodic waves.
3. For actual penetrating fasteners add a `drape` object as below. Supply two distinct `step` measurements with the cloth as the hit part on both sides, plus a cloth `span` and second angle. Primary, secondary and final checks use triangle intersections for anchors and clearances. Allow intersections only at intended overlaps, embedded joints or threaded fasteners. Review front, side and rear for punctures. For resting contact measure distance or sections instead of manufacturing penetration. Static proximity provides no motion guarantee.
4. Before deformation preserve continuous warp, weft, seam distance and thickness attributes. Follow weave with color, roughness and normals. Check hem and opening lighting, keeping actual occlusion in AO. Recheck both clearances, facing, self-intersection and internal hems on evaluated mesh and final export.

```json
{"panel":"Cover","anchor":"Top edge anchored in the lug","direction":"Pull diagonally toward the support, then hang vertically","return_edge":"Shorter outer layer, longer inner layer","contacts":["InnerClip"],"free_of":["HardShell"],"finish_free_of":["RaisedTrim"]}
```

Keep `contacts` and `free_of` parts from primary through final. Put later guards in `finish_free_of` for shape and final. Names must uniquely identify evaluated Blender meshes and GLB nodes. Use separate measured sections for merged anchors.

## Derive texture budgets from viewing distance

Before shape lock establish main and nearest inspection distances. Determine the smallest required chip, polished band or yarn bundle at physical scale. For new imports with complex joints, explicit focus or anchored drapery add top-level `detail_regions` covering at least the highest-priority joint, every focus region and each drape zone. Register a part only once.

```json
{"detail_regions":[{"zone":"hinge","parts":["LeftSeat","RightSeat"],"feature_mm":1.8,"minimum_px":3,"view":{"height_mm":240,"height_px":480,"texels_per_pixel":1.1},"probe_mm":0.35,"reason":"Exposed substrate along the seat edge is about 2 mm wide"}]}
```

`minimum_px / feature_mm` gives required effective texels per millimeter. GLB units are meters. Allocate enough width for meaningful sampling on visible seams, narrow sides and close-up parts. Use physical coordinates for procedural textures and maintain direction across islands. Rebake larger atlases from detailed sources. Interpolation cannot recover missing information.

Use [surface distance](../modules/materials/scripts/surface_contacts.py) between approved neighbors for pixel contact masks. Follow movement with short polished streaks. Add localized oil to bearing edges only with evidence and raise roughness on dust-catching stationary steps. Keep channels independently controllable at shared anchors. Avoid distributing dirt from whole boxes, UV strip edges or raw AO alone. Check exposed substrate, coverage, metallic and intrinsic medians.

Use `python scripts/detail_budget.py PLAN GLB OUT` for standalone diagnostics. Final checks record `detail_sampling` in `structure-final.json`. Measure the smallest UV footprint across actual base color, normal and metallic-roughness maps relative to world triangle area. Use area-weighted P10 per part. New plans also check the minimum singular value of the texel mapping within each triangle. Capacity still requires source, render and display inspection. Examine overlaps, seams, grazing views and procedural frequency at 1:1 and target distance. Use static triangle GLBs and baked UVs. Resolve transforms, pose, compression and external maps on a working copy as needed.

Keep close and whole views at matching light and coordinates with source wire and material channels. Crop original pixels without simulating hidden views. Record unresolved deviations. Measure [first-hit sampling](visible-texels.md) at overview, normal close-up and extreme macro separately. After resizing inspect actual dimensions, receivers and regional distributions again.

### Preflight each part, slot and channel

After UV layout and before baking run [atlas preflight](../scripts/atlas_preflight.py) for each receiver. Broad surfaces can hide undersampled brass rings, fittings and seams. Compute short-axis P10 for each slot. Count packed roughness and metallic as one group and measure separately from color.

For corner-expanded `scene_data` with shared UVs and dimensions, use this Blender example. `s.p` contains transformed meter coordinates, `s.atlas` final UVs and `sizes` slot names mapped to edge length or width and height. Include all triangles for each registered part.

```python
from atlas_preflight import shared_atlas
from flow import write, need
forecast = shared_atlas(plan, s, sizes)
write(evidence / "atlas-preflight.json", forecast)
need(forecast["ready"], "Check blocked and rebake before the full texture bake")
```

For different UVs or resolutions use `estimate(plan, receivers)`. Provide one `(part, slot, positions_m, channels)` per part and slot. Triangle positions have shape N×3×3. Each of `base`, `rough-metal` and `normal` maps to its own pair of N×3×2 corner UVs and [width, height]. The tool reads arrays without changing UVs or maps.

Fix degeneracies in `blocked` before the `rebake` queue. Repack affected regions only when permitted. Under a UV lock evaluate source detail and memory, increase affected dimensions and rebake from originals. Avoid interpolation or extra contrast. Refreeze baseline maps after resizing. AO increments and regional medians require identical sampling and dimensions. Confirm on the final GLB.

## Preflight tangent bases

Run [tangent preflight](../scripts/tangent_preflight.py) in Blender with final normal UVs, split normals and evaluated geometry. Match exporter triangulation and custom normals. Supply object name, temporary export mesh and each actual normal UV name. Calculations use a copy.

```python
from tangent_preflight import inspect
basis = inspect(export_meshes)  # iterable of (part_name, export_mesh, normal_uv_name)
write(evidence / "tangent-preflight.json", basis)
if not basis["ready"]:
    raise ValueError("Inspect the reported face, corner and vertex before baking")
```

Check normal and tangent lengths, orthogonality, finite values and handedness. Negative signs are valid for mirrored UVs. Reported face and corner indices refer to this export mesh. Locate every invalid corner before baking.

Isolate bad faces. On narrow bevels compare shortest and adjacent edges, angles and dimensions. Merge redundant points only on the same continuous surface. Preserve seams, sharp edges, separate parts and thin walls. Check closure and orientation. For warped caps check near-perpendicular triangle and corner normals, rearrange loops or add internal support to preserve section corners. Avoid blind center fans in concave polygons. Check clearances and coincident walls at returns and layered bores.

Never hide failures with constant tangents, altered map strength or extra AO. After geometry or smoothing changes repeat shape, collision, density, tangent and seam checks. Rebake all affected channels and validate the GLB under matching grazing light.

## Combine display and surface requirements

For `closeup_review=2` give each `detail_regions` entry a `view`. Set `height_mm` to visible vertical extent at the inspected depth. Set `height_px` to actual visible pixels including display scaling and excluding margins. For perspective multiply perpendicular target-plane distance by twice the tangent of half the vertical field of view. Account for zoom, crop and output size. State tested window, distance and any assumed real-world scale. Limit claims to this viewing range.

Use `texels_per_pixel` of at least 1, adding headroom as needed. Screen demand equals `height_px × texels_per_pixel / height_mm`. Reconstruct each UV Jacobian using actual dimensions, take the smallest singular value and choose the weakest channel per triangle. Compare area-weighted P10 to both screen and physical demand. Register tiny strips separately and inspect the nearest target plane under strong depth variation.

At matched light, camera and resolution inspect color, normals, roughness, AO, PBR and oblique sweeps. Check embedded dimensions, decoding, UV stretch, wasted atlas space, source period, device downscaling and drawing buffer size. Resolve preview-only blur through viewer filtering, anisotropy and mipmaps. Avoid disabling mipmaps or selectively sharpening.

Rebake affected slots from editable sources and original coordinates. Replace weak inputs with licensed alternatives or supported process detail. Resample color in linear light, recalibrate medians, treat roughness and metallic as data and renormalize tangent normals. Check sparkle at distance, seams at grazing angles, clean labels and optics, bindings and secondary compression.

## Texture-only diagnostics

Use [locked revision steps](texture-revision.md) for production. Preserve prior GLB, project, matched previews and signed plan. Lock evaluated geometry, transforms, UVs, wireframe, normals, tangents, assignments and camera. Extend older plans only on separate copies. Explain implications before changing seams or shape.

~~~text
python scripts/detail_budget.py PLAN BEFORE.glb OLD.json
python scripts/detail_budget.py PLAN AFTER.glb NEW.json
python scripts/closeup_texture.py BEFORE.glb AFTER.glb COMPARE.json --plan PLAN
~~~

Without `--plan` only structure is compared. Use readable static triangle GLBs with identical node, index and attribute order. Investigate exporter reordering before claiming identity.

`probe_mm` sets center-to-side sample distance, defaulting to one fifth of `feature_mm`. Sample valid triangle interiors on a single material. Compare the center with the mean of two neighbors for linear luminance, tangent unit normals and roughness. Inspect P90 and mean. Noise can raise values and antialiasing can reduce them. `interior_fraction` indicates usable area. For thin or sparse faces reduce the step and inspect manually. Mark missing samples unmeasured.

Keep synchronized approved and revised views with genuine embedded maps. Check clarity, retained shape, regional medians, mark continuity and contact staining both still and rotating. For vague feedback include at least one sample per main material and the most failure-prone feature.
