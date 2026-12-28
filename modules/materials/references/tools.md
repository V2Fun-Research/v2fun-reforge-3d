# Optional local tools

Run examples from this module root. Substitute actual paths, object names, channel conventions and settings. Use Python 3 and the local Blender executable.

- [Assembly contacts](assembly-contacts.md) describes paired surfaces, local roughness around triangle intersections and directional occlusion.
- [Roughness distribution](roughness-distribution.md) projects broad, regional and fine variation in 3D on selected static GLB nodes. Set independent amplitudes per region.
- [Surface response](surface-response.md) composites aligned RGB8 color, ORM and state masks. Inspect the visible medium and coverage before assigning abrasion and polish targets. Rebind and read back the result.

## Inventory and isolate material edits

Inspect active-scene slot users, top-level nodes and recursively referenced image nodes without modifying the scene. The command uses background Blender.

```sh
blender -b --factory-startup --disable-autoexec "source.blend" --python-exit-code 1 -P scripts/blender_layers.py
```

Read JSON after `SURFACE_REPORT`. Image lists include unused nodes. Verify which nodes actually feed shading. Use exact material and object names and check whether edits to a shared object may affect other scenes.

Prepare a UTF-8 JSON array. This example blends roughness toward 0.66 at up to 35% strength through the green channel of an existing mask.

```json
[
  {
    "objects": ["Cotton"],
    "material": "Fabric",
    "mask_node": "WeaveMask",
    "channel": "G",
    "strength": 0.35,
    "roughness": 0.66
  }
]
```

```sh
blender -b --factory-startup --disable-autoexec "source.blend" --python-exit-code 1 -P scripts/blender_layers.py -- --plan "plan.json" --out "edited.blend"
```

- `objects` names local meshes in the active scene. All matching slots become object-level bindings. Objects in one entry share a new material copy. Do not target a slot twice.
- Supply at least one of scalar `roughness`, scalar `metallic` or linear RGB triple `base_linear`. Targets and `strength` use 0–1, with strength defaulting to 1. Omit both `mask_node` and `channel` for full coverage. Otherwise use R, G or B of an existing top-level Non-Color image node after checking pixels and coordinates.
- The tool inserts adjustable mixing before the shader and preserves original inputs. Set `Layer strength` to zero to inspect the baseline. Bake before transfer if needed. Copies reference shared images, so check ownership before painting.
- Use only local static materials whose single active output connects directly to a top-level Principled BSDF. Handle animation, custom toon chains, linked libraries, transmission stacks and custom renderers natively. Save separately, reopen and inspect edited and protected surfaces. Render a comparison when warranted.

## Pack data channels

Use Python with Pillow. Inputs must be matching single-frame, nonindexed 8-bit PNGs. Preserve high-depth sources. There is no automatic resampling, gamut conversion or normal-direction detection. Specify `filename#channel` with L, R, G, B or A, or use integers from 0 to 255. Prefix a channel with `!` to complement it.

```sh
python scripts/pack_channels.py --r "ambient.png#L" --g "roughness.png#L" --b "metallic.png#L" --out "packed.png"
```

Other layouts can include `--a`. This example assumes destination G is smoothness defined as inverse source roughness.

```sh
python scripts/pack_channels.py --r "maps.png#B" --g '!maps.png#G' --b 0 --a 255 --out "custom.png"
```

Write to an unused name. Reopen and compare channel bytes. Baking, engine binding and material semantics remain separate.

## Inspect GLB or glTF

The standard-library reader inspects the GLB JSON chunk or glTF manifest without accessing external references.

```sh
python scripts/audit_gltf.py "delivery.glb" --strict
```

It reports material factors, alpha modes, texture sources, external counts, UV requirements and texture transform overrides. `--strict` returns status 2 for index or UV binding issues. External references alone are allowed. For standalone delivery check `external_images` and `external_buffers`. Verify remaining extensions, decoded pixels, UV overlap, model integrity and appearance in the destination.
