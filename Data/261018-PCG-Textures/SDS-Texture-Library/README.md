# SDS Texture Library — 正式版

2026-10-25 交付。`Data/261018-PCG-Textures/SDS-Texture-Library/` 是 Lab-B 的唯一正式程序化纹理库；这里是活动入口，不再保留并行的正式版本。

## 入口与交付物

- 正式 `.blend`：`SDS-Texture-Library.blend`
- 恢复副本：`recovery/SDS-Texture-Library.blend`
- 纹理总览：`previews/SDS-Texture-Library.png`，1800×760
- 案例主视角：`previews/SDS-Building-Case.png`，1600×1000
- 案例细节：`previews/SDS-Building-Case-Detail.png`，1600×1000
- 清单：`reports/library.json`
- 构建：`reports/build.json`
- 渲染：`reports/renders.json`
- 建筑案例：`reports/building-case.json`
- 来源证据：`reports/source-evidence.json`
- 独立验证：`reports/verification.json`

- 文件大小：419,608 bytes
- SHA256：`030f4bd16480090ab272bdc24be3f95f7bb3e8487302a0a0d0cd29cc780c9a3b`
- recovery 与正式文件哈希一致
- Blender：5.2.0 LTS
- 独立验证：154/154 PASS

## 节点结构

九个 SDS 组共 503 个组内节点：

| 组 | 节点 | 连线 |
|---|---:|---:|
| `SDS_IMG_Common` | 63 | 107 |
| `SDS_Tex_BlanksInRow` | 72 | 115 |
| `SDS_Tex_GrayBrickWall` | 93 | 148 |
| `SDS_Tex_RustMetalWall` | 63 | 90 |
| `SDS_Tex_WoodSquareFloor` | 196 | 314 |
| 四个 `SDS_Gen_*` | 各 4 | 39/40/39/39 |

- 四个 `SDS_Gen_*` 各只实例化一次 `SDS_IMG_Common`。
- Common 输出固定为 `BaseColor`、`Height`、`Roughness`、`Metallic`、`Normal`、`AO`。
- 生成层继续输出 12 条结构、边缘、随机和颜色语义。
- 精确重复组为 0，可移除重复节点为 0。
- 所有 SDS 组与材质均无 `ShaderNodeTexImage`。

Common 去重保持 v2 的等价结果：节点 79→63，连线 124→107，总组内节点 519→503；`BaseColor`、`Roughness`、`Metallic` 逐位相同，`Height`、`Normal`、`AO` 仅有浮点重排误差（最大 `1.49e-6`）。

## 四个原始材质

| 材质 | 生成组 | 外观 |
|---|---|---|
| `SDS_T3_BlanksInRow` | `SDS_Gen_BlanksInRow` | 横向板材、逐行随机、倒角唇边、细划痕 |
| `SDS_T3_GrayBrickWall` | `SDS_Gen_GrayBrickWall` | 顺砖错缝灰砖、逐砖随机、砂浆缝、倒角 |
| `SDS_T3_RustMetalWall` | `SDS_Gen_RustMetalWall` | 连续氧化斑块、锈边、竖向锈痕、细坑 |
| `SDS_T3_WoodSquareFloor` | `SDS_Gen_WoodSquareFloor` | 人字拼花、斜接板缝、定向木纹 |

材质、组名和公开接口保持 v2 命名，替换旧文件不需要改下游材质名或参数。

## 建筑案例

案例场景 `SDS_Building_Case` 使用 `PCG_Modular_release.12 Georgian Raised-entry Terrace [Fixed size]` 的 evaluated 静态网格副本。

- 对象：`SDS_Case_Georgian_Terrace`
- 几何：7,612 顶点 / 5,679 面
- 尺寸：约 18.1 × 13.14 × 15.7 m
- 源材质槽：15 个 `B3.*`
- 案例材质：13 个 `SDS_Case_*`，允许同一材质服务多个槽
- 保留原始 polygon material index 分布：`{0:5, 1:32, 2:3279, 3:576, 4:234, 5:54, 6:36, 8:43, 9:450, 10:840, 11:18, 12:112}`
- UV：`SDS_BoxProjection`，世界空间 box projection，1.8 m tile，外向面 U 方向翻转
- 无修改器、无外部库依赖、无图像纹理
- 源 `261006-PCG.blend` 未修改，SHA256 `02aa7efb2576216c9f9521e3ee856e7c2b05ee02d5241aba2470751280af3acd`

