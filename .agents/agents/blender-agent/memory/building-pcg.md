---
name: building-pcg
description: 独立建筑 PCG 外壳原则、固定类型的表层／中层随机、当前交付与历史框架实验
type: project
tags: [geometry-nodes, pcg, building, exterior-shell, structural-grammar]
last_updated: 2026-11-03
source: 2026-10-06/07/08/10/11/12 用户建筑 PCG 请求、参考提炼、规范化、历史三层实验、两层恢复、第二批中层重构、类型风格整合与研发重构实施会话
---

# 独立建筑 PCG（历史记录）

新研发从[建筑部件工作流](../../../../Data/261006-PCG/buildings/workflow/README.md)进入。下文的当前状态按各记录日期理解。

2026-11-03 展示归一化：主文件总览为民房／公寓／高楼各六套的三行，三个分类展示场景同步各六套，仍共36绑定。用户确认维多利亚联排ID0和乔治式排房ID12移入公寓展示组；原Building Type／Style／Typology和稳定ID不变，展示类别独立记录。前12套按展示组统一参数，全部样例等比归一化为9／18／65米展示高并落地；固定第三批原参数及层数保持。保存状态归一化不随后续参数／种子编辑自动更新。当前入口为current.py showcase-normalize／showcase-validate，准确身份与独立恢复见[展示凭据](../../../../Data/261006-PCG/reports/showcase-normalization/evidence-v2.json)。候选独立重开验证36绑定、显式6／6／6集合、同类高度／落地／间隔、种子及原生依赖；正式重开复用准确字节QA，只读36绑定和六个代表路由。旧8／4／6归类事实仍按下文历史记录保留，三份References和Library未改。

