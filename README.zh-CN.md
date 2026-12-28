<div align="center">

<a href="https://v2fun.ai/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg" />
    <img src="assets/logo.svg" width="250" height="100" alt="V2Fun" />
  </picture>
</a>

# V2Fun Reforge 3D

**在 Blender 中重建三维模型，交付前重新打开 GLB 核对效果。**

这款 Codex 技能支持本地模型重建、锁定几何的材质返修和 GLB 压缩。从已导出的模型开始，有原画时可一并提供。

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

| 模型 | 对照内容 | 打开 |
| --- | --- | --- |
| 机甲战士 · Mecha Warrior | 放大原画，对照两个版本的驾驶舱、九联装发射器、三叉炮和分段式足部。 | [离线演示](example/index.html) · [操作说明](example/README.zh-CN.md) |

| 版本 | 三角面数 | GLB 大小 |
| --- | ---: | ---: |
| A · V2Fun 直出原件 | 500,004 | 26.65 MB（26,645,996 字节） |
| B · Blender 独立重建版 | 85,796 | 18.41 MB |

B 版在 Blender 中重新建模。表中数据分别来自两套不同的网格。因缺少同件 Astra 原生 GLB，本例未核验三角面数区间。

**作品来源**　[V2Fun《机甲战士》](https://v2fun.art/gallery/discover/%E6%9C%BA%E7%94%B2%E6%88%98%E5%A3%AB-2129756680660058114?tag=0)（[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)）。原画和 A 版模型保持原样。V2Fun Team 在 Blender 中重新制作了 B 版的几何、UV 和材质。

GitHub 文件页展示源码。请选择 **Download raw file**，双击下载好的 HTML，用支持 WebGL 2 和 gzip 解压的新版浏览器打开。原画和两个模型均已内嵌，可断网查看。点击右上角的 **ZH** 切换到中文。

## What it does

- 读取本地 GLB、FBX、OBJ 或 Blender 工程，结合多视角、可选原画和前版 GLB 重建或重雕。
- 材质返修时锁定已认可的几何和 UV，单独查看底色、法线、金属度、粗糙度与环境光遮蔽。
- 压缩内嵌贴图，检查文件体积、材质绑定和通道误差。有同件 Astra 原生模型时，可以按三角面区间评估闭合整环减面。
- 按需生成同步旋转、布线对比或批量图鉴。

请准备有权使用的模型。只有照片时，需先取得模型。新建本地项目无需连接 Bridge 或提供 V2Fun API 密钥。

## How it works

1. **核对输入。** 检查来源、登记摘要并建立本地副本。没有独立原画时，从本次网格渲染定位用的参考视图。
2. **确认可改范围。** 重建先看轮廓、截面与接触点。仅返修贴图时锁定已确认的几何和 UV。仅压缩时直接使用已验收的 GLB。
3. **重新打开导出文件。** 在 Blender 和目标查看器内对照实际成品与母版。逐件检查交付体积是否同时不超过母版的 40% 和对应 V2Fun 原件的 80%。如有未达标项，保留母版并说明原因。

详见[流程选择](references/production.md)、[仅精修材质](references/texture-revision.md)和[交付预算](references/glb-budget.md)。

## Quick start

### 安装到 Codex

获得仓库访问权限后，克隆仓库或通过 **Code → Download ZIP** 下载，解压到 `~/.codex/skills/v2fun-reforge-3d/`。去掉解压目录名中的分支后缀。使用自定义 `CODEX_HOME` 时，放入其下的 `skills/v2fun-reforge-3d/`。确保 `SKILL.md` 直接位于该目录。升级时把工作项目保留在技能目录以外，整包替换技能后重新加载 Codex。

准备 Python 3.10 以上版本、Pillow 11 以上版本、NumPy、Node.js 18 以上版本和支持 glTF 的 Blender。在虚拟环境中进入技能目录运行以下命令。

```sh
python3 -m pip install "Pillow>=11" numpy
python3 -B scripts/flow.py --help
python3 -B modules/materials/scripts/cc0_library.py verify
```

### 附上本地模型

在 Codex 中附上本地模型。如有原画或同件 Astra 原生 GLB，可一并提供。复制下方的[完整提示词](assets/prompt.txt)调用 `$v2fun-reforge-3d`。默认交付可编辑的 Blender 工程和内嵌贴图的 GLB。[机甲战士离线演示](example/README.zh-CN.md)单独提供。

```text
请用 $v2fun-reforge-3d 处理我交给 Codex 的 V2Fun 模型。直接读取本地文件，不调用 V2Fun API。只交付可编辑的 Blender 工程（.blend）和内嵌贴图的模型（.glb），不生成图鉴、对比网页或评分报告。
先对照原画和 V2Fun 白模，多视角校准轮廓、比例、厚度和装配关系。原画决定可见设计，模型用于推断背面与遮挡结构。没有原画时以模型和随附材质为准。若只精修贴图，锁定已确认的几何和 UV。
完整重建时，由 Astra 在 Blender 中依次完成大形、中等结构和高频细节雕刻。复核关节、承托、穿插和圈选区域。按材质处理倒角、软硬边、磕碰和划痕，布料褶皱要符合固定点、重力和受压关系。
分层制作 PBR 材质。按原画分区校准 BaseColor（底色）中值，从授权材质库提取底纹、磨损和氧化细节。按真实材质分别控制 Normal（法线）、Roughness（粗糙度）和 Metallic（金属度）。磨损沿结构跨越 UV 接缝，近景复核纹素密度、清晰度和拉伸。
按结构、原画和材质校准 AO（环境光遮蔽）黑位。只在干缝和折谷添加可关闭的 Roughness 修正层，增量为 0.30 ×（1 − AO）× 积灰权重，保护滑动面。颗粒和划痕的局部粗糙度跨度可达 0.50。保持分区中值和其他图层不变，复检关闭后能否还原。
保留母版，交付 GLB 大小须同时不超过母版的 40% 和 V2Fun 原件的 80%。有同件 Astra 原生模型时，按需做四边面整环减面，保持布线规整，验证三角面数满足 Astra 原生 < Skill 交付 < V2Fun 直出。缺少该参照时保留原网格。重新导入 GLB 复检轮廓、装配、UV 和 PBR 通道，在回复中注明文件大小、三角面数和未达标项。
```

本地导入和重建不调用 V2Fun API。完整重建需要 Codex 可调度的 Astra，可能消耗客户端额度。旧版云端命令另行运行，可能产生费用，使用前请阅读[依赖和服务说明](THIRD_PARTY.md)。

有多个模型时请明确指定输入文件。系统路径中找不到 Blender 时，传入可执行文件的完整路径。已有项目按[导入和恢复命令](references/run.md)校验后继续。交接就绪表示已准备好输入，重建和验收还需单独执行。

## What you get

| 成果 | 用途 |
| --- | --- |
| `asset.blend` | 可编辑的 Blender 工程，已打包贴图。 |
| `asset.delivery.glb` | 内嵌资源的交付版，已对照母版和原件检查。 |
| 体积和面数摘要 | 实际字节数、三角面数、预算和未达标项。 |
| 可选 HTML 图鉴 | 同步视角、布线叠加和通道检查。 |

没有同件 Astra 原生 GLB 时，交付阶段保留已确认的母版网格，并注明未验证三角面数区间。涉及动画、蒙皮或特殊扩展时，保留源工程并另行核实。

## Roadmap

### v1.1.0

机甲战士示例支持放大原画，对照 V2Fun 原始 GLB 和 Blender 独立重建版。本版提供完整重建提示词，支持本地导入与恢复，集成雕刻和 PBR 工具、147 套 CC0 材质、可逆粗糙度调整、逐件体积检查和离线对照。

## Star history

私有仓库的星标趋势图可能无法显示。

[![Star History Chart](https://api.star-history.com/svg?repos=V2Fun-Research/v2fun-reforge-3d&type=Date)](https://www.star-history.com/#V2Fun-Research/v2fun-reforge-3d&Date)

## Sponsors

<table>
  <tr>
    <td align="center" width="160">
      <a href="https://v2fun.ai/">
        <img src="assets/sponsors/v2fun-square.png" width="96" height="96" alt="V2Fun" />
      </a>
      <br /><strong>V2Fun</strong>
      <br /><sub>三维创作</sub>
    </td>
    <td>
      <strong><a href="https://v2fun.ai/">V2Fun</a></strong> 支持这套从模型导出到成品交付的工具。创作者可以把网格带进 Blender，制作可编辑的母版，并在分享前复核导出的 GLB。以机甲战士为例，查看者可以放大原画，数一数每个发射器的九个发射孔，再对照两版模型的足部如何分段。团队也可以用同样的方法讨论具体的关节、材质边界或轮廓差异，把工作文件和原始参考资料留在本地设备上。
      <br /><br /><strong><a href="https://v2fun.ai/">了解 V2Fun →</a></strong>
    </td>
  </tr>
</table>

维护方为 **V2Fun Team**。欢迎通过 [V2Fun Discord](https://discord.com/invite/2uBMRp275u) 反馈问题。

## Acknowledgments

查看器使用 [Three.js](https://github.com/mrdoob/three.js)，GLB 校验使用 [Khronos glTF Validator](https://github.com/KhronosGroup/glTF-Validator)。感谢 [ambientCG](https://ambientcg.com/) 提供材质素材，感谢 [Scenario](https://github.com/scenario-labs/skills) 和 [Blender Skills](https://github.com/EL4CTEO/blender-skills) 的贡献者提供雕刻工具。

## License

[MIT License](LICENSE)<br>
Copyright © 2026 V2Fun Team.

许可适用于项目原创代码和文档。[第三方组件](THIRD_PARTY.md)、商标、服务访问、输入素材与输出资产的权利分别适用各自条款。
