# Reconcile artwork, reference mesh and editable rebuild

Follow the [input rules](run.md). Cloud fields refer to the imported model for `provenance=codex-import`. For `reference_kind=model-preview`, identify derived imagery as model reference views throughout. Use locked framing, unlit channels and independent sections or angles. Never count two views of the same model as independent artwork and geometry sources.

Freeze versions, scale, lighting, view and approved features before revisions. For each region record visible artwork evidence, mesh measurements, previous strengths, conflicts, retained and rejected attributes, output channels, verification angles and uncertainties. Link captures to input hashes. Prioritize explicit requests and visible artwork. Use multiple mesh views for hidden areas, identifying inferences. Other works can inform material methods only. Give Astra the references and measurements and inspect the actual result.

## Select transferable evidence

1. Open the reference mesh in a separate scene. Compare front, side, rear and matched projections, sections and supports. Inspect real material slots and channels, unlit base color, clay, occlusion and PBR. Mark unavailable AO as unknown. Separate fixed highlights, shadows and contact darkening from intrinsic stains. Avoid projecting lit images onto the final asset.
2. Establish correspondence via manual anchors, part-local coordinates or depth and normal checks on visible surfaces. Reject transfers across layers, opposing normals, long distances, occlusion, unrelated materials or unmatched regions. Nearest-point distance alone is insufficient. If alignment is unreliable, repaint with robust tonal ranges, local contrast, fold direction and hand-placed anchors. Label color spaces for palettes, recoloring and linear operations.
3. Preserve approved geometry, contours, pivots, segmentation, edges, conductor boundaries and roughness. Transfer local distribution and shape cues selectively. Keep the rebuilt asset editable.

## Resolve shape and contact

Map thickness from inside out. Mark load-bearing layers, wraps, pinch points, holes, exposed ends, buried edges, stitches and restraints. Check both edges and the full length of bent sections. Allow thickness in bend radii and account for evaluated bevels, subdivision, solidification and connectors. Offset fitted layers along supports. Compress at clamps and allow slack and gravity in free spans.

Resolve penetration or floating before rebuilding trim, seams, fasteners and pulls. Use evaluated triangles for pairwise BVH tests. Inspect ends, inner sections, rear and low views. Distinguish intentional embedment, contact and visible interference. Document exclusions and gaps. Never darken faults with AO.

Model creases and dents that change silhouette, occlusion or reflection direction. Derive folds from constraints, stiffness, trim and gravity, varying shoulder size, branching and decay. Assign secondary dents to geometry or normals by scale. Reserve fine layers for weave, impressions, scratches and fibers. Match hard-surface relief to manufacturing and leave calm regions intact.

## Build and check surfaces

- Compare artwork midtones and unlit model samples after excluding glare, clipped darks, edges and background. Separate substrate, dye variation, seam material, lining, faded trim, deposits and exposed substrate. Write only intrinsic changes into base color.
- Add blood, oil, mud or rust only with explicit instructions or visible evidence. Match location, broken edges, droplets, drying, gravity, wicking and wiping. Control coverage, micro-normals, roughness and color independently. Change metallic only when the exposed medium changes.
- Compute ambient accessibility in the final pose at seam, local fold and assembly scales. Select radius, offset and strength from thickness and gaps. Check backface leaks, pivots, lining and pose dependence. Keep direct shadows, AO and base color separate. Use dedicated UVs, atlases or supported target data for unique occlusion on tiled or shared surfaces. Verify `occlusionTexture`, `texCoord`, strength and sampling after export.
- Compare prior, source and final versions under matching lights and cameras. Check unlit color, clay, AO alone and toggled, metallic, roughness and grazing reflections. Report coverage and uncertain regions.

For each priority area record source coordinates, outer layer, candidates, direction, confidence and exclusions. Use the [surface library](../modules/materials/references/surface-library.md) to match grain and normals before adding color blocks and localized marks. Evaluate contact, orientation, exposure and dust using [physical review](../modules/materials/references/physical-review.md). Treat source AO as supporting evidence. Confirm geometry first, then export stage comparisons.
