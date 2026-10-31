# Blender scripts

这些脚本是任意 agent 可使用的共享实现；旧 `.claude/scripts/*.py` 仅通过 `runpy` 转发，兼容既有 CLI 和模块导入。修改此目录的正文，勿在兼容入口复制实现。

## 运行配置

`blender_runtime.py` 从自身路径向上查找同时包含 `AGENTS.md` 与 `.agents/` 的项目根，不依赖 agent 客户端或当前工作目录。

| 配置 | 默认与覆盖 |
|---|---|
| 目标 `.blend` | 项目根 `Library.blend`；`BLENDER_FILE` 或脚本的 `--target` 覆盖，相对路径按项目根解析 |
| Blender 可执行文件 | `BLENDER_EXE`、PATH 中的 `blender`、Windows 注册表中的安装记录；后台脚本也可用 `--blender` |
| MCP 地址 | `BLENDER_HOST=127.0.0.1`、`BLENDER_PORT=9876`；TCP 脚本支持 `--host` 与 `--port` |

客户端 `.mcp.json` 的环境配置只影响该 MCP 进程。直接运行 Python 脚本时，请在自己的终端设置同名环境变量。可执行文件未找到时返回明确错误，不猜测机器路径。

## 脚本索引与副作用

建筑PCG日常研发从[统一工作流](../workflows/building-pcg-development.md)与[PCG工具目录](pcg/README.md)进入。第2步已提供独立公共工具、契约、统一pipeline与小型原生GN实验；生产配方尚未迁移。下方旧脚本表用于追溯历史发布，冻结实现与第1步证据保持原始字节。

