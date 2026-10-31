# PCG 部件接口与历史原型拆件

## 2026-10-07 普通类型规范部件

本轮正式集成新增 **33件原创闭合资产、13个兼容宿主族、132个锚点、5,644三角形**；实现为 [pcg_standard_parts.py](../scripts/pcg_standard_parts.py)，类型证据、完整键表、名义尺寸和归纳边界见[规范化研究](building-pcg-standardization.md)。原31件提取资产仍作为历史复用资源保留，数量不与新33件混称。

`build_parts(collection, palettes)` 返回 `assets / catalog / anchors / families / catalog_by_key / source_evidence`；`families` 使用兼容旧宿主键，值为固定顺序的原生 Blender 对象。源名 `PCGS_Part_*`，`pcgv_host_plane=0`，X跨度／Y向内／Z向上／正面−Y，对象单位变换；开口下沿中心原点，以及窗帽、阳台的专用基准不漂移。名义开口与实际包围盒分开，适配时不得将窗边和支架外延整体压进洞口。

每件含玻璃或真实门板等闭合封口，不在窗后铺不透明整墙背板。材料 FACE 属性 `pcgv_material_role` 与角色槽一致：wall0、roof1、trim2、wood3、metal4、glass5、door6、base7、secondarywall8。`pcg_part_catalog_json` 记录普通类型URL、原创构造／估算说明、宿主、净距、足迹、材料和原件拓扑检查；不冒称从新现实案例精确拆件。

新配方选择兼容部件族、规律带饰和协调配色，Seed 不改变主体几何、洞口／支承域或门平台标高；`Variation=false` 冻结该配方的标准外观。原件factory、保存后[605项PCG](../../../../Data/261006-PCG/reports/261006-PCG.variation.validation.json)与[304项参考](../../../../Data/261006-PCG/reports/261006-PCG.references-variation.validation.json)检查及[旧21＋102項回归与功能状态保护](../../../../Data/261006-PCG/reports/261006-PCG.variation.legacy-preservation.json)全部通过。实际观察16幅保存结果的材质／灰模；[规范部件预览](../../../../Data/261006-PCG/previews/variation/standard_parts_material.png)提供当前部位外观。已测种子样本与支持范围不等于任意模块混搭或全附件碰撞证明。

上海环球金融中心的独特主体、孔冠及 `EA_PortalCrownBand` 不属于活动参考／新通用配方来源，现代幕墙采用独立类型与厂家构造证据归纳。完整地标研究恢复副本仍保留，后文相关来源、数量和射线验收是旧阶段事实。当前使用入口见[模块使用说明](building-pcg-modular-guide.md)。

## 历史：六参考原型31件提取

2026-10-07 较早阶段，用户接受六个参考原型并授权拆分部件、改造原 PCG。当时部件提取读取 `Data/261006-PCG/references/261006-PCG-References.blend`，不打开为工作文件、不保存或修改来源。该完整来源版本现保留于 [before-variation参考恢复副本](../../../../Data/261006-PCG/backups/261006-PCG-References_before-variation_efc61f95.blend)，旧六原型提取重跑应使用此副本，不能要求当前活动参考仍含已剔除地标。实现为 [extract_pcg_parts.py](../scripts/extract_pcg_parts.py)。以下数量／来源／验收属于该阶段，沿用[原型研究记录](building-pcg-reference-studies.md)中的估算边界。

## 真实部件与重建边界

当前提取 31 个可用网格资产，而不是建筑缩小模型或标签占位物。其中 29 个是独立闭合附件装配，2 个是需要与主体外壳拼接的开放边界墙片。实际连接组件选择保留完整原始基本体，不用按包围盒裁断面的方法制造开放的烟囱或窗框。

