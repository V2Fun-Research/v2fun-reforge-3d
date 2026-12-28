# Batch galleries and wireframe checks

For a native-model comparison, follow the [four-panel review](scorecard.md) and supply real `v2fun`, `astra` and `full` GLBs. Complete [structural review](structure.md) and [finalization](run.md) for each project with `finalize.py --skip-viewer --batch-wire`. Keep the source meshes, project and `evidence/release.json`. Use `--projects projects.json` for delivery. Map IDs to project folders relative to the mapping file, e.g. `{"model_1":"jobs/model_1"}`. Use `category/ID` for duplicate IDs. The builder checks artwork, reference and final GLBs against the evidence. Keep independent provenance for intermediate versions. Without mappings, deliver only an unverified preview. A template or copied output cannot substitute for item-level checks.

Follow the [source rules](run.md). For `codex-import`, the reference is the imported model. For `model-preview`, label the first column and observations as a model reference view. Use a fixed camera, unlit channels and a second view or section. Copy `provenance` and `reference_kind` from each project's `evidence/inputs.json` into its manifest item. Keep `art` and `stages.v2fun` as local paths.

## Prepare and build

Read the [wireframe requirements](wire-review.md). Use the [gallery builder](../scripts/batch_gallery/build_gallery.py) and [offline verifier](../scripts/batch_gallery/verify_wire.cjs). In a dedicated output folder place the references, self-contained static triangle GLBs, optional matched stills and close-ups. Write UTF-8 `manifest.json` there with relative paths.

```json
{
  "labels": {"v2fun": "V2Fun source", "full": "Astra rebuild and refinement"},
  "items": [
    {
      "id": "A01", "category": "Props", "name": "Example", "art": "A01/art.png",
      "stages": {
        "v2fun": {"glb": "A01/raw/A01.glb", "image": "A01/raw/main.png"},
        "full": {"glb": "A01/final/A01.glb", "image": "A01/final/main.png"}
      }
    }
  ]
}
```

Each `category` and `id` pair must be unique. Columns follow `labels`, then any unlisted stages. Omit labels or supply custom stages as needed. The standard five are `v2fun`, `astra`, `sculpt`, `material` and `full`. Stages can include `zoom`, `seconds`, `tokens` and `credits`. Count only the incremental cost of that stage. Stages without stills start in 3D.

For a common view, set `camera.eye` and `camera.target` as triples and `fov` in vertical degrees. Each stage may have a whole-model `transform` in glTF Y-up coordinates, 16 numbers in column-major order. Without a camera or transform, separate bounding-box centering cannot establish registration. Match stills and close-ups before building.

From the skill root use Python 3.10+. Pillow is optional for basic gallery assembly. Enabling `rough_layers` for four-way roughness comparisons requires NumPy, Pillow and verified dedicated UV0 textures. Substitute your output folder for `ROOT`. The builder finds Blender via `REVIEW_BLENDER` or PATH to extract missing wire data from an adjacent matching .blend. For a separate project use the first command and keep the matching `.wire.json` next to its GLB. Re-extract on every source or export change. Isolate stale records before retrying or falling back to GLB-only mode.

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/wire_source.py -- ROOT/A01/final/A01.blend ROOT/A01/final/A01.glb ROOT/A01/final/A01.wire.json
python scripts/batch_gallery/build_gallery.py ROOT --projects projects.json
node scripts/batch_gallery/verify_wire.cjs ROOT
```

`--topology INDEX.json` accepts verified records keyed by lowercase GLB SHA-256. Index matches take precedence. Verify the export digest, triangle count, per-primitive edge masks, source polygon side counts and source digest when a matching .blend is present. Investigate unexpected counts, version drift and export settings. Where correspondence fails, show GLB triangles and state why. Never infer quads by joining adjacent triangles.

## Delivery checks

Use Node, resolvable Playwright and Chromium for the verifier and optional `--screenshots`. Override the browser via `REVIEW_BROWSER`. Screenshots require matched stills for all stages and separate folders for each reference group. The [screenshot script](../scripts/batch_gallery/screenshots.cjs) saves a PNG comparing the models from the same angle in each folder. Test W switching at fixed framing, source and GLB labels, quad or triangle counts, clay and material overlays, line width, synchronized rotation, close-ups, occlusion and seams. Keep the artwork 2D. GLB vertices count splits. Evaluated Blender counts include modifiers.

Open `Review.html` in a browser with WebGL 2 and DecompressionStream, or use `?view=wire#A01`. Preserve relative paths for `Review.assets`, references, stills and GLBs. Include only assets from this build.

With four real model versions, set `labels` and `stages` to `v2fun`, `astra`, `previous` and `full`. Provide the actual previous revision, matching stills and transform. Bind each model to its own wire record. The lower-left panel defaults to previous and switches to native with `?compare=astra`. Use `?view=live` for 3D. The three-model workflow is unchanged. Read AO from the bound occlusion texture and flag missing maps. Identify temporary geometry AO separately. Compare slots and matched close-ups using [surface review](relief-review.md).

## Close-ups and lighting

Record the original aspect ratio in `cameraAspect`. An optional shared `closeup` uses the same camera schema plus `aspect`. Replace these sample values with measured camera data.

```json
{"camera":{"eye":[0,1,4],"target":[0,1,0],"fov":24},"cameraAspect":1.25,"closeup":{"eye":[0,1.3,4],"target":[0,1.3,0],"fov":9,"aspect":1.2}}
```

In synchronized 3D, switch the close-up between PBR, clay and individual channels. In PBR, disable key and rim lights with ambient-only mode. Toggle texture AO between its loaded strength and zero, checking contacts, vertical surfaces and folds. These switches affect preview only. Verify raw AO is unchanged and reset restores the original view. Check the AO-linked roughness layer independently of texture AO.
