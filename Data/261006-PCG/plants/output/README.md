# 植被阶段交付 · 2026-12-18

**[PCG-Plants-Prototype.blend](PCG-Plants-Prototype.blend)** 是当前唯一的模块化植被原型文件（**1 树干 + 1 树枝 + 1 树叶**四节点组 + **9 参数收敛面板** + `Volume Shrink` 分布体积法向内缩 + 六顶点八面体十字与弧面两类基础载体 + `Mesh to Volume` Curve-Voronoi SDF 切分 + 逐枝独立作用域 `Smooth Normal`）。使用 Blender 5.2 LTS 打开，默认进入 `00_Overview` 四树总览，可切至 `01_Mondstadt`、`02_Fontaine_Pine`、`03_Ginkgo`、`04_Chenyu_B` 查看原版对照。

## 四节点组架构与收敛接口

- **核心四组 + 可选独立表面补叶组**：`1. Curve to Mesh（主干）` → `2. Curve to Mesh（树枝）` → `3. Mesh to Volume（Curve-Voronoi + SDF 切分叶簇域）` → `4. Volume to Mesh（法向内缩分布域 + 逐枝独立作用域叶簇与 Smooth Normal）` + **`5. Surface to Mesh`（可选独立表面补叶节点组，专治松树尖顶等无树枝区域的圆锥表面布点，不破坏树枝结构）** + `调试 · 视图切换`。共 **23 个几何节点组、0 Frame、0 失效连线**。
- **收敛面板（9 个调参项）**：木部仅暴露 `Radial Segments`（粗细 1:1 归手柄长度、`折线度` 归曲线编辑态属性、段数走内部自适应）；叶簇域仅暴露 `Crown Start`、`Crown End`、`Smooth Iterations`；叶簇仅暴露 `Volume Shrink`、`Density`、`Align to Normal`、`Align to Tangent`、`Smooth Normal`（实例大小固定 `1.0`，直接继承叶簇原物体编辑尺寸与缩放）。
- **同步新版树叶纹理**：内置 `textures/output/PCG-Textures-Leaves.blend` 最新 24 个 `PCGL` 着色器节点组与 4 张 1024² 图集。

| 场景 / 案例 | 切分叶簇域 | 基础叶簇载体（Scale = 1.0 继承） | 成品顶点 / 面 | 完整求值耗时 | 预览 |
| --- | --- | --- | ---: | ---: | --- |
| `01_Mondstadt` | 14 个独立枝域 | `Diamond3` 六顶点八面体十字（6v / 12e / 3f） | 2,706 / 1,587 | 60.6 ms | [整树](../workflow/prototype/previews/01_mondstadt_compare.png) · [叶簇域](../workflow/prototype/previews/01_mondstadt_domains.png) |
| `02_Fontaine_Pine` | 43 枝域 + 尖顶圆锥面 | `Pine_ArchFrond` 拱垂弧面（24v / 6f） | 10,616 / 3,470 | 103.3 ms | [整树](../workflow/prototype/previews/02_fontaine_pine_compare.png) · [叶簇域](../workflow/prototype/previews/02_fontaine_pine_domains.png) |
| `03_Ginkgo` | 23 个独立枝域 | `Diamond3` 六顶点八面体十字（6v / 12e / 3f） | 4,006 / 2,449 | 90.9 ms | [整树](../workflow/prototype/previews/03_ginkgo_compare.png) · [叶簇域](../workflow/prototype/previews/03_ginkgo_domains.png) |
| `04_Chenyu_B` | 32 个独立枝域 | `Chenyu_CloudPad` 双层弧面云垫（10v / 8f） | 6,022 / 4,930 | 116.2 ms | [整树](../workflow/prototype/previews/04_chenyu_b_compare.png) · [叶簇域](../workflow/prototype/previews/04_chenyu_b_domains.png) |

## 验证与文件身份

2026-12-18 使用 Blender 5.2.0 LTS（`--factory-startup --background`）独立重开并实渲 9 张 EEVEE 图（总览 + 四例整树对照与彩色叶簇域）：

- 外部链接库数量为 `0`，未打包外部贴图数量为 `0`。
- 详见 [最简四节点组原型说明](../workflow/prototype/README.md) 与 [体积切分方法](../knowledge/foliage-volume-methods.md)。

| 文件 | 状态 | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| [PCG-Plants-Prototype.blend](PCG-Plants-Prototype.blend) | 当前活动原型（2026-12-19，核心四组 + 独立 `Surface to Mesh` 圆锥补叶 + 23 组管线打组版） | 11,619,987 | `69d192f007f4d632f18d952583caf6044f71f19fd98c93acae7488c6f288a990` |
| [PCG-Plants.blend](../../PCG-Plants.blend) | 上级历史代表文件（2026-10-29，三层四案例与手绘示例） | 11,803,415 | `649cb3573fe61c26a6cf492acab78a196a4a2f279bb9c338aca0bfafe19f3975` |

本目录只保留当前交付文件与本文，不累积历史备份或测试副本。
