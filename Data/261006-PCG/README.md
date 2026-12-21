# 261006-PCG

建筑外观生成器：三批研究共18套完整配方，按类型、风格与本族户型选择。前12套保留原尺寸控制，第三批6套使用已验收的固定尺寸与双种子。只生成完整外观，不生成室内。主文件采用 `PCG_Building_Modular_v2` 分类及各配方的原生八阶段节点流。

## 纹理分部

[纹理入口](textures/README.md)收录建筑材质、树叶 UV Cycle 和[四张配色遮罩](textures/output/README.md)。[PCG-Textures.blend](PCG-Textures.blend) 保留建筑纹理快照。

## 文件与使用

| 文件 | 用途 |
|---|---|
| [261006-PCG.blend](261006-PCG.blend) | 精简成品；默认总览，另有民房、公寓、高楼米制样例 |
| [第一批 References](references/261006-PCG-References.blend) | 六套第一批样例与完整保留的第一批原型研究 |
| [第二批 References](references/261011-PCG-References.blend) | 六套第二批样例与完整保留的第二批原型研究 |
| [第三批 References](references/261017-PCG-References.blend) | 六固定参考及逐阶段研究对照；六族双种子配方已按固定尺寸接入主文件 |

主文件四个场景：`PCG_Modular_release / PCG_Houses / PCG_Apartments / PCG_Towers`。实际使用从对应类型场景复制样例，再修改 `Registered modular building` 几何节点修改器。样例保持米制尺寸；分类切换不会自动替换尺寸和楼层。部件依赖放在隐藏的 `PCG_Internal_Assets`，生成时保留这些引用。

前两批研究文件保留全部旧原型场景，命名空间为 `HistoricalStudy1.` 与 `HistoricalStudy2.`；日常使用 `PCG_Modular_batch1_study / PCG_Modular_batch2_study`。它们保留12配方基线，主文件另接入第三批六族；本次整合没有改写三份References。

第三批从 `B3_Overview`、`B3_Houses / B3_Apartments / B3_Towers` 和 `B3_Base_BR / B3_Base_EA` 查看固定原型。分类场景为米制，总览的高楼按标注比例展示缩放；研究范围和后续流程见[首层与基座实验](../../.agents/agents/blender-agent/references/pcg/batch3-ground-floor-plan.md)。

英伦高楼已选用Adelaide House为主要参考的原创经典石材大厦，替代原塔楼＋裙房形象。[接受候选Classic-Tower-v3.blend](candidates/batch3-tower/Classic-Tower-v3.blend)作为上一阶段准确来源保留。本轮追加四类首层GN适配，保留六个固定原型和英伦公寓／经典大厦两组试点；不把可变适配覆盖为固定原型。

| 首层适配 | 三种研究状态 | 整楼／首层场景前缀 |
|---|---|---|
| 英伦公寓 | 沿街店面、连续柱廊、深住宅门廊 | `B3_BR_A` |
| 英伦经典大厦 | 封闭石基座、退进玻璃大厅、深柱廊 | `B3_BR_T` |
| 东亚骑楼公寓 | 浅退进店面、深连续骑楼、独立住宅深门厅 | `B3_EA_A` |
| 东亚现代高楼 | 石材沿街基座、退进玻璃大厅、深柱廊；东西Galleria保持贯通 | `B3_EA_T` |
| 英伦联排民房 | 浅门洞、退进入口、深入口门廊；台阶与桥板衔接下沉前区 | `B3_BR_H` |
| 京都临街民房 | 平格栅、真实出格体积、深退进入口；低二层与通檐保持 | `B3_EA_H` |

各前缀加 `_Pilot`查看三态整楼，加 `_Base_0/1/2`查看独立首层；英伦大厦及新增四类另有 `_Base_Comparison`并排首层。原18样例继续用研究参数 `Base Mode`指定，未认证任意尺寸。

研发使用 `current.py ground-pilot / tower-pilot / families-pilot`及对应独立读取动作，预览用 `study-preview --scenes`指定新增视图。新增四类共用八阶段流：真实首层盒域与固定上部Body重建外壳，必要支承、局部宿主部件及材料分流装配。[接受候选Four-Families-v2.blend](candidates/batch3-families/Four-Families-v2.blend)及原SHA保留确定性阶段身份，继续作为本轮不可变来源；当时默认 `B3_EA_A_Pilot`。

Structure Seed阶段（2026-10-18）已纳入第三批References：六个 `_Seeded`节点组唯一输入为32位 `Structure Seed`，其余七个构造阶段共享原Study。默认 `B3_Seeded_Overview`提供注明缩放的六族18实例；上表六种前缀加 `_Seeded`进入米制对照。修改种子时，在 `B3_Seeded_Definitions` 的大纲中选择对应 `.PCG` 对象，再改其几何节点修改器的 `Structure Seed`，展示实例会同步变化；标签为保存时的代表值。屋顶／表层随机、通用尺寸及生产注册留待后续。研发命令为 `seed-pilot / seed-validate --scope BR-H|EA-H|BR-A|EA-A|BR-T|EA-T|all`，接受候选为[Structure-Seeds-v1.blend](candidates/batch3-seeds/Structure-Seeds-v1.blend)；验收、恢复与提升身份见[第三批研究记录](../../.agents/agents/blender-agent/references/pcg/batch3-ground-floor-plan.md)。

