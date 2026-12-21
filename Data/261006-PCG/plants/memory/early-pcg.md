# 植被历史记忆（2026-10 至 2026-12）

本页合并记录旧版整树植被实验的方向、局限与留给新模块化路线的有效依据。完整历史文件留在本地恢复区 `.tmp/pcg-reorg-20261201/recovery/261018-PCG-Plants/`，具体路径见 [历史归档](../archive/README.md)。

## 阶段演化

| 阶段 | 实验范围及结果 | 提炼留存的有效方法 | 淘汰或未解的局限 |
| --- | --- | --- | --- |
| 1. 原型与参考还原（10-18） | GeoTree 0.71 / PCGFlower 调研、松栎物种结构卡、RARA 四树（蒙德/枫丹松/银杏/沉玉 B）还原、个人 `Smooth Normal` 保护 | 真实物种结构差异不可仅靠换叶材替代；`Mesh to Volume → Volume to Mesh → Smooth → Sample Nearest` 代理法线稳定有效 | 外部功能原型与来源资产需单独溯源，不能直接作为通用结构模板 |
| 2. 四树逆向与三层随机（10-18 — 10-23） | 实测点骨架、12 边实测截面、Growth、三层种子、五种主干形态族、7 功能组重构与数据原型 | 主干应做宏观形态族（直立/偏斜/S 弯/低高叉）而非高频噪声；三层种子隔离；Blender 5.2 `Random Value` 整树随机必须显式接常量 `ID` | 121 轴固定容量、3000–5000 节点重耦合、非平面 BFS 截面导致叉口鼓包且无法新增分叉拓扑 |
| 3. 曲线独立与手绘实验（10-24 — 10-25） | 贝塞尔锥管、宏观主干、三层世界空间手绘、单 Curve 多样条、按世界长度设曲线段数与冻结脚本 | 多样条单 Curve 无槽位上限；完整世界矩阵求值；每世界单位分段与周向边数解耦；离散父线段仅缩小子半径不吸移手绘曲线 | 独立封口管叉口未焊接；冻结/恢复脚本操作链路繁琐，受 Blender 原生 Apply 限制 |
| 4. 整合、稀疏拟合与四载体（10-25 — 10-29） | 95/121 轴两锚点 Bézier 稀疏拟合、三层正式版 `PCG-Plants.blend`、枝根修正、精简四种叶簇载体与枝叶关系实测 | 单枝 2–3 点、主干 4–6 点足够表达风格化骨架；只保留 `Quad / Cross 2 / Cross 3 / Diamond 3` 与局部几何契约；实测确认松枝强沿枝（点积 0.92）而阔叶偏叶团（0.30–0.48） | 按样条索引 `pcgp_spline` 硬绑定叶簇，增删样条即漂移；极低段数或部分随机下仍可能现枝根缺口 |
| 5. Codex 重整与模块化转向（12-01 — 12-17） | Codex 会话 `01a2318a` 复盘指出各分部误区，要求部件先行；用户手工准备并迭代 `PCG-Plants-PartB.blend` | 以 `PartB` 封装 `Curve to Mesh`（`uvWS` + 手柄半径 + 每米分段 + `Tangent`）与 `Volume to Mesh`（体积散点 + 法线/切线双对齐），转向 `Main/Part/Detail` 模块化组装 | 历史 10 月 Codex 原始 rollout 已被清理，核心脉络通过 12-01 会话记录与 `.agents/` 参考文档完整保留 |

## 关键历史文档追溯

- 枝叶关系与接触研究：[foliage-branch-relationship-research-20261027.md](../../../../.agents/agents/blender-agent/references/pcg-plants/foliage-branch-relationship-research-20261027.md)
- 独立叶簇与四载体精简：[branch-cluster-object-20261029.md](../../../../.agents/agents/blender-agent/references/pcg-plants/branch-cluster-object-20261029.md) · [foliage-structure-review-20261029.md](../../../../.agents/agents/blender-agent/references/pcg-plants/foliage-structure-review-20261029.md)
- 稀疏曲线与世界空间手绘：[sparse-curves-v6.md](../../../../.agents/agents/blender-agent/references/pcg-plants/sparse-curves-v6.md) · [handdrawn-curves-v1.md](../../../../.agents/agents/blender-agent/references/pcg-plants/handdrawn-curves-v1.md) · [unified-curve-modifier-density-20261025.md](../../../../.agents/agents/blender-agent/references/pcg-plants/unified-curve-modifier-density-20261025.md)
- 树干形态与表面诊断：[trunk-forms-v1.md](../../../../.agents/agents/blender-agent/references/pcg-plants/trunk-forms-v1.md) · [wood-surface-diagnosis-v1.md](../../../../.agents/agents/blender-agent/references/pcg-plants/wood-surface-diagnosis-v1.md)
- 物种结构依据：[species-reference-cards.md](../../../../.agents/agents/blender-agent/references/pcg-plants/species-reference-cards.md)
