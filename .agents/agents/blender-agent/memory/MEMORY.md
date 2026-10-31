# Blender Memory Index — Lab-B

按任务加载事实，不要求读取全部文件。库存和环境观察只代表记录日期。

- [三层正式版／原版对照与曲线范围](../references/pcg-plants/reference-compare-v5.md)：2026-10-26 6b607bc3正式版，基于用户1fe4a2a6。四案例恢复原叶网格/UV/法线，手绘独立库保6/12/3；手绘实际修改器栈按用户再次删作者modifier的输入保留，纠正stale manifest。直接从9913811c真原RARA一次Append八mesh+风方向/主光，四scene frame480，driver辅助hide_set且不exclude，281独立＋45重开通过。左PCG右原版按测量根同尺度平移，对照独立collection不入产品；材质颜色/独立Smooth/Density20/FloatCurve保留，8对照图。用户最新仅要求曲线层大致符合：主干走势、分叉与枝方向长度，不追求surface/foliage精确相同。RAM采样诊断4→12改善有限，只供参考；未改保存的曲线或表面。前[材质修订](../references/pcg-plants/ui-material-v4.md)保留历史，当前恢复副本与正式同字节、GUI已重载。

- [曲线修改器点密度](../references/pcg-plants/unified-curve-modifier-density-20261025.md)：2026-10-25按用户最终要求在Curve Generator开放Curve Segments per Unit（Float默认4、0–128，每世界单位段数），独立于Surface Quality；16个程序修改器／4个克隆root，仅末端采样，内部65点Reference与旧引擎数值一致，17个Surface参数保持。默认7865→589点（77/175/147/190）、仍3986面。插值旧nativeM后按旧L/u求物理R，再以新弦长/u重编码M；降点是近似。Apply脚本v3只冻结当前结果，无配置／不采样，已冻结Curve重跑不改；调密度先Restore再调修改器。106项独立＋47正式读回通过，实际Apply点／M／Surface零差，代表PNG同字节，低密度1接枝近似已观察。同一blend原位更新70a8b9bc...，恢复同字节，旧b987来源／脚本归档保留。旧脚本v2密度68项仅历史，不再按脚本顶部设段数。

- [直接运行曲线转换脚本（历史首版）](../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/tools/README.md)：2026-10-25用户要求跳过N栏，补自包含Apply_Editable_Curve.py／Restore_Program_Curve.py；选中Curve或Surface后Text Editor Alt+P。旧55项验证完整975点快照、同Object／Radius／Surface零差、恢复保作者编辑及阻断repo imports；当时只补脚本未改b987文件。当前以顶部曲线修改器密度修订及v3为准，工具也已嵌入70a8成品。

- [世界密度与原位应用](../references/pcg-plants/unified-density-freeze-20261025.md)：2026-10-25同一PCG-Unified-Curves.blend原位升级，b9875a64...。Quality=Float每世界单位段数，Count=max(2,ceil(LworldQ)+1)，周向Radial默认8；旧默认495858面→新Q4共3986面，Q0共1210面但极粗直线近似。原生Curve Apply限制已复现，Mesh往返会令Radius全1；新增freeze_curve_in_place／Apply as Editable Curve，保同Object/975点Radius/Surface引用/父矩阵，共享data不改、后置modifier不双烘焙，hidden完整ProgramBackup供Restore切回且作者编辑保留。61／61增量＋35正式读回，curve图／用户值守恒，冻结前后Surface与渲染零差，密度图已看；不重跑／累加旧265。旧643b86cf快照和源码归档保留，Quality由OpenCode短任务制作并修API，未放弃分离与导出。

- [单Curve与六参数共用工作流](../references/pcg-plants/unified-curves-v1.md)：2026-10-24按已批准计划交付PCG-Unified-Curves.blend，643b86cf...；四树121轴原生新图仅Trunk／Branch各Seed＋Strength，共用Surface两随机，旧模式不在活动图。手绘7条合为一个多样条Curve；原生Radius为倍率真值，.025Lworld×(1-.92u)参考仅算一次，递归cap=.8／表面±10%。程序按worldLength重编码M保基础半径，冻结作者源保M、长度编辑联动粗细。导出前表面随机未应用，独立POLY副本／原生Bezier复制、完整shear冻结框架、源参考噪声、内嵌导出切换恢复按钮。265／265独立、246读取＋31正式读回；代表33轴无编辑回接mesh／半径零差，原两版及SmoothNormal保持，正侧和种子图已看。OpenCode制作快照reader，Codex其余实现修正；固定拓扑、独立封口，无叶／龄／叉口融合。

