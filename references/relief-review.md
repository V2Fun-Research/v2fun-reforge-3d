# Diagnose and restore surface detail

Use this workflow for static local assets. Confirm artwork, mesh, parts, intended use and scale. Resolve geometry during sculpting and carry the same spatial anchors into surfacing and exported readback. Honor a texture-only lock by skipping geometry edits. Check occlusion, process and scale even without usable reference materials. Claim external reuse only for applied assets.

## Locate the fault

Mark color blocks, texture boundaries, quiet areas, tonal turns and wear endpoints on the artwork. Use front, side, oblique and unlit mesh views to verify thickness, gaps, occlusion and fiber direction. Prioritize visible artwork. Mark uncertainty in hidden areas. For each region record part, material, process, direction, scale, protected area, close-up camera and reason for change.

| Symptom | Investigate | Retest |
| --- | --- | --- |
| Straight fold valleys or unchanged clay silhouette | Thickness, bevels, anchors, compression and mesh density | Front and back side-lit clay shows loading or damage while shape and clearance remain aligned |
| Rust follows the bevel UV strip | Convex edge detection, rest coordinates, physical scale and atlas resolution | Irregular patches cross actual edges onto adjacent surfaces. Planar diagonals stay clean. |
| Overall hue matches but the close-up looks flat | Tonal spread, local color differences, grain, process scratches and highlight width | Compare multiple scales within one material. Preserve quiet zones and dominant median. |
| Color detail looks printed as light moves | Tangents, slope, short-wave height, roughness response and effective density | Trace the same groove floor, shoulder and polishing direction through normals, roughness and grazing light |
| Under-straps, joints and valleys are blank or black | Contact, penetration, ray bias, radius and color space | Inspect actual ORM.R, separating fixed from moving surfaces and preserving open areas and shadow detail |
| Flicker or texture locked to the screen | Coplanarity, clipping planes, seams, normal direction and duplicated AO | Rotate at normal and grazing incidence. Disable normals and AO independently and reload the GLB. |

Correct secondary forms and scale before relief. Preserve clean paint, polished surfaces, glass, optics, emission and markings. Avoid maximizing contrast as an end in itself.

## 1. Local geometry

Work on a copy of the approved primary and secondary forms. Identify bevels, steps and doubled fabric that affect silhouette, negative space or assembly. Use `local_support.py` and `sculpt_surface_pass.py` under `modules/sculpt/scripts` on editable static meshes. Keep originals. Adapt rigs, shape keys, unapplied modifiers, shared data and unsupported attributes separately.

- **Hard surfaces.** Select supported, accessible convex edges. Exclude flat triangle diagonals, recessed dark seams, inter-part boundaries and UV artifacts. `facet` cuts a local corner, `dent` produces a depression and shallow shoulder and `split` needs a fiber `axis`. Set length, width, depth and raised lips from loading and material. Distinguish designed bevels from impact. Put fine scratches in height and normals. Change geometry for damage that alters outline or openings.
- **Fabric.** Locate anchors, hanging folds, compressed edges and release points. Vary the length, width and convergence of secondary folds. Protect seams, frames, straps and clamps. Displace both sides of a doubled panel in the same direction with shared rest coordinates. `pattern.attribute` is POINT / FLOAT_VECTOR. Its first two coordinates locate the pattern and the third stores seam distance, scaled by `to_mm`. On a simple unfolded panel use orthogonal `plane` axes and an outward `out`. Each `paths` row gives fixed end, release end, width, signed amplitude and optionally bow, skew and side asymmetry. Fade both ends. Bound amplitude by thickness, loading, movement allowance and surface clearance. Check dynamic collisions separately.
- **Local support.** Enable `support` only for undersampled geometry needed by the silhouette. Refine confirmed convex borders, splitting shared edges on both sides while locking protected caps and boundaries. Start `pitch_mm` around one quarter to one third of the feature radius. Avoid new topology below output resolution. Compare minimum triangle altitude, UV islands, seams, source wire and runtime budget. For a locked low mesh refine only the high mesh, then bake and verify the difference.
- **Space.** `zones` contain centers and half-extents in world millimeters plus positive feather ratios up to 1. `centers_mm` supplies projected anchors. `pin_mm` preserves a neighbor clearance. Recalculate dimensions, directions, materials, anchors and budgets for the actual asset.

