# 植被阶段交付 · 2026-12-24

**[PCG-Plants.blend](../../PCG-Plants.blend)** 是唯一正式植被单文件，统一包含 **树木（Tree）+ 灌木（Bush）+ 植株（Flower）三大分支**（**9 场景、42 个无 Frame 递归几何节点组、0 失效连线、0 重复几何节点组、0 外部链接库、0 未打包贴图**）。使用 Blender 5.2 LTS 打开，默认进入 `00_Overview` 全植被三分支总览（四树 + 四灌木 + 两植株），可切换以下场景独立查看与编辑。

## 三分支架构与收敛接口

1. **树木分支 · `PCG_Plant_Minimal`**（`01_Mondstadt`、`02_Fontaine_Pine`、`03_Ginkgo`、`04_Chenyu_B`）
   - 核心四组 + 可选独立 `Surface to Mesh`：`1. Curve to Mesh（主干）` → `2. Curve to Mesh（树枝）` → `3. Mesh to Volume（Curve-Voronoi + SDF 切分）` → `4. Volume to Mesh（Volume Shrink 法向内缩 + 逐枝独立作用域叶簇与 Smooth Normal）` + `5. Surface to Mesh`（松树尖顶补叶）+ `调试 · 视图切换`。
   - 仅暴露 9 个调参项，同步内置 [PCG-Textures.blend](../../PCG-Textures.blend) 最新 24 个 `PCGL` 着色器组与 4 张 1024² 图集。
2. **灌木分支 · `PCG_Bush`**（`05_Bush_Overview`、`06_Bush_Mode_Compare`）
   - 复用树木 `叶簇 · 实例化与逐域平滑法线`、1:1 叶簇载体契约（`Diamond3` / `Chenyu_CloudPad` / `Pine_ArchFrond`）与 `PCGL • UV Cycle` 材质（零重复贴图）。
   - 支持直接挂在任意网格物体上（自动读取宿主 `Geometry`），亦支持 `Volume Object` 外部体积覆盖；通过 `Scatter Mode` 切换 **`Surface`（密度联动 Poisson Disk 表面均布）** 与 **`Volume`（三维抖动点阵均匀填充）**，并经 `-Volume Shrink` SDF 安全内缩与 `Debug View 0–3`（成品 / 布点 / 代理体积 / 平滑法线 RGB）校验。
3. **植株分支 · `PCG_Flower`**（`07_Flower_Default`、`08_Flower_Variants`）
   - 树木曲线架构的生产级变体，仅开放 **`Segments`** 1 个几何参数（茎截面圆环段数）+ `Assets` 槽位与 `Debug View 0–3`：
     - `1. Curve to Mesh · 茎`：沿用树木 `CURVES` 规范（1:1 手柄半径 + 编辑态 `折线度` + `uvWS`），复用 `曲线 ·` 基础子组。
     - `2–3. Curve to Prefab · 叶 / 花`：叶与花瓣全部预制件化，由 `Leaf Curves` / `Petal Curves` 沿样条平滑弯曲、等比缩放（支持无翻转 Z-Up 标架、`Tilt` 与 `Radius`）。
     - `4. Endpoint to Prefab · 蕊`：直接将 `Prefab_Stamen` 实例化于每条茎曲线的顶梢端点并沿切向对齐（多茎花簇自动逐梢配蕊）。

| 场景 | 分支 | 内容摘要 | 成品顶点 / 面 | 预览 |
| --- | --- | --- | ---: | --- |
| `00_Overview` | 全植被总览 | 4 树 + 4 灌木 + 2 植株统一展示 | 集合实例总览 | [全植被总览](../workflow/prototype/previews/00_overview.png) |
| `01_Mondstadt` | 树木 | 14 枝域 + `Diamond3` 六顶点八面体十字 | 2,706 / 1,587 | [整树](../workflow/prototype/previews/01_mondstadt_compare.png) · [叶簇域](../workflow/prototype/previews/01_mondstadt_domains.png) |
| `02_Fontaine_Pine` | 树木 | 43 枝域 + 尖顶圆锥 `Surface to Mesh` + `Pine_ArchFrond` | 10,616 / 3,470 | [整树](../workflow/prototype/previews/02_fontaine_pine_compare.png) · [叶簇域](../workflow/prototype/previews/02_fontaine_pine_domains.png) |
| `03_Ginkgo` | 树木 | 23 枝域 + `Diamond3` 六顶点八面体十字 | 4,006 / 2,449 | [整树](../workflow/prototype/previews/03_ginkgo_compare.png) · [叶簇域](../workflow/prototype/previews/03_ginkgo_domains.png) |
| `04_Chenyu_B` | 树木 | 32 枝域 + `Chenyu_CloudPad` 双层弧面云垫 | 6,022 / 4,930 | [整树](../workflow/prototype/previews/04_chenyu_b_compare.png) · [叶簇域](../workflow/prototype/previews/04_chenyu_b_domains.png) |
| `05_Bush_Overview` | 灌木 | 丘状（Surface）/ 拱顶绿篱（Volume）/ 云团（Surface）/ 针叶（Volume）四灌木 | 414–1,632 / 207–408 | [灌木总览](../workflow/prototype/previews/05_bush_overview.png) |
| `06_Bush_Mode_Compare` | 灌木 | 同一凹 L 形体积并排对照 `Surface` 与 `Volume` 双模式 | 同体积双模式对照 | [双模式对照](../workflow/prototype/previews/06_bush_mode_compare.png) |
| `07_Flower_Default` | 植株 | 标准玫瑰（曲线驱动茎/叶/花 + 顶梢蕊预制件，仅 `Segments` 参数） | 2,815 / 2,258 | [标准植株](../workflow/prototype/previews/07_flower_default.png) |
| `08_Flower_Variants` | 植株 | 同一套预制件纯曲线三变体（玫瑰 / 开放花 / 三茎花簇） | 三形态曲线对照 | [植株三变体](../workflow/prototype/previews/08_flower_variants.png) |

## 验证与文件身份

2026-12-24 使用 Blender 5.2.0 LTS（`--factory-startup --background`）独立重开合并后的 `PCG-Plants.blend` 复核并实渲：

- 四棵原树成品顶点数与面数与合并前逐一完全一致；42 个几何节点组无 `.001` 重复、无新增重复着色器组或贴图、`frames = 0`、`invalid_links = 0`、`libs = 0`、`unpacked_imgs = []`。
- 可复现构建脚本位于 [build_prototype.py](../workflow/prototype/build_prototype.py)、[build_bush.py](../workflow/bush/build_bush.py)、[build_flower.py](../workflow/flower/build_flower.py) 与 [merge_plants.py](../workflow/merge_plants.py)。

| 文件 | 状态 | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| [PCG-Plants.blend](../../PCG-Plants.blend) | 唯一正式交付（2026-12-24 合入树木 + 灌木 + 植株三分支；9 场景、42 个无 Frame 递归几何节点组） | 11,736,638 | `0ba8bf7cc8fb2b215fa09d9a10579cf15e541613dedb397c0338d903beaf52b4` |
| `archive/legacy/PCG-Plants-20261029.blend` | 原外层历史代表文件（2026-10-29，三层四案例与手绘示例，已移入 `archive/legacy/`） | 11,803,415 | `649cb3573fe61c26a6cf492acab78a196a4a2f279bb9c338aca0bfafe19f3975` |

本目录只保留本文。后续修改正式文件，复核后更新记录，不在这里累积 `.blend` 副本、临时预览或 `.blend1`。
