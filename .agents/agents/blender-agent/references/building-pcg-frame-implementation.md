# 建筑 PCG：框架组成与三层随机使用说明

当前状态：用户随后取消框架随机，原PCG先恢复[两层版本](building-pcg-two-layer-restoration.md)，再完成[类型、风格与完整户型整合](building-pcg-type-style-integration.md)，当前默认 `PCG_Typology_Overview / PCG_Building_Typologies`、12配方、11输入8输出、仅表层／中层两种子。下文是框架阶段的历史使用与验收，实际框架文件见[回退前恢复副本](../../../../Data/261006-PCG/backups/261006-PCG_before-two-layers_e42f2a38.blend)；下文“正式入口”指当时版本。

更新：2026-10-11。日常入口已收敛为七个基本参数与三个随机种，保留25输入完整规则在内部；保存后接口验收2,043项通过并提升正式文件，见第6节。参数收敛前的三批框架实施与完整规则验收记录在第5节。八类型／七框架族的有限支持矩阵继续适用，两轮证据各对应其准确版本与检查范围，不代表所有连续参数已穷尽。

本版按[框架随机化方案](building-pcg-framework-randomization-plan.md)依次加入条形／L形高层、低层侧翼／转角联排／U形公寓、闭合环院／通院穿堂／裙房单塔及集群对照。原结构版与表层版保留，原有 `Profile / Width / Depth` 的编号和含义继续使用原节点组。新入口采用独立的 `Building Type / Footprint Width / Footprint Depth`。

## 1. 打开与调参

正式入口为 [261006-PCG.blend](../../../../Data/261006-PCG/261006-PCG.blend)，默认打开 `PCG_Frame_Lab`。

| 入口 | 用途 |
|---|---|
| `PCG_Building_Frames` | 日常10输入原生几何节点主组，保留13输出 |
| `PCG_Frame_Lab` | 八类型单体样例，修改器名为 `PCG Frames`，由三种子自动生成 |
| `PCG_Frame_Comparison` | 私有10输入包装组维持原冻结框架／高度／屋面矩阵 |
| `PCG_Frame_Cluster` | 私有10输入包装组维持共同中层锁定下的12＋12集群对照 |
| `PCG_Building_Frames_Internal` | 内部25输入完整规则，用于条件解析和兼容筛选 |
| `Archive_PCG_Building_Frames_Advanced` | 原高级入口归档，保留历史调参与认证路径 |

在 `PCG_Frame_Lab` 复制 `PCGF_*` 样例，先选类型及合适楼层、占地，再改 `Frame Seed` 观察合法框架，改 `Structure Seed` 观察兼容结构，最后改 `Surface Seed` 观察部件与配色。町屋和英伦环院联排各只有一个允许族，其底层种子只能改变该族支持的其他特征。切换类型时应采用对应尺寸／楼层预设，避免高层楼层值使低层类型无效。日常调参由原生 GN 求值，不依赖 Python handler。

| 当前外部输入 | 含义 |
|---|---|
| `Building Type` | 类型ID 0–7，见支持矩阵 |
| `Footprint Width`、`Footprint Depth` | 主体外包络宽深，单位米，外伸附件另计 |
| `Floors`、`Floor Height` | 主楼／最高主体层数与共同层高；不生成室内楼板 |
| `Roof Height` | 坡屋面起伏高度，平顶分支不使用 |
| `Units` | 英伦联排／环院的外观住户节奏目标 |
| `Surface Seed` | 表层随机流，映射内部原 `Seed`，改变兼容部件与配色 |
| `Structure Seed` | 中层随机流，改变兼容屋面、凸窗、阳台、设备及开口密度 |
| `Frame Seed` | 底层随机流，改变合法框架族、翼部厚度／镜像／主次高度 |

七个基本参数加三个随机种，共10个输入；13个输出的名称、类型及语义延续完整规则。主包装组固定 `Variation / Structure Variation / Frame Variation / Details=true`，各 `Mode` 与 `Wing Ratio=0` 自动，`Street Rotation=0`。建筑朝向使用对象Transform。类型、尺寸、层数与兼容容量继续约束随机范围，种子不能突破框架合法性。

