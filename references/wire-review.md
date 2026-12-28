# Source wireframe and exported triangle checks

## Viewer requirements

Keep a visible wire control and W shortcut in each 3D viewer. The artwork stays static. Share camera, light and part transforms across 3D panels. Retain pan, rotation, zoom, reset and existing channels. Use adjustable dark lines on clay and light lines on material. Preserve camera state across toggles and source changes.

Prefer verified source topology. Show original triangle, quad and n-gon boundaries and label evaluated meshes. Show additional diagonals only in GLB triangle mode. Distinguish vertices, faces, quads and exported triangles. GLB vertices can split at UV, normal and material boundaries. Count shared source data once. Leave geometry unchanged.

Check previous, imported and branch versions separately. When only the GLB is available, label and show actual triangles. Never reconstruct source quads from coplanarity, angle or adjacency. Stills and maps do not establish topology. Gallery-only requests require no retopology or generation orders.

## Extract and verify

Keep matched .blend and final .glb files for each stage. Preserve editable polygons separately from triangulated exports. Recheck after any vertex reorder, UV change, modifier application or re-export.

1. [Finalization](../scripts/finalize.py) extracts `exports/asset.wire.json` for requested viewers and embeds it in `Review.html` and `Compare.html`. `--before-after` also covers `BeforeAfter.html`. When registering previous GLBs keep the matching adjacent .blend or verified .wire.json. The three standalone Node builders search for matching files. Set `REVIEW_BLENDER` if Blender is outside PATH.
2. [Extraction](../scripts/wire_source.py) checks objects, material groups, local coordinates, triangle order and corners. Compare the original mesh first, then evaluated geometry for modifier discrepancies. Record within-polygon adjacency for all three edges. Bind source and GLB via SHA-256 and verify edge, face, primitive and mask counts. This path supports static models without skins, animation or shape keys.
3. [Single-project viewers](../scripts/wire.cjs) and [batch pages](batch-gallery.md) embed matching records. Recipients need no Blender installation. If an expected source falls back to triangles, inspect `evidence/wire.log`, versions, names, modifiers, slots and export order. Isolate stale files and retry. If unresolved document affected versions and display only actual exported edges. Mark source topology unverified.
4. Custom layouts must preserve all stages, geometry, provenance, counts, clay and material options, adjustable width and linked cameras. Prefer the batch template. Static reports should include matched images and a 3D entry point.

## Commands and acceptance

Run from the skill root with matching source and export. Save the wire record beside the GLB using the same stem. Use Node, Playwright and Chromium, optionally via `REVIEW_BROWSER`.

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/wire_source.py -- model.blend model.glb model.wire.json
node scripts/verify_wire.cjs PROJECT/exports/Review.html PROJECT/evidence/wire --require-source
node scripts/verify_wire.cjs PROJECT/exports/Compare.html PROJECT/evidence/wire --require-source
node scripts/verify_wire.cjs PROJECT/exports/BeforeAfter.html PROJECT/evidence/wire --require-source
```

Run only the commands for pages actually built. Keep `--require-source` when the last panel has a source. Otherwise confirm GLB-only labeling. Use [per-group verification](../scripts/batch_gallery/verify_wire.cjs) for batches. Open the delivered package offline and test rendering, source versus triangle differences, zoom, narrow screens, lighting and rotation.

At matched framing inspect overview then silhouette, seams, sculpt transitions, bevels and joints. Check edge flow, density, long thin triangles, pinched poles and shading jumps. Quad share alone cannot establish quality. Correct the originating geometry, recheck assembly, UVs, bake and export, then regenerate wire records and pages.
