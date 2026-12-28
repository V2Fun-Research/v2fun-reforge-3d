# Calibrating materials to artwork

## Establish the design

Identify what each reference controls. If a previous version, close-up or marked area matters, follow [regional transfer](detail-transfer.md). The design and surface finish may come from different sources.

1. Record the shape and surface references, camera, viewing distance and style. For each region log image location, slot or faces, material candidates, color and gloss evidence, texture scale, patterns to keep or reconstruct, mask and uncertainties. Favor the least disruptive matching substrate.
2. Match camera and exposure. Also view unlit BaseColor. Sample several midtones per region, excluding outlines, hot spots, colored reflections, contact shadows and transparent backgrounds. Preserve intentional painted shading. Recheck sampled colors in a render.
3. Compare relative temperature, value and saturation across parts. Count texture repeats across a known component width. Align patterns with structure, fabric cuts or machining. Temporarily mute detail for calibration, then restore supported grain, tooling and contact marks by region. Record source, direction, scale and strength. Check what reads first at normal distance and what appears only up close. Restore tonal hierarchy, coverage and quiet areas. Compare highlight width and falloff under matched light sizes. Infer metalness from the visible finish, coating breaks and coverage. Follow [surface response](surface-response.md) for abrasion, polish, exposure and dust. Shade films and clearcoat separately.
4. Register text, stripes, embroidery, seams, wear and exposed substrate to landmarks. After UV projection inspect joins, mirroring and occlusion. Keep unsupported rear areas intact. Control color, gloss and height separately. A printed mark need not affect relief.
5. Inspect the plain substrate, then enable decoration and wear in order. Compare artwork, input and result for color area, density, logo placement, seams and glare. Repeat under side light and at distance. Restore missing visible details or list the gaps.

## Offline editor

In the [material library](../assets/Material-Library.html), import the GLB and artwork. Choose a substrate per slot. Pick a midtone in the left image, adjust the corrected base-color swatch, then tune texture amount, repeat, angle, roughness, gloss mix and relief. Treat the sampled color as a starting point. Disable unsupported additions and inspect existing details. Use the source project or offline workflow for cross-version transfer, scratch paths and normal blending.

- Apply changes to the active slot before switching. Each composition starts from the imported file.
- For existing maps supply a UV mask. White edits and black protects. Use whole-slot mode only for a verified uniform surface. Local weathering needs a mask. Check shared users and isolate one-off edits in the authoring tool.
- Use a registered transparent UV PNG for detail. Alpha and mask determine coverage. Draw independently, project from calibrated artwork or reuse existing sources. Keep separate layers, precise registration and non-color work in the source project for baking.
- Compare against the original and export a copy. Sample data, artwork and unapplied settings stay outside the GLB.

## Scripted workflow

Run from the materials module with Node.js 18+, Python 3.10+ and Pillow. Reference paths are relative to the plan. Save the input, plan and source layers separately. Replace example values for this asset.

```json
{
  "reference": "concept.png",
  "edits": [
    {
      "slot": 0,
      "id": "paint",
      "evidence": "Warm glossy red shell. Fine orange peel appears in side light. Keep the label left and a pale printed stripe right.",
      "sample": [0.42, 0.31],
      "target": "#b54131",
      "tint": 0.52,
      "texture": 0.09,
      "repeat": 2,
      "rotation": 30,
      "finish": 0.38,
      "rough": 0.31,
      "normal": 0.08,
      "mask": "panel-mask.png",
      "detail": "panel-print.png",
      "detailOpacity": 0.9
    }
  ]
}
```

```sh
node scripts/library.cjs match input.glb report.json
node scripts/artwork.cjs input.glb art.json adjusted.glb python
python scripts/audit_gltf.py adjusted.glb --strict
```

- Use zero-based slots from `report.json` and stable catalog IDs. Replace the final `python` with a Pillow-enabled executable if needed. Write a new output file.
- Record evidence. `sample` uses normalized coordinates from top left and takes channel medians over 5×5 pixels. Optional `target` is corrected sRGB. `tint` (0–1) mixes in linear space while retaining relative shading.
- `texture` controls library value and roughness variation (default 0.18). Set `0 < repeat ≤ 32`, `rotation` to 0–360° and `normal` to 0–2. `finish` blends toward `rough`, both 0–1. Metalness stays unchanged unless `metal` is specified for the same mix.
- `mask` uses red times alpha. `detail` is an optional UV overlay with `detailOpacity` 0–1. A uniform untextured surface can omit the mask. Existing maps require `wholeSurface: true` to omit it. Shared slot edits also require `sharedOK: true`.
- Use a self-contained GLB with triangles, normals, repeatable UV0 and ordinary opaque materials. Output uses 8-bit PNG at maximum input dimensions, bounded to 512–4096. Raise the minimum with `size`. Use the authoring tool for unusual mapping or sampling, protected slots, complex shaders, significant vertex color, multi-tile UVs or higher precision.
- Prepare registered UV layers yourself. The tool cannot infer 3D locations, draw masks or reconstruct hidden areas. Flag uncertainty before applying a doubtful projection. Reopen and visually compare the output.
