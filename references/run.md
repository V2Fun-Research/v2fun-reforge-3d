# Run and recover local projects

Start with a [structure plan](structure.md). Check moving chains at primary and secondary stages and supply [material choices](material-choice.md) before clay approval. `finish.py` uses the loaded base.blend. Require `evidence/release.json` from `finalize.py` for every accepted project, including batches. Preserve previous locks and recheck older work. For requested galleries follow [wire verification](wire-review.md) and [batch instructions](batch-gallery.md).

## Set paths

Codex runs the workflow. These examples use PowerShell, Python 3.10+, Pillow 11+, Node 18+ and Blender with glTF import and export. Use full interpreter paths when needed. Identify the requested assets and stages. Set `$K` to the absolute folder containing this skill's SKILL.md, `$R` to a separate asset project, `$B` to the Blender executable and `$Art` to independent artwork. Resolve module-relative commands from their own directories and direct project outputs to `$R`.

```powershell
$S = Join-Path $K 'scripts'
$Carve = Join-Path $K 'modules/sculpt'
$M = Join-Path $K 'modules/materials'
```

## Ingest supplied files

Set `$InputModel` to the supplied path and `$R` to an unused destination. Choose one command.

```powershell
# Model and independent artwork
python -B "$S/flow.py" --project "$R" ingest --mesh "$InputModel" --image "$Art" --blender "$B"
# Model only
python -B "$S/flow.py" --project "$R" ingest --mesh "$InputModel" --blender "$B"
# Folder with one model. Omit --inbox for the default inbox in the working directory
python -B "$S/flow.py" --project "$R" ingest --inbox "$Folder" --blender "$B"
```

- Prefer explicit paths. Folder mode checks only the folder and its immediate children for one model and a matching PNG or JPG alongside it. Inspect the image. If it is a map or model preview use `--mesh` without `--image`. Pass separate artwork explicitly. Process multiple assets individually with separate projects. No listener or website connection is required.
- Prefer uncompressed GLBs with embedded resources. Preserve original bytes and validate structure. Use `--sha256` for the preconversion source, `--previous` for an independent prior GLB and `--notes` for requirements. Accept only trusted FBX, OBJ packages and Blender files. Never run scripts from attachments. Keep OBJ material and texture paths relative within the package. Prefer packed Blender resources. Check channels, materials and bindings after conversion. Identify losses and conversion limitations.
- For multi-mesh .blend files use `--collection "Collection"` or repeat `--object "Object"`. Select the root collection only after checking that every object belongs to the asset. Exclude hidden props and unrelated scenes. Selection, conversion and preview run in temporary background Blender processes with automatic execution disabled. Static reference conversion offers no rig or animation guarantee.
- Inspect `source-models/mesh.glb`, `evidence/local-source.json`, `evidence/inputs.json`, `evidence/astra-brief.md` and `evidence/dispatch.json`. Preserve the input and both digests. `HANDOFF_READY` indicates prepared inputs. For modeling, dispatch Astra according to the main instructions. Python does not dispatch jobs, generate remotely or retry automatically. Report missing models.
- Resume with `python -B "$S/flow.py" --project "$R" handoff`. Verify internal copies, provenance and prior hashes. External originals may have moved. Never replace locked evidence. Changed artwork or meshes require a new project and calibration.

## Single-source projects

With `reference_kind=model-preview`, `original/art.png` derives from the model. Bind the image and observed region using `art`, `art_box` and `art_sha256`. Record a different mesh angle, clay section or independent channel and measurements in `cloud` and `cloud_view`. In `reference-pairs.json` identify shared provenance and distinguish image observations from measurements. Retain plan, shape and final checks.

Preview medians are observations only. In `tone_basis` specify unlit base color, material factors, vertex color or estimation method. Use sections or material normals for `depth_basis`. If lighting cannot be separated, choose `method=manual`, explain `limitation` and compare matched-exposure unlit materials and multi-angle geometry. Avoid independent artwork rankings and unsupported damage, decoration or structure. Give each batch item `provenance=codex-import` and its `reference_kind`. Use W to verify exported triangles. Show source wireframes only with matching records.

## Build and deliver

Follow [paired review](dual-review.md) at plan before modeling, shape before texturing and final before packaging. Default to `--skip-viewer --batch-wire` for editable project and GLB delivery with internal evidence. Remove `--skip-viewer` and follow [three-way review](studio-review.md) only for requested galleries.

