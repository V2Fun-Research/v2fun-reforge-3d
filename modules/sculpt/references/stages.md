# Primary form, secondary form and fine detail

Identify the material and compare primary artwork with the actual V2Fun clay. For standalone work without a model infer only visible structure and identify hidden areas. When the paired workflow requires a source mesh, open it. Screenshots and statistics cannot replace it. Lock the main view and a second angle that best exposes errors. Retain cameras, units and framing through delivery. Inspect the images at each stage alongside measurements.

Read [secondary and fine scales](detail-scales.md) before freezing the plan. In v4 the secondary stage measures newly added form and binds the report at review. Shape preflight measures fine increments. Inspect width, depth and projected slopes independently of face count.

## Primary

- Disable color, surface noise, bump and decoration. Inspect thumbnails, silhouette and neutral clay. Trace axes, changes of direction, mass, overlap, thickest points, negative space and support order. Define width, thickness and rotation through root, middle, tip and turning sections. Follow visible artwork first and use clay and material formation for hidden depth.
- On organic or loaded forms look for long straight tangents, uniform extrusions, spherical joints, flat cuts at seams, isolated boxes, constant radii and mechanical symmetry. Check whether the art supports each. Otherwise reset axes, volume and section transitions. Inspect inner compression, outer extension and taper. Avoid hiding errors with smoothing, wobble or noise. Retain functional planes, machined or architectural edges and deliberate hard folds.
- Defer fine grooves, layering lines and micro-wear. At destination size without added detail, the main volumes and hard or soft transitions must read. Return to axes or part boundaries if necessary. Save `assembly/primary.blend`.

## Secondary

- After primary measurements and visual review pass, use a fresh copy for turning planes, broad valleys, loaded ridges, curled edges, branches and steps. Build dominant ridges first. Vary spacing, width, depth, merging and ends by fiber, fracture or fabrication. Pair continuous surfaces with voids. Avoid filling the asset with identical strips. Preserve calm areas.
- Compare axes, silhouette, contact and open areas with primary. Return to primary for major drift or adjust secondary for hierarchy alone. Check independent parts for openings, thickness and fit. Check continuous forms for exposed caps or separated shells. Save `assembly/secondary.blend`. Never manufacture earlier evidence by downsampling the final sculpt.

## Fine

Use [material-specific review](carving.md) at close and thumbnail scales. Retain views under opposite grazing directions and evidence of changed contacts. Redo affected and subsequent stages after failure.

- After secondary passes, add sparse splits, grooves, chips and compression marks supported by the material. Vary spacing. For close-up highlights use normal transfer where appropriate. Leave color and deposits to shading.
- Compare the untextured high mesh with both predecessors. Reduce fine changes that swamp main ridges or shift contact. Follow [handoff](handoff.md) to inspect high, clay and final assets. Correct unsupported choices, missing transitions, contour drift, flat caps and interference even if overall averages pass.

## Run and record

Joint regions with `forms` require both saved preliminary meshes. Measure first, then inspect images and write a separate conclusion for each stage. S is the sculpt module, PROJECT the work directory. Use Python with NumPy and Pillow. Standalone projects keep this order and visual conclusions without fabricating cloud evidence.

```text
python S/scripts/sculpt_phases.py PROJECT --stage primary --blender BLENDER
python S/scripts/sculpt_phases.py PROJECT --stage primary --review primary-notes.json
python S/scripts/sculpt_phases.py PROJECT --stage secondary --blender BLENDER
python S/scripts/sculpt_phases.py PROJECT --stage secondary --review secondary-notes.json
```

Look in `evidence/forms-primary` and `evidence/forms-secondary`. Inspect all `view-*.png` files, artwork and matching geometry before writing review. Set `accepted` true only after conformance. Keep rejection reasons, revise and remeasure. Fill each field with an actual observation.

- Primary records `art` visible constraints, `cloud` supporting or conflicting geometry, `axis`, `mass` for width, thickness and balance, `join`, `rigidity` for cuts and hardness and `protected`.
- Secondary records `art`, `cloud`, `flow` for dominant and subordinate forms, `taper`, `negative_space`, `join` and `protected`.
- In `sculpt-forms.json` provide `primary_limits`, `secondary_limits` and `limits` per structural view for primary, secondary and final. Each requires at least one of `depth_p90`, `new_steps` or `lost_steps`. Optionally include `iou` and `width_error`. Calibrate to allowed design differences, registration and sampling precision. For older projects omitted early fields inherit `limits`. Empty tables are invalid. Inspect effective bounds in report `criteria`. For early naming differences set `primary_objects` and `secondary_objects` per material group and configure `primary_single_shell` and `secondary_single_shell` as applicable. Final uses `objects` and `single_shell`.
- Records bind to inputs, geometry, cameras, measurements and preceding files. Primary changes invalidate downstream approvals. The checker detects order, omissions, changed inputs and repeated projections. It cannot judge aesthetics or establish the actual time of artistic work.
