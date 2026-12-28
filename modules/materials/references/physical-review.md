# Verifying geometry, occlusion and surface response

Use [assembly execution](assembly-verification.md) and [surface selection](surface-library.md). Inspect geometry, unlit BaseColor, isolated AO, roughness, metalness, normals and final shading in sequence. Hold camera, exposure, sampling and import settings constant. Identify unlabeled channels before interpreting them. White edges in grayscale do not establish that a map is AO.

## Locate the effect by geometry and choose the response by finish

| Evidence | Possible response | Cross-check |
| --- | --- | --- |
| Exposed upward shelves and groove rims | Patchy fine dust with internal variation and broken edges where dust is available | Clean or wiped surfaces may remain unchanged |
| Covered, recessed or downward faces | Strong occlusion with little direct fallout | Inspect overhead paths, side openings and existing deposits separately |
| Fixed compressed edges and wrapping | Flattening may polish, raising fibers may roughen. Evaluate both sides separately. | Vary root, transition and lip. Avoid uniform white bands. |
| Convex edges, grips and moving contacts | Burnishing, abrasion and dust removal | Verify material and travel. Specular brightness alone is insufficient. |
| Corners, bends and valleys | Verify shape and AO before changing gloss for stress or differing finishes | A continuous coating remains the same material across a bevel |
| Oil, heavy dust, exposure and oxidation | Rebuild roughness, metal coverage and color for the outermost medium | Follow [surface state](surface-response.md) across channels |

Read grain, weave, broken edges, tooling, reflection width and clean areas from artwork. `realism` (0–1) controls naturalistic detail. Use target size to select usable frequency bands. Low settings retain broad relationships, middle settings add groups and high values allow localized breaks and microvariation. New realistic objects may be pristine. Set `dust` to 0 to disable thin dust. Model distinct powder boundaries and depth as a separate overlay. Avoid inferring surface state from glare, white balance, grayscale display or mask previews alone.

## Enable in a static assembly plan

Add these fields to an existing `groups` and `relations` plan. Replace `support` and all illustrative parameters using evidence. Evaluate each important part separately. For unchanged parts document the reason and use zero delta. The example implies no global dust requirement.

```json
{
 "occlusion":{"range":1.65,"contrast":1.65,"knee":0.6,"limit":0.955},
 "up":[0,0,1],"seed":379,"realism":0.8,
 "surfaces":[{"group":"support","evidence":"Dry powder on the exposed ledge, polished shoulder, dusty recess.",
  "shelf":0.025,"recess":0.067,"convex":-0.039,
  "dust":0.16,"wipe":0.9,"stick":0.08,"scale":0.064}]
}
```

- Verify units, gravity-opposing `up`, final pose and normals. Record baseline near radius from joint and fold widths and far radius from cover clearances. Default grading retraces both at 1.65×. Blend visibility V by near and far weights. Compute `D = ao_strength × (1 − V)` then multiply by 1.65. Values up to 0.6 respond proportionally. Higher values approach 0.955 exponentially, retaining dark detail. Open areas remain white. Set `range` and `contrast` both to 1 for original falloff. Report any estimated baselines. Radius gain cannot predict screen coverage.
- Existing roughness layers read original visibility. After composition only the [reversible correction](ao-response.md) reads final AO. Require evidence from structure, contact, dust or approved previous edits to change G. Keep AO out of color. Determine signs separately for `shelf`, `recess` and `convex`. Signed deltas default to zero and magnitude is limited to 0.35. Adjacent edges and normals estimate shape, so inspect topology and hard-edge splits. Limit seams by 3D distance and opposing normals. Vary transitions continuously in assembly space and compress near channel limits to prevent white outlines.
- Thin dust uses one upward and four inclined accessibility rays plus facing, concavity, three scales of variation and wipe suppression. `dust` is roughness amplitude (0–0.42), independent of thickness. `stick` controls side adhesion and `wipe` controls removal (both 0–1). `scale` gives dominant variation size relative to the longest assembly span and must be positive and at most 2. Adjust `richness` and `seed` by group. Leave additional clean area near wipes. Match at most one `surfaces` entry per object. Omit legacy `exposure` on matched objects. Without `surfaces` keep the original contact correction. Evaluate moving parts across poses or in-engine. This approximation cannot reconstruct history, airflow, fluids or loads.
- Follow [pigment and normal integration](pigment-normal.md) to combine normal vectors and separate film from staining. Preserve original texture foundations. Connect the updated ORM alongside color. Protect labels and alpha. Inspect body, liner, narrow edges, fixed parts and rubbing parts individually. Add samples in dark cavities, dense rolled edges and large face centers. Correct normals, sampling or contact settings before rebaking. AO should stay fixed as lights move.

## Before delivery

1. Read comparison maps as linear data. `Textures/AOCompare.png` RGB stores original AO, extended range alone and final grading. `RoughCompare.png` stores source roughness, contact plus structure and final G. `AOLayer.png` stores enhanced pre-grade AO, complete previous G and current response support. Bind only `AssemblyORM.png` as final shared AO, roughness and metalness. Use `check_response.py` for GLB pixels and switch behavior.
2. Run `python -B scripts/audit_occlusion.py ASSET/Textures audit.json`. Check radii, actual unsaturated gain, open regions, clipping and flatness. Report missing midtone samples as unverified gain. Atlas counts include padding. Measure projected coverage separately with fixed camera and background excluded. Repair failed checks, false contact, crossed channels, saturated outlines, penetration, stale shading and scale-dependent distortions.
3. In the parent skill append `--controls ASSET/Textures --modes ao_base ao_range ao_pre_grade ao rough_base rough_structure rough_isolated ao_support roughness metallic color` to `reference_pass.py`. Match UVs and camera. Inspect near, middle and distant views for island orientation, mirroring, dilation, low mip bleed and normal shimmer. Brighter roughness means rougher.
4. Sweep broad and narrow reflections in the target engine. Compare baked and realtime AO with environment lighting enabled and disabled for double darkening. Log color spaces, ORM bindings, AO strength, tangent convention, compression and mip settings. Confirm support for layered paint, transparency or anisotropy. Document omissions when only one view or numerical checks were available.
