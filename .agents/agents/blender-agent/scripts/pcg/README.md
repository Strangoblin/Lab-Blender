# 建筑 PCG 旧版研发工具

新研发按[建筑部件工作流](../../../../../Data/261006-PCG/buildings/workflow/README.md)进行。下文的命令和注册表属于整栋配方历史，复查时使用对应旧 Data 布局。

从[研发工作流](../../workflows/building-pcg-development.md)进入，当前执行入口是 [pipeline/current.py](pipeline/current.py)，模块边界见[契约](../../references/pcg/module-contracts-v1.md)。主文件已接入18套原生配方，前两批References保留12配方基线；主文件按总览、民房、公寓、高楼组织场景。当前交付见[第三批整合](../../references/pcg/batch3-ground-floor-plan.md#接入18配方主文件2026-10-18)，两批历史交付见[第6步交接](../../references/pcg/finalization-step6.md)。

## 日常入口

| 动作 | 职责 |
|---|---|
| freeze | 首次冻结三份准确字节来源并建立 v3 绑定；已有不可变来源包拒绝覆盖 |
| build | 从冻结来源编译八阶段配方和分类路由，按范围与全新版本另存候选及独立恢复 |
| slim | 按原生依赖闭包另写四场景正式候选，保留现有文件 |
| validate | 独立重开候选，复用哈希绑定的已接受预期值；full 为152用例，smoke 为12套默认值 |
| profile | 串行运行四个独立 Blender 进程，对固定来源与候选各测两轮 |
| preflight / promote / confirm | 同步三份正式文件状态、建立全部恢复副本后准确字节提升，再逐份独立重开 |
| study / study-validate / study-preview | 第三批固定原型的新候选构建、独立几何读取与指定场景预览；研究阶段不改活动配方 |
| ground-pilot / ground-validate | 英伦公寓三种首层的原生八阶段确定性试点；独立重开检查结构、宿主、上部保持与限幅 |
| tower-pilot / tower-validate | 英伦经典石材大厦三种首层的原生八阶段确定性试点；锁定已接受公寓来源，只替换英伦高楼参考，保留其余原型／公寓试点，并独立检查固定支承、入口和上部保持 |
| families-pilot / families-validate | 追加东亚公寓、东亚高楼、英伦民房及东亚民房的三态确定性适配；共享盒域／Host八阶段编译器，保留六固定参考和两组英伦试点；独立读取新增状态和保留身份 |
| seed-pilot / seed-validate | 六族首层接Structure Seed；只复制master与Resolve，其余七阶段共享接受的Study；独立读取种子复现、合法完整态及保留身份 |
| surface-pilot / surface-validate | 六族首层接独立Surface Seed；复制master／Resolve／Surface，其余六阶段共享Seeded；按真实Host装配，并覆盖三基座×三表层的有限兼容组合 |
| integrate / integration-validate | 按registry v4追加第三批六个固定尺寸类型，保留旧12原生定义与24样例；四场景共36绑定，独立检查18默认路由及54新组合 |
| integration-promote | 验证准确构建／QA／观察凭据、主文件输入身份及并发状态，独立恢复后只提升主文件；References和Library保持 |
| release-preview | 只渲染 `--scenes`指定的交付布局；整合只需一个最终总览，建筑细节按依赖身份复用 |
| showcase-normalize / showcase-validate | 另存全新展示候选与改动前恢复；统一前12套的同类参数，36样例等比归一化并按类别排成三行；独立检查实际高度、地面对齐、间隔、种子及原生依赖保持 |

从仓库根执行，使用 BLENDER_EXE 或 --blender-exe 提供本机安装位置：

~~~powershell
python .agents/agents/blender-agent/scripts/pcg/pipeline/current.py --help
python .agents/agents/blender-agent/scripts/pcg/pipeline/current.py freeze --help

# 替换为从未使用的版本标识；候选、恢复和报告均须不存在。
$Version = '<全新版本标识>'
python .agents/agents/blender-agent/scripts/pcg/pipeline/current.py --blender-exe $env:BLENDER_EXE build --scope release --version $Version --preflight "Data/261006-PCG/reports/refactor-step6/build-$Version-preflight.json" --report "Data/261006-PCG/reports/refactor-step6/build-$Version.json"
~~~

先用 [pcg-change-validation](../../../../skills/pcg-change-validation/SKILL.md) 选择受影响范围；几何与外观变更用 [pcg-geometry-review](../../../../skills/pcg-geometry-review/SKILL.md)。文档或字节不变的归档不运行 Blender，纯重构已证明几何／材质／属性等价时复用视觉基线。`build --reuse-accepted`仅用于内容未变的重新装配，严格核对来源、编译依赖、Blender及包SHA后复用整包；修改配方或生成逻辑时使用普通 `build`。通用跨参数求值缓存与投影筛选尚未实现。

构建范围为 release、batch1-study、batch2-study 或 all。build 只写带版本的全新路径；三份正式路径固定，通过独立的 promote / confirm 流程更新。各命令的参数用 ACTION --help 查询。

第三批研究命令见[首层与基座实验](../../references/pcg/batch3-ground-floor-plan.md)。`study --scope houses|apartments|towers|all --target <全新candidates/batch3/*.blend> --preflight <全新reports/batch3/*.json> --report <全新reports/batch3/*.json>`自动协调独立写入；读取和预览使用`--candidate`与全新`--report`。`study-preview --scenes`可缩小到受影响场景，`study-validate --expected-count`可验证单类试样。代码在`studies/ground_floor/`，与生产配方保持分离。

英伦经典大厦使用 `tower-pilot --target <全新candidates/batch3-tower/*.blend> --preflight <全新reports/batch3-tower/*.json> --report <全新reports/batch3-tower/*.json>`，恢复写入 `backups/batch3-tower/`；`tower-validate --candidate <候选> --report <全新报告>`在独立进程读取。已接受的 `candidates/batch3-tower/Classic-Tower-v3.blend` 曾准确提升到第三批References并独立重开，身份见[该阶段凭据](../../../../../Data/261006-PCG/reports/batch3-tower/evidence-v1.json)；它继续作为本轮追加四类的锁定来源，其SHA不代表追加后的正式文件。场景 `B3_BR_T_Pilot`、`B3_BR_T_Base_0/1/2` 和 `B3_BR_T_Base_Comparison`保留。

新增四类使用 `families-pilot --scope EA-A|EA-T|BR-H|EA-H|all --target <全新candidates/batch3-families/*.blend> --preflight <全新reports/batch3-families/*.json> --report <全新reports/batch3-families/*.json>`；恢复写入 `backups/batch3-families/`。`families-validate --candidate <候选> --report <全新报告>`独立读取，具体范围用 `--help`查询。先单构建EA-A并保存重开smoke，再展开四类，最后只对新增首层执行必要几何、语义和代表视觉检查；旧参考及英伦试点复用按身份绑定的保留证据。

[arcade_apartment.py](studies/ground_floor/arcade_apartment.py)、[galleria_tower.py](studies/ground_floor/galleria_tower.py)、[terrace_house.py](studies/ground_floor/terrace_house.py)、[kyoto_house.py](studies/ground_floor/kyoto_house.py)共同提供 `CONFIG / plan(mode) / build_assets()`。[ground_families.py](gn/ground_families.py)把首层占据盒描述、固定上部Body及稳定Host编译为八阶段，Body Union仅处理真实实体域，附件按Essential／Surface分别安装，FACE角色传给Material。没有整栋预制三选一或最终顶点Index分类。

新增场景前缀为 `B3_EA_A / B3_EA_T / B3_BR_H / B3_EA_H`，每类对应 `_Pilot`、`_Base_0/1/2`、`_Base_Comparison`；预览使用 `study-preview --scenes`限定新视图。接受候选 `candidates/batch3-families/Four-Families-v2.blend` 已准确提升并独立重开，见[确定性阶段凭据](../../../../../Data/261006-PCG/reports/batch3-families/evidence-v1.json)；该候选及SHA作为历史交付与本轮不可变来源保留。原18个样例继续只公开研究输入 `Base Mode`。

Structure Seed阶段使用 `seed-pilot / seed-validate --scope BR-H|EA-H|BR-A|EA-A|BR-T|EA-T|all`，候选、恢复和报告分别位于 `candidates/batch3-seeds/`、`backups/batch3-seeds/`和 `reports/batch3-seeds/`，参数以 `--help`为准。[ground_seed.py](gn/ground_seed.py)形成六个 `_Seeded`master，仅公开32位 `Structure Seed`；完整合法态由稳定族盐＋通道31001一次解析，兼容v1为上部0×首层0／1／2。六族 `_Seeded`场景提供米制对照，默认 `B3_Seeded_Overview`为有缩放标注的18实例总览，定义在 `B3_Seeded_Definitions`。本阶段不认证屋顶／表层随机、通用尺寸及生产注册，最终QA、观察与提升身份见[第三批记录](../../references/pcg/batch3-ground-floor-plan.md)。

Surface Seed阶段使用 `surface-pilot / surface-validate --scope BR-H|EA-H|BR-A|EA-A|BR-T|EA-T|all`，全新目标分别位于 `candidates/batch3-surfaces/`、`backups/batch3-surfaces/`、`reports/batch3-surfaces/`。接受候选为 `Surface-Seeds-v2.blend`；来源锁定Structure-Seeds-v1准确字节。`gn/ground_surface.py`保留首层抽样，新增独立Surface通道41001，并只将局部件安装到实际 `b3_slot`。`surface_assets.py`声明原始／竖向／横向等套件，高楼的 `by_mode`明确匹配石基座和玻璃大厅的不同窗幅；该匹配来自Resolve，不能再独立随机。资产映射支持 `variant → slot → Object`及 `variant → slot → {0/1/2: Object}`，并要求FACE材料角色和新增件地址。独立读取器不导入生成器，只对新增部位执行拓扑、宿主包络及真实原Surface接触检查。当前默认整楼总览为 `B3_Surface_Overview`，各族 `_Surface`场景提供首层近景；完整交付与有限验收范围见[第三批研究记录](../../references/pcg/batch3-ground-floor-plan.md)。

18配方使用 `integrate --scope all --target <全新candidates/batch3-integration/*.blend> --preflight <全新reports/batch3-integration/*.json> --report <全新reports/batch3-integration/*.json>`；先以 `--scope EA-A`完成一次打包、保存及独立smoke再扩展六族。`integration-validate --mode full --scope all`使用受绑定的有限态结果，不重跑旧152用例。`integration-promote --candidate --build --qa --visual-review --version --report`只替换主文件；随后 `integration-validate --candidate Data/261006-PCG/261006-PCG.blend --mode confirm --scope all --accepted-qa <full报告> --report <全新报告>`按准确字节确认，不重算54组合。第三批固定尺寸记录在 `registry/recipes.v4.json`，只接两种子；名义尺寸值是样例说明，标高由原native数据决定。旧 `freeze / build / slim / validate / promote / confirm`仍重建两批基线，不能作为当前18配方发布路径。

## 当前结构

| 位置 | 唯一职责 |
|---|---|
| [registry/recipes.v1.json](registry/recipes.v1.json) | 不改写的研究事实、稳定ID、合法状态、来源和原随机通道 |
| [registry/recipes.v3.json](registry/recipes.v3.json)、[runtime_v3.py](registry/runtime_v3.py) | 两批12配方基线与旧叶组的不可变物理来源；保留原逻辑路径与摘要 |
| [registry/recipes.v4.json](registry/recipes.v4.json)、[runtime_v4.py](registry/runtime_v4.py) | 当前18配方分类与两个不可变原生载体；完整保留v3的旧12条记录，第三批声明固定尺寸及双种子映射 |
| [core/](core/) | 路径／文件、typed RNA、签名、网格求值和场景工具 |
| [gn/](gn/)、[recipes/](recipes/) | 原生阶段定义与配方组合；解析、Layout、Boundary、Essential、Hosts、Surface、Material、Assembly |
| [gn/catalog_v2.py](gn/catalog_v2.py) | 类型／风格／本族户型直接指向12套完整配方 |
| [pipeline/](pipeline/) | 当前构建、精简、独立进程、安全协调与正式提升 |
| [qa/release_validate.py](qa/release_validate.py) | 对照已接受捕获验证原8输出、旧属性和材质依赖；不重新求值旧来源 |
| [qa/tool_inventory.py](qa/tool_inventory.py) | 从显式活动入口计算导入闭包，避免全目录扫描历史工具 |

研究候选保留各自原型场景，放入 HistoricalStudy1.／HistoricalStudy2. 数据块命名空间；活动配方来自同一注册表和定义。新增属性单独使用 pcg_core_*，旧属性保持准确投影。未知wing、安装原点、支承或净空保持未知；能力限制见各配方交接。

## 历史与发布边界

展示布局使用`showcase-normalize --target <全新candidates/showcase-normalization/*.blend> --preflight <全新reports/showcase-normalization/*.json> --report <全新reports/showcase-normalization/*.json>`，默认只读当前主文件；更换来源使用`--source`。保存后用`showcase-validate --candidate --build --report`独立检查，`release-preview --scenes PCG_Modular_release`观察一个总览。该步骤仅修改样例参数、对象等比变换、场景归属、标签和保存视图，不改注册表、配方节点或References；固定第三批参数保持。确认的展示覆盖为ID0／12归入公寓，三行与三个分类场景各六套；生成器旧type／style／typology不变。已归一化文件拒绝重复叠加，下一版本从其独立before恢复或明确原始候选重新生成。候选QA在提升前核对当前主文件保持；提升后用准确字节绑定的轻量正式重开，不能直接重跑候选QA的旧主文件保护项。准确字节提升另行协调主文件状态，不调用首次12→18升级发布器；当前凭据见[展示记录](../../../../../Data/261006-PCG/reports/showcase-normalization/evidence-v2.json)。

`integrate`从两份不可变来源构建全新候选，主文件升级后仍可重建；当前主文件、References和Library按构建前后字节身份保护。`integration-promote`专用于首次12→18配方升级，要求主文件仍匹配原12配方来源；后续内容交付须登记新的来源与交付版本。整合验收绑定Git锚点`4c19779`，原报告保持原工具身份；候选重建前置条件的修正与单族保存重开证明见[维护记录](../../../../../Data/261006-PCG/reports/batch3-integration/maintenance-v1.json)。

历史证据的索引、单文件读取与完整恢复见[归档入口](../../../../../Data/261006-PCG/archives/README.md)和 [core/archive.py](core/archive.py)。60个无活动消费者的旧工具已移出工作目录，原字节与完整依赖见[源码归档索引](../../../../../Data/261006-PCG/archives/source-20261017/index.json)。重放时先在独立历史树恢复，不把旧全量验证器作为当前日常入口。

约18 MiB的[不可变来源包](../../../../../Data/261006-PCG/sources/legacy-v1/manifest.json)提供旧叶组与原型场景，构建不再读取已更新的正式文件作为来源。正式候选接受完整152用例验收；发布后三份文件各重开检查12套默认值，复用已绑定的完整矩阵。smoke 不代替 full，数值等价也不代表消除了原有几何欠账。