- [SDS 程序化纹理正式版](../references/pcg-textures/sds-texture-library-final.md)：2026-10-25 收口为唯一正式入口 `Data/261018-PCG-Textures/SDS-Texture-Library/SDS-Texture-Library.blend`（419,608 bytes，SHA256 `030f4bd1...80c9a3b`，154/154 PASS）。四材质、九组、503 组内节点，Common 63/107 且无精确重复/无图像纹理；v1/v2 已归档。`SDS_Building_Case` 为 .12 Georgian Terrace 的静态 evaluated 副本（7,612 顶点/5,679 面、15 槽、1.8 m box UV、无修改器），保留 polygon 材质索引；屋顶按源暗蓝灰非金属语义改为案例专用交错板岩瓦，深/浅金属统一为无锈蚀清洁金属，库内 `SDS_T3_RustMetalWall` 仍保留；源 `261006-PCG.blend` 哈希未变。新建材质时按类型补 Principled/Output，避免 Blender 5.2 默认节点名差异。

- [SDS 纹理库 v2（Common 去重）](../references/pcg-textures/sds-texture-library-v2.md)：2026-10-24 在 `Data/261018-PCG-Textures/SDS-Texture-Library-v2/` 交付 v1 的优化派生版，v1 原样保留。只重写 `SDS_IMG_Common`：共享五条中心化信号、折叠 Fine Streak AO、等价乘加融合为 MULTIPLY_ADD；公开九组/四材质/接口/生成器参数不变。Common 79→63 节点、124→107 连线，总组内 519→503，精确重复组 3→0。独立重开 164/164 PASS；预览平均差 6.69e-9、超 1/255 像素 0；四材质六通道 24/24，BaseColor/Roughness/Metallic 逐位相同，Height/Normal/AO 仅浮点误差（最大 1.49e-6）。EEVEE 温渲染 0.594038→0.590290 s，属噪声，不能宣称显著性能提升。v2 已归档，曾为优化入口，后续从唯一正式版派生纹理；优先审计 Wood 采样、Rust 零接缝和 Common 子组。

- [SDS 正式纹理库 v1](../references/pcg-textures/sds-texture-library-v1.md)：2026-10-24 将已验收 v3 按字节提升为 `Data/261018-PCG-Textures/SDS-Texture-Library-v1/`，正式 `.blend` 与预览保持 v3 哈希；四材质（唯一 BlanksInRow、原创 RustMetalWall、WoodSquareFloor、GrayBrickWall）、九组、519 组内节点，四生成器各复用一次 `SDS_IMG_Common`，无图像纹理。独立重开 117/117 PASS；`.blend` SHA256 `98796592c96750b4a47788c88d268f56747c3d2957da447d86d2141c453fd375`，预览 `c8148d...`。适用于建筑硬表面 UV 平铺 PBR，不是通用有机/体积方案；主要差距仍是 SDS 邻域采样近似，Wood 的 BaseColor/Roughness、Blanks 的 Height 低端和灰砖破损最值得继续改。优化先审计 Wood 与 Common，再移除 Rust 零接缝分支并降低不可见 octave；实时优先烘焙 atlas/LOD，当前无正式 GPU 基准。

- [SDS v3 纹理模板](../references/pcg-textures/sds-texture-template-v3.md)：2026-10-24将 v3 收口为唯一 `SDS_T3_BlanksInRow`，移除 `_A/_B` 种子变体，并以原创 `SDS_T3_RustMetalWall` 填补第二面板。四生成器继续共用 `SDS_IMG_Common`，共九组、四材质、四面预览；锈层改为带种子的连续多尺度随机，修掉初版离散方块。103/103 项验证通过，预览实际查看，A/B 十二通道重渲染与比较通过；锈蚀金属无 SDS 源图，不做像素等价判断。