| 脚本 | 运行环境 | 行为及写入影响 |
|---|---|---|
| `connect_blender.py` | 普通 Python | 检查本地进程与 MCP，读取场景名；不修改或保存场景 |
| `read_scene.py` | 普通 Python，启动后台 Blender | 读取指定文件；不保存，支持 `[blend_path]`、`--target`、`--json` |
| `append_node_group.py` | 普通 Python，启动后台 Blender | 追加节点组并保存目标 `.blend`；支持 `--source`、`--group`、`--rename`、`--target` |
| `pre_op_save.py` | 普通 Python，通过 MCP | 查询 GUI 当前文件，目标相同时可能保存用户的未保存改动；确认本地无 Blender 进程、同文件干净或保存成功才允许后台继续；连接的是不同文件、状态未知或保存未确认时退出 1 |
| `mcp_send.py` | 普通 Python，通过 MCP | 在实时 GUI 中执行输入脚本；本项目旧路径薄壳自动解析为共享脚本正文，脚本自行 `import bpy`，副作用由脚本决定 |
| `layout_node_tree.py` | Blender Python，或导入辅助模块 | 修改节点布局；不主动保存；导入后调用 `layout_tree(ng)` |
| `add_subsurf_apply.py` | GUI Text Editor 或 MCP | 对选中网格添加、置顶并应用细分；直接修改网格，不主动保存 |
| `bind_surface_deform.py` | GUI Text Editor 或 MCP | 对选中衣服设置表面形变绑定，活动物体为身体；修改修改器，不主动保存 |
| `clear_armature_binding.py` | GUI Text Editor 或 MCP | 删除选中对象的 Armature 修改器与全部顶点组；不主动保存 |
| `build_voronoi_fill.py` | Blender Python | 创建节点组；默认 `MODE=DRY` 不保存，`MODE=LIB` 还创建容器并保存当前文件 |
| `dry_run_voronoi_fill.py` | 后台 Blender Python，临时空场景，需 NumPy | 创建并评估测试节点与对象，不保存；依赖同目录 builder，不在用户的实时 GUI 中运行 |
| `build_building_pcg.py` | 后台 Blender Python，独立 factory 场景 | 新建建筑 PCG 节点组、模块、三种预设并保存新的 `Data/*.blend`；拒绝交互模式、已打开文件和已有目标 |
| `validate_building_pcg.py` | 后台 Blender Python，独立打开目标 | 验证闭合外壳、规则选择、参数边界及种子复现；只写指定 JSON 报告，恢复内存参数，不保存 `.blend` |
| `render_building_pcg.py` | 后台 Blender Python，独立打开目标 | 用 Eevee 输出总览和三种预设 PNG；仅修改内存中的相机与渲染可见性，不保存 `.blend` |
| `expand_building_pcg.py` | 后台 Blender Python，已同步基线文件 | 保留原场景，新增六个地域样板、实时细节规则、目录和说明；保存指定 `Data/` 文件；拒绝重复初次安装，显式修复保留节点快照 |
| `building_detail_assets.py` | Blender Python 辅助模块 | `MeshBuilder` 与设备/门廊/梯段等封闭部件；函数调用时创建数据，不主动保存文件 |
| `validate_building_expansion.py` | 后台 Blender Python，独立打开目标 | 102 项外壳/附件/角色/梯段/种子/容量验证；只写 JSON，不保存 `.blend` |
| `render_building_expansion.py` | 后台 Blender Python，独立打开目标 | 输出六个全景、总览和初始 32px/m 局部视图；只写 PNG/视图 JSON，不保存 `.blend` |
| `fetch_architecture_reference.py` | 普通 Python | 下载、Hash 记录和允许格式的安全解包；只写新隔离目录，不执行下载代码 |
| `inspect_architecture_reference.py` | 后台 Blender Python，独立打开候选或导入 GLB | 实测原始及临时位置合并拓扑、材质/图像/Hash，输出材质与灰模；不保存/修复源模型 |
| `reference_br_terrace.py / reference_br_cottage.py / reference_ea_houses.py` | Blender Python 辅助模块 | 创建原创地域外观研究部位；调用时创建数据，不打开或保存文件 |
| `build_architecture_references.py` | 后台 Blender Python，独立 factory 场景 | 创建四参考集合、来源文本、相机与目录；仅保存新的 Data 文件及独立恢复副本，拒绝已有目标 |
| `reference_br_tower.py / reference_ea_tower.py` | Blender Python 辅助模块 | 原创建模Centre Point与上海环球金融中心；模块不打开／保存文件 |
| `build_batch2_references.py` | 后台 Blender Python，独立 factory 场景 | 新建六种固定完整类型、三米制场景和展示实例总览；核对保护资产Hash，保存全新审核文件，拒绝覆盖 |
| `reference_batch2_houses.py / reference_batch2_apartments.py / reference_batch2_towers.py` | Blender Python 辅助模块 | 第二批民房／公寓／高楼各两类原创外观配方；含真实开口、庭院／通道及语义部位，只创建数据、不保存文件 |
| `validate_batch2_references.py` | 后台 Blender Python，独立重开第二批 | 闭合／连通／正体积、部位／来源／单位／展示缩放及全模型BVH有限空间验证；只写JSON，不保存blend |
| `render_batch2_references.py` | 后台 Blender Python，独立重开第二批 | 六类正背材质／灰模、三个试点俯视和四总览，共38PNG；只写PNG／JSON，不保存blend |
| `pcg_batch2_core.py / pcg_batch2_houses.py / pcg_batch2_apartments.py / pcg_batch2_towers.py` | Blender Python辅助模块，历史三层版本 | 旧第二批六个独立完整类型的实时GN、语义边界/重复/三层种子；不打开或保存文件，无运行时handler；不用于本轮固定框架两层更新 |
| `integrate_pcg_batch2.py` | 后台Blender Python，历史三层初装 | 保留固定原型网格，拉大展示间距，新增旧10输入/8输出主组和米制/种子展示；仅保存全新reviews候选和目录/凭据 |
| `validate_pcg_batch2.py` | 后台Blender Python，历史三层验收 | 六默认、多输出闭合/朝向/材质、有限分层及组合种子、尺寸/层数响应和院洞/穿堂/支承；只写JSON，不保存blend；部分只读辅助函数被新验收复用 |
| `render_pcg_batch2.py` | 后台Blender Python，历史三层渲染 | 正背材质/灰模、固定原型与实时对照、三层同时变化种子行和疏排总览；只写PNG/JSON，不保存blend |
| `promote_pcg_batch2.py` | 宿主Python，历史三层固定提升 | 核对旧精确r3、独立恢复、冻结源码、570项报告和45图实际观察；仅认证旧阶段，不能用于覆盖本轮两层结果 |
| `confirm_pcg_batch2.py` | 后台Blender Python，历史三层正式确认 | 只读确认旧准确字节/证据、固定原型、10场景、六配方、10输入/8输出和30实时对象全部参数；只写正式确认JSON |
| `pcg_batch2_core_v2.py / pcg_batch2_houses_v2.py / pcg_batch2_apartments_v2.py / pcg_batch2_towers_v2.py` | Blender Python辅助模块，固定框架两层版本 | 六完整类型各三态中层组合、9输入/8输出、无Frame Seed；原生GN重复/选择和匹配宿主，仅构建时创建数据，不保存blend |
| `update_pcg_batch2_middle.py` | 后台Blender Python，已同步第二批输入 | 保留固定原型与Live参数，更新同名两层主组和两个隔离对照场景；核对本轮同步/恢复Hash，仅保存全新reviews候选及目录/构建凭据 |
| `repair_pcg_batch2_middle.py` | 后台Blender Python，准确前一候选 | 本轮双拼局部连接修复与对照真实RNA参数记录；其余五配方/固定原型保持，仅保存新的reviews候选，拒绝覆盖正式文件 |
| `validate_pcg_batch2_middle.py` | 后台Blender Python，独立重开准确候选 | 六默认、全部18中层状态、表层隔离、有限种子、尺寸/层数及最小组合、单壳连通/闭合正体积、宿主/净空支承；只写JSON，不保存blend |
| `render_pcg_batch2_middle.py` | 后台Blender Python，独立重开准确候选 | 每类表层/中层独立行，各含材质/灰模，共24PNG；按真实状态选三态，共同比例与局部基准；只写PNG/JSON，不保存blend |
| `promote_pcg_batch2_middle.py` | 宿主Python，准确候选提升，执行即写入 | 核对本轮目录、完整动态报告、24图实际观察、图像/冻结源码/保护Hash与最新同步；原子提升准确字节到第二批参考并写活动目录/交付凭据 |
| `confirm_pcg_batch2_middle.py` | 后台Blender Python，独立重开正式第二批 | 只读确认准确字节、恢复/证据、固定原型、9输入、无Frame Seed、两个隔离场景及全部实时对象保存参数；只写正式确认JSON |
| `restore_pcg_two_layers.py` | 后台Blender Python，精确60a4历史基线 | 新增9输入两层日常包装，6默认的8输出与历史等价，保留54结构对照；仅写全新候选与构建凭据 |
| `validate_pcg_two_layers.py` | 后台Blender Python，独立重开候选 | 包装/历史输出等价、两层各7有限种子、几何与宿主保持、尺寸/层数响应及保护Hash；只写新的JSON报告 |
| `render_pcg_two_layers.py` | 后台Blender Python，准确候选Hash | 实际采样选择表层几何/中层状态，24张独立层材质/灰模对照；同类型共同比例，只写PNG/JSON |
| `confirm_pcg_two_layers.py` | 后台Blender Python，独立重开原PCG正式目标 | 准确候选/恢复/证据、9输入8输出、无框架随机、六米制样例参数和54历史对照；只写正式确认JSON |
| `pcg_type_style.py` | Blender Python辅助模块 | 稳定12配方目录、原生Type/Style菜单与局部Typology边界处理；分类选择完整规则，沿用两源引擎和宿主语义；仅构建时创建节点，不保存blend |
| `integrate_pcg_type_style.py` | 后台Blender Python，已同步主PCG基线 | Append第二批实时规则／依赖并迁移原6＋导入42对象，新增12米制分类和12总览样例；保留历史资产，仅保存新reviews候选与目录 |
| `polish_pcg_type_style.py` | 后台Blender Python，准确前一候选 | 核对资产和真实参数，调整默认分类总览、活动样例及视图范围；只写新候选与目录，不保存正式目标 |
| `validate_pcg_type_style.py` | 后台Blender Python，独立重开准确候选 | 类型／风格／配方路由、局部边界fallback、源引擎多输出几何与语义等价、参数／两seed响应及原／导入资产精确保留；只写JSON，不保存blend |
| `render_pcg_type_style.py` | 后台Blender Python，独立重开准确候选 | 核对12保存样例，输出三类型行＋分类总览的材质／灰模，共8PNG和准确Hash视图清单；只写PNG／JSON，不保存blend |
| `promote_pcg_type_style.py` | 宿主Python，准确候选提升，执行即写入 | 核对完整验收、8图实际观察、图像／源码／恢复／保护Hash与最新同步；原子复制准确候选至主PCG，写活动目录和交付凭据 |
| `confirm_pcg_type_style.py` | 后台Blender Python，独立重开正式主PCG | 只读核对准确字节、11输入8输出、72对象保存参数、默认总览与保存视图、两源引擎／历史资产／导入依赖及全部证据；只写正式确认JSON |
| `extend_architecture_references.py` | 后台 Blender Python，已打开参考文件 | 核对输入Hash，保留四原型，新增两塔与米制／等高场景；只保存新的审核文件，拒绝覆盖输入／已有输出 |
| `validate_architecture_references.py` | 后台 Blender Python，独立打开参考文件 | 四原型基础审计；`--expect-towers`检查六原型、实际框格／收腰柱／通口射线，`--baseline-manifest`精确保留校验；仅写JSON |
| `render_architecture_references.py` | 后台 Blender Python，独立打开参考文件 | 按`--scene`输出低层／高层／等高对照材质与灰模；仅写PNG/视图JSON，材质与高层背视补光限后台内存 |
| `extract_pcg_parts.py` | Blender Python 辅助模块 | 从六原型只读 Append/提取或明确重建 31 件米制资产、124 锚点及来源目录；不保存文件 |
| `pcg_lowrise_profiles.py / pcg_tower_profiles.py` | Blender Python 辅助模块 | 六种实时 Geometry Nodes 配方；连续主体边界与语义变形/重复，无 Python handler，不保存文件 |
| `integrate_modular_pcg.py` | 后台 Blender Python，已同步原PCG | 核对输入Hash、精确保留既有72对象/29组/38材质；保存新的审核文件与模块目录，拒绝覆盖输入；`--verify-legacy`只读比对 |
| `validate_modular_pcg.py` | 后台 Blender Python，独立打开保存结果 | 部件/锚点、六配方参数、种子、共墙、附翼与真实通口检查；仅写 JSON，不保存 `.blend` |
| `render_modular_pcg.py` | 后台 Blender Python，独立打开保存结果 | 六材质/灰模/参数变例、等高总览与部件库；仅写 PNG/JSON，不保存 `.blend` |
| `pcg_standard_parts.py` | Blender Python辅助模块 | 创建33件／13族原创闭合类型部件、132锚点及证据／宿主目录；不打开或保存文件 |
| `pcg_lowrise_variation.py / pcg_tower_variation.py` | Blender Python辅助模块 | 新可编辑Geometry Nodes类别外观规则；保持连续主体，克隆旧低层组／新建通用高层，不保存文件 |
| `integrate_pcg_variation.py` | 后台Blender Python，已同步保存输入 | 输入Hash核对与旧状态比对；生成新的审核文件、活动目录；`--references`迁移活动参考并移除特殊地标，拒绝覆盖输入／已有输出 |
| `validate_pcg_variation.py` | 后台Blender Python，独立打开保存结果 | 检查原件、宿主、种子类别变化／复现／主体不变、Variation冻结与有效参数；只写JSON，不保存blend |
| `validate_pcg_variation_legacy.py` | 后台Blender Python，独立打开保存结果 | 按显式基线比对旧节点／材质／对象功能状态，允许场景归档改名，执行旧基础／扩展回归；只写JSON |
| `validate_pcg_variation_references.py` | 后台Blender Python，独立打开参考保存结果 | 活动类型／来源记录、18实时研究、规范部位、SWFC排除、入口上亮净距与旧低层／53材质保护；只写JSON |
| `render_pcg_variation.py` | 后台Blender Python，独立打开保存结果 | 六类型同尺寸Seed三联材质／灰模、种子矩阵、规范部件库；只写PNG／JSON，不保存blend |
| `promote_pcg_variation.py` | 普通Python，本轮固定提升助手 | 显式`--apply`；核对同步前值／独立恢复副本、准确验证Hash与16幅渲染证据后复制至两个正式文件，写生命周期及提升凭据；中断续作只接受原值或准确已验证字节，不删除文件、不修改Library |
| `pcg_structure_core.py` | Blender Python辅助模块 | 双种子接口、有限合法组合筛选／加权解析、显式随机ID、独立语义宿主和诊断输出；无运行时handler，不保存文件 |
| `pcg_structures_terrace_suburban.py / pcg_structures_cottage_machiya.py / pcg_structures_towers.py` | Blender Python辅助模块 | 六类型50个获准中层组合、连续外壳与必要结构、匹配部件族及协调配色；仅创建新局部规则／模板／材质副本，不改成熟组，不保存文件 |
| `integrate_pcg_structures.py` | 后台Blender Python，独立factory进程、已同步输入 | 校验输入Hash与成熟状态，创建六实时样例／54实时矩阵并保存新的审核文件和目录；拒绝覆盖输入、已有输出与重复初装 |
| `validate_pcg_structures.py` | 后台Blender Python，独立打开保存结果 | 强制结构组合、框架／种子不变量、尺寸边界、错误／锁定和完整几何验收；只写JSON，不保存blend |
| `validate_pcg_structure_hosts.py` | 后台Blender Python，独立打开保存结果 | 独立宿主契约、表层标签／成员兼容、强制安装及多点净距射线；只写JSON，不保存blend |
| `validate_pcg_structure_legacy.py` | 后台Blender Python，独立打开保存结果 | 精确保留指定基线成熟场景／对象／组／材质，并执行旧21＋102项回归；可选 `--baseline`，默认旧结构基线；只写JSON，不保存blend |
| `render_pcg_structures.py` | 后台Blender Python，独立打开保存结果 | 六类型结构 × Seed1／7／19材质／灰模与完整矩阵；同类型固定框架、展示比例和相机；只写PNG／JSON，不保存blend |
| `promote_pcg_structures.py` | 普通Python，准确字节提升助手 | 显式`--apply`，校验同步目标、独立恢复、四份准确Hash通过报告与14幅已观察视图后提升正式PCG；保护参考和Library，写生命周期与凭据，不删除文件 |
| `verify_structure_terrace_suburban.py / selftest_pcg_structures_cottage_machiya.py / _selftest_pcg_structures_towers.py` | 后台Blender Python，专用临时factory测试 | 各模块局部拓扑／兼容边界自测；不代替已保存六类型全流程验收，不在用户GUI运行 |
| `pcg_frame_core.py` | Blender Python辅助模块 | 八类型、七框架族、三独立种子、锁定／容量解析、13输出契约和语义变换；只创建新规则，不保存文件 |
| `pcg_frame_carriers.py` | 可导入几何声明辅助模块 | 有限正交占据区间、统一暴露边界、原创连接屋面、真实环院穿堂及支承声明；不创建成品楼栋集合，不保存文件 |
| `pcg_frame_surfaces.py` | Blender Python辅助模块 | 真实门窗替换、独立宿主、每户两槽联排、必要阳台及可选设备；仅主体焊接，不保存文件 |
| `integrate_pcg_frames.py` | 后台Blender Python，已同步输入、独立factory进程 | `--stage 1/2/3` 顺序构建新审核文件、目录与场景；核对输入Hash及旧状态，拒绝覆盖输入／已有输出／重复初装 |
| `validate_pcg_frames.py` | 后台Blender Python，独立打开保存结果 | 强制框架组合、真实边界／门／庭院／穿堂、宿主／支承、三层独立、错误锁定及旧状态保护；只写JSON，不保存blend；`--profiles`子集只用于诊断 |
| `validate_pcg_frame_parts.py` | 后台Blender Python，独立打开保存结果 | 每获准框架／屋面强制公开兼容成员在真实宿主安装，核完整源面／宿主／闭壳与实际开口；冻结栏护仅成员0；只写JSON，不保存blend；`--profiles`仅诊断 |
| `render_pcg_frames.py` | 后台Blender Python，独立打开保存结果 | 同类型同包络／层数／比例／下游锁定的材质与灰模矩阵，每框架取第一种屋面；`--overview`补组合总览及集群；只写PNG/JSON，不保存blend |
| `render_pcg_frame_details.py` | 后台Blender Python，独立打开第三批保存结果 | 环院街面穿堂／院面、低翼阳台及裙房屋顶设备4幅补充视图，输出独立views记录；只写PNG/JSON，不保存blend |
| `promote_pcg_frames.py` | 普通Python，准确字节提升助手 | 显式 `--apply`，核对完整三批候选、恢复、四份报告及20主图＋4近景的独立实际观察记录后原子更新正式PCG、生命周期与提升凭据；保护参考和Library |
| `confirm_pcg_frames.py` | 后台Blender Python，独立重开正式文件 | 对提升凭据核对准确字节、保护资产、旧状态、13输出、三场景及八样例实际门／庭院／外壳；只写正式确认JSON，不保存blend |
| `compact_pcg_parameters.py` | 后台Blender Python，已同步输入、独立factory进程 | 将日常主组包装为七基本参数＋三Seed，保留25输入内部规则与高级归档，迁移Lab与冻结对照；保存新的审核文件与本轮目录／构建回执，拒绝覆盖输入 |
| `validate_pcg_compact.py` | 后台Blender Python，独立打开保存结果 | 检查10输入／13输出、内部固定值、三种子与场景迁移、冻结对照及保护状态；只写JSON，不保存blend |
| `promote_pcg_compact.py` | 普通Python，本轮准确候选提升助手 | 默认只读核对；显式 `--apply` 后校验当前已同步字节、独立恢复、构建回执与三种子完整通过报告，再提升正式PCG、目录与凭据；保护参考与Library |
| `inspect_pcg_interface.py` | 普通Python，通过MCP只读检查当前GUI | 读取当前主组接口及用户对象修改器参数，不保存、不修改场景 |
| `probe_pcg_frame_build.py / probe_pcg_frame_saved.py` | 后台Blender Python，专用临时或已保存输入 | 局部开口／边界诊断；不保存blend，不代替最终三批完整验收 |
| `blender_runtime.py` | 可导入辅助模块 | 导入时仅解析项目根；函数调用时才检查配置、创建连接或启动后台进程 |

