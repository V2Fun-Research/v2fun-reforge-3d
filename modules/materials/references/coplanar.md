# Coplanar and near-surface checks for static GLB

For flickering sheets, unstable stripes, block shadows or broken labels, retain the model and failing camera. Log projection, clip planes, scale, depth precision, zoom distance and renderer. Isolate the cause with matched views of unlit color, flat part colors, shadows off, normals off and AO alone.

## Scan

From the module root use Python, NumPy, Pillow and the adjacent `audit_surface_uv.py`. The commands read the model and write separate JSON files.

```powershell
python scripts/audit_coplanar.py model.glb exact.json
python scripts/audit_coplanar.py model.glb thin.json --near-mm 0.2
```

- The scanner resolves glTF world meters, current scene and parent transforms. Negative scale follows renderer front-face winding. For same-facing triangles within and across nodes it filters bounds, normals and bidirectional point-plane distances, clips triangles and measures projected overlap. Shared points and edges and opposing contact faces are excluded. Check sheet and shell orientation separately because double-sided back faces can write depth.
- Defaults are `--exact-mm 0.0003` for plane tolerance, `--angle-deg 0.01` for alignment and `--min-area-mm2 0.001` for minimum pair overlap. Calibrate to coordinate magnitude, error and smallest visible detail. Increase `--near-mm` to list thin layers separately. Use `--cross-only` for quick inter-node checks. The default includes internal overlaps.
- Verify SHA-256 and scene. `skipped` lists omitted nodes. `partial` returns nonzero. Use uncompressed static triangles. Animation checks only the initial pose. Export evaluated copies for skinning, morphs, compression, instancing extensions or unsupported primitives. Review `zero_area` and `degenerate_nodes` separately for modifier clamping, narrow bevels, welding and triangulation. These faces do not contribute area. A successful scan only confirms completion.
- `candidates` groups by node pair and `kind` (`coplanar` or `near`). Check `nodes`, `a`, `b`, `within_node`, `area_mm2` and `max_gap_mm`. Summed pair overlap may count stacked layers repeatedly. Gap bounds bidirectional point-plane distances. `example_mm` and `normal_gltf` come from the largest overlap, using Y-up glTF world axes and millimeters for position. Default Blender coordinates are (x, −z, y). One group can contain multiple orientations.

## Diagnose and repair

1. Check visibility at the original and adjacent angles. Hide blockers and receivers one by one. Internal seating behind shells, bolts or hubs may be intentional. Size alone cannot establish severity. Record repair, valid contact, hidden and unresolved groups.
2. For exposed coincident faces correct dimensions, boundaries or insertion depth. Reuse surface detail where appropriate. Remove duplicates while retaining thickness and structural parts. Use supported decals for intentional overprints. Avoid global inflation, arbitrary joint separation and scene-wide depth offsets.
3. For separated faces estimate one conventional fixed-point perspective depth step as `d² × (1/n − 1/f) / (2^b − 1)`. Use positive near/far distances n and f, axial camera depth d, actual depth bits b and consistent units. Compare axial separation along each sightline at viewer scale. If separation is only a few steps, tighten clipping to scene bounds and retest zoom, pan and linked viewports. Consider supported reversed or logarithmic depth. The formula excludes those encodings, floating-point depth and orthographic cameras. Verify distant views.
4. If only realtime shadows fail, check light clipping, map resolution, normal and depth bias, self-shadowing and filtering. For view-dependent shadows on static objects inspect camera-linked shadows and depth contention. For texel-locked defects inspect AO leaks, UV overlap, tangents and normal interpolation. Avoid masking the fault with dark paint or disabling all shadows or double-sided rendering.
5. After geometry edits recalibrate the matched artwork view, adjoining parts, bevels, UV, contact occlusion and tangents. Rescan the exported GLB. Repeat near, middle, far and detail passes from matching start poses and angular steps. Keep comparison frames for both delivery and viewer. Report remaining candidates, decisions and untested render paths.
