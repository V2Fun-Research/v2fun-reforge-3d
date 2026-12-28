# Reading references and building unlit color

## Identify the evidence

Classify each input as artwork, lit render, unlit BaseColor, channel display, UV tile, clay render or another source. Indicate whether the author labeled channels. Prioritize artwork for visible design, color relationships, mark extent and style. Other angles of the same object and reference meshes can explain thickness, occlusion, folds, joints and hidden sides. Borrow methods only from unrelated objects. Avoid transferring wear, stains, colors, proportions, decals or density.

1. View at quarter scale for main colors and broad temperature shifts. At usual distance compare color differences within a material, both sides of seams and grouped changes. Inspect dents, fibers, broken edges and specks up close. Record areas of maximum change and quiet areas.
2. Within each material choose a clean region, a process or stress area, both sides of a boundary and a unique mark. Record direction, size, hue, value, saturation, edge softness, coverage and substrate visibility. Distinguish underlying material from subsequent coverage. Preserve broad hue variation in skin and dyes.
3. Align channels on the same surface. Verify orientation, flips, islands, atlas layout, mip and dilation. Avoid backgrounds, empty UVs, padding, highlights and neighboring islands. Describe unlabeled grayscale maps spatially and flag possible interpretations as inference. Do not derive AO by subtracting lit and unlit images or bind world/view normal displays as tangent maps.
4. Compare the shape and width of each mark per channel. Share position and evidence for coverage. Color depends on medium and absorption, normals on relief, roughness on scattering, metalness on the outermost material and AO on surrounding geometry. Avoid direct grayscale copying or automatic inversion. Preserve valid existing channels when the response is uncertain.
5. Compare equivalent semantic locations on the design and V2Fun model. Prefer clearly visible markings, counts, exposure and colors in the design. Correct lighting contamination using neighboring regions while preserving color order. Keep baked shadows out of BaseColor. A single image cannot uniquely determine physical parameters.

## Plan the layers

| Layer | Placement | Acceptance |
| --- | --- | --- |
| Substrate and process | Anchor to matching midtones. Separate boundaries, batches, inside/outside and coatings. Set axes at physical scale. | Main materials remain identifiable unlit and borders survive without reflections. |
| Broad color | Gradual variation from fibers, growth, dye, handling, sun or anatomy | Color masses read at reduced size without artificial directional lighting. |
| Local groups | Seam fading, bends, compaction, polish, mottling, trim and contact transfer | Broken, prioritized groups follow real shape. Both surfaces respond separately. |
| Unique events | Rubs, labels, overlays and exposure with core, broken edges, sparse debris and uncovered areas | Keep them independent of tiled repetition. Disable unsupported marks. |
| Microstructure | Yarn, brushing, pores and fiber breaks with local directional changes | Visible close up and integrated into overall color at distance, subordinate to main marks. |

- Wood fibers usually bend along the long axis. Separate end and side grain. Fading can cross grain. Polished wood remains dielectric. Metal can show directional tooling and nearly isotropic pits simultaneously. Differentiate blades, flats, holes and overlaps. Bare metal BaseColor also describes conductor reflection tint.
- Distinguish warp, weft and panels. Follow deformation and use evidence for lightened fuzz or compressed areas. Treat skin by body region, facial zone, mouth and knuckles. Respect brush direction, paint thickness and substrate visibility. Give skin, hair and clothing individual gloss.
- Layer blood, mud, oxide, dust and oil only by explicit request or clear artwork evidence. Determine absorption or coverage before drawing cores, borders and scattered marks. Evaluate wetness, drying, penetration, wiping and exposure separately. Add height only for physical relief and adjust metalness only for actual medium changes. Follow [surface response](surface-response.md) and avoid double application.
- Contact only suggests placement. Preserve clean color in seams with occlusion alone. Require accumulated dye, residual paint, liner changes, oil or wear for color changes. Evaluate internal lips, open edges, shelter and floating projections separately.

