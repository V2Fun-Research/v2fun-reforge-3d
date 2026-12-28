# Regional repairs and retesting

Before modeling, open the artwork and actual GLB. Align camera, perspective and visible anchors. Compare artwork, reference and current version region by region. Prioritize visible artwork. Use the mesh for spatial context and record uncertainty intervals for inferred depth or reflectance.

1. Check silhouette and internal breaks. For highlight bands inspect both edges, plane width, section, adjacent angles and thickness at another view. Distinguish a broad cut, tiny radius, normal smoothing and printed stripe.
2. Compare unlit color, normals, roughness, metallic and AO. Check location and coverage of main tones, transitions, deposits and contrast accents with valid same-material masks and spatial correspondence across UVs. Exclude baked highlights and shadows.
3. Resolve camera mismatch first. For structural faults edit Blender sections and assembly, then refresh UVs, seams and baking. Lock approved shape for material-only changes. Recheck neighbors, distant views and details before and after GLB reimport.

## Evidence

Write `evidence/repairs.json` with actual SHA-256 and measurements. Every `checks` key and issue `region` matches an ID in `evidence/reference-pairs.json`. Record observations for every region. Use `"issues":[]` when clear. Preserve the original trial clay or texture sample as `before` before editing.

```json
{
  "art_sha256": "<reference image>",
  "cloud_sha256": "<input GLB>",
  "checks": {"housing": "Both cuts visible. Trial top too narrow. Side seam matches."},
  "issues": [{
    "id": "upper-slope",
    "region": "housing",
    "kind": "geometry",
    "basis": "Breaks about 6% of face height apart, distinct slope visible from side",
    "cause": "Only a small bevel was modeled",
    "metric": "Projected slope width as percent of face height at matched centerline",
    "target": [5, 7],
    "before": {"view": "evidence/old.png", "value": 1},
    "rounds": [
      {"action": "Model plane between breaks and soften both edges", "view": "evidence/clay.png", "value": 6, "sha256": "<clay>"}
    ],
    "export": {"view": "evidence/reloaded.png", "value": 5.9, "sha256": "<export GLB>"}
  }]
}
```

## Stages

- `plan` freezes references, regional observations, evidence, cause, baseline and inclusive target interval. Specify units, location and method. Separate geometry and material issues and distinct metrics. Derive targets from evidence. Omit `rounds` and `export` until measured.
- `shape` requires a new clay view and value per `geometry` issue. Bind the last pass to `assembly/base.blend`. Resolve structural issues before surfacing.
- `final` adds `export` readback to each geometry issue. For `material` issues record each action, view, value and model hash in `rounds`. Bind the last to `exports/asset.glb` without a separate export record.
- Revisit root causes and append retests. Preserve regressions with `"rejected":"reason"` and never end on a rejected pass. For new issues add genuine baselines and repeat affected stages. Never substitute corrected images for initial observations.

Follow [paired checks](dual-review.md). `check_reference_pairs.py` validates the record under `repairs` and locks each stage. Pass the previous successful report via `--previous` for shape and final. Archive legacy reports without baselines, preserve original evidence and remeasure plan, shape and final offline.

For newly found omissions keep initial captures, regions, observations, targets and baselines intact. Add unique issue IDs. With the same sources archive the plan as `prior-plan.json`, extend it as follows and rerun subsequent checks.

```text
python scripts/check_reference_pairs.py PROJECT --stage plan --previous PROJECT/evidence/prior-plan.json --out PROJECT/evidence/reference-plan.json
```

Without an explicit predecessor, an existing plan at the output path is checked before replacement. Archive it first. Recheck existing clay for material-only omissions without resaving unchanged geometry. For changed artwork or recalibrated existing baselines preserve the revision and reason and start a fresh review.

Run standalone diagnostics from the skill root with Python and Pillow. Replace PROJECT and check each exit before continuing.

```text
python scripts/check_repairs.py PROJECT --stage plan --out PROJECT/evidence/repairs-plan.json
python scripts/check_repairs.py PROJECT --stage shape --previous PROJECT/evidence/repairs-plan.json --out PROJECT/evidence/repairs-shape.json
python scripts/check_repairs.py PROJECT --stage final --previous PROJECT/evidence/repairs-shape.json --out PROJECT/evidence/repairs-final.json
```

Use project-relative PNG/JPEG captures. Each region needs input mesh, clay and final views even without known issues. Reject solid or transparent images. Each round of the same issue needs new pixels. Different issues may share one overview. Checkpoints cover files, duplicates, values and locks. Retain sections, samples or measurement scripts for manual review of user-marked areas.