普通 Python 的五个 CLI 均支持 `--help`，此操作不连接或启动 Blender。`bpy` 脚本会操作 Blender 数据，不能用普通 Python 执行或作为无副作用的验证导入。

## GUI 与旧路径兼容

`python .claude/scripts/mcp_send.py .claude/scripts/add_subsurf_apply.py` 仍可使用。发送端先在本机读取共享脚本正文，再交给 Blender 以 `__name__='__main__'` 执行，不把 `runpy` 兼容薄壳发送到 GUI；此类独立 `bpy` 脚本不要求 Blender 主机拥有本机项目目录。

粘贴到 Blender Text Editor 或直接提交 MCP 正文时，请复制此目录的规范脚本正文。旧 `.claude/scripts/` 薄壳需要本机 `__file__`，不支持粘贴执行；缺少该上下文时会返回明确的规范路径提示。

输入文件依赖 `__file__` 时，`mcp_send.py` 要求显式 `--remote-file <Blender主机的脚本路径>`，并将该目录加入 Blender 的模块查找路径。输入 `file` 始终是发送端本机路径；`--remote-file` 始终是接收端路径，二者可以不同。该选项不上传目录或依赖，同目录模块及其资源必须已经存在于 Blender 主机。不要用此方式在用户实时 GUI 中运行 Voronoi dry-run；它应在临时后台场景执行。

