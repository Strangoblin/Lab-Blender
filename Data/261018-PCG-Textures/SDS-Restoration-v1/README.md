# SDS-Restoration-v1

把 `C:\Programs\Adobe\SDS` 中的参考材质还原为 Blender 材质库。

这是一版**贴图基准还原**：保留 SDS 导出的 PBR 贴图作为外观基准，在 Blender 中重建材质节点、参数和预览场景。SDS 源目录只读。

## 边界

- 不使用 `Data/261018-PCG-Plants` 或 `Data/261006-PCG` 中的材质、贴图或 PCG 资源。
- 当前不把 SDS 的 Substance 节点图逐节点转换成 Blender 节点；本文件是独立重建的等价材质。
- `SDS-Procedural-v2` 是程序化近似版本；高保真交付以本文件为准。

## 材质

- `SDS_BlueBrick`：BlueBrick；normal flip G = `True`
- `SDS_WoodSquareFloor`：WoodSquareFloor；normal flip G = `True`
- `SDS_BlanksInRow_A`：BlanksInRow / basecolor；normal flip G = `True`
- `SDS_BlanksInRow_B`：BlanksInRow / basecolor2；normal flip G = `True`
- `SDS_Fur`：Fur；normal flip G = `True`
- `SDS_Bird_Blue`：Bird / Blue；normal flip G = `True`
- `SDS_Bird_Orange`：Bird / Orange，PBR 共享自 Bird / Blue；normal flip G = `True`
- `SDS_Bird_White`：Bird / White，PBR 共享自 Bird / Blue；normal flip G = `True`

## 使用

1. 打开 `SDS-Restoration-v1.blend`。
2. 在 `SDS_Restoration_Preview` 场景查看 4×2 平板材质对照。
3. 材质位于 `Material Properties`，名称以 `SDS_` 开头。
4. 每个材质组暴露 `Scale`、`Rotation`、`Normal Strength`、`Height Strength`、`Roughness Scale`、`AO Strength`、`Tint` 和 `Flip Green`。
5. `Normal Strength` 默认 `1.0`；`Height Strength` 默认 `0.0`。SDS 导出的法线贴图已经编码表面起伏，高度图作为可选的位移/额外凹凸控制保留，默认不叠加，避免双重浮雕。
6. `Flip Green` 用于在 DirectX/OpenGL 法线之间切换；默认值记录在材质自定义属性和 `reports/build.json`。

`textures/` 与 `.blend` 必须一起移动。贴图当前使用相对路径引用，未打包，便于继续做程序化替换和 A/B。

## 验证与预览

- `previews/SDS-Restoration-v1.png`：最终 PBR 平板预览（1800×1100）。
- `previews/SDS-Restoration-v1-basecolor.png`：BaseColor 发射对照（1800×1100），用于验证颜色与图案。
- `reports/visual_validation.json`：逐材质 BaseColor 与最终 PBR 的结构、颜色和误差指标。
- `reports/verification.json`：独立重开 `.blend` 后的结构与贴图检查。
- `reports/preview.json`：预览图统计与 8 块材质板的屏幕取样。
- `reports/sds_inventory.json`：SDS 源文件清单与 SHA-256。
- `recovery/SDS-Restoration-v1.blend`：与正式文件 SHA-256 一致的独立恢复副本。
- `recovery/SDS-Restoration-v1-pre-board-20261019.blend`：改用平板预览前的恢复副本。

8 套法线贴图都通过高度梯度与 G 通道的相关性检测，判定为 DirectX 约定（G 向下），因此 `Flip Green` 默认 `True`，由节点组内的 `1 - 2G` 运算换算到 Blender 的 OpenGL 约定。

## 构建脚本

- `.agents/agents/blender-agent/scripts/pcg_textures/build_sds_restoration.py`：复制 SDS 贴图并构建材质库；目标已存在时拒绝覆盖。
- `refine_sds_restoration.py`：把默认高度凹凸归零、重建 4×2 平板预览、生成 BaseColor 对照和更新恢复副本。
- `verify_sds_restoration.py`：独立重开 `.blend` 的验证脚本。
- `render_sds_preview.py`、`analyse_sds_preview.py`、`sample_sds_preview.py`：预览渲染、统计与材质板取样。

## 来源

- SDS 根目录：`C:\Programs\Adobe\SDS`
- 构建时间：见 `reports/build.json`
- Blender：`5.2.0 LTS`

每个源贴图和复制贴图的 SHA-256 见 `reports/build.json`；完整 SDS 文件清单见 `reports/sds_inventory.json`。
