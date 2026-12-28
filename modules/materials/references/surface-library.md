# From artwork regions to adjustable material layers

Read [pigment and grain normals](pigment-normal.md). A reviewer who has seen the art identifies parts and marks regions. Search ranks candidates within those annotations. A single rendering cannot uniquely identify all materials. Material-only work needs no paid modeling request.

## Identify the surface

Record part, outer medium, fabrication, condition and visible area. Compare lit and shaded sides of the same surface. Exclude reflections, contact shadows, defocus and background. Sample a broad plane, edge and sheltered patch for temperature, brightness, saturation, direction and scale. Handle translucent, reflective, printed and mixed atlases separately. Prioritize visible art and use inspected source geometry or unlit color for missing evidence. Label inferences.

1. Search 500 starting points in the [material library](../assets/Material-Library.html) by medium and process. Preserve markings, palette regions and normals. Reject wrong-process color matches.
2. Select fibers, structure, manufacturing, wear or deposits in the [surface library](../assets/Surface-Library.html). Its 512 adjustable procedural masks run offline. White means coverage. Export PNG for placement and JSON for reproduction. Check tile edges and phase. Previews show masks only.
3. Build broad color and dye variation, directional grain, usage and sparse accents in order. Check part separation at thumbnail size before local color and fine wear. Record evidence, placement, coverage and affected channels per layer. Match production across similar parts, customizing orientation, temperature, usage and seed. Share coordinates across technical seams. A new seed cannot repair misplaced grain.
4. Calibrate midtones after color conversion. Separate discoloration, deposits, exposure, transferred pigment and shadows. Keep long grain off end grain and avoid stretched brushing at UV bends. Register patterns to receivers. Project across charts and prevent tiling of unique stains.

## Reusable workflow

Install Pillow and NumPy for Python and Node for mask generation. Paths resolve relative to the plan. `$T` points to this module's scripts. The example uses separate color and aligned linear RGB ORM, plus a matching binary protection mask. Keep catalog group strings exactly as stored. The example encodes the wood group using JSON Unicode escapes.

```json
{
 "art":"original.png","source":"Textures","seed":971,
 "realism":0.76,"style_evidence":"Distinct wood grain with slight hand polish at the edges.",
 "regions":{"Handle":{
  "surface":"White oak cut along the grain","family":["\u6728\u6750"],
  "evidence":"Two diffuse midtone samples show longitudinal fibers and a polished band near the center.",
  "boxes":[[48,64,140,96],[168,64,249,96]],
  "choice":"oak","confidence":0.83,"color":"Handle_BaseColor.png","orm":"Handle_ORM.png",
  "protect":"label.png","span_mm":[370,84],"period_mm":142,
  "unique_uv":true,"single_chart":true,
  "base_rotation":90,"base_variation":[0.042,0.018],"seed":19,
  "palette":[{"zone":[[0.4,0.5,0.28,0.24,0,0.85]],"stops":[0.1,0.035,-0.08],"cause":"Warmer timber near the grip"}],
  "layers":[{"id":"wood","params":{"scale":1.2,"angle":0,"stretch":1.45,"seed":611},
    "cause":"Continuous long grain","stops":[-0.12,-0.14,-0.15],"rough":0.016},
    {"id":"rub","zone":[[0.54,0.52,0.27,0.22,0,1]],"params":{"angle":4,"seed":762},
    "cause":"Repeated handling has polished the surface","rough":-0.09,"opacity":0.65}]
 }}
}
```

```powershell
python -B "$T/fit_surface.py" plan.json Review
node "$T/surface_masks.cjs" list
node "$T/surface_masks.cjs" saved-recipe.json Preview
python -B "$T/fit_surface.py" plan.json Color --apply
```

