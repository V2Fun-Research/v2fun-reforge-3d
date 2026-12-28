# Compare previous and current materials in 3D

Follow [wireframe verification](wire-review.md) and use [batch galleries](batch-gallery.md) for multiple groups or stages.

Keep two separate real GLBs with embedded resources and no external decoder. If only stills exist, provide a static comparison and identify missing geometry. Reserve `Review.html` for `triview.cjs` and `Compare.html` for `viewer.cjs`. Use `BeforeAfter.html` for the two-pane page. When `flow.py --previous` registered the prior file, add `--before-after` to `finalize.py` to verify the digest and package the page. It is incompatible with `--skip-viewer`. For independent generation preserve the resulting page separately.

```powershell
node "$T/turntable.cjs" "$Before" "$After" "$Out/BeforeAfter.html" --still Review-2D.html
```

Set `$T` to the skill's scripts folder and choose a new output path. Omit the last two arguments without a still comparison. Otherwise save that HTML separately alongside the page and verify the upper-right link. Both models and Three.js are embedded losslessly. Use a modern browser with WebGL 2 and DecompressionStream. Report large download sizes and allow time for initial decompression.

1. Check mesh, camera, axes and pose. The viewer centers and normalizes each bounding box independently, so compare absolute dimensions elsewhere. Align differing poses on copies without changing delivery models.
2. Check initial framing and primary face. Drag either pane for synchronized rotation. Test zoom, reset, autorotation, pause, PBR, unlit color and raw tangent normals. The switch affects the entire `normalMap`. Verify binding and strength even when a neutral blue image appears. Use two copies differing only in the layer under review to isolate it.
3. Rotate into oblique light to inspect folds and paint layers. Use matched stills for fine lines. Record unsupported extensions and unchecked channels. Perform separate pixel and target-engine acceptance.
