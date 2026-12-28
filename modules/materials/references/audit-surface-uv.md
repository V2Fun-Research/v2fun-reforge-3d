# Reading a GLB across physical edges

Investigate uniform wear bands, beveled color shifts, oxidation ending at islands or discontinuous projection. Use Python 3.10+, NumPy and Pillow in the writable module root.

```powershell
python scripts/audit_surface_uv.py before.glb before.json --alias EdgePaint=Paint --seams
python scripts/audit_surface_uv.py after.glb after.json --track before.json
```

- Repeat `--alias BevelSlot=OriginalSlot` only for a verified continuous coating on a separately assigned bevel. Verify unique, case-sensitive names. Keep real trim, decals, different substrates and independent paint distinct. Repeat aliases on the second run if separate slots remain. The script only classifies.
- Repeat `--node 'Panel*'` to union filters. Match selections across versions. The default seven equally spaced interior points exclude endpoints. Increase `--samples` in both runs for tiny marks on long edges. `--seams` saves same-slot UV boundaries for tracking in addition to old bevel boundaries.
- Adjacency merges exact duplicate world positions per mesh node. Check scale and transforms. For export drift try a meter grid such as `--grid 0.000001`. Check neighboring cells, thin shells and stacked sheets for false matches. Review cross-object contact and self-intersections separately. Boundaries, equal winding and nonmanifold edges are counted and excluded.
- Tracking needs matching unique node names, pose, mesh boundaries and positions. Endpoints match at micrometer precision. Recalibrate 3D samples and sections after topology, movement or scale changes. Zero matches give no evidence of continuity.

## Interpret the measurements

1. Check `partial`, `skipped` and expected versus matched counts before `meshes[].primitives[]`. Incomplete checks cannot pass. Inspect `base` and `mr` independently using actual dimensions, UV sets and transforms. Read `zero_area`, `degenerate_uv`, `px_per_m` and `anisotropy`. Density is the square root of texel area divided by 3D area. Stretch is the largest local singular value divided by the smallest. Triangles carry equal weight. Inspect slivers and degenerate faces separately and distinguish intended process direction from distortion.
2. Check `groups` and `totals`. `alias` marks declared continuous material borders, `same_slot_uv` marks discontinuous BaseColor or MR coordinates within one slot and `other_material` marks other borders. The 1e−6 coordinate threshold can flag whole-tile offsets. Separation alone is allowed. Compare old `alias` with new `tracked` and old `same_slot_uv` with new `tracked_uv`, preserving samples on both sides of original 3D edges even after slot merges or seam relocation.
3. `base_rgb_abs_max` is the largest absolute linear RGB channel difference per coincident sample including factors and vertex color. `rough_abs` and `metal_abs` include G and B factors. Compare counts, means, medians, P95 and maxima with equal samples per edge. Density ratios divide higher by lower. Match coverage and edge class. Preserve intentional breaks such as paint loss.
4. The tool inspects static triangles at default pose once per mesh node, including inactive scenes. It handles embedded PNG/JPEG, transforms, repeat and clamp with bilinear source sampling. It omits mip and anisotropic filtering, lighting, transparency, AO, tangent normals and island overlap. Skinning, morphs, compressed views, external data and unsupported inputs may skip or fail. Factor-only channels compare as constants without UV metrics.
5. Compare matched unlit, roughness, metalness, normals-off, grazing and reduced views. Sample transverse sections across the bevel and both planes. Check physical distance, variation and clean areas across turns. Continuous edge values can still hide strip repeats, flipped normals, mip bleed or missing wear on an entire face.
