# 建筑 PCG 使用说明：框架、中层结构与旧表层版

正式入口：[Data/261006-PCG/261006-PCG.blend](../../../../Data/261006-PCG/261006-PCG.blend)。2026-10-11 已完成参数收敛版，使用同名 `PCG_Building_Frames`，默认 `PCG_Frame_Lab`；候选完整接口验收2,043项与准确同字节正式新进程静态确认1,907项通过。原完整25输入规则、`PCG_Building_Structures / PCG_Building_Variants` 及其场景保留，各版本入口与种子职责见下文。

## 当前参数收敛版

从 `PCG_Frame_Lab` 复制相应 `PCGF_*` 样例，调整 `PCG Frames` 修改器。日常主组只有10输入，Lab八个样例直接按种子自动生成；切换类型时采用相应尺寸与楼层预设。街向通过对象Transform调整。

| 外部输入 | 用途 |
|---|---|
| `Building Type` | 八类型ID 0–7 |
| `Footprint Width`、`Footprint Depth` | 主体包络宽深，单位米 |
| `Floors`、`Floor Height` | 最高主体层数与共同层高 |
| `Roof Height` | 坡屋面起伏高度，平顶分支不使用 |
| `Units` | 英伦联排／环院的外观住户节奏目标 |
| `Surface Seed` | 表层兼容部件与配色，映射内部原Seed |
| `Structure Seed` | 中层兼容屋面、凸窗、阳台、设备及开口密度 |
| `Frame Seed` | 底层合法框架族、翼部厚度／镜像／主次高度 |

七基本参数加三种子，共10输入；13输出延续完整规则契约。外层固定三种Variation与Details为true，所有Mode与Wing Ratio为0自动，Street Rotation为0。固定种子可复现结果，合法范围仍由类型、尺寸、层数和容量决定；町屋与英伦环院各只有一个允许框架族。

`PCG_Building_Frames_Internal` 保留25输入完整规则，原高级入口归档为 `Archive_PCG_Building_Frames_Advanced`。`PCG_Frame_Comparison` 的30对象与 `PCG_Frame_Cluster` 的24对象采用私有10输入包装组，内部冻结锁保留原对照条件；日常自动生成从Lab复制。

