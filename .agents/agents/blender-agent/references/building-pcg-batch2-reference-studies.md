# 第二批建筑结构参考 — 261011

最新状态（2026-10-11）：第二批已更新为固定完整框架、`Surface Seed / Structure Seed` 两层随机，六类各三套可辨中层方案。`PCG_Building_Batch2` 为9输入/8输出；中层和表层分别在两个隔离场景对照。规则、完整验收、24图实际观察及独立正式确认见[固定框架与明显中层方案](building-pcg-batch2-middle-v2.md)，当前目录为[两层活动目录](../../../../Data/261006-PCG/catalogs/261011-PCG.middle-v2.catalog.json)。原PCG的[两层恢复版](building-pcg-two-layer-restoration.md)另行保留。下文三层节点、`nodes.*`目录、570项和45图证据均为历史阶段，不认证当前两层规则。

日期：2026-10-11。用户反馈参数收敛后的生成器功能成立，但视觉结构逊于第一批参考；要求按顺序增加独立建筑结构，并新建第二批实验文件。此前已记录的[完整类型与提炼流程](building-pcg-reference-studies.md#提炼依据与后续扩展规则)和[新主体另立结构配方原则](building-pcg-standardization.md#seed-的应用边界)继续适用，本文件只记录第二批的类型、资产和适配边界。

## 实验入口与顺序

入口：[261011-PCG-References.blend](../../../../Data/261006-PCG/references/261011-PCG-References.blend)。文件现包含六种固定完整原型及其独立实时PCG配方。固定原型依据多例真实特征组合，不是单个地址的测绘复刻；没有下载第三方模型几何，没有房间、家具或内部楼板。

| 顺序 | 类型 ID | 完整类型与关键关系 | 资料 |
|---|---|---|---|
| 1 / 试点 | `EA_JP_L_COURT_HOUSE` | 日式现代 L 庭院宅；高主翼＋低庭园翼、单坡薄檐、朝院大木窗、L 缘侧、克制街面与玄关 | [民房研究](reference-batch2-houses-research.md) |
| 2 / 试点 | `BR_COURTYARD_APARTMENT` | 英伦红砖院落公寓；四翼真院洞、首层拱形穿堂、街面窗楣/带饰、简洁院面、连续坡顶与烟囱 | [公寓研究](reference-batch2-apartments-research.md) |
| 3 / 试点 | `EA_PODIUM_SINGLE_TOWER` | 东亚现代裙房单塔；完整两层基座、单塔后退、塔/裙两种开间、深水平檐、服务脊与克制设备屏 | [高楼研究](reference-batch2-towers-research.md) |
| 4 | `BR_SEMI_DETACHED` | 英伦双拼；双层凸窗对应双前山墙、内侧镜像入口、主屋面与山墙联合、端部烟囱、克制侧后面 | [民房研究](reference-batch2-houses-research.md) |
| 5 | `EA_JP_DOGLEG_APARTMENT` | 日式折线板式公寓；连续 L 主体、南/东居住阳台、内侧公共走廊、入口门/平台同标高、外部折返梯 | [公寓研究](reference-batch2-apartments-research.md) |
| 6 | `BR_MODERNIST_SLAB_TOWER` | 英伦近现代板楼；薄板体量、全高附着核心、成对居住开间与交替浅阳台、三层后廊节奏、平顶设备 | [高楼研究](reference-batch2-towers-research.md) |

东亚本批具体采用日本住宅/公寓和日本现代办公语法；现代高楼的地域标签是来源上下文，不代表国别独占的造型。旧生成器的 `Building Type` 编号未扩展；本批独立 `PCG_Building_Batch2` 按上表顺序使用0–5，编号仅在本批主组内有效。表中屋面、凸窗和阳台描述对应固定参考原型；当前两层实时配方的三态替换范围见[中层方案表](building-pcg-batch2-middle-v2.md#方法和接口)。

## 场景和数据

- `PCG_Batch2_Overview`：固定原型六类展示实例。实例按 31 m 最大平面/17 m 最大高度拟合，只用于识别与构图，不能比较真实尺寸；行列中心间距现为52/64米。文件当前默认打开实时 `PCG_Batch2_Generation`。
- `PCG_Batch2_Houses`：两种民房的米制原型。
- `PCG_Batch2_Apartments`：两种公寓的米制原型。
- `PCG_Batch2_Towers`：两种高楼的米制原型。

米制原型根对象的 scale 均为 1；每类由一个连续闭合主体和语义附件组成。门窗通过外边界的封闭凹槽替换墙面，庭院和穿堂保留真实空域；没有完整成品盒体叠加形成隐藏共墙。原型根包含来源、估算尺寸、保持关系、适配约束和空间探针，文件内的 `README_261011_第二批建筑参考.txt` 提供中文导航。

固定阶段[目录](../../../../Data/261006-PCG/catalogs/261011-PCG-References.catalog.json)记录六种固定配方。该阶段材质/灰模[总览](../../../../Data/261006-PCG/previews/references-batch2/PCG_Batch2_Overview_material.png)与[灰模总览](../../../../Data/261006-PCG/previews/references-batch2/PCG_Batch2_Overview_gray.png)均在独立读取进程渲染；各类型正背面、三个试点俯视和三个米制场景总览合计38幅PNG，准确来源见[视图清单](../../../../Data/261006-PCG/previews/references-batch2/views_all.json)。上一阶段三层节点版及疏排展示见[历史节点目录](../../../../Data/261006-PCG/catalogs/261011-PCG.nodes.catalog.json)和[历史45图清单](../../../../Data/261006-PCG/previews/batch2-pcg/views.json)；当前两层结果从顶部最新说明进入。

## 本批验证和边界

保存后[独立几何验收](../../../../Data/261006-PCG/reports/261011-PCG-References.validation.json)524/524通过，覆盖六类、53个语义网格、211,522三角面、单主体连通、各附件组件闭合/外向正体积、无退化/索引重复面、材质有效和来源记录；30条全模型 BVH 射线检查院洞、穿堂、走廊、入口、塔身退台和支承。命名射线是有限空间检查，不替代任意碰撞、真实交通或施工认证。

首轮独立检查纠正了院落石拱的反向面序；视觉复查补齐日式公寓中间休息平台两侧护栏，保持两个梯口开放。附件允许独立封闭部件在安装处接触，不执行整栋全局焊接。固定原型的几何检查不能作为后续随机种/尺寸系统的认证。

38幅图按轮廓、主次体量、屋面交接、街/院/服务立面角色和类型特征实际观察，见[视觉记录](../../../../Data/261006-PCG/previews/references-batch2/visual-review.json)。灰模大尺度关系可辨；细窗梃、设备格栅在整楼灰模中对比有限。用户随后确认“结构无误”，提出展示分布过挤，并授权直接制作第二批PCG节点。固定类型结构已接受；这一反馈不代表随机尺寸/种子已经验收。

## 原始适配边界（历史规划）

仍按1→2→3试点，再4→5→6的顺序。各类先完成统一精细度的适配原型与宿主/连接规则，再提炼可重复部件；同一类只开放该类型语法内的底层比例、中层结构组合、表层部件随机。

- L 庭院宅：高低翼比例、院空域和缘侧整体协调；不能分别给每翼随机层数或填成回字。
- 院落公寓：院宽、翼深、穿堂宽高、四翼屋面图共同求解；街面与院面分别分派开口，烟囱绑定有依据的分区。
- 裙房单塔：塔身投影必须有裙房完整支承，设备与通道使用真实有效屋顶区域；多塔属于另一配方。
- 双拼：两个住户共用统一外壳和联合屋面。适配时需按屋谷裁剪瓦课程/帽线，不能把现有固定屋面附件独立缩放。
- 折线公寓：公共走廊转角、楼梯平台、护栏缺口、各户入口及生活阳台共同定义；走廊面与阳台面不可混用宿主。
- 板式高楼：全高核心与薄板组织保持，三层后廊节奏须定义余层处理。外观廊带不等于已经模拟内部跃层交通。

本轮独立新建文件，未把这六类塞回旧类型的通用框架随机；既有PCG、第一批References和Library磁盘字节均保持不变，用户打开的旧PCG未保存状态未被保存或重载。

## 第二批三层实时节点实施（历史）

本节记录两层改造前的10输入三层版本，包含独立框架种子和旧同时变化的种子展示。其接口、默认状态、正式SHA和验收数字仅描述该阶段；当前同名主组已采用顶部链接的9输入两层方案。

用户接受固定类型后，第二批节点直接加入本参考文件，沿用第一批的“固定原型＋实时类型研究”组织。主组为 `PCG_Building_Batch2`，六个类型ID按上表顺序映射为0–5；不扩展旧主组编号，不再从通用拓扑池挑选整楼结构。

外部只保留 `Building Type / Footprint Width / Footprint Depth / Floors / Floor Height / Roof Height / Units` 和 `Surface Seed / Structure Seed / Frame Seed`。类型变更不自动替换参数，应复制相应的米制样例。尺寸、层数按各类型的可用范围约束；`Units`为开间节奏提示，双拼固定两个住户。裙房类型的 `Floors`包含两层裙房，板楼首层约1.267倍标准层高。

实时场景为 `PCG_Batch2_Live_Houses / Live_Apartments / Live_Towers`；`PCG_Batch2_Generation`和`PCG_Batch2_Seed_Comparison`使用明确标注的展示缩放。固定参考Overview的行列中心间距扩大为52/64米；实时对照扩大为54/64米。隐藏的`PCG_Batch2_Recipe_Assets`仅保存开放立面单元、屋面边界与附件模板。

Python只在构建时写入节点。随后开间/楼层重复、尺寸重算、条件分支和随机种全部在GN中求值，无Python handler。立面单元以真实凹入玻璃/门替代墙面，外圈仅四角以兼容不同开口比例；实际外围边界经焊接、平面封口形成主体，不铺内部墙面/楼板。曲线封口使用Triangles以保留院洞，并显式恢复平面高度；Random Value的ID必须链接常量整数，不能依赖未连接ID的隐式元素场。

表层种子保持`Body Shell / Essential Structure / Hosts`几何不变；中层种子选择本类型兼容的檐、屋面、阳台、屏和结构节奏；底层种子协调翼深、院宽、塔身后退、凸窗比例或服务核心。每类保持已接受的高低翼、穿堂、共同屋面、走廊/楼梯或完整裙房支承关系。

构建写入全新reviews候选，保存后[验收570/570](../../../../Data/261006-PCG/reports/261011-PCG-nodes.validation.json)通过：六类默认、多输出闭合/外向/材质、表层/中层/底层各1/19/37有限种子、恢复可复现、尺寸/层数响应、18个1/7/19组合展示及院空域/穿堂/走廊/屋顶支承探针。表层保持完整宿主契约和关键结构，中层保持各类解析框架字段；不认证任意连续尺寸、所有随机种或施工交通。

正背材质/灰模、六种固定原型对照、六种三种子行与三个疏排总览，共[45张PNG已实际观察](../../../../Data/261006-PCG/previews/batch2-pcg/visual-review.json)。日式公寓屋顶改为完整L形边界封闭，消除布尔共面微小退化面和材质索引问题；回转梯雨棚/支柱避开通行空间。灰模细窗格对比与种子行模型大小有限，部分屋顶瓦课程/立缝相对固定参考简化，主要类型特征保持。

[历史正式提升凭据](../../../../Data/261006-PCG/manifests/261011-PCG.nodes.delivery.json)绑定该阶段准确候选r3与全部证据。当时正式SHA为 `b438b4202a58262add0bc06e461ccce79d7291ea2752e8d712ee7b9a7bb1359a`，与已验证候选精确同字节；[该阶段独立新进程正式确认464/464](../../../../Data/261006-PCG/reports/261011-PCG.nodes.formal-confirmation-r2.json)通过，确认10场景、30实时对象的全部保存参数、10输入/8输出、六子组、原型网格/材质/父子记录和保护资产。初次正式确认保留为凭据文字修正前的记录；文字修正后已重新核对相同模型字节和新证据哈希。固定原型展示位移不纳入网格保持签名；同字节动态570项不重复运行。独立恢复保留节点加入前e09fcf4f状态；原PCG、第一批References与Library字节未变。

使用时复制 `PCG_Batch2_Live_Houses / PCG_Batch2_Live_Apartments / PCG_Batch2_Live_Towers` 的对应样例，修改 `PCG Batch2` 修改器。Generation的两列三行和Seed Comparison的六行三列使用归一化展示缩放，不能用展示对象比较真实尺寸。主组八输出为 `Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`；主体保持连续外壳，附件允许独立闭合部件，整体不填室内。

## 实现与恢复

[构建](../scripts/build_batch2_references.py)只接受全新 factory 后台目标，拒绝已存在文件；三组模型模块为 `reference_batch2_houses.py / reference_batch2_apartments.py / reference_batch2_towers.py`。它们只创建数据，不保存文件。

[审计](../scripts/validate_batch2_references.py)独立打开保存结果，不修复、不保存；[渲染](../scripts/render_batch2_references.py)只在后台内存中改材质/相机，生成PNG/JSON。固定阶段的准确SHA和恢复见[历史交付凭据](../../../../Data/261006-PCG/manifests/261011-PCG-References.delivery.json)。该阶段[新进程正式确认](../../../../Data/261006-PCG/reports/261011-PCG-References.formal-confirmation.json)8/8通过，核对当时新路径、准确候选/恢复字节、四场景、六类、53网格及旧资产保护；同字节候选已完整检查的524项没有重复运行。这些记录对应节点加入前的e09fcf4f版本。

历史三层实时节点由[旧集成脚本](../scripts/integrate_pcg_batch2.py)调用 `pcg_batch2_core / houses / apartments / towers` 创建候选；[旧节点验收](../scripts/validate_pcg_batch2.py)与[旧节点渲染](../scripts/render_pcg_batch2.py)只读保存文件。[旧提升脚本](../scripts/promote_pcg_batch2.py)认证570项报告及45幅实际观察记录对应的历史字节；[旧正式确认](../scripts/confirm_pcg_batch2.py)仅确认该阶段。当前固定框架两层使用[新实施链](building-pcg-batch2-middle-v2.md#接缝修复与状态保护)，不能用旧固定提升助手覆盖本轮结果。