当前双种子阶段：默认 `B3_Surface_Overview`展示六族各三种表层，六种场景前缀加 `_Surface`查看米制首层近景。在 `B3_Surface_Definitions` 的大纲中选择对应 `.PCG` 对象，修改 `Compatible structure and surface seeds` 修改器的 `Structure Seed / Surface Seed`，总览及近景同步更新。标签记录保存时的代表值。表层0为原填充，1／2增加门扇、格栅或店面／大厅分格；高楼饰条随底层窗幅适配。六族3×3共54种有限组合已验收，屋顶／上部结构随机及通用尺寸仍未开放。接受候选为[Surface-Seeds-v2.blend](candidates/batch3-surfaces/Surface-Seeds-v2.blend)，[本阶段证据](reports/batch3-surfaces/evidence-v2.json)绑定正式文件、恢复与独立确认。

| 外部输入 | 用途 |
|---|---|
| Building Type / Style | 民房、公寓、高楼；英伦、东亚 |
| Typology | 本族完整户型序号，从0开始；越界取合法边界并在状态中记录 |
| Width / Depth | 配方主域宽深，单位米；檐、附翼等可越出主域 |
| Floors / Floor Height / Roof Height / Units | 层数、层高、屋顶尺度、住户／立面节奏，各配方协调约束 |
| Surface Seed | 兼容部件、分格、设备和协调配色 |
| Structure Seed | 配方支持的完整兼容中层状态 |

| 类型 | 风格 | Typology 0 | Typology 1 | Typology 2 | Typology 3 |
|---|---|---|---|---|---|
| 民房 | 英伦 | 维多利亚联排 | 科茨沃尔德石屋 | 双拼民房 | 乔治式高差入口排房＊ |
| 民房 | 东亚 | 京都町屋 | 日式近郊独栋 | 日式L庭院宅 | 京都木格栅店住＊ |
| 公寓 | 英伦 | 院落公寓 | 商住首层公寓＊ | — | — |
| 公寓 | 东亚 | 折线走廊公寓 | 香港骑楼公寓＊ | — | — |
| 高楼 | 英伦 | 混凝土板楼 | 现代板式高楼 | 经典石材大厦＊ | — |
| 高楼 | 东亚 | 规则幕墙高楼 | 裙房单塔 | 贯通街廊高楼＊ | — |

＊第三批固定尺寸类型。主文件中的新样例名称带 `[Fixed size]`，只有 `Structure Seed / Surface Seed`改变结果；六项基础尺寸在这些类型中保持固定，界面帮助和 `Resolved State`记录该限制。表中序号从0开始，旧序号保持。固定类型的名义楼层参数仅作样例说明，实际首层预算与上部标高来自原配方，不按 `Floors × Floor Height`计算整楼高度。默认总览18例，民房／公寓／高楼场景分别8／4／6例，共36个米制展示对象。

11个输入，8个输出：`Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`。只有表层和中层两个随机种，框架由完整配方确定；不在不同风格之间混拼部位。

## 研发、来源与交付

研发从[工作流](../../.agents/agents/blender-agent/workflows/building-pcg-development.md)进入，当前命令是 [current.py](../../.agents/agents/blender-agent/scripts/pcg/pipeline/current.py)，活动绑定为[registry v4](../../.agents/agents/blender-agent/scripts/pcg/registry/recipes.v4.json)。Resolve → Layout → Boundary／Essential／Hosts → Surface → Material → Assembly，各阶段通过明确契约传递数据。18配方整合使用 `integrate → integration-validate → integration-promote → integration-validate --mode confirm`；已接受的两批主候选和第三批Surface候选作为不可变原生载体，正式文件不作为构建输入。

旧正式文件的准确字节冻结于 `sources/legacy-v1/`；其[清单](sources/legacy-v1/manifest.json)约束旧叶组和两批原型来源。后续重建从这些物理副本读取，正式文件名只作为历史来源标识。新构建必须指定版本和全新目标；完整重建与仅验证已接受文件分开执行。

当前18配方交付与恢复见[第三批整合记录](../../.agents/agents/blender-agent/references/pcg/batch3-ground-floor-plan.md#接入18配方主文件2026-10-18)及[证据](reports/batch3-integration/evidence-v1.json)。只替换主文件，先保留独立恢复，再准确字节提升，最后新进程确认36个绑定及代表分类输出。两批基线的历史交付、性能口径和限制见[第6步交接](../../.agents/agents/blender-agent/references/pcg/finalization-step6.md)；旧性能结论不代表新增六配方后的性能。

已知近郊住宅隐藏语法的空材质和折线公寓重复端柱仍按原验收记录保留；等价不代表修复。未知安装／净空／支承能力保持无效，有限种子与尺寸检查不保证任意组合。

## 历史资料

[归档说明](archives/README.md)提供历史预览、报告及旧工具的原路径、SHA和恢复方法。源码压缩包包含当时完整脚本／测试依赖；旧检查器应在对应Git锚点和恢复树运行。原型方法、部位研究和各阶段决策由研发工作流按需链接，旧版成品说明可从 `434be04` 及之前提交追溯。

`Library.blend` 保持原字节。正式路径、当前构建输入、有效恢复和交付证据继续保留；Git历史不重写。
