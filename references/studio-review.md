# Three-way gallery review

Follow the [source rules](run.md). For `codex-import` the reference mesh is the imported file. Label `model-preview` images as model reference views in all panels and observations. Check placement at locked framing, color on unlit data and geometry from another angle or section.

Use [wireframe verification](wire-review.md) before delivery and [batch galleries](batch-gallery.md) for multiple sources or stages. Complete [paired decisions](dual-review.md) before modeling. Prioritize visible artwork design, manufacturing and mark placement. Document conflicting evidence and mesh artifacts. Use the gallery for review after collecting evidence.

## Inputs

Provide `original/art.jpg` or `original/art.png`, `source-models/mesh.glb` and `exports/asset.glb`. Both GLBs must be self-contained and readable without external decoders. The local generator checks external references and embeds losslessly compressed bytes using bundled scripts and Three.js. Allow enough memory for both models and use WebGL 2. Build a preview as follows, then run `finalize.py` at delivery.

```powershell
node scripts/triview.cjs PROJECT "Asset name"
node scripts/verify_triview.cjs PROJECT/exports/Review.html TEST_DIRECTORY
```

Use Playwright and Chromium, optionally setting `REVIEW_BROWSER`. `Review.html` keeps a collapsible artwork panel and two models with synchronized camera and lighting, rotation, pan, zoom, autorotation and material channels. Artwork supports cropping only. Label unavailable channels. `Compare.html` adds a single-pane switcher. Use the [two-pane viewer](turntable.md) for historical revisions.

## Camera registration

Save framing in `evidence/review-profile.json`. Without it the viewer supplies generic overview, front, side and rear. Register each whole asset to the artwork without per-part scaling. Replace example values.

```json
{"fit":"height","cloudYaw":0,"cloudOffset":[0,0,0],"currentOffset":[0,0,0],"views":[
 {"label":"Overview","target":[0,0,0],"dir":[-1,0.3,1],"span":2.5,"d":3.5,"aspect":0.8},
 {"label":"Joint","target":[0.1,0.4,0.2],"dir":[-1,0.2,1],"span":0.6,"art":[0.5,0.3,0.24]}
]}
```

- glTF is Y-up. `cloudYaw` is in degrees. Set `fit` to `height` to normalize height to 2, otherwise the longest axis determines scale. Translation offsets apply to the normalized bounding-box center of the entire model.
- `target` is the orbit center. `dir` points from target to camera. Positive `d` is distance. `span` is visible height at target depth. `aspect` is reference width divided by height. `art` contains crop center x divided by width, center y divided by height and crop height divided by height, measured from top left. Lock the wide camera first. Back-project the crop center at target depth to estimate the close-up. Keep full artwork for unmatched rear and side views.
- On the same device test near, mid and distant framing, slow rotations and tiny movements. Switch lights, shadows, clay, unlit base, roughness, metallic, AO, normals and map toggles. Identify changes tied to camera, light or model. Fit clipping planes to both boxes along the camera axis and test entering the bounds. See [depth conflicts](../modules/materials/references/coplanar.md) and [joints](../modules/materials/references/joint-visibility.md).
- Check both sides of contacts, sections and gaps. Log decisions, captures and unresolved discrepancies. Automated checks cover loading, interaction, clipping validity and script errors. Inspect images and actual geometry separately.
