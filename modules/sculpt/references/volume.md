# Volume, turning planes and termination

## Lock the references

Use art for visible composition, structure and materials. Open the actual source mesh and inspect the front and a revealing angle. Looking along the main axis exposes constant extrusions and slab ends. Rear obliques expose caps, false separation and parallel strip construction. Cut sequential sections at root, middle and tip. Mark widest and narrowest sections, ridge and valley counts, turns, tips, voids, wrapped depth and overlap order. Check camera registration before resolving conflicts. Preserve deliberate design differences and avoid copying source noise.

- Rebuild primary sections with varying width and thickness along the actual axis. Infer hidden cuts from art and material. Avoid extending one section uniformly through unseen ends.
- Track secondary peaks, valleys, mergers and forks. Shape ridges and voids together. Inspect how layers seat, wrap, root and thin at the tip. Reset sections and volume for wrong counts or connectivity. Repair topology for uncontrolled seams or penetration.
- Carve small grooves and damage last. Inspect local sections, reversed grazing light, silhouette and oblique views. Return to the faulty layer for discrepancies. Noise, texture, global smoothing and added faces cannot resolve structural errors.

## Compare actual meshes

Use [the calibration example](form-example.json) for schema and axes. Replace all sample materials, cameras, limits and object names. Each structural region references an `art` view in `forms` and an informative `end`, `oblique`, `reverse` or `side` direction separated by more than about 20° (cosine below 0.94). Views may be shared. Record the target and artwork rationale in `basis`.

- Calibrate both assets independently in Blender world coordinates. Apply a proper 3×3 `rotation`, subtract the rotated center `center_m` in meters, then multiply by uniform `scale`. Check at least three distributed landmarks for placement, scale and orientation. Never rescale per view to hide thickness errors. Each view uses shared-space `center`, target-to-camera `view`, `up`, vertical `span`, `aspect` and vertical `pixels`. Sampling is orthographic. For strong perspective calibrate local regions separately and verify with the artwork camera. Keep the locked camera independent of candidate geometry.
- Register [material groups](material-first.md) first. Use view-specific `limits` with at least one justified maximum among `depth_p90`, `new_steps` and `lost_steps`. Optionally provide minimum `iou` or maximum `width_error`. Derive limits from sampling, registration and protected artistic differences. Reject visible errors in ends, layers or direction regardless of numerical performance.
- `depth_p90` is overlap P90 absolute depth difference after removing median depth shift, normalized by vertical span. Read `offset` separately to detect translation. `new_steps` and `lost_steps` are proportions of overlapping pixels gaining or losing an adjacent depth jump. `jump` defaults to 0.022 of span and depends on view and resolution. `width_error` sums absolute row coverage differences over reference occupied area. `iou` is silhouette intersection over union. `stations` selects rows from top 0 to bottom 1, storing visible segment count, width and 17 normalized depth points each. Sampling sees the first surface only. Verify hidden layers from behind or separately. Surface color has no effect.
- Check real vertex connectivity for declared continuous clay parts. GLB export can split vertices at UV seams, so use projected surfaces and retained sections on readback. Inspect artwork and clay evidence under `images` for out-of-frame details, silhouette drift, triangular creases, overlaps and occlusion. Coverage metrics do not measure percentage fidelity. Preserve artwork-supported features missing from source and document the difference.
- See [handoff](handoff.md) for the full chain. Standalone arguments are plan, actual source GLB, candidate and new output directory. For .blend put the scene before `-P` and replace candidate with `@open`. The full workflow compares high, production clay and final GLB. Charts use `depth.npz` to shade geometry for form inspection only. Set valid `limits` for formal comparison. See [stages](stages.md) for earlier measurements and inheritance.

```text
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P S/scripts/compare_forms.py -- plan.json cloud.glb candidate.glb result
python S/scripts/plot_forms.py plan.json comparison.png end_view,back_view old_result result
```
