# 第三批 PCG 实验：首层与基座系统

2026-10-18，第三批References已包含六固定原型，确定性首层、Structure-only及双种子各18个样例；首层与表层兼容v2已完成独立验收及正式重开。六族已按固定尺寸接入主文件，当前共18配方；屋顶／上部结构随机及任意尺寸仍待后续。方法沿用[先原型、后部位、再PCG](../building-pcg-reference-studies.md#提炼依据与后续扩展规则)，实施从[研发入口](../../workflows/building-pcg-development.md)进入。

## 目标与边界

本批的“底层”指建筑的首层／基座。研究同一完整类型如何形成不同的落地方式：首层分材、入口高差、店面与住宅入口、退进柱廊、通高门厅及贯通通道。在系统里仍属于 Structure Seed 管理的结构状态；完整体量和翼体关系由配方确定，外部继续使用基本参数、Surface Seed、Structure Seed。

六个样本按英伦／东亚 × 民房／公寓／高楼选择。低层有合适参考，无需缩减为四项。现代高楼的所在地表示研究上下文，构造语法另行登记，不能将国际通行的门厅／幕墙归为某地区专属风格。

本轮关注外观和可见空间。柱、承托梁／顶板、核心筒外壳、门厅的可见边界与贯通通道属于必要构造；室内房间、家具、办公室和不可见内部楼板不生成。几何支承检查只证明建模关系，不是工程结构计算。

## 六张参考研究卡

下表“资料确认”是现实依据，“实验提炼”是拟定设计，两者分别记录。完整原型先保留参考的识别关系，随后制作适配模型；未获测绘尺寸的柱距、层高和退进深度均标记为建模估算。

| 研究编号／类别 | 样本与资料确认 | 实验提炼及保持关系 | 排除范围 |
|---|---|---|---|
| B3-BR-H／英伦民房 | **伦敦 Gower Street 1–7，约1780**。首层仿石分缝灰泥，上部杂色砖；具有凹入入口、上亮窗、地下室前区和栏杆。[Historic England](https://historicengland.org.uk/listing/the-list/list-entry/1322171) | 首层分材线、墙脚、入口凹进、门前台阶与可见采光前区；保留窄开间、上部窗轴和连续檐线。首层实体进退及入口高差应能形成几何变化。 | 不照搬街角盲窗、门牌和地下室内部；前区只在有足够地块深度时采用，不能成为悬空沟槽。 |
| B3-EA-H／东亚民房 | **京都杉本家住宅的临街店住单元，主屋1870**。表屋造，具有木格栅、出格窗、大户及低二层土墙虫笼窗。[保存会](https://www.sugimotoke.or.jp/about/introduction/)、[京都市](https://kyoto-irodoru.city.kyoto.lg.jp/shimogyo/sugimotoke.html) | 首层木框／腰墙／入口段与上部土墙分层，研究平齐铺面、出格段和局部退进入口；保留通檐、木柱节奏和低二层比例。仅换格栅间距属于表层变化。 | 大型豪商宅只取临街特征；不把约30×52米敷地、仓库和复杂庭院整体缩成普通小屋，不套用现代混凝土架空首层。 |
| B3-BR-A／英伦公寓 | **伦敦 Abbot’s Court，1901–02**。上部红砖／陶土公寓，首层花岗岩壁柱、橱窗和玻璃门，另有独立住宅入口。[Historic England](https://historicengland.org.uk/listing/the-list/list-entry/1224421) | 提炼固定柱段、店面填充、住宅门厅和首层顶边；在柱间研究平齐店面、退进橱窗及强调住宅入口的成套方案，住宅入口始终保留。 | 原建筑随街线弯曲，固定参考与直线适配模型分开；适配只取规则重复段，不依赖角塔、复杂山墙和店内空间。 |
| B3-EA-A／东亚公寓 | **香港上海街620–626号战前骑楼的规则中间单元**。所属保育群包含楼上居住、首层商业及沿街廊道的传统店住类型。[香港政府](https://www.gohk.gov.hk/en/spots/spot_detail.php?spot=618+Shanghai+Street)、[市建局规划资料](https://www.ura.org.hk/f/project/310/6408/S_K3_URA3_2_e.pdf) | 提炼前廊柱列、退进店面、住宅入口、首层顶板和招牌带；研究店面退进、入口占跨及局部实墙组合，保持沿街廊道连续。 | 不把14幢建筑群当作统一原型；排除战后楼及活化新增体量。骑楼是本族必要关系，封堵整条前廊不作为随机态。 |
| B3-BR-T／英伦高楼 | **伦敦 Adelaide House，1924–25，Burnet与Tait**。钢框架、Portland石与灰花岗岩，竖向立面及厚檐口；官方记为11层，其中2层低于伦敦桥入口。[Historic England](https://historicengland.org.uk/listing/the-list/list-entry/1064621)。辅助取用[伦敦Norwest／Imperial Chemical House，1928](https://historicengland.org.uk/listing/the-list/list-entry/1222795)的花岗岩首层、规则窗轴与高入口，以及[曼彻斯特Arkwright House，1929](https://historicengland.org.uk/listing/the-list/list-entry/1246660)的石材分缝与重复开口。 | 原创适配为平地、12层的连续矩形办公大厦，固定上部窗轴、六柱、顶板和落地核心筒；首层研究封闭石基座、退进玻璃大厅与深柱廊。三态是本项目设计推演，不宣称现实原楼具有三套首层。 | 不沿用原New Zealand House的塔楼＋四层裙房，也不复刻Adelaide桥面高差／不规则后部、Norwest复杂转角与顶部巨柱式或Arkwright梯形平面。尺寸均为估算，不将辅助参考拼成地址级复原。 |
| B3-EA-T／东亚高楼 | **东京日比谷 Fort Tower，2021、地上27层**。石垣意象的厚重基座，低层外观含多种饰面的PCa预制混凝土板；首层有两层高的东西贯通 Galleria 与入口。[清水建设设计说明](https://www.shimz.co.jp/shimzdesign/works/2021hibiyaforttower.html)、[施工说明](https://www.shimz.co.jp/works/jp_off_202106_forttower.html)、[运营方入口](https://hibiya-fort-tower.com/access/) | 提炼石感饰面墙／柱段、内凹玻璃入口与通高通道；规则塔身保持，研究入口退进和通道两侧围护的不同组合。 | 不把石垣意象解释为全楼天然石材，也不是全首层架空案例；贯通通道在参考态必须真实存在。另行试验封闭门厅时标记为适配变体，不宣称是原楼实况。不复制11层空中门厅、地下交通或特殊街区组织。 |

以上来源支持构造识别，不代表已取得第三方模型、完整施工图或实测网格。本批可按图文创建原创风格化模型；外部模型若后续采用，再单独确认授权、外部依赖及网格质量。

## 状态与随机的设计

每类先固定一个参考态，再形成至少两套确有构造差异的适配方案。目标为每类2–3套合法首层状态；若差异仅有颜色、分缝或格栅密度，不计作新的结构态，也不为凑数量扩大成不兼容的框架。

| 构造族 | 可共同变化的内容 | 必须绑定的内容 |
|---|---|---|
| 实体基座／高差入口 | 墙脚与首层围护进退、台阶／平台、外露前区 | 门槛与平台标高、台阶终点、前区侧壁／底边／防护，及其占地容量 |
| 沿街商住首层 | 店面填充、住宅门厅、受控退进深度 | 固定柱网、独立住宅入口、通行带、首层顶边与上部窗轴 |
| 退进柱廊／大厅 | 围护闭合程度、门厅退进、允许的通高范围 | 核心筒、必要柱梁、承托顶板、入口与通道净空 |

首层与屋顶／阳台等原中层采用明确的兼容记录。Resolve 先确定完整合法组合，再交给 Layout；不分别随机后依靠删件修补。没有依赖关系的状态使用带语义盐的独立内部抽样，避免新增首层内容重排屋顶候选；存在依赖时只从合法组合中选取。原12配方的随机规则与结果保持原身份。

对第三批同一配方，先固定首层分界标高和上部起始标高。不同首层态在这段预算内改变开敞、退进和承托关系；双层高门厅预留固定的两个低层带，避免随机切换时抬高整座塔楼。层数是否含首层／裙房、最小可用层数、前区是否可低于地坪，均由配方明确解析；容量不足时记录合法回退。

Surface Seed 在已存在的兼容宿主上改变门窗、格栅、招牌段和协调配色，不改变基座模式、柱位、通道及主体几何。首层分材的角色归属由构造方案决定；调色不会把一个实体墙段变成玻璃通道。

## 接入现有八阶段流

沿用现有[阶段职责与八输出](module-contracts-v1.md)，新增语义先在实验配方中声明，定型后再版本化登记；不直接改写冻结的历史契约。

| 阶段 | 本批需要补充的责任 |
|---|---|
| Resolve | 首层状态、构造族、容量限制、有效首层高度与回退原因；公共接口继续保持两种种子 |
| Layout | 首层围护域、柱／核心筒支承域、店面／入口宿主和保留通行空域；上部与首层共享连接标高 |
| Boundary | 按实际围护生成闭合外壳，封闭凹进处的侧／顶／底边；架空处和通道保持真实空域 |
| Essential | 必需柱梁、外露顶板、核心筒外壳、台阶和防护；不受装饰开关影响 |
| Hosts／Surface | 使用最终存在的柱间、墙段和入口宿主；不在已开敞的通道位置残留普通窗或墙饰 |
| Material | 显式区分上部墙、基座墙、柱、门厅玻璃及顶边等角色，保持连续分材线 |
| Assembly | 保持八输出归属并装配成品；封口、随机和接口修复在对应前置阶段完成 |

首层贯通不是删除普通盒体一排墙面：外壳需要沿真实空域重建。主体及附件按各自闭合／接触契约处理，保留柱梁的合法接触；不对整楼使用全局焊接，也不强迫整座建筑所有附件合为一个组件。

第三批先形成独立完整配方，定型后再决定哪些构造模块可共享、哪些是新增本族户型。稳定生产ID和现有类型编号保持；本表B3编号仅为研究身份，不预先占用生产ID。新增内容通过当前注册表／构建链扩展，不再增加另一个旧式单体生成入口。

## 实施顺序与交付

| 顺序 | 工作与交付 | 本步结束条件 |
|---:|---|---|
| 1 | 六张研究卡与资料边界，即本文 | 六类均有可提炼的首层关系；官方事实与设计推导分开 |
| 2 | 在新文件 `Data/261006-PCG/references/261017-PCG-References.blend` 建六个固定原型，按民房→公寓→高楼、每类英伦／东亚推进 | 材质分层、首层空间和上部连接可辨；原型必要几何及保存后独立重开通过 |
| 3 | 首先用英伦公寓验证“固定柱网＋店面／住宅入口”，再用英伦高楼验证“柱廊＋门厅”，随后完成其余四类 | 每类先完成确定性适配，拆出有明确宿主／连接／占地条件的部件；再枚举合法首层状态 |
| 4 | 接入Structure Seed，再接Surface Seed与原有屋顶／表面结构 | 首层状态几何差异明确；构造组合兼容，种子复现与表层隔离成立 |
| 5 | 形成第三批独立PCG研究文件，再按接受范围纳入正式分类 | 新配方及受影响共享消费者通过；候选、恢复、正式提升与独立确认各有准确身份 |

新参考文件已分为总览、民房、公寓、高楼与首层近景场景。分类场景采用米制，间距由实际包围盒和留白计算；总览仅对高楼作明确标注的展示缩放，原型网格保持米制。第2步及第3步的英伦公寓／经典大厦试点已验收。

## 固定原型交付

正式文件为[261017-PCG-References.blend](../../../../../Data/261006-PCG/references/261017-PCG-References.blend)。经典大厦阶段采用下述v3候选，保留其他五个固定原型及既有英伦公寓试点；本轮在该接受来源上追加四类GN试点，不替换六个固定原型或两组英伦试点。本批模型是依据资料创建的原创特征适配，例如Abbot’s Court只取规则街段，杉本家只取临街构造，均不宣称地址级测绘复原。

经典大厦阶段的[提升记录](../../../../../Data/261006-PCG/reports/batch3-tower/publication-v1.json)保留当时恢复；[正式重开](../../../../../Data/261006-PCG/reports/batch3-tower/formal-confirmation-v1.json)核对六参考、两组三态绑定、保留依赖及一项完整输出求值。当时SHA `f8cd5642eae16fdc60342a695890ec1dcf33c47c6fa627364c0b73cd62958b17`属于经典大厦v3候选与该次提升，不能作为追加四类之后的正式文件身份；[该阶段证据](../../../../../Data/261006-PCG/reports/batch3-tower/evidence-v1.json)保持原字节查询。

| 场景 | 使用 |
|---|---|
| B3_Overview | 六原型总览，较高塔楼作注明比例的展示缩放 |
| B3_Houses / B3_Apartments / B3_Towers | 各类英伦／东亚的米制配对 |
| B3_Base_BR / B3_Base_EA | 高楼首层近景；英伦更新为经典石材大厦，东亚从贯通街廊端口观察 |
| B3_BR_A_Pilot / B3_BR_A_Base_0/1/2 | 已有英伦公寓三态整楼与首层视图 |
| B3_BR_T_Pilot / B3_BR_T_Base_0/1/2 / B3_BR_T_Base_Comparison | 大厦三态整楼、独立首层及并排首层视图 |

根对象和网格以研究ID及 `ref_part / geometry_role` 标记；部位按本族契约拆分。新经典大厦使用body、essential、roof、windows、ornament、site六类，门扇／基座饰面随宿主归入windows；其柱脚／柱身／柱头声明连续支承链。旧五参考保持原部位划分。collection保存参考来源、估算范围、空间探针和支承声明，文件内README提供完整目录；这些研究标签还不是生产GN宿主契约。

New Zealand House已退出活动参考集，其塔楼＋四层裙房形象只作为不可变的[v4历史候选](../../../../../Data/261006-PCG/candidates/batch3/References-All-v4.blend)保留。旧固定原型证据对应六原型、48个语义网格、34,746顶点、25,840面及SHA `8eccd76b4a2319b94e216460351098ada608da123c687f8895dec9de824427cc`；这些是v4历史身份，不代表本轮更新后的正式文件。

历史[几何验证](../../../../../Data/261006-PCG/reports/batch3/all-validation-v4.json)、[正式重开](../../../../../Data/261006-PCG/reports/batch3/formal-confirmation-v2.json)、[视觉记录](../../../../../Data/261006-PCG/reports/batch3/visual-review-v2.json)及[原型总凭据](../../../../../Data/261006-PCG/reports/batch3/prototype-evidence-v1.json)继续按原字节查询。它们不替代新英伦大厦的独立验收。支承和空域探针始终只证明声明的有限建模关系，不代表无碰撞或工程承载认证；独立附件不作全局焊接。

当前工具通过 `current.py study / study-validate / study-preview` 使用新增研究模块；验证／预览不导入生成器。英伦公寓已提炼店面、住宅门厅和柱间宿主，下面记录其确定性试点。本次不把固定原型的检查结果算作随机规则验收。

## 首个确定性试点：英伦商住公寓

在六个固定原型之后，已完成[英伦公寓首层试点候选](../../../../../Data/261006-PCG/candidates/batch3-pilot/Apartment-Deterministic-v2.blend)，现已随经典大厦一起纳入第三批References；已有12套生产配方保持。

| Base Mode（研究参数） | 店面宿主Y | 住宅入口宿主Y | 研究关系 |
|---:|---:|---:|---|
| 0：street-shop | -4.50 | -3.30 | 店面贴近沿街柱线，住宅门厅独立退进 |
| 1：arcade | -3.30 | -3.30 | 店面与住宅入口退进，前方形成连续柱廊 |
| 2：deep-porch | -3.70 | -2.10 | 店面保持适度退进，中央住宅门厅进一步加深 |

目前仅认证18×10米这一研究类型，上部从3.8米开始并保持原有窗轴／屋面。Base Mode只用于确定性实验，不是新增生产公开参数；尚未接入Structure／Surface Seed，也未宣称认证尺寸范围。

`PCG_B3_BR_Apartment_Study`顶层为八个原生阶段组及输入／输出。Resolve选择合法状态；Layout生成4个占据盒域和5个稳定开口点；Boundary只对4个壳体区域执行Union以去除内部共面并保留退进；Essential／Surface在真实宿主上安装28组明确资产（含场地）；Material按FACE角色与显式材质插槽分配；Assembly保持原8输出。它不选取三座预制整楼。

[保存后独立读取](../../../../../Data/261006-PCG/reports/batch3-pilot/validation-v2.json)覆盖3模式和-1／3两个限幅请求：四路独立实体输出的闭合／材质、Body单组件、5个宿主与State、6柱落地及承托、实际入口／通道探针全部通过。裁剪Z≥3.8001米后，带朝向／材质及重数的坐标面指纹跨三模式相同；3.8米的外露承托／天花带随首层围护变化，不计入固定上部。

场景 `B3_BR_A_Pilot`提供三态整楼对照，`B3_BR_A_Base_0/1/2`分别观察首层。对应[四张预览](../../../../../Data/261006-PCG/reports/batch3-pilot/preview-v2.json)已实际观察。部件提取按原始构件语义与位置范围路由，不从最终顶点Index推断开口；这些研究地址仍不是完整生产宿主契约。

本试点[总凭据](../../../../../Data/261006-PCG/reports/batch3-pilot/evidence-v1.json)绑定准确候选、恢复、来源、读取及观察结果。该试点在英伦高楼候选中保留，其他五个固定参考也继续保留；本轮不重写其已接受结果。

## 第二个确定性试点：英伦经典石材大厦

接受候选为[Classic-Tower-v3.blend](../../../../../Data/261006-PCG/candidates/batch3-tower/Classic-Tower-v3.blend)，由已接受的英伦公寓试点另写生成，[构建记录](../../../../../Data/261006-PCG/reports/batch3-tower/build-v3.json)绑定来源、候选、恢复与实际实现。它替换 `B3-BR-T` 参考及相关展示，不变更前两批12套生产配方。

| Base Mode（研究参数） | 首层围护前沿Y | 宿主Y | 研究关系 |
|---:|---:|---:|---|
| 0：closed-stone-base | -8.60 | -8.68 | 深色石材首层、窄高窗与中央办公入口 |
| 1：recessed-glass-lobby | -6.00 | -6.08 | 玻璃大厅退进，前沿固定石柱显露 |
| 2：deep-stone-colonnade | -2.40 | -2.48 | 围护进一步后退，形成较深的前廊／大厅前区 |

三态共享24×18米主体、5.4米首层预算、41.7米主体顶与43.2米最高点；上部为11个重复层。六根前柱固定于X=`-11/-6.6/-2.2/2.2/6.6/11`、Y=`-8.25`，核心筒外壳落地，外露顶板位于Z=`5.0–5.4`。五个前立面宿主在X=`-8.8/-4.4/0/4.4/8.8`，中央入口恒为 `slot=2`；每个宿主Y始终比最终围护前沿向外0.08米。

`PCG_B3_BR_Tower_Study`使用八个原生阶段。Boundary根据同一上部盒和可变首层后部盒重建Union外壳；固定支承和局部宿主资产分别装配，共20组明确资产（含场地），没有三座整楼预制体切换。上部窗轴、壁柱、厚檐口及设备保持，上部固定不等于首层边界不变。仅公开研究参数 `Base Mode`，尚未接入Structure／Surface Seed，也未认证其他尺寸。

场景为 `B3_BR_T_Pilot` 三态整楼，`B3_BR_T_Base_0/1/2` 独立首层，以及 `B3_BR_T_Base_Comparison` 并排首层。[三张最终图](../../../../../Data/261006-PCG/reports/batch3-tower/preview-v3.json)已实际观察，见[视觉记录](../../../../../Data/261006-PCG/reports/batch3-tower/visual-review-v1.json)。

[独立读取](../../../../../Data/261006-PCG/reports/batch3-tower/validation-v5.json)覆盖三态、两个限幅请求、四路实体、五宿主及State、入口／横向通行和六根分段柱实际支承；Z≥5.4001米的带方向／材质面指纹跨三态相同。七个内存正负控制覆盖缺宿主／状态、断柱、无效分段声明和上部顶点变化。其余五个原型及公寓递归节点／资产／材质／绑定以独立静态指纹确认保持，不重跑公寓历史矩阵。因新增参考契约影响共用固定原型读取器，另以[六参考检查](../../../../../Data/261006-PCG/reports/batch3/classic-reference-validation-v1.json)确认旧五类仍通过。该证据不替代下面四类的本轮验收。

## 其余四类确定性适配

本轮以经典大厦v3准确候选为不可变来源，保留六个固定参考、英伦公寓及英伦经典大厦的节点、资产和展示绑定；新增东亚公寓→东亚高楼→英伦民房→东亚民房四类首层试点。固定参考是特征依据，新增GN是可变构造的适配模型，两者并存。各三态是项目设计推演，不宣称现实原楼存在这些切换方案。

| 类别／节点组 | Base Mode 0 | Base Mode 1 | Base Mode 2 | 固定关系与宿主 |
|---|---|---|---|---|
| EA-A／`PCG_B3_EA_Apartment_Study` | 浅退进店面；店面／住宅围护Y=-2.80 | 深连续骑楼；两者Y=-1.85 | 店面Y=-1.85，独立住宅门厅Y=-0.35 | 上部界3.6米，前沿四柱及连续通行带保持；9个占据盒域、6宿主。slot 0/2/4为店面，1/3/5为住宅入口，三个住宅入口始终存在。 |
| EA-T／`PCG_B3_EA_Tower_Study` | 石材沿街基座，南翼前缘Y=-12.05 | 退进玻璃大厅，南翼前缘Y=-9.80 | 深柱廊，南翼前缘Y=-7.40 | 上部界9米；北翼固定，南北两真实实体翼体保留东西通道。5宿主中央slot 2为入口，各宿主在围护前缘向外0.08米。原十柱、北核心筒、顶板及端门框保持，另提炼南沿六柱；端部净高8.1米、内部板底8.6米。 |
| BR-H／`PCG_B3_BR_House_Study` | 浅门洞0.38米，门宿主Y=-4.32 | 退进入口0.82米，Y=-3.88 | 深入口门廊1.32米，Y=-3.38 | 上部界3.75米，三联排的3个入口宿主稳定；28个盒描述保留同键，门洞处3盒关闭，实际25盒。门槛0.66米，三级台阶、变化长度的入口桥板和开放下沉前区共同装配。 |
| EA-H／`PCG_B3_EA_House_Study` | 平齐格栅，入口退进0.20米 | 真实出格体积，入口退进0.68米 | 深退进入口1.35米，恢复平格栅 | 上部界2.65米，低二层及通檐保持；14个稳定盒描述按状态启用，出格属于Body Union。4宿主中slot 0为入口、1为可出格段、2/3为平格栅；门槛及平台固定衔接0.18米。 |

数值契约分别来自[arcade_apartment.py](../../scripts/pcg/studies/ground_floor/arcade_apartment.py)、[galleria_tower.py](../../scripts/pcg/studies/ground_floor/galleria_tower.py)、[terrace_house.py](../../scripts/pcg/studies/ground_floor/terrace_house.py)、[kyoto_house.py](../../scripts/pcg/studies/ground_floor/kyoto_house.py)的 `CONFIG / plan(mode) / build_assets()`。盒key及宿主slot在同族三态保持，位置、尺寸与启用状态由Layout解析；局部Host资产随最终锚点安装，不从最终顶点Index推断部位。

四类共用[ground_families.py](../../scripts/pcg/gn/ground_families.py)编译器：Resolve → Layout → Boundary／Essential／Hosts → Surface → Material → Assembly。Layout传递占据盒描述及开口宿主；Boundary在0.1毫米网格上规范占据边界坐标，消除独立盒变换的浮点共面误差，再对启用的首层盒与固定上部Body资产执行Union，保留真实空域；必要支承与装饰分别装配，不对整楼附件全局焊接。Material按FACE材料角色分配，Assembly继续提供原八输出。这里共享的是阶段协议和编译机制，四个构造族的合法状态、支承和占地关系各自声明。

场景前缀为 `B3_EA_A / B3_EA_T / B3_BR_H / B3_EA_H`，每类有 `_Pilot` 三态整楼、`_Base_0/1/2` 独立首层和 `_Base_Comparison` 并排首层。这些确定性Study修改器只公开 `Base Mode`；后续Structure Seed另建组接入，见下一节。通用尺寸和生产注册尚未认证。

接受候选为[Four-Families-v2.blend](../../../../../Data/261006-PCG/candidates/batch3-families/Four-Families-v2.blend)，[构建记录](../../../../../Data/261006-PCG/reports/batch3-families/build-v2.json)绑定109组部件及实现；[独立读取](../../../../../Data/261006-PCG/reports/batch3-families/validation-v2.json)覆盖12状态、8个限幅请求、149条实际几何射线、60组柱／梁支承及4项内存负控制。四族Body均为闭合单组件，三态Body实质几何互异，上部带朝向／材质的面指纹保持；既有六固定参考及两组英伦试点的递归定义、资产、材质与展示绑定保持。此次没有重跑旧矩阵。

[四类对照](../../../../../Data/261006-PCG/reports/batch3-families/preview-v1.json)及[高楼近景](../../../../../Data/261006-PCG/reports/batch3-families/tower-closeup-v1.json)共五图已实际观察，见[视觉记录](../../../../../Data/261006-PCG/reports/batch3-families/visual-review-v1.json)。[准确字节提升](../../../../../Data/261006-PCG/reports/batch3-families/publication-v1.json)保留替换前独立恢复；[正式重开](../../../../../Data/261006-PCG/reports/batch3-families/formal-confirmation-v1.json)核对六参考、18个试点绑定并各求值一例新族。SHA `48407e5edc6dd2944d331b3d6f37ee332c8a00baf064d29de0082fb8a781d0f0`及默认 `B3_EA_A_Pilot`是确定性阶段的历史交付身份；其不可变候选继续作为Structure Seed阶段来源，不代表后续正式文件。[该阶段证据入口](../../../../../Data/261006-PCG/reports/batch3-families/evidence-v1.json)保持原字节。打包链已先以EA-A完成[单样本保存重开](../../../../../Data/261006-PCG/reports/batch3-families/sample-reopen-v1.json)，再扩展四类；该样本仅为打包关卡，其临时资产由最终全批接受结果取代。

## Structure Seed适配（2026-10-18）

[ground_seed.py](../../scripts/pcg/gn/ground_seed.py)从六个接受的 `PCG_B3_{BR|EA}_{House|Apartment|Tower}_Study`各复制master与Resolve，形成对应 `_Seeded`；其余七阶段直接共享原Study，原八输出、六固定参考及18个 `Base Mode`样例继续保留。Seeded修改器唯一输入为完整有符号32位 `Structure Seed`；没有无效Surface Seed占位。

Resolve用一个原生整数随机节点抽取完整合法首层态，再执行原有参数计算及限幅。稳定族盐为BR-H=11211、EA-H=22313、BR-A=33427、EA-A=44531、BR-T=55633、EA-T=66739，固定首层通道31001；随机ID为族盐＋通道，Seed来自公开输入。兼容v1明确为固定 `upper_variant=0`与 `base_mode=0/1/2`三组合，合法掩码7，部件不各自抽签。State保留原模式及有效标记，追加 `b3_structure_seed / b3_structure_channel / b3_compatibility_version / b3_upper_variant / b3_base_legal_mask`。本步不认证随机屋顶／表层、通用尺寸或生产注册。

候选默认 `B3_Seeded_Overview`，18实例按民房／公寓／高楼三行、每行英伦／东亚各三个种子排列；展示缩放有标注。六个 `B3_BR_H / B3_EA_H / B3_BR_A / B3_EA_A / B3_BR_T / B3_EA_T`前缀的 `_Seeded`场景提供米制三态对照，定义保存在 `B3_Seeded_Definitions`。`current.py seed-pilot / seed-validate`分别构建和独立读取，`--scope BR-H|EA-H|BR-A|EA-A|BR-T|EA-T|all`限定范围；来源保持Four-Families-v2准确字节。

接受候选为[Structure-Seeds-v1.blend](../../../../../Data/261006-PCG/candidates/batch3-seeds/Structure-Seeds-v1.blend)，[构建凭据](../../../../../Data/261006-PCG/reports/batch3-seeds/build-v1.json)绑定准确来源与恢复。[独立读取](../../../../../Data/261006-PCG/reports/batch3-seeds/validation-v1.json)检查114组种子状态（每族0–15及三个32位边界值）、36次复现、18代表种子×8输出精确等价及五项状态／契约正负控制。原确定性定义、18样例、资产、材质、旧场景成员保持；源接受链和相同Blender构建身份完整，因此复用18个有限态的空间质量与视觉凭据，不重跑旧几何／图集。

[种子总览](../../../../../Data/261006-PCG/reports/batch3-seeds/gallery-preview-v1.json)已实际观察，见[展示记录](../../../../../Data/261006-PCG/reports/batch3-seeds/gallery-review-v1.json)。[准确字节提升](../../../../../Data/261006-PCG/reports/batch3-seeds/publication-v1.json)保留替换前独立恢复；[正式重开](../../../../../Data/261006-PCG/reports/batch3-seeds/formal-confirmation-v1.json)核对默认总览的18实例／六族、原定义保持、18个新Seed绑定，并各求值一例。正式SHA为 `d5689886025e952050c93bdd628e2c668e990839fd6424cb4ac78b43012535e0`；[阶段证据入口](../../../../../Data/261006-PCG/reports/batch3-seeds/evidence-v1.json)维护当前身份与清理范围。

修改种子时，从 `B3_Seeded_Definitions` 的大纲选择相应 `.PCG` 对象，在 `Seeded complete first-storey state` 修改器中改 `Structure Seed`；总览与米制场景通过该对象的集合实例同步显示。展示标签记录保存时的代表种子／模式；实际状态以 `Resolved State` 为准。原 `_Pilot`／`_Base` 场景继续用于确定性对照。

## Surface Seed与底层适配（2026-10-18）

接受候选为[Surface-Seeds-v2.blend](../../../../../Data/261006-PCG/candidates/batch3-surfaces/Surface-Seeds-v2.blend)，由Structure-Seeds-v1准确字节另写；当前第三批References与候选SHA同为 `83a4079f51dbf1ad7bb39fc70d902b26ffad41fdf320c49115e6697f920a7dc0`。六个 `*_Detailed`组仅公开32位 `Structure Seed / Surface Seed`，原参考、18确定性及18个Structure-only样例保持，前两批生产文件与Library原字节保持。上一节的正式SHA属于Structure-only历史交付。

`ground_surface.py`复制master、Resolve、Surface，Layout／Boundary／Essential／Hosts／Material／Assembly继续共享原Seeded组。首层通道31001不变，表层使用相同稳定族盐＋独立通道41001，显式常量随机ID，抽取原始0／补充套件1／补充套件2。兼容v2为上部0、三基座与三表层的九种合法组合；State在原结构属性基础上增加 `b3_surface_seed / b3_surface_channel / b3_surface_variant / b3_surface_legal_mask`，版本更新为2。没有额外部件各自抽签或整楼预制切换。

| 构造族 | 表层变化 |
|---|---|
| BR-H | 窄门扇竖饰及上亮窗横档／宽门扇横饰及细分上亮窗 |
| EA-H | 原木格栅叠加疏横档／低腰板与上段细横档；入口木扇随之协调 |
| BR-A／EA-A | 橱窗竖梃／横档，住宅入口门扇及上亮窗协调分格；独立住宅入口保持 |
| BR-T／EA-T | 石基座、玻璃大厅按已解析Base Mode匹配完整窗幅的竖向／横向分格；入口分格保留门扇与必要框架 |

`surface_assets.py`只声明局部薄盒，按原 `b3_slot`及宿主坐标安装。资产契约v2的高楼 `by_mode`处理石／玻璃窗幅差异，该尺寸匹配来自完整基座态，不是新随机变量。原有玻璃、门扇、屋顶及必要填充全部保留，原始表层0直接旁路新增装配。补充部件沿原有材料角色进入共享Material；主体、支承、Hosts与原结构状态不随Surface Seed改变。

当前默认 `B3_Surface_Overview`显示六族18个整楼实例，展示缩放有标注。六族前缀加 `_Surface`为米制首层近景，分别显示相同基座1与三个表层；在 `B3_Surface_Definitions` 的大纲中选择 `.PCG`，修改 `Compatible structure and surface seeds` 修改器的两个种子，整楼及近景实例同步。标签记录保存时的代表值，实际解析以Resolved State为准。旧 `_Seeded`／`_Pilot`／`_Base`场景继续用于前阶段对照。

[独立读取](../../../../../Data/261006-PCG/reports/batch3-surfaces/validation-v2.json)覆盖六族54组合、324输出检查、36次State／Surface复现和36个32位边界隔离检查。表层0的八输出与原Seeded一致（State明确增加表层字段及版本），其它表层保持Body／Essential／Hosts及旧Surface面、材料和FACE字段；168组新宿主组件检查闭合朝外、真实锚点平移、独立局部包络与546条原Surface接触射线。每个新增闭合盒一条声明接触射线，证明有限采样贴合，不声称完整接触面积或工程承载。六项内存正常／缺字段／非法态／错掩码／错宿主／未知schema控制通过。旧定义、依赖和接受来源链以准确身份复用，不重跑历史拓扑与图集。

新序列化先通过[高楼单样本独立重开](../../../../../Data/261006-PCG/reports/batch3-surfaces/modefit-sample-reopen-v2.json)再展开六族。[六族近景](../../../../../Data/261006-PCG/reports/batch3-surfaces/preview-v2.json)的[观察记录](../../../../../Data/261006-PCG/reports/batch3-surfaces/visual-review-v2.json)覆盖基座1的全部表层：四类最终图实际观察，两民房复用已观察且解码RGB像素完全相同的图片。v1的窄幅玻璃饰条虽通过数值检查，视觉显得截断，因此在接受前改为完整窗幅适配；被替代的临时产物已清理，不作为交付基线。

[准确字节提升](../../../../../Data/261006-PCG/reports/batch3-surfaces/publication-v2.json)保留替换前正式文件的独立恢复；[正式重开](../../../../../Data/261006-PCG/reports/batch3-surfaces/formal-confirmation-v2.json)核对默认18实例／六族、保留定义、18个双种子绑定，并各求值一例新增Surface和完整输出。[阶段证据](../../../../../Data/261006-PCG/reports/batch3-surfaces/evidence-v2.json)维护当前身份、验收范围和清理记录。本阶段不认证屋顶或上部轮廓随机、任意尺寸或生产分类注册。

## 接入18配方主文件（2026-10-18）

接受候选为[PCG-Release-18-v1.blend](../../../../../Data/261006-PCG/candidates/batch3-integration/PCG-Release-18-v1.blend)，已准确提升到主文件 `261006-PCG.blend`，SHA `02aa7efb2576216c9f9521e3ee856e7c2b05ee02d5241aba2470751280af3acd`。[registry v4](../../scripts/pcg/registry/recipes.v4.json)逐条保持旧12项，追加第三批六族稳定ID12–17；主节点仍为 `PCG_Building_Modular_v2`，外部11输入、8输出及原枚举／范围／默认值保持，只更新尺寸与分类帮助文本。所有配方直接调用其原生八阶段，不增加批次引擎或整楼预制选择。

| 稳定ID | 构造族 | 类型／风格内Typology（从0开始） |
|---:|---|---:|
| 12／13 | 英伦高差入口排房／京都木格栅店住 | 民房各3 |
| 14／15 | 英伦商住首层公寓／香港骑楼公寓 | 公寓各1 |
| 16／17 | 英伦经典石材大厦／东亚贯通街廊高楼 | 高楼各2 |

第三批接入的是已接受的固定尺寸类型，实际只连接两个种子；不拉伸整楼，不将六项尺寸输入伪装成已支持的参数。样例带 `[Fixed size]`，界面帮助说明限制，State追加 `pcg_catalog_fixed_dimensions=1 / parameter_mask=192`及六项请求／实际名义参数；原生State、Hosts及种子语义保持。固定名义参数仅作样例元数据，实际首层预算、非均匀楼层标高和顶高以原配方数据为准，不由 `Floors × Floor Height`推算。旧12套不增加这些诊断字段，其尺寸行为保持。

`integrate_release.py`从两份不可变原生载体读取：旧12套来自 `PCG-Release-Final-v1.blend`（SHA `374cb…`），第三批来自Surface-Seeds-v2（SHA `83a407…`）。`catalog_v4.py`复用已有分类构图，只追加新路由和固定尺寸诊断。原24个样例名称、参数及位置保持，另加12个展示对象；四场景为总览18、民房8、公寓4、高楼6，共36例。资产按原生ID引用闭包随文件保存并在每个view layer隐藏；不把研究场景和逐阶段样例带入主文件。Library与三份References均未改写。

打包先通过[单户型独立重开](../../../../../Data/261006-PCG/reports/batch3-integration/sample-reopen-v3.json)，再构建全批。[独立QA](../../../../../Data/261006-PCG/reports/batch3-integration/validation-v1.json)确认两来源的原生树、对象、网格属性、变换及实际材质／纹理依赖保持；18默认路由×8输出与准确来源一致，54新增组合的State／Surface与受绑定的接受结果一致，六项固定尺寸诊断和12个分类边界通过。候选请求按参数及输出去重为264次求值；没有重跑旧152用例或首层历史几何／视觉矩阵。追加户型会有意改变旧高端越界Typology的回退目标，因此按当前注册表验证，不能机械重放旧上界预期。

[最终布局预览](../../../../../Data/261006-PCG/reports/batch3-integration/preview-v1.json)只渲染并[观察一张总览](../../../../../Data/261006-PCG/reports/batch3-integration/visual-review-v1.json)；建筑细节复用已验证相同的原生依赖及源验收。可复用 `integration-promote`验证构建／QA／观察凭据及当前主文件输入身份，先保留[提升前独立恢复](../../../../../Data/261006-PCG/backups/batch3-integration/Before-Integration-v1.blend)，再准确字节替换主文件；[提升记录](../../../../../Data/261006-PCG/reports/batch3-integration/publication-v1.json)保持来源绑定。`integration-validate --mode confirm --accepted-qa`的[正式独立确认](../../../../../Data/261006-PCG/reports/batch3-integration/formal-confirmation-v1.json)核对默认场景、36个保存绑定和9代表路由的Geometry／State，不再重复54组合。完整身份、清理及有限验收范围见[本次证据](../../../../../Data/261006-PCG/reports/batch3-integration/evidence-v1.json)。

## 必要验收范围

按 [pcg-change-validation](../../../../skills/pcg-change-validation/SKILL.md) 和 [pcg-geometry-review](../../../../skills/pcg-geometry-review/SKILL.md) 选择范围。纯研究文档只查引用与入口；原型已经执行本步几何、语义、保存后重开与必要视觉检查，下列随机及参数要求留待相应实施阶段。

- 固定原型：完整外观、有效材质和必要几何；真实入口／通道开敞，柱与顶板／地坪接触，台阶及栏杆匹配，保存后独立重开。
- 确定性状态：逐类强制覆盖全部已声明首层态及其最小容量；首层变化时核对分界以上的上部几何与标高，表层变化时核对Body／Essential／Hosts几何和已解析结构态。
- 兼容关系：覆盖每条实际允许的依赖组合及拒绝／回退情况。优先按真实依赖选有限用例；仅做成对抽样时明确未覆盖的高阶组合，不把它写成全笛卡尔积保证。
- 空域与接触：AABB只作候选筛选；柱梁接触、前区边界、门厅／骑楼／贯通通道用对应几何或BVH采样复核。柱网对齐仅为模型承托关系，不声称证明真实承载能力。
- 视觉：固定原型先以民房／公寓／高楼三张成对总览、两座高楼首层近景作为初始视图；低层细节或异常需要时再补近景。随机阶段优先检查结构数据，最终只看能覆盖新状态的代表对照，不重做历史全景图集。
- 回归：日常覆盖新配方及被改共享模块的活动消费者；正式分类集成才检查全部活动类型路由及交付范围。已接受且未变化的旧几何／视觉证据按身份复用。

资料、模型目录与验收结果按需逐步补充。本方案保持一份正文，通过研发入口链接；不为规划另建重复的历史清单、日志或一次性检查脚本。
