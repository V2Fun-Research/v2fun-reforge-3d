# Assembly joints, gaps and shelter

Distinguish actual contact, insertion, suspension, edging and motion from overlap in one projection. Check both sides of marked joints, including backing plates, seals, recesses, covered faces and fasteners. Label channels, gaps and finishes inferred from a screenshot.

## Classify the joint

| Relationship | Inspect | Response |
| --- | --- | --- |
| One surface crossing islands, parts or paint borders | Rest positions, normals, tangents, padding and meshes sharing color | Keep texture phase and direction continuous. Repair sampling seams before considering wear. |
| Seat, clip, crimp or screw | Contact line, facing normals, gap, exposed rim and hidden root | Vary the root with material and cleaning access. Break up the transition, polish only rubbed edges and narrow fields around fasteners. |
| Cover, overhang or stacked part | Openings, clearance, back faces and blockage along deposition direction | Shelter may keep surfaces clean. Require separate evidence for residue, oxide or old coating. Avoid static shine, dark rims and false rubbing. |
| Axle, slide, knob or soft contact | Contact band, travel and endpoints in the reference pose and full motion | Polish along travel and weaken old dust on fresh tracks. Keep substrate outside travel. A static intersection cannot establish the stroke. Treat rubber, fabric and coatings individually. |
| Suspended parts, overlap, decals and print | Rotate, section or measure distance. Separate proxies from visible geometry. | Require physical evidence for wear. Review labels, emission, transparency and protected parts separately. |

## Build the transition

1. Record receiver A, neighbor B, affected area, width, direction, channels and evidence. Define the reverse direction separately. Exclude penetration, back faces, proxies and duplicate shells. For small real tolerances use bounded bidirectional distances or paired curves in the source project. Restrict facing, gap and connectivity.
2. Define broad variation in assembly space, add coherent intermediate patches, then use local coordinates for fine grain. Share physical scale and seed for continuous causes. Each surface controls amplitude, roughness target and sharpness. Align moving parts in the reference pose and lock marks locally.
3. Separate root, perimeter and rubbed lip into switchable layers. Derive widths from fit, access and artwork. Vary intensity and breaks along the seam. Keep clean intervals and cap combined weights at crossings. Zero unsupported layers. Avoid continuous outlines and uniform dirt bands.
4. Inspect roughness alone first. Preserve BaseColor and metalness for gloss-only edits. For opaque dust, corrosion and exposure follow [visible surface state](surface-response.md). Avoid duplicate dust. Separate geometry, AO, cast shadows and finish. Fix missing faces and stretched UVs directly.
5. Compare matched-camera grayscale maps, differences and [moving highlights](roughness-distribution.md). Inspect endpoints, corners, cross-sections, covered faces and distant controls. Check separation at grazing angles, toggle layers and rotate for bleed-through. Open moving parts fully to distinguish persistent wear from transient contact.

## Projection tools

Use the [static GLB constraints](roughness-distribution.md), Node.js 18+, default scene, standard triangles, unique node names and static non-overlapping UV0 without transforms. Measure in GLB units after node transforms. Recenter large coordinates. Check density, scale, normals and relationships on a copy. Extract node names directly if useful.

### Verified intersections

[joint-response.cjs](../scripts/joint-response.cjs) intersects noncoplanar triangles in directed pairs. Receiver orientation, normal tolerance and 3D distance limit multiscale fields. Like effects combine by maximum. This spatial approximation cannot test every occlusion path. Reduce `reach`, split pairs or protect thin walls and folds. Coplanar fits, gaps, point contacts and tolerance fits may yield no line. Review the report and handle them in the source tool instead of increasing global distance. Requires Python 3.10+ and Pillow.

```sh
node scripts/joint-response.cjs source.glb joints.json new-folder python
```

Example format only.

```json
{
  "width": 2048, "height": 2048, "padding": 5, "texel": 0.0005,
  "orm": "InputORM.png", "allow": "Allow.png",
  "atlas": ["Plate", "Trim", "Mark"],
  "matte": 0.82, "polish": 0.22,
  "rules": [
    {"receivers": ["Plate"], "neighbors": ["Trim"], "width": 0.018, "reach": 0.002,
     "root": 0.42, "patch": 0.33, "scale": 0.009, "seed": 16},
    {"receivers": ["Trim"], "neighbors": ["Plate"], "width": 0.012, "reach": 0.002,
     "root": 0.25, "patch": 0.21, "rub": 0.26, "scale": 0.009, "seed": 16}
  ]
}
```

- `orm` and optional `allow` are aligned opaque RGB8 PNGs relative to the plan. Red controls permission, black protects and white allows. Protect exposed areas, overlays, major scratches and markings. Include every shared mesh node in `atlas` to block padding into unpaired areas. Omitting it includes only paired nodes. Pad protection maps correctly.
- `width` limits distance, `reach` limits normal depth, `scale` sets variation size and `texel` gives physical pixel size. Root, transition and polish weights `root`, `patch` and `rub` range from 0 to 1 and default to 0. `core` sets relative root width and `lip` the relative polish center against `width`. Run separate batches for different targets and retain original inputs.
- `Joints.png` holds the three weights in RGB as data. `ORM.png` changes only G, increasing toward `matte` for the first two layers and decreasing toward `polish` for the last. `report.json` counts intersection segments per directed pair, not distinct seams. Check misses, unexpected hits, padding and mip levels. Rebind the output.

### Suspended blockers

[shelter-field.cjs](../scripts/shelter-field.cjs) casts finite rays toward listed blockers. Bright grayscale indicates greater directional obstruction. It leaves ORM unchanged and creates no wear or baked lighting.

```sh
node scripts/shelter-field.cjs source.glb shelter.json new-mask.png
```

```json
{
  "width": 2048, "height": 2048, "padding": 5,
  "receivers": ["Plate"], "blockers": ["Cover"],
  "atlas": ["Plate", "Cover", "Mark"],
  "toward": [0,1,0], "spreadDegrees": 16, "distance": 0.08
}
```

Point `toward` from the receiver toward the source based on actual orientation. `distance` limits reach. Zero spread casts the center ray. Positive spread adds 12 samples. Only source-facing receivers qualify and contributions fade near cutoff. The model excludes unlisted blockers, airflow, transmission, gravity simulation and global environment. For supported direct deposition use one minus weighted shelter to attenuate fallout, keeping retained dust and later wiping separate. Inspect the mask before composing.
