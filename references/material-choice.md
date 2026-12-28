# Choose and trace materials

After clay silhouettes, layering and assembly pass, write `evidence/material-choice.json` before submitting `shape`. Match `regions` keys exactly once to every `evidence/reference-pairs.json` ID. Select by actual receiving surface. Describe underlying layers and protection within a region, splitting independently sourced surfaces.

Plan [close-up density](closeups.md) first. Check `catalog.js` against `licenses.csv` and run `cc0_library.py verify` after packaging. Substitute verified alternatives or procedural recipes for missing or unlicensed sources.

## Compare candidates

Examine clean artwork and lighting. Distinguish the artwork, imported model and unlit base. For each region record the selected treatment and why an alternative was rejected. Try existing recipes first. Compare direction, density, reflection and clean areas close up and at normal distance. Fully procedural work is valid. Verify [image sources](../modules/materials/references/licensed-materials.md) and compare with identical geometry, light, scale and weight. Judge visible fit independently of library size.

```json
{
  "regions": {
    "shell": {
      "kind": "procedural",
      "choice": "painted_shell",
      "feature": "Fine grey paint with short corner scuffs",
      "alternative": "All-over rust would obscure clean paint",
      "reason": "Anchor scuffs to raised edges and stress directions",
      "period_mm": 90,
      "direction": "Horizontal along the long axis",
      "protect": "Protect clean paint in the center",
      "median_srgb": [115, 112, 107]
    },
    "cloth": {
      "kind": "cc0",
      "choice": "Fabric023",
      "feature": "Dense diagonal sheen on dark grey cloth",
      "alternative": "Large plain weave looks too coarse at viewing distance",
      "reason": "Use luminance variation and fine normals with panel orientation",
      "period_mm": 120,
      "direction": "32 degrees clockwise from the fabric axis",
      "protect": "Preserve trim and embroidery",
      "median_srgb": [65, 59, 53]
    }
  }
}
```

`median_srgb` contains target intrinsic clean-region medians, three 0–255 values. Explain lighting corrections in `calibration.tone_basis` and measure the exported base separately. `period_mm` is tile width or coverage width for nonperiodic recipes. State isotropy or direction and justify estimated scale. Name custom procedures explicitly. For images use registered PBR IDs with verified channel hashes. Single-channel effects cannot form the substrate. Keep the same decision through shape and final. For real changes update the region and affected locks before retesting. Keep bake logs separate.

## Confirm actual use

Procedural-only work needs no image receipts. For CC0, `evidence/cc0-usage.json` must match the actual selected IDs exactly. The module records them automatically, or use `python -B modules/materials/scripts/cc0_library.py record "$R" Fabric023` for manual work. Candidate registration alone is insufficient.

1. For `fit_surface.py --apply` save results under project `Color` by original region ID. The checker reads `Color/basecolor.json` and verifies ID, period and channel strengths. At least one enabled and changed channel must match an active embedded GLB texture byte for byte.
2. For direct binding, custom `finish.py` or repackaging, add `evidence/material-applied.json`. Replace hashes and coordinates in this baked example.

```json
{
  "regions": {
    "cloth": {
      "id": "Fabric023",
      "period_mm": 120,
      "mode": "baked",
      "slot": 2,
      "channel": "Color",
      "embedded_sha256": "SHA-256 of embedded image bytes",
      "without_layer": "evidence/cloth-off.png",
      "without_sha256": "SHA-256 of exported layer-off image",
      "box": [150, 320, 250, 410]
    }
  }
}
```

`slot` indexes the zero-based material array in `exports/asset.glb` and must be used by a current scene mesh. Channels are `Color`, `Roughness` or `NormalGL`. For unchanged source bytes use `mode: direct` and omit layer-off path, hash and box. Otherwise use `baked` and export the same atlas at identical dimensions with only that layer disabled. Record left, top, right and bottom with exclusive right and bottom. For ORM compare only green roughness. Manual evidence takes priority, while automatic records must still agree on ID and scale.

From the skill root set `$R` to the project and list active bindings and embedded hashes.

```powershell
python -B -c "import sys,hashlib,pathlib; sys.path.insert(0,'scripts'); from material_choice import bound_images; print(*[(i,k,hashlib.sha256(b).hexdigest()) for i,k,b in bound_images(pathlib.Path(sys.argv[1])/'exports/asset.glb')],sep='\n')" "$R"
```

These checks find mismatches, missing bindings and unchanged control patches. Blended pixels cannot establish provenance alone, and measured changes may include other layers. Review the receiving face, direction, scale, gloss and protection at the artwork view and under a second light. Document limits in `evidence/materials.md`.

## Additional layers and samples

Keep `procedural` or `cc0` as the primary substrate. List extra library materials and effects under `overlays` with `choice`, `feature`, `period_mm`, `direction`, `protect` and `reason`. Number layers from 1, e.g. `fold#1` under `material-applied.json` regions. Record each in CC0 usage, preserve an independent disabled control and verify affected exported channels. Ground marks in reference locations and blank areas. Keep procedural additions in the surface plan without library IDs.

When borrowing frequency bands, tone variation, normal slope or roughness distributions use [supplementary recipes](relief-review.md). Log actual slots, parts, millimeters, patch hits, observations and protected areas. The final CC0 set must equal the union of base, direct overlays and verified parameter sources.
