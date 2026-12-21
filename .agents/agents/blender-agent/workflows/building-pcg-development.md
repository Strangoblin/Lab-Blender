# 建筑 PCG 旧版研发记录

本页记录整栋配方路线。新研发从[建筑部件工作流](../../../../Data/261006-PCG/buildings/workflow/README.md)进入；旧注册表、脚本、资产路径和报告用于[历史追溯](../../../../Data/261006-PCG/buildings/memory/README.md)，依赖原工作区布局。

重整前的主文件为三批18套完整配方：旧12套尺寸控制保持，第三批6套为固定尺寸双种子类型。历史模块边界见[模块契约](../references/pcg/module-contracts-v1.md)。

第三批研究及当前整合见[首层与基座系统](../references/pcg/batch3-ground-floor-plan.md)。六族双种子已作为稳定ID12–17接入主文件；旧参考及逐阶段样例保留在References，旧New Zealand House塔裙房继续退出活动参考。屋顶／上部结构随机与任意尺寸尚未扩展。

当前展示（2026-11-03）按民房／公寓／高楼分三行，各六套。用户确认维多利亚联排ID0与乔治式排房ID12转入公寓展示组；旧生成器路由分类保持，展示属性独立记录。前12套按展示组统一尺寸预设，36样例等比调整为9／18／65米展示高并落地；固定第三批保留原生尺寸、楼层及节点。此为保存样例的展示归一化，参数后续变化不自动重算缩放。入口为`current.py showcase-normalize / showcase-validate`，准确身份和恢复见[展示记录](../../../../Data/261006-PCG/reports/showcase-normalization/evidence-v2.json)。不以此扩大第三批尺寸认证范围。

## 日常工作

1. 明确稳定配方ID、受影响模块、预期变化和保持项；从[活动注册表](../scripts/pcg/registry/recipes.v4.json)定位实现、来源和直接消费者。
2. 用 [pcg-change-validation](../../../skills/pcg-change-validation/SKILL.md) 选择必要检查。文档和字节保持的归档不运行 Blender；配方变动只覆盖活动依赖闭包；发布才做交付范围完整回归。
3. 建筑结果用 [pcg-geometry-review](../../../skills/pcg-geometry-review/SKILL.md)：先几何与语义，再对风险部位精查；新原型、外观变化、未解异常及最终代表样本触发视觉。
4. 改打包或序列化时，先完成一个样本的构建、保存、独立重开，再批处理。必要检查通过后停止；报告保存摘要、失败、未覆盖与证据引用，逐例数据只存一份。
5. 授权写入时遵守[安全规则](../../../rules/blender-safety.md)：确认目标和用户编辑、独立恢复、候选保存后独立验收。准确字节提升与正式重开单独执行。

这两份 skill 规定检查选择和证据复用条件。build提供严格核对输入与编译依赖的已接受整包复用；通用跨参数求值缓存、建筑语义检查与自动投影比较尚未实现。不能以规则文本代替实际检查，或将数值等价当作质量、视觉与性能认证。

## 建筑扩展流程

| 步骤 | 交接内容 |
|---:|---|
| 1 | 现实类型研究卡：重复构造、地域／年代／用途、不可泛化特征及来源边界 |
| 2 | 固定原型：确认风格、主体、院／廊／入口与支承 |
| 3 | 参数、域、宿主、材料角色及确定性节点流：Resolve → Layout → Boundary／Essential／Hosts → Surface → Material → Assembly |
| 4 | 完整兼容中层及容量条件，再接 Structure Seed |
| 5 | 实际宿主上的兼容部件与种子隔离，再接 Surface Seed |
| 6 | 按变更验收准确候选，保存恢复和交付证据 |

方法见[先原型、后部位、再PCG](../references/building-pcg-reference-studies.md)。新增内容追加稳定ID与本族序号；日常接口保留类型／风格／完整户型、基本参数及表层／中层两个种子。框架关系由完整配方决定。

## 当前交付与工具

