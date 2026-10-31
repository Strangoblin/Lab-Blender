# SDS-Procedural-v2

仿照 `C:\Programs\Adobe\SDS` 中 Substance Designer 节点组的输出流程，重建的 Blender 程序化材质库。
这里复刻的是**节点组生成六通道材质的过程**：图案生成或平铺 -> 倒角与模糊 -> 色层与磨损 -> 高度、法线、粗糙度、AO。SDS 导出的贴图只作为对照参考。

## 流程

每个 `SDS_Gen_*` 节点组都输出六条通道：

- `BaseColor`：图案底色 + 分层颜色变化 + 污渍或磨损。
- `Height`：图案高度、倒角、缝隙和细噪声。
- `Roughness`：基础粗糙度叠加图案与污渍变化。
- `Metallic`：来自 SDS 图的常量为 0。
- `Normal`：由 `Height` 经 Bump 生成。
- `AO`：由缝隙、倒角和凹陷生成的腔体遮罩。

材质外壳把 `BaseColor x AO` 接到 Principled BSDF，并接上 `Roughness`、`Metallic`、`Normal`。

## 对应关系

| Blender 节点组 | SDS 图 | 主要阶段 |
|---|---|---|
| `SDS_Gen_Brick` | BlueBrick.sbs | 9x30 错缝砖 tile_generator -> 缝隙与倒角 -> 砖面色层 -> 粗中细噪声 -> 高度/AO/法线 |
| `SDS_Gen_WoodPlanks` | WoodSquareFloor.sbs | 1x4 板条 tile_generator -> 缝隙与倒角 -> 拉伸木纹与年轮 -> 木材色层 -> 高度/AO/法线 |
| `SDS_Gen_Blanks` | BlanksInRow.sbs | 单张面板（tile_generator x=1）-> 边框倒角 -> 横向色带 -> 污渍 -> 高度/AO/法线 |
| `SDS_Gen_Fur` | Fur.sbs | 毛束波形 -> 倒角 -> 方向扰动 -> 20x40 tile_sampler -> 根部/梢部/毛簇色 -> HBAO 语义的 AO |
| `SDS_Gen_Feather` | Bird/*_basecolor | 羽片 cell -> 羽枝波形与羽轴阴影 -> 三套配色 -> 高度/AO/法线 |

## 使用

八个材质共享五个生成器。生成器暴露 `Scale`、`Rotation`、`Variation`、`Seed`、`Roughness`、`Metallic`、`Normal Strength`、`AO Strength`、`Tint`，以及各自的图案参数。
`Seed` 控制每块砖、每块板或每个毛束单元的随机差异；`Variation` 控制污渍和颜色层的强度。

## 与 SDS 的差异

SDS 图使用了 Bevel、Blur HQ、Slope Blur、HBAO、Curvature Smooth 等库节点，其中 HBAO、Curvature 和 Slope Blur 依赖多点邻域采样。
本版用 Blender 的图案边距、腔体遮罩和 Bump 复现同一段输出语义。它是可编辑的程序化重建，不是逐像素克隆；原始导出的贴图基准仍在 `SDS-Restoration-v1`。

## 文件

- `SDS-Procedural-v2.blend`：材质库、五个生成器和 4x2 预览场景。
- `previews/SDS-Procedural-v2.png`：预览渲染。
- `reports/build.json`：材质、参数和节点组统计。
- `reports/graphs/`：从 `.sbs` 解析出的原始节点图。
- `reports/palette.json`：从 SDS 导出图提取的线性色板。
- `recovery/`：与正式文件哈希一致的恢复副本。

## 来源

- SDS 根目录：`C:\Programs\Adobe\SDS`
- 构建时间：`2026-10-22T22:55:31+08:00`
- Blender：`5.2.0 LTS`

SDS 源目录只读；未使用 `261018-PCG-Plants` 或 `261006-PCG` 的材质与 PCG 资源。