- [宏观整体主干随机](../references/pcg-plants/macro-trunk-random-v1.md)：2026-10-24在实验v2原位升级，整树共用四点Master，主导链蒙德0→3／枫丹0／银杏0→3／沉玉0→21，cut后侧尾proper transport。首枝只在已有前缀容量内单调重映射，source-u查实测半径／final-u查表面起伏，117非根轴保留递归cap。Macro0精确旁路，Live蒙德6／8保持，四个PCGM_MacroLab三seed.8固定65／32。七项宏观输入展开，旧4vec折叠。219主QA＋48补充、15项纯UI独立桥接、正式路径34项通过；60原Mesh与72含Lab的桥接精确保留。正侧图已逐张看，部分seed仍相似，0到小正V有单cubic近似跳变；参数非物种统计，不新增拓扑/融合。最终aee22a4c...，after-macro同字节恢复。宏观作者Codex，手绘另由OpenCode制作。

- [三层世界空间手绘曲线](../references/pcg-plants/handdrawn-curves-v1.md)：2026-10-24用户纠正后原位升级handdrawn：Trunk／Scaffold／Branch三个Curve物体，各支持任意多开放样条，无固定槽。Source ORIGINAL局部曲线经完整世界矩阵后重采样／父查询／扫掠，输出最终InverseHost；source/host父级剪切、非均匀/负缩放保持world位置和圆截面。子根按上一层最近EDGE端点投影插值最终父radius，SearchDistance=.15世界单位内仅cap半径，不移动位置；空父层独立保留，不跨层回退。旧7轴迁移1/4/2条POLY、455源点world误差0，默认NativeRadius倍率保留profile。60项独立／37probe、最终读回20项、源线/表面/宿主TRS六格已实际观察。核心OpenCode+Codex修正集成；成品6e01a940...，after-world-levels恢复同字节。旧708838af快照/52项8槽证据与Legacy曲线/组/SmoothNormal保留，接枝仍独立封口，无叶/龄。

- [贝塞尔拟合／木部随机实验](../references/pcg-plants/bezier-fit-random-v1.md)：2026-10-24继续原位升级实验v2，不新增正式版本。121条资产轴稳健拟合固定端点单cubic；3赤松／3橡树派生33点拟合可切换到根两个手柄，银杏仅资产回退，不把片段当树高。Fitted默认不叠S，旧手动四点S=.08保留。Control Seed/Variation按稳定配方轴ID扰动手柄和末端，Root/Branch Strength独立，起点锚定；Surface Seed/Variation/Scale仅低频沿轴半径，.88–1.12范围、端点渐隐，不移动中心线或生成周向树皮。Live默认两随机0，四个9件RandomLab低强度.15/.1，蒙德6/8及Frame保留，对照65/32。共享ControlRandom与SurfaceRadiusRandom小组，父挂点最终半径约束在surface之后，globalScale仅一次；117非根轴全覆盖。独立611项、101状态2970次父子半径观测零违规；24原MESH手动零随机坐标/拓扑/UV/矩阵exact。来源图及3板实际观察，松类差异保守，单cubic有明确误差、非完整还原。个人SmoothNormal和生产主线/外部PCGFlower保护，独立封口叉口未融合，叶/龄未接入。此前226项及6446基线恢复保留，当前证据reports/fit-random-v1。

- [数据原型树干随机](../references/pcg-plants/trunk-prototypes-v1.md)：2026-10-21启动、10-23完成v2；Auto为配方原型＋整树相关变化，3赤松TLS／3橡树QSM，银杏资产骨干。固定Prototype菜单；旧五形态／Reference、零强度原结构、三层Seed与Growth保留。原生C1共用Deform，侧尾保留；v2端点保持映射防叉点合并，逐层挂点／前沿可读，4个固定原型场景＋六种子对照；场景copy显式fake user后重开确认。7组／9顶层、个人Smooth Normal及蒙德Seed22三层强度1延续。数据115项、独立614项通过，96对同机位与固定原型有限观察；新版轮廓比旧Auto收敛，松原型差异小，不能宣称同质化已解决。本轮不扩分枝拓扑或修接枝表面。

- [植被节点模块化](../references/pcg-plants/plant-modules-v1.md)：2026-10-21四树各7个实际阶段、顶层9节点，木部和叶冠共享Deform，外接口／菜单／用户调参保持。340项独立检查、312对公开输出快照的几何／属性／UV／材质／法线一致。PCG-Plants-Modules-v1由用户dirty会话独立copy升级，原v3和GUI不覆盖，旧九模块按SHA归档。[表面诊断](../references/pcg-plants/wood-surface-diagnosis-v1.md)确认已用curve→mesh再重定位实测截面，非平面测量半径与独立封口轴造成凸起，SourceProfile0不是修复；先正交截面与接枝，再仅木部细分。[数据计划](../references/pcg-plants/trunk-data-customization-plan.md)按物种／情境原型相关抽样，已取1棵赤松stem-only TLS小样，尚未清洗拟合或校准随机。

