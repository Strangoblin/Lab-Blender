# SDS-Procedural-v1

按 `C:\Programs\Adobe\SDS` 中四套 Substance Designer 图的输出流程重建的 Blender 程序化材质库。
这里复刻的是**节点组生成六通道材质的过程**，不是把 SDS 导出的贴图重新接一遍。

## 流程

每个 `SDS_Gen_*` 节点组都输出六条通道：

- `BaseColor`：图案底色 + 分层颜色变化 + 污渍/磨损。
- `Height`：图案高度、倒角、缝隙和细噪声。
- `Roughness`：基础粗糙度叠加图案变化。
- `Metallic`：来自 SDS 图的常量或掩膜。
- `Normal`：由 `Height` 经 Bump 生成。
- `AO`：由缝隙/倒角/凹陷掩膜生成的腔体遮蔽。

材质外壳把 `BaseColor × AO` 接到 Principled BSDF，并接上 `Roughness`、`Metallic`、`Normal`。

## 对应关系

| Blender 节点组 | SDS 图 | 主要阶段 |
|---|---|---|
| `SDS_Gen_Brick` | BlueBrick.sbs | 9×30 砖块 tile_generator → bevel → 颜色层 → 腔体 AO |
| `SDS_Gen_WoodPlanks` | WoodSquareFloor.sbs | 1×4 板条 tile_generator → 缝隙/倒角 → 木纹 → 颜色 |
| `SDS_Gen_Blanks` | BlanksInRow.sbs | 2×2 blank 排列 → 倒角 → 纸/塑颜色 → 污渍 |
| `SDS_Gen_Fur` | Fur.sbs | wave 毛束 → 方向扰动 → tile_sampler 毛簇 → 根/梢颜色 |
| `SDS_Gen_Feather` | Bird/*_basecolor | 羽片 cell → 羽枝 wave → 分色 → 高度/AO |

## 参数

生成器暴露 `Scale`、`Rotation`、`Variation`、`Seed`、`Roughness`、`Metallic`、`Normal Strength`、`AO Strength`、`Tint`，以及各图案自己的行列数、缝隙、倒角、颜色。
`Seed` 控制每块砖/每块板的随机差异；`Variation` 控制污渍和颜色层的强度。

## 与 SDS 的差异

SDS 图使用了大量库节点（Bevel、Blur HQ、Slope Blur、HBAO、Curvature Smooth 等），其中 HBAO、Curvature、Slope Blur 是多点邻域采样。
本版用 Blender 的图案边缘距离、腔体掩膜和 Bump 复现同一段流程的输出语义；底色、行列数、缝隙、倒角、粗糙度和颜色取自 SDS 图的参数。
因此这是可编辑的程序化重建，不是逐像素克隆；贴图基准版本仍在 `SDS-Restoration-v1`，可用于 A/B。

## 文件

- `SDS-Procedural-v1.blend`：材质库与 4×2 预览场景。
- `previews/SDS-Procedural-v1.png`：预览渲染。
- `reports/build.json`：材质、参数、节点组统计。
- `reports/graphs/`：从 `.sbs` 解析出的原始节点图与依赖库蓝图（只读分析结果）。
- `recovery/`：与正式文件哈希一致的恢复副本。

## 来源

- SDS 根目录：`C:\Programs\Adobe\SDS`
- 构建时间：`2026-10-18T23:31:21+08:00`
- Blender：`5.2.0 LTS`

SDS 源目录只读；未使用 `261018-PCG-Plants` 或 `261006-PCG` 的材质与 PCG 资源。
