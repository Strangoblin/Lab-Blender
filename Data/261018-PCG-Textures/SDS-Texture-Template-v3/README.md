# SDS-Texture-Template-v3

这是从 `SDS-Procedural-v2` 拆出的模板资产。核心变化不是继续堆叠单体的材质节点，而是把流程分成两层：

1. `SDS_Tex_*`：只负责每种材质的纹理生成，输出结构高度、细节高度和各类语义遮罩。
2. `SDS_IMG_Common`：统一执行高度合并、边缘/腔体、AO、粗糙度分层、颜色混合、Tint 和法线。

## 为什么不是逐节点还原

`BlanksInRow`、`WoodSquareFloor` 和 `BlueBrick` 的 SDS 图都没有解析断链。三图的 Height、AO、Roughness、Normal 共用同一条 `Slope Blur -> HBAO -> Quantize -> Levels` 后段。视觉差距来自 `Blur HQ`、`Slope Blur`、`HBAO`、`Curvature Smooth` 等邻域采样节点：Blender Shader Node 没有等价的逐像素邻域核，因此只能在生成层预先构造平滑结构与腔体，再用 Common 组近似同一语义。

## 组契约

- `SDS_Tex_BlanksInRow`：横向板条、逐行随机、柔和横向色带、细刷痕。
- `SDS_Tex_GrayBrickWall`：顺砌错缝灰砖、逐砖随机、砂浆缝、倒角和底部潮污。
- `SDS_Tex_WoodSquareFloor`：菱形拼花、斜接角板、板缝和定向木纹。
- `SDS_Tex_RustMetalWall`：氧化斑块、剥落锈皮边缘、竖向锈痕和细坑。
- `SDS_IMG_Common`：多套生成器共同实例化的唯一后段处理组。
- `SDS_Gen_BlanksInRow`、`SDS_Gen_RustMetalWall`、`SDS_Gen_GrayBrickWall` 与 `SDS_Gen_WoodSquareFloor`：只做连线组合，输出六通道材质。

## 当前材质

| 材质 | 生成组 | 后段 |
|---|---|---|
| `SDS_T3_BlanksInRow` | `SDS_Tex_BlanksInRow` | `SDS_IMG_Common` |
| `SDS_T3_RustMetalWall` | `SDS_Tex_RustMetalWall` | `SDS_IMG_Common` |
| `SDS_T3_WoodSquareFloor` | `SDS_Tex_WoodSquareFloor` | `SDS_IMG_Common` |
| `SDS_T3_GrayBrickWall` | `SDS_Tex_GrayBrickWall` | `SDS_IMG_Common` |

`SDS_T3_BlanksInRow` 是唯一保留的 BlanksInRow 材质；原先的种子/配色变体已移除。`SDS_T3_RustMetalWall` 是新的原创生成链，用同一组语义输入接入 Common，不采样任何贴图。

`SDS_T3_GrayBrickWall` 使用 8x16 顺砌错缝、逐砖随机、砂浆缝和倒角，再通过 Common 得到中性灰调色板。它参考 `BlueBrick.sbs` 的顺砌结构和表面层次，但独立重设为灰砖，不复用蓝砖颜色。

## 通道对照（SDS vs Blender）

报告见 `reports/ab_compare.json`，视觉对照见 `reports/ab_visuals/`。数值为 SDS 与 Blender 通道直方图距离，越低越接近。

| 材质 | BaseColor | Height | Roughness | AO |
|---|---:|---:|---:|---:|
| BlanksInRow | 0.3865 | 0.3633 | 0.2756 | 0.3553 |
| WoodSquareFloor | 0.5381 | 0.2537 | 0.4512 | 0.1808 |

GrayBrickWall 与 RustMetalWall 尚无 SDS 对照图：灰砖是 BlueBrick 结构的灰调衍生，锈蚀金属是原创材质，均不与参考图做颜色等价判断。

## 文件

- `SDS-Texture-Template-v3.blend`：九组节点、四个材质和 4 面板预览场景。
- `previews/SDS-Texture-Template-v3.png`：模板预览。
- `reports/build.json`：组契约、材质参数、来源和哈希。
- `reports/verification.json`：结构、连线、预览和路径验证。
- `reports/ab_compare.json`、`reports/ab_visuals/`：已有 SDS 材质的分通道指标和对照图。
- `recovery/`：与正式文件哈希一致的恢复副本，并保留重建前版本。

## 下一轮

新增材质时优先新增 `SDS_Tex_<Name>`，让它输出同一组语义信号，再实例化 `SDS_IMG_Common`。不要在每种材质里复制后段；只有确实需要新的邻域语义时，才扩展 Common 的输入契约。

参考案例已整理在 `Data/261018-PCG-Textures/261019-SD-Reference-Expansion`；原始 SDS 图仍为只读源。

- SDS 源：`C:\Programs\Adobe\SDS`
- 构建时间：`2026-10-24T22:05:39+08:00`
- Blender：`5.2.0 LTS`