Comparison与Cluster保留54个冻结对照对象，其私有包装组只暴露相同10输入，但内部锁定仍维持对照条件。日常自动生成应复制Lab样例；对照物改变种子不会解除冻结锁。

### 历史高级接口与内部规则

下表描述参数收敛前的25输入入口，现由 `PCG_Building_Frames_Internal` 保存；原入口归档为 `Archive_PCG_Building_Frames_Advanced`。这些模式与开关用于高级规则研究和历史认证，当前日常主组不再外露。

| 输入 | 含义与取值 |
|---|---|
| `Building Type` | 新类型 ID 0–7，见支持矩阵 |
| `Footprint Width / Footprint Depth` | 框架主体外包络，单位米；附件、檐口、凸窗及栏护外伸另计 |
| `Floors / Floor Height` | 主楼／最高主体层数、共同层高；次翼为整数层；不生成室内楼板 |
| `Roof Height` | 坡屋面起伏高度；平顶分支不使用该参数构建坡面 |
| `Units` | 英伦直排／环院的外观住户节奏目标，按各暴露段实际容量分配；每户拥有独立门／窗两槽，不生成内部户型；中层密度不重分户数 |
| `Frame Seed / Frame Variation` | 框架族、翼部厚度档、镜像及主次高度的独立随机流；关闭时使用稳定基准，手动锁定仍有效 |
| `Frame Mode` | 0 自动，允许框架种子在合法族之间抽样；1 矩形；2 L；3 主屋低翼；4 转角联排；5 U；6 回字；7 裙房单塔，均为手动锁族 |
| `Height Mode` | 0 自动；1 同高；2 主高翼低；仅支持矩阵中声明的高度关系 |
| `Wing Ratio` | 0 自动；1／2／3 为三组受限厚度档，主轴为包络的 0.24／0.30／0.34，另一轴配套取档；矩形及裙房塔不由该值改变拓扑 |
| `Mirror Mode` | 0 自动；1 常规；2 局部 X 镜像；街面保持局部 −Y |
| `Street Rotation` | 0–3，整栋街向按 90° 步进旋转，位置、法线及安装朝向同步变换 |
| `Structure Seed / Structure Variation` | 条件化中层随机流，选择兼容屋面、凸窗、阳台、屋顶设备及窗格密度 |
| `Roof Mode` | 0 自动；1 原创连接坡顶／山墙；2 四坡；3 平顶；按类型及翼部净空过滤 |
| `Bay Mode` | 0 自动；1 关闭；2 折角凸窗，英伦直排／转角／环院联排的街面支持；环院庭院面保留平窗，凹角端部保留禁用区 |
| `Balcony Mode` | 0 自动；1 关闭；2 开启，日本近郊屋／公寓的兼容上层宿主支持 |
| `Mechanical Mode` | 0 自动；1 关闭；2 开启，现代公寓／办公塔的兼容平顶屋面支持 |
| `Density Mode` | 0 自动；1 稀；2 常规；3 密；全部类型改变真实开口尺寸，非联排类型同时按暴露段容量调整格网，联排住户与门槽不重分 |
| `Setback Mode` | 0 自动或 1 关闭；本版组成框架不开放 2 开启，原中层组的退台规则继续保留 |
| `Seed / Variation` | 表层部件及配色随机流；不更改必需框架、开口或连接 |
| `Details` | 可选外部附件显示开关；必需结构、真实阳台门与栏护、开口封闭仍保留；关闭屋顶设备时其可选宿主同步关闭 |

自动选择先过滤类型、尺寸、楼层、屋面与手动锁定，再从合法候选抽样。英伦联排／环院还先检查真实首层暴露段及逐户节距的入口容量，转角联排两条街面都须有容量，不能抽出只有墙而无可安装住户门的候选。硬锁定冲突输出空 `Geometry`，并在 `Resolved State` 保留原请求、`pcg_valid=false` 与错误码：30 为框架／屋面／容量锁不支持，31 为中层锁不支持。本版不静默改变锁定或退回矩形。

