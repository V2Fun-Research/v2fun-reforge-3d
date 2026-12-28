# Revise materials on approved geometry

Use for approved static props, machines, drapery, padding, organic forms and assemblies. Keep originals and a full export outside the working copy. Reuse approved references, material decisions and cameras. Resume an audited project locally without reimporting or resculpting. With a lone GLB, preserve the original, diagnose on a copy and identify missing production evidence.

For occlusion or roughness work, complete clarity corrections and freeze equal-resolution controls before [AO and roughness calibration](../modules/materials/references/ao-response.md). When adding only that layer, switching it off must recover frozen roughness exactly with all other maps and layers unchanged. Check occlusion and reflections against both sources. Exclude cast shadows from stain masks.

## Identify the failing layer

Record receiving faces, material roles, visible feature width, density, lighting and permitted changes at both the artwork framing and closest delivery view. Compare clay and source wire first, then base color, normals, roughness, metallic, AO and a common light sweep. Fix camera and light across revisions.

| Observation | Action | Retest |
| --- | --- | --- |
| Clay silhouette, fit or hole differs | Keep approved geometry and flag a separate structural issue | Source mesh plus two clay directions |
| Crisp native map but blurred viewer, `texture-limit` or `drawing-buffer` | Check hardware texture limit, canvas pixels, browser zoom, filtering and color space before touching the model | Identical file and distance in independent viewer and target device |
| `collapsed-uv` | Check degeneracy, overlap and wrong UV sets. Respect locked UVs | List affected faces and maps that would require rework |
| `directional-stretch` | Increase actual slot sampling or adjust source direction while UVs are locked. Reshape islands only if allowed | Weak-axis density, seam sides and grazing views |
| `feature-density` or `display-density` | Estimate edge lengths from physical marks and displayed size separately. Rebake deficient channels or shared slots only. Reallocate by part within memory and package limits | Embedded maps on flagged parts in closest view |
| Adequate UVs but weak source | Choose a licensed source or repaint directional, masked procedural detail at physical scale | Isolate with layer-off output and distinguish sampled, procedural and unknown contributions |
| Sharp source but flat unlit export | Inspect color space, blurred masks, downsampling, denoising, compression and re-encoding | Native pixels, unlit result and regional medians at matching points |
| Sharp color but detail vanishes under reflection | Check tangent direction, unit normals, roughness variation, blending and glare | Left and right light sweeps, still and slow rotation |
| Grain, halos or sparkles | Reduce unsupported high frequencies and inspect mipmaps, anisotropy, padding and normal strength | Near, middle and far views with reversed light |

Keep yarn and fuzz aligned to rest-panel coordinates. Follow the machining axis on turned metal and separate polished friction from groove residue. Use grain, breaks and cracks for wood or stone. Preserve smooth optics, printing, clear coats and clean new surfaces. Avoid uniform sharpening, noise and enlarged defects.

## Read scale from a gallery

Stop rotation over the area and await redraw. Call `window.textureInspection(i)` on the batch, three-way or before/after page. Indices start at zero and count only 3D panes. The read-only result uses visible pane height times display scale unless a second argument supplies target pixel height. Transfer `view` to the receiver in the [close-up plan](closeups.md). Focus on the measured surface and capture each pane independently. Keep drawing-buffer supersampling separate from display scale.

- `camera.model_to_viewer` is the column-major 4×4 GLB-to-scene transform. Perspective uses `eye`, `target`, `fov_y_deg` and `projection=perspective`. For `orthographic` supply effective `height_m`. Nonuniform scaling uses the largest singular value. Direct model-space `height_mm` needs no further conversion.
- Run `python scripts/detail_budget.py PLAN BEFORE.glb BEFORE.json --viewer PANEL.json` using device evidence bound to the same GLB. Read `display` for device risks and `rebake` for affected slots, channels and proposed dimensions. Unmet targets produce a report and nonzero exit.
- Use the weakest direction across three actual maps. Metallic and roughness share one data layer. Inspect AO binding, contact and bleed independently. Recommended dimensions add 8% headroom and round up to 128 pixels. Treat these as estimates pending readback.

## Lock and verify

In an audited working copy use a separate PLAN carrying matching `zones` and `detail_regions`. Keep the frozen structural plan unchanged. The final command illustrates a requested before/after page. For model-only work replace `--before-after` with `--skip-viewer --batch-wire`.

```text
python scripts/texture_revision.py --project PROJECT lock --before APPROVED.glb --plan PLAN.json
python scripts/flow.py --project PROJECT build --only finish --blender BLENDER
python scripts/texture_revision.py --project PROJECT verify
python scripts/finalize.py --project PROJECT --blender BLENDER --before-after
```

1. Run `lock` before edits to preserve the comparison model and geometry digest. Stop geometry builds. Base repairs on `initial.diagnosis.rebake`, artwork, source measurements and device limits. Reuse good materials when geometry, UVs, recipe, maps and dependencies match. Recheck shared receivers. Preserve medians, boundaries and approved wear. For a viewer-only fault keep the model unchanged.
2. `build --only finish` checks clay and exported nodes, transforms, vertices, indices, UVs, normals, tangents and material assignments. Keep export order stable. For verified floating-point tangent drift only, use `frozen_buffers.frozen_tangents(approved, draft)` on a draft before signing. It restores approved vectors only when non-image layout and signs agree and all vector differences are at most 0.00025. Investigate other differences and leave signed output untouched.
3. `verify` compares matching physical samples on each receiver, locks, resolution and weak directions. Inspect `issues`, `changes` and `sources` in `texture-review.json`. Match source assets to application receipts. Check handmade and procedural layers separately. Sparse or absent samples cannot certify clarity. Use signal changes for visual diagnosis.
4. Preserve rejected revisions, repair the responsible step and rerun surfacing and checks. Resolve chipped edges, bleeding and misplaced patterns even when numbers pass. Finalization verifies again and prioritizes this round's approved baseline for comparison. Start subsequent work with a fresh copy and baseline. Respect redistribution limits on original materials.
