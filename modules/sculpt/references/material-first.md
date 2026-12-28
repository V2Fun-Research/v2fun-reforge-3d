# Identify material before sculpting

After blockout and before the first stroke identify the substrate, manufacturing or growth, coating and condition. A uniform clay shader should still reveal different structures.

## Evidence and decisions

1. Trace silhouette, occlusion, turns, breaks, grain, sections and contact in the art. Locate matching positions on the actual untextured V2Fun mesh from front, rear side and end. Separate paint from metal, moss from stone, bark from wood and straps from padding. Treat color and library parameters as clues.
2. Describe formation, load path, tension, compression, impact and thickness changes. Record smooth surfaces, clearances, moving parts and protected details. For uncertain material note alternatives and confidence. Build common volume first and defer irreversible weathering.
3. Classify each observation as retained volume, bakeable relief or surface response. Preserve geometry for silhouette, parallax and occlusion. Leave unsupported stains, highlights, shadows, wood color, oxidation, dust and blood to shading. Distinguish films from thick deposits. Match normal detail to resolution and viewing distance.
4. Follow ridges between sections on continuous solids. Keep boundaries between distinct parts, materials and movable joints. Even identical substrates can be inserted or welded. Fuse only where art and assembly support continuity. Compare holes, thin walls, sharp edges, grain and internal caps before and after.
5. Establish primary and secondary form before choosing brushes. Select radius, depth and falloff from thickness, narrowest channel and visual evidence. Inspect lips close up and hierarchy from distance. Reverse grazing lights and check recognition without color. Preserve intentional smooth and flat cuts.

| Material | Establish first | Avoid |
|---|---|---|
| Growing or split wood, roots | Loaded trunk, forks, varying fiber bundles along curved axes, stepped ends and fading splits | Even pipes, flat caps and carving every color grain |
| Planed wood, panels | Machined flat faces and fitted joints, justified warp and end chips | Turning tools into roots |
| Rock, crystal, ceramic | Large breaks, bedding, facets, branching voids, body thickness and glaze | Wood ripples, uniform smoothing and pits from pigment |
| Cast, forged, cut or sheet metal | Draft, fillets, flanges, cuts, dents, folds and protected clearances | Deep pits from oxide, paint, brushing or light |
| Fabric, leather and padding | Anchors, gravity, tension, thickness and compression. Wider leather bends and seam compression | Solid fibers everywhere, clipping straps and painted folds |
| Vines, rope and straps | Winding sections, flattened contacts, stretched outer arcs, tight inner curves and overlap order | Welding unlike materials, floating and penetration |
| Soft tissue, rubber and rigid plastic | Support, elasticity, seams, ribs, functional holes and fasteners | Uniform wear and crease strength |

For other materials infer from structure, anisotropy, brittleness, bending and fabrication. Preserve deliberate exaggeration and record departures from physical behavior.

## Record and transfer

In `evidence/sculpt-forms.json` group actual materials under `materials`. Supply `substrate` and condition, `evidence` from art and mesh, `construction` and joints, `direction` of grain or force, `relief`, `surface_only`, `protect` and `objects` locatable in high and production clay. Use `single_shell` only for required continuity. Each view lists visible group names under `materials`. Verify assignments visually beyond field and connectivity checks.

Pass local direction, fractures, layer masks, contact and protection to color, roughness, metallic, normal and AO stages. Recheck UVs and rebake after topology changes.
