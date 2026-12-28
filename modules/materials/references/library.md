# Material library and matching tools

With artwork, follow [art direction](art-direction.md) before choosing a substrate. Reserve quick application for previews without artwork or explicit replacement requests.

## Desktop library

Open [Material-Library.html](../assets/Material-Library.html) in a modern desktop browser. Browsing, search, examples, texture export and model processing run locally. Rotation and model preview require WebGL 2. The page attempts to store favorite IDs locally. Refreshing clears the model and edits.

- Choose sphere or tiled preview, drag to rotate and scroll to zoom. Adjust roughness, metalness and normal strength. Download three 512 px PNGs and preset.json in a ZIP. Parameters are baked into pixels. Avoid multiplying them again.
- Drop in a GLB or open the example. Select a slot on the left or click a surface. Inspect matching reasons on the right and choose a candidate or browse manually. Apply to the current slot before switching. Unapplied panel values are discarded.
- Import artwork for per-slot calibration. This disables batch tuning and whole-set replacement. Artwork guides regions, colors and registration and stays outside the GLB.
- Without artwork, batch tuning touches only eligible untouched slots. Each application starts from the original. Repeating settings cannot accumulate changes. Original view toggles comparison only. GLB export always writes the adjusted version and preserves the source.
- Gallery settings affect standalone texture downloads. Model edits persist per slot. Tuning changes parameters only. Replacement overrides color, metallic-roughness and normal bindings but preserves AO. Split shared slots in the authoring tool before local edits.

## Match categories

| Result | Action |
| --- | --- |
| Tunable | Clear material alias and compatible surface metalness with no known conflicts. Blend roughness and metalness 65% toward preset by default. |
| Review | Unknown name, sharing, conflicting factors, existing metallic-roughness map, vertex colors or unusual instancing. Show candidates only. With an existing map roughness controls its multiplier. |
| Protected | Special names, transparency or cutout, emission, material extensions, animated material pointers or no direct users. Manual and batch writes are blocked. Use the original shader workflow. |

Weathering and oxide presets marked `localized` require review and an artwork selection. Matching considers English and Chinese material names, object and image names, color factors, metalness and roughness. Optional image matching uses a 64×64 RGB sample of the full BaseColor map to compare mean color, luminance dispersion, horizontal versus vertical differences and detail distribution. The page attempts sampling automatically. CLI sampling is explicit. Similarity ranks candidates and flags risks. Resolve atlas regions, baked lighting and actual composition using UVs, masks, artwork and crops. Verify semantics and style against references.

## Command line

Run from the materials directory with Node.js 18+. Matching, tuning, baking and GLB writing need no npm packages. Use new output paths. Map sampling also requires Python 3.10+ and Pillow.

```sh
node scripts/library.cjs list
node scripts/library.cjs list leather
node scripts/library.cjs match "input.glb" "report.json"
python scripts/sample_maps.py "input.glb" "samples.json"
node scripts/library.cjs match "input.glb" "visual-report.json" "samples.json"
```

Treat samples as project data since they contain low-resolution images. Use them only with the original GLB. Report `materials` lists users, candidates and reasons in slot order. Review `suggested`, retain suitable edits and save only the array as `edits.json`. Do not pass the entire report to apply.

```json
[
  {"slot":0,"id":"walnut","strength":0.55,"rough":0.48},
  {"slot":1,"id":"brass","mode":"tile"}
]
```

```sh
node scripts/library.cjs apply "input.glb" "edits.json" "edited.glb"
python scripts/audit_gltf.py "edited.glb" --strict
```

- Use each zero-based `slot` once and select `id` from the catalog. Default `mode` is `tune`. `strength`, `rough` and `metal` range from 0 to 1. Targets default to preset values. With an existing metallic-roughness map, omitting `metal` preserves its multiplier.
- `tile` accepts only `slot`, `id` and `mode`. Affected primitives need triangles, normals and UV0. Original binary data and resources remain, so appending maps can enlarge the file. New maps repeat once across the original UV0 unit square. No unwrap, mesh editing or automatic physical scaling occurs. If tangents are absent check target generation and mirrored seams.
- `node scripts/library.cjs auto "input.glb" "tuned.glb"` uses names and factors without image samples. It writes nothing if no slots qualify. Use match and apply for visual or per-slot review.
- Use GLB 2.0 with one embedded buffer and embedded images. Browser preview uses the default scene in static pose without Draco, Meshopt or KTX2 decoding. Material changes span all scenes. Geometry, skin and animation data remain in the file. Recheck motion, color, alpha, normals and slot scope in the target application. For compressed assets identify materials on a readable copy and apply in the source environment.

## Generate and bind standalone maps

The [catalog](../assets/catalog.json) has 20 categories of 25 original procedural surfaces each. These cover metals, wood, coatings, polymers, textiles, leather, minerals, ceramics, natural surfaces, paper, construction, paving, industrial textures, aging, weaving, upholstery, garments, gems, vegetation, decorative tile, machining, glaze and composites. Values are artistic starting points. Dimensions suggest tile width. Perforation, mesh, weave and terrain simulate shading and normals. Add geometry or dedicated shaders for real holes, parallax, thickness or pile sheen.

The 500 entries are runtime recipes. For licensed source maps use the [CC0 catalog](../assets/cc0/index.html) and [usage guide](licensed-materials.md). Bake to a nonexistent directory at 512, 1024 or 2048. Larger sizes resample the recipe.

```sh
node scripts/library.cjs bake walnut "walnut-2k" 2048
node scripts/library.cjs bake all "library-512" 512
```

| File | Binding |
| --- | --- |
| id-color.png | sRGB BaseColor. Keep the original when only adjusting factors. |
| id-orm.png | Linear data. R is 255, G roughness and B metalness. Use the asset's own AO. |
| id-normal.png | Linear tangent-space OpenGL +Y normal at strength 1. Flip green for −Y targets. |

In Blender set ORM and normal maps to non-color. Split G and B. Feed normals through a tangent-space Normal Map node. Check `span` in millimeters against object dimensions before scaling UVs. Blend layered materials through native nodes as described in [local tools](tools.md).

## Maintain the catalog

In catalog.json, `strong` identifies materials or processes, `weak` contains hints and `protect` flags original shaders for inspection. Add aliases for matching processes and check false matches independently. `scripts/materials.cjs` shares candidate, parameter and protection rules.

The offline page embeds a catalog snapshot. After edits rebuild with `node scripts/build_viewer.cjs "Material-Library-new.html"` and recheck. For new recipes update `scripts/tiles.cjs`, catalog and color statistics profile together. Thumbnails and sample geometry are computed locally. Keep caches and unrelated examples outside the package. Use stable IDs for filenames. The embedded Three.js license is in `assets/THREE-LICENSE.txt`.

## Additional surfaces

Open the [512 surface sources](../assets/Surface-Library.html) to adjust masks. Follow [surface library](surface-library.md) for matching, explicit selection, location protection and export.