| 部件族 / 稳定键 | 名义安装尺寸（米） | 提取方式与安装关系 |
|---|---|---|
| `BR_SashWindow` | 开口 1.17 × 1.80 | 联排第一单元凸窗旁的上层窗框直接提取；补建 0.17m 凹进的封闭玻璃盖片；窗边超出名义开口 |
| `BR_CantedBayFrame` | 跨度 2.84、突出 0.85、窗高 1.80 | 直接提取一个下层三折面窗框，含 27 个闭合组件；主体必须具有匹配的斜角凸窗 footprint 和三面玻璃窗口 |
| `BR_TerraceChimney` | 0.77 × 1.26 × 2.032 | 直接提取一座烟囱和三只陶罐；底原点绑定住户边界的屋脊，不自由散布于斜面 |
| `BR_PanelEntrance` | 门宽 0.95、门及亮窗高 2.85 | 直接提取门框与门板装饰；补建封闭门／亮窗盖片；入口与凸窗、前庭通道共同定位 |
| `BR_StoneCasement` | 开口 1.20 × 1.32 | 石屋第一扇首层窗的石窗边、木框、细分格和玻璃直接提取；帽檐分离为独立资产 |
| `BR_StoneHoodmould` | 宽 1.62、深 0.29 | 直接提取三件石帽檐，原点是窗上沿，不是帽檐最低点；依附 `BR_StoneCasement` |
| `BR_CottageChimney` | 0.91 × 0.85 × 1.9575 | 直接提取较高的一座石烟囱；保留窄冠、石带、暗色封闭顶部 |
| `BR_CottageEntrance` | 宽 1.35、高 2.36 | 石屋偏置木板门、边框、门把和一步踏步直接提取 |
| `EA_MachiyaLattice` | 开口 3.14 × 1.74 | 直接提取首层木格／横档，补建 0.22m 凹进的玻璃盖片；不能用宽大铝窗替代格子节奏 |
| `EA_MushikoWindow` | 开口 1.80 × 0.91 | 直接提取低上层的灰泥框、虫笼竖棂和上下灰泥边；补建暗玻璃闭合盖片 |
| `EA_LatticeEntrance` | 开口 1.31 × 2.15 | 直接提取木格入口并补建门盖片；保持格子区与入口分区 |
| `EA_StreetCanopy` | 跨度 6.42、前伸约 1.06 | 整个沿街檐是一件建筑部位，不是整栋缩小实例；原点位于前檐屋面底标高，斜撑在原点以下；长度跟随完整沿街面宽 |
| `EA_SmokeVent` | 1.65 × 1.04 × 0.795 | 直接提取町屋烟出，底原点绑定实际屋脊 |
| `EA_SlidingWindow` / `EA_SlidingEntrance` | 开口宽 2.57、高 2.12 / 2.22 | 直接提取铝窗框／阳台门框与把手，补建玻璃盖片；阳台门下沿与平台顶齐平 |
| `EA_GenkanPorch` | 安装域宽 2.14、前后 2.15、高 2.86 | 直接提取玄关踏步、小檐和一根支柱；主体低翼提供门板与封闭墙体 |
| `EA_Balcony` | 名义宽 6.72、投影 1.58 | 直接提取平台、隐私栏板、木条、金属柱和支撑；原点位于阳台门下沿，平台／支架伸向原点以下 |
| `BR_ConcreteFoldedFrame` | 柱列间距 2.50、层距 3.25、折面深 0.70 | 用已验收 `_frame_segment` 重建单格，含 V 型窗台、尖折柱与玻璃横竖梃；右侧与顶边由相邻单格提供，不附加不透明背墙 |
| `BR_WaistedPilotis` | 成对跨度 2.50、深 1.41、高 6.45 | 直接提取一组两根收腰支柱；不是简单直方柱，底和顶展宽、中段收窄 |
| `BR_BriseSoleilRib` | 0.36 × 0.96 × 2.32 | 直接提取一根底部折面遮阳肋，用指定立面区域布置 |
| `BR_ZigzagCornice` | 2.50 × 1.18 × 0.45 | 按原冠部单格截面重建 V 形锯齿檐口；不把地标字标随机用于所有塔楼 |
| `EA_CurtainMullion` / `EA_CurtainTransom` | 竖梃截面 0.12 × 0.11、单位高 4.75；横梃宽 3.00、截面 0.16 × 0.25 | 按已验收幕墙梁截面重建直段，由生成器沿局部立面切线变形；横梃原点在中心标高，跨越孔口的段必须停用 |
| `EA_PortalCrownBand` | 单位长 1.00、截面 0.45 × 0.75 | 直接提取真实梯形通口下梁并只将跨度轴归一化；只沿真实开口边缘填充，不能以装饰框冒充穿孔 |
| `Common_Gutter` / `Common_RoofRidge` | 单位长 1.00；截面 0.14 × 0.12 / 0.23 × 0.14 | 前者直接提取联排檐槽、后者直接提取石屋脊帽，只归一化长度轴；檐槽在檐口山墙处截断；石脊帽仅应用于兼容屋顶配方 |
| `Common_Parapet` | 单位长 1.00、深 0.32、高 0.70 | 使用已验收塔冠的材料角色创建通用女儿墙与压顶；是明确标记的归纳模式，不是 Centre Point 的实测原部件 |
| `Common_RoofHVAC` / `Common_RoofMast` | 2.00 × 1.50 × 1.10 / 1.20 × 1.20 × 5.00 | 复用原 PCG 自创设备构造，明确标为补充资产；不是从真实地标测量或从参考模型拆出的设备 |
| `BR_SashWallPatch` | 墙片 1.80 × 2.50，窗底 0.35、开口 1.17 × 1.80 | 开放外边界墙片，含凹槽洞壁和玻璃封口，外围共有 12 条分段边；替换原墙片后仅焊接外围 |
| `EA_CurtainWallPatch` | 3.00 × 4.75 | 单面玻璃外皮，四条边保持开放；相邻连续主体外壳连接后才构成闭合体，孔口域不产生该墙片 |