## 2. 类型与结构支持矩阵

| ID／类型 | 框架族 | 高度关系 | 屋面 | 可选中层 |
|---|---|---|---|---|
| 0 `VictorianTerrace` 英伦联排 | 矩形、转角联排 | 同高 | 连接坡顶 | 折角凸窗、密度 |
| 1 `CotswoldCottage` 英伦石屋 | 矩形、主屋低翼 | 矩形同高；侧翼必须低于主屋 | 连接坡顶 | 密度 |
| 2 `KyotoMachiya` 京都町屋 | 矩形直排 | 同高 | 坡顶 | 密度 |
| 3 `JapaneseSuburban` 日本近郊屋 | 矩形、主屋低翼 | 矩形同高；侧翼必须低于主屋 | 坡顶、四坡、平顶 | 阳台、密度 |
| 4 `BritishApartment` 英伦公寓 | 矩形、L、U、回字、裙房单塔 | L／U 同高或低翼；回字同高；裙房独立低基座 | 平顶 | 屋顶设备、密度 |
| 5 `ModernOfficeTower` 现代办公塔 | 矩形、L、裙房单塔 | L 同高或低翼；裙房独立低基座 | 平顶 | 屋顶设备、密度 |
| 6 `JapaneseApartment` 日本公寓 | 矩形、L、U、回字、裙房单塔 | L／U 同高或低翼；回字同高；裙房独立低基座 | 平顶 | 阳台、屋顶设备、密度 |
| 7 `BritishCourtyardTerrace` 英伦原创环院联排 | 回字 | 同高，上部闭环 | 原创连续连接坡顶 | 街面折角凸窗、密度；院面平窗 |

楼层上限：英伦联排与原创环院联排为 4 层，石屋／日本近郊屋为 3 层，町屋为 2 层，其余为 60 层。低翼与回字至少 2 层，裙房单塔至少 4 层。矩形最小包络 4×4 米，主屋低翼／转角联排为 12×10 米，其余组成框架为 20×18 米。以上是首版生成约束，不是现实建筑规范。

首轮三批按框架分支开放：矩形与 L 为第一批，低翼／转角／U 为第二批，回字与裙房单塔为第三批。类型目录和地域风格分别解释；公寓使用住宅开口与真实共有入口，办公塔使用幕墙及办公入口。日本资料不能直接代表全部东亚，回字外形也不自动赋予“四合院”含义。

## 3. 几何与宿主约束

有限正交体量声明先形成稀疏占据区间，只对实体与空域的交界生成外皮。L／U／回字由统一外边界构成，不由几栋已完成建筑旋转拼接。共同边界不重复生墙，不在共墙撒窗门，主体统一焊接，外部附件保留独立闭合组件。

回字顶部及底部只封环带，中庭保持空域，内墙外法线朝庭院；首层具有真实街道—穿堂—庭院通路，上部保持连接。通路侧壁及上顶属于外部可见壳体。裙房与塔身分配独立标高、支承、入口和暴露屋面域。新门宿主替换对应首层窗格及封闭片，再建立门洞侧面与门的封闭面；入口不能仅叠放在窗墙之前。

坡屋面采用原创风格化体量连接研究，主高翼低需满足屋面与高度交界净空，环院转角采用连续连接坡面；未取得真实建筑测绘尺寸。附件伸出在凹角及院面端部受到限制，英伦环院凸窗限定街面，院面平窗以保留相邻住户门前净空。阳台配套真实门开口和必需栏护：门装配属于必需表层，平台／栏护属于 `Essential Structure`，表层 Seed 不变必要几何。中层不能删除主翼、填庭院或堵穿堂。

