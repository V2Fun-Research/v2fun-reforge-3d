# Texture preparation and delivery

## Choose coordinates and precision

- Determine units, visible area, viewing distance and target budget. Identify UV sets, UDIM, tiling, decals, vertex attributes and procedural coordinates. Mirroring and overlaps may be intentional.
- Use stable atlases, registered projections or local masks for lettering and unique marks. Split broad repeated surfaces into tiled substrate, regional variation and sparse unique features. Check direction, repetition and phase at seams.
- Test rigged assets, expressions, cloth and instances at extreme poses and different placements. Choose coordinates appropriate to object-fixed marks and environmental effects. Recheck tangent orientation after deformation and remapping.
- Budget against projected pixels. Identify high-detail regions and estimate unique space and tile span. Check atlas utilization and filtering before enlarging a small part's texture. Choose resolution, bit depth and compression to match delivery needs.

## Identify and correct channels

Check source declarations, shader wiring and engine import settings. Treat filenames as hints. Preserve project definitions for special nodes, material extensions and custom channels.

| Content | Inspection |
| --- | --- |
| Base color and emission | Encoding, color management, edge premultiplication and intentional painted shading. Avoid baked view-dependent highlights unless required. |
| Roughness, smoothness, metalness and masks | Read as data. Verify channel semantics and extra multipliers. Invert only confirmed corresponding smoothness. |
| Normal, bump and height | Distinguish tangent, object and world space. Verify tangent basis, green orientation, UVs and height units. Use vectors when rotating or combining normals. Avoid duplicating relief. |
| Alpha, transmission and emission | Distinguish masks, blending, refraction, two-sided surfaces and actual light sources. Check depth writes, ordering, edge colors, thresholds, exposure and bloom. |
| Material ID, curvature, thickness and occlusion | Bake as needed for location clues. Separate self-occlusion and neighboring occlusion. Avoid permanent adjacent shadows on movable or removable parts. |

## Keep layers portable

Retain each substrate and significant mask. Map color, reflection and microstructure separately. Share placement and tune strength and boundaries independently. Use aligned measurements, drawing or controlled generation. Mark roughness, thickness and height inferred from a single image as estimates. Review generated textures for unwanted lighting, scale and borders. Cross-check corresponding positions to prevent channels from depicting incompatible structures.

## Select a delivery path

- **Editable native project.** Retain nodes, instances, paths, control names and usable source materials. Reopen to verify maps, packing and the intended scene. Debug in a separate material copy when needed.
- **Realtime or interchange.** Confirm shader, channel and extension support. Bake required static properties into a delivery copy when procedural nodes cannot transfer. Retain alternatives for view-dependent and dynamic behavior. Check destination UV layer, slots, projection distances and island dilation. Use inexpensive trials to catch bleed, dark blocks and missed texels.
- **glTF / GLB.** Standard metallic-roughness uses G for roughness and B for metalness. AO can share R with an explicit occlusion binding. Check base color and emissive factors, normal strength, UV indices and transforms. Test extensions and fallbacks. Other engines may use different layouts.
- **Custom engine shader.** Honor project compression, color space, channel ordering and transparency. Compare near, far and oblique views for shimmer, edge bleed and normal seams.
- **Scanned, painted or effects assets.** Preserve intentional emission, unlit rendering, layered blending and time variation. Explain target limitations and provide source or reference frames when appropriate.

## Change UVs safely

Add new coordinates to a copy retaining the original layout. Read old maps from original coordinates and write to blank targets on the new UVs. Transform tangent normals through the correct space and rebake. Review seams, occluded areas and moving frames. Record dependencies on old coordinates and remove redundancy only after complete verification.
