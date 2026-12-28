# Optimize materials on a 3D asset

This is the materials module of [V2Fun Reforge 3D](../../SKILL.md). Run relative commands from `modules/materials` and write results to absolute project paths. See the [main workflow](../../references/run.md) for commands run outside this module.

Start with the difference the user needs to see at the intended distance. Keep the established art direction. Prioritize the surfaces that drive recognition. Record what was checked visually and what remains uncertain.

## Set scope and protect the baseline

- For analysis or advice, return observations, likely causes and comparisons that distinguish them. Label inference from screenshots. For learning requests explain transferable principles without starting an unrelated model.
- For actual edits work on a copy. Preserve the original, shape, part boundaries, pivots, rig, deformation, animation, cameras, lights and working materials unless requested otherwise. Inspect shared images and materials and isolate only intended users.
- Infer style, viewing distance, motion, budget and destination from the supplied asset, references, scene and export settings. Resolve uncertainty when alternatives would make the result unusable, change style or require unauthorized external action.
- Follow the existing authoring environment and selected output. No fixed asset type, texture resolution, channel naming or age is assumed. For standalone materials without a model, identify the test object and deliver reusable nodes or maps as appropriate.
- For approved geometry with a clarity request lock the [material revision baseline](../../references/texture-revision.md). For new and revised work use [close-up inspection](../../references/closeups.md) to distinguish source detail, directional sampling, viewer hardware limits and lighting.

## Verify sources before authoring

Follow [licensing and usage](references/licensed-materials.md) and search the [offline CC0 maps](assets/cc0/index.html). Use verified entries only. Trace each ID to its source and channel hashes in project records. Exclude undocumented libraries, screenshots, unlicensed external files and name-matched caches. Review character and trademark rights separately. Software licenses alone cannot establish asset rights.

Procedural recipes describe methods. Generate stock, masks, detail normals and thumbnails on demand. Freeze decisions with [regional material selection](../../references/material-choice.md). Report the source actually used in each layer and measured change. Separate generated grain, real texture modulation and combined frequency to avoid doubling weave.

## Compare artwork and geometry

Open supplied artwork, orthographic views and style examples with the current asset. Follow [art direction](references/art-direction.md). Use the user's stated reference per feature. Existing names, pixel similarity and presets are clues. With artwork, avoid automatic assignment, preset colors and wholesale texture replacement unless explicitly requested.

1. Register the same camera and inspect additional angles. Compare clay silhouette, bevels, wall thickness, pivot, layer order and negative space. Check sections and support. Record agreements, conflicts, gaps and inferences per surface. Apply [dual-reference handoff](../../references/dual-review.md) when rebuilding with V2Fun. Explain the evidence limit when only one source exists.
2. Resolve unapproved structural errors before locking receivers. Recompute affected UVs, tangents, AO and assembly responses after geometry changes. For sculpting, rebakes and transfer use [intermediate and fine sculpt transfer](references/sculpt-transfer.md). Separate cuts, raised areas and protected skin by substrate. Compare technical seams at the same 3D position and check actual exported geometry, UVs and pixels.
3. Record color blocks, orientation, density, gloss cues, labels and marks by visible surface. Locate islands or masks on mixed atlases. Use art for visible design and inspected source geometry for scale, hidden structure and continuation. Preserve reliable details from an approved version when the reference lacks close-up resolution. Keep unsupported aging off.
4. Register necessary print, seams and marks to physical positions before UV projection. Resolve mirrors and seams. Preserve unconfirmed areas and avoid projecting lighting, perspective or occlusion into base color.
5. Compare stock first, then the detailed result. Match the reference view and change side light. Correct color boundaries, pattern scale, feature position and hierarchy as needed. Record selected parameters, layers and remaining uncertainties.

### Distinguish surface boundaries

For hard surfaces, overlapping parts, reference matching, roughness or UV issues use [surface continuity](references/surface-continuity.md) before presets or batch operations.

- **Designed boundaries.** Mark dominant color, quiet areas, texture direction and scale, strength, key marks and protection. Verify inferred roughness and metallic with matched views and relighting.
- **Technical splits.** UV edges, tangent splits, projection changes, bevel segmentation and temporary slots do not cause wear. Inspect rounded profiles and corner normals on clay, then compare exports by [physical edges](references/audit-surface-uv.md).
- **Real joints.** Examine both sides. Separate compaction, travel polish, trapped dust and cleaned rims. Give each an appropriate width and strength. Report misses, protected surfaces and inference. Preserve unsupported areas.

