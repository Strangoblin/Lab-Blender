# 植被参考

## 模块化原型与基准

[PCG-Plants.blend](../../PCG-Plants.blend) 是当前模块化植被正式单文件（由原手工树枝 `PCG-Plants-PartB.blend` 及 `output/PCG-Plants-Prototype.blend` 演进而来，原 `PartB` 已退场，其 2026-11-07 初版备份留存于 [历史归档](../archive/README.md)）。文件内置四树总览及四个带原版并排对照的案例场景。

- **木部观察点**：选中 `<案例>_Main_Trunk` 或 `<案例>_Part_Branches` 进编辑模式，调整 Bézier 控制柄观察 1:1 物理米制粗细控制，修改点颜色属性 **`折线度`**（配宿主 `Debug View = 3`）观察平滑曲线与硬朗折线的局部混合。
- **体积切分与表面补叶观察点**：切换 `Debug View = 2` 观察 `Mesh to Volume` 经 Curve-Voronoi + SDF 切分得到的彩色逐枝叶簇域（以及 `02_Fontaine_Pine` 顶部的 `Fontaine_Pine_Tip_Surface` 圆锥补叶面）；比较阔叶（`Mondstadt / Ginkgo` 用 6 顶点 `Diamond3`、`Chenyu_B` 用 `Chenyu_CloudPad`）与针叶（`Fontaine_Pine` 用 `Pine_ArchFrond` + 无翻转 3D 下垂对齐 + `Surface to Mesh` 尖顶）在 `Volume Shrink`、`Align to Normal`、`Align to Tangent` 上的差异。

## 历史风格化案例对照

原外层 2026-10-29 旧版现已归档至 [PCG-Plants-20261029.blend](../archive/legacy/PCG-Plants-20261029.blend)，保留四个风格化参考案例与手绘场景，只作观察依据，不作为新模块的代码/节点依赖：

| 场景 | 可观察的结构要点 | 历史实测参考 |
| --- | --- | --- |
| `PCGP_Fontaine_Pine` | 单主导干、分层枝轮、针叶枝片沿枝轴展开及枝间留白 | 叶簇主轴与枝切线绝对点积中位数 `0.920`，须用根部枢轴载体与高切线对齐 |
| `PCGP_Mondstadt` | 短干多骨干阔叶、末枝支撑的蓬松叶团与冠内空隙 | 叶簇主轴与枝切线点积中位数 `0.303`，适合体积外法线主导分布 |
| `PCGP_Ginkgo` | 清晰主干、高叉开放骨架与末枝扇叶小团 | 叶簇主轴与枝切线点积中位数 `0.481`，高 `Crown Start` 保留 V 叉可见性 |
| `PCGP_Chenyu_B` | 深色优雅枝干与扁平分层云团留白 | 叶簇主轴与枝切线点积中位数 `0.747`，低 `Hull Z Scale` 塑造分层云垫 |
| `PCGP_Handdrawn` | 直接由作者多样条曲线驱动木部与叶冠的布局关系 | 三正交菱形载体（6 点 / 12 边 / 3 面）与 `PGR_Smooth_Normal_User` 代理法线 |

详细测量依据见 [枝叶关系研究](../../../../.agents/agents/blender-agent/references/pcg-plants/foliage-branch-relationship-research-20261027.md) 与 [真实物种结构卡](../../../../.agents/agents/blender-agent/references/pcg-plants/species-reference-cards.md)。

## 纹理分部联动参考

树叶着色与平铺贴图由纹理分部独立维护并已同步至当前原型：

- [树叶 UV Cycle 资产](../../PCG-Textures.blend)（`PCGL • UV Cycle` 场景）：最新版含 24 个 `PCGL` 着色器节点组与 4 张 1024² 图集，支持 `Roots Down`（针叶根点朝下）与 `Leaves per Sprig` 控制，接口见 [纹理节点说明](../../textures/knowledge/README.md)。