三层关系为 `P(框架｜类型与锁定) × P(结构｜框架与净空) × P(部件｜实际宿主)`。框架、中层、表层可分别冻结；同角色存活宿主使用声明身份抽样，不能用最终求值 Index、位置或前翼累计户数作为跨翼身份。局部规则可用 Index 初始化声明槽／楼层序号，再写入语义字段；随机 ID 使用显式常量及声明地址，禁止直接接旧隐式 Index。联排每户两槽、独立逐户入口，改变中层密度只改变窗洞尺寸，不改变住户及门槽。新字段标记 `schema_version=2`，旧版方向整数继续按旧 Profile/schema 解释。

新主组具有 13 个输出。固定框架入口义务与求值后的真实门域分开：`Access Responsibilities` 属于底层框架，在中层种子变化时保持不变；`Access` 从首层门宿主的门下沿、实际名义宽高及法线导出，并加入真实穿堂，所以可随合法中层开口变化。门位与责任不可用同一占位中心代替。

`Facade Segments` 从实际屋面载体的暴露边界生成，包含坡屋面需要的切分；宿主引用该域的真实 `facade_segment_id`。立面与宿主的 `level_segment_id` 引用实际占据层段，不用立面编号或循环序号代替。固定 `Frame Specification / Junctions / Access Responsibilities` 仍来自框架声明，实际开口与框架义务分别核对。

| 输出 | 用途 |
|---|---|
| `Geometry / Shell / Details` | 完整外观、主体与细节 |
| `Body Shell / Essential Structure / Surface` | 主体、必需中层与表层分离检查 |
| `Hosts / Resolved State` | 实际安装位置／身份，合法性及解析状态 |
| `Frame Specification` | 实际 `cell_id`、翼部、层段与占据区间；`support_kind` 区分地面／下方单元／穿堂上桥，桥记录左右两支承单元 ID |
| `Facade Segments` | 实际屋面载体的暴露立面端点、切向、法线、街／院／端／服务角色、标高及真实层段引用 |
| `Junctions` | 唯一连接责任 |
| `Access` | 由真实门宿主导出的入口位置、方向、宽高和实际穿堂 |
| `Access Responsibilities` | 固定框架入口／通院义务，供三层不变量及责任覆盖检查 |

集群分配器按类型、框架族、高度关系、有效厚度档声明候选，再对真实占据载体做包络归一化，在相对高度0.10／0.45／0.80采样12×12格网，以四旋转及镜像的D4规范形式去除物理同形候选，之后有限确定性轮转。材质、表层种子、整体缩放与刚体变换不计为组成差异；有限采样签名用于本轮轮廓对照，不是任意几何的严格等价判定。候选不足时明确记录重复数量，不无限重抽。对照场景锁平顶、无退台、关闭可选凸窗／阳台／设备及常规密度，同时提供材质和灰模预览。当前实现是有限批量示例，不是街区布局或城市交通生成器。

## 4. 参考依据与认证边界