- First inspect read-only `matches.json`. `boxes` are top-left pixel rectangles with exclusive lower-right corners. Search filters by `family` and scores `surface`, `evidence`, tags and English or Chinese aliases. Color breaks ties. Review direction and detail statistics manually. Suggestions may be empty. Set `choice` and `confidence` after review. Selected regions need confidence ≥0.5. Uncertain or non-top-five choices also require `override_reason`. Unselected regions are skipped. Use fresh output directories and `--node` when needed.
- Key `regions` by actual material name. Use UV0 sRGB RGB/RGBA and matching 8-bit linear RGB ORM. Output PNG stems follow input names and must be unique. Split mixed atlases by chart before merging sequentially on a copy. White `protect` pixels and transparent pixels are preserved. `zone` accepts a matching grayscale image or soft ellipses `[u,v,radiusU,radiusV,angle,weight]`. UV origin is bottom left, image origin top left. Material and layer zones multiply. Prints and stripes require a zone. Verify unique receivers and placement before setting `unique_uv=true`. See event restrictions below.
- `span_mm` sets atlas width and height and `period_mm` the stock tile scale. Calibrate frequency by texel density. `base_variation` controls brightness stops and roughness residuals. `base_rotation` rotates library color, roughness and corresponding tangent normal clockwise by 0, 90, 180 or 270 degrees while preserving source orientation. For other angles pre-register or zero both variations and `base_normal_gain`.
- Optional `tint_srgb` anchors RGB at 0–255. Apply per-channel linear exposure stops through `palette` with a `cause` for each zone. In `layers` choose either `stops` or 0–255 sRGB `pigment`. `rough` is signed. `opacity` and `intensity` control coverage. Preserve the original plan, sources and `resolved-plan.json` with derived `params.seed`. Replay from the original plan directory. Keep saved seeds through reordering, deletion or renaming, especially for repeated causes.
- Mask parameters include `seed`, `scale`, `stretch`, `angle`, `density`, `softness`, `gain`, `offsetX` and `offsetY`. Export `id`, `params` and `width` with optional `height` and `name`. Batch arrays are supported. Single-layer generation is limited to 2048 on the long side. Sample fine 4K fibers at native resolution or add normal detail. See `assets/surface-index.json`, 40 classic patterns in `assets/surface-masks.js` and the remaining `assets/studio-*.js`. After catalog edits run `node scripts/build_catalog.cjs` and `node scripts/build_surfaces.cjs`. Generate only needed maps. Run `node scripts/build_swatches.cjs <new-output-directory> [id ...]` in fresh project output, never in the installed skill.
- Inspect `coverage`, clipping and recipes in `basecolor.json` and unlit comparisons. Bind new base color, ORM and tangent normals together. Preserve AO, alpha and originals. Change metallic only for explicit changes in outer medium. Use [surface response](surface-response.md) for dust, rust, lost paint or wet films, calibrating metallic and normals before baking. Avoid double application.

For standalone roughness read current linear ORM G with `Image.open('Color/Handle_ORM.png').getchannel('G').save('Handle_Roughness.png')`. After assembly use `AssemblyORM.png` with its UV1 coordinates.

## Register wear and deposits

Verify polish, loss, oxidation or dust against references and structure before painting in 3D. A coating crossing a bevel shares physical scale, coordinates and response with both planes. Vary effects by distance to actual edges, exposure, contact and shelter. Preserve untouched stretches and localized marks beyond edges. UV outlines, slot selection and bevel faces cannot establish wear.

For cross-face, multi-island, bevel or reproducible physical placement bake to final unique UV0. For mirrored, tiled or shared surfaces allocate unique receiving space and register again. Use the same pixel grid for color, ORM and normals.

```json
{
  "unique_uv": true,
  "layers": [
    {
      "id": "fx-rust-2",
      "cause": "Brown oxide at the edge of a coating breach",
      "physical": {
        "source": "geometry",
        "evidence": "Baked from exposed steel and retention in recesses. The same patch was traced across both faces.",
        "mask": "Masks/oxidation.png",
        "normal": "Masks/oxidation_detail.png",
        "normal_gain": 0.65,
        "metal_target": 0.02,
        "medium": "Oxide covers exposed steel"
      },
      "pigment": [113, 68, 38],
      "rough": 0.17,
      "opacity": 0.8
    }
  ]
}
```

- `source` accepts `geometry`, `projection` or `paint` for geometry bake, registered projection or located painting. Document selection, coordinates, hierarchy and cross-seam evidence in `evidence`. File contents alone cannot verify provenance.
- `mask` is a plan-relative L8 PNG. Black preserves and white covers. Multiply native mask values by region, protection permission, opacity and intensity, clipping to 0–1. Avoid duplicate region masking. Here `id` classifies the event and bypasses 2D generation and resampling. Omit layer-level `zone`, `params`, `finish` and blood settings. Use the dedicated workflow for blood.
- Optional `normal` is an independent, matching RGB8 PNG in the final mesh's UV0 +Y tangent basis. Scale by weight and `normal_gain` and add using RNM. Otherwise preserve existing normals. Regions with `physical` disable library 2D color, roughness and normal residuals by default. Explicit other layers remain active. Check direction, density and seams.
- Supply `metal_target` and `medium` evidence only for real coverage or substrate changes. Keep source ORM, final masks under `coverage` and `basecolor.json`. `check_response.py` replays recorded 8-bit weights in order to compare metallic pixel by pixel. Preserve metallic across UV1 assembly. Check roughness under grazing light. Include sampling margins in masks and normals.
- Legacy local events require a verified single, unique, continuous chart. Set `unique_uv` and `single_chart` true with a nonconstant zone. Restrictions cover lost paint, oxidation, polish, friction, stains, compression and events such as fx-wear, fx-rust, fx-flake and fx-chip. Keep generic wood, weave, process marks and uniform micro-scratches in stock. Register dominant scratches physically or use the restricted local route.
- Repack a set of islands at fixed density and filtering. Reproject every channel, including normals into the new tangent basis. Compare identical physical samples. If marks follow the atlas, fix registration and masks. Inspect grazing light, close-ups, distant seams and substrate exposure using the [physical edge audit](audit-surface-uv.md).
