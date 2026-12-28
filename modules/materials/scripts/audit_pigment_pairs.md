# Compare registered base-color regions

Use Python 3, Pillow and NumPy. Resolve image paths relative to the plan. Run the baseline, capture the same camera again and repeat.

```sh
python scripts/audit_pigment_pairs.py plan.json --baseline --out baseline.json
python scripts/audit_pigment_pairs.py plan.json --out comparison.json
```

## Sampling

Match export, camera, zoom, color management and texture sampling. Supply display-encoded sRGB captures in two passes. For unlit color disable AO, lighting, shadows, fog and postprocessing. For the lit pass lock lights, exposure and renderer. Artwork is an independent reference with typically unknown exposure.

Pick clean areas of the same surface, physical location and similar real coverage. Avoid screws, outlines, lettering, cast shadows, highlights, occlusion and UI. Keep at least one quiet control patch. Use separate entries for different parts, bright rims and wear. After geometry or camera changes recheck registration manually. The tool verifies dimensions and pixel counts only.

```json
{
  "passes": [
    {
      "mode":"unlit", "view":"front 100%", "art_kind":"lit", "size":[800,600],
      "files":{"art":"art.png","cloud":"ref-color.png","before":"old-color.png","after":"new-color.png"}
    },
    {
      "mode":"lit", "view":"front 100%", "light_setup":"studio A, EV 0", "size":[800,600],
      "files":{"art":"art.png","cloud":"ref.png","before":"old.png","after":"new.png"}
    }
  ],
  "patches":[
    {
      "name":"left face", "material":"paint",
      "roi":{"art":[40,60,80,96],"cloud":[44,58,84,94],"before":[50,60,90,96],
             "after":[[50,60],[90,60],[90,96],[50,96]]}
    }
  ]
}
```

Use top-left pixel coordinates and `[left,top,right,bottom]` with exclusive right and bottom. Simple polygons use pixel-center inclusion. Require at least 64 opaque pixels per region and 25 after removing incomplete high-pass neighborhoods. Prefer larger samples. You may reuse a three-panel capture with separate coordinates. Override `size` per role in `sizes`. Restrict a region with `"modes":["unlit"]` or replace all four coordinates for the lit pass through `"per_mode":{"lit":{...}}`.

## Interpret the report

- `median_rgb` contains component medians. `delta_e76` measures Euclidean distance between D65 Lab conversions of those medians.
- `span` is Y′ P90 minus P10. `hf` is the standard deviation of Y′ minus a 5×5 binomial blur, excluding mask margins. Both use 0–255 sRGB code values and vary with exposure, resolution and compression.
- `compared_to` separates absolute errors by reference. Unlit comparisons use the source model's unlit color. Set `art_kind` to `unlit` only for genuine unlit artwork. Lit comparisons use artwork appearance and source shading separately. Visible design follows the art.
- `gain` equals previous error minus new error. Positive gains above tolerance indicate improvement. Default `tolerance` is `{"delta_e76":0.5,"span":0.5,"hf":0.1}`. Adjust at plan root for repeated capture variation. Improvement with no decline yields `improved`, both directions `mixed`, declines only `regressed` and no significant changes `unchanged`. With no new export use `--baseline` for measurements only.

Results cover selected patches. Confirm high-frequency content is reference-supported. Inspect thumbnails, close-ups and rotation under moving light. Similar metrics can coexist with displacement, wrong direction, incorrect substrate, baked lighting or shape errors.