| 主来源 | 使用范围 |
|---|---|
| [RIBA：Capella](https://www.riba.org/explore/awards/uk-awards/regional-awards/2026/london-awards-2026/capella/)／[Allies and Morrison](https://www.alliesandmorrison.com/projects/capella-kings-cross) | L形中高层公寓与共有入口；不提炼七塔独特构图 |
| [Julian Cowie Architects：Sussex Way](https://jc-architects.co.uk/project/new-apartment-building-sussex-way/) | 小型连续 L 公寓、街面与院面分工 |
| [Historic England：Lichfield Court](https://historicengland.org.uk/listing/the-list/list-entry/1390787) | 平顶 U／闭合环院、楼下通院及上部连接；不作为传统坡顶联排认证 |
| [UR：高岛平团地](https://www.ur-net.go.jp/chintai/college/202303/001040.html) | 官方明确的日本 L 字住棟框架 |
| [Atelier Kadoguchi：宫古岛住宅](https://kadoguchi.net/gallery/detail.php?id=157) | L住宅及街／院／入口责任；原例为冲绳混凝土住宅，不直接认证木造坡顶 |
| [Historic England：Peabody Estate](https://historicengland.org.uk/listing/the-list/list-entry/1376595) | 多栋围院集合，仅集合证据，不能替代连续回字单体 |
| [Howells：The Mercian](https://www.howells.uk/projects/the-mercian) | 裙房、塔身、住宅入口和平台职责分离 |

上述资料证明现实组成存在。本版比例、正交化和连接方法属于程序化设计，仍须按本项目检查确认可生成性。町屋本轮保持直排，转角町屋需另补角部住户／屋面资料。英伦回字排房是原创连续坡顶研究，不声称复刻某座真实环院住宅。T形、裙房双塔、组成框架上部退台及更复杂屋谷留待后续；没有工程支承、消防疏散、室内户型或所有连续参数的认证。

## 5. 最终验收记录

以下为2026-10-10参数收敛前的历史完整规则验收；表中正式Hash对应当时交付字节。该次已对准确保存候选完成获准框架／高度／屋面组合、闭壳与支承、实际入口及穿堂射线、声明附件净空、三层冻结与确定性、无效锁定、旧数据保护及实际视觉观察，并提升后在新进程重开。四份报告和两组图像记录均对应同一候选Hash，不代替2026-10-11接口包装与场景迁移的验收。

已完成的独立[原生 GN 位姿与语义域检查](../../../../Data/261006-PCG/reports/261006-PCG.frames-native-pose-semantics.validation.json)覆盖七框架×四街向×两镜像，共56例、**25,432/25,432项通过**，原正式输入字节未变。该报告检查占据点与区间、立面／入口向量及合成宿主的原生变换，记录当时核心脚本Hash；它不包含最终三批完整建筑、附件、真实门域或视觉验收。验证器内另对纯载体执行468组参数／30,396个暴露面的双侧占据检查，确认边界方向及变形；两类前置检查均不能替代以下保存后完整建筑与三层验证。

| 项目 | 最终结果／证据 |
|---|---|
| 正式输出文件及 SHA-256 | [正式文件](../../../../Data/261006-PCG/261006-PCG.blend)与[第三批准确候选](../../../../Data/261006-PCG/reviews/261006-PCG-frames-stage3-r1.blend)一致：`d69d82b401f4c4a4fda691d6edcc39d299325103914567c743a56a7901a43215` |
| 本轮同步输入及恢复副本 | 提升前确认无编辑器冲突；[独立恢复](../../../../Data/261006-PCG/backups/261006-PCG_before-frames_60a4a8cd.blend)与同步输入一致：`60a4a8cdcd09b30112ec3cda5b0d6e0f2599c814ab6af6329a242429181414cc` |
| 框架及结构组合检查 | [框架验收](../../../../Data/261006-PCG/reports/261006-PCG.frames.validation.json) **12,266/12,266通过**，第三批八类型／30条规范框架－屋面候选；172条cases含汇总，不能称172个实际组合 |
| 宿主、入口与穿堂检查 | 框架验收检查实际立面／层段／支承、逐户入口、阳台门、庭院空域、首层穿堂及上桥；[公开成员认证](../../../../Data/261006-PCG/reports/261006-PCG.frames.parts-validation.json)另通过65,538条入口／阳台门、324条庭院／穿堂／上桥射线 |
| 公开兼容部件逐成员真实安装 | 成员认证 **914/914通过**，八类型／30条规范候选／88次真实求值；32,652次源装配、54次设备源认证，源坐标最大误差约`4.37e-6m`；冻结栏护仅公开成员0 |
| 随机独立性与无效锁定 | 框架验收通过三独立流复现与分别冻结、真实主体／必要结构／宿主不变量、框架责任隔离及冲突锁定空几何诊断 |
| 旧数据及保护资产检查 | [精确保留](../../../../Data/261006-PCG/reports/261006-PCG.frames.legacy-preservation.json)确认原10场景／865对象／50节点组／713材质功能状态一致，旧21＋102项回归通过；[原中层回归](../../../../Data/261006-PCG/reports/261006-PCG.frames.structure-regression.json) **1,202/1,202通过**；Library与参考Hash未变，准确值记录于提升凭据 |
| 集群签名／重复与灰模观察 | 有限物理池16种，请求12栋，12种唯一、0重复；框架验收核24个真实对象地址及逐栋物理签名；[集群灰模](../../../../Data/261006-PCG/previews/frames/frames_cluster_gray.png)已实际观察 |
| 材质预览实际观察 | [主图记录](../../../../Data/261006-PCG/previews/frames/views.json)20幅均已[实际观察](../../../../Data/261006-PCG/previews/frames/visual-review.json)，含八类型材质／灰模、组合总览及集群对照 |
| 通院／院面／低翼阳台／设备补充近景 | [近景记录](../../../../Data/261006-PCG/previews/frames/details/views.json)4幅均已[实际观察](../../../../Data/261006-PCG/previews/frames/details/visual-review.json)；院内／穿堂使用修正后的透视相机，保留有效通路观察 |
| 提升凭据 | [frames.integration.json](../../../../Data/261006-PCG/manifests/261006-PCG.frames.integration.json)绑定33份报告／目录／观察记录／图像证据，SHA-256：`fae359262f5963304cda66689767be793a0005da7c805a86a680bc0a7017b12c`；逐图SHA、manifest及身份对应均已核对 |
| 正式文件独立重开 | [新进程确认](../../../../Data/261006-PCG/reports/261006-PCG.frames.formal-confirmation.json) **52/52通过**：准确字节、三场景、13输出、八个真实样例及旧状态／保护资产 |

独立[兼容部件认证](../scripts/validate_pcg_frame_parts.py)读取最终保存候选，对每个获准框架／屋面及其兼容附件锁定，临时强制真实 `Parts.install` 选择器安装当前公开的每个成员，检查完整源面、实际宿主覆盖、闭壳及入口／阳台门／通院射线；操作后恢复节点连接，不保存blend。固定栏护仅公开成员0，隐藏源件变体不计认证。最终运行不带 `--profiles`，报告用 `reports/261006-PCG.frames.parts-validation.json`；该检查覆盖有限目录的预设和所选中层相互作用，不认证任意尺寸、所有三层参数的完整笛卡尔积或所有附件碰撞。

主预览共20幅：八类型各材质／灰模16幅、组合总览2幅、集群对照2幅。类型图按框架候选取第一种兼容屋面；全部获准屋面的覆盖依靠 `PCG_Frame_Comparison` 总览和数值验证，不能称每种屋面都有独立近图。[补充近景工具](../scripts/render_pcg_frame_details.py)另输出英伦环院街面穿堂、庭院立面、低翼阳台及裙房屋顶设备4幅，并记录准确候选Hash；实际观察记录与主图分开，渲染成功不等于视觉通过。

保存后旧数据检查使用 `validate_pcg_structure_legacy.py --baseline Data/261006-PCG/manifests/baselines/261006-PCG.frame.legacy-baseline.json --report Data/261006-PCG/reports/261006-PCG.frames.legacy-preservation.json`。本轮基线包含10场景／865对象／50节点组／713材质，不能沿用旧结构阶段的保留范围。原中层另运行 `validate_pcg_structures.py`，写 `reports/261006-PCG.frames.structure-regression.json`。

本轮已使用 `promote_pcg_frames.py --review <准确审核文件> --recovery <本轮恢复> --apply` 核对完整框架／旧保留／结构回归／公开兼容成员四份报告、20幅候选主图及4幅近景。报告对应同一候选Hash，框架／成员检查证明完整第三批、八类型覆盖及保存目录一致；两组实际观察记录同时绑定manifest、逐图SHA及视图身份。助手保护参考与Library并更新[生命周期](../../../../Data/261006-PCG/catalogs/lifecycle.json)，提升后独立后台进程执行 `confirm_pcg_frames.py` 完成正式重开。后续修改须建立新的同步基线、恢复与候选验收，不能用本轮固定助手覆盖用户后续改动。

实现入口：[核心契约](../scripts/pcg_frame_core.py) · [统一边界](../scripts/pcg_frame_carriers.py) · [立面与宿主](../scripts/pcg_frame_surfaces.py) · [分阶段集成](../scripts/integrate_pcg_frames.py) · [验证](../scripts/validate_pcg_frames.py) · [部件认证](../scripts/validate_pcg_frame_parts.py) · [主预览](../scripts/render_pcg_frames.py) · [补充近景](../scripts/render_pcg_frame_details.py) · [提升](../scripts/promote_pcg_frames.py) · [正式重开](../scripts/confirm_pcg_frames.py)。旧版使用见[模块指南](building-pcg-modular-guide.md)。

## 6. 2026-10-11 参数收敛记录

本轮先保存用户编辑并建立[独立恢复](../../../../Data/261006-PCG/backups/261006-PCG_before-compact_4d9d6ef3.blend)，同步输入／恢复SHA-256为 `4d9d6ef3fbf47640c6b2c419e8318fb95ab22c7b7c93f5a6b77389faa8fc1603`。新[审核候选](../../../../Data/261006-PCG/reviews/261006-PCG-compact-r1.blend)SHA-256为 `e42f2a3831492ceb5a12dc945b867006dd63ee38744c055357a86fea57df840f`，与上一节历史完整规则字节不同。

[构建回执](../../../../Data/261006-PCG/manifests/261006-PCG.compact.build.json)记录62对象迁移：8个Lab自动入口、54个冻结对照对象，后者共用22个私有包装组。54个冻结对象迁移前后严格几何Hash一致；内部完整规则图与无关数据均按同步输入保存。此结果是构建及冻结对照保护证据，不能代替保存后随机探针或正式重开。

本轮工具：[参数收敛](../scripts/compact_pcg_parameters.py) · [保存后验收](../scripts/validate_pcg_compact.py) · [准确候选提升](../scripts/promote_pcg_compact.py)。日常10输入的使用方法见第1节，模式锁定研究继续使用内部规则或归档高级入口。

[保存后完整接口验收](../../../../Data/261006-PCG/reports/261006-PCG.compact.validation.json) **2,043/2,043通过**，完整执行几何及种子探针。三流分别测试0–7，共24个有限样本：表层在类型4产生6种几何，中层在类型3产生5种几何，底层在类型4产生6种几何。表层变化时 `Frame Specification / Facade Segments` 几何不变，中层变化时 `Frame Specification` 几何不变。该结果确认所选类型的实际随机效果及对应几何不变量，不代表所有类型、所有种子或全部连续参数已遍历。

[提升凭据](../../../../Data/261006-PCG/manifests/261006-PCG.compact.integration.json)确认正式字节与本轮候选一致，SHA-256为 `e42f2a3831492ceb5a12dc945b867006dd63ee38744c055357a86fea57df840f`；[当前目录](../../../../Data/261006-PCG/catalogs/261006-PCG.compact.catalog.json)及[生命周期](../../../../Data/261006-PCG/catalogs/lifecycle.json)均采用参数收敛修订。Library与参考文件Hash未变，独立恢复保留用户已保存状态。

[新进程正式确认](../../../../Data/261006-PCG/reports/261006-PCG.compact.formal-confirmation.json) **1,907/1,907通过**。正式文件逐字节等同已通过完整验收的候选，故本次仅静态核对接口、迁移参数、原规则图、无关数据及保护Hash，省略已认证的动态几何／种子探针；报告明确只读、文件未变。完整候选报告SHA-256为 `8a797062825a713ae1ddcb661a3c7510e5eb59c25c23c8985ae3f9c919b1724b`，正式确认报告为 `1b0081d20087934bcad570617d2ca345336e02ebcdb7f48e54dc17d845ef80de`，均绑定于提升凭据。旧24幅视觉观察属于完整规则的历史版本，本轮没有重新宣称全部随机结果都已观察。