```json
{
  "schema": "metric-strokes-v1",
  "source_sha256": "SHA-256 of inspected input blend",
  "parts": {
    "Shell": {
      "material": "Painted die casting",
      "observation": "Intermittent corner chips, shallow cuts supported by oblique clay. Protect mounting holes.",
      "mode": "impact", "profile": "facet", "events": 4, "seed": 71,
      "radius_mm": 3.2, "depth": 0.11, "pin_mm": 0.2, "scratch": 0.18,
      "zones": [[[12, 32, 90], [27, 21, 30], 0.26]],
      "support": {"view":[0.52,-1,0.36],"turn":0.09,"centers":3,
        "pitch_mm":0.9,"reach":1.3,"budget":1600,"rationale":"Outer edge is undersampled."}
    },
    "Panel": {
      "material": "Heavy fabric",
      "observation": "Clip compresses fabric. Diagonal fold relaxes downward. Hold seam fixed.",
      "mode": "drape", "pin_mm": 0.8, "limit_mm": 6,
      "pattern": {"plane":[[1,0,0],[0,0,1]],"out":[0,-1,0]},
      "paths": [[[27,87],[-9,18],9,4,6],[[25,77],[1,42],6,-2,2]]
    }
  }
}
```

From the project folder set `$K` to the skill root and `$Blender` to its executable. Use the clean `assembly/before.blend`. For refinement save the recipe in `evidence/local-support.json` and run in sequence. For external loop UVs append input and new output NPZ paths to the first command. Without refinement remove all `support` fields, save `evidence/metric-strokes.json` directly and run only the second command on `assembly/before.blend`.

```powershell
& $Blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$K/modules/sculpt/scripts/local_support.py" -- assembly/before.blend evidence/local-support.json assembly/supported.blend evidence/local-support-result.json evidence/metric-strokes.json
& $Blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$K/modules/sculpt/scripts/sculpt_surface_pass.py" -- assembly/supported.blend evidence/metric-strokes.json assembly/trial.blend evidence/metric-strokes-result.json
```

Keep `RestPos`, `ImpactHeight` and `FoldHeight`. Review inversions, self-intersections, part collisions, silhouette, fit, thickness, tangents and UV readback. If needed, restart from the clean copy with a smaller region or repaired supports. After approval register the same candidate as `assembly/base.blend` or `assembly/high.blend` and update structural checks, atlases and shape locks. Regenerate records after any byte change. Never edit digests manually.

### Sculpt readback

`sculpt_surface_pass.py` reloads the saved scene and writes `evidence/sculpt-continuity.json`. Compare the refined starting grid to the sculpted result for vertex and corner correspondence, face materials, every UV layer, triangulation, area and facing. Reject intersections between nonadjacent faces of one shell and investigate new contacts across distinct shells. Keep existing shell contacts in the record for separate assembly and cross-object checks. Measure motion clearance independently.

For independent recomputation pass `stroke_continuity.py` the reviewed pre-stroke mesh, trial sculpt, `metric-strokes-result.json` and a new diagnostic JSON destination in that order.

## 2. Sample materials

Preserve base decisions in `material-choice.json`, unlit calibration and protection. Select licensed candidates by process, grain direction and size. Verify CC0 records and all image hashes. For supplemental layers write `evidence/relief-plan.json`. One source per slot can cover several objects or patches. Split distinct processes by slot or use explicit primary-material regions. List receivers when protected parts share a slot.

### Find comparable samples

`modules/materials/assets/exemplar-index.json` indexes 135 PBR sets with all three primary images. Use the other 12 effects as masks only. Narrow candidates using artwork, clay, physical scale and load direction. Rank by measured similarity, then compare whether color and relief represent the same physical process and trial the material on a local receiver.

