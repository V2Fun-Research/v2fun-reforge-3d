# Recover dye, weave and local staining

Use the optional region fields below with [fit_surface.py](surface-library.md) for flat materials, bright repeating grain, old stains hiding new features or missing relief. Omitted fields retain existing behavior. No additional project-specific intermediate directory is required.

## Establish the region

- Compare the artwork, actual unlit source and current model. Mark large color blocks and quiet zones first, followed by pressure, sun, fading and transfer areas, then dominant marks and sparse satellites. A reddish example on another asset establishes no blood on this one.
- Preserve the previous model and actual channel inputs. Pick slot, face and UV0 on the **current target mesh** using camera rays and barycentric interpolation as needed. Verify print, stitches, zippers, boundaries and backs. Artwork coordinates must be registered to UV. Align color, normal and working ORM on UV0. Assembly AO and final ORM may use UV1.
- U points right, V up. Ellipses `[u,v,radiusU,radiusV,angle,strength]` are soft. Use matching binary `zone` and `protect` maps to prevent spill onto print or other media. Register islands separately and give mirrored or tiled UVs unique space or an independent decal. Correct bad masks before editing.

## Separate baked grain from actual relief

Insert relevant fields into a selected region. Refit sample values to physical dimensions, artwork and texel density.

```json
{
  "rebalance":{"cause":"Repeated highlights remain visible in unlit color","fine_px":1.6,"broad_px":8,"micro":0.38,"mid":0.79},
  "recover_dye":[{"cause":"A broad older stain obscures recent marks","clean":[[0.18,0.32,0.08,0.07,0,1]],"zone":[[0.69,0.43,0.13,0.15,0,1]],"strength":0.76}],
  "weave":{"cause":"Visible twill crossings","pattern":"twill","pitch_mm":[0.62,0.71],"rotation":0,"drift":0.68,"seed":914,"relief":0.73,"retain_micro":0.45,"color_stops":0.068,"roughness":-0.019},
  "base_normal_gain":0.09
}
```

- `rebalance` suppresses unwanted bright dots or repeated grain. Both radii are in pixels. `micro` and `mid` are retained fractions from 0 (remove) to 1 (preserve). Optionally add a zone. Set `tile` true only for seamless repetition. Preserve authored macro values.
- `recover_dye` pulls a local cast toward the median hue of clean, independently sampled, unclipped dye while retaining target linear luminance. Set `strength` in 0–1. Distinguish staining from intentional pattern and skip unreliable samples. Use `palette` separately for brightness, position and width, checking across seams. Use `variation_bands` for large dye and regional temperature shifts. Reserve contrast for principal marks.
- `weave` computes periods using `span_mm` for the entire UV0 sheet. `pitch_mm` specifies unrotated U and V yarn spacing. Choose `plain`, two-over-two `twill` or flatter `rib` for textiles. Use appropriate wood, leather or process normals elsewhere. `rotation` accepts 0, 90, 180 or 270 degrees. UV layout determines flow around curves. Keep phase continuous and use `drift` in 0–1.5. Check output spacing. Below three pixels per yarn raise working resolution or model the averaged distant appearance without enlarging fibers.
- The same height phase drives linear color exposure `color_stops`, signed `roughness` and OpenGL tangent slopes `relief`. Slopes come from height differences and combine by RNM. Reduce `retain_micro` from 1 only for existing same-frequency normals. Protect folds, print, corners and seams with a dedicated zone when needed. Reduce `base_normal_gain` and `base_variation` to avoid stacking similar grain.
- Skip unnecessary controls. Compare field, meso and micro in `before` and `after`, then review the matched full and cropped image. They need not all increase.

## Local absorption and the core

For clean requests or exclusions set `allow_blood` false and inspect old layers for conflicts. Use `blood_events` only for confirmed stains. Each item expands after ordinary `layers`. Avoid duplicates. Design angled wipes, runs or crusts separately through the [single-layer recipe](pigment-normal.md).

```json
{
  "unique_uv":true,
  "blood_events":[{
    "cause":"Both artwork and brief specify local dried blood",
    "substrate":"absorbent",
    "zone":[[0.68,0.41,0.12,0.15,0,1]],
    "center_uv":[0.68,0.41],"radius_mm":[9,7],"seed":723,
    "age":0.85,"wet":0.04,"wick":0.81,"opacity":0.85,"core":0.61,
    "stain_tint":[1.06,0.92,0.84],
    "satellites":[{"id":"fx-drops-2","center_uv":[0.63,0.38],"radius_mm":[1.8,1.3],"opacity":0.62}]
  }]
}
```

Verify unique UVs before declaring `unique_uv`. Use `center_uv` and approximate axis radii `radius_mm`, corrected for image aspect. `zone` limits the whole group. Choose `absorbent` for porous material or `sealed` for hard coatings. Control moisture, absorption and darkness independently. Set `core` to zero to omit concentration. Optional smaller `satellites` accept fx-drops-1, fx-drops-2, fx-mist-1 and fx-mist-2. Let weave show through thin edges and attenuate underlying normals only under a thick film. Set `coat_metal` only where a layer truly covers metal. Review core, translucent edge, satellites, clean patch and adjacent media. Correct coverage and density before adjusting intensity.

## Inspect the actual result

1. Check input hashes, color samples, yarn period, layer coverage, levels and channel changes in `basecolor.json`. Preserve relative paths when replaying `resolved-plan.json`. `Color/controls` keeps pre-layer color for external sources. Compare the two real exports across revisions.
2. Review unlit full and cropped views, lit PBR, tangent normals and moving light with fixed camera and exposure. To isolate the new weave run a second recipe changing only `weave.relief` to 0. Preserve `retain_micro`, color, roughness and event parameters. A global normal toggle tests the entire normal map. Other materials must remain unchanged.
3. Reopen the model and verify normals, UVs, tangents, factors and protected regions. For swatches open the [material library](../assets/Material-Library.html) or [surface workshop](../assets/Surface-Library.html). Use the main comparison workflow for two actual GLBs. Validate on the delivered geometry.
