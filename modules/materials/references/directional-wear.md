# Directional wear and frequency checks

Use registered close-ups from two references. With artwork alone, use the same visual analysis and manual review without fabricating a second source. Automation supports static, opaque metallic-workflow GLBs. Select windows and identify surfaces manually. Local scanning cannot identify parts in a scene or determine metalness from color alone.

## 1. Identify tracks and receivers

- Trace forces and motion across the assembly. Compare parts ahead of and behind an obstruction, opposite sides and other positions. Record substrate, coating, mechanism, travel axis, endpoints, width and surviving paint. Inspect broad tone and hue changes first, then overlapping streaks, breaks and narrow rims along motion. Reevaluate lighting-dependent features as roughness or normals.
- Check the actual V2Fun model in aligned BaseColor and oblique views for support, depth and neighboring occlusion. Prioritize artwork for position and strength, including detail lost in the model. Exclude reflections, shadows, boundaries, annotations, labels, ringing and UV seams. Register curved or strongly foreshortened areas in segments. For planes select the same oriented physical region in both sources, avoiding silhouettes.
- Compare intact and faded medians on the same material. Calibrate a discriminating color axis and limits. The example uses R−G crossing zero. Recalibrate on other finishes. For colorless polish inspect roughness, normals and highlight width under moving light. Never tint surfaces to pass a color check.
- Run `python scripts/scan_wear.py art.png cloud-color.png --art-box 20 20 84 116 --cloud-box 40 40 168 232 --axis 1 -1 0 --limits -6 9`. Review coverage, centroid, eight horizontal and vertical bins and overlapping windows. `local_box` is relative to the crop's top left. `paired` indicates directional evidence in both inputs. Inspect strong unpaired artwork windows too. Use structure-tensor orientation. Low coherence warrants checking crossed marks, speckles or reflections before brushing. Analyze both sources at artwork scale. Upsampling adds no evidence.

## 2. Register measurements

Save `evidence/wear.json` with the entire perspective `camera` from probes.json, in Blender Z-up meters. Boxes include top left and exclude bottom right. Match `region` to a reference-pairs.json region ID and `cloud_view` to the approved V2Fun color view relative to evidence. Fix seeds. Replace illustrative dimensions and thresholds with observations.

```json
{
  "frame":"blender_z_up",
  "camera":{"eye_m":[0,-2,0],"target_m":[0,0,0],"up":[0,0,1],"focal_px":1000,"size":[128,144]},
  "events":[{
    "id":"slide-A","region":"slide-zone","receivers":["Plate"],"cloud_view":"cloud-color.png",
    "art_box":[20,20,84,116],"cloud_box":[40,40,168,232],"axis":[1,-1,0],"tone_limits":[-6,9],
    "origin_m":[-0.088,0,0.104],"frame":[[1,0,0],[0,0,-1],[0,1,0]],"size_m":[0.128,0.192,0.01],
    "strength":0.86,"seed":9,"wavelength_m":0.004,"elongation":5,"art_weight":0.8,
    "colors":[[107,109,91],[114,105,94],[86,70,55],[165,158,147],[60,56,51]],
    "roughness":[0.61,0.56,0.77,0.34,0.8],"metallic":[0,0,0,0.95,0],
    "depth_um":[-9,-48,18,-22,-83],"angle_deg":90,"max_angle_deg":18,"min_coherence":0.18,
    "strips":[
      {"role":"track","node":"Plate","box":[37,32,56,86],"art_box":[37,32,56,86],"cloud_box":[74,64,112,172],
       "limits":{"tone":[2,14],"fine":[1,6],"middle":[1,5],"broad":[2,10],"span":[14,42],"normal_span":[1,12],"roughness_span":[0.04,0.4]}},
      {"role":"reserve","node":"Plate","box":[70,32,82,86],"art_box":[70,32,82,86],"cloud_box":[140,64,164,172],
       "limits":{"tone":[-19,-3],"span":[1,18]}}
    ]
  }]
}
```

