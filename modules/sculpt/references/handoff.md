# Handoff from paired references to sculpting and materials

V is the main skill root, S is V/modules/sculpt, M is V/modules/materials and PROJECT is the working project. Point all commands at the same copy.

1. New handoffs set `sculpt_review` to 4 in `evidence/inputs.json`. Keep existing versions and locked plans when the same source files are already registered. Before modeling add the following fields to every region in `evidence/reference-pairs.json`. Lock source files, material groups, cameras, retained forms and details for baking. Give a specific reason and empty arrays for regions without sculpting. See [material decisions](material-first.md), [volume measurements](volume.md) and [operations](operations.md).

```json
{
  "sculpt": {
    "mode": "relief",
    "basis": "Cite art and source observations. Identify retained ridges, endings and areas requiring no cut.",
    "forms": [
      "shoulder_front",
      "shoulder"
    ],
    "retain": [
      "main_ridge"
    ],
    "bake": [
      "micro_cut"
    ]
  }
}
```

2. `forms` contains view IDs from [the form plan](form-example.json) stored at `evidence/sculpt-forms.json`. Use these classifications.

   - `surface` means no structural change. Leave all three arrays empty and explain in `basis`.
   - `volume` requires structural views and no sections. Use artwork anchors and measure opening width, depth, boundaries, layer gaps and occlusion for silhouette chips, holes, branching spaces and undercuts.
   - `relief` requires structural views and at least one `retain` or `bake` section. Use it for raised or carved features with two banks that support continuous normal sampling. For mixed regions register only measurable features. Never invent a groove for measurement.
   - For volume and relief provide an artwork angle and a different end, side or oblique view of the same group with direction cosine below 0.94. Section objects must belong to the observed group. Both section arrays reference unique IDs in the [layered plan](detail-plan.json) at `evidence/sculpt-plan.json`. Keep retained forms in production geometry and transfer baked sculpting to normals. Never reuse an ID across both. Omit the section file if no sections exist and the views file if no views exist. Current sculpt targets require overall views.
   - Check resolved settings at every station before locking. `centers_m` needs at least three distinct sections. `normal` and `across` must be nonzero and nonparallel. `span_m` and `reach_m` must be positive. Use an odd sample count from 17 through 8193. Supply an ascending same-sign `height_m` interval, negative for valleys and positive for ridges. Fit `width_m` to geometry and precision and keep `max_offset_m` below half span. Use station objects with `center_m` for local overrides. Replace all sample names and IDs with actual project values.
   - For v4 follow [secondary and fine scales](detail-scales.md). Add `layer` per section following the [example](detail-plan.json). Explain missing stages under root `unmeasured` by region ID and stage. Read `layers-secondary.json` before secondary review and `layers-fine.json` for high review. Reports exist only for registered stages. Keep v3 structured judgments and sections, and existing v1/v2 formats.
3. Decide part boundaries from artwork and source, finish the parent plan and save a separate blockout. Follow [stage review](stages.md) in order, primary, secondary, material-driven carving and physical mesh checks. Produce `assembly/high.blend` and `assembly/base.blend`. Native operations, project scripts and bundled brushes are supported. Keep retained object names and world positions identical across high, clay and final GLB. Exclude baselines and duplicate high meshes from delivery. Bake-only surfaces can use `reference_object`.
4. Before filling `sculpt_check` run shape preflight. Produce separate clay views and volume comparisons, read measurements and inspect images. Record differences, hard and soft transitions, endings, loads and protected areas. For current volume and relief use [structured review](carving.md). Retain legacy strings where required. The parent `build --only finish` remeasures before shading. Preserve signed clay unchanged.
5. After low mesh, UVs, normal transfer and PBR compare exported views. For baked regions fill `bake_check` with normals off/on, seams, silhouette and grazing observations. `finalize.py` reads `exports/asset.glb` and remeasures retained sections and broad form. Inspect `evidence/forms-high`, `forms-base`, `forms-final` and `sculpt-high.json`, `sculpt-base.json`, `sculpt-final.json`. Rerun affected stages after resaving scenes or replacing GLB. On failure inspect projection, camera and volume, then correct and repeat.
6. Older projects without sculpt declaration or plan remain readable. To upgrade use a fresh directory, reuse the same source model, prepare new material and view plans and remeasure starting at plan. Do not copy old `evidence/inputs.json` or locked `reference-pairs.json`. Keep prior evidence for comparison.

```text
python V/scripts/sculpt_gate.py PROJECT --stage shape --blender BLENDER
python V/scripts/sculpt_gate.py PROJECT --stage final --blender BLENDER
```

## Render and interpret

Shape and final compute measurements. Run clay rendering and depth comparison separately. Replace S, PROJECT and BLENDER with actual paths. Define objects, center, camera and framing in `view.json`. Replace `shoulder_front,shoulder` with locked view IDs. Use only stages with corresponding data.

```text
BLENDER -b --factory-startup --disable-autoexec PROJECT/assembly/high.blend --python-exit-code 1 -P S/scripts/clay_review.py -- PROJECT/evidence/view.json PROJECT/evidence/clay-high
python S/scripts/plot_forms.py PROJECT/evidence/sculpt-forms.json PROJECT/evidence/forms-shape.png shoulder_front,shoulder PROJECT/evidence/forms-high PROJECT/evidence/forms-base
```

See [operations](operations.md) for clay framing. Inspect front, left, right and oblique views. Compare measured values and `criteria` in `forms.json`. Read section profiles in each `sculpt-*.json` in plan order for width, height, displacement and failures. Render again when the model changes. Record visual review separately from sampling results.
