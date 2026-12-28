# Roughness across a part and in the target engine

## Design the highlight at three scales

At normal viewing distance mark an intact patch, a likely contact or machining path and the strongest variation on each part. Compare adjacent parts and the whole asset. New or deliberately flat coatings may be uniform. When borrowing only a treatment, transfer spacing and patch scale while preserving the target palette, age and wear strength.

- Use the installed orientation to infer exposure, shelter, settling and frequent handling. Adjacent materials can share a wiping direction while responding differently. Give repeated parts a common manufacturing history and individual contact patterns.
- Mark broad satin and matte areas in continuous rest space. Include transition widths and the direction of gripping, twisting or cleaning. Never copy normals, curvature or AO directly into roughness. Leave unsupported areas clean.
- Cluster patches, rubbed bands and drying rims within those areas. Stretch along contact paths and leave intact substrate between clusters. Preserve physical grain size across parts of different sizes.
- Vary pore and scratch density. Reserve a few dominant scratches and polished shoulders for a separate layer. Avoid repeating brushed frequencies already present in normals. Check that filtering preserves broad variation.

Consult [assembly contacts](assembly-contacts.md) for common footprints, distinct responses and exclusions at joints.

## Build by cause

1. On a copy lock color, metallic, normals, occlusion, emission and lighting. Enable the substrate, broad field, patches and microstructure separately before cuts, substrate exposure and deposits. Keep switches or intermediate maps.
2. For opaque single-layer materials use small, signed perceptual roughness offsets with material-specific amplitudes and spatial weights. Blend strong polish or abrasion toward measured targets. Apply exposure and dust by coverage in historical order. In layered, anisotropic or sheen shaders preserve the existing mixing convention and adjust the appropriate lobe.
3. Move the model or light. Inspect highlight width, sharpness, breakup and angle response. A fixed bright spot may come from lighting, reflection, dust or a mask. Do not infer an unknown grayscale channel from its appearance or project highlights onto the asset.
4. Follow [surface response](surface-response.md) for changes of medium that justify metallic and base color edits. Check unsupported metal flecks and dark stains. Keep masks consistent with wear, dust and normals while allowing different edge widths. Verify reflection effects with the real shader. Label any simulated contact or accumulation separately from artistic estimates.

## Sweep a light in the destination

Verify channel packing, factors and linear sampling. Identify whether the engine expects perceptual roughness, a distribution parameter or smoothness. Avoid duplicate inversion or squaring.

Lock camera, exposure, environment, tone mapping and emitter size. Disable time-dependent postprocessing. Sweep a narrow rectangular light through specular and off-specular angles. Compare the previous version, high frequencies disabled and broad changes disabled. If needed, label a neutral gray diagnostic with normals and roughness retained, then restore the final material.

Review the whole asset, a part and a close-up. Reduce distracting mid-frequency coverage or contrast. Check low frequencies and illumination when distant surfaces look flat. For drift, moiré or shimmer inspect seams, mirroring, compression, mipmaps, normal filtering and specular antialiasing. Reopen the export and report engine, limitations, matched views, raw grayscale and lighting comparisons. Optionally compare percentiles of equal-area block means and local residuals separately, excluding margins and other materials. These are diagnostic measurements.

## Optional field tools

Author a lossless RGB8 `Field.png` in matching UVs. R, G and B represent broad, regional and fine variation respectively. Byte 128 is neutral, 1–127 lower roughness, 129–255 raise it and 0 aliases 1. Keep unrelated surfaces neutral and pad by island.

### Project a static GLB

[project-roughness.cjs](../scripts/project-roughness.cjs) requires Node.js 18+ and reads self-contained GLBs without external files. Replace sample names with unique mesh nodes. Specify lengths, positions and radii in transformed default scene units.

```sh
node scripts/project-roughness.cjs source.glb layout.json Field.png
```

```json
{
  "width": 2048, "height": 2048, "padding": 6,
  "parts": {
    "Panel": {
      "length": 0.12, "seed": 19, "texel": 0.00065,
      "direction": [1,0,0], "stretch": 1.5,
      "bias": 0.07, "activity": 0.78,
      "zones": [
        {"center": [0.1,0.4,0.2], "radius": [0.09,0.04,0.06], "bias": -0.65}
      ]
    }
  }
}
```

- `length` sets characteristic scale. `texel` estimates physical pixel size to suppress unresolved detail. Separate regions with very different density. `direction` and `stretch` orient and elongate mid-scale variation. Actual shading anisotropy remains a separate setting. Parts made together may share seeds, scales and axes.
- `bias` ranges from −1 to 1 and `activity` from 0 to 1. Use multiple ellipsoidal `zones` for a wipe. Supply contact and material guidance explicitly. For curved paths, pivots or simulation data use [roughness-field.cjs](../scripts/roughness-field.cjs). Call `createField(options)`, then pass the writer an RGB byte buffer, byte offset, rest-space x, y, z and the locally combined bias and activity.
- Use static triangles with floating-point positions and UVs, optional indices and one untransformed, non-overlapping UV0 atlas. Sampling uses the default scene and ignores animation. Bake skinning, morphs, compression, repeated UVs, UDIM or multiple atlases in the authoring tool. Only overlaps at selected pixel centers are detected. Protect unselected areas with State. Keep padding below half the island gap. Zero sampled pixels can indicate narrow bevels. Inspect seams and thin islands and supersample or rebake as needed.

### Composite

Keep the [surface plan](surface-response.md) inputs and regions. Add `"field": "Field.png"` at root and e.g. `"bands": [0.12, 0.07, 0.035]` to selected surfaces. Each amplitude ranges from 0 to 1 and defaults to zero. Test individually to avoid duplicate Detail and Field contributions. Run the existing `surface-response.cjs` command. This modulates substrate roughness before abrasion, polish, exposure and dust. Inspect for clipping to 0 or 1.

Use [physical review](physical-review.md) to identify relief, exposure, abrasion and occlusion. Original AO may guide deposit retention. Reserve final AO for the [switchable local response](ao-response.md). Never copy or invert it into roughness. Count each event once.
