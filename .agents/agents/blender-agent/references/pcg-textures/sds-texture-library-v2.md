> **状态（2026-10-25）**：本版本已归档到 `Data/261018-PCG-Textures/archives/`，不再是活动入口。当前正式库见 [sds-texture-library-final.md](sds-texture-library-final.md)。

# SDS Texture Library v2

2026-10-24 交付。v2 是 [v1 正式纹理库](sds-texture-library-v1.md) 的 `SDS_IMG_Common` 去重版，保留 v1 的全部公开组名、接口、生成器和材质；v1 未修改，继续作为原始基线与回滚参考。

## 正式入口

- 优化版材质库：`Data/261018-PCG-Textures/SDS-Texture-Library-v2/SDS-Texture-Library-v2.blend`
- 说明：`Data/261018-PCG-Textures/SDS-Texture-Library-v2/README.md`
- 预览：`Data/261018-PCG-Textures/SDS-Texture-Library-v2/previews/SDS-Texture-Library-v2.png`
- 清单：`reports/library.json`
- 来源与等价证据：`reports/source-evidence.json`
- 独立验证：`reports/verification.json`
- 恢复副本：`recovery/SDS-Texture-Library-v2.blend`

`.blend` SHA256 为 `8c01ca4e21b5a4da76bdd07dccb37608ce7ab5547a31940c718c10a79a9777a3`，219,539 bytes。预览 SHA256 为 `b5c41da7880d157915e2beb0b5f883d7d13f47b89b1e52da5e0d6960e590f0bc`，1800x760。恢复副本与正式 `.blend` 哈希一致。

## 去重结果

| 指标 | v1 | v2 |
|---|---:|---:|
| `SDS_IMG_Common` 节点 | 79 | 63 |
| Common 连线 | 124 | 107 |
| 总组内节点 | 519 | 503 |
| 精确重复组 | 3 | 0 |
| 可移除重复节点 | 4 | 0 |

具体做法：

- 共享 `Detail Height - 0.5`、`Broad Tone - 0.5`、`Fine Streak - 0.5`、`Cell Random - 0.5`、`Grime Mask - 0.5`。
- 将 `+0.018*(Fine-0.5)` 与 `+0.075*(0.5-Fine)` 折叠为 `-0.057*(Fine-0.5)`。
- 高度乘加链改为代数等价的 `MULTIPLY_ADD`。
- AO 每条贡献改为单个 `MULTIPLY_ADD`，权重与累计顺序不变。
- 调色板、粗糙度量化、Bump/Normal、AO 权重、生成器契约和材质参数未改。

## 验证

- 独立 Blender 5.2 进程重开 v2，**164/164 PASS**。
- 验证覆盖 v1 基线哈希、v2/恢复副本哈希、九组结构与节点数、63/107 Common、503 总节点、所有公开接口与 v1 逐项一致、四生成器唯一 Common 实例、材质 Principled 连线、无图像纹理、预览四面板、文档/证据与基准哈希。
- 新鲜重复审计：0 个精确重复组、0 个可移除节点。
- 1800x760 预览：平均绝对差 `6.6888e-09`，最大差 `1/255`，超过 `1/255` 的像素为 0，PSNR 105.81 dB。
- 四材质 × 六通道（32-bit EXR 自发光渲染）：24/24 通过。`BaseColor`、`Roughness`、`Metallic` 逐位相同；`Height`、`Normal`、`AO` 仅有浮点重排/FMA 误差，整体最大绝对差 `1.49e-6`。
- 预览已人工查看：BlanksInRow、RustMetalWall、WoodSquareFloor、GrayBrickWall 四面板完整，结构与 v1 一致。

## 性能

同机 EEVEE、1800x760、三次温渲染中位数：v1 `0.594038 s`，v2 `0.590290 s`，约 -0.63%，属于运行噪声。节点/连线减少是真实结构收益，但不能据此宣称显著的生产渲染性能提升。

后续优先审计 `SDS_Tex_WoodSquareFloor` 的重复噪声采样、移除 `SDS_Tex_RustMetalWall` 不需要的零接缝分支，并评估 Common 子组拆分。实时项目优先烘焙 PBR atlas、材质实例与 LOD。

## 适用边界

与 v1 相同：建筑硬表面、UV 平铺 PBR、砖/板/拼花/锈金属的可编辑程序化源资产。不是通用有机/体积材质系统，也不覆盖多 UV 集、流线 UV、程序化贴花、高精度置换或复杂物理剥落。与 Substance Designer 仍是语义近似，不是逐像素克隆。

## 证据

- `reports/build.json`：构建输入、输出、哈希和节点变化。
- `reports/common-duplicate-audit.json`：Common 精确重复审计。
- `reports/v1-v2-comparison.json`：预览差异。
- `reports/channel-comparison.json`：四材质六通道差异。
- `reports/benchmark-v1.json`、`reports/benchmark-v2.json`：同机预览基准。
- `reports/verification.json`：独立重开验证。
- `reports/source-evidence.json`：来源、变换和证据哈希。