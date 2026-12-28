# Iterative camera-matched shape checks

Fit the camera using silhouette, perspective lines and widely separated fixed points. Assign a stable `frame` ID to lens, pose, dimensions and crop. After camera changes render a new baseline. Keep framing fixed across local revisions.

Use visible geometric features shared by artwork, clay and final readback. Mark contour breaks, cut endpoints, thickness edges, pivots and fixed neighboring anchors. Avoid highlights. Flag ambiguity and substitute repeatable landmarks for occluded points. Set tolerances per region in advance and check user-marked contours and pivots independently. Measure manually or convert Blender `world_to_camera_view` results to `[u*width, (1-v)*height]`, checking depth and occlusion. Use full-frame pixels increasing right and down from top left.

Include reference points and at least two matched passes in JSON. Replace the sample numbers.

```json
{
  "frame": "front-v1",
  "size": [400, 300],
  "regions": {
    "panel": {
      "points": {"pivot": [100, 80], "corner": [200, 80]},
      "limit_px": 12,
      "limits_px": {"pivot": 3},
      "spans": [["pivot", "corner", 0.05]],
      "offsets": [["pivot", "corner", 8]]
    }
  },
  "rounds": [
    {"name": "blockout", "frame": "front-v1", "size": [400, 300],
     "points": {"panel": {"pivot": [110, 80], "corner": [205, 80]}}},
    {"name": "refined", "frame": "front-v1", "size": [800, 600],
     "points": {"panel": {"pivot": [200, 160], "corner": [400, 160]}}}
  ]
}
```

Run from the skill folder with an existing output directory.

```powershell
python -B scripts/compare_landmarks.py points.json report.json
```

- Scale each pass to reference pixels. `limit_px` bounds each point's Euclidean error. Override individual points with `limits_px`. `delta_px` is measured minus reference, so negative x means left. `improvement_px` is error reduction since the previous pass.
- Optional `spans` limit absolute deviation of projected length ratios from 1, e.g. 0.05 for 5%. `offsets` limit changes in the first-to-second point vector in reference pixels. Resolve coherent shifts first, then width, height, thickness, cuts, pivots and connections. Retest adjacent and global features.
- All passes must have identical region and point names. The tool checks frame ID, aspect, point sets, bounds and duplicate keys. Confirm crop and annotation against the original camera manually.
- Exit 0 means the last pass meets targets. Exit 2 indicates deviations. Both write reports. `--report-only` records failures while allowing exploration. Exit 1 indicates input or path errors. Discard stale reports.
- Repeat before locking geometry, after beveling and on delivery readback. Correct failed geometry and add a pass. Use side and low views for depth, fit and interference. These point tests cannot certify unseen dimensions, whole contours, normals or materials.
