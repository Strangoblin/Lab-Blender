> **状态（2026-10-25）**：本版本已归档到 `Data/261018-PCG-Textures/archives/`，不再是活动入口。当前正式库见 [sds-texture-library-final.md](sds-texture-library-final.md)。

# SDS Texture Library v1

2026-10-24 交付。Lab-B 第一份正式程序化纹理库为 `Data/261018-PCG-Textures/SDS-Texture-Library-v1/`，正式 `.blend` 与预览由已验收的 v3 模板按字节复制，shader 未在提升版本时重写。

## 正式入口

- 材质库：`Data/261018-PCG-Textures/SDS-Texture-Library-v1/SDS-Texture-Library-v1.blend`
- 说明：`Data/261018-PCG-Textures/SDS-Texture-Library-v1/README.md`
- 预览：`Data/261018-PCG-Textures/SDS-Texture-Library-v1/previews/SDS-Texture-Library-v1.png`
- 清单：`reports/library.json`
- 来源证据：`reports/source-evidence.json`
- 正式验证：`reports/verification.json`
- 恢复副本：`recovery/SDS-Texture-Library-v1.blend`
- 来源模板：`Data/261018-PCG-Textures/SDS-Texture-Template-v3/SDS-Texture-Template-v3.blend`

正式 `.blend` SHA256 为 `98796592c96750b4a47788c88d268f56747c3d2957da447d86d2141c453fd375`，221,956 bytes。预览 SHA256 为 `c8148ddaf38639013c2814af193ce6a549d89c85e9f02979c71c0dcba6e4a295`，1800x760。恢复副本、来源模板和正式文件的 `.blend` 哈希一致。

## 结构与内容

共四个材质：`SDS_T3_BlanksInRow`、`SDS_T3_RustMetalWall`、`SDS_T3_WoodSquareFloor`、`SDS_T3_GrayBrickWall`。内部继续沿用 `SDS_T3_*` 稳定 namespace；只有唯一的 `SDS_T3_BlanksInRow`，旧 `_A/_B` 变体不存在。

九个节点组和 519 个组内节点：

| 组 | 节点 |
|---|---:|
| `SDS_IMG_Common` | 79 |
| `SDS_Tex_BlanksInRow` | 72 |
| `SDS_Tex_GrayBrickWall` | 93 |
| `SDS_Tex_RustMetalWall` | 63 |
| `SDS_Tex_WoodSquareFloor` | 196 |
| 四个 `SDS_Gen_*` | 各 4 |

四个生成器各实例化一次同一个 `SDS_IMG_Common`。共享后段输出 `BaseColor`、`Height`、`Roughness`、`Metallic`、`Normal`、`AO`；生成层输出 12 条结构/边缘/随机/色层语义。所有生成组与材质外壳均无 Image Texture。

## 验证

- 来源 v3：103/103 PASS。
- 正式库：独立 Blender 进程重开，117/117 PASS；覆盖字节哈希、九组结构与节点数、12/6 通道契约、共享 Common、材质 Principled 连线、无图像纹理、四个面板可见、来源工程与证据哈希。
- 预览已人工查看：四面板完整；锈金属为连续锈层，不是初版离散方块。

A/B 归一化直方图距离（越低越接近 SDS）：

| 材质 | BaseColor | Height | Roughness | AO |
|---|---:|---:|---:|---:|
| BlanksInRow | 0.3865 | 0.3633 | 0.2756 | 0.3553 |
| WoodSquareFloor | 0.5381 | 0.2537 | 0.4512 | 0.1808 |

GrayBrickWall 是 BlueBrick 结构的灰调派生，RustMetalWall 是 Lab-B 原创链，均无 SDS 对照图，不做像素等价判断。

## 适用边界

可作为建筑硬表面、UV 平铺 PBR、砖/板/拼花/锈金属的第一份正式基线；也可作为可编辑程序化源头继续派生。不能据此宣称通用程序化材质能力：有机/体积材质、多 UV 集与流线 UV、程序化贴花、高精度置换、复杂物理剥落、布料毛发仍不在范围内。

主要效果差距来自 SDS 的 `Blur HQ`、`Slope Blur`、`HBAO`、`Curvature Smooth` 等邻域采样：Blender Shader Node 没有等价节点，本库用生成层预构造结构与共享 Height/AO 近似。Wood 的 BaseColor/Roughness 距离仍偏高；Blanks 的 Height 低端更深；灰砖缺少崩边和砂浆粗细；锈金属缺少真实拼缝和更细的层间剥落。

## 性能与下一轮

当前 `.blend` 约 217 KiB。预览日志从读取到保存 1800x760 图约 1.06 秒；构建为秒级，但没有记录精确总耗时。没有正式 GPU/实时基准，不能把预览耗时等同于生产帧成本。程序化噪声按像素求值，实时项目应优先烘焙 PBR atlas。

优化顺序：

1. 对 WoodSquareFloor 做采样审计，合并共享噪声坐标与遮罩。
2. 把 `SDS_IMG_Common` 拆成可复用的高度/腔体、粗糙度、调色板、法线子组，减少重复节点。
3. 移除 RustMetalWall 不需要的零接缝分支。
4. 降低不可见 octave，合并 AO/曲率计算。
5. 效果上依次补 Wood 的域扭曲与各向异性、Blanks 的崩边/接缝粗糙度、GrayBrick 的破损与砂浆、Rust 的剥落边界。
6. 实时交付提供 baked atlas、材质实例和 LOD；程序化 `.blend` 保留为源资产。

v1 交付时的下一轮起点为自身；后续已由 [v2](sds-texture-library-v2.md) 接替优化正式入口，`SDS-Texture-Template-v3` 仍只保留为字节一致的来源模板和回归基线。

> 2026-10-24 后续：[SDS Texture Library v2](sds-texture-library-v2.md) 已完成 Common 去重并成为优化正式入口；本页保留 v1 原始基线事实，v1 文件未修改。
