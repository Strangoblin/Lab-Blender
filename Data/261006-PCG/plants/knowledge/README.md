# 植被知识

[四案例正式单文件](../../PCG-Plants.blend) · [模块化开发工作流](../workflow/README.md) · [参考与观察点](../reference/README.md) · [阶段记录](../memory/README.md)

本目录收录从历史实验与 Codex 开发记录中筛选出的**有效、可模块化复用**的 PCG 植物资产构建方法，舍弃旧版整树逆向拟合与重耦合流程。整体对齐分部三层分工：**Main（基于曲线的树干）**、**Part（以 PartB 为基准的树枝模块）**、**Detail（基于体积的树叶层）**。

## 知识索引

| 正文 | 适用范围 |
| --- | --- |
| [PartB 树枝模块规范](partb-module.md) | 原 `PartB` 模块起源与在当前统一原型中的接口演进（1:1 手柄半径、仅暴露 `Radial Segments`） |
| [曲线树干与枝架方法](trunk-curve-methods.md) | 保留弯折的稀疏 Bézier 骨架、Blender 5.2 `CURVES` 编辑态 `折线度`、1:1 手柄半径、`uvWS` 与枝根贴合 |
| [体积树叶层与叶簇方法](foliage-volume-methods.md) | `Mesh to Volume` Curve-Voronoi + SDF 切分、`Volume Shrink` 法向内缩、$R^2$ 壳层散点、无翻转 3D 对齐、`Surface to Mesh` 表面补叶与两类基础载体 |
| [物种结构原则与历史避坑](species-and-pitfalls.md) | 阔叶与针叶的骨架/体积分布差异、手作与程序化分界线，以及历史流程中保留与淘汰方法的明确清单 |

## 三分支模块化架构（42 个递归节点组，0 Frame）

```text
PCG-Plants.blend（树木 + 灌木 + 植株三分支共用基础子组）
├─ 树木 · PCG_Plant_Minimal
│  ├─ 1–2. Curve to Mesh · 主干与树枝（纯曲线手作驱动，仅暴露 Radial Segments）
│  ├─ 3. Mesh to Volume · 整体体积切分叶簇域（Crown Start / Crown End / Smooth Iterations）
│  ├─ 4. Volume to Mesh · 逐枝叶簇与平滑法线（Volume Shrink / Density / 双对齐 / Smooth Normal）
│  └─ 5. Surface to Mesh · 可选独立表面补叶（专治松树尖顶等无树枝区域）
├─ 灌木 · PCG_Bush（任意体积双模式叶簇灌木）
│  ├─ 1. 体积 · 输入解析与代理构建（宿主 Geometry 自动回退 / 可选 Volume Object + SDF 平滑代理）
│  ├─ 2. 布点 · 表面与体积双模式（SDF 安全内缩 + Surface Poisson 均布 / Volume 三维抖动填充）
│  ├─ 3. 灌木 · 双轴对齐与随机缩放（无翻转 3D 坡向/法向对齐 + Random Spin + 1:1 载体继承）
│  └─ 4. 叶簇 · 实例化与逐域平滑法线（跨分支直接复用树木子组）
└─ 植株 · PCG_Flower（树木曲线架构变体，仅暴露 Segments）
   ├─ 1. Curve to Mesh · 茎（复用曲线基础子组，1:1 手柄半径 + 折线度 + uvWS，仅开放 Segments）
   ├─ 2–3. Curve to Prefab · 叶 / 花（曲线驱动预制件弯曲缩放，无翻转 Z-Up 标架 + Tilt + Radius）
   └─ 4. Endpoint to Prefab · 蕊（直接实例化于每条茎曲线顶梢并沿切向对齐）
```

使用规则前先区分**模块接口**与**旧版全树数据**：已归档旧版 [PCG-Plants-20261029.blend](../archive/legacy/PCG-Plants-20261029.blend) 中 121 轴固定拓扑与实测截面仅作历史对照，不作为新模块的底层依赖。