- [主干形态随机增强](../references/pcg-plants/trunk-forms-v1.md)：2026-10-20处理树干同质化；PCG-Trunk-Forms-v3新增Auto／直立／偏斜／S弯／低叉／高叉及Reference，改变主叉挂点、裸干比例、连续曲率和锥度，后代枝叶与成长时间线共同跟随。松类限制为单主导干形态。几何v2的401项定向＋562项成长回归通过，同机位12种子实际观察；v3仅修复四个六树比较场景相机，独立签名复用证据。通常强度0.3–0.6，0.8为极端比较。仍沿用测量分枝容量，无新增拓扑；旧成长源码九模块按SHA归档。

- [成长与三层随机](../references/pcg-plants/growth-v1.md)：2026-10-19用户确认分层方案实施；PCG-Growth-v2在四树逆向上增加主干延续／骨干／细枝／语义冠团，三层Seed＋Variation和容量内Growth，39／49／54／53冠团、独立结构与叶部调试。562项／280快照通过，40图已实际观察；源成树基线保持，幼冠为推导阶段，新增分枝拓扑／实际年份／老化未实现。

- [四树资产逆向生成器](../references/pcg-plants/reverse-assets-v1.md)：2026-10-19依用户要求转建筑式逆向路线；PCG-Reverse-v2以已确认蒙德／枫丹松／银杏／沉玉B提取曲线、12点截面与小叶片家族，原生GN默认还原布局，变异默认0。263项／152快照及九方向比较，整体IoU99.54%–99.80%、木部91.57%–94.82%；蒙德主叉局部仍近似。独立叶部调试、统一纯色和个人Smooth Normal保留，未加入树龄；旧生成器／来源不覆盖。

- [植被双生成器首版](../references/pcg-plants/generators-v1.md)：2026-10-18用户确认RARA还原后进入树结构＋叶纹理生成器；PCG-Generators-v3为夏栎／云杉原生GN、程序四格叶图、两种载体与独立调试，个人Smooth Normal保留。346项／64快照及17图有限观察，树龄下一阶段；旧赤松与Trees-v2及还原基线保持。

- [PCG 第6步正式交付](../references/pcg/finalization-step6.md)：2026-10-17来源包冻结、四场景精简主文件与两批研究文件正式切换，分别独立重开；当前 [current.py](../scripts/pcg/pipeline/current.py)＋registry v3，无历史转发。全量仅跑新候选152例，保存后确认复用已接受矩阵。源码包243件、60个旧工具退出活动目录。下方各阶段的“当前／下一步”均指当时记录日期，日常从[工作流](../workflows/building-pcg-development.md)进入。

- [PCG 当前研发入口](../workflows/building-pcg-development.md)：2026-10-16新增按变更验证与几何优先验收两个项目 skill；日常按受影响依赖选择检查，视觉按外观风险和最终代表样本触发。历史资料分批归档，路径映射与恢复见[归档说明](../../../../Data/261006-PCG/archives/README.md)。正式资产及三份模块化候选未变，跨运行缓存／自动投影比较尚未实现；旧阶段工具和下列记录按需查询。

