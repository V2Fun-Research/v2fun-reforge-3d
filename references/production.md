# From local input to verified delivery

Use the same entry point for every task. Identify editable and protected elements first.

| Request | Start with | Acceptance |
| --- | --- | --- |
| Independent rebuild or full resculpt | References, camera, pose and part inventory | Primary forms, secondary construction and detail pass individually before surfacing and delivery |
| Local structure | Reference region, V2Fun clay, previous model and neighbors | Recheck affected geometry and maps while preserving other zones |
| Material or clarity | [Lock geometry, UVs and tangents](texture-revision.md) | Match camera, isolate channel faults and preserve approved boundaries |
| Roughness only | Protect substrate, other layers and G0. Check AO calibration | Review contact, detail, four combinations, physical partitions and exact restoration |
| Comparison or report | Verify images, model files, maps and existing records | Separate actual observations, historical costs and inference. Avoid rebuilding or recounting old work |

## Workflow

1. [Import locally](run.md). Use only designated models. Keep the V2Fun original, reference and available prompt. Disable automatic script execution. This route requires no API key, clipboard, upload, Bridge or paid retry.
2. [Review both sources](dual-review.md). Match lens, crop, scale, camera and visible faces. Inspect mesh depth, openings, layers, side and rear. Note strong points, defects and conflicts by region. Prioritize visible artwork and label hidden geometry inferred from other views. Without separate art, omit art-fidelity claims. Exclude glare, shadow, marks and background from intrinsic samples.
3. For complex mechanisms trace the [load path](structure.md). Record functional axes, sections, occlusion, clearances, stops, intersections, compression and fixing. A front circle alone cannot establish a pivot. Confirm bushings, shoulders, recesses and stops using side views, gaps and mating surfaces. Use authorized generated views only as hypotheses and reject unsupported additions.
4. Establish curves, proportion, silhouette, balance and negative space. Model supports, transitions, joints, sections, layers and thickness before fine chips, fractures, dents and folds. Preserve stone planes and local breaks. Taper wood splits along grain. Separate metal cuts, bevels and assembly steps. Derive fabric folds from fixings, gravity and stress. Avoid periodic grooves and uniform noise. [Check each pass](resculpt-review.md) with textures and normal maps off.
5. Inspect [close-ups and joints](closeups.md) on both sides. Measure bevel widths, smooth and sharp transitions, thickness, duplicate faces, intersections, gaps, normals and tangents. For rotating black artifacts isolate clay, channels, shadows and overlapping layers, then inspect depth precision, filtering and decals. Correct geometric conflicts directly.
6. After structural approval lay out UVs. Check minor-axis sampling by part, slot and channel. Run [tangent preflight](../scripts/tangent_preflight.py) on the export topology using normal-map UVs. Investigate invalid bevels, caps, split normals and UVs. Freeze AO and roughness controls after sizing. Anchor wear across actual bevels, comparing matching physical samples on either side of UV seams. Check screen density, oblique stretch, source detail and filtering. Verify [material choices](material-choice.md), licenses, files and hashes. Count distinct processes separately from parameter variants.
7. Calibrate intrinsic regional medians. Layer supported grain, color variation, peeling, exposed substrate, oxide, dust, scratches and dye. Match location and direction. Include distinctive stains only when shown or requested. Distinguish dry, wet and aged boundaries. Use measured scales for height, normals and roughness. Assign metallic by exposed layer and keep AO and lighting out of base color.
8. Resolve substrate, process and physical contact before [AO response](../modules/materials/references/ao-response.md) and [median-preserving detail](../modules/materials/references/rough-detail.md). Check G0, AO only, detail only and both. Contact must remain visible without detail and wear without the AO contribution.
9. [Repair locally](repair-loop.md), export and reload. Compare framing, mass, parts, transitions, color, gloss and topology. Trace clay faults to geometry, framing errors to camera, switch cross-talk to controls and masks, and preview-only blur to display. Recheck neighbors. Preserve failures and unobservable areas.
10. For single or batch model delivery use `finalize.py --skip-viewer --batch-wire`. Supply the editable .blend and embedded .glb by default. Keep stills and wire data for verification. Enable galleries or [scorecards](scorecard.md) only on request. Distinguish native baselines from refined outputs.

Read modules as needed. Use asset-specific measurements and colors. Recompute each revision from frozen original channels to prevent double baking. Report changes, protected features and readback limits.
