# PCG 重构第1步：职责与行为基线

日期：2026-10-12。此步为[重构方案](../building-pcg-refactor-plan.md)的事实整理与只读采集，不改变现有建筑、节点规则或来源资产。日常研发从[工作流](../../workflows/building-pcg-development.md)进入。

## 三文件职责

| 文件 | 当前职责与活动入口 | 行为基线用途 |
|---|---|---|
| [第一批References](../../../../../Data/261006-PCG/references/261006-PCG-References.blend) | 六类原型、标准部位及表层语法研究；`PCG_Building_Variants` | 保存研究来源和资产；不是第一批中层完整基线 |
| [第二批References](../../../../../Data/261006-PCG/references/261011-PCG-References.blend) | 六类固定原型与实时两层实验；`PCG_Building_Batch2`，每类三种中层 | 第二批18合法状态与两层隔离来源 |
| [最终PCG](../../../../../Data/261006-PCG/261006-PCG.blend) | 12配方分类成品；`PCG_Building_Typologies` | 当前公开接口、源等价与12配方默认行为基线 |

第一批中层取成品中的 `PCG_Building_TwoLayers → PCG_Building_Structures`；[整合前独立恢复](../../../../../Data/261006-PCG/backups/261006-PCG_before-type-style_29028bfa.blend)保存准确旧字节。`TwoLayers`与`Batch2`现为分类源引擎，不是两处可以各自修改的未来内核。

## 依赖与事实源

当前分类组先路由批次引擎，再选旧source_id；叶配方使用ObjectInfo资产及材质，Python helper展开成大树。实际组图、接口、宿主／状态属性、资产引用与准确SHA见[只读盘点](../../../../../Data/261006-PCG/baselines/refactor-step1/inventory.json)。静态可达节点规模含保留分支，不代表单次求值全部执行。

既有[分类源码快照](../../../../../Data/261006-PCG/manifests/261006-PCG.type-style.source-snapshot.json)冻结44个脚本及依赖；此步新增采集工具，不改写这些旧实现。活动[分类目录](../../../../../Data/261006-PCG/catalogs/261006-PCG.type-style.catalog.json)仍是现发布记录。[注册草案](../../scripts/pcg/registry/recipes.v1.json)整理稳定recipe_id 0–11、原批次ID、参数、状态、宿主及随机通道；生产构建暂未消费草案。

Width／Depth沿用配方主域意义，不承诺包含檐、附翼和附件；切换分类不自动重置尺寸。实际Float参数以保存／求值的RNA float32值记录。50条第一批语法与18条第二批状态分别登记；隐藏锁强制的语法fixture和公开Structure Seed选出的状态分开统计。

## 固定证据

| 基线 | 内容与用途 |
|---|---|
| [inventory.json](../../../../../Data/261006-PCG/baselines/refactor-step1/inventory.json) | 三文件与恢复字节、节点／资产依赖、实际接口和来源盘点 |
| [behavior.json](../../../../../Data/261006-PCG/baselines/refactor-step1/behavior.json) | 12配方参数、解析状态、8输出与宿主指纹；覆盖按实际采集用例声明 |
| [observations.json](../../../../../Data/261006-PCG/baselines/refactor-step1/observations.json) | 56张已接受观察图的准确来源、图像／报告／视图／审阅SHA与JSON指针 |
| [performance.json](../../../../../Data/261006-PCG/baselines/refactor-step1/performance.json) | 同机／同Blender实测打开、求值／更新与进程内存；采样口径与限制随报告保存 |
| [performance-cold.json](../../../../../Data/261006-PCG/baselines/refactor-step1/performance-cold.json) | 每配方两个全新Blender进程，分别测打开、宿主准备、首次求值与进程总耗时；不清空操作系统文件缓存 |
| [validation.json](../../../../../Data/261006-PCG/baselines/refactor-step1/validation.json) | 10,623项来源／覆盖／指纹／观察／性能和Git索引字节检查通过；核对证据完整性，质量债务另列 |
| [negative-controls.json](../../../../../Data/261006-PCG/baselines/refactor-step1/negative-controls.json) | 9项故意破坏ID／用例／指纹／属性／性能／观察／源码及路径等证据的拒绝检查通过 |

观察清单复用24张第一批两层、24张第二批中层v2、8张统一分类材质／灰模图的原结论。本步只验证证据字节和关系，没有重新渲染或宣称新的视觉批准。第一批视图绑定整合前恢复，第二批及分类视图分别与当前准确字节一致。完整参数、所选种子、摄像机与原审阅意见通过原文件及JSON指针追溯。

离线重建观察索引：

```powershell
python .agents/agents/blender-agent/scripts/pcg/capture_observations.py
```

工具校验来源别名、原报告／审阅版本、每张实际PNG与原图像SHA及观察记录后才生成索引。原报告不被重写。

[基线采集器](../../scripts/pcg/qa/capture_baseline.py)通过独立Blender后台进程只读打开源文件，支持 `--mode inventory|behavior|performance|all`。设置本机 `BLENDER_EXE` 后运行：

```powershell
python .agents/agents/blender-agent/scripts/pcg/qa/capture_baseline.py --mode all --blender-exe $env:BLENDER_EXE --output-dir Data/261006-PCG/baselines/refactor-step1
python .agents/agents/blender-agent/scripts/pcg/qa/capture_cold_performance.py --blender-exe $env:BLENDER_EXE
python .agents/agents/blender-agent/scripts/pcg/qa/verify_baseline.py --git-index --report Data/261006-PCG/baselines/refactor-step1/validation.json
python .agents/tests/test_pcg_baseline_verifier.py
```

行为覆盖为12配方默认、表层0／19、中层0／19及尺寸用例，另记录18个第二批公开状态与50个第一批强制语法fixture。默认／种子用例和强制合法状态分开标记；实际输出、采集完成状态与限制以报告为准。

24个公开表层变种保持Body／Essential／Hosts的非材质几何指纹及Hosts语义指纹；第一批Body／Essential继承的部分表层元数据随种子变化，不能要求这些流的全部旧属性不变。迁移需要保留其原有变化。12个默认用例的8路输出均与原分类验收报告准确一致。

## 结论边界与下一步

此步固定已有行为，不把有限种子／尺寸升级为任意组合认证。原6,945项检查证明分类包装等价；第1步指纹为后续迁移提供参照，几何质量仍需独立验收。第二批L公寓必要结构的坐标重复面诊断为228，表示各同面组多余面的累计数，具体接触合法性留给后续审计。

只读采集另发现旧Japanese Suburban隐藏语法8（平顶、无阳台、无附翼）的Geometry／Details／Essential Structure引用空材质槽。公开采集用例的材质检查通过；该隐藏路径保留准确指纹并登记为质量债务，此步不修改来源。50条隐藏语法的完整覆盖表示行为已记录，不能据此声明全部质量合格。

现有宿主schema及随机通道按来源保存，第二批最终Index宿主ID也如实记录；本步不把它改称稳定语义地址。性能使用有限同机样本，无优化前后结论；新构图耗时在没有构图变更时不作模拟测量。下一步先抽独立公共工具并验证新旧契约，之后才进入英伦双拼模块化试点。
