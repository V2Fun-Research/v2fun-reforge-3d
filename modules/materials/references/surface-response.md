# Layer roughness and metallic by surface state

Identify the renderer, gloss convention and coatings before editing. Environment, reflection color, normal strength, roughness and metallic cannot be inferred from each other by a single formula.

## Determine the outer medium and scattering

Intact opaque paint, resin, plastic, rubber, wood and dry dust are dielectric in a standard metallic workflow. Exposed conductors are generally near metallic 1. Choose an appropriate model for metallic-flake paints, mixtures and oxide layers. Preserve underlying reflection under clearcoat, oil and water using a separate coat where possible.

Low roughness usually produces narrower reflections. A change in finish alone can change roughness. Use process, handling and reference highlights to select direction and strength. Preserve intended stylization and label estimates. Establish [broad and regional roughness](roughness-distribution.md) before marks. For joints, masking, assembly wear and fallout use [assembly contacts](assembly-contacts.md). Separate deposit path, contact history and occlusion. Count each dust layer once.

| State | Roughness and normals | Metallic and related channels |
|---|---|---|
| Brushing, pores, weave | Follow fabrication or fibers with subtle normals or roughness. Use anisotropy for stretched highlights where appropriate | Preserve material class except for actual alternating media |
| Shallow scratch | Separate rough groove and narrow polished shoulders along the same path | Keep metallic unless breached. Use relief for the cut and avoid fixed white edges |
| Polish or abrasion | Follow use. Polish lowers roughness, scuffing and pits often raise it | Polished plastic stays dielectric. Rough steel remains metallic. Mask real penetration separately |
| Coating breach | Distinguish topcoat, primer and substrate, retaining edge remnants | Paint over primer may change only color and gloss. Exposed steel or copper requires conductor color and metallic. Wood and plastic stay dielectric. Overlay rust separately |
| Dust and mud | Use gravity, recesses, shelter, contact and wiping. Dry powder tends toward its own matte response. Cleaning reveals previous gloss | Opaque powder is dielectric. Partial coverage lowers effective metal response. Thick dust affects color and attenuates underlying normals. Avoid baked shadows and direct AO masks |
| Oil, water or varnish | Fit a coat to sheen, film depth, diffusion and underlying finish | Retain the substrate category and reflections |

## Composition and checks

1. Register substrate, coatings, handling, penetration and final coverage per part. Record changed and protected channels and why. Use different masks for scuff, polish, exposure and deposits along the same event.
2. Apply grain before use in historical order. Dust can cover old damage and new wipes remove old dust. Reduce mutually exclusive layers accordingly.
3. For opaque single-lobe delivery, approximate coverage c with `(1−c) × lower + c × upper`. Intermediate metallic usually represents coverage, filtering or deliberate stylization. Roughness interpolation is approximate. Use layered shading for distinct highlight lobes. Revisit conductor base color with each class change.
4. Keep broad hierarchy and directional secondary marks. Reserve contrast for sparse focal details. Inspect existing normal grooves and stock variation before adding roughness. Align channel locations without maximizing all contrasts.
5. Sample data linearly. Verify actual glTF ORM bindings, factors and transforms. Usually R is occlusion, G roughness, B metallic. Decode base color as sRGB. Invert smoothness only under an explicit inverse convention and distinguish perceptual roughness from distribution parameters.

Reopen the export. Compare full and cropped views under fixed camera, light area, exposure and color management. Inspect roughness, metallic, unlit color, final shading and moving side light. For dark reflections first check environment, base color and roughness. Sample existing intact, scratched, polished, exposed and dusty patches on the same part. Toggle individual layers. Check moving reflections, polish versus abrasion, primer versus bare metal, unwanted metallic flecks, dust affecting more than color, unchanged AO and protected areas, then distant aliasing and hierarchy.

## Optional offline compositing

[surface-response.cjs](../scripts/surface-response.cjs) writes base color and ORM using Node.js 18+, Python 3 and Pillow. Prepare registered images in the authoring project or bake copy. The tool does not infer regions, edit normals or write a model. Use native authoring for HDR, alpha, multiple UV sets, anisotropy, transparent films, complex shaders or incompatible precision.

```sh
node scripts/surface-response.cjs plan.json new-folder python
```

Example values illustrate format only. Paths resolve from the plan. Supply four required opaque RGB8 PNGs and optional [roughness field](roughness-distribution.md) with matching dimensions, UVs and margins, up to 32 million pixels each. Use lossless integer atlas labels without interpolation. Check protected areas, seams, mirroring and overlaps.

```json
{
  "color": "BaseColor.png",
  "orm": "ORM.png",
  "state": "State.png",
  "detail": "Detail.png",
  "dust": { "color": "#968775", "rough": 0.84, "amount": 0.6 },
  "surfaces": {
    "1": {
      "label": "Coating",
      "metal": 0, "roughOffset": 0, "roughGain": 1, "micro": 0.03,
      "abraded": 0.65, "polished": 0.24, "dust": 1,
      "exposed": { "color": "#a7a7a7", "metal": 1, "rough": 0.38 }
    },
    "2": { "label": "Steel", "metal": 1, "abraded": 0.63, "polished": 0.32 }
  }
}
```

- State R is a 0–255 ID. Zero protects all channels. G is substrate exposure and requires `exposed` when nonzero. B is dry dust after wiping. Detail R is new abrasion, G polish and B signed grain centered at 128. Neutral Detail is (0,0,128). Divide all masks except ID and signed grain by 255.
- Each active ID requires `abraded` and `polished` roughness targets. Omit `metal` to retain the original. `roughGain` scales differences around 0.5 with range 0–2, default 1. `roughOffset` is −1 to 1, default 0. `micro` defaults to 0. Optional `colorGain` is a linear scalar or RGB multiplier, range 0–4, default 1.
- Fixed order is substrate and grain, polish, fresh abrasion, exposure, dry dust. For other histories use mutually exclusive masks or native nodes. Multiply State B by global `dust.amount` and regional `dust`, both default 1. Other strengths and targets use 0–1. This approximates opaque coverage only.
- The new directory contains original-size `BaseColor.png` and `ORM.png` with unchanged AO. `coverage.json` averages masks including padding. It cannot measure geometric area or perceived strength. Rebind copies, preserve normals and emission, and add separate micro-height where needed.