- [12配方与三文件装配](../references/pcg/all-recipes-step5.md)：2026-10-16第5步迁移其余八套；统一注册表和原生八阶段、分类直接路由、三份新候选及独立恢复。当前[开发v4](../scripts/pcg/pipeline/develop_v4.py)，正式文件保持；下一步不可变来源包、发布切换与性能／瘦身／归档。
- [四类真实解耦试点完成（历史）](../references/pcg/real-pilots-step4.md)：2026-10-14双拼／联排／L形公寓／板塔全部完成原生八阶段；新两项97,101项独立检查与各十二对前后图通过。当前[开发v3](../scripts/pcg/pipeline/develop_v3.py)，正式12配方尚未切换；后续迁移其余配方并装配发布。
- [第4步联排与跨批契约](../references/pcg/terrace-step4.md)：联排八阶段候选、安装原点与真实开口引用；61组独立用例／四对图通过。该项原v2入口与证据按准确Git提交保留；当前统一入口见上方v3。
- [建筑研发第3步](../references/pcg/semi-pilot-step3.md)：2026-10-13英伦双拼真实八阶段试点，36组八输出等价、6,955项独立验收与六对实际观察通过；最终候选和恢复位于refactor-step3，正式12配方未切换。当前[开发入口](../scripts/pcg/pipeline/develop.py)；下一步联排、L公寓、高楼的跨配方契约验证。
- [任务路由](global-route.md)：当前项目内部角色选择。
- [Project Context](project-context.md)：项目身份、资产和历史环境。
- [Blender MCP Connection](blender-mcp-connection.md)：协议、bridge 和多实例目标确认。
- [Style Shader Node Group](style-shader-node-group.md)：NPR 节点接口和使用方式。
- [Blend File Structure](blend-file-structure.md)：记录日期的场景库存。
- [Dense Voronoi Fill](dense-voronoi-fill.md)：几何节点结构、指标和 API 陷阱。
- [Building PCG](building-pcg.md)：2026-10-11主文件已完成[类型、风格与完整户型整合](../references/building-pcg-type-style-integration.md)，`PCG_Building_Typologies / PCG_Typology_Overview`，12配方、11输入8输出、72统一对象、20场景；6,945项动态、8图实际观察、115项正式重开通过。Type/Style原生菜单＋本族显式Typology，只保留Surface/Structure两种子；保留两批源引擎、原54高级对照、两份References和Library。[两层恢复](../references/building-pcg-two-layer-restoration.md)的785／24／116属此前准确字节，见before-type-style恢复；[框架实施](../references/building-pcg-frame-implementation.md)和[框架方案](../references/building-pcg-framework-randomization-plan.md)仅属历史实验，来源及契约见[规范化研究](../references/building-pcg-standardization.md)、[部件契约](../references/building-pcg-parts.md)、[原型交接](../references/building-pcg-reference-studies.md)。
- [第二批固定框架与明显中层方案](../references/building-pcg-batch2-middle-v2.md)：第二批References已正式更新，`PCG_Building_Batch2` 六类各三套完整兼容中层，取消独立Frame Seed，七基本＋Surface/Structure两种子、9输入8输出；两个隔离比较场景、48实时对象，准确r3动态1,214项、24图实际观察与正式新进程138项确认通过。[交付／恢复凭据](../../../../Data/261006-PCG/manifests/261011-PCG.middle-v2.delivery.json)绑定准确字节及保护状态，简明事实见[Building PCG](building-pcg.md#2026-10-11-第二批固定框架与明显中层方案交付)；[原型与旧适配研究](../references/building-pcg-batch2-reference-studies.md)保留来源，旧三层570项／45图／464项仅属b438历史阶段。
- [Design Decisions](design-decisions.md)：历史设计记录，保留原叙述。
- [User Preferences](user-preferences.md)：用户流程偏好和本机环境观察。

- [稀疏曲线拟合](../references/pcg-plants/sparse-curves-v6.md)：四案例按原截面重拟合，121轴95条仅两锚点；控制点Radius为物理基础半径，输出仍为倍率。沉玉六处定向连接修正；158项独立检查与45项正式重开通过，独立管段未焊接。

- [叶簇与枝条关系研究](../references/pcg-plants/foliage-branch-relationship-research-20261027.md)：四案例只读统计与树种资料；枫丹松叶载体主轴多与推定枝切线平行，随机仍缺少图案连接点约束。枝根粗筛待逐轴验证；本轮没有修改节点或 `.blend`。

- [枝根连接与独立叶簇物体](../references/pcg-plants/branch-cluster-object-20261029.md)：正式版 Cluster 当前仅 Quad、双交叉、三交叉、三菱形，Foliage 支持案例或自定义对象；默认保留案例／手绘。程序枝根改善，Surface 0／1及个别随机组合仍有缺口，管段未焊接；本次兼容性186项、模式96项和重开45项通过。[其他结构评估](../references/pcg-plants/foliage-structure-review-20261029.md)仅研究。

体系决策见 [Maintainer Memory](../../maintainer-agent/memory/MEMORY.md)；迁移见 [2026-10-06](../../maintainer-agent/memory/2026-10-06-agent-neutral-migration.md)。