2026-10-18 第三批主整合：当前main为18配方，registry v4保持旧12完整记录，追加12–17六族；民房／公寓／高楼的新Typology各为3／1／2（0起算，两风格相同）。原24保存样例及旧native定义／资产／材质保持，新增12展示对象，四场景18／8／4／6共36例。第三批仅双种子、固定尺寸，界面及State显式诊断请求／实际名义参数；不缩放整楼，未知任意尺寸不冒充支持。主节点仍Modular_v2，原11输入／8输出保持。整合链为current.py integrate／integration-validate／integration-promote／integration-validate --mode confirm；从两份准确不可变载体组装，旧build/slim/promote仅两批基线。18默认×8、54新组合、固定尺寸及回退、原生依赖通过，候选264去重求值；只看1张最终总览，原细节按身份复用。正式main SHA02aa7ef…已提升并独立确认36绑定及9代表路由；Library／三References字节保持。当前凭据reports/batch3-integration/evidence-v1.json，范围见[研究正文](../references/pcg/batch3-ground-floor-plan.md#接入18配方主文件2026-10-18)。

2026-10-18 第三批双种子：当前References为Surface-Seeds-v2准确字节，默认B3_Surface_Overview，六族各3个表层实例；各族_Surface为米制首层近景，B3_Surface_Definitions修改Structure／Surface Seed。只复制master／Resolve／Surface，其余六阶段共享Seeded；31001原首层抽签保持，41001独立选三表层，兼容v2为3基座×3表层。高楼按已解析Base Mode匹配完整窗幅，避免把共同窄范围饰条生硬贴在大厅上。54组合、324输出检查、546贴合射线、36复现与36边界隔离通过；六族对照观察及准确提升／独立正式重开完成，原参考、确定性与Structure-only定义保持。生产12配方及Library未改；屋顶／上部结构随机、任意尺寸及生产注册待后续。当前凭据reports/batch3-surfaces/evidence-v2.json，方法与使用见[研究正文](../references/pcg/batch3-ground-floor-plan.md)。

2026-10-18 第三批首层试验：见[单一研究正文](../references/pcg/batch3-ground-floor-plan.md)。261017-PCG-References含六固定参考、18确定性样例及18Structure Seed样例，默认B3_Seeded_Overview总览。六族Seeded组只复制master与Resolve，七构造阶段共享源Study；稳定族盐＋31001首层通道选择完整合法态，兼容v1为固定上部0×首层0/1/2。114状态采样、36复现及18代表×8输出等价通过，复用相同Blender和准确来源链的18有限态质量／视觉；总览实际观察、准确提升及正式重开完成。旧定义／资产／材质／样例保持，生产12配方及Library未改；下步丰富兼容屋顶／表层并接Surface Seed。当前凭据reports/batch3-seeds/evidence-v1.json；确定性阶段reports/batch3-families/evidence-v1.json。

2026-10-17 第6步正式交付：见[最终交接](../references/pcg/finalization-step6.md)。三份正式文件已采用12套原生八阶段；主文件四场景24样例，11输入／8输出及两种子保持，两份References保留完整原型研究，Library原字节保持。来源旧字节冻结于sources/legacy-v1，registry v3从物理副本构建，当前入口current.py无旧转发。新主候选152例／1,216输出及材质依赖通过，正式三文件分别新进程12默认×8输出确认；4幅最终视图实际观察。源码依赖包243件完整恢复并导入旧入口后，60个旧工具移出活动目录。本机两轮采样打开／逐配方首次求值／改参耗时约下降12%／20%／7%，不保证其他环境；已知材质／接触债务仍保持。下文为各阶段历史事实，不代表当前入口或待办。

2026-10-16 研发维护：当前从[短工作流](../workflows/building-pcg-development.md)进入，按[变更验证](../../../skills/pcg-change-validation/SKILL.md)和[几何优先验收](../../../skills/pcg-geometry-review/SKILL.md)选择检查；必要检查通过后停止，不逐轮重跑历史／全矩阵／视觉。历史预览及非活动报告以原路径／SHA归档，详见[归档与恢复](../../../../Data/261006-PCG/archives/README.md)。仍被注册表、当前命令或文档直链使用的文件保留原位。正式资产、三份候选、研究基线和旧源码保持；完整封存与正式提升尚未执行。新 skill 是执行规则，跨运行缓存、通用语义和自动投影工具尚未实现。

研发重构第5步（2026-10-16）：[12配方与三文件装配](../references/pcg/all-recipes-step5.md)接续四试点迁移其余八套。活动注册表v2驱动完整八阶段与直接分类路由，三份候选使用同一构建定义；各自独立重开140旧用例及12族边界、原8输出与全部旧属性。实际视图、家族全态与准确恢复分别绑定，本阶段总凭据给出有限覆盖的实际计数。当前[开发v4](../scripts/pcg/pipeline/develop_v4.py)；正式主文件、两批References、Library和历史冻结代码不变。未知安装能力与已知空材质／重复端柱债务保持。下一步先建立不可变旧叶组来源包，再正式提升、测量性能及归档；不声明已切换或加速。

研发重构第4步完成（历史，2026-10-14）：[四类真实试点交接](../references/pcg/real-pilots-step4.md)统一记录双拼／联排／L形公寓／板塔。新两项69／78组、43,351／53,750项独立重开检查与各十二对前后图通过，分别21／43个干净安装域，原8输出与全部旧属性精确等价；当前[入口v3](../scripts/pcg/pipeline/develop_v3.py)。非住户unit=-1保留，v1地址有效标记false；规范角色、无可选族family=-1、开口引用及center／lower-edge／bearing-base原点区别已明确。L重复端柱债务保持，板塔支承／屋面为真实组件／封口面而非通用点插槽；未知净空不作有效承诺。历史证据按各自Git提交保护；正式主文件、两批References与44冻结源保持。下一步迁移其余配方，再装配三文件并全量验收发布。

研发重构第4步首项（历史）：[联排跨批候选](../references/pcg/terrace-step4.md)保留37干净安装域、下沿中心anchor_kind1、完整Host地址／原引用／Opening Slots及palette对主体材质的原影响。61用例、22,026项与四对实际图通过，候选／恢复同字节；其v2入口和报告不因新模块回写。

研发重构第3步（2026-10-13）：[英伦双拼交接](../references/pcg/semi-pilot-step3.md)与[统一开发入口](../scripts/pcg/pipeline/develop.py)已完成。第二批recipe2/source3真实拆为Resolve→Layout→Boundary／Essential／Hosts→Surface→Material→Assembly；最终候选 `candidates/refactor-step3/PCG-Semi-v1-flow.blend` 六个实时对象，独立恢复同字节，正式主文件未替换。36组参数×8输出精确等价，6,955项独立构造／契约／隔离／材质检查、六对实际视觉与逐像素一致通过；30干净安装域代替366条等表达式网格，顶层10节点，递归8,215含165 Frame，不能声称总节点减少。公共Host必需字段认证，屋面／净空／支承通用schema与跨配方复用留待第4步；下一步第一批联排、第二批L公寓、高楼。第1／2步证据及保护源字节保持。

研发重构第2步（2026-10-12）：独立公共工具、模块／新旧契约和小型原生GN实验已建立，见[交接说明](../references/pcg/core-contracts-step2.md)与[统一pipeline](../scripts/pcg/README.md)。当前140个8输出用例全量回归；实验独立重开验证字段／常量、State采样、稳定地址、实例传播、支承与明确材质。实验是POINT立方体模型，未迁移生产或新增建筑视觉批准；三份建筑、Library与冻结源码字节保持。下一步为第二批英伦双拼真实模块抽取。

研发重构第1步：当前工作区先提交为 `ceaddeb`，基线提交 `2921723`；新增[研发入口](../workflows/building-pcg-development.md)、[职责与基线](../references/pcg/baseline-step1.md)及12配方注册草案。140个8输出行为fixture（72公开默认／种子／尺寸＋18第二批状态＋50第一批隐藏锁语法）、56张历史观察图及12配方性能保存于Data baselines。第一批References是表层研究，不是当前中层基线。第二批L公寓的228为坐标重复面的累计多余面数，接触合法性仍待专项审计。

[第1步独立校验](../../../../Data/261006-PCG/baselines/refactor-step1/validation.json)10,623项及9个篡改拒绝用例通过，默认12配方的8输出匹配原验收指纹；另有24次新进程首次求值测量。表层种子保持主体／必要结构／宿主几何与宿主语义，第一批主体附带的部分表层属性仍随种子变化。旧近郊独栋隐藏语法8存在空材质槽，已记录准确行为而未修复；完整用例覆盖不是全面质量认证。Git属性关闭共享内容及PCG证据的换行转换，保留原始LF／CRLF哈希。

当前状态：主文件已完成[类型、风格与完整户型整合](../references/building-pcg-type-style-integration.md)，日常主组 `PCG_Building_Typologies`，默认 `PCG_Typology_Overview`，12配方、11输入8输出、72统一入口对象、20场景；6,945项候选验收、8图实际观察和115项正式重开通过。分类为民房／公寓／高楼＋英伦／东亚＋显式本族Typology，只保留Surface/Structure两种子，无框架随机；新增配方追加稳定recipe_id与本族编号。两批已接受规则作为内部引擎保留，参考文件不改。此前[两层恢复](../references/building-pcg-two-layer-restoration.md)的785／24／116属整合前字节，准确版本保存在before-type-style恢复副本；第二批References的[固定框架与明显中层方案](../references/building-pcg-batch2-middle-v2.md)仍为1,214／24／138的独立活动参考。

历史阶段：2026-10-11日常入口参数收敛曾为10输入、候选完整验收2,043项与准确同字节正式新进程静态确认1,907项通过，见[框架实施说明](../references/building-pcg-frame-implementation.md)及本文对应阶段。2026-10-10三批框架交付与准确验收亦为历史认证；此前中层结构、六地标／固定原型、31件提取、33件表层规范化与各阶段验收保留原记录。旧组的“跨全部 Seed 保持主体不变”不能套用到 Structure Seed 或历史Frame Seed；下文阶段正文不代表当前入口仍有框架随机。

## 2026-10-11 类型风格与完整户型整合交付

主文件准确SHA为 `5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d`，对应r2候选准确字节。[交付凭据](../../../../Data/261006-PCG/manifests/261006-PCG.type-style.delivery.json)绑定[6,945项动态验收](../../../../Data/261006-PCG/reports/261006-PCG.type-style.validation-r2.json)、[8图实际观察](../../../../Data/261006-PCG/previews/type-style-r2/visual-review.json)、44脚本冻结哈希及最新状态同步；[新进程正式确认115项](../../../../Data/261006-PCG/reports/261006-PCG.type-style.formal-confirmation.json)全部通过。整合前29028bfa字节见[独立恢复](../../../../Data/261006-PCG/backups/261006-PCG_before-type-style_29028bfa.blend)。第一批保护签名859对象／51组／713材质及10场景，导入依赖357对象／7组／155材质，原54手动结构对照保持；References两份与Library的磁盘字节不变。

每种风格目前有3种民房、1种公寓、2种高楼；菜单选择完整规则，不混搭不同风格构件。Typology越界取本族合法边界并记录requested/resolved/fallback。切换分类不自动改变尺寸，生成时复制 `PCG_Typology_Houses / Apartments / Towers` 对应米制样例；总览只作展示。Width/Depth保留源主域意义，不代表完整附件包围盒。Hosts/State保留源 `pcg_*` 与 `pcg2_*` schema，新增分类 `pcg_catalog_*` 只在Resolved State。两个保留源引擎继续独立控制中层与表层兼容关系。

本轮为分类与整合认证，逐输出精确几何／材质／原语义源等价；拓扑有效性沿用各批已接受门槛，第二批独立附件的228组坐标重复接触仍记录为诊断，主体要求严格单壳。组件遍历身份不用于等价，体积比较用确定顺序双精度积分及1e-9容差，原门槛正体积算法保留。8幅默认分类预览不代替此前两批24图随机比较；不穷举连续参数、全部随机池或隐藏接触。详见[完整分类整合说明](../references/building-pcg-type-style-integration.md)。

## 目标与首版范围

生成可独立使用的摩天大楼、市区楼房、郊外木屋，只保证建筑外观完整，不生成房间、楼板、室内家具或内部结构。测试资产为仓库根下的 `Data/261006-PCG/261006-PCG.blend`；不将实验直接写入 `Library.blend`。

首版使用一个 Geometry Nodes 节点组 `PCG_Building`，通过三组对象参数展示风格差异：

| 对象 | Style | 外观规则 |
|---|---|---|
| `PCG_Skyscraper` | 0 | 多层矩形体量、重复窗格、平屋顶 |
| `PCG_Urban` | 1 | 中低层矩形体量、墙窗组合、底层入口、平屋顶 |
| `PCG_Cabin` | 2 | 低层矩形主体、木质外墙、双坡屋顶与两侧山墙 |

首版建筑主体的 footprint 为完整矩形，不实现退台、不规则 footprint 或逐体素随机增删。后续扩展继续使用本文件的外露面原则。

## 四步生成方案

### 1. 创建基础部件

基础部件是可拼接的外壳面片，不是每格一个闭合方块。每块墙面片的外周边界位于标准格边，局部尺寸统一；普通墙、凹窗墙和入口面片可以互相替换。玻璃和门面使用材质与适度内凹表达，凹面外围和底面全部补齐，不能留下通往建筑内部的孔洞。

凹窗面片由外周轮廓、窗框或过渡环、凹陷侧面和窗底面组成，完整替代该标准格的墙面。不得同时保留原大墙面再叠加整张窗口面片，以免产生重复面或闪烁。普通墙可以保留标准格的平面；门采用闭合凹面，不制作室内入口通道。

面片自身可以是有边界的曲面；最终由邻接墙、屋顶、底面共同形成闭合主体。共边上的顶点位置和采样数量必须一致，尤其是窗墙与普通墙、木屋墙面与山墙之间的拼接。

### 2. 构建标准网格域

首版用 subdivided `Mesh Cube` 的边界表面建立标准矩形域。宽、深按 `Width Bays`、`Depth Bays` 与 `Bay Width` 离散；高度按 `Floors` 与 `Floor Height` 离散。所有后续模块的位置、朝向和判断都来自这一表面域。

木屋在 X 方向采用 `2 × Width Bays` 格细分：顶面、底面、正背立面和山墙共享这一采样。正背立面的面片宽度为 `Bay Width / 2`，左右立面仍采用 `Bay Width`。建筑实际宽度仍为 `Width Bays × Bay Width`；加密仅用于坡顶与共边配合，不代表增加房间或改变建筑内部结构。摩天楼和市区楼房继续采用 `Width Bays` 格细分。

这等价于完整矩形占据域的外露面集合：只需要表面格，完全不构造内部体素。域在逻辑上仍可表达标准整数格坐标，但实体网格只包含边界。

### 3. 领域判断与模块填充

根据面朝向区分侧面、顶面、底面；侧面再按楼层、面位置、风格和稳定随机值选择普通墙、凹窗墙或底层入口。模块选择规则必须互斥，例如入口优先于窗，窗优先于普通墙，不能让同一格重复实例化。

侧面格中心用于安置面片，面法线用于确定朝向；统一局部坐标和缩放，保证所有风格共享同一标准格尺寸。随机类型来自 `Seed` 和稳定格编号；随机只控制窗墙选择等外观差异，不随机删除主体网格。

摩天大楼和市区楼房的屋顶、底面使用独立分支。木屋以规则屋顶网格变形成双坡面，再补充两片山墙；坡面、山墙和立面的共边必须使用一致坐标与采样。

木屋屋脊必须包含显式网格采样。双坡顶面按 `z = Roof Height × (1 - abs(2x / Width))` 相对檐口变形；首版统一采用 `2 × Width Bays` 格 X 细分，保证任意整数宽向跨数都包含 `x = 0`，避免奇数跨数下屋脊变成平截面。

两片山墙由 `Mesh Grid` 建立，X 采样与顶面完全相同，Y 方向只有两排顶点，分别映射到檐口和坡顶轮廓。端点的上下顶点重合，最终由 `Merge by Distance` 转换为有效的端部三角面。`Roof Height ≤ 0.01m` 时，坡面和山墙统一按零高度处理，生成平顶；这一规则避免极小山墙与焊接容差冲突。山墙底边与正背立面顶部使用同一 X 采样，不能用一条未细分的长边替代，否则合并后仍可能留下 T 形连接。

### 4. 结束填充与合并顶点

全部边界面片拼装后执行 `Realize Instances`，再执行 `Merge by Distance`。合并距离应远小于窗凹深度，并与标准格尺度成比例；建议不超过 `min(Bay Width, Floor Height) × 1e-5`，最终以实际几何检查结果为准。

`Merge by Distance` 只能焊接重合或相近顶点，不能自动删除内部面。若把相邻闭合立方体逐格填充，即使顶点合并，共用位置的两张内部面仍会保留，可能形成重复面与非流形结构。本方案从生成阶段只创建外露曲面，最后的焊接负责消除模块接缝，而不是修复错误的实体填充。

完整外壳必须包含屋顶、底面和山墙。顶点焊接之后仍需检查共边面数、退化面、重复面与法线；不能仅凭视觉上没有缝隙宣布几何完整。

## 节点组接口

首版 `PCG_Building` 统一使用以下输入。字段顺序、socket 类型和 modifier 标识符以实际节点组读回为准。

| 参数 | 类型 | 用途 |
|---|---|---|
| `Style` | Integer | 0 摩天楼、1 市区楼房、2 木屋 |
| `Width Bays` | Integer | 宽向标准格数量 |
| `Depth Bays` | Integer | 深向标准格数量 |
| `Floors` | Integer | 主体楼层数 |
| `Bay Width` | Float | 单格水平宽度 |
| `Floor Height` | Float | 单层高度 |
| `Roof Height` | Float | 木屋双坡屋顶相对主体顶部的高度；≤0.01m 按平顶处理 |
| `Seed` | Integer | 稳定随机种子 |
| `Window Probability` | Float | 可用墙格选择窗模块的概率，范围 0–1 |

首版不暴露未实现的退台、体素掏空或室内生成参数。固定窗框比例、凹深与材质可以在模块内部设置；若未来开放为参数，需要验证最小格尺寸仍能保持面片有效。

## 后续扩展原则

退台、不规则 footprint 和组合体量需要显式占据函数 `F(i,j,k)`。对每个占据格检查六个正交邻居，仅当当前格占据、相邻格未占据时生成该方向外露面：`exposed = F(cell) AND NOT F(neighbor)`。这与首版完整矩形表面域一致，只是外露面集合由规则计算而非 Cube 边界直接提供。

占据规则应产生连续体量，例如嵌套楼层截面。不能用逐格独立随机删格代替建筑规则，否则会生成碎洞、孤立块或只在角点相接的非流形体量。新增屋檐、栏杆或外挂部件时，应明确它们是主体外壳的一部分还是独立封闭装饰，并检查是否产生交叠和重复共面。

## 验证证据

2026-10-06 使用 Blender 5.2.0 LTS 构建 [测试文件](../../../../Data/261006-PCG/261006-PCG.blend)，并在新进程中重新打开进行验证。[JSON 报告](../../../../Data/261006-PCG/reports/history/261006-PCG.validation.json) 显示最终 21 项求值验证全部通过：包含网格最小尺寸、三层、无窗/全窗、木屋零坡高/高坡顶/奇数宽度、种子重复与参数恢复，以及极小坡高归零和最大宽度下最小有效坡高边界。无失效节点连线或修改器警告。

| 默认预设 | 参数概况 | 顶点 | 边 | 面 | 玻璃面 / 入口面 |
|---|---|---:|---:|---:|---:|
| 摩天楼 | 6×5 格，24 层，3.0m 格宽，3.4m 层高 | 6926 | 13848 | 6924 | 527 / 1 |
| 市区楼房 | 5×4 格，6 层，3.0m 格宽，3.2m 层高 | 1374 | 2744 | 1372 | 101 / 1 |
| 木屋 | 4×3 格，1 层，2.4m 格宽，3.2m 层高，2.2m 坡高 | 242 | 482 | 242 | 12 / 1 |

三种默认主体均为一个连通外壳：每条边恰好连接两面，边/顶点非流形数、相邻面绕序错误、重复面和退化面均为 0，体积为正。每次参数测试还核对入口面恰好一个；无窗时玻璃面为 0，全窗时玻璃数为全部墙格减去入口格数。

相同种子和参数的坐标、面索引及材质索引 SHA-256 相同。摩天楼默认窗概率为 1，因此改变种子不会改变它；市区楼房和木屋默认概率小于 1，改变种子会改变窗墙分布，重复同一种子可复现。

已实际查看 Eevee 渲染的 [总览](../../../../Data/261006-PCG/previews/base/overview.png)、[摩天楼](../../../../Data/261006-PCG/previews/base/skyscraper.png)、[市区楼房](../../../../Data/261006-PCG/previews/base/urban.png) 与 [木屋](../../../../Data/261006-PCG/previews/base/cabin.png)：确认三种轮廓、凹窗与入口、平顶和双坡顶/山墙完整。预览相机按求值包围盒适配画幅；这是首版体量和外壳演示，未实现精细屋檐、栏杆、退台等外观细节。

节点图含主组 10 节点及三个子组：`PCG_01_GridDomain` 17、`PCG_02_FacadeFill` 45、`PCG_03_Closure` 42；主组保存最终 Realize / Merge。文件内有 `README_PCG_方案与使用.txt`。脚本为 [构建](../scripts/build_building_pcg.py)、[验证](../scripts/validate_building_pcg.py)、[渲染](../scripts/render_building_pcg.py)，运行方法见 [Scripts](../scripts/README.md#建筑-pcg-测试)。构建脚本拒绝覆盖已有文件，并禁止在交互 GUI 中清空未保存场景。

## 本次确认的 Blender 5.2 API

- `NodesModifier` 参数采用 typed RNA：`getattr(modifier.properties.inputs, socket.identifier).value`；不再直接支持 `modifier[identifier]`。输入模式为 `VALUE` / `ATTRIBUTE`，验证脚本同时兼容旧版 IDProperties。
- `Merge by Distance` 的模式在 5.2 为 `inputs["Mode"].default_value = "All"`，不是节点的 `.mode` 属性。
- `Geometry to Instance` 的多输入新链接从顶部插入；需要反向添加 Blank / Window / Door，才得到索引 0 / 1 / 2。拓扑正确不能证明模块选择正确，本次通过材质面数额外核验。

首版参数的支持范围为 modifier 界面范围：宽/深 1–24、层数 1–64、格宽 1–6m、层高 2–6m、坡高 0–6m、窗概率 0–1。不承诺驱动或脚本绕过范围后的任意值都产生有效网格。

## 结构与风格扩展：第一批实施

2026-10-06 用户认可首版基本结构，要求先设计两个后续阶段。完整研究与方案见 [建筑 PCG 扩展计划](../references/building-pcg-expansion-plan.md)：A 为屋顶设备、通道/外楼梯、阁楼窗/凸窗及特色构件目录；B 为独栋/联立塔楼、公寓/别墅、农场/城镇小屋的基础域、单元与屋顶规则。

计划采用 BR-EN 英伦核心与 EA-JP 日本城镇/近郊两套首发模板。用户随后批准实施；2026-10-06 已在同一文件新增 `PCG_Architecture_Lab`，保留 `PCG_Test_Lab` 和原 `PCG_Building`。本批交付 A0/A1、A2 的检修与完整外梯，以及 A3 的凸窗/山墙窗替换；外廊、坡面老虎窗和 B 阶段仍待实施。

六个实时样板为 `PCG_BR_Tower / Urban / Cottage` 和 `PCG_EA_Tower / Urban / Cottage`，共同使用 `PCG_Building_Architecture`。选择对象，在 `PCG Architecture` 修改器调整原九项尺寸/种子参数，以及 `Region`（0 英伦、1 日本）、`Roof Equipment / Roof Access / Roof Trim / Drainage / Entry Detail / Exterior Stairs / Bay Windows / Attic Window` 八项开关。默认楼层为 18 / 5 / 1，每对地域样板体量、种子相同；种子可调整。

实现的外观系统：屋顶风机/设备箱、面板天线桅杆/机柜、朝维护通道留口的设备屏风、带封闭门的检修小间、检修盖备用入口、维护主通道与每台设备的服务分支；女儿墙压顶、坡顶屋檐/屋脊/封檐、檐沟/落水管/墙支架/弯接；随层高重建的雨棚/门廊/台阶；完整折返外梯、平台/扶手/支柱和匹配侧门；英伦烟囱/凸窗、日式深檐/深色格栅窗框/后侧空调，以及两套山墙阁楼窗。四格玻璃与窗框属于密封面片，原墙面不会留在背后；不生成室内。

关键容量与连接规则：

- 屋顶设备/小间需宽 >8.6m、深 >7.5m；屏风需宽 >11m、深 >8.4m，桅杆需宽 >10.6m、深 >10.9m。设备最坏随机偏移下，服务通道距屏风至少 .38m；桅杆距风机/屏风至少 .50/.40m。关闭小间而保留设备时生成封闭检修盖和相连路径。
- 外梯只用于市区类型、至少两层，深度 > `半梯段水平长度 + Bay Width + 2m`。每半段步数为 `ceil(Floor Height / .36)`，踏宽 .28m；平台顶与门槛 `楼层标高 + .04 × Floor Height` 对齐，平台沿门宽方向深度 `.60 × Bay Width + .30m`。
- 主入口以奇偶格数推导格中心、再用中心距离选唯一格，避免 2.8m 等非整数跨宽的浮点边界误选两个门。雨棚净高 `.88 × Floor Height + .20m`，支柱落地，台阶覆盖门槛全宽。
- 阁楼窗只替换中央两片山墙格；需 X 采样数 ≥6、坡高 ≥1.8m、宽 >4.5m；不足时回退为完整山墙。当前不是坡面老虎窗。
- 风机采用 `Seed+101 / ID17`，在固定设备域内轻微改变位置，服务通道同步更新。立面仍使用独立 `Seed`；装饰开关不洗牌普通窗墙。`Window Probability` 仅控制普通窗墙，专用窗/门由各自规则控制。

主组输出 `Geometry / Shell / Details`，面属性 `pcg_role` 为 1 主体、2 附件。仅焊接外壳的共享边界；附件保持独立封闭实体，支撑处允许声明的接触/嵌入。节点保留生成过程中的恢复快照，当前六对象只引用正式主组。修改前已确认本地无 Blender 编辑器，并在 `.git/pcg-recovery/` 留存与基线 SHA-256 相同的独立恢复副本；`Library.blend` 哈希保持不变。

目录 [JSON](../../../../Data/261006-PCG/catalogs/261006-PCG.catalog.json) 保持原 24 项分类，逐项写明状态、来源、宿主、操作类型、足迹、净空、支撑、材质、依赖与种子频道；包含已实施/部分实施/计划项目，不代表 24 套完整资产均已制作。

独立重新打开后的 [扩展验证报告](../../../../Data/261006-PCG/reports/history/261006-PCG.expansion.validation.json) **102/102 通过**：六样板及最小尺寸、尺寸变化、奇数跨数、零坡高、2m/6m 层高、八项开关、重复种子/参数恢复；外壳为单闭合连通组件，附件组件闭合且体积正，无退化/重复索引面、失效连线或修改器警告。额外核对入口/出口位置与数量、实际踏步数量/踏高、顶平台高度、输出角色及部件族隔离。默认市区五层有 4 个侧门、72 级踏步，踏高约 .177778m；三层 2m/6m 层高试例踏高约 .166667/.176472m。报告的省略原因由参数和配方推导，非全体附件的实测碰撞证明。

| 默认样板 | 完整输出面数 |
|---|---:|
| BR / EA Tower | 15680 / 15746 |
| BR / EA Urban | 5420 / 5586 |
| BR / EA Cottage | 1084 / 1100 |

原基线 **21/21 回归通过**，指标仍只属于原始三个对象。预览已输出并实际查看 [六样板总览](../../../../Data/261006-PCG/previews/architecture/overview.png)、六个完整建筑视图和屋頂/小屋局部；局部相机 24m、768px，提供初始 32px/m 观察尺度。默认 0.075m 外梯栏杆、实体中尺度构件与材质砖缝沿用 D2 方向；本批没有制作倒角和 LOD，尚不是全部地域类型的最终美术锁定。

共享实现为 [扩展构建](../scripts/expand_building_pcg.py)、[附件库](../scripts/building_detail_assets.py)、[扩展验证](../scripts/validate_building_expansion.py)、[扩展渲染](../scripts/render_building_expansion.py)。Blender 内 `README_PCGA_建筑细节与风格.txt` 说明参数、容量与未实现范围。

修改既有 `.blend` 时继续遵守 [Blender 安全规则](../../../rules/blender-safety.md)：确认目标文件与实例、同步用户当前状态并保存独立恢复副本。该实验不隐式暂存、提交或修改外部源资产。

## 2026-10-07 地域参考原型验收

用户指出六个 PCG 样板仍缺少地域特征，并授权自行查找模型、检测质量及创建合适原型；本阶段不限定精度，以特征还原为主。已交付独立 [261006-PCG-References.blend](../../../../Data/261006-PCG/references/261006-PCG-References.blend)，四份原创外观研究：英格兰 Victorian terrace、Cotswold 石屋、京都厨子二阶町屋、日本深檐寄棟独栋。尺寸与隐藏部位为估算，未声称测绘复原；未接入现有 PCG。

[初次保存后检查](../../../../Data/261006-PCG/reports/history/261006-PCG-References_before-towers.validation.json) 368/368 通过，46 个网格、38,072 三角形；四主体闭合连通，全部组件闭合、体积正，无退化／重复索引面，主壳无重合面。附件存在声明的贴合接触，尚非参数化拼接接口。已实际观察材质／灰模正背视图及[总览](../../../../Data/261006-PCG/previews/references/overview_material.png)。

[参考原型与提炼交接](../references/building-pcg-reference-studies.md)是本阶段完整来源、质量、验收范围与下一阶段规则入口；[外部模型报告](../references/reference-model-quality.md)区分已下载实测与仅页面筛选。下载的维多利亚模型授权不明且主组件开放／纹理路径失效；Kenney CC0 通用包不作为日本地域依据。原 PCG、Library 磁盘哈希与阶段开始时一致，未操作原有未保存 GUI。

下一步应从四个原型提炼体量比例、屋面、特色窗／入口与组合约束，再修改 PCG 的基础网格和配方；恢复统一 D2 精细度在地域轮廓成立后进行。本次固定原型验证不代替未来参数边界、接口和种子检查。

### 同日补齐两座高层参考

用户目测接受原四份后，要求英国近现代／东亚现代各一座高层。已补充伦敦Centre Point（1966，约117m，混凝土折面框格／架空收腰柱）和上海环球金融中心（2008，492m，对置弧线切削／真实梯形通口／玻璃幕墙）。两份都是官方现实资料驱动的原创外观研究；未取得的外部模型候选没有被冒称几何实测。

当前同一参考文件包含三个场景：原`PCG_Reference_Studies`四份完整保留；`PCG_Tower_Reference_Studies`两座米制高层；默认`PCG_Tower_Comparison`为100m展示高度归一化的集合实例，不改变原型网格、不代表实际相对高度。[高层对照](../../../../Data/261006-PCG/previews/references/towers_comparison_material.png)与正背材质／灰模已经实际观察；背视补光限后台渲染内存。

最终[六原型检查](../../../../Data/261006-PCG/reports/261006-PCG-References.validation.json)614/614通过：65个语义网格、166,596三角形，所有主壳／附件组件封闭且正体积；另核查Centre Point真实框格与收腰支柱、SWFC主壳genus1／17条通口射线／深度收分／幕墙避孔。新增前后[精确保留清单](../../../../Data/261006-PCG/manifests/baselines/261006-PCG-References.lowrise-baseline.json)一致；新增前恢复副本为`Data/261006-PCG/backups/261006-PCG-References_before-towers_83fe9ccc.blend`。现有PCG和Library未改，尚未进行PCG规则提炼或集成。详见[原型交接](../references/building-pcg-reference-studies.md)。

## 2026-10-07 原型部件与实时类型配方接入

用户授权拆分六个原型、直接加入／改造原PCG。正式 [261006-PCG.blend](../../../../Data/261006-PCG/261006-PCG.blend) 已更新，恢复副本为 [261006-PCG_before-modular_1faa844c.blend](../../../../Data/261006-PCG/backups/261006-PCG_before-modular_1faa844c.blend)。GUI唯一进程7244打开干净的参考审核文件；通过完整路径握手排除同目标编辑，未保存／重载GUI。更新记录见 [integration.json](../../../../Data/261006-PCG/manifests/261006-PCG.modular.integration.json)。参考源与 Library SHA-256 均保持原值。

从参考提取／按已验收构造明确重建 **31 件米制资产、124 个安装锚点、4,684 三角形**。29件是闭合附件装配，2件是开放主体墙片；来源、局部坐标、名义安装尺寸与实际足迹、宿主／接触／净空等见 [部件契约](../references/building-pcg-parts.md)。各源网格单位变换并已标记 Blender Asset，排架副本的展示缩放不影响源原点。补充设备明确来自原自创PCG构造，未冒称从真实地标实测提取。

`PCG_Building_Regional` 统一分派六个实时节点配方：0 VictorianTerrace、1 CotswoldCottage、2 KyotoMachiya、3 JapaneseSuburban、4 CentrePoint、5 SWFC。原三个基础对象与六个细节样板全部保留。新场景：

- `PCG_Regional_Lab`（默认）：六个原生米制 `PCGR_*` 样板，修改器 `PCG Regional` 可调宽深、层高／层数、户数、屋顶、附翼、种子、装饰与塔冠。
- `PCG_Regional_Comparison`：集合实例按默认完整外观高度归一化至11m展示；缩放随后固定，编辑时源仍实时更新，不代表实际相对高度。
- `PCG_Parts_Library`：31源件与124锚点隐藏，显示独立排架副本和名称。源库已内置，无外部链接依赖。

联排／町屋通过开放单元外周条带与两端墙构造连续外皮，没有内部共墙。石屋通过语义坐标实时改变两座不等檐口山墙／交屋面及后翼，山墙数量固定；独栋主屋与玄关附翼采用真实合成外边界。高层用解析外壳变形和实际立面行重复，SWFC塔冠由真正genus1贯通外壳形成，幕墙在孔口域终止。不是整栋参考模型缩放，不依赖Python handler。

类型范围由GN实际夹限：联排1–8户／1–4层、町屋1–6户／1–2层、石屋固定1户／Floors=1、日本独栋固定1户／1–3层、高层1–160层；宽深／屋顶等各有兼容范围。`Profile`只选择配方，不自动重置已有数值；优先复制对应样板预设。[使用说明](../references/building-pcg-modular-guide.md)列出精确默认值和忽略参数；模块 [catalog](../../../../Data/261006-PCG/catalogs/261006-PCG.modular.catalog.json) 的 `integration_usage` 区分当前直接引用与后续可用部件，未声称所有资产已随机混搭。

主体 `Shell` 为一个闭合连续组件；`Details` 包括独立闭合必要屋顶和可选附件。关闭 `Details` 输入仍保留类型的必要屋面。只焊主体，不对附件全局 Merge；`pcg_role=1/2` 分别为主体／附件。Seed仅改变有支承的可选附件，主壳不变。两个开放墙片必须替换相应外皮并焊外围，不能当封闭附件输出。

独立保存后 [模块验证](../../../../Data/261006-PCG/reports/261006-PCG.modular.validation.json) **343/343通过**：31件拓扑／124锚点、六默认与声明参数边界、实际楼层／入口单元数量、必要屋顶与附翼、seed变化／复现、SWFC9条贯穿射线及开口关闭后命中、genus变化、真实输入越界夹限。全数值越界探测确认修改器收到越界值，因此夹限来自GN求值。既有72对象、29节点组、38材质功能状态保存前后／重开一致；原 [21项](../../../../Data/261006-PCG/reports/261006-PCG.modular.legacy-base.validation.json) 和旧扩展 [102项](../../../../Data/261006-PCG/reports/261006-PCG.modular.legacy-expansion.validation.json) 回归通过。

实际查看六类材质／灰模与参数变例、[部件库](../../../../Data/261006-PCG/previews/regional/parts_library_material.png)和[保存场景总览](../../../../Data/261006-PCG/previews/regional/saved_scene_comparison.png)。当前完成类型特征与部件化，统一D2最终美术、倒角／LOD、更多风格与任意混搭仍是后续工作；343项并非任意参数全组合／全附件碰撞或工程测绘精度证明。

实现入口为 `extract_pcg_parts.py / pcg_lowrise_profiles.py / pcg_tower_profiles.py / integrate_modular_pcg.py / validate_modular_pcg.py / render_modular_pcg.py`，详见 [scripts索引](../scripts/README.md)。

## 2026-10-07 PCG 资产目录整理

用户要求单独收纳 PCG 并清除垃圾文件。活动资产已统一迁入 [Data/261006-PCG/](../../../../Data/261006-PCG/README.md)：正式生成文件位于根目录，参考原型、目录、报告、保留清单、恢复副本、预览与外部来源分别置于 `references / catalogs / reports / manifests / backups / previews / sources`。中间审核版本、过时审核报告及哈希相同的重复副本已清理；独有的旧自动保存版本保留于 `backups/`。共享脚本保留在 `.agents/agents/blender-agent/scripts/`，后续新构建输出使用 `reviews/`；脚本默认值和文档活动链接同步更新。历史阶段的验收数值与状态叙述保留，链接指向整理后的留存证据。

## 2026-10-07 普通类型与 Seed 外观规范化

用户要求扩大普通建筑参考、规范基础部位，剔除上海环球金融中心等不能构成可重复建筑语法的特殊原型，并使 Seed 真正改变外观组合而保持基础结构。本轮保存后独立验证与原状态保护已通过，PCG和参考文件均已提升至正式入口；本段605／304项及旧21＋102项回归是当前证据，不沿用上段343／614项作为新实现证明。

已完成[普通类型研究与部件规范](../references/building-pcg-standardization.md)及 [pcg_standard_parts.py](../scripts/pcg_standard_parts.py)：**33件原创网格、13个兼容宿主族、132个安装锚点、5,644三角形**。来自 Historic England／地方政府、京都市、UR 与厂家构造资料的类型证据支持普通联排、石屋、战后重复楼、日本町屋变体、独栋／标准住宅楼与通用幕墙。未下载或宣称检查第三方三维模型，尺寸为宿主兼容名义估算。独立factory部件检查通过：各组件闭合、体积正，无退化／非流形边／孤立顶点；实际查看过部件材质正视预览。这是原件检查，不是已保存 PCG 全流程验收。

正式构建新增主组 `PCG_Building_Variants`，活动 Profile 为 0 VictorianTerrace、1 CotswoldCottage、2 KyotoMachiya、3 JapaneseSuburban、4 ConcreteSlab、5 RegularCurtainTower。前四类克隆既有连续边界规则并替换兼容外观，后两类使用普通矩形主体及重复混凝土／幕墙语法，不引用地标塔身、收分或独特塔冠。新场景 `PCG_Variation_Lab / PCG_Seed_Comparison / PCG_StandardParts_Library`，样例 `PCGV_*` 使用 `PCG Variants` 修改器。

`Seed` 控制整栋协调的窗分格、入口、木格／虫笼节奏、窗帽／带饰、栏杆、框格／幕墙表达和配色；高层另控制重复开间密度、层带节奏、屋面设备数量与布置。随机不移动或删除主体开口、不改变轮廓／层数／共享墙／平台门槛域。`Variation=false` 冻结对应配方标准外观，保持对 Seed 的独立性；低层冻结为类别0，高层使用外观seed7，因此两类冻结基准不应误称完全相同。`Shell` 几何坐标与拓扑须跨 Seed 一致，材料可变化；输出仍为 `Geometry / Shell / Details`，`pcg_role=1/2`。

旧 `PCG_Regional_Lab / PCG_Regional_Comparison / PCG_Parts_Library` 归入 `Archive_*`，网格／材质／规则保留作为历史对照；原 `PCG_Test_Lab / PCG_Architecture_Lab` 继续保留。上海环球金融中心从活动配方与参考目录排除，参考文件中的旧模型删除前保留完整恢复副本；活动参考入口是 `PCG_Typology_Grammar_Studies` 与 `PCG_Reference_StandardParts`。Centre Point 完整特定原型仅作为历史研究，不充当通用混凝土主体模板。

六活动类型不是六种任意主体生成器：石屋固定山墙数量、町屋低上层、独栋附翼及原有开口域仍有明确支持边界。更多参考目前丰富部位词汇和受约束外观，尚不能据此宣称已生成所有 Georgian 户型、全二层町屋、板式公寓平面或各种屋顶拓扑。实际默认、范围、使用部件与频道以本轮活动目录和保存后报告为准。

本轮[PCG独立验证](../../../../Data/261006-PCG/reports/261006-PCG.variation.validation.json) **605/605通过**，测试seed0／1／7／19／20／41／73／99。按Profile0–5，主体几何Hash各为1个；实际附件几何Hash数量为7／7／4／7／8／8，含材料的外观Hash为8／7／7／7／8／8。记录Variation关闭冻结、seed重现、必要屋面、宿主和通行标高、参数边界与真实楼层／户数响应；不是仅检查modifier里的Seed数值。

[活动参考验证](../../../../Data/261006-PCG/reports/261006-PCG.references-variation.validation.json) **304/304通过**，其中27个入口／上亮可见与净距检查全部通过；核查15个来源URL的保存记录、18个实时研究对象、33件／13族／132锚点、SWFC排除、四低层原型及53个成熟材质保留。URL检查针对已保存研究记录，不重复请求远程网页。来源支持构造类型，18份研究是原创兼容表达，不是18座实测模型。

[旧系统保护](../../../../Data/261006-PCG/reports/261006-PCG.variation.legacy-preservation.json)确认363对象／36节点组／141材质功能状态不变，仅允许三个旧场景归档改名和状态标签；原基础 **21/21**、旧扩展 **102/102** 回归通过。正式PCG SHA-256为`bdd3bc67d41a72b539145121bf56c5b289cbe9a57c5b736a86077284e0155964`，正式参考为`6cde41b1ad74c821e6ab81b3c8c877ec4b082e3a29da619c488a87fa92e9c92f`；[提升凭据](../../../../Data/261006-PCG/manifests/261006-PCG.variation.integration.json)关联准确验证字节、报告与恢复副本，`Library.blend`未修改。旧目录格式保留，由[目录生命周期](../../../../Data/261006-PCG/catalogs/lifecycle.json)区分活动／历史。

16幅保存结果的材质／灰模预览已实际观察，含六类同尺寸seed三联、[矩阵](../../../../Data/261006-PCG/previews/variation/seed_matrix_material.png)和[部件库](../../../../Data/261006-PCG/previews/variation/standard_parts_material.png)。检查与视觉证据覆盖本轮明确参数探测和构造边界，不承诺任意组合、全附件自交解算或工程精度。

## 2026-10-07 中层结构随机化实施

用户认可[中层结构方案](../references/building-pcg-structure-randomization-plan.md)后授权实施。当时正式入口为 [261006-PCG.blend](../../../../Data/261006-PCG/261006-PCG.blend)，主组 `PCG_Building_Structures`；默认 `PCG_Structure_Lab` 的六个 `PCGS_*` 对象使用 `PCG Structures` 修改器。`PCG_Structure_Comparison` 保留54个实时节点对象，展示18个明确结构状态 × 表层Seed1／7／19，同一类型固定展示比例。旧 `PCG_Building_Variants`、`PCG_Variation_Lab / PCG_Seed_Comparison`、标准部件库及早期样板原样保留。

结构在固定框架规格内选择局部语法，而不是随机切换整栋成品。当前六类型共 **50个获准组合**，真实规则、默认值和支持边界见[结构目录](../../../../Data/261006-PCG/catalogs/261006-PCG.structure.catalog.json)：

| Profile | 结构词汇 | 获准组合数 |
|---|---|---:|
| 0 VictorianTerrace | 整排平直／折角凸窗，连续双坡屋顶 | 2 |
| 1 CotswoldCottage | 0／1／2前部檐口山墙，低后翼 | 6 |
| 2 KyotoMachiya | 后部等高／低后翼，三档连续街檐 | 6 |
| 3 JapaneseSuburban | 寄栋／切妻／现代平顶，玄关翼，二层通行阳台 | 12 |
| 4 ConcreteSlab | 全高平顶／顶部一次退台，屋顶机房，三档次级格网 | 12 |
| 5 RegularCurtainTower | 全高平顶／顶部一次退台，屋顶机房，三档次级格网 | 12 |

`Structure Seed / Structure Variation` 控制中层；既有 `Seed / Variation` 控制兼容部件与协调配色。主屋宽深、楼层标高、层数／户数由显式框架参数确定；结构种子允许改变外伸、屋顶轮廓、退台和实际宿主。固定中层后改变表层种子，`Body Shell / Essential Structure / Hosts` 的坐标与拓扑严格不变，材质可以变化。高层次级格网密度已归入中层；旧表层种子控制密度的行为保留在旧组，不承诺跨规则版本输出完全相同。

新增 `Roof / Bay / Balcony / Wing Mode` 与 `Gables / Eaves / Setback / Mechanical / Density Mode`。手动锁定先参与类型、尺寸、楼层与部件兼容过滤，再对剩余合法组合加权选择，不用随机失败重抽或静默修改锁定值。`Structure Variation=false` 冻结自动结构选择，手动枚举仍有效；`Wing Mode=Use Existing` 读取旧Wing含义，选择Auto才由结构种子接管。一层强制阳台、传统联排／町屋强制平顶等冲突使建筑输出为空，独立 `Resolved State` 点域保留 `pcg_valid / pcg_error`、请求值、实际组合与框架信息；实时GN没有“上次合法模型”缓存，也不拦截全部Blender原生导出操作。

新输出为 `Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`。`Body Shell` 是单连续闭合主体，无内部共墙／楼板；仅焊主体拼缝。必要屋面、凸窗帽、平台与支承独立输出，选中阳台的栏护属于必要Surface，关闭Details仍保留这些内容。阳台开启时输出真正通行门族10，门底与固定平台顶 `1.03 × Floor Height` 对齐；关闭后恢复普通窗槽族9。平台／支承按完整闭合组件几何语义拆分，三款栏护只改变表层，不按材质索引猜测结构部件。

宿主在安装前独立生成，包含 `host_id / host_role / unit_id / floor_id / facade_id / semantic_slot / position / orientation / nominal_size / support_id / opening_id / roof_plane_id / clearance / allowed_family`；表层FACE标签与宿主语义ID对应。结构与表层使用独立命名空间及显式常量随机ID，重复域Index仅用于明确的户／层语义地址，不充当隐式随机身份。仍复用33件／13族规范部件，并为烟囱等成熟部件登记固定屋面宿主；协调配色克隆材质，旧shader与源部件不改。

新基准包含必要修正，不宣称与旧壳逐字节等同：联排入口门叶／上亮封盖匹配标准门真实分区，后窗中心匹配凹槽；独栋无翼仍有前入口、平台门槛一致，一层主／翼屋面使用真实局部联合边界，现代平顶女儿墙连续；石屋阁楼窗与屋面接缝按真实净距修正。旧成熟对象、组、材料和修改器行为保持不变。

独立重新打开最终保存字节后的[结构验证](../../../../Data/261006-PCG/reports/261006-PCG.structure.validation.json) **1202/1202通过**，覆盖全部50个合法结构组合、重点尺寸边界、双种子复现／分别冻结、手动冲突、主体闭合与角色分流。[宿主兼容验证](../../../../Data/261006-PCG/reports/261006-PCG.structure.hosts-validation.json) **11894/11894通过**，含4494次强制兼容部件安装与1404条入口／通行／窗洞净距射线；覆盖声明的宿主身份、兼容成员及关键相互作用，不是所有参数和饰件材质的完整笛卡尔积或任意自交证明。

[旧表层回归](../../../../Data/261006-PCG/reports/261006-PCG.structure.variation-regression.json) **605/605通过**；[精确保留与旧回归](../../../../Data/261006-PCG/reports/261006-PCG.structure.legacy-preservation.json)确认原8场景、658对象、43节点组、576材质功能状态不变，原基础 **21/21**、扩展 **102/102**通过。14幅材质／灰模视图展示六类型各自的同框架结构 × 表层种子与[完整矩阵](../../../../Data/261006-PCG/previews/structure/structure_matrix_material.png)，[视图记录](../../../../Data/261006-PCG/previews/structure/views.json)与[实际视觉审查](../../../../Data/261006-PCG/previews/structure/visual-review.json)关联准确保存Hash。

正式PCG SHA-256为 `60a4a8cdcd09b30112ec3cda5b0d6e0f2599c814ab6af6329a242429181414cc`；独立恢复为 [261006-PCG_before-structure_bdd3bc67.blend](../../../../Data/261006-PCG/backups/261006-PCG_before-structure_bdd3bc67.blend)，Hash仍为本轮前 `bdd3bc67d41a72b539145121bf56c5b289cbe9a57c5b736a86077284e0155964`。[提升凭据](../../../../Data/261006-PCG/manifests/261006-PCG.structure.integration.json)关联准确验证、视觉证据与保护资产；[正式文件重新打开确认](../../../../Data/261006-PCG/reports/261006-PCG.structure.formal-confirmation.json)验证8输出连通、6样例实际几何／宿主／解析状态、54个实时对照及参考／Library未变。新实现、验证、渲染与提升入口见 [Scripts](../scripts/README.md#中层结构随机化历史高级接口)。后台流程必须使用 `--factory-startup`，重新核对实际目标与Hash后创建新审核文件，不在正式文件重复初次集成。

当前类型与参数仍受认证边界限制：未加入逐户／仅底层凸窗、现代平顶联排、完整二层町屋、任意多级退台、更多底层户型、室内、倒角／LOD或工程测绘精度。1202／11894项验收仅代表本轮明确规则和探测范围。

## 2026-10-08 框架组成随机化实施（2026-10-10完成）

用户授权的三批已顺序完成：矩形／L平顶公寓与塔楼；低层主屋低翼、转角联排、U公寓；闭合回字、首层通院穿堂、裙房单塔及集群。T形／裙房双塔后置。当时正式入口使用 `PCG_Building_Frames`、`PCG Frames` 修改器，默认 `PCG_Frame_Lab`，另有 `PCG_Frame_Comparison / PCG_Frame_Cluster`。完整验证和实际观察后已提升，当时正式／候选SHA-256为 `d69d82b401f4c4a4fda691d6edcc39d299325103914567c743a56a7901a43215`；此Hash不表示2026-10-11已同步用户编辑后的当前输入字节。

本轮输入恢复为 [261006-PCG_before-frames_60a4a8cd.blend](../../../../Data/261006-PCG/backups/261006-PCG_before-frames_60a4a8cd.blend)。第一批 [stage1-r2](../../../../Data/261006-PCG/reviews/261006-PCG-frames-stage1-r2.blend) 保存后只读[验证](../../../../Data/261006-PCG/reports/261006-PCG.frames-stage1.validation.json)为 **1133/1133通过**，准确报告输入Hash为 `68db71912436278d74dfffd81c3841a98f199f3a0a6ceb7c03f13ced52d862dd`，报告确认文件字节未变。该结果只证明第一批当时保存版本；其后新增13输出、支承与联排语义，不能直接作为最终三批验收。

第二批 `stage2-r5` 当时完整检查 **7758/7758通过**，保存SHA-256为 `6d0c9bf454fdf822abefb12745e5948200b3350407f2856a6ccc9861ee132f80`。随后独立公开成员检查发现固定栏护的实例选择器默认值0仍会使用隐式Index字段；第三批以显式 `FunctionNodeInputInt(0)` 冻结栏护，成员认证仅计公开成员0。r5结果只属于其准确旧版本，不能认证这项后续修正或最终三批部件安装。

新八类型为英伦联排／石屋、京都町屋、日本近郊屋、英伦公寓、现代办公塔、日本公寓、英伦原创环院联排；七框架为矩形、L、主屋低翼、转角联排、U、回字、裙房单塔。类型与风格分开登记，公寓补住宅开口及共有入口，办公塔保留幕墙及办公入口。町屋本轮仍直排；英伦坡顶回字为原创连续连接研究，不声称真实测绘。具体支持关系与参数由[框架实施说明](../references/building-pcg-frame-implementation.md)维护，不将任意族套入全部类型。

新增 `Frame Seed / Frame Variation` 控制主要组成、翼部厚度／镜像／高度，`Structure Seed / Structure Variation` 控制兼容中层，`Seed / Variation` 控制兼容部件及配色。新 `Building Type / Footprint Width / Footprint Depth` 使用独立编号及主体包络语义，旧Profile／Width／Depth在旧组保留。主要翼部归框架，中层不能删翼、填庭院或堵穿堂。本版组成框架不开放退台On，旧中层退台继续存在。无效手动锁输出空几何及原请求诊断。

历史高级入口的Lab曾手动锁族用于展示，跨族随机需 `Frame Mode=0`、`Frame Variation=true`；这只描述参数收敛前的入口。2026-10-11日常主组固定为自动，Lab取消手动框架展示锁，见末尾接口记录。类型只有一个允许族时也不产生跨族变化，新类型尺寸／楼层需采用相应预设。

有限正交占据区间生成一套暴露边界，不拼接完整成品楼栋、不产生共墙开口；只焊主体，附件独立。回字环带顶底不填庭院，首层真实通院而上层桥完整。`Frame Specification` 登记实际cell、层段、地面／下方单元／双侧桥支承及两侧支承ID。新13输出保留旧八，并补框架规格、暴露立面、连接、`Access`、`Access Responsibilities`；职责域在中层变化时固定，实际Access由真实首层门宿主的门下沿、名义尺寸及法线导出，再加入穿堂。

`Facade Segments` 使用实际屋面载体的切分及暴露边界，宿主引用该域真实立面ID；立面与宿主的 `level_segment_id` 来自真实占据层段，不沿用立面编号。七框架／四街向／两镜像的原生声明坐标变换检查已通过，准确范围与报告见[实施证据表](../references/building-pcg-frame-implementation.md#5-最终验收记录)，该中间检查不认证最终三批建筑。

联排每外观住户有门／窗两槽与独立入口，Structure Density只改变开口尺寸而不重分户数。局部Index仅用于初始化已声明槽／层序号，随机身份来自显式常量与语义地址，不使用最终求值Index／位置／前翼累计户数。阳台配套真实门开口，门装配归必需表层，平台栏护归必要结构，表层Seed不变必要几何；Details关闭同步关闭可选HVAC及其宿主。

最终修订边界：联排／环院框架抽样前按实际首层段和逐户节距筛入口容量，转角两街面均须容量大于零。英伦环院凸窗收窄为街面，庭院面平窗，避免邻门净空冲突。所有类型Density改变真实开口尺寸，非联排亦可改变格网，联排住户不重分。`promote_pcg_frames.py` 与 `confirm_pcg_frames.py` 已完成准确字节提升及正式新进程重开。旧状态检查用 `validate_pcg_structure_legacy.py --baseline` 显式选择框架基线，报告写 `frames.legacy-preservation`，不复用旧结构基线。

本轮[精确保留](../../../../Data/261006-PCG/reports/261006-PCG.frames.legacy-preservation.json)确认10场景／865对象／50节点组／713材质功能状态不变，并通过旧21＋102项回归；[旧中层回归](../../../../Data/261006-PCG/reports/261006-PCG.frames.structure-regression.json)1202/1202通过。[框架验证](../../../../Data/261006-PCG/reports/261006-PCG.frames.validation.json)12266/12266通过，覆盖八类型／30条规范框架－屋面候选；报告172条cases含汇总，不称172个实际组合。[部件认证](../../../../Data/261006-PCG/reports/261006-PCG.frames.parts-validation.json)914/914通过、88次真实求值，强制当前公开成员完整源装配／坐标及实际开口；冻结栏护仅成员0，不计隐藏变体或任意参数全积。

20主图类型矩阵每框架取第一屋面，全部屋面由组合总览及数值验证覆盖；4幅通院、院面、低翼阳台与设备近景已修正院内／穿堂透视相机。[主图](../../../../Data/261006-PCG/previews/frames/visual-review.json)及[近景](../../../../Data/261006-PCG/previews/frames/details/visual-review.json)均已实际观察准确候选，记录绑定manifest、逐图SHA及身份。提升前同步确认无编辑器，[提升凭据](../../../../Data/261006-PCG/manifests/261006-PCG.frames.integration.json)绑定33份证据；Library／参考Hash不变，[正式新进程重开](../../../../Data/261006-PCG/reports/261006-PCG.frames.formal-confirmation.json)52/52通过，包含八样例实际求值、13输出、三场景及旧状态。完整准确Hash与认证边界见[实施记录](../references/building-pcg-frame-implementation.md#5-最终验收记录)。

集群有限分配先对真实占据载体归一化及D4采样签名去重，排除材质、Seed、整体缩放和刚体变换计数，并核实际主体签名；共同中层锁隔离框架差异。有限池16种，请求12种，12种唯一、0重复；最终验收核对24个对象地址及逐栋物理签名。候选不足明确报告重复，有限采样不认证任意几何等价。[生命周期](../../../../Data/261006-PCG/catalogs/lifecycle.json)当时采用框架版为当前修订。每次重建先同步用户状态及建立新恢复，不以本轮历史副本覆盖后续改动。

## 2026-10-11 参数收敛：基本参数与三层随机种

用户要求除基本参数外，仅外露表层、中层、底层随机种。日常主组名称保持 `PCG_Building_Frames`，10输入为 `Building Type / Footprint Width / Footprint Depth / Floors / Floor Height / Roof Height / Units / Surface Seed / Structure Seed / Frame Seed`；13输出名称、类型与语义延续完整规则。

`Surface Seed` 映射内部原 `Seed`，控制兼容部件及配色；`Structure Seed` 控制兼容屋面、凸窗、阳台、设备及开口密度；`Frame Seed` 控制合法框架族、翼部厚度／镜像／主次高度。固定种子可复现；底层仍按类型、尺寸、楼层和容量过滤，町屋与英伦环院各只有一个合法族。

内部完整规则命名 `PCG_Building_Frames_Internal`，保留25输入。日常包装固定三种Variation与Details为true，所有Mode与Wing Ratio为0自动，Street Rotation为0；街向通过对象Transform调整。原高级入口为 `Archive_PCG_Building_Frames_Advanced`，供研究与历史认证，日常调参无需操作内部锁定。

Lab八个样例取消旧Frame Mode展示锁，直接由三种子自动生成。Comparison的30对象及Cluster的24对象使用私有10输入包装组，内部继续冻结原对照条件；不能从这些对照物推断自动跨族行为。日常生成应复制Lab样例。旧中层／表层组与用户已有对象、基础参数继续保留。

构建前已保存用户当前编辑，同步输入SHA-256为 `4d9d6ef3fbf47640c6b2c419e8318fb95ab22c7b7c93f5a6b77389faa8fc1603`，独立恢复为 [before-compact](../../../../Data/261006-PCG/backups/261006-PCG_before-compact_4d9d6ef3.blend)。此输入包含用户后续编辑，不能直接用上一轮d69开头的历史候选替换。`compact_pcg_parameters.py` 创建新审核副本，`validate_pcg_compact.py` 对保存后包装接口、迁移、随机流和保护状态作独立检查；旧四份框架报告与24幅观察仅认证原完整规则版本，本轮另记录接口验收。

[构建回执](../../../../Data/261006-PCG/manifests/261006-PCG.compact.build.json)确认62对象迁移（8自动／54冻结），冻结对照共22私有包装组；54对象迁移前后严格几何Hash一致。新[审核候选](../../../../Data/261006-PCG/reviews/261006-PCG-compact-r1.blend)SHA-256为 `e42f2a3831492ceb5a12dc945b867006dd63ee38744c055357a86fea57df840f`。构建证据不替代保存后种子探针与正式重开；最终记录在[本轮实施说明](../references/building-pcg-frame-implementation.md#6-2026-10-11-参数收敛记录)。

[完整候选验收](../../../../Data/261006-PCG/reports/261006-PCG.compact.validation.json)2,043/2,043通过，三独立流各取种子0–7，共24有限样本：表层类型4产生6种几何、中层类型3产生5种、底层类型4产生6种。表层变化时Frame Specification与Facade Segments几何不变，中层变化时Frame Specification几何不变；仅认证这些类型和样本，不声明全Seed与所有连续参数。

[准确候选提升](../../../../Data/261006-PCG/manifests/261006-PCG.compact.integration.json)已完成，正式字节同e42f开头候选，当前目录与生命周期为compact修订。Library／参考Hash未变，恢复与已保存用户输入同4d9开头Hash。[正式新进程确认](../../../../Data/261006-PCG/reports/261006-PCG.compact.formal-confirmation.json)1,907/1,907通过，只读且文件未变；逐字节一致后仅执行接口／参数／原规则与保护状态静态核对，省略候选已完整认证的动态几何与种子探针。

## 2026-10-11 第二批完整类型参考

用户随后反馈功能通过但建筑结构视觉不理想，要求重新从完整现实类型参考推进，允许新建 `261011-PCG-References`。此前流程已记录，未重复创建方法论；按[本批交接](../references/building-pcg-batch2-reference-studies.md)建立六种无随机外观原型。顺序为日式L庭院宅、英伦院落公寓、东亚裙房单塔三个试点，然后英伦双拼、日式折线公寓、英伦近现代板式高楼。

新[参考文件](../../../../Data/261006-PCG/references/261011-PCG-References.blend)含四场景：默认 `PCG_Batch2_Overview` 是明确标记的展示缩放实例，Houses／Apartments／Towers保留米制原型、未缩放根对象。六个研究ID尚未接入旧Building Type或GN规则。各型来源、估算尺寸、街/院/服务立面角色、屋面与宿主保持关系在根对象和[目录](../../../../Data/261006-PCG/catalogs/261011-PCG-References.catalog.json)中记录；来源照片实际观察，不作为模型贴图或第三方几何。

最终候选r4与新正式参考准确字节同 `e09fcf4f9b407e61c08017fd36b4264a90889ad1a67151b6c3a0c393599979bf`，53网格／211,522三角面，[保存后验收](../../../../Data/261006-PCG/reports/261011-PCG-References.validation.json)524/524通过，含30条全模型空间射线。38张正背材质／灰模、三个试点俯视及四总览已[实际观察](../../../../Data/261006-PCG/previews/references-batch2/visual-review.json)。独立视觉审查补齐日式公寓平台侧护栏；首轮石拱反向面也已修复。固定模型通过不认证新随机种、连续参数或内部交通。

[交付凭据](../../../../Data/261006-PCG/manifests/261011-PCG-References.delivery.json)记录独立恢复和证据，[新进程正式确认](../../../../Data/261006-PCG/reports/261011-PCG-References.formal-confirmation.json)只读核对新路径、准确字节、恢复、四场景、六类和53网格。原PCG／第一批References／Library全程磁盘Hash不变；创建初期GUI有未保存编辑，本流程未保存或重载该GUI。下一阶段按独立类型配方完成适配原型、部件提炼与逐层随机，不能把新组织重新当作旧类型的任意框架变换。

## 2026-10-11 第二批专属实时PCG交付

用户确认固定原型结构并要求拉开分布、直接制作第二批节点。本批沿用第一批“固定参考＋实时研究”的文件组织，直接更新[第二批References](../../../../Data/261006-PCG/references/261011-PCG-References.blend)。新主组 `PCG_Building_Batch2` 有六个独立配方，ID 0日式L庭院宅、1英伦院落公寓、2东亚裙房单塔、3英伦双拼、4日式折线公寓、5英伦近现代板楼；没有将这些组成放回旧通用框架池。旧PCG、第一批References和Library保持原Hash。

外部沿用七基本＋三个随机种，10输入/8输出。全部重复、尺寸重算、条件和随机在原生GN求值，无Python运行时handler。实际外围开口单元形成凹入门窗；主体连续闭合并保留院洞/穿堂，附件可独立闭合，不填室内墙/楼板。表层种子保持Body Shell、Essential Structure和完整Hosts契约；中层保持各型解析框架字段，底层协调高低翼/院宽/塔身退台/凸窗比例/核心等类型关系。

文件当前10场景、30个实时对象。默认 `PCG_Batch2_Generation` 为两列三行、64米列/54米行中心间距；固定Overview为64米列/52米行中心间距，原型网格/材质/父子记录不变。Generation和Seed Comparison使用归一化展示缩放；使用者应复制 `PCG_Batch2_Live_Houses / Live_Apartments / Live_Towers` 中的米制样例，修改 `PCG Batch2` 修改器。18个组合展示均取三种子1/7/19。L宅默认中层19复现接受的深檐单坡表达，其余默认种子7。

[保存后完整验收](../../../../Data/261006-PCG/reports/261011-PCG-nodes.validation.json)570/570通过，覆盖六默认/多输出几何、每种子层1/19/37、可复现、尺寸/层数响应、18组合及有限空间/支承探针。[45幅正背材质/灰模、参考对照、种子行和疏排总览](../../../../Data/261006-PCG/previews/batch2-pcg/visual-review.json)全部实际观察；细灰模窗格对比、种子行单体大小有限，部分屋顶课程/立缝相对固定参考简化，类型特征保留。有限检查不认证任意种子/尺寸、全碰撞或工程交通。

[交付凭据](../../../../Data/261006-PCG/manifests/261011-PCG.nodes.delivery.json)绑定正式及候选r3准确SHA `b438b4202a58262add0bc06e461ccce79d7291ea2752e8d712ee7b9a7bb1359a`、独立恢复、冻结七脚本、570报告及45幅观察证据。独立正式重开464/464静态确认通过，核对全部30对象保存参数、接口/场景/六配方、固定原型和保护资产；同字节候选的动态570项不重复。节点加入前e09fcf4f参考状态保留独立恢复和r4，旧固定阶段524项/38图/8项确认仍为该阶段历史证据。

技术修正：Random Value的ID显式链接常量整数，避免隐式元素场；封口Triangles保留院洞并恢复实际屋顶高度。立面单元外圈只有四角，避免不同开口尺寸形成T接缝。日式公寓L形屋顶采用单轮廓棱柱，消除共面布尔产生的约9.5e-7退化面和错误材质索引；雨棚与支持移出回转梯通行空间。材质认证核对所有被多边形使用的槽位，未使用None槽不作为可见缺陷。

凭据文字编码修正后，[最新独立正式确认](../../../../Data/261006-PCG/reports/261011-PCG.nodes.formal-confirmation-r2.json)仍为464/464通过；初次正式确认保留为文字修正前的记录，模型字节未变。实施脚本和准确使用边界见[交接说明](../references/building-pcg-batch2-reference-studies.md)。本轮60个过期中间文件的递归与逐文件清理均在执行前被工具自动策略拒绝，返回 `blocked by policy`，未给更具体原因；全部保留，见[清理受阻回执](../../../../Data/261006-PCG/manifests/261011-PCG.nodes.transients-cleanup.json)。

## 2026-10-11 取消框架随机并恢复两层

用户观察到框架随机视觉效果不佳，要求取消框架随机；第二批中层效果不明显，先回退原PCG观察原表层/中层。原PCG此前未接入第二批文件，因此恢复真正加入框架之前的60a4完整中层基线，不把e42f三层compact再次误认为两层。当前[原PCG](../../../../Data/261006-PCG/261006-PCG.blend)与新审核候选完全同字节29028bfa开头。

`PCG_Building_TwoLayers`引用原样保留的`PCG_Building_Structures`，仅7基本+Surface/Structure两种子；使用Width/Depth表示历史主域，檐/翼可越界。六个默认样例的全部8输出及Hosts/State记录与历史版本精确等价；原54手动结构×表层矩阵输入和变换保留。文件中无Frame Seed和PCG_Building_Frames，第二批实验文件保留作对照，后续不增加独立框架随机流。

[验收785/785](../../../../Data/261006-PCG/reports/261006-PCG.two-layers.validation-r2.json)覆盖两层各0/1/7/19/41/73/99、恢复复现、域尺寸响应、主体闭合/朝向/材质及表层不变量。初轮34个失败源于误把表层配色引起的带材质指纹变化当几何变化；改用纯几何和精确非材质指纹并保留原拓扑标准后通过，候选未因此修改。[24幅实际观察](../../../../Data/261006-PCG/previews/two-layers/visual-review.json)通过，中层从实际状态选择代表：凸窗/山墙/檐/翼/屋面/退台/机房，不假定1/7/19必有差异。前斜视角町屋后翼较含蓄，深檐灰模细节对比偏弱。

[独立恢复](../../../../Data/261006-PCG/backups/261006-PCG_before-two-layers_e42f2a38.blend)保留回退前状态；[正式提升](../../../../Data/261006-PCG/manifests/261006-PCG.two-layers.delivery.json)绑定准确候选与证据，[新进程正式重开116/116](../../../../Data/261006-PCG/reports/261006-PCG.two-layers.formal-confirmation.json)确认目标、接口、六样例参数、54原比较及保护字节。开始GUI是未保存的第一批References，已通过全进程/MCP补充核实目标隔离；正式提升前编辑器已关闭，再次标准预检通过，无GUI保存/重载操作。Library和两份References磁盘Hash保持。

## 2026-10-11 第二批固定框架与明显中层方案交付

用户确认第一批恢复版中层明显、第二批较弱，授权先改第二批[References正式文件](../../../../Data/261006-PCG/references/261011-PCG-References.blend)。六类继续作为独立完整类型：日式L庭院宅、英伦院落公寓、东亚裙房单塔、英伦双拼、日式L廊公寓、英伦现代板塔，每类有0/1/2三套完整兼容中层；一次中层抽样统一选择屋面／窗门／阳台／饰件／支承／Hosts。固定类型比例随基本尺寸协调改变，移除独立Frame Seed与整楼随机镜像，街向由对象Transform决定。各态具体内容、修复与边界见[本轮方法和交接](../references/building-pcg-batch2-middle-v2.md)，不以几何指纹不同代替灰模可辨性判断。

主组仍为 `PCG_Building_Batch2`，七基本＋Surface/Structure两种子，共9输入8输出。表层保持Body Shell、Essential Structure和Hosts几何；中层的真实屋面、门窗域和设备承托同步改变，全部原生GN求值、不填室内。默认 `PCG_Batch2_Generation` 两列三行保留，米制样例仍在三个Live场景。旧种子比较改名为 `PCG_Batch2_Structure_Comparison`，固定表层7、按真实解析状态覆盖三态；新增 `PCG_Batch2_Surface_Comparison`，固定中层7。每类跨两行共享展示比例和局部基准，文件共11场景、48实时对象；固定原型不改。

修改前保存独立[恢复副本](../../../../Data/261006-PCG/backups/261011-PCG_before-middle-v2_b438b420.blend)。正式与[准确候选r3](../../../../Data/261006-PCG/reviews/261011-PCG-middle-v2-r3.blend)逐字节同SHA-256 `0ebbc175c6694f9f5abceedc8f000133767cec07827e9b88eb89a185e27c9329`；[动态验收](../../../../Data/261006-PCG/reports/261011-PCG.middle-v2.validation-r3.json) **1,214/1,214通过**，覆盖18中层状态、表层隔离、有限种子、尺寸／楼层响应、最小宽深、主体单连通闭合、部件闭合正体积与宿主／空间／支承探针。[24幅材质／灰模对照](../../../../Data/261006-PCG/previews/batch2-middle-v2-r3/visual-review.json)全部实际观察，两类高楼的顶部退台／塔冠与三种阳台组织可清楚区分。

[正式交付凭据](../../../../Data/261006-PCG/manifests/261011-PCG.middle-v2.delivery.json)绑定恢复、准确候选、报告、源码快照与24图；[正式独立新进程确认](../../../../Data/261006-PCG/reports/261011-PCG.middle-v2.formal-confirmation.json) **138/138通过**，只读核对正式字节、9输入8输出、48对象真实保存参数、两个比较场景及保护状态。`Library.blend`、原PCG和第一批References哈希未变，第二批固定原型网格／材质／父子签名不变。新[活动目录](../../../../Data/261006-PCG/catalogs/261011-PCG.middle-v2.catalog.json)认证本轮两层规则；旧三层570项／45图／464项仅认证旧b438保存阶段，r2保留为修复前诊断。

本轮发现双拼低凸窗各自闭合仍可能保留多个主体组件，最终补充主体单连通检查并修复隐蔽接触域；保存参数记录采用真实RNA float32值，未放宽精确比较或拓扑要求。视觉以保存代表尺寸的前方俯视为主，背侧细部和任意种子／尺寸全积不属视觉穷尽认证；不声明全附件碰撞或工程交通符合性。

