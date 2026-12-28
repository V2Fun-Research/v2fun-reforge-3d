# Independent roughness detail

Register eligible regions first. Use the artwork for visible material, pattern, orientation, clusters and scale. Inspect the actual V2Fun clay mesh, unlit color and textures for backs and joints. A single image cannot determine roughness uniquely. Compare highlight widths under broad and grazing lights from one camera. Preserve existing physical divisions and record unresolved areas.

## Separate contact from small marks

1. Freeze calibrated substrate, deposits, polished areas, films, dye and wear as G0. Apply [AO response](ao-response.md) to get G1. The default positive peak of 0.30 applies only to documented dry seams, overlaps or soft fold valleys. Exclude white AO, sealed and protected areas and polished travel paths. Never multiply the whole channel by AO or interpret AO as wear.
2. Split each material slot by physical part and response region. Measure intact skin, static seam, sliding track and fold valley separately. Subdivide mixed substrates and coatings. Supply signed evidence from real burnishing, scratches, grain clusters, pits and localized oxidation. Dust in a cut can raise roughness and exposed polished metal can lower it. Allow one-sided changes. Exclude dry dust on sliding tracks.
3. Center the intended **total span of about 0.50** on local G1 P50. Paint at 0.55 might reach 0.30 and 0.80. In 8-bit data 128 steps span about 0.502. Preserve larger justified variations. Modify only supported tails. Avoid global contrast stretching, histogram equalization and uniform noise.
4. Lock the two central ranks of both G0 and G1 per material, node and region. On plateaus let only sparse, evidenced marks leave the median. Limit the added detail D to shared headroom at both endpoints. Never offset other values to compensate. Both G0+D and G1+D must pass, with identical contact increments.
5. Default caps on **new** detail span are 0.50 for aged paint or metal, 0.47 for wood, 0.44 for leather or stone, 0.38 for ceramics, 0.30 for rubber and 0.26 for textiles. Reduce these artistic targets for the actual reference and finish. Protect lenses, sealed decals, emitters, print, wet films and unsupported areas.
6. Derive masks from object or rest space, process axes or validated seamless textures. Exclude UV island IDs, black borders, lighting and camera projection. Align groove height and normal detail. A gloss-only revision must preserve every other channel. Check seams, aliasing and shimmer at full scale and downsampled. Filter subpixel texture and normal detail instead of boosting contrast.

## UV0 capture

Use one Capture per material and finish after all batches. Number physical parts within the slot from 1. Supply signed values from existing marks, textures or authorized 3D fields. Negative is smoother, positive rougher. Pass `None` to skip unsupported regions.

~~~python
from rough_capture import Capture
from ao_response import pack8
c = Capture(len(covered_texels))
for block in blocks:
    c.take(block.ids, node=block.part_id, name=block.label, profile=block.profile,
           signal=block.signed_detail, protected=block.reserved,
           seated=block.seat, sliding=block.travel, fold=block.valley)
r = c.finish(pack8(G0), pack8(G1), span=.50, strength=1.)
~~~

Write `r.roughness` into linear ORM G. Preserve the original AO_Layer and lossless baseline. In `Textures/Controls/` save a material-specific `_Rough_Detail.png` with G1, G0+D and evidence weight, padded like ORM. Store node low byte, high byte and region in `_Rough_Nodes.png`. Zero padding and background and exclude them from quantiles. Never store IDs in metallic. Merge `rough_capture.evidence(root, name)` into each controls record and write `rough_capture.algorithm(span, strength)` to `rough_detail` in `ao-response.json`. Run `audit_ao_layer.py` on the exported result.

## UV1 assemblies

At recipe root authorize only verified receivers by one-based index into `ao_response.receivers`. Use this route only for calibrated UV0 microstructure. Remove baked lighting first. A constant source needs object-space evidence before it can receive marks.

~~~json
{"rough_detail":{"span":0.5,"strength":1.0,"receivers":[{"receiver":1,"evidence":"Artwork confirms polishing and pitting. UV0 grain follows their locations and direction."}]}}
~~~

Register actual object and slot identities before merging the temporary copy. Bake the identity map separately without margins. Retain `RoughDetail.png` and `RoughNodes.png` for `check_response.py` and `ao_mix_blender.py`. Isolate protected decals and emission with separate slots or UV0 masks.

## Verify the export

- Compare G0, AO only, detail only, both on and lit PBR from the same camera. Use true grayscale and label amplified differences. Check extremes, dots, long scratches and dark protected areas. Inspect the bound R channel.
- Report valid and changed texels, P50 before and after, P99−P01 and isolated extrema per material, node and region. Sparse changes may evade percentile ranges. Explain any reduced span.
- Require `(G1+D) − (G0+D) = G1 − G0`, exact pixel recovery at both switches, zero P50 drift and no changes outside authorization or in other channels. In Blender use Tab to enter the seam and detail groups, then rebake G for standard GLB ORM.
- Follow [glTF materials](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#materials). Store perceptual roughness as linear data. Leave BRDF conversion to the renderer. Avoid duplicate squaring, gamma correction or correction by screen brightness. Visual roughness has no effect on rigid-body friction or collision.
