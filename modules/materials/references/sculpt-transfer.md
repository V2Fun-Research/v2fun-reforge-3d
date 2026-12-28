# Transfer sculpt detail and verify the export

Use this for texturing a sculpt, rebaking revisions or transferring high to low. If only the finished high mesh is available, retain its real form and record the missing intermediate baseline. Never claim a blurred high mesh as that baseline.

## Identify the changed scale

- Use art for visible design and clay views for thickness, wraparound, intersections and support. Check flow, sections, grouping, pressure and endings on the intermediate clay. Inspect local facets, steps, chips and fibers on the detail clay from matching views and opposite grazing directions. Return to sculpting for parallel tubing, abrupt cuts, floating features or flattened transitions.
- Freeze pose, units, origin, part names, surface assignments and outward normals in both snapshots. Record material, machining or growth direction, editable and protected patches per region. Establish fine-to-intermediate correspondence. Validate a separate high-to-target projection for low-resolution bakes.
- For aligned Blender snapshots use [sculpt_delta.py](../scripts/sculpt_delta.py) to compute signed displacement in detail vertex order. Run from the module directory into a fresh directory. Review sections and reference fidelity separately.

```powershell
blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/sculpt_delta.py -- $mediumBlend $fineBlend $newFolder --object $partName --max-mm $maxTravel --deadband-mm $tolerance
```

Repeat `--object` for matching mesh names. Use Blender NumPy, apply shape modifiers and freeze deformation and mirrors. Scene scale converts lengths to meters. Set the maximum above valid sculpt offsets and below distances to unintended back faces or neighboring layers. Keep tolerance above registration noise and below the shallowest intended relief. Split ambiguous regions. The default minimum normal dot product is 0.5, adjustable with `--min-cos`.

Default correspondence checks vertex counts, polygon starts and ordered corner vertex IDs, allowing a changed quad diagonal. Verify semantic order, pose and scale. Use `--allow-projection` only for changed topology after receiver review, or `--project-all` if no object has reliable indexing. Nearest-face lookup stays on the same object and checks material name, distance and orientation. Unassigned objects must have a single confirmed substrate. Split thin sheets, nested shells, folds and overlapping layers before projecting.

## Translate displacement to response

Check exit status and `report.json` for source hashes, method, hits, misses and raised and cut counts. No change across the selection or zero hits on any object is an error. Inspect each miss, especially at tips, undercuts and narrow bands. Load named files and objects into the fine copy only after verification. This example produces a candidate mask.

```python
import numpy as np
with np.load(field_path, allow_pickle=False) as f:
    assert str(f["object_name"]) == current_name
    assert f["position_m"].shape == xyz_m.shape and np.allclose(
        f["position_m"], xyz_m, atol=position_error_m, rtol=0)
    active = f["valid"] & region & ~protected
    cut_mm = np.where(active, np.maximum(-f["delta_mm"], 0), 0)
    lip_mm = np.where(active, np.maximum(f["delta_mm"], 0), 0)
```

`xyz_m` contains world coordinates in current vertex order. `region` and `protected` are Boolean masks. Preserve channels at invalid points, material boundaries and misses. Never interpolate across holes. The signed distance along intermediate normals measures local gain and loss. Infer damage, pressure and dirt only from evidence. Set width, depth, falloff and total contribution from sections.

Follow fibers for splitting, tears, ends and polish. Check layered fractures, wedges, chips and quiet planes on brittle materials. Check compression and rebound on soft parts. Reveal substrate only where the coating was breached. Preserve directional micro-normals elsewhere. Calibrate clean base-color medians before exposure and aging. Separate fresh breaks, polish, dust and wiping in roughness. Recompute contact and AO on the assembled asset. Avoid duplicate darkening and transfer only detail lost from low geometry into normals.

## Repair sampling seams

Use [physical edge readback](audit-surface-uv.md). Pair the same continuous surface at matched 3D edge positions with consistent endpoint order. Exclude design splits, decals, protection, nonmanifold edges and insufficient margins. Establish correct object-scale marks on planes and bevels first.

Bilinearly sample both sides using each channel's UVs, addressing and resolution. Decode color to linear and sample data directly. Apply bounded, weighted neighborhood corrections on both sides only to significant unintended differences. Recheck the seam, adjacent faces, protected areas and low mips. For eligible roughness residuals use the G correction in `scripts/surface_gutter.py`. Verify medium and contact before metallic or AO changes. Never average across media. Compare normals in common space, checking tangent handedness and green-channel direction. Do not smooth tangent RGB directly.

## Verify from exported data

1. Reopen and hash the final GLB or package. Check UV indices, transforms, color spaces, bindings, vertex colors, normals and tangents per slot. Decode and compare actual pixels to bakes, recording compression, transcode and resampling losses.
2. For static unchanged topology compare triangle-corner positions and all used UV sets by object and material after aligning axes, units and V convention. Permit split vertices and reordered indices. Rebuild physical samples for changed topology and report misses or mispairings.
3. Report paired residuals before and after correction and final export statistics. Compare only distributions when edge sets differ. Review unlit, individual channels, matched reference views, rotating side light and distant views. Trace missing response to masks, baking and binding. For clay errors return to structure and invalidate affected downstream work.
