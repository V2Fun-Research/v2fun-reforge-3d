# Resculpt a previous version and verify the assembly

## Start at the earliest faulty layer

Keep artwork, actual 3D reference and accepted older asset separate and compare in matching framing. Reassess primary form before adopting the old baseline. Where grooves obscure secondary form restore the pre-stroke carrier, masks and growth coordinates when available. Refine that copy locally and reposition marks from art. If only final geometry exists, create a traceable working blockout and record what was inferred. Avoid doubled cuts from stacking and lost shoulders or negative space from global smoothing.

| Observation | Repair route |
|---|---|
| Front looks right but end resembles a slab, oblique rear reveals caps or joints float | Check overlap order, shared root, end width and thickness and voids. Repair primary form. Handle same-material and cross-material joints separately and preserve actual parts |
| Volume works but crown flattens in rotation, contour stiffens or ridges look attached | Rebuild the supporting surface with sections at root, turns, branches and end. Adjust aspect, shoulders, eccentricity and both bank slopes. Inspect opposite bank and floor when raising a side. Add only supported steps |
| Strong secondary shape but missing chips or evenly spaced marks everywhere | Count actual faces across the narrowest area. Check displacement lost to the carrier or masks. Concentrate details by cause and vary onset, width, branching, interruptions and taper. Preserve clean planes. A glint alone cannot establish fracture |
| Good clay disappears in color or fixed dark and bright spots survive reversed lighting | Inspect baked illumination, AO, normal strength, roughness and tangents. Compare normals toggled at near and far distances before increasing geometry |

Trace start, end and distribution from the art in continuous surface coordinates. Reproject screen points onto intended visible receivers only, excluding paths to backs and adjacent layers. Establish rear-side evidence independently. Follow fibers and branching in wood, allowing short transverse breaks to interrupt ridges. Cut broad planes and steps before stone fractures. Resolve wrap thickness, order and gaps before widening only the free side within available clearance. Protect mechanical seats, axles and bevel sections. Use [layered measurements](detail-scales.md) to confirm the affected face.

Lock additional sections for shells, soft bands and close trim. Record fixed end, free edge, overlap order and narrowest point. At attachment, bend and narrowest station measure neighbor clearance, signed underside-to-carrier gap, thickness and compression. Preserve visible gaps even if the source mesh joins layers on the back. Record rear assumptions and tolerances separately. A first-hit ray can pass through a gap and still hit the carrier. Neither projected continuity nor unchanged object pairs proves the gap remains open. Follow [joint verification](../../materials/references/joint-visibility.md) for planar joins and use cuts and multiple ray hits for curves.

## Trace interference to a stroke

1. Before editing inspect concavities, thin crests, ends and neighboring free edges under side light. Protect back shells, openings, other media and supports independently. Use the [displacement guard](guard.md) for custom brushes. When it first triggers narrow the affected branch or adjust displacement along compression while retaining the main ridge.
2. Inspect actual evaluated meshes after writing. New joint handoffs register `sculpt_integrity`. With structural views the secondary measurement compares primary → secondary and shape compares secondary → high. Read `evidence/assembly-secondary.json` and `evidence/assembly-fine.json`. Preserve historical locks. Maintain object names, world transforms and units. Isolate helpers and realize instances on a copy.
3. Resolve degeneracy and unit changes in `errors`, then retest. Inspect `review` for added or lost intersection pairs, nonadjacent self-intersections, changes in closure, abnormal edges, visible scope and existing valid UV0. Locate triangles by index on the corresponding version. The first triangle center is for navigation. Equal pair counts can hide changed participants. Even with identical pairs measure penetration depth, clearance, contact area and breakthrough in end views, sections and opposite grazing light. Triangle pair counts change with subdivision.
4. For folds inspect sampling near turns. For self-intersection check inner curves, backs and overlapping strokes. For cross-part errors inspect overlap lines, compression and free edges. Correct the earliest faulty layer and repeat downstream work. Retain only justified fits, independent shells, planned separation or topology changes with evidence. Explain each object, view, evidence and effect on reference fidelity per group. Never dismiss visible defects by commentary.
5. For nonempty `review` write `evidence/assembly-secondary-review.json` or `evidence/assembly-fine-review.json`. Set `report_sha256` to the lowercase SHA-256 of that report. Keys in `reasons` must exactly match report `review` keys. If only `added_pairs` occurs, give only that key and its specific inspection result. Repeat secondary with `--review` or rerun shape for fine. Reassess after changing report or inputs. Scripts verify dependencies and records. Visual and measured evidence establishes intent.

For a standalone comparison, supply Blender, module path, two distinct saved scenes with visible meshes and a new report path. Choose `secondary` or `fine`.

```powershell
& $b -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$Carve/scripts/assembly_delta.py" -- "$before" "$after" "$report" fine
```

This produces a report only. Inspect both `errors` and `review`. Check shared-vertex folds, full enclosure, tangential contact, tiny clearances, near-degeneracy, hidden parts and dynamic collisions separately. Also review old open boundaries, UV projections, coplanar flicker and hard edges. Partition large scenes by complete local assemblies including possible interfering neighbors.

## Transfer to shading

Freeze secondary and fine on distinct copies. With matching topology, vertex meaning, index loops and transforms, optionally save a clay shape key from 0 (secondary) to 1 (fine). Reopen and compare evaluated endpoint coordinates. After retopology use matched-camera snapshots instead of forcing nearest-point shape keys. Distinguish old/new comparisons from secondary/fine comparisons.

If materials are included follow [sculpt transfer](../../materials/references/sculpt-transfer.md) to separate raised areas and cuts, contact and friction, lost detail and retained geometry. Rebake affected regions and inspect neighbors. Verify each UV set by bound channel. Reopen and measure the export, then compare art, 3D source, old and new at matched lighting and distance.