| 源材质 | 案例材质 | 基础生成器 |
|---|---|---|
| `B3.brick` | `SDS_Case_Brick_Main` | `SDS_T3_GrayBrickWall` |
| `B3.brick_dark` | `SDS_Case_Brick_Dark` | `SDS_T3_GrayBrickWall` |
| `B3.ivory` | `SDS_Case_Painted_Render` | `SDS_T3_BlanksInRow` |
| `B3.stone` | `SDS_Case_Stone_Trim` | `SDS_T3_GrayBrickWall` |
| `B3.stone_dark` | `SDS_Case_Stone_Dark` | `SDS_T3_GrayBrickWall` |
| `B3.wood` | `SDS_Case_Joinery` | `SDS_T3_BlanksInRow` |
| `B3.wood_light` | `SDS_Case_Door_Wood` | `SDS_T3_BlanksInRow` |
| `B3.plaster` | `SDS_Case_Painted_Render` | `SDS_T3_BlanksInRow` |
| `B3.roof` | `SDS_Case_Roof_Slate` | 案例专用交错板岩瓦 |
| `B3.glass` | `SDS_Case_Glass` | 简单 Principled 玻璃 |
| `B3.metal` | `SDS_Case_Metal` | 案例专用清洁金属（无锈蚀） |
| `B3.metal_light` | `SDS_Case_Metal_Light` | 案例专用清洁金属（无锈蚀） |
| `B3.terracotta` | `SDS_Case_Terracotta` | 程序化陶土 |
| `B3.concrete` | `SDS_Case_Stone_Trim` | `SDS_T3_GrayBrickWall` |
| `B3.sign` | `SDS_Case_Metal` | 案例专用清洁金属（无锈蚀） |

`B3.roof` 在源建筑中是暗蓝灰、非金属、粗糙表面，因此案例采用板岩/瓦片屋顶，而不是金属屋顶。库内仍保留独立的 `SDS_T3_RustMetalWall` 正式材质与总览面板；只有建筑案例的屋顶和金属件改为瓦片与清洁金属。

场景内另有 `SDS_Case_Camera`、`SDS_Case_Detail_Camera`、三盏区域灯、太阳、地面和 `SDS_Case_Paving`。案例只存在于 `SDS_Building_Case`，不影响四面板预览场景。

## 验证

独立 Blender 5.2 进程重新打开正式 `.blend`，154/154 PASS，覆盖：

- 正式与 recovery 哈希、清单与预览哈希。
- 九个组名称、节点数、连线数；Common 63/107 和 503 总节点。
- Common 输出契约、无图像纹理、精确重复组 0、可移除重复节点 0。
- 四个原始材质及其 `SDS_Gen_*` 引用。
- 案例顶点/面数、尺寸、UV、15 个有效材质槽、polygon material index 分布、无修改器。
- 屋顶板岩瓦结构、非金属响应，以及清洁金属不引用锈蚀生成器。
- 两个场景、双相机、灯光、地面，以及案例不进入纹理预览场景。
- 归档 v1/v2 文件和源建筑哈希。

## 重建

```powershell
$blender = 'C:\Programs\Blender\Blender Foundation\Blender 5.2\blender.exe'
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/build_sds_texture_library_final.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/render_sds_texture_library_final.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/finalize_sds_texture_library.py
& $blender -b --python .agents/agents/blender-agent/scripts/pcg_textures/verify_sds_texture_library_final.py
```

构建脚本从 `archives/SDS-Texture-Library-v2/` 读取去重后的 Common 基线。如果归档目录不存在，先恢复 v2 或修改脚本中的 `SOURCE_LIBRARY`。

## 效果边界

正式版适合建筑硬表面的 UV 平铺 PBR 源资产：砖、木板、拼花、锈金属、涂装和石材。它不是通用有机或体积材质系统，也不覆盖多 UV、流线 UV、程序化贴花、高精度置换和复杂物理剥落。

与 Substance Designer 的主要差距是邻域采样近似：`Blur HQ`、`Slope Blur`、`HBAO`、`Curvature Smooth` 在 Blender Shader Node 中没有逐像素等价节点。木纹 BaseColor/Roughness、板材 Height 低端、灰砖破损以及锈金属层间剥离仍是最值得继续打磨的效果方向。

## 性能方向

当前 `.blend` 约 408 KiB，EEVEE 后台纹理总览和案例图均在数秒内完成；这不是生产实机性能基准。Common 已无精确重复，继续减节点应优先审计 WoodSquareFloor 的重复噪声、RustMetalWall 的零接缝分支，再评估 Common 子组拆分。实时项目应优先烘焙 PBR atlas、材质实例和 LOD，程序化文件保留为源资产。

## 归档

- v1：`../archives/SDS-Texture-Library-v1/SDS-Texture-Library-v1.blend`，SHA256 `98796592c96750b4a47788c88d268f56747c3d2957da447d86d2141c453fd375`
- v2：`../archives/SDS-Texture-Library-v2/SDS-Texture-Library-v2.blend`，SHA256 `8c01ca4e21b5a4da76bdd07dccb37608ce7ab5547a31940c718c10a79a9777a3`

归档仅用于回滚和证据对照，不是活动入口。
