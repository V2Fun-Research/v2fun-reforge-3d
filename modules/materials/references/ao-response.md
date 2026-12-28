# Ambient occlusion and a reversible roughness correction

## Grade visibility at two scales

Follow the [receiver and matched-camera review](../../../references/relief-review.md). `ao_response.grade` defaults to `depth_gain=0.78`. Only real occlusion changes the dark curve. Protected or disabled receivers and samples white at both radii stay unchanged. Use the remaining black-level headroom and retain more bounce light on cloth. Compare 0 (old curve) and 1 (maximum gain) from the same ungraded input. Keep AO out of BaseColor. UV0 atlases and assembly receivers use the same rule. Unclassified occlusion may affect R. Changing G requires evidence of fixed contact, sliding friction or fabric compression. Retain separate controls for roughness limits, existing finish layers and local contrast.

## Assign evidence to channels

1. Mark open faces, fold valleys and narrow contact gaps on the same finish in the artwork. Record coordinates, lighting direction, dark paint, highlights and hidden surfaces. Check support and occlusion against the imported reference and rebuilt clay model in profile, section or close-range measurements. Favor visible design cues. If shadows, intrinsic color and occlusion cannot be separated, set both art bias and confidence to 0. Never infer AO, metalness or roughness directly from image brightness.
2. Measure near and wide visibility in the final assembly's rest space. White is 1. Retain original and extended samples. Start the usual range and midtone contrast at 1.65×, then calibrate to asset scale and the approved curve. Apply enhancement once. Save raw geometric AO and the pre-adjustment AO separately. Shape dark transitions according to near/wide occlusion fractions, joint geometry, material and artwork. Ease broad shading and deepen narrow seams selectively. Preserve detail in gaps and dark cloth folds.
3. Freeze the complete roughness baseline `G0`, including substrate, regional variation, scratches, wear, oxidation, oil, stains, compaction, dust and weave. Preserve values, masks, seeds, order and inputs. Existing layers keep reading raw visibility. The new layer reads final quantized AO and evidence of structure and use. Never feed corrections upstream, normalize the full map, alter another channel or apply twice.
4. Establish the mechanism before choosing the sign. Increase roughness where fixed seats or compressed seams retain dust. Reduce it slightly for sliding, polish or oil. Limit textile and leather changes to compressed valleys with headroom. Attenuate fixed contact where sliding overlaps and use only sliding at full travel. Exclude pose-dependent occlusion on moving parts. Preserve unsupported, suspended, open white and protected samples.
5. Apply strength and masks only to the delta. Leave white areas untouched, interpolate through gray and cap dark-area changes by material. Add the bounded delta to G0. Strength changes must leave AO intact. Disabling the layer must restore the complete G0. Preserve metalness, normals, UVs, material boundaries and geometry. A seat and a moving part may respond in opposite directions at the same contact.

## Estimate retention before multiplying by final occlusion

`ao_response.retention` is shared by `surface_fields.mix` and the separate correction. Supply measured near and wide visibility in [0, 1] to both paths. Compute existing assembly, relief, dust, oxide, contact and wear layers once.

