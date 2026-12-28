# Read sculpt references for form

## Assign each reference a role

Use the project artwork for visible design and style. Use the actual V2Fun mesh for hidden sides, thickness, overlap and negative space. Additional sculpt references inform plane changes, endings, detail hierarchy and edge sharpness. Record a transferable method and a design element to leave behind per focal region. A clay reference cannot establish base color, metallic or exact depth. Distinguish natural growth, hand tooling, machining and separate additions.

At the matched camera turn off base color, normal maps, AO, cavity and outlines. Compare a thumbnail, side-lit crop, opposite grazing view and oblique view revealing thickness. Check silhouette breaks, internal terminators and parallax. When a value change lacks supporting depth cues, label the inference and try shallow reversible geometry. Preserve designed facets.

## Inspect clay at three stages

| Stage | Build | Return and correct when |
|---|---|---|
| Primary | Draw axes, longest continuous planes, section rotation, load paths, solids and gaps. Resolve major light masses and contour turns. Archive a plain copy | Stiff thumbnail, plug-like joints, uniform thickness or thin roots require changes to skeleton, sections and seating |
| Secondary | Cut supporting planes. Vary bank width and slope. Trace origins, turns, branches, overlaps and endings. Share compression across touching masses | Parallel tubes, uniform channels, through seams or equal blocks need broader planes, differentiated heights and taper. Thin lines alone under opposing lights indicate missing turns |
| Fine | Add supported chips, walls, crack tips and dents near stress points, ends and focal features. Keep quiet zones | Uniform noise, sticker-like relief or breached joins require smaller masks, fewer strokes and revised width, depth or termination. Send silhouette errors upstream |

Inspect at least three cross sections along a feature, at root, midpoint and tip or turn, plus a quiet neighboring control. Derive width, depth, slope and tolerance from art or geometry. Different causes allow different ratios. Preserve intentional pitch on turned or repeated ornament. A section cannot establish global branching, priority or open space.

## Choose tools and endings by material

- **Rock and masonry.** Establish bedding, fracture direction, intact planes, turns, broken sections and recesses with broad cuts. Preserve load-bearing steps. Turn main cracks along weaknesses or stop them at other fractures. Keep unbroken bridges. Remove silhouette volume before cutting a bright lip, steep wall and shallow shelf. Vary sharp, blunt and intact runs. Narrow and fade short branches. Avoid uniform deep V grooves, honeycomb noise and blanket rounding.
- **Living, dead and worked wood.** Start with continuous twist, direction changes and a thickened base. Compress inner curves, open outer curves and inspect support and space below forks. Grow broad ridges around knots, split, rejoin or fade them. Let narrow channels follow selected edges. Treat longitudinal splits, cross breaks and end laminations separately. Keep manufactured beams and turned handles true to section. Check growth on untextured clay and avoid parallel pipes or flat caps.
- **Metal, trim and rivets.** Build thickness, seats and main bevels. Verify apertures, trim corners, ledges and solid or hollow construction. Distinguish cuts, forging, blunt dents and fresh chips by direction and scale. Preserve continuous manufactured glints unless evidence warrants damage. Oxide color alone does not justify pits.
- **Relief, inlay and engraving.** Establish carrier, frame, dominant motif and negative shapes before fine lines. Distinguish groove floor, backing, raised ridges and bevel transitions. Check height, walls, root fillets and attachment obliquely. Prevent floating rims, frame breaches and thin-wall bleed. Preserve geometry for recognition, cutouts, contour and shadows. Bake resolvable micro-lines. Omit unrelated reference decoration.
- **Wraps, leather, rope, vines and leaves.** Set winding, compression order, thickness, tension and slack. Give contact finite width and explain curled or flattened rims by force. Inspect both sides of soft material under hardware. Route vines around protrusions, seat leaf roots and taper tips. Check backs, turns and voids. Preserve real seams without dark AO bands or uniform grooves.

## Revise from observations

1. Record closest evidence, deviations and protected features per patch. Lock camera, object and scale. Rule out registration errors before changing geometry.
2. Test a small stroke with physical spacing. Protect thin walls, apertures, neighbors, seating surfaces and quiet regions. Inspect self-intersection, flipped faces, nonmanifold or degenerate geometry, penetration and changed contact pairs. For existing fits measure penetration depth, clearance and support even when the pairs remain identical.
3. Recheck with two grazing directions and end or oblique views. Reject stiffness or wrong branching despite passing numerical checks. Name the earliest faulty stage and retest against original targets. If damage appears only with color or AO, review the geometry versus normal-map split.
4. Pass accepted solids, grooves, ridges, end grain, wear and contact regions to shading. Use geometry, direction fields and assembly relationships for placement and UVs for sampling. After changes recheck UVs, tangents, normals, contact and occlusion, rebake affected maps and inspect the export. Keep accepted geometry for color-only revisions.

## Joint project record

For each volume or sculpted region in current projects fill `sculpt_check` with actual observations. Set `accepted` true only after correction and review. Record uncertainty explicitly.

```json
{
  "sculpt_check": {
    "reference": "Visible art constraints, actual mesh observations from side and rear, and decisions",
    "planes": "Main transitions, quiet plane locations and preserved sharp edges",
    "flow": "Material, force, hierarchy, changes in width and depth, and termination",
    "contact": "Overlap order, neighboring interference, required gaps and independent surfaces",
    "review": "Specific views and opposing grazing observations, discrepancy, stage revisited and retest result",
    "accepted": false
  }
}
```

The checker validates plans, record completeness, registered geometry and versions. Visual review is required. Standalone work uses the same judgments without creating a parent project.