```powershell
$Index = "$K/modules/materials/scripts/exemplar_index.py"
python -B $Index --summary
python -B $Index --group Leather --like Leather001 --limit 3
python -B $Index --group Metal --group PaintedMetal --meso .13 --fine .06 --slope .085 --roughness-sd .07 --limit 4
```

`--like` excludes the named source from its results. Repeat `--candidate` for a restricted set or `--exclude` to remove unsuitable entries. Supply only measured parameters. Groups accept catalog categories or English group names. Distance supports selection only. Replace the example values.

| Parameter | Interpretation |
| --- | --- |
| macro / meso / fine | RMS of low-, middle- and high-frequency mean-removed log luminance for broad discoloration, mottling and grain |
| roughness / roughness-sd | Source roughness median and standard deviation. Transfer local variation and recenter per destination region. |
| slope | RMS of slope residuals decoded from tangent normals, controlling grain strength |
| correlation | Luminance versus roughness residual correlation. Brightness alone cannot identify metallic or specular material. |

Use the index for discovery. Verify originals, licensing and actual channels on every run and resample originals for baking. After source, catalog or extractor changes use the same Blender version and a new output file. Run `& $Blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P $Index -- --build $NewJson`, then `python -B $Index --index $NewJson --summary` before distribution. Use `replay_relief.py` for production feature readback.

### Local recipe

```json
{
  "schema": "exemplar-relief-v1",
  "slots": {
    "Lacquer": {
      "family": "coated", "source": "Metal059C", "seed": 523,
      "objects": ["Shell"], "amount": 0.7, "period_mm": 180,
      "axis": [0, 0, 1], "aspect": 1.3, "edge_mm": 1.2,
      "evidence": "Exterior paint shows fine grain and scuffs along the long edge. Preserve the inner bore finish.",
      "tracks_mm": [0.2, 9.6], "track_note": "Grouped scuffs along the long axis of the shell.",
      "patches": [
        {"object": "Shell","mode": "rub","center_mm": [12, 32, 90],
         "radii_mm": [26, 19, 51],"strength": 0.8,"evidence": "Grip area is lighter and polished."}
      ]
    }
  }
}
```

- Families `coated`, `alloy`, `patina`, `rubber`, `hide`, `woven`, `timber` and `stone` respond differently to dye, hue variation, gloss, normal slope and pore height. `amount` sets strength, `period_mm` and `aspect` set scale and stretch, `axis` follows rest space and `seed` stays fixed across tiles and views. Use physical convex-edge distance in `edge_mm`. Enable `expose_metal` with `substrate_note` only for verified exposed metal beneath broken paint. Deposits reduce metallic response. Bare wood and cloth stay dielectric.
- Locate `fade`, `deposit` and `rub` in `patches` using rest-space center and three radii in millimeters. Establish direction and extent before adding broken grain boundaries. Use `tracks_mm` width and length only for visible scuffs. Handle loose fabric fibers separately from metallic grooves. For features below two or three effective texels increase local density or aggregate into gloss statistics to avoid sparkle.
- Separate linear color into three luminance bands and local hue deviations. Keep spatially corresponding roughness variation and normal slopes. Share anchors while assigning independent signs and strengths. Combine or exclude groove floors, raised lips, exposure, oxide, dust and polishing by mechanism. Project continuously across seams and bevels in rest space, then calibrate valid regional medians. Reject compression blocks and lighting as damage evidence. Add no unsupported stains or marks.

## 3. Integrate with baking

In `assembly/finish.py` put `modules/materials/scripts` on the module path. Collect scene records in one instance. Supply surfaces rasterized from the actual atlas. Screenshots cannot establish ray hits or PBR values.

