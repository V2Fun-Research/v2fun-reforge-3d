# Base color, surface state and tangent normals

Select the finish using [regional search](surface-library.md). First inspect intrinsic color with lighting, AO and specular disabled. Then toggle normals under identical lights. Use BaseColor for color hierarchy and geometry or normals for relief. If color looks flat, check regional contrast and causes before adding variation. Avoid relying on noise or stronger AO.

For existing color casts, warp and weft slopes or grouped bloodstains see [weave and dye](weave-and-dye.md).

## Develop layers from references

1. Delineate unaffected controls, main material areas, adjacent faces, focal stains, secondary breaks and sparse specks. Attribute evidence to artwork, other views, measured geometry or inference. Preserve the visible design and quiet areas. Judge color temperature from unclipped midtones without copying lit brightness.
2. **Substrate.** Preserve original structure. Calibrate physical scale and direction of yarn, leather grain, brushing or wood grain. Rotate, scale and offset library color, roughness and normals together. Keep grain subordinate to focal features. Where reliable grain exists, reduce library residuals and normal gain and check for duplicated frequencies.
3. **Intermediate layer.** Adjust temperature, fading, polish, absorption, folds and part-to-part color differences by region. Use `palette` for explicit color areas and `variation_bands` for long-wave dye variation and grouped shifts inside them. Keep hue changes plausible. Apply only supported layers and avoid uniform graying.
4. **Top layer.** Locate focal events, transitions and a few broken details. Differentiate main stains, chips and secondary marks in coverage and ordering. Share positions across color, film thickness, roughness and normals but vary shape and strength independently. Protect text and special finishes. Use geometry for folds changing silhouette, form or clearance.
5. Keep sources and recipes per region. Review distant color blocks, grouped events at middle distance and individual yarns close up. Compare RGB, grain and roughness in mask cores, soft edges and clean controls. Inspect unlit tonal separation, blank spots, clipping, dark outlines and false highlights. If an intended major event only appears in a difference image, revisit intermediate values or the main color. Respect deliberately clean designs.

## Shared parameters

- Set `normal` per `regions` entry to an aligned, equal-size UV0 8-bit RGB OpenGL +Y tangent map. If absent the tool looks for the corresponding `_Normal.png`, then uses neutral normals. Convert −Y, packed two-channel inputs, special masks and mixed atlases on working copies. Read color as sRGB, ORM and normals as linear data.
- `color_depth` defaults to 1.27, range 0–2.5. It scales grain residuals, bands and RGB stop offsets. Set 1 for the original exposure difference. Tune absolute pigments and bloodstain formulas separately. Each optional `variation_bands` entry defines cycles across full UV axes restricted to the material zone, for example `{"cells":[4,7],"stops":[0.10,0.04,-0.025],"seed":162,"cause":"Warmer dye on grouped fibers"}`.
- `base_normal_gain` ranges from 0 to 2. Default is 0.27 with a supplied normal map and 0.63 without one. `base_rotation` rotates XY normal components with the map. After 90°, a right-facing texture slope should face downward. Reorient and normalize tangent normals layer by layer using RNM. `finish.relief` ranges from −4 to 4. Positive raises, negative cuts and 0 adds no relief. Preserve underlying relief through flat print, dye and bands. To disable added normals zero substrate gain and layer depths. To disable wet-film smoothing too, bypass that event in a control copy. Preserve blank, protected and transparent source regions.
- All 512 patterns can produce tangent maps. 443 have default relief. The other 69, including print and stains, default to color or gloss only. Add depth for supported thick ink or high relief. These are artistic approximations without absolute depth calibration. Check texel density and physical slopes on distorted, elongated and close-up surfaces.

## Bloodstain layers

Use only with reference evidence or explicit request. Red-brown may indicate dye, rust or warm light. Establish receiving medium, source, motion, age and boundary. Combine the 24 patterns selectively with independent placement. Vary drop hierarchy, wipe direction and breaks. Follow gravity for runs and fiber direction for absorption.

| Family | Selection |
| --- | --- |
| fx-drops-1 through 4 | Single, touching, dragged or dry-ring drops. Distinguish dark cores and light edges. |
| fx-flow-1 through 4 | Vertical runs and wraparound drips. Align with gravity and obstructions. |
| fx-wipe-1 through 4 | Wipes and transfers exposing the underlying structure at tails. |
| fx-soak-1 through 4 | Absorption into pores, seams, weave or bends while retaining grain. |
| fx-mist-1 through 4 | Fans, chains, mist or lateral droplets. Control density relative to the dominant mark. |
| fx-clot-1 through 4 | Dried residue, overlapping patches and local flaking with broken relief matching film thickness. |

Example `layers` entry. Replace placement for each project and supply a real `zone`. A semantic label alone cannot position it.

```json
{"id":"fx-soak-1","cause":"Artwork shows a dried bloodstain with a pale brown edge on woven cloth","params":{"seed":782,"angle":13,"scale":1.4,"offsetX":0.09,"offsetY":-0.06},"zone":[[0.59,0.56,0.32,0.31,0,1]],"finish":{"age":0.9,"wet":0.09,"wick":0.7,"relief":0.25},"stain_tint":[1.0,0.94,0.96],"opacity":0.93}
```

- `age` controls drying color, `wet` surface moisture and `wick` capillary uptake, all 0–1. Old dry marks tend toward muted red-brown and higher roughness. Rewetting can retain older color. Fresh film is smoother. Leave reflections to shading. Increase the pale halo for absorption while preserving fibers and some substrate color and reducing relief. Hard surfaces may need less wicking and more film. `stain_tint` is a linear RGB multiplier. Distinguish rim and center in unlit color. Avoid flat red coverage and painted highlights.
- Apply absorption and wiping first, then concentrations, droplets, crust or fresh film. Thick film partially fills grain and adds its own relief. This family excludes ordinary `pigment`, `rough` and `stops`. Set `"coat_metal":true` only for verified visible dielectric coverage over metal, reducing metalness proportionally. Otherwise metal overlap is rejected. Review the mask. Preserve AO, alpha and protected areas.
- Reuse workshop JSON fields `id`, `params` and `finish`, adding `cause` and `zone` in layers. CLI `normal` channels output mask and normal. `all` adds pigment and state. For bloodstains, pigment supplies sRGB target color and state RGB stores coverage, roughness target and film quantity. Other patterns' color and roughness are illustrative. Never bind state as ORM. Compose on the actual substrate using `fit_surface.py`.

## Bind and verify

For static copies with simple Principled materials add this module's scripts path and call `bind_studio.bind(material, project/'Color', normal_scale=1.0)`. It rewires Base Color, Roughness, Metallic and Normal. Continue with [assembly and readback](assembly-verification.md). Preserve complex shader logic and combine at the appropriate stage. After GLB export `check_response.py` checks actual normal pixels, UV0, positive strength and tangents in each declared region. Apply base ORM before assembly so structural controls measure only subsequent changes. Inspect mirrored UVs, seams, repeats, detail hierarchy, moving highlights and low mips for moiré and reflection noise.

For a project with separate Assembly and Color directories, set `$T` to the module scripts directory and `$R` to the project root.

```powershell
python -B "$T/check_response.py" "$R/Assembly/asset.glb" "$R/Assembly/Textures" "$R/verification.json" --color "$R/Color"
```