## 坐标与目录契约

`extract_parts(reference_path, collection)` 返回 `assets`（稳定键到对象）、`catalog`（可序列化记录列表）、`catalog_by_key` 和 `anchors`。没有场景加载、存储、渲染、GUI 操作或自动处理器。来源通过 Library Append 读取，复制所需网格后清除临时来源对象、父根和网格；原 `.blend` 始终只读。

对象名为 `PCGR_Part_<key>`，网格独立，变换为单位矩阵。单位为米，局部 X 是立面切线／跨度，Y 向内，Z 向上，外观正面朝 −Y。窗和门原点通常位于 host plane 的开口下沿中心；屋脊、设备、烟囱与柱脚原点在支承基面。上述表格与每件 `origin` 字段记录檐口、窗帽、阳台、横梃等例外，不能把所有原点强制重置为最低点。

名义安装尺寸储存在 `pcg_part_dimensions` JSON，并与实际 `bounds_min / bounds_max / footprint` 区分。名义开口不包含石窗边、帽檐、脚线的外延。每件对象是 Blender Asset，并附带四个父子空物体锚点：`Host / Top / SpanLeft / SpanRight`；锚点是安装参考，不是新增几何。

每件记录包含来源原型与文件 SHA-256、直接提取或重建说明、`profile / host_role / local_axes / footprint / contact / opening_patch / clearance / dependencies / exclusions / material_roles / parameterization_class`。素材角色沿用 `wall / roof / trim / wood / metal / glass / door / base`，日本独栋另含 `secondarywall`。通用设备原构造的旧材质序号已显式映射至新角色，未仅改变槽位标签。

提取函数不自行隐藏部件，由集成脚本设置来源对象的可见性并验证 Object Info 求值。最终来源对象隐藏渲染和视图，独立检查场景以可见副本展示部件，避免来源堆积在生成预览中心。生成器只使用 Object Info 源，参数由 Geometry Nodes 求值，不引用外部 `.blend` 库，不依赖 Python 回调维持生成结果。

## 接口与检查边界

Closed attachment 是封闭基本体的集合，允许在真实安装接触处交叠，不通过全局 Merge 清除所有部件的接触面。Open wallpatch 是主体外皮模块，只允许声明的 perimeter 开边；不能直接当闭合装饰实例输出，也不能保留原完整墙片再叠加一个带窗墙片。

2026-10-07 独立 factory 进程提取检查：31 网格、124 锚点、4,684 三角形；29 个闭合装配的边界／非流形边为零，各连接组件体积为正，坐标有限、无退化面与孤立顶点。2 个墙片只有预期外围边界，其立面／玻璃面的法线实际测得朝 −Y。提取后不残留原型对象。检查不代表任意模块碰撞、跨配方搭配或实测精度已通过。

实际生成模型应另外检查参数范围、共墙、屋谷、门户与平台标高、核心部位开关、塔冠真实通孔、seed 复现与框格数量响应，不能用单个部件质量检查替代整体集成检查。

## 保存后集成检查

独立检查实现为 [validate_modular_pcg.py](../scripts/validate_modular_pcg.py)，仅在新后台进程中读取已保存审核文件，临时改变修改器参数及输出路由，不保存 `.blend`。首次审核检测到旧版本的 Random Value 字段无法直接作为 Transform Geometry 参数，引起五条无效连线与可选设备坍缩；规则修复常量 ID 后重新构建 V2，未降低几何检查标准。

V2 审核曾通过 331/331 项，审核文件检查前后 SHA-256 相同。31 个资产与锚点、六配方默认输出、低层声明范围的尺寸／单元／楼层组合两端、Details 关闭后的必要屋顶、实际入口面片数、Units 与 Floors 对实际几何的影响、Wing、六类 Seed 的变化／复现／主体不变均通过。高层实测最小和最大平面尺寸的 1／16 层完整几何，1／160 层主体端点，及默认值附近的真实框格重复数量变化。中间审核文件与报告已在 2026-10-07 整理时清理，当前保留的[正式验证报告](../../../../Data/261006-PCG/reports/261006-PCG.modular.validation.json)为 343/343 项通过。

上海弧切塔开启通口时主体 Euler 特征为 0，关闭时为 2；3 个孔内标高 × 3 个水平位置的射线对全部外观几何测试，开孔全部通过、闭孔全部命中。收分 0／0.96 时的开启通口主体也保持闭合，开孔最低收分由规则夹限。此报告是有边界的自动参数探测，不替代所有参数交叉组合、任意附件碰撞或建筑工程精度验收。最终正式文件的提升与旧场景精确保留另由集成脚本及其清单验证。