## 示例

从项目根运行，或将脚本参数换成其绝对路径：

```powershell
python .agents/agents/blender-agent/scripts/read_scene.py --json Data/example.blend
python .agents/agents/blender-agent/scripts/connect_blender.py --help
python .agents/agents/blender-agent/scripts/append_node_group.py --source Data/source.blend --group "Group Name" --target Library.blend
```

后台写入前运行 `pre_op_save.py --target <同一目标>`。若报告 `manual_resolve`，先确认所有 GUI 实例没有该文件的未保存冲突；MCP 连接的实例打开了其他文件时，不能据此判断目标未在另一个实例打开。`pre_op_save.py` 成功保存用户改动后，后台写入结束仍需用户在 GUI 中 File → Revert 来载入磁盘结果。

离线验证位于 `.agents/tests/test_blender_scripts.py`；用 `python -B -m unittest discover -s .agents/tests -p test_blender_scripts.py -v` 运行。测试 mock 连接和子进程，不需要 Blender，也不写 `.blend`。

## 建筑 PCG 测试

设计、参数和已验证结果见 [Building PCG](../memory/building-pcg.md)。PCG 资产统一位于 [Data/261006-PCG/](../../../../Data/261006-PCG/README.md)，共享脚本仍在本目录。以下裸 `blender` 需在 PATH，或按运行配置用 `BLENDER_EXE` 调用。构建必须使用独立 factory 后台进程，且目标必须为 `Data/261006-PCG/reviews/` 中尚不存在的新文件；不要在用户 GUI 中运行。

```powershell
blender --background --factory-startup --python-exit-code 1 --python .agents/agents/blender-agent/scripts/build_building_pcg.py -- --target Data/261006-PCG/reviews/261006-PCG-base-rebuild.blend
blender --background --factory-startup Data/261006-PCG/261006-PCG.blend --python-expr "import bpy; bpy.context.window.scene = bpy.data.scenes['PCG_Test_Lab']" --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_building_pcg.py -- --report Data/261006-PCG/reports/261006-PCG.modular.legacy-base.validation.json
blender --background --factory-startup Data/261006-PCG/261006-PCG.blend --python-expr "import bpy; bpy.context.window.scene = bpy.data.scenes['PCG_Test_Lab']" --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_building_pcg.py -- --output-dir Data/261006-PCG/previews/base
```

