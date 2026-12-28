<div align="center">

<a href="https://v2fun.ai/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg" />
    <img src="assets/logo.svg" width="250" height="100" alt="V2Fun" />
  </picture>
</a>

# V2Fun Reforge 3D

**Rebuild a 3D model in Blender and verify the GLB you deliver.**

A Codex skill for rebuilding local models, revising materials on approved geometry and reducing GLB size. Start with an exported model and add reference art if available.

[English](./README.md) | [简体中文](./README.zh-CN.md)

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Version: 1.1.0](https://img.shields.io/badge/version-1.1.0-green.svg)](#roadmap)
[![Runtime: Blender](https://img.shields.io/badge/runtime-Blender-E87D0D.svg)](references/run.md)
[![Tooling: Python 3.10+](https://img.shields.io/badge/tooling-Python%203.10%2B-3776AB.svg)](https://www.python.org/)
[![Sponsor: V2Fun](https://img.shields.io/badge/Sponsor-V2Fun-16161A.svg)](https://v2fun.ai/)
[![Discord](https://img.shields.io/badge/Discord-Join%20Community-5865F2?logo=discord&logoColor=white)](https://discord.com/invite/2uBMRp275u)

</div>

---
## Live demos

| Model | What to inspect | Open |
| --- | --- | --- |
| Mecha Warrior | Zoom in on the original artwork. Compare the cockpit, nine-cell launchers, three-pronged gun and segmented feet in both models. | [Offline viewer](example/index.html) · [Instructions](example/README.md) |

| Version | Triangles | GLB size |
| --- | ---: | ---: |
| A · Original V2Fun export | 500,004 | 26.65 MB (26,645,996 bytes) |
| B · Independent Blender rebuild | 85,796 | 18.41 MB |

B uses newly modeled geometry. The figures describe two distinct meshes. No matching native Astra GLB was available to verify the triangle-count interval.

**Source** · [Mecha Warrior on V2Fun](https://v2fun.art/gallery/discover/%E6%9C%BA%E7%94%B2%E6%88%98%E5%A3%AB-2129756680660058114?tag=0) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). The artwork and model A are unchanged. V2Fun Team rebuilt model B in Blender with new geometry, UVs and materials.

The GitHub file page shows source. Choose **Download raw file**, then double-click the saved HTML in a current WebGL 2 browser with gzip decompression support. The artwork and both models are embedded for offline viewing.

## What it does

- Rebuild or resculpt a local GLB, FBX, OBJ or Blender project using multiple views, optional art and an optional previous GLB.
- Keep approved geometry and UVs fixed for material work. Inspect base color, normals, metallic, roughness and ambient occlusion separately.
- Compress embedded textures and check size, binding and channel errors. With a matching native Astra export, evaluate closed-loop reduction against its triangle count.
- Produce synchronized turntables, wireframe comparisons or batch reviews on request.

A photo alone cannot start this workflow. Bring a model and the rights to use it. New local projects do not need a Bridge connection or a V2Fun API key.

## How it works

1. **Inspect.** Intake checks the source, records its hash and creates a local copy. If independent art is missing, it renders a reference view from the mesh.
2. **Choose the allowed changes.** A rebuild starts with silhouette, sections and contact points. A texture repair locks the approved mesh and UVs. A compression-only job starts from the accepted GLB.
3. **Reopen the export.** Compare the actual file with the master in Blender and the intended viewer. Check each model against both byte limits, 40% of the master and 80% of the corresponding V2Fun export. If a limit cannot be met, report it and keep the master intact.

See [workflow selection](references/production.md), [texture revisions](references/texture-revision.md) and [delivery budgets](references/glb-budget.md).

## Quick start

### Install in Codex

With repository access, clone this repository or extract **Code → Download ZIP** into `~/.codex/skills/v2fun-reforge-3d/`. Rename the extracted folder to remove the branch suffix. If you set `CODEX_HOME`, use its `skills/v2fun-reforge-3d/` directory. Place `SKILL.md` directly inside it. On upgrade, keep working projects outside this folder and replace the skill as a unit. Reload Codex.

Use Python 3.10+, Pillow 11+, NumPy, Node.js 18+ and Blender with glTF support. Run these commands from the skill folder in a virtual environment.

```sh
python3 -m pip install "Pillow>=11" numpy
python3 -B scripts/flow.py --help
python3 -B modules/materials/scripts/cc0_library.py verify
```

### Attach a local model

Attach the model in Codex. Include the original artwork and a matching native Astra GLB if you have them. Copy the English prompt below to invoke `$v2fun-reforge-3d`. It requests an editable Blender file and a self-contained GLB. The [original Chinese prompt](assets/prompt.txt) remains the default in Codex. The [Mecha Warrior viewer](example/README.md) is a separate demonstration.

<details>
<summary>Full activation prompt in English</summary>

```text
Use $v2fun-reforge-3d to process the V2Fun model I supplied to Codex. Read the local files directly and make no V2Fun API calls. Deliver only an editable Blender project (.blend) and a model with embedded textures (.glb). Do not generate a gallery, a comparison page or a scorecard.
Compare the artwork with the untextured V2Fun model from multiple angles. Check the silhouette, proportions, thickness and assembly. Follow the artwork for visible details and use the model to infer the back and obscured structures. If no artwork is available, use the model and its supplied materials. For texture-only changes, lock the approved geometry and UVs.
For a full rebuild, have Astra work in Blender from primary forms to secondary structures and fine sculpted details. Check joints, supports, intersections and any marked areas. Match bevels, hard and soft edges, chips and scratches to each material. Shape fabric folds according to attachment points, gravity and compression.
Build layered PBR materials. Match median base colors to each region in the artwork. Use the licensed material library for surface texture, wear and oxidation. Set normal, roughness and metallic response separately for each material. Carry wear across UV seams along structural features. Inspect texel density, sharpness and stretching up close.
Calibrate ambient occlusion (AO) black levels against the structure, artwork and materials. Add a switchable roughness correction only in dry seams and fold valleys. Use an increment of 0.30 × (1 − AO) × dust weight and protect sliding surfaces. Local roughness variation on grains and scratches may reach 0.50. Preserve regional medians and all other layers. Verify that disabling the correction restores the original result.
Keep the master. The delivery GLB must be at most 40% of the master size and 80% of the original V2Fun file size. If a matching native Astra model is available, remove complete quad loops as needed, preserve clean topology and verify the triangle counts follow native Astra < skill delivery < original V2Fun. Otherwise preserve the mesh. Reimport the GLB and check the silhouette, assembly, UVs and PBR channels. Report file sizes, triangle counts and any unmet criteria in your reply.
```

</details>

Local intake and reconstruction make no V2Fun API calls. Full reconstruction requires an available Astra agent in Codex and may use your client's allowance. The legacy cloud commands are separate and may incur charges. Review [dependencies and services](THIRD_PARTY.md) before using them.

If several models are present, specify the input file. If Blender is missing from PATH, supply its executable path. Resume from a verified project using the [intake and recovery commands](references/run.md). A ready handoff means the inputs are prepared. Modeling and verification follow separately.

## What you get

| Output | Purpose |
| --- | --- |
| `asset.blend` | Editable Blender project with packed textures. |
| `asset.delivery.glb` | Embedded delivery copy checked against the master and reference. |
| Size and triangle summary | Actual bytes, triangle counts, limits and any unresolved conditions. |
| Optional HTML comparison | Linked views, wire overlays and channel inspection. |

Without a matching native Astra GLB, the delivery step preserves the approved master mesh and leaves the triangle-count interval unverified. Preserve the original project when animation, skinning or unusual extensions need additional checks.

## Roadmap

### v1.1.0

The Mecha Warrior example pairs zoomable artwork with the original V2Fun GLB and an independent Blender rebuild. This version includes the full reconstruction prompt, local intake and recovery, sculpting and PBR tools, 147 CC0 material sets, reversible roughness corrections, per-model byte checks and offline comparisons.

## Star history

The chart may be unavailable while this repository is private.

[![Star History Chart](https://api.star-history.com/svg?repos=V2Fun-Research/v2fun-reforge-3d&type=Date)](https://www.star-history.com/#V2Fun-Research/v2fun-reforge-3d&Date)

## Sponsors

<table>
  <tr>
    <td align="center" width="160">
      <a href="https://v2fun.ai/">
        <img src="assets/sponsors/v2fun-square.png" width="96" height="96" alt="V2Fun" />
      </a>
      <br /><strong>V2Fun</strong>
      <br /><sub>3D creation</sub>
    </td>
    <td>
      <strong><a href="https://v2fun.ai/">V2Fun</a></strong> supports the tools that connect a model export to its final delivery. Artists can bring a mesh into Blender, build an editable master and check the exported GLB before sharing it. In the Mecha Warrior example, a reviewer can enlarge the original artwork, count the nine cells in each launcher and compare how the two models divide the feet into segments. The same approach helps a team discuss a specific joint, material boundary or silhouette while keeping its work files and original references on local devices.
      <br /><br /><strong><a href="https://v2fun.ai/">Explore V2Fun →</a></strong>
    </td>
  </tr>
</table>

Maintained by **V2Fun Team**. Share feedback on [V2Fun Discord](https://discord.com/invite/2uBMRp275u).

## Acknowledgments

The viewer uses [Three.js](https://github.com/mrdoob/three.js) and the GLB checks use the [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator). Thanks to [ambientCG](https://ambientcg.com/) for the material library and to the [Scenario](https://github.com/scenario-labs/skills) and [Blender Skills](https://github.com/EL4CTEO/blender-skills) contributors for the sculpting tools.

## License

[MIT License](LICENSE)<br>
Copyright © 2026 V2Fun Team.

The license covers original project code and documentation. [Third-party licenses](THIRD_PARTY.md), trademarks, service access and rights to input and output assets are governed separately.