For layered pieces, clips, threaded straps, flickering or questionable seams consult [joint visibility](references/joint-visibility.md) and [coplanarity](references/coplanar.md). Separate duplicates, adjacent thin layers, physical interference, texture breaks and lighting artifacts. Track support, supported part, intermediate layer and intended gap per pair. Correct intersections, floating parts and bevels first. Rebuild color, roughness, metallic, AO and normals along actual boundaries. Rotate joints and repeated pieces separately and verify the final file.

## Find the earliest source of error

Save a comparable baseline. Inspect the final viewing distance and one revealing crop. Use neutral illumination or a moving highlight only on a test copy. Correct data errors before judging style.

| Symptom | Isolate | Action |
|---|---|---|
| Fixed highlights or black edges | Unlit color, specular and AO off | Distinguish painted intent, baked lighting and duplicate shading |
| Plastic appearance everywhere | Roughness and reflection with silhouette fixed | Identify outer medium, highlight width and variation |
| Swimming, stretching or bright seams | Disable normal maps and compare coordinates across poses | Separate UV, tangent, orientation, sampling and scale problems |
| Better color but flatter close-ups | Match previous texture, normals and roughness. Inspect denoising and sampling | Protect calibrated regions and transfer valuable detail only |
| Fragmented, filtered appearance | Toggle one layer at actual screen size | Adjust scale, contrast and region, retaining quiet space |
| Export loses color or finish | Check bindings, factors and alpha mode in destination | Bake only unsupported effects |

Start with [reading PBR and unlit color](references/reading-pbr.md). Inspect broad shapes, hue and value variation within each material and both sides of joints. Then locate grouped marks and directional grain. Transfer methods between examples without copying unrelated damage. Unlit color should retain supported blocks, fiber directions, painting, exposure and wear. If only noise increases, revise larger scales.

Use [median calibration](references/median-layers.md) for clean medians, color span, mark coverage, protection and depth layers. For dual inputs also apply [regional calibration](../../references/calibration.md). On the static GLB inspect the closest visible receiver and channel quantiles for base color, normal perturbation, roughness and metallic. Use [paired pigment measurements](scripts/audit_pigment_pairs.md) separately for unlit and fixed-light views. Preserve failed comparisons and causes.

For competing versions, marked crops or missing fine detail follow [regional transfer](references/detail-transfer.md). Name the version controlling the whole and each local source. Preserve accepted shape, color and gloss hierarchy. Rebuild or transfer directional detail per part. Check distant, close and grazing-light views independently.

## Choose and build the surface

1. Divide by actual outer layer and fabrication using [material and style cues](references/surfaces.md). A slot may contain many surfaces and a substance can span multiple objects. Identify regions before assignment.
2. Search [matching tools](references/library.md) by English or Chinese names, process and aliases. Browse and export required channels from the [500 stock materials](assets/Material-Library.html). For GLB use read-only matching first. Compare decoded base colors, slot users, factors and candidate reasoning against images and shading. For other formats identify regions in the native tool. Never treat a mixed atlas as a single surface.
3. For identification return candidates and evidence. For adjustment, tune gloss on clear ordinary surfaces before replacing maps. Batch refinement requires no artwork and a compatible user goal. Inspect shared, conflicting or ambiguous slots individually. Keep protected areas on their original shader path. Replace by slot only after confirming the need, UVs, scale and markings.
4. Follow [regional fitting](references/surface-library.md) to combine approved stock with the [512 adjustable masks](assets/Surface-Library.html). Separate broad temperature and value, secondary marks, directional grain and sparse focal detail. Record selected and rejected candidates, causes, slot strengths and switches. Create a custom surface when stock compromises identity.
5. Establish a clean substrate under destination lighting. Keep broad grain subtle, vary secondary clusters and reserve local contrast for focal features. Check [detail hierarchy](references/detail-transfer.md) per part. Adjust visual weight separately from physical frequency. Tie local changes to action, exposure, fabrication, shape or brushwork. Randomness may refine boundaries. Preserve one comparison area and make each important effect adjustable.
6. Align scale, phase and placement using approved maps, nodes, painting or generated textures within scope. See the [texture pipeline](references/pipeline.md) for coordinate, baking and export choices. A rigid preview can use object-locked projection. Use verified UVs or rest coordinates on deforming surfaces. Keep temporary mapping, permanent UVs, baking and mesh edits separate.

