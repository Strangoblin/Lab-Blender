# 最简四节点组原型（参数收敛 + Curve-Voronoi SDF 切分）

**[打开 PCG-Plants-Prototype.blend](../../output/PCG-Plants-Prototype.blend)** · [构建脚本](build_prototype.py) · [四树总览](previews/00_overview.png)

| 案例 | 整树实渲对照 | 切分叶簇域（Debug 2） | 叶簇载体（1:1 继承物体尺寸） | 独立叶簇域数 / 耗时 | 成品顶点 / 面 |
| --- | --- | --- | --- | --- | ---: |
| `01_Mondstadt` | [整树对照](previews/01_mondstadt_compare.png) | [彩色叶簇域](previews/01_mondstadt_domains.png) | `Diamond3` 六顶点八面体十字（6v / 12e / 3f，0.88 m） | 14 域 / 56.8 ms | 2,706 / 1,587 |
| `02_Fontaine_Pine` | [整树对照](previews/02_fontaine_pine_compare.png) | [彩色叶簇域](previews/02_fontaine_pine_domains.png) | `Pine_ArchFrond` 拱垂针叶弧面（24v / 6f，0.78 m）+ 尖顶圆锥 `Surface to Mesh` | 43 域 / 93.6 ms | 10,616 / 3,470 |
| `03_Ginkgo` | [整树对照](previews/03_ginkgo_compare.png) | [彩色叶簇域](previews/03_ginkgo_domains.png) | `Diamond3` 六顶点八面体十字（6v / 12e / 3f，0.92 m） | 23 域 / 94.1 ms | 4,006 / 2,449 |
| `04_Chenyu_B` | [整树对照](previews/04_chenyu_b_compare.png) | [彩色叶簇域](previews/04_chenyu_b_domains.png) | `Chenyu_CloudPad` 双层浅凸云垫弧面（10v / 8f，0.87 m） | 32 域 / 113.9 ms | 6,022 / 4,930 |

## 核心四组 + 可选表面补叶组（收敛面板）

设计原则：**凡是已在曲线或原物体上由手作直接控制的属性（粗细、折线度、纵向弯折密度、叶簇物理尺寸），面板绝不重复暴露冲突滑杆；且不为修补无枝区域（如松树尖顶）而往树枝骨架塞入假树枝**。顶层 `PCG_Plant_Minimal` 暴露：

| 所属阶段 / 节点组 | 暴露参数 | 内部收敛默认值 / 手作控制边界 |
| --- | --- | --- |
| `1–2. Curve to Mesh`（主干 & 树枝） | `Radial Segments`（周向边数） | **粗细**由曲线手柄 1:1 物理米制直接控制（`Curve Circle Radius = 0.5`，单侧手柄长度 = 实际管半径）；**折线度**由编辑模式点颜色属性 `折线度` 控制；**纵向段数**固定内部自适应 |
| `3. Mesh to Volume`（整树体积 → 逐枝叶簇域） | `Crown Start`、`Crown End`、`Smooth Iterations` | 内部固定合理默认：`Voxel Size = 0.12 m`、`Max Branch Reach = 0.90 m`、`Cluster Gap = 0.02 m`。利用 `Sample Nearest` 3D Curve-Voronoi 归属 + `For Each (CURVE)` 逐枝 SDF 重建 |
| `4. Volume to Mesh`（逐枝叶簇与平滑法线） | `Volume Shrink`、`Density`、`Align to Normal`、`Align to Tangent`、`Smooth Normal` | **`Volume Shrink` 沿法向安全内缩 + $R^2$ 收缩壳层散点** + **无翻转 3D 枝切线对齐**（先绕 `Z` 偏航再绕 `Y` 俯仰）；**实例大小固定 `1.0`** 直接继承载体原尺寸与缩放 |
| `5. Surface to Mesh`（可选独立补充节点组） | `Surface Mesh`（资产指针）、`Surface Density`（默认折叠） | 专用于弥补无树枝区域（如松树 `Z = 3.95–4.94 m` 尖顶圆锥 `Fontaine_Pine_Tip_Surface`）：直接由辅助表面网格导出**最速下降坡向切线** $T_{\text{slope}} = \text{Normalize}(D - (D\cdot N)N)$（不依赖树枝），执行 Poisson Disk 均匀布点（间距随 $1/\sqrt{\text{Density}}$ 联动）、无翻转坡向对齐并复用平滑法线；未指定表面时零开销输出空几何 |

## 递归打组结构（按曲线 + 体积 + 表面管线分层，共 23 个几何节点组、0 Frame）

外层与内层均用节点组管理（按管线阶段前缀 `曲线 · / 域 · / 叶簇 · / 表面 · / 调试 ·` 归类，通用四色语义配色），单图 5–18 节点一屏可读：

```text
PCG_Plant_Minimal (13 nodes)
├─ 1–2. Curve to Mesh (6 nodes)
│  ├─ 曲线 · 手柄半径提取 (6)
│  ├─ 曲线 · 折线度混合 (18)
│  ├─ 曲线 · 扫掠成网 (7) ──▶ 曲线 · 世界尺度uvWS (8)
│  └─ 曲线 · 表面属性与材质 (6)
├─ 3. Mesh to Volume (8 nodes)
│  ├─ 域 · 整树体素点阵与SDF (5)
│  ├─ 域 · 树枝冠段采样 (6)
│  ├─ 域 · 曲线Voronoi归属与裁剪 (8)
│  └─ [For Each CURVE] 域 · 单枝SDF叶簇域重建 (13)
├─ 4. Volume to Mesh (9 nodes)
│  └─ [For Each INSTANCE]
│     ├─ 叶簇 · 单域法线与种子准备 (7)
│     ├─ 叶簇 · 安全法向内缩 (12)
│     ├─ 叶簇 · 空心壳层散点 (7)
│     ├─ 叶簇 · 双轴对齐与随机缩放 (10)
│     └─ 叶簇 · 实例化与逐域平滑法线 (7)
├─ 5. Surface to Mesh (6 nodes，独立可选表面补叶组)
│  ├─ 表面 · 法线与坡向切线 (10)
│  ├─ 表面 · 均匀布点 (6)
│  ├─ 表面 · 坡向对齐与缩放 (10)
│  └─ 叶簇 · 实例化与逐域平滑法线 (7，跨组复用)
└─ 调试 · 视图切换 (10 nodes)
```

## 调试视图（`Debug View`）

- `0` 整树成品（主干 + 树枝 + 逐域叶簇）
- `1` 仅木部（核对全弯折骨架与 1:1 手柄粗细）
- `2` 彩色叶簇域（按 `branch_id` 染不同柔和色，直观检查 `Mesh to Volume` 的 Curve-Voronoi + SDF 切分结果）
- `3` 折线度热力图（蓝→红，核对编辑模式颜色属性 `折线度`）