- Consider compressed contact gaps, sheltered grooves open to dust and visibly compressed folds. Keep polishing on journals, rails and frequently rubbed surfaces. Exclude optics, screens, markings, unsupported dark areas and invalid UVs. Dynamic shading and pressure alone do not determine roughness.
- Use the original near and wide radii. Moderate shelter with an opening favors retention. The gate in `apply` suppresses additional lift in sealed and fully open regions. Dark AO alone cannot establish dust.
- Use final R for the positive term, approximately `contact_lift × contact_or_fold_weight × unprotected_weight × min(1, (1 − AO) × retention)`. Default `contact_lift=0.30` means 76–77 eight-bit levels at full weight. Record one-level endpoint differences from independent rounding separately. The allowed range is 0–0.35. Use 0.20 for the previous enhanced amplitude. At 0 the earlier mild correction remains. Set `strength=0` to restore G0.
- Bound only the extra term. Leave headroom on rough fibers and aged paint. Material ceilings are artistic controls. Adjust masks, evidence and strength locally. Avoid multiplying all G by AO or outlining every seam in white.
- Follow [glTF 2.0 occlusion semantics](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#additional-textures-occlusion). Treat ORM as linear data. R attenuates indirect light, G stores perceptual roughness and B stores metalness. Leave GGX remapping to the shader. Avoid double squaring and duplicate lighting. The response describes surface appearance only.
- Record material-specific median and P90 G deltas, affected area and ceiling. Compare baseline, previous and current versions at native scale from one camera. Use broad light on planes and narrow grazing light on highlights. Label difference-image amplification. If the effect is hard to see at native scale, check projected size, coverage, headroom and reflected light position before adjusting.

## Integrate with both workflows

`assembly_ao.prepare` calls `ao_receivers.py` and `ao_response.py`. In the assembly plan use declared group selectors and optionally a `materials` list of exact slot names. Permit at most one rule per face and 254 rules per atlas. Give every rule a nonempty evidence statement. Replace all example coordinates and judgments with measurements from the current asset.

~~~json
{
  "ao_response": {
    "amount": 1.0,
    "strength": 1.0,
    "contact_lift": 0.30,
    "receivers": [
      {"group": "support", "profile": "paint", "art": 0.4, "confidence": 0.75, "art_box": [45,85,140,121], "evidence": "Stable seat against the panel. The narrow gap is darker than the nearby plane."},
      {"group": "fabric", "profile": "textile", "evidence": "Rest-space concavity confirms the fold. No separate rear artwork."},
      {"group": "window", "profile": "protected", "evidence": "Retain optical layers and channels."}
    ]
  }
}
~~~

`amount` controls AO grading and `strength` controls additional roughness independently, each from 0 to 1. `art` ranges from −1 (relax) to 1 (strengthen). If either guidance value is nonzero, supply a nonnegative integer pixel box with positive width and height and a confidence greater than 0 and at most 1. Profiles are `neutral`, `paint`, `metal`, `textile`, `rubber`, `wood`, `stone`, `leather`, `ceramic` and `protected`. These are artistic defaults. Without a receiver list, respond conservatively only to physical contacts with known direction. With a list, protect all unmatched faces. Partition mixed materials explicitly by face.

For custom UV0 atlases use `ao_response.py` during shading. Supply linear data and raw `near` and `wide` fields. Solve each tile and receiver independently from frozen G0. Preserve padding and share 3D occlusion, contact and direction at equivalent points across islands. Remeasure visibility and distances after moving or rebuilding parts.

~~~python
import ao_response as ar
r = ar.apply(graded_once, g0, near, wide, profile=profile, art=hint,
             confidence=confidence, fixed=seat, sliding=burnish, fold=valley,
             residue=dry, valid=coverage, protect=protected, amount=1., strength=1., contact_lift=.30)
# Write r.ao and r.roughness to R and G in ORM. Keep original B. Save graded_once, g0 and r.support.
~~~

## Combine with detail

Follow [median protection and microdetail](rough-detail.md) for scratches and pits. Preserve the direction, authorized area and strength of the AO response. Isolate AO using actual G1 in the controls and separately inspect G1+D. Turning off AO alone must retain D. Turning both layers off restores G0.

## Acceptance and rollback

- For UV1 assemblies retain source, extended and final AO in AOCompare and source, structural and final G in RoughCompare. AOLayer.png RGB stores pre-grade AO, complete pre-correction G and permitted local strength. ControlORM stores the initial substrate only. Run `audit_occlusion.py` for old, final and disabled states and `check_response.py` for GLB readback. Inspect `ao_pre_grade`, `rough_isolated` and `ao_support` in `reference_pass.py`.
- For independent atlases retain `Textures/Controls/<material>_AO_Layer.png` at matching resolution and the corresponding pre-grade project. In `evidence/ao-response.json` use `ao-response-v1` with `asset_sha256`, `algorithm_sha256`, `amount`, `strength`, `contact_lift`, region evidence and `controls`. Map each GLB material name to its relative control path, `sha256` and ORM filename. When `rough_detail` is present, include each control’s `detail`, `nodes`, `detail_sha256` and `nodes_sha256`. Run `python audit_ao_layer.py PROJECT BASELINE_PROJECT` from the materials scripts directory for `evidence/ao-isolation.json`. Bind output, grading record and each control to the final check. Require pixel-exact restoration with zero changes outside masks, on unsupported pure white, to previous layers or to metalness. Match baseline resolution.
- Run `python review_ao_lift.py MILD_PROJECT NEW_PROJECT comparison.json` to compare embedded ORM, restored layers and art evidence. Inspect gain in dark, mid and light AO bands. Strengthening fixed areas alone must affect zero polished pixels. Counts include padding and do not measure screen coverage.
- For editable controls run `blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P ao_mix_blender.py -- PROJECT NEW.blend`. The shared node group defined by `GROUP` in [ao_mix_blender.py](../scripts/ao_mix_blender.py) has a `Strength` node from 0 (off) to 1 (full) and optional `DetailStrength`. Deliver flattened ORM in GLB. Re-export via bilinear interpolation between four endpoints and quantize once at the end, preserving R and B. Legacy AO-only projects use `compose8`.
- Inspect unlit AO and G, then sweep broad and narrow lights. Dark paint must leave no rough stamp and open gaps must have no rub marks. Recheck contact type, pose and occlusion before revising black levels, art evidence or strength. If only the viewer looks soft, check resolution, sampling, mip selection and pixel density. Disabling any layer must preserve all remaining values and local contrast.
