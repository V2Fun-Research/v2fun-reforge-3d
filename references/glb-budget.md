# GLB byte limits, topology and delivery

## Two simultaneous limits

For each asset let M be the accepted Skill master size and V the matching imported V2Fun GLB size, both in bytes. The delivery size D must satisfy `5 × D ≤ 2 × M` and `5 × D ≤ 4 × V`. Use `min((2 * M) // 5, (4 * V) // 5)`, equivalent to 40% of M and 80% of V with integer limits. Never substitute rounded MB, batch averages, archives, viewer size or native Astra output. For converted input identify the original format, conversion and normalized GLB used. Missing or truncated references fail validation. Restart each attempt from the same master.

## Optimize a separate copy

1. Inspect scenes, image share, duplicate resources, unused space and non-image bytes. Lock the input GLB, project, gallery and `exports/asset.glb`. Use this master for pixel-level material, wire and handoff checks. Write `exports/asset.delivery.glb` separately. The delivery folder identifies both digests. Keep the original. Label master previews accurately.
2. Deduplicate identical textures with matching roles and remove padding waste losslessly first. Preserve meshes, UVs, tangents, slots, nodes, weights, animation, PBR factors and bindings. The texture pass changes image storage only. Never drop maps, normals or parts, downsample images or compress only a webpage to meet limits.
3. With Pillow 11+, allocate JPEG quality based on available bytes. Encode color at 4:4:4 and numeric data as independent RGB channels to limit cross-talk. Preserve originals for alpha, special profiles, high bit depth, conflicting uses or larger conversions. Raise individual quality floors on readback failure, then rebalance from the master. Equal dimensions do not guarantee lossless pixels. Check AO controls, zero changes outside masks and regional medians on the lossless master.
4. Reopen the intermediate from disk. Compare scene structure and all non-image bufferViews byte for byte. Decode every image, checking dimensions and channels. Default worst-channel error limits on a 0–255 scale follow below. Also inspect matched close-ups, grazing light, fine fabric, metallic transitions, AO contact, transparent edges and normal seams. Rebalance if appearance deteriorates.

| Image | Mean absolute error | P99 |
| --- | ---: | ---: |
| Base color | 5 | 26 |
| Normal | 4 | 21 |
| Other data | 4 | 23 |

5. Evaluate loop reduction as below. Run Khronos validation and import with Blender auto-execution disabled. Check counts, materials, images and actual wireframe. Record input, master and delivery SHA-256 in `evidence/glb-budget.json`. Retain encoding attempts, dimensions, errors, `delivery-validation.json` and `glb-open.log`. Read size and hash again after copying. If required mesh bytes, protected images or quality floors exceed budget, hold delivery and remove duplication upstream. Report any unmet limit.

## Compare topology per asset

Count stored triangles once per primitive across all meshes, using index count divided by three or position count divided by three for unindexed data. Report instance expansion, vertices and Blender quads separately. For matching real files require strict `A < S < V` in triangles, where A is native Astra, S is Skill delivery and V is V2Fun direct output. Never pad counts. Without native Astra, preserve geometry, optimize bytes and report the triangle interval as unverified.

Register the matching baseline with `finalize.py --project PROJECT --astra "PATH/ASTRA.glb"` or preplace it at `source-models/astra-native.glb`. Reuse this file on retries. Use another project for a changed digest. Match the gallery's Astra column to this hash. Even with `--skip-viewer`, when a native reference exists extract `exports/asset.wire.json` from `exports/asset.blend` and the master GLB. Source quads require real source edges.

Verify the scene, materials and all non-image data after encoding. Bind a temporary source-edge copy to the intermediate digest only after this check. On supported indexed static Blender GLBs, `scripts/regular_loops.py` uses NumPy to match source quads and closed loops. Select nonoverlapping low-risk bands using curvature, positional and UV interpolation error, normal direction and aspect ratio. Protect sharp edges, clearances, primary folds, openings, thin sheets, material and UV boundaries. Check that small parts sharing a mesh survive.

Remove only a few redundant complete loops. Retain geometry when no safe loop exists and counts already pass. Return to modeling or export for unreachable intervals, unreliable edges, rigs or unsupported layouts. Reopen the delivery GLB. Check matched clay, silhouettes, openings, UVs, bevel highlights, normals, assembly and close-ups. Preserve the evaluated mesh's relationship to the master Blender file. Regenerate masks after changes. Verify the delivery digest, triangles, quads and primitive flags in `asset.delivery.wire.json`. Label master and delivery separately and recapture delivery wire views.

Check `triangle_status` in `glb-budget.json`. Version 2 loop records store measured counts, original count, loops removed, retention status, shape and UV deviations and digests under `triangles`. Compare `texture_stage_geometry_identical` with `geometry_identical`. Check texture bytes, bindings, delivery cap and interval again. Byte-only reports establish no triangle interval.

## Commands

Use `scripts/finalize.py --project PROJECT --skip-viewer --batch-wire` for model-only delivery. The following standalone diagnostics do not replace finalization.

```sh
python -B scripts/glb_budget.py --project PROJECT --astra "PATH/ASTRA.glb"
python -B scripts/glb_budget.py --project PROJECT --verify
node scripts/validate.cjs PROJECT --delivery
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/glb_open_check.py -- PROJECT/exports/asset.delivery.glb
```

For standalone checks give distinct `--master`, `--reference`, `--output` and `--report` paths. With native input add `--astra` and optionally `--wire`, defaulting to the master's matching .wire.json. Omit both if no baseline exists. Tabulate master, delivery, native Astra and V2Fun sizes in decimal MB (1,000,000 bytes), triangles, savings and interval status. Use current delivery evidence.