Review agent-written, project-specific modeling scripts before execution. Pass the absolute project path as Blender's first argument after `--`. `rebuild.py` creates `assembly/base.blend`. `finish.py` uses it and writes `asset.blend`, `asset.glb`, `hero.png`, `reverse.png` and optional `detail.png` in `exports`. Document additional procedures in project Source notes. Avoid rerendering completed steps.

```powershell
# Complete the reference plan first
python -B "$S/flow.py" --project "$R" build --blender "$B" --only rebuild
# Review clay and record shape_sha256 and regional decisions before baking
python -B "$S/flow.py" --project "$R" build --blender "$B" --only finish
# Inspect the export and record final_check and asset_sha256
python -B "$S/finalize.py" --project "$R" --blender "$B" --skip-viewer --batch-wire
```

Use the `delivery` folder matching both master and delivery hashes. Verify `asset.delivery.glb`, `glb-budget.json`, Blender readback and Khronos results using [delivery checks](glb-budget.md). With a matching native Astra GLB pass `--astra` to enable NumPy-based closed-loop reduction using Blender edges. Enforce native Astra triangles < Skill delivery triangles < V2Fun triangles. Without it preserve geometry and flag the unchecked interval. Recapture wire images using the delivered GLB and matching updated .wire.json.

Finalization checks bindings, Khronos validation, Blender import and copied files. After confirming geometry and adjacent tangent directions, `--fix-zero-tangents` can replace isolated zero tangents from degenerate UV corners with perpendicular fallback directions, archiving the original. Repair widespread errors upstream. Requested galleries embed full GLBs by default. `--compact` needs Node sharp and affects only `Compare.html` copies. `Review.html` retains originals. For unsupported extensions skip the viewer and check the target engine. Verify compression, rigs, animation and transparency separately when present.

## Channels, assembly and real-time checks

```powershell
& $B -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$S/reference_pass.py" -- "$R/source-models/mesh.glb" "$R/evidence/cloud" --views 0 90 180 --modes color ao roughness metallic
python -B "$S/region_palette.py" "$R/evidence/zones.json" "$R/evidence/palette.json"
python -B "$S/finalize.py" --project "$R" --blender "$B" --assembly --skip-viewer --batch-wire
# Run the following line only for a requested gallery that has been generated
# node "$S/verify_viewer.cjs" "$R" --assembly --color
```

Repeat `reference_pass.py` on the result, matching `--center`, `--size`, `--pitch` and `--roll`. Mark missing channels unknown. In `zones.json` use paths relative to the configuration and manually aligned midtone boxes. Supply artwork hue weight and estimated intrinsic value. Avoid deriving reflectance directly from lit pixels.

```json
{"sources":{"art":"../original/art.png","cloud":"cloud-color-0.png"},"regions":{"Finish":{"case":"visible","art_weight":0.8,"diffuse_value_srgb":110,"boxes":{"art":[[20,20,60,60]],"cloud":[[30,30,65,65]]},"intent":"Match the same exposed surface"}}}
```

Treat the palette as a hue estimate. For `visible` give artwork more than half the weight. For `conflict` use artwork only. Document estimates for `hidden`. Use Pillow and NumPy for sampling. Follow [assembly verification](../modules/materials/references/assembly-verification.md) to produce Textures and Color. Adapt checks for other pipelines. Only pass `--assembly` or `--color` with corresponding data. Viewer checks use Playwright, sharp and Chromium, optionally via `REVIEW_BROWSER`. Inspect `evidence/viewer-test.json`, individual channels and the interactive model. Identify Three.js as the real-time target when none is specified.

## Dependencies and surfaces

The V2Fun client and task ledger derive from V2Fun Team's v2fun-ai-3d under its [MIT license](V2Fun-LICENSE.txt). Bundled components include [Three.js r180](../assets/three/LICENSE), [Khronos glTF Validator 2.0.0-dev.3.10](../assets/validator/LICENSE) and [third-party notices](../assets/validator/NOTICES). Material assets reside in `modules/materials/assets`.

Use [surface recipes](../modules/materials/references/surface-library.md) to write matching records and Color. Preserve original Textures. Bind BaseColor, ORM and OpenGL tangent normals by verified material name in `finish.py` following [surface integration](../modules/materials/references/pigment-normal.md). Match realism to the artwork. Prefer installed module scripts. If copying helpers include matching versions of `assembly_ao.py`, `assembly_check.py` and `surface_fields.py`. Save controls and readback using [channel review](../modules/materials/references/physical-review.md). Rerun `check_response.py` before page generation. `Compare.html` supports three occlusion and two structure settings. Disable structure and dust for source roughness. Disabling color layers restores base and contact color only. Load the prior GLB for an absolute ORM comparison.
