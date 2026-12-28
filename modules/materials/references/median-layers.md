# Calibrating layered materials from artwork

## Locate deviations

- Separate substrate, coating, pattern, stains and exposed base. Use artwork for visible color range, boundaries, emphasis and clean areas. Use unlit V2Fun color as supporting evidence after excluding baked light, missing thin parts and shifted details. Resolve conflicting cues explicitly. Lit pixels are visual references only.
- Sample uniform patches on the same finish away from glints, shadows, silhouettes, reflections, text and damage. Verify a second clean patch or repeated part. Log per-channel medians, P90−P10 luminance span and valid area locally before material aggregation. Global casts suggest color-space or factor issues. Local casts near joints warrant checks for occlusion, transfer, penetration and blocked samples.
- Calibrate matching substrates against measured clean medians. Separate luminance and hue adjustments. Account for temperature, reflectance and lighting contamination in both references. Record confidence and tolerance. Correct the main color before local events. Avoid independent normalization per UV, tile or frame. Exclude compression noise from detail targets. Inspect highlight width separately and correct roughness directly.
- Trace focal mark centerlines, outlines and empty areas. Project onto verified receiving triangles, checking visibility, thin layers and normals. Use local metric axes along surfaces. Constrain length, width, angle and transition. Several soft ellipsoids can cover irregular regions. Continue around connected corners but stop at occlusion and prevent reverse-side leaks. Record direction, depth, projection error, area and spill. Use exact contours for text and sharp graphics. Restrict isolated stains locally.

## Layer order and response

1. Match material and process before using the library for candidates and scale. Let artwork set placement. Separate broad clean substrate, subtle intermediate processing and rare high-frequency chips. Require wear evidence. Preserve distinctions between intact coating and exposed metal.
2. Split wear into broad rub, chipped edge, exposure and groove. Rust may include a damp halo, dark oxide, loose grains and pits. Restrict iron corrosion to appropriate substrate. Intact paint needs evidence for contamination. Composite wear, oxidation, renewed abrasion and dust chronologically. Change metalness when the visible medium changes. Bare metal may polish while deposits and oxide generally roughen. Distinguish oil and dry dust. Match nonmetal and organic responses to their own mechanisms.
3. Define deformation, chip depth, deposit thickness and grain in rest-space coordinates. Set signed height, wavelength and slope separately. Deep broad changes need no intense fine noise. Share masks when appropriate, with separate curves and depths. Grooves are negative and buildup positive. Bound minimum wavelength by texel density. Model large cuts geometrically. Combine grain and damage normals by angle or slope. Bake in the final tangent frame with UV dilation. Keep AO separate.
4. Recheck color medians, spans and placement under fixed camera and lighting, then sweep lights. Toggle grain, oxidation, polish and dust separately. Inspect emphasis, protected areas, neighbors and distant views. For missing layers check later overrides, bindings, export substitutions, factors, tangents and color space. Fix hue shifts and spill even when spans pass.

## Executable tools

Ferrous recipes in `surface_bake.finish` support `pigment` and ordered `layers`. Reuse one clean median. Give centers, semi-axes and wavelengths in meters. Optional `frame` consists of three orthonormal row vectors. `depth_um` is a positive amplitude and the generator assigns polarity by state. Isolate target parts and connected surfaces before evaluating the envelope. Example only.

```json
{"pigment":{"measured":[117,115,102],"target":[123,117,106],"strength":0.85},
 "layers":[
 {"kind":"wear","center":[0.08,0.2,0.35],"radii":[0.012,0.027,0.004],"strength":0.72,"scale":0.009,"depth_um":58,"through":true,"seed":21,"evidence":"Exposed edge substrate"},
 {"kind":"rust","center":[0.08,0.2,0.35],"radii":[0.007,0.019,0.003],"strength":0.5,"scale":0.005,"depth_um":27,"through":true,"seed":34,"evidence":"Oxide inside the chip"}
 ]}
```

Enable `through` only with exposure evidence. Use `deposit` for dust. Preserve parameters, sources and seeds and rebake locally. The generator handles steel and common ferrous coatings. Avoid applying rust logic to skin, wood or cloth.

Read actual opaque static GLB with `python scripts/probe_surface.py model.glb art.png probes.json --out result.json`. Follow [regional calibration](../../../references/calibration.md) for camera and boxes.

```json
{"region":"shell","node":"Panel","box":[82,71,121,90],"target_rgb":[123,117,106],"max_error":9,"min_coverage":0.9,"span_range":[4,20],"normal_spread_min_deg":0.3}
```

Samples must hit the named first visible surface. Textures use linear bilinear filtering with material and vertex factors. Color reports in 8-bit sRGB. Tangent-normal deviation from neutral, roughness and metalness report P10, P50 and P90. Tilt does not directly give depth in millimeters. Evaluate lit and unlit sources separately. The tool samples the highest resolution only. Use equivalent render passes for transparency, deformation, special transforms and custom shaders. Document limitations.

Repeat [paired pigment evaluation](../scripts/audit_pigment_pairs.md) for unlit and matched-light captures. Verify crop placement and lighting before comparison. Record invalid samples, defects and regressions in the [repair log](../../../references/repair-loop.md).

## Recheck key marks

For identifiable contrasting labels, scratches and chips save `evidence/marks.json` with the probes frame and camera. List reference boxes and permitted ranges in `marks`. In paired review, lock at planning and remeasure on final delivery. Run `python scripts/check_marks.py model.glb art.png marks.json result.json`.

```json
{"id":"lip-nick","node":"Panel","context":[51,42,97,77],"box":[62,52,86,66],"sign":-1,"threshold":22,"min_visible":0.85,"coverage_ratio":[0.6,1.6],"max_spill":0.08,"max_shift_px":3}
```

Use `context` for an otherwise clean neighborhood on the same surface and `box` for the target. Set `sign` to −1 for dark marks or 1 for bright ones. `threshold` is the 8-bit luminance displacement from each local median. Predefine coverage ratio, spill and centroid shift using resolution, visibility and compression error. Correct visible size or placement mistakes even within broad tolerances. Compare only visible receiver pixels. Manually segment areas contaminated by glare, hard shadows, occlusion or complex backgrounds. This method cannot classify mark semantics such as blood or oxidation.
