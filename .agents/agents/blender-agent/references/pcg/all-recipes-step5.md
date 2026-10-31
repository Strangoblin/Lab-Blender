# 第5步：12套原生配方与统一装配

2026-10-16，本阶段在既有四个真实试点上迁移其余八套配方，以同一注册表和构建定义生成三份独立候选。正式主文件、两份References与Library保持原字节；发布切换、性能优化和归档进入下一阶段。

## 当前交接

| 范围 | 候选 |
|---|---|
| 发布样例，12套 | [PCG-Release-Modular-v1.blend](../../../../../Data/261006-PCG/candidates/refactor-step5/PCG-Release-Modular-v1.blend) |
| 第一批研究，六套 | [PCG-Study-Batch1-Modular-v2.blend](../../../../../Data/261006-PCG/candidates/refactor-step5/PCG-Study-Batch1-Modular-v2.blend) |
| 第二批研究，六套 | [PCG-Study-Batch2-Modular-v2.blend](../../../../../Data/261006-PCG/candidates/refactor-step5/PCG-Study-Batch2-Modular-v2.blend) |

三者均使用 `PCG_Building_Modular_v2`，11个日常公开输入、原8输出；Type／Style菜单和本族Typology保持，Surface／Structure两种子保持。分类直接调用完整配方，不经过第一批／第二批整批master。八阶段为Resolve→Layout→Boundary／Essential／Hosts→Surface→Material→Assembly；必要结构和表层始终读取同一布局。研究文件保留原References全部场景，新追加数据块用 `HistoricalStudy1.`／`HistoricalStudy2.` 命名空间隔离。

| 新迁移ID | 配方 | 实现 |
|---:|---|---|
| 1／3／4 | 英伦乡舍／町屋／东亚近郊住宅 | [batch1_houses.py](../../scripts/pcg/recipes/batch1_houses.py) |
| 5／6／11 | L庭院住宅／回字公寓／裙房塔楼 | [batch2_remaining.py](../../scripts/pcg/recipes/batch2_remaining.py) |
| 8／10 | 英伦混凝土板楼／东亚幕墙塔楼 | [batch1_towers.py](../../scripts/pcg/recipes/batch1_towers.py) |

稳定ID和研究事实仍在冻结的recipes.v1；[recipes.v2](../../scripts/pcg/registry/recipes.v2.json)只登记活动实现、参数映射和准确证据。[统一入口v4](../../scripts/pcg/pipeline/develop_v4.py)提供register-native／build-package／validate-package／preview-package，并转发历史试点命令。

## 验收与证据

[本阶段报告目录](../../../../../Data/261006-PCG/reports/refactor-step5/)保存构建、独立重开、固定视图、实际观察、依赖和历史检查；其中step5-evidence.json绑定源码、三个候选、独立恢复和各家族交付。独立验收不导入构图器：来源与三个候选各求值140个冻结用例和六族上下界12用例，检查8输出的几何、材质及全部旧命名属性；新增core字段另外比对。有限覆盖不代表穷举连续参数或随机池。

八套迁移的全合法语法、尺寸边界、两层种子、宿主和坐标质量检查分别保留在refactor-step5-houses／batch2／towers。较大的完整报告无损gzip保存时，索引绑定原始SHA与字节数，完整数组仍可恢复。十二套默认路由的固定图和三个保存场景总览另行实际观察。恢复副本与各自候选同字节。

八套家族验收合计515用例、501,185项检查、96对匹配固定图；这些是各自有限矩阵的合计。统一三文件另作每份152用例、1,216路输出对照，共3,648路，不能用家族旧报告代替装配后重开。

首次构建收尾JSON因Blender原地改写scene名称列表而失败，参考ID重命名的实时迭代也会改变遍历顺序。当前构建器复制名称及ID列表后再操作；发布v1保持，两份研究仅从它重建为v2。执行源码按attempt保留，构建清单由独立只读恢复器重新求值96路、读取实际阶段并核对参考命名空间，不声称恢复未记录的建图耗时或编译frontier。未接收的研究v1仅为失败取证，不是活动候选；失败记录、研究v2重建及恢复读取器均进入凭据。

## 能力与保持项

新编译保持来源算式、分支／部件顺序、资产身份、原随机盐和Realize／Boolean位置，不修复已知几何债务。近郊住宅隐藏语法8的空材质槽、L公寓重复端柱等来源债务保持并记录。Material采用明确角色，Assembly仅装配；新core属性不混入旧语义指纹。

部分第一批住宅无法从旧域证实wing／安装原点：保留unknown及无效能力标记，不能视作通用可移植Host。高楼屋面设备和楼层饰带采用明确core立面域，原facade_id=-1仍保持。通用屋面／支承／净空schema并未因本轮迁移而全部完成。早期双拼的内部Building Type只在新装配层隐藏，冻结试点不改。

## 下一阶段

先创建受哈希约束的不可变旧来源包，再切换注册来源：当前编译需要冻结主文件中的原叶组，更新后的主文件无法替代它。正式提升须绑定本轮准确候选与证据、协调用户编辑状态、保留正式恢复并独立重开。之后分别实测性能、瘦身发布文件和归档无活动消费者的旧工具；本阶段不声明运行加速。

历史四试点和第1–4步报告保持原字节，[history v3](../../../../tests/verify_pcg_history_v3.py)在三个准确Git锚点核对历史凭据；仅显式活动文档可演进。[依赖v5](../../../../tests/test_pcg_dependencies_v5.py)覆盖运行注册表及两种命名的预览读取器，禁止QA／preview通过直接或间接导入访问生成器。后续配方变更检查其消费者，公共模块变更检查全部活动配方。

当前离线结构检查使用[architecture v2](../../../../tests/verify_architecture_v2.py)：保留冻结旧检查器的全部规则，按Python的字节源码解码识别合法UTF-8 BOM；带签名的新脚本与其凭据不改写。
