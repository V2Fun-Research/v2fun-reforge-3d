# Geometry and material acceptance

## Handoff and diagnosis

Annotate readable aspect ratios, silhouette extrema, openings, connections, part counts, occlusion, repeated intervals, material boundaries and patterns. Compare perspective and orthographic fits when ambiguous. In a separate Blender scene measure the reference bounding box, front, side and back projections, local sections, centerlines and gaps. Record fused straps, fingers or fasteners, floating ends and other defects with evidence. Label estimated scale.

Build independently and retain scripts and base .blend. Organize hard surfaces by assembly sequence, pivots, bevels and normals. Follow panel construction, supports, thickness and gravity for soft goods. Keep stitches on the surface, route straps back to supports and allow clearance at clamps. For characters prioritize anatomy, pose, hair accessories and garment layers. Follow task-specific rigging, animation, game, print and triangle constraints. Verify both ends of load-bearing or moving parts from low, rear and side views. Document conservative assumptions for unseen structure. Choose geometry or surface detail by viewing distance. Record inspected references, deviations, corrections, assumptions and UV conventions.

Review [landmark error directions](landmarks.md). Coherent displacement or depth-related drift calls for camera, perspective, lens, frame and target checks. For isolated defects keep the camera fixed. Correct parent height, contour breaks, depth, thickness and negative space before child poses, axes, pitch and bevels. Check layer order, seams, load paths, interference and floating. Trace clay artifacts to geometry and normals, and isolated channel faults to masks.

Compare at least two locked-camera passes. Recheck the whole asset, neighbors, low and rear angles and actual export. Recompute changed tangents, atlases, contact AO and paired responses. Retain better earlier results if a revision regresses. Cross-check depth with other views, mesh evidence and manufacturing constraints. Document perspective conflicts without distorting real connections.

## Before locking geometry

- Mark physical radii, sharp edges and normal-only transitions. Size cast shoulders, machined edges, sheet edges and cuts separately. Apply scale on a copy and measure actual evaluated sections. Correct clamped bevels, knife edges and degeneracies. Set segment counts by close-up silhouette.
- Keep flat faces flat. Check existing sharp, weighted and custom normals before smoothing cylindrical walls, cables and shoulders. Protect grooves, nameplates and cuts. Inspect using grazing light on clay, with maps disabled and after readback. See [surface continuity](../modules/materials/references/surface-continuity.md).
- Transfer regional anchors, exposed layers, protected areas, physical edges and contacts into surfacing. UV transformations and slot boundaries must not create wear bands. Refresh triangulation, tangents, maps, occlusion and controls after surface changes. Establish correspondence before subtracting revisions.

## Layered surfaces

Inventory parts, image locations, midtones, candidates, selection reasons, direction and gloss. Compare against untreated surfaces. Exclude photographic shadows and static highlights. Shape broad sunlight, handling and dust effects in asset space. Group medium-scale features along stress and cleaning paths. Keep fine yarn, tool marks and scratches directional, preserving quiet areas.

Align phase and direction across UV islands. Inspect both sides of joints, linings and covers. Distinguish pressure, polishing and deposits from cast shadows. Use dedicated coordinates, masks or geometry for unique cross-part marks on tiled surfaces. Treat shallow scratches and fuzz as microstructure. Exposed conductors increase metallic while oxides or dielectric coatings may reduce it. Avoid reusing one noise field for all channels. In glTF use sRGB base color, data ORM, green roughness, blue metallic, separately bound red AO and OpenGL tangent normals. Check for duplicated factors.

Compare artwork, source, base and finished models at matching framing. Inspect silhouette, close seams, bevels, patterns and reflections. Move the light over a stationary model to resolve ambiguity. Preserve parameters, sources and limits.

## Export and evidence

Pack dependencies into the .blend. Preserve editable topology and modifiers. Triangulate an export copy when needed. Export only intended parts with normals, tangents and valid UVs. Verify scale, axes, pivots and absence of references, cameras and work lights. Keep the reference separate. Render from the actual project and disclose reduced previews.

In `evidence/materials.md` record paths to source crops, matched replay, channels and lighting changes. Describe regional deviations, manufacturing, measured and inferred values, roughness direction on both sides of contacts and gaps, seam and normal exceptions. Correct each high-priority error individually.

`finalize.py` writes `evidence/surface-uv.json` for static GLB seams. Prepare [baseline anchors](../modules/materials/references/audit-surface-uv.md) before changes. Optional `evidence/surface-audit.json` accepts `before` as a project-relative baseline, `aliases` mapping equivalent old slot names to primary slots, `seams` for new UV anchors, `samples` per side, `grid` in meters, and calibrated `max_mean` by group and field such as `tracked.rough_abs`. Without a baseline only single-version checks apply. Report unsupported meshes and missing bindings.

Review candidates in `evidence/bevels.json` generated from the final project when tools are available. Reproject regional measurements from the actual export and record hash and camera. Numeric checks cannot establish annotation accuracy or artistic intent.
