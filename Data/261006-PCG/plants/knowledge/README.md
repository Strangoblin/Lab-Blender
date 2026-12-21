# 植被知识

[四案例统一原型](../output/PCG-Plants-Prototype.blend) · [模块化开发工作流](../workflow/README.md) · [参考与观察点](../reference/README.md) · [阶段记录](../memory/README.md)

本目录收录从历史实验与 Codex 开发记录中筛选出的**有效、可模块化复用**的 PCG 植物资产构建方法，舍弃旧版整树逆向拟合与重耦合流程。整体对齐分部三层分工：**Main（基于曲线的树干）**、**Part（以 PartB 为基准的树枝模块）**、**Detail（基于体积的树叶层）**。

## 知识索引

| 正文 | 适用范围 |
| --- | --- |
| [PartB 树枝模块规范](partb-module.md) | 原 `PartB` 模块起源与在当前统一原型中的接口演进（1:1 手柄半径、仅暴露 `Radial Segments`） |
| [曲线树干与枝架方法](trunk-curve-methods.md) | 保留弯折的稀疏 Bézier 骨架、Blender 5.2 `CURVES` 编辑态 `折线度`、1:1 手柄半径、`uvWS` 与枝根贴合 |
| [体积树叶层与叶簇方法](foliage-volume-methods.md) | `Mesh to Volume` Curve-Voronoi + SDF 切分、`Volume Shrink` 法向内缩、$R^2$ 壳层散点、无翻转 3D 对齐、`Surface to Mesh` 表面补叶与两类基础载体 |
| [物种结构原则与历史避坑](species-and-pitfalls.md) | 阔叶与针叶的骨架/体积分布差异、手作与程序化分界线，以及历史流程中保留与淘汰方法的明确清单 |

## 核心四组 + 可选表面补叶架构（23 个递归节点组，0 Frame）

```text
PCG_Plant_Minimal（模块化组装）
├─ 1–2. Curve to Mesh · 主干与树枝（纯曲线手作驱动，仅暴露 Radial Segments）
│  ├─ 数据：保留弯折的 Blender 5.2 CURVES（1:1 手柄长度控半径 + 编辑态点颜色属性「折线度」）
│  └─ 管线：手柄半径提取 → 折线度混合 → 扫掠成网（uvWS）→ 表面属性与材质
├─ 3. Mesh to Volume · 整体体积切分叶簇域（仅暴露 Crown Start / Crown End / Smooth Iterations）
│  └─ 管线：整树体素点阵与 SDF + 树枝冠段采样 → 3D Curve-Voronoi 归属 → For Each(CURVE) 单枝 SDF 重建
├─ 4. Volume to Mesh · 逐枝叶簇与平滑法线（Volume Shrink / Density / 双对齐 / Smooth Normal；Scale=1.0）
│  └─ 管线：For Each(INSTANCE) 法线准备 → 安全法向内缩 → R² 壳层散点 → 无翻转 3D 对齐 → 逐域平滑法线
└─ 5. Surface to Mesh · 可选独立表面补叶（专治松树尖顶等无树枝区域，不破坏树枝骨架）
   └─ 管线：表面法线与最速下降坡向切线 → Poisson Disk 均匀布点 → 坡向对齐 → 复用平滑法线
```

使用规则前先区分**模块接口**与**旧版全树数据**：旧版 [PCG-Plants.blend](../../PCG-Plants.blend) 中 121 轴固定拓扑与实测截面仅作历史对照，不作为新模块的底层依赖。