历史框架阶段默认打开 `PCG_Frame_Lab`，两层恢复阶段默认 `PCG_Structure_Lab`；本轮分类入口见[分类整合方法](../references/building-pcg-type-style-integration.md)。基础验证/渲染须切回 `PCG_Test_Lab`，扩展验证/渲染脚本自行选择对应场景。旧六对象仍通过 `PCG Architecture` 修改器实时调整，无插件依赖。已有扩展的文件不要再次执行初次安装；`--repair-generated` 是原扩展生成层的显式修复路径，保留前一主组快照，不作为修改用户手调规则的通用更新器。`--finalize-preview` 还会把 EA 样板种子同步到对应 BR 样板，只用于历史对照整理，不能保留用户独立手调的 EA 种子。

```powershell
blender --background --factory-startup Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_building_expansion.py -- --report Data/261006-PCG/reports/261006-PCG.modular.legacy-expansion.validation.json --catalog Data/261006-PCG/catalogs/261006-PCG.catalog.json
blender --background --factory-startup Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_building_expansion.py
```

以下是**历史六原型工具**，来源见[原型交接](../references/building-pcg-reference-studies.md)。当前参考已迁移为普通类型研究，上海环球金融中心剔除后 `--expect-towers` 不适用于新活动文件。历史验收与旧塔楼渲染应读取完整恢复副本；首版builder仍只新建四个低层，高层追加工具只用于历史重建，不重新加入活动参考。重建须选尚不存在的新文件。

```powershell
blender --background --factory-startup --python-exit-code 1 --python .agents/agents/blender-agent/scripts/build_architecture_references.py -- --target Data/261006-PCG/reviews/261006-PCG-References-rebuild.blend
blender --background --factory-startup --disable-autoexec Data/261006-PCG/backups/261006-PCG-References_before-variation_efc61f95.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_architecture_references.py -- --expect-towers --baseline-manifest Data/261006-PCG/manifests/baselines/261006-PCG-References.lowrise-baseline.json --report Data/261006-PCG/reports/history/261006-PCG-References-legacy-recheck.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/backups/261006-PCG-References_before-variation_efc61f95.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_architecture_references.py
blender --background --factory-startup --disable-autoexec Data/261006-PCG/backups/261006-PCG-References_before-variation_efc61f95.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_architecture_references.py -- --scene PCG_Tower_Reference_Studies
blender --background --factory-startup --disable-autoexec Data/261006-PCG/backups/261006-PCG-References_before-variation_efc61f95.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_architecture_references.py -- --scene PCG_Tower_Comparison
```

以下为**旧31件／六特定原型集成**工具，已归档场景后的当前文件不能直接套用旧场景名；重查应读取本轮前PCG恢复副本。规范部件／Seed类别实现见下文相应节，[使用说明](../references/building-pcg-modular-guide.md)和[部件契约](../references/building-pcg-parts.md)记录对应部件层入口。

```powershell
blender --background --factory-startup --disable-autoexec Data/261006-PCG/backups/261006-PCG_before-variation_aab03196.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_modular_pcg.py -- --target Data/261006-PCG/backups/261006-PCG_before-variation_aab03196.blend --report Data/261006-PCG/reports/history/261006-PCG-modular-legacy-recheck.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/backups/261006-PCG_before-variation_aab03196.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/integrate_modular_pcg.py -- --verify-legacy
blender --background --factory-startup --disable-autoexec Data/261006-PCG/backups/261006-PCG_before-variation_aab03196.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_modular_pcg.py -- --output-dir Data/261006-PCG/previews/regional --quick
```

初次集成仅对未安装新主组、已同步的原PCG使用 `integrate_modular_pcg.py --input-sha256 <已核对Hash> --output Data/261006-PCG/reviews/<新审核文件>.blend`；它拒绝覆盖输入。默认审核目标为 `reviews/261006-PCG-modular-review.blend`，审核副本及其目录留在 `reviews/`。正式文件已安装，不应再次初装；类型扩展优先改对应生成配方并通过新的独立审核文件验证。

## 普通类型规范部件与 Seed 类别外观

2026-10-07 已完成保存后605项PCG／304项参考验证、旧21＋102項回归及状态保护，并提升至正式入口。[凭据](../../../../Data/261006-PCG/manifests/261006-PCG.variation.integration.json)记录准确文件Hash。`PCG_Building_Variants` 与 `PCG_Variation_Lab / PCG_Seed_Comparison / PCG_StandardParts_Library`提供33件／13族／132锚点；四种低层边界与两种通用高层替代活动地标配方。参考入口为 `PCG_Typology_Grammar_Studies / PCG_Reference_StandardParts`。来源与估算边界见[规范化研究](../references/building-pcg-standardization.md)。

`pcg_standard_parts.build_parts(collection,palettes)`返回对象／目录／锚点／族；`pcg_lowrise_variation.build_profiles(legacy_assets,palettes,standard_result)`与`pcg_tower_variation.build_profiles(legacy_assets,palettes,standard_result['assets'])`分别创建4和2个新组。源对象和模板只在后台创建，文件内结果依赖原生Geometry Nodes，日常调参不执行Python。

从本轮前已同步输入运行 `integrate_pcg_variation.py --input-sha256 <实际核对Hash> --output Data/261006-PCG/reviews/<新文件>.blend` 构建新审核文件；参考迁移另在已同步参考输入中运行 `--references --main-review <前一步审核文件> --input-sha256 <参考Hash> --output <新参考审核文件>`。保存前须按项目安全规则确认GUI／目标与恢复副本，脚本拒绝覆盖输入和已有输出。当前正式文件不要直接重复安装或覆盖。

以下验证／渲染工具独立读取保存结果，不写blend：

```powershell
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_pcg_variation.py -- --report Data/261006-PCG/reports/261006-PCG.variation.validation.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_pcg_variation_legacy.py -- --report-dir Data/261006-PCG/reports
blender --background --factory-startup --disable-autoexec Data/261006-PCG/references/261006-PCG-References.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_pcg_variation_references.py -- --report Data/261006-PCG/reports/261006-PCG.references-variation.validation.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_pcg_variation.py -- --output-dir Data/261006-PCG/previews/variation
```

参数仍按类型实际支持范围夹限；Seed改变兼容外观类别／材料，Variation关闭冻结标准表现，Shell几何保持固定。保存后验收应分别检查原件、真实类别面属性与几何差异、材料角色、宿主／支撑、主体跨Seed一致、复现、开关与旧数据保留，不能用原件拓扑或旧343项报告代替。

