# 第二批：固定框架与明显中层方案

后续主入口已完成[类型、风格与完整户型整合](building-pcg-type-style-integration.md)，12配方、11输入8输出、只保留两层种子。本文第二批References仍保持已接受的准确字节与独立接口；下文关于原PCG两层恢复入口的描述属于本阶段交付时状态。

2026-10-11，用户观察第一批恢复版中层差异明显，第二批变化较弱，授权先更新第二批 `references/261011-PCG-References.blend`。本文件记录新的适配方法与实施；正式交付状态以本轮交付凭据和独立重开报告为准。

## 方法和接口

旧第二批为了保留参考特征，固定了大量屋面和立面组成；中层多为窄幅尺寸、护栏或排列相位变化，翼深、院宽、塔体后退等变化又分配给独立框架种子。旧比较场景还同时改变三层种子，不能作为严格的中层对照。旧570项和45图认证属于三层版本。

新规则固定每种完整类型的基本域与主次关系，由一次中层抽样选择完整兼容结构组合，再按该组合解析表层。不能逐构件独立抽样、随机删除墙面，也不能仅增大檐、栏杆或饰线尺寸冒充结构类别变化。先确认真实结构类型，再建立可辨的中层方案、检查兼容性并以灰模验收，最后接入种子。

主组仍为 `PCG_Building_Batch2`，七基本输入为 `Building Type / Footprint Width / Footprint Depth / Floors / Floor Height / Roof Height / Units`，只开放 `Surface Seed / Structure Seed`，共9输入。无独立 `Frame Seed` 或整楼随机镜像；对象Transform决定街向。每类的固定比例随基本尺寸协调改变，类型切换不会自动替换尺寸，使用时复制对应Live样例。

八输出保留 `Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`。`Resolved State` 新增 `pcg2_structure_variant`，0/1/2对应下表。全部运行时求值为原生几何节点；Python仅用于一次构建、诊断和渲染，不生成室内。

| ID | 固定完整类型 | 中层0 | 中层1 | 中层2 |
|---:|---|---|---|---|
| 0 | 日式高低L庭院宅 | 薄单坡与浅檐廊 | 平顶露台、栏墙与密封入口 | 较高单坡、深檐与完整L连廊 |
| 1 | 英伦四翼院落公寓 | 连续环状坡顶 | 成组前后阁楼山墙 | 砖石屋顶露台与低矮角部屋面房 |
| 2 | 东亚裙房单塔 | 全高平整塔身 | 顶部两层退台 | 明显机房塔冠与成组水平遮阳 |
| 3 | 英伦双拼民房 | 双层凸窗与双前山墙 | 平整正面、共享寄栋与双门廊 | 一层凸窗斜盖与平整上层 |
| 4 | 日式L廊公寓 | 平顶与连续阳台 | 分段坡顶与连续阳台 | 顶层深檐与分离阳台 |
| 5 | 英伦现代板塔 | 各层全宽连续阳台 | 竖向成组阳台 | 每三层连续阳台带 |

屋面、门窗、饰件、支承和Hosts必须随同一中层方案同步。阁楼和屋面房为受支撑闭合外部构件；庭院和穿堂保持空。单塔顶部设备的真实承托面跟随退台/机房；板楼门窗覆盖域与阳台覆盖域一致。表层种子不能改变主体、必要结构或宿主几何。

## 展示和验收

`PCG_Batch2_Generation` 保留两列三行总览。`PCG_Batch2_Live_Houses / Live_Apartments / Live_Towers` 为米制样例；原固定原型与参考场景保留。旧 `Seed_Comparison` 更新为 `PCG_Batch2_Structure_Comparison`，按真实解析状态选择覆盖0/1/2的种子，并固定表层7；新增 `PCG_Batch2_Surface_Comparison`，固定中层7。每行共享比例和局部坐标基准，避免逐个自动缩放掩盖差异。

视觉验收必须实际查看材质和灰模行，确认常用观看距离能区分结构类别，检查檐、门廊、阳台、阁楼与屋顶设备的支承。几何指纹不同只证明发生变化，不能代替可辨性判断。前斜视仍可能遮挡背侧细节，不声明穷尽附件碰撞。

动态验收覆盖六默认、全部18个中层状态、表层组合隔离、有限额外种子、尺寸/层数响应、最小宽深组合、外壳单连通闭合、部件闭合正体积、宿主契约和通院/通廊/楼梯及屋顶支承采样。保存后新进程验收；正式文件使用准确通过检查和实际观察的候选字节，再独立重开确认。

## 接缝修复与状态保护

L露台入口最初改变了墙面单元外围的高度分段，在邻接标准层网格上产生T接缝。最终保持单元外围在标准层标高，只替换内部密封门凹面，并以受支撑门槛连接露台。L高低翼和双拼一层凸窗的精确Boolean前，将输入壳坐标归一到10µm网格以消除旋转产生的微小非共面，再使用原1e-5m焊接距离；不扩大焊接容差掩盖缺面。最终相关union状态有限默认及小/大尺寸探针重新确认无边界、非流形和零面积面。