[完整候选验收](../../../../Data/261006-PCG/reports/261006-PCG.compact.validation.json) **2,043/2,043通过**，覆盖包装、62对象迁移、54冻结对象几何Hash保持及24个有限种子样本。正式逐字节等同已验候选后，[独立新进程静态确认](../../../../Data/261006-PCG/reports/261006-PCG.compact.formal-confirmation.json) **1,907/1,907通过**，核对接口、参数、原规则与保护数据，省略候选已通过的动态几何／种子测试；报告只读且文件未变。当前目录见[compact.catalog](../../../../Data/261006-PCG/catalogs/261006-PCG.compact.catalog.json)，准确Hash、恢复、提升及有限探针范围见[本轮实施记录](building-pcg-frame-implementation.md#6-2026-10-11-参数收敛记录)。

## 历史框架高级接口（25输入）

以下描述2026-10-10完整规则版本及其历史Lab。三批框架扩展当时已完成，单体、30条规范框架－屋面矩阵及12＋12集群分别使用 `PCG_Frame_Lab / PCG_Frame_Comparison / PCG_Frame_Cluster`。当时主组现归档为 `Archive_PCG_Building_Frames_Advanced`；详细类型支持与历史报告见[框架实施说明](building-pcg-frame-implementation.md#5-最终验收记录)。框架12,266项、公开成员914项、旧中层1,202项与旧21＋102回归全部通过；这些只认证当时完整规则版本。

新入口使用 `Building Type` 八类型 ID，`Footprint Width / Footprint Depth` 表示主体外包络，`Floors` 为最高主体层数；旧 `Profile / Width / Depth` 在旧组保留含义。矩形、L、主屋低翼、转角联排、U、回字、裙房单塔按类型及容量过滤；町屋本轮维持直排，T形／裙房双塔及新组合上部退台后续开放。英伦坡顶回字为原创连接研究，不是现实测绘。

`Frame Seed / Frame Variation` 选择组成与主次高度，`Structure Seed / Structure Variation` 选择兼容中层，`Seed / Variation` 选择部件与配色。分别冻结且保留手动锁定；不支持的锁定输出空几何并记诊断。联排每外观住户有独立门／窗两槽，中层密度改变窗洞大小而不重分住户。开启阳台保留真实门和必要平台／栏护；关闭 `Details` 时可选屋顶设备及其宿主同步关闭。

历史候选中的 `PCG_Frame_Lab` 样例曾手动锁族用于展示；高级入口需 `Frame Mode=0`、`Frame Variation=true` 才按框架种子自动抽样，锁族时只改变未锁定组成参数。这不适用于当前10输入Lab，它已直接自动生成。町屋和英伦环院联排各只有一个允许族，尺寸与楼层仍参与候选过滤。

框架抽样前检验联排真实首层段的逐户门容量，转角两条街面都须可安装；环院凸窗只用于街面，院面保留平窗。全部类型的三档密度改变真实开口尺寸，非联排还可改变兼容格网，联排户数和身份保持稳定。验收使用本轮框架保留基线，原10场景／865对象／50节点组／713材质功能状态精确保留；专用提升／正式重开助手核对了准确字节及生命周期。

新主组保留旧八输出并补五域，共13输出。`Frame Specification` 登记实际占据单元、层段及支承，桥记录两侧支承单元；`Facade Segments / Junctions` 表示暴露立面与唯一接缝责任。`Access Responsibilities` 是固定框架义务；`Access` 使用实际门宿主门下沿、名义尺寸及法线，并包含真实穿堂，可随合法中层改变。回字上部闭合、首层通院、中庭保持空域；只焊主体，不生成室内。

暴露立面来自实际屋面载体，宿主引用真实立面段；`Facade Segments / Hosts` 的 `level_segment_id` 对应占据层段，不能按立面编号解释。固定框架声明和实际门／立面域分别保留，因此比较中层种子时应检查框架责任，而不是要求实际 `Access` 完全相同。

集群对照锁各框架共同支持的平顶、无退台、常规密度及关闭可选结构，分别观察灰模和材质；按真实占据载体的归一化D4采样签名去重，不以材质、Seed数、整体缩放或刚体变换充当差异。有限分配候选不足时报告重复数量，不无限重抽；采样签名不是任意几何的严格等价认证。

本轮已完成公开兼容成员在真实宿主上的逐一强制安装，并实际观察20幅主图及穿堂、院面、低翼阳台与屋顶设备4幅补充视图。20幅主图的类型矩阵每框架取第一种兼容屋面；其余屋面由组合总览与数值验证覆盖，不能将主图称为全部屋面的独立近图。冻结栏护以显式整数0安装，只认证当前公开成员0；任意尺寸、全参数笛卡尔积及工程交通不在认证范围。准确证据由[框架实施说明](building-pcg-frame-implementation.md#5-最终验收记录)集中登记。

## 历史中层高级接口

1. 切换 `PCG_Structure_Lab`，复制目标类型 `PCGS_*` 样例，调整 `PCG Structures` 修改器。Profile切换不会自动替换尺寸；预设见[结构目录](../../../../Data/261006-PCG/catalogs/261006-PCG.structure.catalog.json)。
2. `Structure Seed / Structure Variation` 控制合法中层结构；`Seed / Variation` 控制表层部件与配色。新节点组默认 `Structure Variation=false`，Lab样例显式开启true；两个随机开关可独立冻结，手动锁定继续生效。
3. `Roof Mode=0自动/1切妻/2寄栋/3平顶`；`Bay Mode=0自动/1无/2折角`；`Balcony Mode=0自动/1关/2开`。`Wing Mode=0继承旧Wing/1自动/2关/3开`，默认0只在石屋、町屋、独栋读取旧Wing。
4. 石屋用 `Gables Mode=0自动/1无/2一座/3两座`；町屋用 `Eaves Mode=0自动/1浅/2标准/3深`；高层用 `Setback Mode`、`Mechanical Mode` 的0自动/1关/2开，以及 `Density Mode=0自动/1疏/2标准/3密`。传统联排、石屋和町屋不支持平顶；阳台开启要求独栋且至少二层。
5. `PCG_Structure_Comparison` 提供54个实时对象：18种结构状态×Seed1/7/19，同一类型使用同一展示比例。固定中层时表层Seed保持主体、必要结构和宿主不变；高层格网密度与设备安装域已经归中层。
6. `Details=false` 保留必要屋顶、封口、平台／支承及选中阳台的栏护。无效锁定使建筑几何为空，`Resolved State` 点域记录 `pcg_valid / pcg_error`、实际选项及原输入，锁定不会被静默改写。

六类型共50种合法语法组合：联排2、石屋6、町屋6、独栋12、混凝土楼12、幕墙高层12。全部输出为 `Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`。尺寸夹限沿用下文类型范围，并增加退台／阳台等容量条件；宿主名义尺寸与真实部件bounds分别验证。

保存后[结构1202／1202项](../../../../Data/261006-PCG/reports/261006-PCG.structure.validation.json)、[宿主11894／11894项](../../../../Data/261006-PCG/reports/261006-PCG.structure.hosts-validation.json)通过；后者包括4494个宿主×部件安装对及1404条开口射线。旧[表层605项回归](../../../../Data/261006-PCG/reports/261006-PCG.structure.variation-regression.json)和[基础21＋扩展102及数据保护](../../../../Data/261006-PCG/reports/261006-PCG.structure.legacy-preservation.json)通过；旧8场景、658对象、43节点组、576材质功能状态精确保留。新构造包含入口、屋面联合、阳台通行门和阁楼框净距修正，不承诺新旧基准逐顶点相同。

14幅结构材质／灰模预览均已[实际观察](../../../../Data/261006-PCG/previews/structure/visual-review.json)，见[结构矩阵](../../../../Data/261006-PCG/previews/structure/structure_matrix_material.png)与[灰模矩阵](../../../../Data/261006-PCG/previews/structure/structure_matrix_gray.png)；[提升凭据](../../../../Data/261006-PCG/manifests/261006-PCG.structure.integration.json)记录报告字节与正式文件对应及独立恢复副本。完整结构、参数、限制、实现及证据见[中层结构实施记录](building-pcg-structure-randomization-plan.md)。高层本轮沿用通用立面范围，尚未新增专门首层入口配方；测量单位是风格化估计，不是工程认证。

## 历史表层高级接口

以下章节专述 `PCG_Variation_* / PCG_Building_Variants`。2026-10-07 表层阶段已完成保存后验证及正式提升：PCG605项、活动参考304项及旧21＋102项回归全部通过。历史31件／六特定原型和343项验收见[阶段记忆](../memory/building-pcg.md)，不作为最新结构版验证结果。

## 在 Blender 中使用

1. 切换 `PCG_Variation_Lab`，选择六种 `PCGV_*` 样例之一，在 `PCG Variants` 修改器调整参数。
2. 从目标类型样例复制对象再修改尺寸。`Profile` 只切换生成配方，**不会自动更换宽深、层数等数值**；精确预设在对象 `pcgv_parameters_json` 和本轮 `261006-PCG.variation.catalog.json` 中。
3. 修改 `Seed` 比较兼容外观组合。`Variation=false` 冻结该配方的标准外观，改变 Seed 仍保持相同结果。低层冻结类别0，高层冻结外观seed7；无需把 Seed 重置为0。
4. `PCG_Seed_Comparison` 每行展示同类型、同尺寸、同主体的 Seed 1／7／19 三个实时节点对象；展示缩放按初始高度归一化，测量或修改原生尺寸请使用 `PCG_Variation_Lab`。
5. `PCG_StandardParts_Library` 查看33个部件，源件保持米制和单位变换，展示副本的缩放不改变安装尺寸。每件四个安装锚点，共132个。

旧固定参考配方位于 `Archive_PCG_Regional_Lab / Archive_PCG_Regional_Comparison / Archive_PCG_Parts_Library`；`PCG_Building_Regional` 与旧网格／材质保留为历史对照。原 `PCG_Test_Lab` 和 `PCG_Architecture_Lab` 继续提供首版三预设与六细节样板。表层版主组是 `PCG_Building_Variants`，修改器不需要插件、外部模型、Python handler、自动执行脚本或联网。

## 六活动类型与默认尺寸

以下是正式构建的原生米制预设。附件、深檐和低翼可超出主域的 `Width / Depth`。各对象默认 `Seed=7 / Details=true / Variation=true`；`Wing=true` 只用于支持的低层配方。高层使用通用主体，不具有特殊地标收分或塔冠孔口参数。

| Profile / 样例 | 类型／结构基准 | Width × Depth | Floor Height | Floors / Units | Roof Height |
|---|---|---:|---:|---:|---:|
| 0 / `PCGV_VictorianTerrace` | 英伦联排：斜角凸窗域、偏置入口、连续双坡屋顶、住户边界烟囱；选择同域sash／门／带饰表达 | 15 × 9 | 3.2 | 2 / 3 | 2 |
| 1 / `PCGV_CotswoldCottage` | 石屋：低檐陡顶、两座不等山墙、可选后翼；选择中梃窗、门与窗头表达 | 9 × 5.5 | 3.25 | 1 / 1 | 2.93 |
| 2 / `PCGV_KyotoMachiya` | 京都町屋：窄深域、低上层、平入屋脊、连续街檐；选择木格／虫笼／入口节奏 | 6 × 11.6 | 2.85 | 2 / 1 | 1.36 |
| 3 / `PCGV_JapaneseSuburban` | 日本近郊独栋：寄棟深檐、玄关低翼、匹配第二层开口的阳台；选择推拉分格、门与栏板 | 7.1 × 6.9 | 3.05 | 2 / 1 | 1.85 |
| 4 / `PCGV_ConcreteSlab` | 普通混凝土板式楼：固定矩形外壳、重复框格、楼层带与屋面服务域 | 30 × 14 | 3.25 | 18 / 不使用 | 不使用 |
| 5 / `PCGV_RegularCurtainTower` | 普通现代幕墙楼：固定矩形外壳、网格／横向／竖向表达、窗间带与屋面服务域 | 24 × 20 | 3.4 | 22 / 不使用 | 不使用 |

默认高层高度为 `Floor Height × Floors`，不包含屋面附件。石屋 `Floors=1` 表示该固定阁楼宿主的结构参数，外观仍是一层半；不能据此宣称取消阁楼或获得任意二层平面。这些尺寸是风格化建模估算，不是工程测绘。

## 参数与 Seed 的实际作用

四低层类型沿用原有宿主范围，Geometry Nodes 会实施夹限。联排／町屋先确定有效 `Units`，再夹限每户面宽；户数增长时最小面宽优先，实际总宽可能增加。

| 类型 | Width 范围 | Depth | Floor Height | Floors | Units | Roof Height |
|---|---|---:|---:|---:|---:|---:|
| 联排 | 每户4.3–7；总宽为有效户数乘此范围 | 6–14 | 2.6–3.6 | 1–4 | 1–8 | 0.9–3 |
| 石屋 | 主屋6.5–13 | 4.5–8 | 2.8–3.8 | 固定1 | 固定1 | 2–4 |
| 町屋 | 每户4.6–8；总宽为有效户数乘此范围 | 8–18 | 2.5–3.2 | 1–2 | 1–6 | 0.8–2 |
| 独栋 | 主屋5.4–10 | 5.4–10 | 2.6–3.6 | 1–3 | 固定1 | 1.1–2.8 |

两种新高层共同范围为 `Width=8–120 / Depth=6–100 / Floor Height=2.5–6 / Floors=2–100`。统一总入口范围不能代替类型支持范围；高层不使用 `Units / Roof Height / Wing`，旧 `Crown Opening / Taper` 不在新入口中。

`Wing`：联排不使用；石屋切换连续外边界的后翼；町屋切换低后部体量；独栋玄关翼约在主屋右侧增加 `0.423 × Width` 的面宽。独栋关闭低翼时入口转到后立面，阳台仅在实际存在第二层开口时出现。町屋低上层高度为底层 `Floor Height` 的0.56倍。石屋固定两座不等山墙，通过语义坐标变形及后翼切换改变尺寸，山墙数量不随 Seed 改变。

| 类型 | 外观类别频道 | 保持固定的结构 |
|---|---|---|
| 联排 | 6/6、2/2、1/1 sash；面板／玻璃／扇形亮窗入口；窗台带／檐带／托块；协调墙顶配色 | 住户和楼层、凸窗轮廓、窗门洞口、共享墙域 |
| 石屋 | 双／三 light 石中梃窗；板条／面板门；普通／直线／止端窗头；协调石墙／屋顶配色 | 两座山墙与屋谷、后翼、洞口域 |
| 町屋 | 木格密度与上部透光；虫笼窗节奏；木格／面板入口；协调灰泥／木材／屋顶配色 | 低上层比例、窄深域、连续街檐、住户边界 |
| 独栋 | 两／三扇与上亮推拉分格；入口／通行门表达；竖栏／隐私栏／横叶阳台；协调墙顶配色 | 主屋／玄关翼占用域、层数、阳台平台与门下沿 |
| 高层两类 | 混凝土框或幕墙单元类别；整栋开间密度与规律强调列；楼层带节奏；协调材料主题；屋面设备数量／布置 | 主体宽深高、楼层标高、连续外壳 |

选择是整栋协调的类别频道，重复开间遵循规律；没有逐窗随机跨风格混搭。原低层±6%设备尺度变动已冻结，主要变化来自部件组合和材料。相同 Seed 与参数应重现相同几何与类别；不同 Seed 的部分频道可碰巧同类，不能要求每两个种子都在每个频道不同。

`Details` 关闭可选附件。低层仍保留必要双坡／四坡屋面、凸窗顶盖或町屋街檐，窗／门仍有封闭盖面；新高层仍保留完整矩形主体。`Details` 输出在低层开关关闭时仍可非空，因为必要屋面属于该输出。`Variation=false` 只冻结外观，不阻止显式尺寸、楼层或户数变化。

## 部位安装与输出契约

33件标准资产属于13个兼容宿主族，包括英伦三种sash、两种石窗、入口／窗帽，日本木格／虫笼／推拉／入口／栏板，以及三种混凝土框和三种幕墙表达。它们是普通类型证据支持的**原创归纳部件**，不是某地标的精确拆件。制作数量不等于默认实例数量，活动目录 `integration_usage` 记录各配方实际引用。

X为跨度、Y向内、Z向上，正面−Y、宿主面Y=0，多数原点为开口下沿中心；窗帽绑定窗头、阳台绑定通行门下沿。源对象单位变换、米制坐标，四锚点为 `Host / Top / SpanLeft / SpanRight`。名义尺寸 `pcg_part_dimensions` 不等于实际包围盒，窗边和支架可延伸；按安装域适配，不将整个包围盒压进开口。

标准附件均由闭合基本体装配，玻璃薄片封闭，窗后无不透明整墙背板。材质角色编号与 FACE 属性 `pcgv_material_role` 一致：`wall0 / roof1 / trim2 / wood3 / metal4 / glass5 / door6 / base7 / secondarywall8`。整体配色按角色改材质，保留玻璃／金属／门板区别。来源、足迹、接触与界限见[规范化研究](building-pcg-standardization.md)及[部件契约](building-pcg-parts.md)。

总组输出 `Geometry / Shell / Details`；面属性 `pcg_role=1` 主体、`2` 附件。`Shell` 负责连续闭合外边界，无室内楼板或隐藏共墙；Seed 不改变其几何坐标和拓扑，但可能更换材料。附件支承处允许声明的接触，不进行全局 Merge。原库两件开放墙片是历史复用资源，不能当闭合附件输出或叠在完整墙面上；后续使用须替换外皮并焊外围。

## 参考与实现入口

参考文件：[261006-PCG-References.blend](../../../../Data/261006-PCG/references/261006-PCG-References.blend)。活动入口为 `PCG_Typology_Grammar_Studies`（六类×三表达实时研究）和 `PCG_Reference_StandardParts`。上海环球金融中心已从参考文件和活动注册表剔除；完整旧状态保留恢复副本，旧特定研究场景／目录明确标为历史。现代幕墙从通用构造证据归纳，没有地标弧切主体或梯形孔冠依赖。

| 层级 | 实现／名称 | 职责 |
|---|---|---|
| 总入口 | `PCG_Building_Variants` | Profile、公共参数、角色标记与最终外观 |
| 低层 | [pcg_lowrise_variation.py](../scripts/pcg_lowrise_variation.py) | 克隆旧连续边界组，替换兼容部件，添加 Seed 类别和角色配色 |
| 高层 | [pcg_tower_variation.py](../scripts/pcg_tower_variation.py) | 普通矩形主体、实际重复开间／楼层带和服务域 |
| 部件 | [pcg_standard_parts.py](../scripts/pcg_standard_parts.py) | 原创33件、锚点、类型证据、宿主与材质目录；不保存文件 |
| 集成 | [integrate_pcg_variation.py](../scripts/integrate_pcg_variation.py) | 输入Hash与旧数据保护，新审核文件、活动目录与参考集合迁移 |

表层版保持原基本拓扑；独立结构版补充屋顶、凸窗、山墙、阳台及退台语法，当前框架版再引入组成变化。Georgian新户型、完整二层町屋和未列入框架矩阵的公寓平面仍属后续扩展，需要各自的连续外边界、开口与安装规则。各版本尺寸、默认值、频道和实际引用以对应保存后目录为准。

## 验证状态

部件factory检查及保存后的[PCG605项](../../../../Data/261006-PCG/reports/261006-PCG.variation.validation.json)、[活动参考304项](../../../../Data/261006-PCG/reports/261006-PCG.references-variation.validation.json)全部通过。包括原件、锚点、种子复现、跨Seed主体不变、类别几何／材料差异、Variation冻结、Details关闭、参数夹限、宿主与入口、参考排除；其中入口／上亮27项检查均通过。旧[功能状态保护与21＋102项回归](../../../../Data/261006-PCG/reports/261006-PCG.variation.legacy-preservation.json)也通过。

以seed0／1／7／19／20／41／73／99比较，六类型主体几何各只有1种结果；完整外观各有7–8种。实际附件几何按六Profile分别为7／7／4／7／8／8种，证明外观并非只换颜色或改变高度。16幅保存结果材质／灰模已实际观察，查看[同尺寸种子矩阵](../../../../Data/261006-PCG/previews/variation/seed_matrix_material.png)与[规范部件库](../../../../Data/261006-PCG/previews/variation/standard_parts_material.png)。

[表层阶段提升凭据](../../../../Data/261006-PCG/manifests/261006-PCG.variation.integration.json)记录该阶段审核文件与当时正式文件的字节对应及完整恢复副本；最新结构版另有提升凭据。目录的活动／历史归属见[lifecycle.json](../../../../Data/261006-PCG/catalogs/lifecycle.json)。验证是明确参数与种子样本的探测，不代表任意参数全组合、全附件碰撞或工程精度已穷尽。

[中层结构随机化](building-pcg-structure-randomization-plan.md)已经实施，使用本文开头的独立结构入口。该新版本保留本节旧表层场景、修改器和规则；仅底层／矩形／逐户凸窗、更多阁楼位置及新的英伦／东亚底层户型仍属后续阶段。

2026-10-10 [框架组成随机化方案](building-pcg-framework-randomization-plan.md)已完成三批实施，历史完整规则验收、24幅实际观察及52项正式重开证据见[框架实施记录](building-pcg-frame-implementation.md#5-最终验收记录)。2026-10-11当前10输入入口与接口认证见本文开头及[参数收敛记录](building-pcg-frame-implementation.md#6-2026-10-11-参数收敛记录)。