`promote_pcg_variation.py`是本轮固定提升助手，不是跳过检查的通用覆盖器。操作前对两个正式目标执行`pre_op_save.py --target <同一目标>`并确认GUI实例、干净／已同步状态和独立恢复副本；只有准确候选Hash的PCG／参考／旧状态报告均通过，且16幅候选渲染已观察，才使用`--main-review <已验证PCG审核副本> --reference-review <已验证参考审核副本> --apply`。候选必须位于本包reviews，目标／副本须匹配脚本记录的本轮基线。中断续作只接受原始目标或已经复制的准确验证字节，任何用户后续编辑均拒绝；重建新版本须建立新的同步基线和检查，不改Hash门槛来跳过保护。提升记录引用正式入口，临时审核副本可在清理清单记录后移除。

## 中层结构随机化（历史高级接口）

2026-10-07 当时生成修订为 `PCG_Building_Structures`，六个 `PCGS_*` 样例位于 `PCG_Structure_Lab`；`PCG_Structure_Comparison` 提供54个实时对照。六类型50个获准组合与双种子契约见 [实施记忆](../memory/building-pcg.md#2026-10-07-中层结构随机化实施)、[结构方案](../references/building-pcg-structure-randomization-plan.md)和[使用说明](../references/building-pcg-modular-guide.md)。旧表层修订仍保留；结构1202项／宿主11894项、表层605项及旧21＋102项回归通过。

`pcg_structure_core` 先过滤所有手动锁定、类型和容量条件，再对合法局部语法加权选择。`Structure Seed / Structure Variation` 控制中层，既有 `Seed / Variation` 控制兼容表层和协调配色；固定中层时主体、必要结构和独立Hosts坐标／拓扑不变。`Details=false` 保留必要屋面、平台／支承和选中阳台的必要栏护。无候选时建筑Geometry为空，`Resolved State`记录错误与原请求值。规则是实时原生GN，不需要Python回调或额外插件。

后台构建、验收和渲染均必须使用 `--factory-startup`，并保留 `--disable-autoexec` 与 `--python-exit-code 1`。初次集成以已同步、尚未安装新主组的输入为基线，先 `pre_op_save.py --target <实际正式目标>` 确认GUI／目标并保留独立恢复，再用 `integrate_pcg_structures.py --input-sha256 <实际输入Hash> --output Data/261006-PCG/reviews/<尚不存在的新文件>.blend` 创建审核结果。正式文件已安装，脚本拒绝重复初装；新增规则应生成新的独立审核版本，不能借旧恢复副本覆盖用户当前状态。

以下工具只读取保存结果，输出报告或预览；回归旧表层时仍运行 `validate_pcg_variation.py`，报告使用本结构阶段的独立名称：

```powershell
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_pcg_structures.py -- --report Data/261006-PCG/reports/261006-PCG.structure.validation.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_pcg_structure_hosts.py -- --report Data/261006-PCG/reports/261006-PCG.structure.hosts-validation.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_pcg_variation.py -- --report Data/261006-PCG/reports/261006-PCG.structure.variation-regression.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/validate_pcg_structure_legacy.py -- --report Data/261006-PCG/reports/261006-PCG.structure.legacy-preservation.json
blender --background --factory-startup --disable-autoexec Data/261006-PCG/261006-PCG.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/render_pcg_structures.py -- --output-dir Data/261006-PCG/previews/structure --overview
```

组合验收强制覆盖全部获准结构行和关键尺寸／相互作用；宿主验收对兼容成员独立安装并使用多点射线，不宣称已穷尽全部数值参数、所有饰件材质组合或任意自交。14幅视图覆盖六类型材质／灰模与总矩阵；需实际观察对应候选字节后记录 `previews/structure/visual-review.json`，不能只凭渲染进程成功判断外观。

`promote_pcg_structures.py --review <已验证审核文件> --recovery <本轮独立恢复副本> --apply` 在同步、验证和实际视觉审查后提升正式PCG。它要求候选／恢复位于本包 `reviews / backups`，目标仍为同步前字节或已提升的准确候选，结构／宿主／表层回归／旧状态四份报告均对应同一Hash，并具有14幅预览及实际观察记录；任何后续用户编辑会拒绝覆盖。参考文件与Library保持原值，提升证据写入 [261006-PCG.structure.integration.json](../../../../Data/261006-PCG/manifests/261006-PCG.structure.integration.json)。完整当前事实与恢复Hash只在实施记忆中维护。

## 框架组成随机化（历史完整规则接口）

2026-10-10 已完成三批实施及正式提升，当时完整高级入口为 `PCG_Building_Frames`，依次接入矩形／L、低翼／转角／U、回字／裙房单塔与集群。2026-10-11日常入口同名收敛为10输入，以下高级工具说明属于历史完整规则路径；八类型、七框架族及接口变化见[框架实施说明](../references/building-pcg-frame-implementation.md)。町屋只直排，新组合不开放上部退台，T／双塔后续。旧中层组、旧表层组、参考资产与Library保留。

`pcg_frame_core` 条件化解析 `Frame Seed / Structure Seed / Seed`，分别处理组成、兼容中层、兼容表层；开关各自冻结。新 `Footprint Width / Footprint Depth` 表框架包络，旧Width／Depth／Profile只在旧组保持原义。13输出中 `Access Responsibilities` 是固定框架义务，`Access` 是真实门宿主门下沿／名义尺寸／法线与穿堂，允许中层改变真实门域而保持框架责任。`Frame Specification` 的cell／层段／支承关系来自实际声明，穿堂上桥记录左右支承cell。显式语义随机身份不能退回求值Index。

历史高级Lab的 `Frame Mode` 手动锁族用于展示，跨族随机前需 `Frame Mode=0`、`Frame Variation=true`。此描述不适用于2026-10-11的日常10输入入口；新Lab直接种子自动生成。历史集群使用真实占据载体的归一化D4采样签名去重，再有限轮转；最终验证逐栋实际主体签名与声明一致。

暴露立面域从实际屋面载体生成，宿主引用真实立面段；两域 `level_segment_id` 来自实际占据层段，不借用立面编号。框架责任和实际入口是两个独立输出，三层冻结检查须区分它们。

构建前运行 `pre_op_save.py --target <实际正式目标>` 同步用户状态、核对Hash并建立本轮独立恢复；再在 `--factory-startup --background <同步输入>` 进程执行 `integrate_pcg_frames.py --stage <1/2/3> --input-sha256 <实际Hash> --output Data/261006-PCG/reviews/<尚不存在的新文件>.blend`。每阶段从同步基线生成审核结果，不在前阶段审核中重复初装；脚本拒绝已有 `PCG_Building_Frames` 的输入。不要套用历史固定提升助手的旧Hash绕过保护。

保存后新进程使用 `validate_pcg_frames.py --stage <对应阶段> --report <独立报告>`，最终验收不带 `--profiles`。同一候选另运行 `validate_pcg_frame_parts.py --report Data/261006-PCG/reports/261006-PCG.frames.parts-validation.json` 强制当前公开兼容成员的实际安装，最终也不带 `--profiles`；冻结栏护仅公开成员0，隐藏源件不纳入认证。该检查覆盖目录预设及兼容附件锁，不认证任意尺寸和所有三层参数完整笛卡尔积。

`render_pcg_frames.py --output-dir <独立预览目录> --overview`输出20幅类型材质／灰模、总览及集群。类型图每框架选第一种兼容屋面；全部屋面由 `PCG_Frame_Comparison` 总览和数值验证覆盖。`render_pcg_frame_details.py --output-dir <独立近景目录>`再输出4幅通院、院面、低翼阳台和设备视图。两组 views 分别关联同一候选Hash，并分别实际观察；渲染成功不能代替视觉审查。联排密度改变开口大小不改变门／窗双槽住户；阳台门必需表层、平台栏护必要结构，表层Seed不变必要几何；`Details=false` 同步去掉可选设备几何与宿主。

框架抽样前过滤英伦联排／环院真实首层逐户门容量，转角两街面均须容量大于零。英伦环院凸窗只街面，院面平窗；全部类型Density三档都改变真实开口尺寸。旧保留与21＋102回归使用 `validate_pcg_structure_legacy.py --baseline Data/261006-PCG/manifests/baselines/261006-PCG.frame.legacy-baseline.json --report Data/261006-PCG/reports/261006-PCG.frames.legacy-preservation.json`，原中层组另用 `validate_pcg_structures.py` 写 `frames.structure-regression.json`。

完成同步和准确候选审查后，`promote_pcg_frames.py --review <已验证第三批审核文件> --recovery <本轮恢复副本> --apply` 核对 `frames.validation / frames.legacy-preservation / frames.structure-regression / frames.parts-validation` 四份同一Hash通过证据，要求完整第三批／八类型覆盖及保存目录一致、20幅主图及4幅近景。两组图分别记录 `previews/frames/visual-review.json` 和 `previews/frames/details/visual-review.json`，必须实际观察准确候选。助手保护源资产并记录 `frames.integration.json`；它是本轮固定基线的提升助手，不是任意覆盖器。提升后在独立 `--factory-startup --background <正式文件>` 运行 `confirm_pcg_frames.py --report Data/261006-PCG/reports/261006-PCG.frames.formal-confirmation.json` 检查最终字节、实际样例及保护状态。任何工具成功记录均只说明它声明的检查范围。

本轮四份报告全部通过：框架12266项、公开成员914项／88次真实求值、旧中层1202项与旧状态／21＋102回归；20主图＋4近景已实际观察，准确候选提升后独立新进程52项确认通过。[实施记录](../references/building-pcg-frame-implementation.md#5-最终验收记录)集中保存SHA、恢复、提升及认证边界。第二批r5之后已用显式整数0修正固定栏护实例索引，历史阶段报告不能代替最终公开成员认证。正式文件已安装新组，后续更新须新建同步基线和恢复，不直接重复初装或套用固定提升助手覆盖后续改动。

## 参数收敛：日常10输入与内部完整规则（历史）

本节记录取消框架随机前的阶段，现保留在恢复副本中；随后主PCG恢复为 `PCG_Building_TwoLayers`，统一分类整合见下节，第二批参考仍使用固定框架两层流程。2026-10-11当时将同名主组 `PCG_Building_Frames` 收敛为七基本参数 `Building Type / Footprint Width / Footprint Depth / Floors / Floor Height / Roof Height / Units` 及三个种子 `Surface Seed / Structure Seed / Frame Seed`。`Surface Seed` 映射内部原Seed；完整25输入在 `PCG_Building_Frames_Internal`，原高级入口归档为 `Archive_PCG_Building_Frames_Advanced`，13输出保持原契约。

日常包装组固定三种Variation与Details为true，各Mode与Wing Ratio为0自动，Street Rotation为0；街向改对象Transform。Lab八样例直接种子自动生成，Comparison30／Cluster24对象采用私有10输入包装并维持原冻结锁。自动生成从Lab复制，冻结对照继续用于规则观察。

本轮构建读取已保存用户编辑的正式输入，先确认目标和独立恢复，再运行 `compact_pcg_parameters.py --output <新审核文件> --receipt <本轮构建回执> --recovery <独立恢复>`。脚本只保存新审核文件，不覆盖输入；已有用户基础参数随迁移保留。验收另用 `validate_pcg_compact.py --report <独立报告> --build-receipt <本轮构建回执>`，最终检查须包含种子探针，`--skip-seed-probes` 仅用于诊断。接口说明见[框架实施说明](../references/building-pcg-frame-implementation.md)，同步输入与恢复Hash见[本轮记忆](../memory/building-pcg.md#2026-10-11-参数收敛基本参数与三层随机种)。旧frames四报告及24幅观察属于原完整规则认证，不作为本轮包装与场景迁移验收。

`promote_pcg_compact.py` 默认只读，要求构建与验收绑定准确候选和恢复Hash，且完整执行三种子探针；显式 `--apply` 才写正式文件、当前目录、生命周期及提升凭据。提升前须再次同步确认用户状态，若正式字节已改变应停止并重建本轮候选，不能借历史恢复覆盖新编辑。提升后用新进程重开正式文件另存确认报告。

本轮[完整候选验收](../../../../Data/261006-PCG/reports/261006-PCG.compact.validation.json)2,043/2,043通过并已[提升正式](../../../../Data/261006-PCG/manifests/261006-PCG.compact.integration.json)。正式与候选逐字节一致后，新进程使用 `validate_pcg_compact.py --report Data/261006-PCG/reports/261006-PCG.compact.formal-confirmation.json --skip-seed-probes --skip-geometry-probes` 作静态确认，[1,907/1,907通过](../../../../Data/261006-PCG/reports/261006-PCG.compact.formal-confirmation.json)，只读且文件未变。此快捷组合仅用于准确同字节正式确认，不能用于候选提升；提升助手拒绝省略探针的报告。动态检查来自完整候选24个有限种子样本，不宣称任意种子或尺寸均已穷尽。

## 主PCG类型／风格分类整合（当前）

当前主入口 `PCG_Building_Typologies` 为11输入、8输出，分类项为原生菜单 `Building Type / Style` 和局部整数 `Typology`，基本尺寸为 `Width / Depth / Floors / Floor Height / Roof Height / Units`，随机项仅 `Surface Seed / Structure Seed`。12套完整配方在每种风格内分为3民房、1公寓、2高楼；框架由明确配方决定，不再由独立种子改变。切换分类不自动重设尺寸，应复制对应 `PCG_Typology_Houses / Apartments / Towers` 米制样例。具体目录、映射、保留范围及验收边界见[分类整合方法](../references/building-pcg-type-style-integration.md)。

本轮实施链按以下顺序执行：

1. 用 `pre_op_save.py --target <实际主PCG目标>` 同步用户状态，记录主文件、独立恢复和两参考／Library哈希；基线必须是本轮真实输入。
2. [分类整合](integrate_pcg_type_style.py) Append已验收第二批规则，使用[稳定目录与路由](pcg_type_style.py)创建分类主组，迁移原6样例及第二批42实时／对照对象，再增加12米制样例与12总览样例。仅写全新reviews候选，保留原10场景、54高级中层对照及两源引擎；候选总计20场景、72统一入口实时对象。[视图整理](polish_pcg_type_style.py)核对保留与参数后另存新候选。
3. 在独立后台进程运行[只读验收](validate_pcg_type_style.py)，核对12配方路由、8输出几何／原语义与源引擎等价、局部Typology越界记录、两seed隔离和参数迁移。拓扑判定沿用各批源引擎已验收标准，完整规则历史报告不能替代本轮路由与保存状态检查。
4. 另在独立进程运行[分类预览](render_pcg_type_style.py)，传入准确 `--catalog / --output-dir`，输出三类型行和总览各材质／灰模，共8图。逐图实际观察并保存与准确候选／图像哈希绑定的 `visual-review.json`；图像输出成功不等于实际观察，也不重认证全部中层／表层几何池。
5. 冻结本轮源码及依赖后，宿主Python运行[准确提升](promote_pcg_type_style.py)，传入 `--catalog / --audit / --preview-dir`。脚本执行即写入，不使用 `--apply`；复核最新同步、源字节、恢复、完整报告、8图实际观察和保护资产后原子复制候选准确字节，只更新主PCG及活动目录／交付凭据。源字节已改变则停止并建立新基线。
6. 新后台进程独立重开正式主PCG，运行[正式确认](confirm_pcg_type_style.py)核对准确字节、接口、默认总览与保存视图、72对象真实RNA参数、两源引擎／旧资产／导入依赖和全部证据。正式与候选同字节，重开阶段不重复已完成动态求值；确认完成后更新生命周期与当前入口。

本轮最终r2 [6,945项保存后验收](../../../../Data/261006-PCG/reports/261006-PCG.type-style.validation-r2.json)、[8图实际观察](../../../../Data/261006-PCG/previews/type-style-r2/visual-review.json)及[115项独立正式重开](../../../../Data/261006-PCG/reports/261006-PCG.type-style.formal-confirmation.json)全部通过，[交付凭据](../../../../Data/261006-PCG/manifests/261006-PCG.type-style.delivery.json)确认正式与候选准确同字节，[源码快照](../../../../Data/261006-PCG/manifests/261006-PCG.type-style.source-snapshot.json)冻结44脚本。活动目录为 `261006-PCG.type-style.catalog.json`，默认场景 `PCG_Typology_Overview`，旧两层目录转历史，源引擎保留。

构建／验收／渲染／正式重开使用 `--factory-startup --disable-autoexec --python-exit-code 1`；不得把初次整合工具在已安装分类组的正式文件中重跑，后续新增规则须建立新同步基线和新审核文件。原 `pcg / pcg2` 语义宿主与状态保留，分类元数据只添加到 `Resolved State` 的 `pcg_catalog_*` 属性，运行时使用原生GN。8幅默认视图和有限参数验收不认证全部中层／表层组合。

## 第二批固定框架两层（活动参考）

当前第二批参考主组 `PCG_Building_Batch2` 为七基本参数和 `Surface Seed / Structure Seed`，9输入8输出。六类各三套完整兼容中层，取消独立框架种子；两种比较场景分别固定另一层种子7，48个实时对象包含米制样例和展示对照。统一分类整合保留该组作为源引擎，第二批参考文件仍独立维护。具体方案、准确字节、恢复副本和最终证据见[方法与交接](../references/building-pcg-batch2-middle-v2.md)。

本轮实施链按以下顺序执行：

1. 运行 `pre_op_save.py --target <实际正式目标>` 同步目标和用户状态，保留独立恢复并记录源／保护资产哈希。
2. [候选更新](update_pcg_batch2_middle.py)用 `pcg_batch2_*_v2` 构建两层子组，迁移旧30对象并增加18表层对照，仅写新的reviews候选。本轮[局部修复](repair_pcg_batch2_middle.py)只重建双拼子组并记录真实RNA参数；后续更新须从新的同步基线建立审核版本，不能用本轮旧恢复覆盖新编辑。
3. 在独立后台进程运行 [动态验收](validate_pcg_batch2_middle.py)和[两层渲染](render_pcg_batch2_middle.py)，分别写报告和24图清单。逐图实际观察材质／灰模，记录准确候选和图像哈希，六类中层需覆盖实际解析0／1／2状态；不能用旧三层种子行或指纹差异替代。
4. 宿主Python执行 [准确提升](promote_pcg_batch2_middle.py)并传入 `--catalog / --audit / --preview-dir`。该脚本执行即写入，不使用旧助手的 `--apply` 开关；核对完整动态报告、24图实际观察、源码冻结、恢复和保护资产，再运行最新同步预检，源字节变动则停止覆盖。提升仅复制通过验收的准确候选字节并写活动目录／交付凭据。
5. 新后台进程独立重开正式文件，运行[正式确认](confirm_pcg_batch2_middle.py)。只读核对准确字节、固定原型、9输入、默认和隔离场景、48对象保存参数及证据，不重复同字节候选已完整通过的动态求值。

构建／验收／渲染的后台进程使用 `--factory-startup`，保存目标始终为新候选；正式文件只在完整证据通过的提升步骤更新。当前实现没有运行时Python handler，不填室内。旧 `promote_pcg_batch2.py` 和 `confirm_pcg_batch2.py` 仅认证此前三层阶段，不能套用其旧哈希或报告覆盖当前两层版本。
