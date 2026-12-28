# Build and inspect secondary form separately from fine carving

## Identify the shape before selecting a brush

1. Match the artwork camera and compare the same feature in the art, actual untextured V2Fun mesh and current clay. Prioritize art. Measure endpoints, direction, contour turns, changing width and occlusion. Use end views, grazing angles and sections for thickness, backs and displacement sign. Technique examples suggest transitions only. Label depth ranges inferred from a single view. Never convert brightness directly to height.
2. Divide the frame into focal, transition and quiet areas. Review primary form at thumbnail size, secondary form at delivery size, detail enlarged and again at delivery size. Mark user callouts, joints and narrow features vulnerable to loss. Record carrier, endpoints, branches, width and depth changes, left and right banks, force or fabrication, protection and delivery method. Register both scales where visible. Avoid carving unresolved reflections or pigment.
3. Start on a small difficult patch. Extend only when relief reads on untextured clay from front, opposite grazing lights and an oblique view. Match spacing, curvature, area and terminator changes to local evidence. Leave calm planes and vary repetitions by loading or damage.
4. Keep separate primary, secondary and high meshes. Primary establishes silhouette and support. Secondary shapes carriers, ridges, valleys and transitions. Add localized short cuts at the fine stage. Toggle each against its predecessor and verify protected areas. For details lost at delivery size choose retained geometry, baked normals, color or roughness by role.

| Substrate | Secondary form | Evidence-supported detail |
|---|---|---|
| Wood or root | Grow ridges along fibers, compress inner bends, open outer curves. Build fork root and void together. Inspect end grain | Fade segmented splits along grain. Keep branches shorter than the primary fracture and form thin lips. Leave color-only rings to pigment |
| Stone | Establish steps, break depth and silhouette before cracks along joints | Local chips, interior facets and small cracks ending at ledges. Avoid uniform outlines, noise and rounding |
| Metal, machinery or ornament | Real thickness, bevels, seats and fits before relief base, negative shapes and layer order | Separate carved banks, stamped shoulders and impacts. Protect mating faces and straight machining. Paint and rust alone need no pits |
| Thick cloth, leather and straps | Seat layers, start folds at forces and flatten tension zones. Verify corner thickness and gaps | Add short creases, lips and pressure at bends and seams. Use resolvable normals for fine weave |

## Measurement contract

- New joint projects use `sculpt_review` 4. Read [handoff](handoff.md) and [stages](stages.md). In `evidence/sculpt-plan.json` add `layer` to each representative section in every relief region. See the [complete example](detail-plan.json). Give a ridge and its fine carving different IDs. `retain` and `bake` describe delivery independently of stage.
- `stage: secondary` compares primary → secondary, `stage: fine` compares secondary → high. Default names use `section.object`. For renames set `source_object` and `target_object`. Fine targets must match the final high-mesh section object. Register world coordinates, units, pose and sampled face. Resolve misses, occlusion and face changes before measuring. Use this only for a height field continuously sampled along the outward normal across both banks. Inspect holes, undercuts, silhouette loss and layered shells with volume views and solid sections.
- In `basis` describe art and mesh evidence and the decision. Layer `height_m` bounds the signed peak in same-point ray-height differences after subtracting a linear trend between banks. Positive means raised and negative recessed. `width_m` is full width at half peak height. Outer fields with the same names constrain finished relief or its difference from `reference_object`. Estimate both sets independently, especially on curved carriers.
- Use outward `normal` and transverse `across` at each station. Supplement start, middle and end with narrowest point, turns, compression and pre-taper stations. Avoid requiring a peak after it fades. Each station's `layer` may override width, height, `min_faces`, `min_final_faces` and `max_flank_m`. `max_offset_m` constrains drift. `max_flank_m` limits raw endpoint displacement relative to the preceding mesh and helps protect quiet areas. Adjust span and direction to isolate the intended banks from stronger neighbors.
- `min_faces` counts distinct faces inside the half-height width. Start rounded shapes with 6–10 across the narrow region and refine arc shoulders as needed. Default `profile` is `curved` and requires at least 3 faces and 3 distinct projected slope groups within that width. Layer comparisons subtract previous slopes at the same points and remove bank trend to avoid counting carrier curvature. Finished meshes without references use actual slope. `slope_band_deg` is one quarter of the arctangent of measured height magnitude over full half-height width, clamped to 0.1°–2°. Inspect slope order, shoulders and highlight continuity too. For intentional hard breaks choose `faceted` with justification in `basis` and a minimum of 2 faces. Keep profile type faithful. If shallow features cannot be measured reliably, review physical and viewing scale without deepening them to pass.
- `min_final_faces` sets a separate finished minimum, default 3 for curved and 2 for faceted. Recheck high, production clay and actual GLB for retained features. Use `bake_check` for transferred normals. Ray spacing must resolve the narrowest target and ideally hit each face several times. Increasing `samples` improves measurement resolution only.
- If a relief region genuinely needs only one stage explain the missing stage at plan root, e.g. `"unmeasured":{"shell":{"fine":"Front and side views show a continuous shoulder with paint flecks only."}}`. Omit regions with both stages. Keep surface-only and volume-only regions correctly classified.
- Generate `evidence/layers-secondary.json` before secondary review and `evidence/layers-fine.json` during shape preflight. Only stages with registered features need reports. Read every station, actual mesh and clay image. Remeasure after plan or mesh changes. Retain the original plan and failures and correct the mesh against unchanged targets.

