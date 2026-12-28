# Assembly execution and acceptance

## Choose the workflow

Confirm engine, pose, scale and permitted edits. Classify [contacts](assembly-contacts.md), compare [unlit color](reading-pbr.md) for pigment transfer and establish [per-part gloss](roughness-distribution.md). Where existing UVs, maps, rigs or nodes must survive, inspect only and use equivalent checks with project bakers or shaders. Always work on copies.

Automation accepts independent static meshes with exactly one UV set and a single Principled BSDF using constants or UV0 maps. Apply units and scale, standardize UV names, realize instances and convert curves. Remove proxies, hidden meshes and backgrounds. Keep a project with the original modifiers. Disable or manually merge contact tint if vertex color exists. Adapt separately for multiple UVs, skinning, animation, shape keys, moving joints, complex shaders, custom mapping, UDIM, existing AO and transmission. The bake replaces AO. Check its purpose to prevent doubled darkening.

## Inspect shape first

- Mark layers, contact zones, thickness, allowed insertion, clearance and travel. Fix geometry controlling silhouette, occlusion or projection first. Check straps, clips, bolts, edging, welds and pivots from behind, in section and from below. Never hide penetration with paint.
- Intersections use evaluated triangles. Pair gaps sample vertex-to-surface minima in both directions at up to about 4,500 vertices per side. This cannot certify continuous clearance or exclude containment. `self_check` checks triangles without shared vertices within individual selected objects. Section thin, nested or dynamic joints and inspect poses. Review unclassified `other_intersections` manually.
- Each expanded object pair permits one relation. Case-sensitive selectors `names`, `materials` and `collections` support wildcards. Take the union within each field and intersection across fields. Material selectors include entire objects. Split or mask local regions. Keep first/second aligned to a/b, independent of sorting.

Rewrite this `plan.json` for the reference. Distances are fractions of the longest axis span. No aging is assumed.

```json
{
 "groups":{"support":{"materials":["Finish"]},"insert":{"names":["Insert*"]},"guard":{"collections":["Upper"]}},
 "ao_radii":[0.01,0.06], "up":[0,0,1],
 "self_check":["insert"], "refine":{"support":2},
 "relations":[
  {"a":"support","b":"insert","type":"fixed","width":0.018,"clearance":0.004,"max_gap":0.005,
   "first":{"root":0.08,"lip":-0.03,"color":{"evidence":"Warm transfer along the crimp","root":[0.91,0.85,0.79],"lip":[1,1,1]}},
   "second":{"root":0.025,"lip":0}},
  {"a":"support","b":"guard","type":"shelter"}
 ],
 "exposure":[{"group":"support","delta":0.026}]
}
```

- Use `fixed` for seats and `rub` for motion with evidence. Declare width, clearance and signed `root` and `lip` deltas per side. Positive roughens and negative polishes. Allow for nearby shelter and motion. Source maps provide base variation. `exposure` is an optional directional shift. Set `ao_strength` and `ao_near_weight` from 0 to 1 only when justified.
- `free` and `shelter` may occlude without rubbing. `embedded` requires intentional insertion. `continuous` requires aligned texture across a technical cut. Review boundaries for both even when intersections are allowed. Use `max_gap` to catch floating parts. Beyond `clearance` there is no contact response. Inspect both sides in `contacts.json`.
- For evidenced absorption or transfer on fixed/rub joints, specify independent linear RGB transmittance at root and lip, 0.05–1 (1 unchanged). Avoid painted shadows. Use BaseColor maps for brightening, flakes or fine patterns. Verify `COLOR_0` support and provide the original color in comparisons. Increase vertex sampling locally when contacts cross large faces. Optional `refine` does simple subdivision at levels 0–6 on copies. Prefer local loops or textures. Repair undersampling, normals and missing contacts directly.
- Hold AO and metalness constant in roughness comparisons. Rebuild [surface state](surface-response.md) for coverage or exposure first. Recompute both AO radii after silhouette or pose changes. Keep normals and grain on UV0, assembly atlas on UV1. Check narrow islands, padding, low mips and effective density before accepting automatic unwrap.

## Commands

Use the materials module directory `$M`, Blender `$B` and asset workspace `$R`. Choose a fresh output folder.

```powershell
$T=Join-Path $M 'scripts'
& $B -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$T/assembly_check.py" -- "$R/source.blend" "$R/plan.json" "$R/pairs.json"
& $B -b --factory-startup --disable-autoexec --python-exit-code 1 -P "$T/run_assembly.py" -- "$R/source.blend" "$R/plan.json" "$R/bake" --size 2048 --samples 32
python -B "$T/check_response.py" "$R/bake/asset.glb" "$R/bake/Textures" "$R/readback.json"
```

Alternatively import `assembly_ao` in `finish.py` after wiring source colors. Call `assembly_ao.prepare(meshes, R/'Textures', near, far, size, samples, plan)` with scene lengths. Only CLI `ao_radii` uses span fractions. This applies modifiers, bakes, adds UVs and connects materials. Pack resources, then export GLB with coordinates, vertex color and tangents. For tint, place originals in Textures and new maps plus basecolor.json in Color. Append `--color "$R/Color"` to check_response.py.

## Evidence

1. Inspect `pairs.json` for intersections, sampled gaps, self-intersections and unclassified pairs. Read `contacts.json` for both responses, rejection reasons and undersampling. Check hits per mesh in `fields.json` beyond vertex counts.
2. Inspect unlit UV0 color, micro normals, clay, UV1 AO, roughness and metalness. Toggle color, AO and assembly gloss at one camera and two light angles. Review color management, normals, open faces, roots, bends, seams, misalignment and bleed.
3. `check_response.py` checks actual GLB channels, UVs, independent controls, embedded pixels, names, tint and sources for one shared lossless ORM. Adapt validation for other layouts. Verify import, materials and shadows in the requested engine. Three.js covers its own preview only. These checks describe static appearance.

## Occlusion and structure

Add `occlusion`, `realism`, `surfaces` and [ao_response](ao-response.md) using [physical review](physical-review.md). Omitted `occlusion` scales both radii and midtones by 1.65. `surfaces` uses directional samples. `response.json` counts legacy `exposure` alone under `exposed`. Check deposition via `dust_changes`, group `dust_samples`, directional blockers and RoughCompare. Keep `audit_occlusion.py` synchronized with its dependencies.
