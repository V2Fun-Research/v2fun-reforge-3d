# Calibrate each region

## Diagnose before editing

1. Inspect artwork, imported mesh and prior version together. Hide textures to locate silhouettes, internal breaks, wall thickness, steps, holes and occlusion. Inspect unlit color, roughness, metallic and normals separately. Test competing explanations for highlights with sections and grazing views. Check every location identified by the user.
2. Save the previous revision. Lock camera, regions, target values, measurement methods and reasons for tolerances. Record both the width of the actual flat section and the design width extrapolated to intersecting edges. Inspect part, paint and UV boundaries separately. Model wide planar cuts explicitly and reserve bevel smoothing for small radii.
3. Check neighbors after each edit. Recompute projections, UVs, AO, tangents, roughness and paired contact marks after geometry changes. Reuse maps only when the receiver and 3D position are unchanged. Inspect the exported GLB.
4. Compare visible artwork color and intrinsic reference color under matching camera, exposure, environment, tone mapping, normal and shadow settings. Mark unknown lighting as a lit observation. After median matching, check highlight shape, contrast, mark coverage and clean areas using the [layer method](../modules/materials/references/median-layers.md).
5. Append measurements and causes to the [repair log](repair-loop.md). For placement errors inspect camera, geometry and receiver first. For misplaced unlit tones inspect base medians, label masks and paint order. For lit-only errors inspect material family, roughness, normals, AO and color management. Avoid compensating for lighting with paint. Preserve failures, correct locally and retest neighbors and distant views. If convergence stalls, revisit assumptions. Document unresolved gaps. Finish after readback and resolution of known deviations, reporting the actual scope checked.

## Data contract

Add `calibration` to every region in `reference-pairs.json`. Normalize EXIF orientation. Use pixel boxes inclusive at top left and exclusive at bottom right. Replace the illustrative values below.

```json
{"calibration":{
  "method":"static","section":"Flat slope between two breaks, radii at the ends only",
  "straight_chamfer":true,"profiles":["lip"],
  "material":"paint","clean":[82,71,121,90],
  "tone_basis":"Sample both sides away from reflections. Cross-check against the model",
  "extent":"third upper segment","protect":"central lettering and fresh paint",
  "depth_basis":"Coating process and target resolution","relief_um":[-60,-12,9],
  "effects":[{"kind":"wear","box":[62,52,86,66],"attachment":"outer lip step",
    "body":"polished transition","boundary":"chipped coating","micro":"local fine grooves"}]
}}
```

For genuinely pristine surfaces explain empty `effects` and `[0]` relief. Leave `profiles` empty without straight, broad chamfers. Otherwise supply `evidence/profiles.json` with `frame=blender_z_up` and a camera containing `eye_m`, `target_m`, `up`, `focal_px` and `size`. Each profile needs `id`, `node`, two world endpoints apiece for parallel edges `inner_m` and `outer_m`, measurement direction `axis_px` and inclusive pixel interval `width_px`. Test breaks separately. Run `python scripts/audit_profile.py export.glb plan.json result.json` on an interim frozen clay export to measure triangle sections, normals and adjacent supports. Repeat automatically on delivery. Document appropriate silhouette, section or distance checks for curved, flexible and irregular parts.

For opaque static meshes add `evidence/probes.json` with the same frame and camera. Each probe specifies `region`, `node`, `box`, `target_rgb`, `max_error`, `min_coverage`, `span_range` and optionally `normal_spread_min_deg`. Follow [sampling guidance](../modules/materials/references/median-layers.md). Use at least one per static region and separate different materials. Both plans are locked and measured against the exported mesh. For deformed, transparent, specially shaded or unmeasurable inputs use `manual` with `limitation`. Provide regional `section_test` and `colour_test`, each with `metric`, two-value `range` and `value`. Review evidence images and never switch modes merely to bypass failure.

For user-specified marks add `evidence/marks.json`. Verify the box lies on the intended part and record segmentation limits. Run `check_reference_pairs.py` by stage. Archive the old chain and justify redesigned targets. To extend unchanged targets pass the original plan via `--previous` at plan time. Keep prior evidence intact. If needed, build a temporary project gallery with `triview.cjs` before final checks. Route failed readback to the originating step.