## Refine, carve and repair

Estimate transverse face spacing before the stroke on a high-resolution working copy. If adequate use [variable-profile brushes](profile.md). Otherwise subdivide locally and recut. Refining an already sharp V cannot create rounded shoulders by itself. Add anchors around turns, control banks and taper separately and reserve short strokes for confirmed areas.

`refine_patch.py` grows from the first nearest face through connected similarly oriented faces. Use a local triangle or quad mesh with applied scale, no constraints, rig, shape keys or modifiers. Avoid open and nonmanifold edges and adjacent n-gons. Supply world-space meters, outward normal and a radius covering both banks plus transition. `cuts` counts added points per edge. Test a small patch for budget. Check crossing triangles without shared vertices and separately inspect neighboring folds, other parts, thin walls, UVs, normals and back faces. Isolate dense targets and allow sufficient memory.

When secondary form is weak, hide fine details and revisit sections, carriers, forks and voids. For lost detail check spacing, width and depth before projection, tangents, texel density and mips. Reduce scope or secondary ridge intensity where details crowd out larger form. Check topology, projection direction and thickness for cracks or interference. Rework the responsible layer whenever appearance fails.

After clay approval continue to UVs, baking and PBR. Transfer only confirmed relief to normals. Recompute local AO, roughness and wear from actual contact and curvature. Inspect grain, seams, rotational glints and silhouettes against art and source.

## Reproduce on the local sample

Use PowerShell variables and the fresh `blockout.blend` from [operations](operations.md). Run in a new sample directory. These examples demonstrate sculpting and measurement. Joint projects still require artwork review and 3D comparisons.

```powershell
& $b -b --factory-startup --disable-autoexec "$d/blockout.blend" --python-exit-code 1 -P "$Carve/scripts/run_sculpt.py" -- "$Carve/references/ridge.json" "$d/secondary.blend"
& $b -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$Carve/scripts/measure_layers.py" -- "$Carve/references/detail-plan.json" secondary "$d/blockout.blend" "$d/secondary.blend" "$d/mid-report.json"
& $b -b --factory-startup --disable-autoexec "$d/secondary.blend" --python-exit-code 1 -P "$Carve/scripts/run_sculpt.py" -- "$Carve/references/incision.json" "$d/fine.blend"
& $b -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$Carve/scripts/measure_layers.py" -- "$Carve/references/detail-plan.json" fine "$d/secondary.blend" "$d/fine.blend" "$d/fine-report.json"
& $b -b --factory-startup --disable-autoexec "$d/fine.blend" --python-exit-code 1 -P "$Carve/scripts/check_relief.py" -- "$Carve/references/detail-plan.json" "$d/final-report.json"
```

Optional refinement on a separate sample adds unsmoothed subdivisions. The resulting `dense.blend` still needs carving.

```powershell
'{"object":"Panel","points_m":[[0,-0.018,0.01],[0,0.018,0.01]],"normal":[0,0,1],"radius_m":0.012,"cuts":3,"max_added_vertices":8000}' | Set-Content -Encoding utf8 "$d/patch.json"
& $b -b --factory-startup --disable-autoexec "$d/blockout.blend" --python-exit-code 1 -P "$Carve/scripts/refine_patch.py" -- "$d/patch.json" "$d/dense.blend"
```