## Study reference patches

Use Python 3.10+, Pillow and NumPy. In the PowerShell examples, set `$M` to the materials module directory and `$R` to the asset workspace. Mark semantically corresponding regions manually. Pixel boxes start at top left and exclude the lower-right boundary. Include `registered` pairs only for verified pixel alignment. Example format follows.

```json
{"sources":{"sheet":"sheet.png"},"regions":[{"name":"face","note":"Horizontal fibers on the same plane","boxes":{"color":["sheet",30,40,170,95],"rough":["sheet",310,40,450,95]},"registered":[["color","rough"]]}]}
```

```powershell
python -B "$M/scripts/study_maps.py" regions.json readings.json
python -B "$M/scripts/study_viewer.py" regions.json study.html
```

Results include grayscale percentiles, per-channel medians, red-blue difference, approximate frequency bands and gradient direction. Greater variation across than along grain suggests orientation. Contours and compression affect gradients. Correlations describe sampled areas only. Treat readings as diagnostic evidence rather than shader inputs or universal thresholds. The study page embeds private references by region. Keep it inside the project.

## Produce the color map

Use de-lit sRGB PNG or JPEG with known physical scale. Put originals in the input directory under recipe `file` names. Match material keys to glTF names. Write separate PNG files preserving source and alpha. Isolate supported atlas regions by island and semantics. Use unique UVs or registered projection for events crossing faces. This example demonstrates directional abrasion.

```json
{
  "materials": {
    "Surface": {
      "file": "Surface_BaseColor.png",
      "evidence": "Longitudinal color bands with locally lightened fibers in the artwork",
      "radii": [2,32], "seed": 12, "periodic": false,
      "gains": [1.12,1.06,1],
      "layers": [
        {"cause":"Abrasion along the grain","mask":[[0.42,0.65,0.25,0.06,0,1]],"cells":[6,110],"amount":[0.15,0.17,0.19],"grain":0.2,"save_mask":"abrasion.png"}
      ]
    }
  }
}
```

```powershell
python -B "$M/scripts/basecolor_layers.py" "$R/colour-plan.json" "$R/Textures" "$R/Color"
```

- `radii` gives two low-pass radii in pixels. `gains` controls broad, intermediate and fine luminance residuals respectively. Use 1 to preserve. Flat maps lacking color structure require explicit color layers. Remove baked lighting before adjusting bands.
- `mask` accepts an equal-size grayscale file or soft regions `[centerU, centerV, radiusU, radiusV, angle, strength]` with V upward. `exclude` removes local areas. Material-level `protect` uses white for protection. Files resolve relative to the recipe. `cells` specifies U and V cycles. Use fewer along grain and align curvature through UVs or external masks. `tail` gives the noise threshold and transition width. `grain` interrupts coverage using existing fine structure. Enable `periodic` only for repeatable fields.
- Give each layer a `cause`. Choose either `amount` for per-channel exposure stops in linear RGB or `pigment` for an sRGB overlay (0–255) blended in linear light by `opacity`. `save_mask` exports layer coverage only. Derive roughness separately. For coupled responses use `surface-response.cjs` or equivalent shading and verify phase and boundaries.
- Review `basecolor.json` bands, color differences, coverage and clipping before connecting and exporting. If only grain increases, revisit intermediate scale and color organization. Retain low contrast in clean designs and explain it. Compare unlit versions from the same camera. Enable AO and sweep lights to catch fixed shading, seam bleed and duplicate wear.

## Make the layers reproducible

Use [pigment and tangent normals](pigment-normal.md) for color hierarchy, stains, deposits and micro normals. Use [regional search and overlays](surface-library.md) for actual material retrieval. Keep evidence and selections. Validate broad color and intermediate layers before directional grain and isolated high contrast. Check [AO and roughness independently](physical-review.md) for structural evidence and duplicate darkening.
