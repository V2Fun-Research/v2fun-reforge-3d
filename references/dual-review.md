# Paired references and clay approval

Use [structural measurements](structure.md) to freeze camera, regions and local tests together. Check each joint in a motion chain. Generated images require confirmation against the artwork or actual mesh before informing structure, color or occluded surfaces.

Apply [source rules](run.md). For `provenance=codex-import`, cloud fields refer to the imported model. For `reference_kind=model-preview`, label the first panel and observations as model reference views. Use a fixed view, actual unlit channels and another angle or section for geometry.

For every new, reused or revised asset, open the sources together. Inventory user concerns, adjacent supports, repeated parts and silhouette. Prioritize visible artwork details including clean areas. Use the GLB for volume, overlap, continuity and surface distribution at other angles. Label uncertain inferences with confidence. Retain verified boundaries using [joint calibration](fusion.md).

## Before modeling

1. Freeze the artwork crop, view and scale. Align the imported model and capture matching, side and rear views. Review clay, unlit color and available channels. Exclude moving reflections and shadows from color samples. Record missing channels, fused geometry, distortion and baked light. Trace each montage view to its GLB.
2. Compare count, cross-section, thickness, aspect, orientation, bends, openings, layers and negative space. Check two independent dimensions per section, support area and clearance. Preserve features shared by both sources. Record conflicts and why visible artwork takes priority. In ambiguous zones choose the simplest construction supported by multiple views and manufacturing constraints.
3. Locate each mark by face, edge, neighbor, direction, length and transition width or coverage. Record color zones, roughness cues, material, grain scale, coating damage and untouched areas. Reject mesh faults, UV stretch and false highlights. Give the modeler both sources and a list of retained, corrected, rejected and uncertain features.

## Before surfacing

Compare matched clay renders with the sources using [landmarks](landmarks.md) and [assembly checks](../modules/materials/references/joint-visibility.md). Inspect profiles, bevels and contact from side and grazing angles. Correct visible faults even when numeric tests pass. Save the corrected clay and regional findings. Begin UVs, baking and painting only after all priority regions pass.

Transfer anchors to confirmed receiving faces. Use artwork for broad color and blank areas and the mesh for continuity. Handle compression, buildup, exposure and normals per material. Reject sampling across occlusion layers. Reproject and rebake after geometry changes. Reimport the final GLB, compare all three views at locked framing and inspect base color, metallic, roughness, AO, normals and lit results per region. Record changes and remaining inferences individually.

## Executable checks

Use Python 3.10+, NumPy and Pillow. Add [calibration](calibration.md) and [repairs](repair-loop.md) to the base example below. Write `evidence/reference-pairs.json`. Hash actual bytes of `original/art.jpg` or `original/art.png`, `source-models/mesh.glb` and `exports/asset.glb`. Cross-check `evidence/inputs.json` when present. View paths are project-relative. A labeled montage can cover multiple regions of one stage. Use EXIF-corrected pixels measured from top left, excluding the bottom and right bounds.

```json
{
  "shape_sha256":"SHA-256 of approved assembly/base.blend at shape stage",
  "art_sha256":"reference image digest",
  "cloud_sha256":"input model digest",
  "regions":[{
    "id":"bracket_lip","art_box":[25,40,130,170],
    "art":"Continuous lip around opening, clean central face",
    "cloud_view":"evidence/cloud.png",
    "cloud":"Side shows return thickness, end fused to housing",
    "shape":"Keep flat section and restore visible clearance",
    "texture":"Retain short shoulder scuff and remove baked highlight",
    "anchor":"Outer third of upper lip toward opening, protect center",
    "shape_view":"evidence/clay.png",
    "shape_check":"End separated and aspect checked from side",
    "approved":true,"final_view":"evidence/export.png",
    "final_check":"Scuff crosses bevel, no bleed, roughness visible under moving light"
  }],
  "asset_sha256":"final export digest"
}
```

Run from the skill root with `$project` set. Stop on errors.

- Plan through `anchor`, then give the checked plan and both sources to the modeler.
- After clay review add `shape_view`, `shape_check`, boolean `approved` and the actual `shape_sha256`.
- After export readback add `final_view`, `final_check` and top-level `asset_sha256`.

```powershell
python scripts/check_reference_pairs.py $project --stage plan --out "$project/evidence/reference-plan.json"
python scripts/check_reference_pairs.py $project --stage shape --previous "$project/evidence/reference-plan.json" --out "$project/evidence/reference-shape.json"
python scripts/check_reference_pairs.py $project --stage final --previous "$project/evidence/reference-shape.json" --out "$project/evidence/reference-result.json"
```

For changed inputs, decisions or views, return to the earliest affected stage. Archive old reports before recovering existing work. Repeat plan, shape and final in order, retaining original evidence. When a paired review is required, report a missing input mesh rather than substituting artwork or final output. Checks validate files, crops, dependencies, duplicates, records and approvals. Inspect actual views for provenance and visual fidelity.

`flow.py build` defaults to rebuild only. `build --only rebuild` checks the plan then runs the modeling script. Independently render and approve clay, hashing `assembly/base.blend`. `build --only finish` verifies plan and shape before surfacing. Measure existing files directly without cloud resubmission. Execute the passes separately if rebuilding saves new bytes. Bake on a copy and retain the approved source. Repeat final checks and update the asset hash after any GLB change, including tangent repair. `finalize.py` checks against previous reports.