```python
from exemplar_pass import Pass
from ao_response import apply
import metric_visibility
layer = Pass(project_dir)
# Covered atlas texels, geometric normals and distances in metres
occ, counts = metric_visibility.sample(
    bvh.ray_cast, p, face_n, px, size, owner, pitch,
    radius=radius_m, nrays=ray_count, bias=bias_m, stride=stride)
near, wide = 1.0 - occ.T
# In the receiver loop, after primary shade and contact classification
layer.process(sample)
opts = dict(profile=sample.profile, protect=sample.protect,
            fixed=fixed, sliding=sliding, fold=getattr(sample, 'fold_support', 0.),
            art=emphasis, confidence=confidence)
result = apply(sample.ao, sample.rough, near[ix], wide[ix], residue=residue, **opts)
layer.compare_ao(sample, sample.ao, near[ix], wide[ix], result.ao, **opts)
# Save contact endpoints, then assign result.ao, result.roughness.
# Collect sample.micro in rough_capture.Capture. Bake only once.
# After calibration, tangent-space normal composition and GLB export
layer.finish(project_dir / 'exports' / 'asset.glb')
```

1. `px` holds unique flattened valid texel indices in a square atlas. `owner` identifies parts and `pitch` is physical length per texel. Sample the complete assembly BVH. `sample` returns two occlusion columns. Their complements are near and far visibility. With `tree`, `atlas`, `tri`, `areas`, `owner` and `span` use `metric_visibility.ambient` for direct near, far and baseline AO. Use geometric normals and scaled bias. Retrace part boundaries, opposed faces, thickness changes and sharp occlusion gradients. Try `stride=1` in narrow seams. Avoid baking temporary contacts into moving parts.
2. Supply exact `obj` and `mat` names, Blender mesh `part.obj`, world vertices `part.p`, three local indices `vertices`, barycentric `weights`, rest `p`, current `world` and unit outward `n`. `color` and `relief` are N×3 linear RGB and world tangent-plane slopes. `height` uses meters. `rough`, `metal`, `ao`, `ao_raw` and `protect` each have N floats. Use far visibility for `ao_raw`, material family for `profile`, moving friction for `turning` and confirmed contact for `proximity`. After base and residue work call `process` and write back color, metallic, height, slope and `micro` gloss. Exclude protected graphics from recentering and cross-layer blur.
3. [AO and gloss](../modules/materials/references/ao-response.md) use both visibility ranges, artwork confidence, material black floor, contact and valleys. `depth_gain=0.78` is a bounded response. Set zero to disable enhancement on the same mesh. Leave open faces, protected markings and blank pixels untouched. Keep AO out of base color and avoid repeating preview AO in indirect light. Weight roughness only at supported dry contacts and folds. Retain the independent `contact_lift=0.30` cap and opposing polish for moving surfaces.
4. Follow [detail controls and median capture](../modules/materials/references/rough-detail.md). Include `micro` once. Save contact endpoints before locking material, object and region medians. Never add `candidate_g` twice. Supported within-region variation may span about 0.50. Differentiate high frequencies in physical units, combine with base slopes, transform to final tangent space and normalize.
5. Verify source textures, recipe and shape before `flow.py build --only finish` and usage afterward. Run `python scripts/relief_gate.py PROJECT --register` for a separate registration check. `finalize.py` re-extracts parameters with matching Blender and checks digests, sources and results. `cc0-usage.json` must exactly cover the union of base, overlay and active parameter sources. Reject empty patches, missing receivers, wrong projects, unlicensed assets and unapplied plans.

## 4. Read back and repair

Use [camera sampling](visible-texels.md) to record first-hit surfaces, visible samples and weakest directions for every priority part. For resolution or UV changes compare matched images and channels at the same physical scale before interpreting texel differences.

Before baking a custom atlas, define an independent control path. Freeze mesh, UVs, samples, seeds and original material layers. Retain complete ORM, color and normals without response or detail modulation. Rebuild missing controls from frozen sources. Avoid deriving controls from finished pixels or substituting different geometry. Distinguish saved single-bake endpoints from independent rebakes.

Keep the frozen previous project. With ORM, color, tangent normals and part routing on both versions run the following.

```powershell
python -B "$K/modules/materials/scripts/compare_surface_response.py" $Previous $Current $NewJson
```

