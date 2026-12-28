# 机甲战士

[English](README.md) | [简体中文](README.zh-CN.md)

## 离线查看与复测

在 GitHub 打开[演示文件](index.html)，选择 **Download raw file**，用支持 WebGL 2 和 gzip 解压的新版浏览器双击打开。点击右上角的 **ZH** 切换到中文。原画和两份模型都已内嵌。离线查看无需密钥，也不会重新执行建模。

- 点击「查看原画」放大或保存参考图。拖动任一模型同步旋转，滚轮缩放。观察 A 的四孔发射舱与 B 按原画重新搭建的九孔结构，再对照舱盖、三叉炮口与足趾分件。
- 按 **W** 查看布线。A 显示原始 GLB 三角面，B 可在 Blender 源布线与 GLB 三角面之间切换。两个 GLB 按钮分别下载对应的模型。
- 要重新测试，请先[安装技能](../README.zh-CN.md#quick-start)，将 A 和原画一并交给 Codex，使用[完整激活提示词](../assets/prompt.txt)。完整重建需要可用的 Astra，可能消耗客户端额度。检查交付的 `asset.blend` 和 `asset.delivery.glb`，新一轮建模可能与 B 有差异。

B 在全新 Blender 场景中建模，使用 15 种材质和 6 张 2048² 贴图。背部遮挡区域依据直出模型推断。示例只验证静态装配与导出，未测试关节运动。缺少同件 Astra 原生对照文件，未核验三角面数区间。

## 作品来源

[V2Fun《机甲战士》](https://v2fun.art/gallery/discover/%E6%9C%BA%E7%94%B2%E6%88%98%E5%A3%AB-2129756680660058114?tag=0) 采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可。原画与 A 版模型保持原样。V2Fun Team 重建了 B 版的几何、UV 和 PBR 材质，改编版沿用相同许可。另见 [CC0 材质来源](../THIRD_PARTY.md)和 [Three.js MIT 许可](../assets/three/LICENSE)。