[第三批整合](../references/pcg/batch3-ground-floor-plan.md#接入18配方主文件2026-10-18)记录当前18配方主交付。`integrate`从两份不可变原生载体组装，`catalog_v4`复用原分类流追加新ID，第三批仍按原生八阶段直接执行，尺寸限制在界面及State显式记录。`integration-validate --mode full`检查18默认×8输出、54新组合、六个固定尺寸诊断和12分类边界，依赖闭包相同时复用旧质量／视觉证据。正式提升用 `integration-promote`，确认用同读取器 `--mode confirm --accepted-qa`；确认只核准确字节、默认场景、36保存绑定与9代表路由，不重跑矩阵。旧 `build / slim / promote / confirm`用于两批基线，不能代替18配方整合链。

[第6步交接](../references/pcg/finalization-step6.md)记录两批来源冻结、三文件正式切换与独立确认；[第5步交接](../references/pcg/all-recipes-step5.md)保留12套真实八阶段和原接受候选的历史事实。Library及三份References在本次主整合中保持原字节。

开发工具见[PCG脚本入口](../scripts/pcg/README.md)，当前为 [current.py](../scripts/pcg/pipeline/current.py)，不转发历史命令。重建指定明确版本和全新目标；编译输入从不可变来源包解析，已替换的正式文件不作为旧叶组来源。

第三批使用 `ground-pilot / ground-validate` 执行英伦公寓试点，`tower-pilot / tower-validate` 执行英伦经典大厦试点；新增四类从 `families-pilot / families-validate` 进入，构建 `--scope EA-A|EA-T|BR-H|EA-H|all`。先以EA-A完成一次保存及独立重开smoke，再批量构建四类。实现位于 `studies/ground_floor/`，`CONFIG / plan(mode) / build_assets()`分别声明身份、真实占据盒域／宿主和固定／宿主资产，由 `gn/ground_families.py`编译八阶段；固定上部Body参与Boundary，首层实际围护按描述重建。

预览用 `study-preview --scenes` 指定受影响视图。各类原 `_Pilot`、`_Base_0/1/2`和已有 `_Base_Comparison`保持，`Base Mode`继续用于确定性比较。[确定性阶段凭据](../../../../Data/261006-PCG/reports/batch3-families/evidence-v1.json)及SHA保留历史身份，Four-Families-v2继续作为本轮不可变来源。

Structure Seed阶段（2026-10-18）从 `seed-pilot / seed-validate --scope BR-H|EA-H|BR-A|EA-A|BR-T|EA-T|all`进入。新增组仅公开32位 `Structure Seed`，按稳定族盐及首层通道31001选择兼容v1的完整首层态；固定上部0与首层0／1／2合法，尚未扩展屋顶、Surface Seed、通用尺寸或生产注册。候选默认 `B3_Seeded_Overview`展示六族18实例并注明缩放；各类 `_Seeded`为米制对照，`B3_Seeded_Definitions`存定义。候选、恢复及验收准确身份统一在[第三批研究记录](../references/pcg/batch3-ground-floor-plan.md)绑定。

当前表层阶段从 `surface-pilot / surface-validate`进入，范围同六族ID。`*_Detailed`只复制master、Resolve和Surface，其余六阶段共享Seeded来源；Surface通道41001独立于首层31001。表层0保留原填充，1／2在实际Hosts增加分格；高楼根据已解析的Base Mode匹配完整窗幅，不另抽基座家族。默认 `B3_Surface_Overview`看整楼，各族 `_Surface`看米制首层，`B3_Surface_Definitions`中修改两个种子。54组合、324输出检查、546条新增盒接触射线、36次复现及36个边界隔离检查通过；六族首层对照已观察，正式文件已独立重开。仅检查新增部位及保持项，不重跑旧质量图集；研究凭据位于 `reports/batch3-surfaces/evidence-v2.json`。

未知安装／支承／净空能力仍显式无效；已知空材质与重复端柱债务保持。完整状态和计数以 `Data/261006-PCG/reports/refactor-step5/step5-evidence.json` 为准，不代表任意参数保证或性能加速。

## 历史与归档

[归档说明](../../../../Data/261006-PCG/archives/README.md)维护当前边界、原路径映射与恢复命令。仍被活动注册表或文档直链使用的文件原位保留；其余旧预览和报告可按原始字节查询或恢复。历史凭据不重写，旧检查器在对应Git锚点与恢复目录中运行，不能用它冻结后续活动文档。

源码与实现只在 `.agents/`，Data保存资产及证据。来源包、当前构建输入和有效恢复继续保留；旧工具退出活动链后以完整依赖包归档。当前检查范围用 [tool_inventory.py](../scripts/pcg/qa/tool_inventory.py) 的显式入口与静态导入闭包确定；其边界是已知导入和显式子进程入口，不是任意动态执行证明。性能结论只引用本轮实测，不从节点数量推断加速。

[重构方案](../references/building-pcg-refactor-plan.md)、[基线](../references/pcg/baseline-step1.md)、[公共层](../references/pcg/core-contracts-step2.md)、[四试点](../references/pcg/real-pilots-step4.md)为历史查询入口。共享内容变更运行[离线结构检查v2](../../../tests/verify_architecture_v2.py)及新 skill 独立校验；它的六项技能计数是旧固定清单。Git按用户授权提交本地进度，不推送。
