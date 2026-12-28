# Mecha Warrior

[English](README.md) | [Simplified Chinese](README.zh-CN.md)

[Download the offline demo](index.html) with **Download raw file** on GitHub. Double-click the saved HTML in a recent browser with WebGL 2 and gzip decompression support. The page includes the original artwork and two independent meshes. Viewing it does not run a model-generation service.

| File | Triangles | Bytes | What to look for |
| --- | ---: | ---: | --- |
| A · V2Fun export | 500,004 | 26,645,996 | The original GLB has a two-by-two launcher array. |
| B · Blender rebuild | 85,796 | 18,413,196 | Nine cells per launcher, cockpit framing, split toes and three lit muzzle tips per arm follow the artwork. |

Drag either model to orbit both, use the wheel to zoom and press **W** to compare topology. A shows GLB triangles. B can show the Blender source edges, including 31,711 quads. Select **Artwork** to enlarge or save the art. Each **GLB** button saves the file shown in its panel.

To try reconstruction, attach the downloaded A and the artwork to Codex and use the [English activation prompt](../README.md#attach-a-local-model) after [installation](../README.md#quick-start). The skill uses local assets. Rebuilding requires an available Astra agent and may use client allowance. Expect a packed `asset.blend` and `asset.delivery.glb`. A new run may differ from B. The example is static, with inferred rear surfaces and no motion tests. No matching native Astra benchmark was supplied.

## Credits

[Mecha Warrior on V2Fun](https://v2fun.art/gallery/discover/%E6%9C%BA%E7%94%B2%E6%88%98%E5%A3%AB-2129756680660058114?tag=0) is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The artwork and A are unchanged. V2Fun Team reconstructed the geometry, UVs and PBR materials for B and shares the adaptation under the same license. See the [component notices](../THIRD_PARTY.md) for the CC0 texture inputs and the [Three.js MIT notice](../assets/three/LICENSE).