## Resolve color, grain and wear

- Follow [pigment and tangent normals](references/pigment-normal.md). Check broad values, secondary shifts, primary stain, broken edges and satellites unlit. Correct area, placement and hue before intensity. Add blood only when supported, separating permeable absorption, concentration, dry rim and wet film as appropriate.
- Use aligned, scale-matched normals for actual relief and reorient into the existing tangent normals. Flat dye and print retain the underlying relief. Bind color, ORM and normals together, reopen and toggle normals in matching light. Identify missing, reversed, unbound or unverified channels.
- For residual dye, repeated baked glints, local staining or absent weave relief use [weave and dye](references/weave-and-dye.md). Enable only relevant `fit_surface.py` controls for band retention, clean-sample correction, yarn height and verified stains. Place detail by rest surface and physical scale. [Stock](assets/Material-Library.html) and [surface swatches](assets/Surface-Library.html) preview candidates. Compare finished assets with synchronized rotation, unlit views and close-ups.
- On sliding, pivoting, grasped, bent, compressed or marked patches inspect broad color change and force direction before streak bundles, exposure points, clean gaps and endings. Use [directional wear](references/directional-wear.md) to lock visible receivers and measure principal and protected areas separately. Single hits and overall averages cannot establish patch shape.
- Use [multiscale review](../../references/relief-review.md) to separate gamut, orientation, contact, micro-relief and process wear. Reuse only verified parameters from comparable finishes. Preserve dominant reference color, force direction and rest-space coverage.

## Coordinate assembly, AO and gloss

- Read [assembly verification](references/assembly-verification.md). Build a pair table and check thickness, clearance, interference and neighbor directions on a copy. Choose inspection, static dual-UV baking or equivalent native operations. Verify the exported channels. Record unclassified intersections and unchecked areas.
- Use [assembly contacts](references/assembly-contacts.md) for joints, lining, occluders and contact wear. Distinguish technical cuts, fixed fits, moving contact and suspended shelter. Share locations across both parts but separate seam root, transition, rim and fallout. Projection overlap alone cannot establish wear. Check low angles, differences, moving highlights and transfer through the backside.
- Build [roughness distribution](references/roughness-distribution.md) from orientation, exposure and history. Tune broad gradients, clusters and localized grain by material. Isolate roughness under a moving light with camera fixed, then reopen the full material in the destination. Never copy an ambiguous highlight or mask into roughness.
- Apply [surface response](references/surface-response.md) separately to intact, abraded, polished, exposed, dusty and cleaned patches. Fine scratches usually affect roughness and normals. Breach or coverage may change metallic. Distinguish primer from bare metal and reduce underlying reflection by actual dry dust coverage. Use separate masks, widths and weights.
- Follow [physical review](references/physical-review.md). Check both AO distance and midtone occlusion contrast. Default increase is 65% for each, retaining white open areas and a smooth deep limit. Let material and contact determine dust retention and near/far response. Use raw occlusion only as supporting evidence for previous layers. Keep the calibrated map available for [the separate contact adjustment](references/ao-response.md). Separate realism from age and record evidence in `surfaces`. Compare structure and deposits independently.
- After fabrication and wear layers apply [independent AO response](references/ao-response.md) only in evidenced dry seams and fold valleys, with an additional weighted peak of 0.30. Then use [detail and median protection](references/rough-detail.md) per material, part and structural region. The conditional **total** detail span is 0.50. Preserve both switches independently. Compare controls and embedded textures pixel by pixel for regional medians and AO contribution. Never overwrite earlier stages.

## Deliver and document

Use identical lens, exposure, lighting and color management for before and after. Check motion, side light, silhouette, seams, alpha, distant thumbnails and low mips as relevant. Compare every protected element. Continue correcting visible issues at their source. Inspect actual packed channels and grain normals alongside regional lit previews.

For editable delivery retain controls and resources. For runtime delivery reopen in the available target and inspect appearance and references. State any static-only limitations. Summarize visible improvements, file locations, adjustable controls and uncertainties. [Local tools](references/tools.md) cover Blender inventory, local layering, data packing and GLB or glTF bindings. Native equivalents are acceptable.
