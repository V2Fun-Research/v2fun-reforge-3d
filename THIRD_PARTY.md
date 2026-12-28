# Third-party software and asset credits

V2Fun Team licenses the original code and documentation in this repository under the [MIT License](LICENSE). The components below retain their own licenses and notices. Keep the applicable notices with copies of these components, including copies embedded in standalone viewers.

## Included software and documentation

| Component and source | Files and use | License and attribution |
| --- | --- | --- |
| [Three.js r180](https://github.com/mrdoob/three.js/tree/r180) | [Viewer modules](assets/three/three.module.js) include the renderer, glTF loader, controls, geometry utilities and area lights. The [material viewer bundle](modules/materials/assets/vendor.json), offline material pages and Mecha Warrior example also embed Three.js code. | MIT, © 2010–2025 three.js authors. [Viewer license](assets/three/LICENSE) · [Material library license](modules/materials/assets/THREE-LICENSE.txt) |
| [Khronos glTF Validator 2.0.0-dev.3.10](https://www.npmjs.com/package/gltf-validator/v/2.0.0-dev.3.10) | [JavaScript interface and compiled Dart validator](assets/validator/index.js) for checking glTF and GLB files. | The Khronos Group Inc., [Apache License 2.0](assets/validator/LICENSE). The [bundled notices](assets/validator/NOTICES) cover the Dart SDK and other included dependencies. |
| [Scenario Labs skills, commit 2089362](https://github.com/scenario-labs/skills/tree/208936255772598e9e64f83a5f6873ea882c474f) | [Sculpting guide, references and scripts](modules/sculpt/vendor/scenario-blender-sculpting/upstream.md), including the Blender expert GUI helper. | [MIT](modules/sculpt/vendor/scenario-blender-sculpting/LICENSE), © 2026 Scenario Inc. |
| [EL4CTEO Blender Skills, commit 164b01d](https://github.com/EL4CTEO/blender-skills/tree/164b01d081a3a45920402b527c0dddb4b02a3b14) | [Blender sculpting instructions and helpers](modules/sculpt/vendor/blender-sculpting/upstream.md). | [MIT](modules/sculpt/vendor/blender-sculpting/LICENSE), © 2026 EL4CTEO. |

The [sculpting source manifest](modules/sculpt/vendor/versions.json) records the full upstream commit, original path and SHA-256 digest for each included file from both projects.

The [V2Fun client](scripts/v2fun_client.py) and [task budget ledger](scripts/task_budget.py) derive from V2Fun Team’s [v2fun-ai-3d](https://github.com/V2Fun-Research/v2fun-ai-3d). The repository includes the [original MIT license](references/V2Fun-LICENSE.txt), © 2026 V2Fun Team. The copied files do not specify an upstream revision.

## Texture library and Mecha Warrior example

[ambientCG](https://ambientcg.com/) supplies 698 JPEG maps from 147 asset sets, comprising 135 PBR sets and 12 effect sets. The publisher provides these assets under [CC0 1.0 Universal](modules/materials/assets/cc0/CC0-1.0.txt). See the [publisher’s license statement](https://docs.ambientcg.com/license/) and [file inventory](modules/materials/assets/cc0/licenses.csv) for asset pages, download URLs, channels, dimensions and SHA-256 digests. The project’s procedural material recipes and code have separate provenance and fall under the project MIT license.

The [Mecha Warrior comparison](example/index.html) includes [Mecha Warrior on V2Fun](https://v2fun.art/gallery/discover/%E6%9C%BA%E7%94%B2%E6%88%98%E5%A3%AB-2129756680660058114?tag=0) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The artwork and model A are unchanged. V2Fun Team rebuilt model B with new geometry, UVs and PBR materials and shares that adaptation under CC BY 4.0. These media have their own license, separate from the project code. The materials incorporate ambientCG [PaintedMetal012](https://ambientcg.com/a/PaintedMetal012), [Metal046A](https://ambientcg.com/a/Metal046A) and [Metal007](https://ambientcg.com/a/Metal007) under CC0 1.0. The embedded viewer includes the Three.js MIT notice.

## Separately installed tools

The following tools and their native dependencies are installed separately. Each installation carries its own licenses and distribution terms.

| Use | Requirements |
| --- | --- |
| Local model processing | Python 3.10+, Pillow 11+, NumPy, Node.js 18+ and Blender with glTF import and export. Blender provides its Python modules, including `bpy`, `bmesh` and `mathutils`. |
| Optional volume meshing | The vendored Scenario sculpting helper imports the OpenVDB Python bindings when converting a distance field to a mesh with `to_object()`. |
| Interactive viewing | A WebGL 2 browser. Batch galleries also use `DecompressionStream`. |
| Automated viewer checks and screenshots | Playwright and Chromium. The comparison viewer checker and compact viewer export also require sharp. The batch report uses sharp when available. Playwright and sharp use Apache-2.0. Chromium, libvips and other native components carry separate notices. |

## Brands, services and user content

The [light](assets/logo.svg), [dark](assets/logo-dark.svg) and [square](assets/sponsors/v2fun-square.png) V2Fun marks identify the project. README badges load from Shields.io. Brand names, logos and service marks belong to their respective owners. The software license grants no trademark rights or endorsement.

Local import requires no V2Fun API key or Bridge. Codex and optional Astra access depend on the host account and its terms. The separate [cloud client](scripts/cloud.py) can submit paid jobs through its explicit `run` command. Service access and credits are separate from the software license.

Use models, artwork and other inputs you have permission to process and share. Before redistributing a result, review the rights attached to its inputs, embedded assets and any services used. The CC0 designation applies only to the identified ambientCG materials.