- Use a unique event ID. The three orthonormal rows of `frame` specify across, along and thickness normal. `origin_m` is the local top left. `size_m` gives width, length and allowed half-thickness. Image `angle_deg` starts rightward, increases to 90° downward and compares modulo 180°. Use separate local frames or continuous surface distance around bends to avoid bleeding across folds. Set positive `wavelength_m`, `elongation` from 1 to 80, `strength` in (0, 1] and `art_weight` in (0.5, 1]. Supply `angle_deg` in [0, 180), `max_angle_deg` in (0, 90) and `min_coherence` in (0, 1).
- Review every affected surface. Use boxes at least 8 real pixels in each dimension away from contours. Place `track` on the main region with additional samples on adjacent bends, endpoints and both flanks. Protect background or surviving paint with non-overlapping `reserve` boxes. Secondary strips may use `directional: false` if unstable. Keep one reliable directional sample. Review thinner features, spots or uncertain directions as point marks or manually.
- Register tolerances first. Every track needs `tone`, `fine`, `span` and `middle`. At least one track also needs `broad`, `normal_span` and `roughness_span`. Every reserve needs `tone`. `tone` is the selected-axis median. `span` measures P90−P10 of weighted perceptually encoded RGB luminance. `fine`, `middle` and `broad` are pixel standard deviations of the original minus one smoothing pass, one minus five passes, and the result after 23 passes. Match artwork scale and exclude strong unrelated edges. Check direction and effective artwork signal ratio 0.4–1.85 as a coarse safeguard. Narrow the interval using references. `normal_span` measures tilt range. `roughness_span` and `metallic_span` use linear channels. Intact paint, wood and cloth may retain zero metalness.

## 3. Confirm visibility and bake

After locking clay, run `python scripts/audit_wear.py structure.glb original/art.png evidence/wear.json evidence/wear-before-paint.json --visibility-only`. The nearest visible triangle and perspective depth recover physical positions. Each strip’s `min_visible` accepts 0.85–1. Default acceptance requires 95% receiver hits and at least 80% of primary wear samples within physical bounds. Correct camera, receiver or coordinates before painting. Names, world height or image overlap alone cannot identify the receiving face.

In the static baking environment, use a separate recipe per part.

```python
from pathlib import Path
import audit_wear
plan = Path("evidence/wear.json")
for event in audit_wear.numbers(plan)["events"]:
    pair = audit_wear.reference_fields(Path("original/art.png"), plan.parent/event["cloud_view"], event)
    for node in event["receivers"]:
        recipes[node].setdefault("wear_fields", []).append((event, pair))
```

`surface_bake.sheet` checks receivers and invokes `wear_field.apply`. Custom compositions may call `wear_field.apply(result, positions_m, event, pair)` at the end for selected parts. Each float row contains eight values in order, sRGB (three values 0–1), roughness, metalness, two tangent slopes and height in meters. Convert height to normals once at the end. Shade from rest positions, store in UVs and check coincident samples across seams and bevels. Give neighboring parts their own responses.

Layer order is thin fading, main wear, oxidation or deposits, polish and fine pits. Share the spatial event while independently specifying colors, roughness, metalness and signed micrometer depths. Require evidence for rust. Optional `fade_u` sets transverse fade endpoints. `tone_patches` stores normalized local centers, two radius ratios and supported 8-bit tonal offsets. Give artwork over half the weight. Calibrate baseline with both images and clean samples. Extract local variation without shadows. Keep broad fades readable at reduced size, intermediate marks broken along travel and fine detail confined to supported wear. Filter subpixel features and check oblique and reduced views for shimmer.

## 4. Validate and revise

Run `python scripts/audit_wear.py exports/asset.glb original/art.png evidence/wear.json evidence/wear-result.json` on the final asset. Resolve scripts relative to this module and input/output paths relative to the project. Compare medians, luminance span, three bands, direction, normals and roughness on matched receivers. Verify reserved areas. Also inspect the full object, matched close-ups, BaseColor alone, moving and grazing lights, adjacent parts, reduced textures and artwork-only details. Fix misplaced geometry or bindings first. Restore intermediate bands and direction if color matches but streaks are missing. Tame extreme values and coverage before rechecking reserves if detail looks black or noisy. Keep failed iterations and both GLB readbacks. Preserve acceptance limits.