- Decode embedded images and verify binding and signatures. Compare valid same-part, same-zone pairs at 1, 4 and 12 texels. Track x and y independently, skipping only a direction crossing empty space, a part or a region. `nx` and `ny` count valid pairs. Compare distributions across distinct atlases. Remeasure at common scale and camera if density, UV sets, material names or viewpoints changed. `check_noise_only_*` flags disproportionate grain, `check_lost_scales_*` reduced medium contrast and `sparse_long_runs` insufficient long spans. Inspect corresponding close-ups. For `changed_shader_factors` check color, AO, metallic, roughness and normal strength beyond textures.
- Compare artwork, V2Fun, previous and current alongside the independent native Astra baseline when available. Examine clay silhouette and compression, matched PBR, unlit color, actual ORM.R/G/B, normals, wire and side-lit macro. Flag absent bound AO. Label temporary geometric AO separately.
- Distinguish whole-version comparisons, which allow geometry changes, from `relief-result.json` `visibility`, which switches enhancement off on the same new samples. `shadow_count` counts previous codes 61–229. Divide `shadow_before` or `shadow_after` by `255 × shadow_count` for mean visibility. Mark zero count unsampled. Require `open_changed` to equal zero. For angle-dependent dark streaks inspect coplanarity and UVs first. For persistent darkness inspect duplicate occlusion, intersections, scale, material floors and gain.
- If contrast rises without clearer material direction, change source, rotate projection or narrow coverage. Correct patch extent before color. Break repetitive scratches into varied clusters, preserving selected bright shoulders. For parallel-looking wrinkles revisit anchors, main folds and clearance. Correct the largest differences first and repeat clay and export checks for all affected parts.

## Methods and limits

The following sources inform design and evaluation. Local implementations use project-specific defaults. These references contribute no bundled research illustrations, code or new textures.

- [Jimenez et al., Practical Realtime Strategies for Accurate Indirect Occlusion](https://www.activision.com/cdn/research/PracticalRealtimeStrategiesTRfinal.pdf) discusses indirect occlusion and multiple scattering. This workflow uses two-distance offline BVH visibility and material floors without full multibounce transport or screen-space GTAO.
- [Hu et al., An Inverse Procedural Modeling Pipeline for SVBRDF Maps](https://graphics.cs.yale.edu/sites/default/files/ipmm_preprint.pdf) informs regional and frequency decomposition. This workflow samples registered material channels and places structural wear separately.
- [Exemplar-based Worn Edges](https://j3l7h.de/publications/wornedges_web.pdf) informs irregular wear clusters on supported convex edges interspersed with intact sections.
- [Bosch et al., A Physically-Based Model for Rendering Realistic Scratches](https://www.cs.jhu.edu/~misha/ReadingSeminar/Papers/Bosch04.pdf) relates cross-section to reflection. The local method approximates shouldered grooves with separate height, normals and gloss without microscopic path integration.
- [Bridson et al., Simulation of Clothing with Folds and Wrinkles](https://graphics.stanford.edu/papers/cloth2003/) and [Müller and Chentanez, Wrinkle Meshes](https://matthias-research.github.io/pages/publications/wrinkleMeshes.pdf) inform bending, contact and secondary folds. Local sculpting uses fixed and release ends, asymmetry and clearance in a static pose.
- [Narain et al., Adaptive Anisotropic Remeshing for Cloth Simulation](https://graphics.berkeley.edu/papers/Narain-AAR-2012-11/Narain-AAR-2012-11.pdf) and [Rivara, Longest-edge algorithms](https://repositorio.uchile.cl/bitstream/2250/127015/1/Longest-edge-algorithms-for-size-optimal-refinement-of-triangulations.pdf) inform local sampling. Constrained adjacent edge splits preserve seams without dynamic cloth simulation.
- [Khronos glTF 2.0](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#additional-textures-occlusion) specifies linear red for occlusion. Verify actual AO binding and strength separately from green roughness and blue metallic.
