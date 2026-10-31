# Blender 知识索引

| 任务 | 资源 |
|---|---|
| 项目身份与资产 | [Project Context](../../agents/blender-agent/memory/project-context.md)、[Memory Index](../../agents/blender-agent/memory/MEMORY.md) |
| 连接与多实例 | [MCP Connection](../../agents/blender-agent/memory/blender-mcp-connection.md)、[Editor Platform](../../agents/blender-agent/platforms/blender-editor.md) |
| 节点与 socket | [blender-node-reference](../../skills/blender-node-reference/SKILL.md) |
| NPR shader 库 | [Style Shader](../../agents/blender-agent/memory/style-shader-node-group.md)、[文件结构](../../agents/blender-agent/memory/blend-file-structure.md) |
| SDS 程序化纹理库 | [正式版](../../agents/blender-agent/references/pcg-textures/sds-texture-library-final.md)、[Data 入口](../../../Data/261018-PCG-Textures/README.md)；唯一正式 `.blend`，Common 63 节点/107 连线，总 503，四材质、九组，含灰砖建筑案例；v1/v2 已归档 |
| Voronoi 几何节点 | [Dense Voronoi Fill](../../agents/blender-agent/memory/dense-voronoi-fill.md) |
| 独立建筑 PCG 研发与扩展 | [研发入口](../../agents/blender-agent/workflows/building-pcg-development.md)、[当前工具](../../agents/blender-agent/scripts/pcg/README.md)、[模块契约](../../agents/blender-agent/references/pcg/module-contracts-v1.md) |
| 曲线植被 PCG | [树类首轮试点](../../agents/blender-agent/references/pcg-plants/tree-pilot-v1.md)、[当前工具](../../agents/blender-agent/scripts/pcg_plants/README.md)、[植被Data入口](../../../Data/261018-PCG-Plants/README.md)；松／栎固定拓扑＋原生GN控制，保留个人Smooth Normal。前期资料见[研究计划](../../agents/blender-agent/references/pcg-plants/research-plan-20261018.md) |
| 树与叶片纹理生成器 | [当前入口](../../agents/blender-agent/references/pcg-plants/generators-v1.md)；参考还原已由用户确认，夏栎／云杉实时GN骨架与参数叶图、Folded／Crossed及独立调试；树龄下一阶段 |
| 四树资产逆向生成器 | [当前主线](../../agents/blender-agent/references/pcg-plants/reverse-assets-v1.md)；按建筑式逆向流程提取已确认四树的曲线／截面、叶片家族和实测形变，默认重建布局再开放变异；独立重开与木／叶分开比较 |
| 树龄与分层随机 | [当前主线](../../agents/blender-agent/references/pcg-plants/growth-v1.md)、[设计边界](../../agents/blender-agent/references/pcg-plants/age-randomization-plan.md)；四树语义分层、树干／枝系／叶冠独立随机、测量容量内成长；尚无新分枝拓扑或实际年数标定 |
| 树干随机同质化 | [数据原型随机](../../agents/blender-agent/references/pcg-plants/trunk-prototypes-v1.md)；Auto按3赤松／3橡树数据原型及相关变量变化，银杏资产回退，支持固定原型与六种子对照；保留[旧显式形态族](../../agents/blender-agent/references/pcg-plants/trunk-forms-v1.md)，仍受原枝序容量约束 |
| 植被节点管理／曲线表面 | [模块](../../agents/blender-agent/references/pcg-plants/plant-modules-v1.md)、[凸起与细分诊断](../../agents/blender-agent/references/pcg-plants/wood-surface-diagnosis-v1.md)、[树干数据与限制](../../agents/blender-agent/references/pcg-plants/trunk-data-customization-plan.md)；7阶段真实组、共用形变、9节点顶层；数据已接Auto随机，实测截面半径／接枝仍需独立修正后再细分 |
| 贝塞尔拟合／木部随机实验 | [实验入口](../../../Data/261018-PCG-Plants/experiments/bezier-cone-v1/README.md)、[拟合随机说明](../../agents/blender-agent/references/pcg-plants/bezier-fit-random-v1.md)；现有v2原位延伸：121轴四点拟合、本族实测根手柄、独立控制点与低频半径随机，父挂点递归限幅在表面变化后。Live默认随机0并保留蒙德6／8，四个多种子Lab，对照65／32；不替换主线或融合接枝 |
| 宏观主干／简化控制面板 | [整体主曲线](../../agents/blender-agent/references/pcg-plants/macro-trunk-random-v1.md)；现有实验v2原位升级，整树共用Master、cut侧尾保留、首枝容量内重映射，宏观／枝／表面种子独立；七项展开、旧四点折叠，Macro0精确旁路；219＋48、UI桥接15、正式重开34通过 |
| 手绘曲线植被 | [手绘方案](../../agents/blender-agent/references/pcg-plants/handdrawn-curves-v1.md)、[文件与用法](../../../Data/261018-PCG-Plants/experiments/handdrawn-curves-v1/README.md)；树干／树杈／树枝三个物体，各支持多条样条；完整世界矩阵求值及扫掠，源线位置保持，父关联仅限半径。60独立检查、20最终读回，正侧源线／表面／宿主变换对照已观察；旧8槽版仅留历史 |
| 单Curve／六参数共用工作流 | [当前曲线修改器密度修订](../../agents/blender-agent/references/pcg-plants/unified-curve-modifier-density-20261025.md)、[成品与用法](../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/README.md)；曲线4随机＋表面2随机，Curve Segments per Unit在曲线修改器，独立于Surface Quality；Apply脚本只冻结当前输出。单Curve多样条、Radius倍率及导出回接，106增量＋47正式读回，默认589曲线点／3986面；原生Apply仍受限，叉口未融合 |
| 风格化参考资产还原 | [还原入口](../../agents/blender-agent/references/pcg-plants/reference-restoration-v1.md)；RARA原网格／UV／贴图四树，已由用户确认，保留独立叶部调试供生成器对照 |
| 稀疏曲线拟合 | [正式版及控制点用法](../../agents/blender-agent/references/pcg-plants/sparse-curves-v6.md)；四案例实测中心线及半径、原叶簇与原版对照，158项独立检查及45项重开通过；分叉为独立管段 |
| 叶簇与枝条关系研究 | [四案例与真实物种资料](../../agents/blender-agent/references/pcg-plants/foliage-branch-relationship-research-20261027.md)；松针叶枝片按推定宿主轴呈明显方向性，需单独标注图案根点；仅研究，叶随机与枝根尚未修改 |
| 独立叶簇物体与枝根 | [操作与限制](../../agents/blender-agent/references/pcg-plants/branch-cluster-object-20261029.md)；Quad、双／三交叉、三菱形及树叶对象输入；[其他结构仅评估](../../agents/blender-agent/references/pcg-plants/foliage-structure-review-20261029.md)，未加入文件。程序枝根改善但Surface极低段数及少量随机状态仍有缺口 |
| 植被三层正式版／原版对照 | [当前实施与范围](../../agents/blender-agent/references/pcg-plants/reference-compare-v5.md)；6b607bc3四案例原簇恢复、手绘独立6/12/3，真原RARA八mesh＋原shader驱动在右侧同尺度对照，独立collection不入产品；281独立＋45重开、8预览。最新只要求曲线骨架大致相符，不按表面或叶冠精确等价验收；材质颜色/Smooth/Density20/FloatCurve延续 |
| 游戏叶簇与枝叶面片 | [优化计划](../../agents/blender-agent/references/pcg-plants/foliage-cluster-optimization-plan.md)、[RARA原文件结构审计](../../agents/blender-agent/references/pcg-plants/rara-local-audit-20261018.md)；历史单末枝实验保留，当前新生成器用额外foliar短枝，不混用原轴烘焙替换合同 |
| PCG 正式交付、来源与恢复 | [最终整合交接](../../agents/blender-agent/references/pcg/finalization-step6.md)；三份正式文件已更新，v3 注册表从不可变来源包构建全新版本 |
| PCG 检查与外观验收 | [按变更验证](../../skills/pcg-change-validation/SKILL.md)、[几何优先验收](../../skills/pcg-geometry-review/SKILL.md) |
| PCG 历史与恢复 | [归档入口](../../../Data/261006-PCG/archives/README.md)、[源码归档索引](../../../Data/261006-PCG/archives/source-20261017/index.json)、[项目事实](../../agents/blender-agent/memory/building-pcg.md)；需要追溯时在独立目录恢复历史工具 |
| 历史 PCG 分类及地域原型 | [类型＋风格整合](../../agents/blender-agent/references/building-pcg-type-style-integration.md)、[地域原型与提炼](../../agents/blender-agent/references/building-pcg-reference-studies.md) |
| 历史框架随机实验 | [框架实施与验收](../../agents/blender-agent/references/building-pcg-frame-implementation.md)、[框架组成方案](../../agents/blender-agent/references/building-pcg-framework-randomization-plan.md) |
| 历史第二批建筑参考与两层适配 | [六类原型、顺序与适配边界](../../agents/blender-agent/references/building-pcg-batch2-reference-studies.md)、[固定框架与明显中层方案](../../agents/blender-agent/references/building-pcg-batch2-middle-v2.md) |
| 自动化 | [Scripts](../../agents/blender-agent/scripts/README.md)、[MCP CLI](../../agents/blender-agent/cli/blender-mcp.md)、[Background CLI](../../agents/blender-agent/cli/blender-background.md) |
| 导入与场景审计 | [Workflows](../../agents/blender-agent/workflows/README.md)、[Skills](../../skills/README.md) |
| 安全与诊断 | [安全规则](../../rules/blender-safety.md)、[历史经验](../../agents/blender-agent/references/safety.md)、[错误模式](../../agents/blender-agent/references/error-patterns.md) |

库存和历史 memory 不是实时状态，操作前仍需读取实际场景。
