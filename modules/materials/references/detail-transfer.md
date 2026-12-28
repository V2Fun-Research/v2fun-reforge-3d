# Transferring detail by region

Use this workflow when the new design reads well overall but an earlier version has stronger texture, or when combining references, restoring marked features or correcting an overly smooth material replacement. Lock the approved appearance first. Adapt older features to the destination's structure, scale and channels.

## Assign reference roles

- Honor explicit choices per feature. Artwork or approved versions often govern color blocks, value relationships, grain direction, motif placement and broad wear. Older versions or close-ups may govern fine texture, density, strength and tooling.
- Distinguish a deliberately clean finish, stylistic omission and insufficient resolution. For the last, preserve known features compatible with the style. Accept older fine marks identified by the user as evidence. Without signs of age, retain intrinsic microstructure without inventing damage.
- Compare full matched views, then corresponding crops. Treat circles, arrows and text as location hints only. Register seams, pivots, bends or motif outlines to parts, face sets or texture regions. Account for scale and crop differences. Never project annotations, backgrounds, rendered highlights or entire screenshots onto the material.
- For each region record baseline, detail source, shapes, direction, scale, permitted channels, protected features and controls. Retain unverified rear surfaces. Isolate selected users of shared materials.

## Set visual priorities per part

For gloss or highlight work establish [per-part roughness](roughness-distribution.md) first. Keep the new large-scale gloss relationships and vary detail density along use paths.

Spatial frequency and visual importance are separate. Fine weave may be background while an equally narrow scratch attracts attention. For each visible part or continuous surface record what reads first at the preferred framing, what appears only closer and where the surface stays clean. Use separate local masks for parts sharing a slot.

| Layer | Distribution | If it dominates |
| --- | --- | --- |
| Background grain | Broad coverage at low local contrast. Suggest material and processing direction through subtle roughness, micro normals and color variation. | Check for duplicated signals between substrate and overlays. Remove duplication, then reduce color excursions or sparkling highlights. Preserve scale. |
| Secondary features | Group marks where justified. Vary density, length, hardness and continuity. Allow them to recede at distance. | Reduce area or contrast. Break uniform rings, evenly spaced parallels, bright outlines and mirrored marks. Preserve connected quiet areas. |
| Primary features | Reserve distinct profiles, paths and identifiers. Emphasize them with local contrast, a precise edge or gloss difference. | Subdue adjacent grain first. Preserve changes in intensity, fading endpoints and occlusion. Avoid global sharpening and white outlines. |

Use as many layers as the reference warrants. Preserve deliberate repetition and clean spaces. Embroidery, knots, polished contact, lettering, expression or a graphic can carry the focus without damage. Keep each component subordinate to the overall focus.

### Verify the layers

1. Give each layer separate masks and strength per surface. Adjust strength, area, sharpness and density independently. Attenuate competing grain locally while preserving continuity. Keep independent controls even with a master detail switch.
2. Enable grain, secondary features and focal features in sequence. If disabling the main layer leaves an equally prominent patch, reduce its area or contrast. If thin lines look detached from a flat surface, restore low-contrast grain, contact width and reflection changes.
3. Match crops across reference, input and final. At target size expect structure and selected focal features first, then secondary marks and grain closer. Check side light for competing grain or haloed edges. Recheck focus after assembly and keep editable layers or masks.

## Separate and rebuild signals

Group features by physical size. Retain both the long path and narrow section of a scratch. Rule out preview losses by disabling denoising, reducing blur, loading original resolution and changing side light before rebuilding.

1. **Source project, nodes or layers.** Reuse strokes, direction fields, scratch functions, polish masks, local coordinates and seeds. Drive the new substrate's response. Exclude unrelated color casts, stains, paint loss and lighting. Add only missing components when the texture already exists.
2. **Pixel-aligned maps.** Check UVs, registration, mirroring, sampling transforms, tangent basis, units and color space. Filter masked neighborhoods per part or island. Exclude labels, seams and protected faces before band separation. Remove compression, ringing, seams and accidental patterns. Set filter radius by physical size or part width when density differs.
3. **Different coordinates.** Rebake via registered geometry, ray projection or surface anchors. Convert tangent normals through a common space. Check flips, occlusion and joins. For screenshot-only input, unusable coordinates or major shape differences, redraw visible paths using stable coordinates and the target direction field. Distinguish reused and inferred features.

For aligned scalar maps use source S, baseline T, selection/contact mask M minus protected areas, and region/channel weight w. Restrict blur to the same valid region and normalize by valid weights.

```text
detail(X) = X - masked_blur(X, radius)
replace   = T + M * w * (detail(S) - detail(T))
add       = T + M * w * missing_detail(S)
```

Use replacement or an amplitude correction for overlapping bands. Add only isolated missing features. Register or redraw conflicting scales or directions before mixing. Bound mean drift in linear or log luminance, preserve hue and limit excursions. These formulas require additive scalars. Never apply them channelwise to encoded normals, entire ORM images or labels.

## Translate marks into channels

Follow [surface response](surface-response.md). Distinguish scuffing from polish, primer from conductor and deposition from later wiping. Composite in event order. Validate roughness and metalness independently.

- Establish path and coverage before cross-section. Vary widths, breaks and fades. Use actual travel or local arcs around pivots. Localize burnishing to grips and chips to contact edges. Avoid concentric full rings, white outlines and uniform scratches. Follow part, fiber, grain, panel or machining axes. Randomness should affect local shape only.
- Share positions across color, roughness, height and polish while setting widths and strength separately. Use reflection changes first for light rubbing. Add local relief and restrained contrast for cuts. Avoid baking fixed highlights. Change metalness with actual exposure or coverage. Protect print, serials, paintings, emission, transparency, occlusion and reserved areas by default.
- Add microheight before recomputing tangent normals at physical scale. With normal-only inputs decode vectors, check Y, combine slope deltas or reorient normals in a common tangent frame and normalize. Preserve the baseline outside coverage.
- Restore yarn, pile and pressure in fabric while retaining new dyes and prints. Restore pores along the new wood grain under its finish. Restore regional skin variation without disturbing makeup or stylized values. Match marks to the material.

## Compare, roll back and deliver

Disabling the detail layer must restore the approved baseline. Preserve independent aging and color controls. For flattened outputs retain baseline, weights and masks or the reproducible source project.

- Compare baseline, source and result under matching camera, exposure and color management. Prioritize identical crops of marked areas for profile, density, boundary and reflection.
- Verify large colors and priorities at normal distance and thumbnail scale. Close views should reveal requested marks. Sweep highlights for relief, shimmer, seams and polishing. For unlit or painted work prioritize strokes, borders and reduced-size stability.
- Compare luminance, roughness and normal changes in aligned interior regions. Use metrics to locate loss without maximizing energy. Fix path and coverage before strength.
- Reload actual deliverables and verify protection and bindings. Explain each source's contribution, redrawn details, editable controls and source or renderer limits.
