# SD-Reference-Expansion-v1

参考 Substance Designer 材质流程与公开 PBR 扫描，新增的 Blender 程序化材质库。
四套 SD 参考用于外观与流程对照，四套 ambientCG 素材用于六通道 PBR 对照；生成器本身完全程序化，运行时不读取任何参考图。

## 材质

| Blender 材质 | 生成器 | 参考类型 | 主要阶段 |
|---|---|---|---|
| `SDS_Ref_PlasterWall` | `SD_Gen_Plaster` | SD 石膏墙 | 噪声斑驳 -> 裂缝网络 -> 掉漆层 -> 细颗粒 -> 高度/AO/法线 |
| `SDS_Ref_RustMetal` | `SD_Gen_RustMetal` | SD 锈金属 | 氧化云 -> 剥落边缘 -> 拉长流痕 -> 凹坑 -> 金属度分离 |
| `SDS_Ref_ClothWeave` | `SD_Gen_ClothWeave` | SD 织物生成器 | 经纬正弦 -> 上下交织 -> 线股随机 -> 绒毛 -> 高度/AO/法线 |
| `SDS_Ref_OldTiles` | `SD_Gen_OldTiles` | SD 旧瓷砖 | 砖格与灰缝 -> 倒角 -> 崩瓷 -> 裂缝 -> 污渍 |
| `BL_Ref_Marble` | `BL_Gen_Marble` | Blender 原生 | 扭曲波纹脉络 -> 云状色差 -> 细颗粒 |
| `BL_Ref_Bark` | `BL_Gen_Bark` | Blender 原生 | 各向异性噪声 -> 竖向脊线 -> 深裂缝 -> 风化色 |
| `BL_Ref_Terrazzo` | `BL_Gen_Terrazzo` | Blender 原生 | 双尺度 Voronoi 骨料 -> 逐块配色 -> 水泥基质 |
| `BL_Ref_PaintedMetal` | `BL_Gen_PaintedMetal` | Blender 原生 | 掉漆遮罩 -> 细划痕 -> 露出钢底 -> 金属度/粗糙度分离 |

每个生成器输出 `BaseColor`、`Height`、`Roughness`、`Metallic`、`Normal`、`AO` 六条通道；
材质外壳把 `BaseColor x AO`、`Roughness`、`Metallic`、`Normal` 接到 Principled BSDF。

## 使用

所有生成器共享 `Scale`、`Rotation`、`Variation`、`Seed`、`Roughness`、`Metallic`、`Normal Strength`、`AO Strength`、`Tint`，并各自暴露图案参数。
`Seed` 控制逐块瓷砖、逐根线股或逐块骨料的随机差异；`Variation` 控制污渍和色层的整体强度。
八个材质位于 4x2 预览场景中，可直接替换到使用 UV 的平面上。

## 参考库

- `references/sd/`：四张第三方 Substance Designer 参考图，仅作外观与流程对照。
- `references/flat/Plaster001`、`Metal063`、`Fabric085`、`Tiles141`：ambientCG 1K PBR 贴图与 1K `.blend` 预览，CC0。
- `references/sources.json`：逐项记录作者、来源 URL、许可、本地文件和 SHA-256。

第三方 SD 参考图版权归原作者所有，本库只保留本地对照用途，不把它们作为生成器输入或对外纹理分发。

## 与 SD 的差异

SDS 图中的 Bevel、Blur HQ、Slope Blur、HBAO、Curvature Smooth 依赖多点邻域采样。
本版用 Blender 的边距、Voronoi 边距、噪声阈值、Bump 和腔体遮罩复现同一段输出语义；它是可编辑的程序化近似，不是逐像素克隆。
四套 Blender 原生材质用于补充程序纹理参考语汇，不声称对应某个具体 SDS 图。

## 文件

- `SD-Reference-Expansion-v1.blend`：八个材质、八个生成器和 4x2 预览场景。
- `previews/SD-Reference-Expansion-v1.png`：预览渲染。
- `reports/build.json`：材质、参数、生成器和哈希清单。
- `reports/verification.json`：结构与预览验证结果。
- `recovery/`：与正式文件哈希一致的恢复副本。
- `references/`：SD 与 PBR 参考素材及来源记录。

## 来源

- Realistic Plaster Wall Material Made with Substance 3D Designer — Lev Poroshin，https://80.lv/articles/realistic-plaster-wall-material-made-with-substance-3d-designer（All rights reserved; third-party visual reference only）
- Rust Material + Breakdown — Alice Halley，https://alicehalley.artstation.com/projects/y4RY6K（All rights reserved; third-party visual reference only）
- Material Development: Metal Floor (Rusted) — Rigel Pascual，https://rigelpascual.com/metalfloorrusted（All rights reserved; third-party visual reference only）
- Free Fabric Generator for Substance — Jaakko Saari (cited by 80 Level)，https://80.lv/articles/free-fabric-generator-for-substance（Free generator; article and screenshots remain third-party visual reference only）
- Free Guide: Creating Old Tiles in Substance Designer — Timothy Dries (cited by 80 Level)，https://80.lv/articles/free-guide-creating-old-tiles-in-substance-designer（Free guide; article and screenshots remain third-party visual reference only）
- Plaster 001 — ambientCG，https://ambientcg.com/view?id=Plaster001（CC0 1.0）
- Metal 063 — ambientCG，https://ambientcg.com/view?id=Metal063（CC0 1.0）
- Fabric 085 — ambientCG，https://ambientcg.com/view?id=Fabric085（CC0 1.0）
- Tiles 141 — ambientCG，https://ambientcg.com/view?id=Tiles141（CC0 1.0）

- 构建时间：`2026-10-19T01:37:45+08:00`
- Blender：`5.2.0 LTS`
