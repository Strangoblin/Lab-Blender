# PCG 两层版本恢复 — 2026-10-11

历史阶段记录：主文件随后已完成[类型、风格与完整户型整合](building-pcg-type-style-integration.md)。本文9输入恢复版及785／24／116证据只认证整合前字节，完整版本见[before-type-style恢复](../../../../Data/261006-PCG/backups/261006-PCG_before-type-style_29028bfa.blend)；两层源引擎仍在主文件内部保留。下文“当前／正式”指本次恢复阶段。

用户认为框架随机效果不佳，要求取消框架随机，并先恢复原PCG观察第二批结构更新之前的表层和中层。第二批节点此前独立保存在References文件，原PCG并未接入它；本次选择真正引入框架随机之前的完整表层/中层基线。

## 基线和使用入口

历史[before-frames](../../../../Data/261006-PCG/backups/261006-PCG_before-frames_60a4a8cd.blend)与[structure-r3](../../../../Data/261006-PCG/reviews/261006-PCG-structure-r3.blend)完全同字节，SHA为 `60a4a8cdcd09b30112ec3cda5b0d6e0f2599c814ab6af6329a242429181414cc`，对应此前完整中层交付。当前入口恢复为 [261006-PCG.blend](../../../../Data/261006-PCG/261006-PCG.blend)，默认 `PCG_Structure_Lab` 六个米制样例，修改器名称仍为 `PCG Structures`。

日常主组 `PCG_Building_TwoLayers` 包装原样保留的 `PCG_Building_Structures`。仅9输入：`Building Type / Width / Depth / Floors / Floor Height / Roof Height / Units / Surface Seed / Structure Seed`，没有框架种子。Width/Depth是历史主域尺寸，檐和后翼可越界；切换类型不自动切换尺寸，应从对应样例开始。内部固定Details/Variation/Structure Variation开启，Wing Mode=1自动，其余Mode=0；原高级规则和54个手动结构×表层对照继续保留。

| ID | 类型 |
|---:|---|
| 0 | 英伦联排 |
| 1 | 英伦石屋 |
| 2 | 京都町屋 |
| 3 | 日式近郊独栋 |
| 4 | 混凝土板楼 |
| 5 | 规则幕墙高楼 |

这些编号属于第一批两层主组，与第二批主组的0–5含义不同。每类保留自己的基础规则，不增加任意回字/L形/多塔框架。表层改变兼容部件和协调配色；中层改变本类型允许的凸窗、前山墙、檐、附翼、阳台、屋面或退台/机房。中层可改变外壳，保持历史解析状态里的基础 `frame_*` 尺寸规格，不存在独立框架随机流。

八输出沿用 `Geometry / Shell / Details / Body Shell / Essential Structure / Surface / Hosts / Resolved State`。所有日常生成仍为原生GN，无Python运行时handler。

## 观察方法和验证边界

新[视图清单](../../../../Data/261006-PCG/previews/two-layers/views.json)含24张2100×1200材质/灰模图。每类分别只改变表层或中层，另一层固定7；同类型两层共用展示比例与坐标基准。表层代表由真实Surface几何指纹选择，不能只靠配色选样；中层扫描0–63及73/99的实际解析状态，优先选择屋面/凸窗/山墙/檐/退台等明显区别，联排只有两个合法凸窗状态。

中层代表种子：联排7/1，石屋6/1/7，町屋7/6/2，独栋3/7/4，混凝土板楼1/7/4，幕墙高楼1/7/17。相同随机种不保证不同类型出现相同程度的结构差异；尤其统一1/7/19会让一些类型重复同一屋顶或退台状态。

[候选验收](../../../../Data/261006-PCG/reports/261006-PCG.two-layers.validation-r2.json)785/785通过，覆盖六默认、8输出与历史精确等价、两层分别0/1/7/19/41/73/99、种子恢复、尺寸/层数响应、54原比较的全部输入/变换、原规则签名和保护文件。Cotswold楼层固定一层，町屋采用2→1层探针；不能用不支持的楼层变化要求几何响应。验收不穷举所有尺寸/种子或原高级手动模式。

初轮报告34项失败全部由表层Body Shell/Essential的配色变化触发：当时误用包含材质的完整指纹检查几何不变量。修正后同时核对纯几何及精确非材质数据，材料变化另记；默认8输出的历史等价仍使用含材质完整指纹。未因此修改候选网格或放松拓扑要求，初轮报告作为诊断保留。

## 状态保护与交付

开始时GUI打开第一批References且存在未保存编辑。标准同步助手因连接到不同文件保守返回错误，随后枚举全部Blender进程并用MCP只读确认：唯一GUI的PID和filepath相符，目标原PCG没有编辑器持有，因此隔离后台处理目标。本轮未保存或重载该GUI；[初始同步记录](../../../../Data/261006-PCG/manifests/261006-PCG.two-layers.preflight.json)保留补充证据。正式提升前该GUI已不再运行，标准助手和进程枚举重新确认没有Blender编辑器，见[最终预检](../../../../Data/261006-PCG/manifests/261006-PCG.two-layers.preflight-final.json)。首次提升因实时连接不可达在写入前停止，未改变主文件；查明编辑器已关闭后使用最新预检继续。

原PCG的三层compact状态e42f2a38已保存在[独立恢复](../../../../Data/261006-PCG/backups/261006-PCG_before-two-layers_e42f2a38.blend)。新候选SHA为 `29028bfa4b201561e5a93cdc89668daa0dab62ad631502421c8d4d14cc074b10`；[构建回执](../../../../Data/261006-PCG/manifests/261006-PCG.two-layers.build.json)记录基线、包装映射、六样例8输出精确等价与原54比较。第一批References、第二批References和Library保持磁盘字节，第二批作为实验对照保留，后续适配遵循用户已取消独立框架随机的方向。

实现：[恢复包装](../scripts/restore_pcg_two_layers.py)、[保存后验收](../scripts/validate_pcg_two_layers.py)、[两层渲染](../scripts/render_pcg_two_layers.py)、[正式重开](../scripts/confirm_pcg_two_layers.py)。正式提升采用通过验收和实际视觉观察的准确候选字节，不重新生成规则。

[24图实际观察](../../../../Data/261006-PCG/previews/two-layers/visual-review.json)全部通过；町屋后翼差异在前斜视角中相对含蓄，深檐灰模细节对比有限。正式主文件已更新，[提升凭据](../../../../Data/261006-PCG/manifests/261006-PCG.two-layers.delivery.json)绑定准确候选、独立恢复、785报告、24图与源码；[新进程正式确认116/116](../../../../Data/261006-PCG/reports/261006-PCG.two-layers.formal-confirmation.json)只读核对路径/字节、9输入8输出、全部六样例保存参数、无框架随机、原54比较与保护资产。相同字节候选的动态验收不重复运行。