保存后r2验收进一步发现双拼一层凸窗虽各自闭合，但默认状态仍保留三个外壳组件。仅检查非流形边和正体积不足以认证单体主体；主体还必须检验连通组件为1。最终在低凸窗的隐蔽blank接触域设置20mm实际体积重叠并同步侧面边界，使原生Boolean能删除共有内壁，不改变可见投影和框架尺寸；完整三态×默认/最小/最大尺寸九组合单壳复验通过。

r2另有30项对照参数记录失败来自JSON记录原始十进制常量、RNA实际保存为float32的精度差异。更新为记录真实RNA值，保持精确保存参数比较；没有放宽拓扑、连通或参数恢复验收。r2报告及观察记录保留为诊断，不能用于正式提升。

修改前标准同步助手和进程枚举确认无Blender编辑器，已保留独立恢复 `backups/261011-PCG_before-middle-v2_b438b420.blend`。候选只写 `reviews/`；正式提升前重新同步检查。原PCG、第一批References、Library及第二批固定原型网格/材质/父子关系均作为保护项。

旧模块保持原样，新增 [核心](../scripts/pcg_batch2_core_v2.py)、[房屋](../scripts/pcg_batch2_houses_v2.py)、[公寓](../scripts/pcg_batch2_apartments_v2.py)、[高楼](../scripts/pcg_batch2_towers_v2.py)。新核心给节点内部名称加稳定数字前缀，保留可读标签，避免大图建图时重复名称扫描；不改变求值规则。

实施脚本为 [候选更新](../scripts/update_pcg_batch2_middle.py)、[候选局部修复](../scripts/repair_pcg_batch2_middle.py)、[动态验收](../scripts/validate_pcg_batch2_middle.py)、[两层渲染](../scripts/render_pcg_batch2_middle.py)、[准确提升](../scripts/promote_pcg_batch2_middle.py)、[正式确认](../scripts/confirm_pcg_batch2_middle.py)。旧固定提升脚本只认证旧阶段，不用于覆盖本轮结果。

## 最终交付证据

已更新 [261011-PCG-References.blend](../../../../Data/261006-PCG/references/261011-PCG-References.blend)，准确SHA-256为 `0ebbc175c6694f9f5abceedc8f000133767cec07827e9b88eb89a185e27c9329`，与[候选r3](../../../../Data/261006-PCG/reviews/261011-PCG-middle-v2-r3.blend)逐字节一致。[独立恢复](../../../../Data/261006-PCG/backups/261011-PCG_before-middle-v2_b438b420.blend)保留原 `b438b4202a58262add0bc06e461ccce79d7291ea2752e8d712ee7b9a7bb1359a` 三层状态。第二批固定原型签名及原PCG、第一批References、Library保护字节通过核对。

| 证据 | 实际结果与范围 |
|---|---|
| [构建目录](../../../../Data/261006-PCG/catalogs/261011-PCG-middle-v2-r3.catalog.json)与[冻结源码](../../../../Data/261006-PCG/manifests/261011-PCG.middle-v2.source-snapshot.json) | 六类、9输入8输出、48实时对象；15个实现／依赖脚本准确哈希 |
| [保存后动态验收](../../../../Data/261006-PCG/reports/261011-PCG.middle-v2.validation-r3.json) | 1,214／1,214通过，0失败；18种中层及有限种子／尺寸／支承／空间／随机隔离检查 |
| [24图清单](../../../../Data/261006-PCG/previews/batch2-middle-v2-r3/views.json)与[实际观察](../../../../Data/261006-PCG/previews/batch2-middle-v2-r3/visual-review.json) | 六类×表层／中层×材质／灰模，三名类型审查者逐图重新观察最终r3，根agent补看代表图；每图准确SHA绑定 |
| [提升前同步](../../../../Data/261006-PCG/manifests/261011-PCG.middle-v2.preflight-final.json)与[交付凭据](../../../../Data/261006-PCG/manifests/261011-PCG.middle-v2.delivery.json) | 最新编辑器状态预检通过，候选、恢复、保护资产、报告、图像和冻结源码核对后复制准确字节 |
| [独立正式重开](../../../../Data/261006-PCG/reports/261011-PCG.middle-v2.formal-confirmation.json) | 138／138通过，0失败，只读；确认准确字节、固定原型、9输入、默认及隔离场景、48对象保存参数、恢复和证据 |
| [活动目录](../../../../Data/261006-PCG/catalogs/261011-PCG.middle-v2.catalog.json)与[生命周期](../../../../Data/261006-PCG/catalogs/lifecycle.json) | 第二批固定框架两层为活动版本，原PCG日常入口继续为两层恢复版；旧三层目录仅作历史 |

正式重开不重复准确同字节候选已通过的1,214项动态求值；两份报告分别说明动态和最终静态范围。24幅前上角比较清楚显示屋面／凸窗／阳台组织／塔冠三态，可见附件无明显悬空或严重互穿；背廊、外梯和隐蔽连接未宣称完整视觉观察，以独立空间探针补充。认证不涵盖全部种子、连续参数组合、任意碰撞对或工程交通。

建议先看 `PCG_Batch2_Structure_Comparison`，确认每类三个大尺度中层方案，再看 `PCG_Batch2_Surface_Comparison` 的部位表达。用于生成资产时复制对应Live场景米制样例。旧r2失败验收和观察报告保留作诊断，本轮没有删除历史文件。
