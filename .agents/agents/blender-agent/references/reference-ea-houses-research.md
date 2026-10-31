# 日本建筑参考原型：资料、模型筛选与原创重建

日期：2026-10-06。用户授权自行检索模型、检测质量，缺少适用模型时自行创建；本阶段以建筑特征为主，不限定精度。范围：京都町家与日本近郊独栋，不将其它东亚地区的构造混入此组。

## 外部 3D 模型筛选

| 候选 | 可核实信息 | 检测层级与处置 |
|---|---|---|
| [Kenney City Kit (Suburban)](https://kenney.nl/assets/city-kit-suburban) | 原作者页标记 CC0、40 个模型；直接 ZIP 无需登录 | 已找到真实下载入口并交给主任务作独立网格检测。属于通用郊区资产，不能把包名/日本标签推断为京都或日本住宅的构造依据；最终实测结论见统一来源报告 |
| [Eclair Suburban City GLB Pack](https://eclair-assets.itch.io/suburban-city-glb-pack-40-free-cc0-3d-models) | 页面明确是上述 Kenney 资源的 GLB 重打包，保留 CC0 来源信息 | 仅页面与来源核查；它不是独立的日本住宅模型，不重复下载同源包 |
| [BitSoft Suburban House](https://bitsoft.itch.io/suburban-house) | 作者说设计来自日本街区；公布 285 三角面、256² 主贴图与 32² alpha；允许项目使用，禁止作为资产再分发/转售，包括修改后资产 | 仅页面核查，未下载/测量网格。很适合复古游戏参考，但不能直接嵌入本项目可提取的参考资产库；公布面数不等于我们的实测。不会复制其网格或贴图 |
| [xervolt Japanese Machiya Set Kit](https://sketchfab.com/3d-models/japanese-machiya-set-kit-d0bb3d915bf9448a9ef46bcb6a6fa6db) | 搜索索引显示 CC Attribution、约 4.9k 三角面、3.2k 顶点，模块套件 | 仅索引核查；模型页返回 HTTP 403，官方 download API 返回 HTTP 401，说明无凭据不能下载。没有绕过认证，没有测量或导入网格 |
| [xervolt Japanese Machiya](https://sketchfab.com/3d-models/japanese-machiya-2617c4cfffa9441d8e061fe5a2acf346) | 搜索索引显示 CC Attribution、14.7k 三角面、9.1k 顶点，描述为室内模型 | 模型页 HTTP 403，仅索引记录；不是已检验的外壳模型 |
| [Ranx35 Traditional Machiya](https://sketchfab.com/3d-models/japanese-traditional-machiya-two-story-house-915058377799494eb4e3637c1c241e91) | 搜索索引公布约 3.3M 三角面、1.7M 顶点；作者说明 Rodin AI 生成后修整 | 模型页 HTTP 403，仅索引记录。无法据页面数字断言拓扑好坏，也没有把生成模型当作传统建筑的权威依据 |
| [Traditional Kyoto Style row house](https://www.artstation.com/marketplace/p/oBLmN/traditional-kyoto-style-row-house-in-japan) | 页面说基于 1904 年真实住宅，有室内与后部；70 USD，原始 blend 约 710 MB | 页面核查，未购买/下载；不作付费替用户采购 |
| [Free3D Japanese Suburban Rural House 1](https://free3d.com/3d-model/japanese-suburban-rural-house-1-5019.html) | 12 USD，作者列出完整屋体、气罐、电表、空调等；公布 7,876 三角面 | 页面核查，未购买/下载；公布数值与质量宣传不是实测结果 |

已核实的 Kenney 原始下载地址：
`https://kenney.nl/media/pages/assets/city-kit-suburban/2c871b7af2-1745479373/kenney_city-kit-suburban_20.zip`。

结论：已有模型可以辅助比较，但本次没有获得既可独立提取部件、又能以真实日本建筑为依据的适用外壳模型。建立两份原创特征研究原型；不宣称从外部日本模型完成复刻，也不把没有下载的候选写成已通过网格质量检测。

## EA_KYOTO_MACHIYA：厨子二阶町家

主要真实建筑：[京都市「伊東家」](https://kyoto-irodoru.city.kyoto.lg.jp/fushimi/itoke.html)。市政府记录了相邻两栋的年代、对齐街檐、平入屋面、虫笼窗、袖壁和烟出。照片实际观察使用其 `images/itouke-1.JPG`，仅在系统临时目录作目测参考，不嵌入或再分发照片。

构造依据：

- [京都市「VRで京町家体験」](https://kyomachiya.city.kyoto.lg.jp/study/vr/)解释厨子二阶上层较低、土涂竖格的虫笼窗；该页 VR 内容是体验用途，未发现可直接下载和提取的许可网格。
- [京都市景观・町づくりセンター「京町家とまちづくり」](https://machi.hitomachi-kyoto.jp/machi/history/h_gairyaku/h_ishizue_machiya)把首层出格子与通檐、二层虫笼窗、土壁、平入切妻与木构共同说明，支持按整套构造组织原型。
- [同机构「京町家について」](https://machi.hitomachi-kyoto.jp/machiya_j/about)说明狭长敷地与格子、虫笼窗、土壁等外观特征。

原创原型采取单一厨子二阶单元：6.0 m 面宽、11.6 m 纵深；前部低二层、后部低翼；前部檐高 4.45 m，屋脊 5.81 m。尺寸是建模估算，不是伊东家测绘。主屋屋脊沿面宽，与街道平行；另设连续低街檐、密木格首层、偏置格子入口、两组灰泥虫笼窗、袖壁、烟出与排水。后翼与后立面为类型一致的推演，不宣称复原真实建筑不可见部分。犬矢来作为京都町家类型部件，未声称伊东家当前照片每一处均有。

适合后续提炼的规则：

1. 屋顶平入与低二阶比例先决定轮廓，木格不是随机贴件。
2. 首层檐应横贯单元并与相邻街檐协调；袖壁与上下屋面同属檐边系统。
3. 虫笼窗依赖厨子二阶/时代配方，不能给所有现代日本住宅。
4. 入口和经营格子分区；窄长体量与后低翼可用边界域生成，不需内部房间。

## EA_JP_SUBURBAN：深檐寄棟近郊独栋

主要真实照片：[ニチハ住宅施工例 655](https://www.nichiha.co.jp/works/residential/655)。实际观察官方 `works/assets_c/residential/main/655.webp`：宽缓寄棟主屋、右侧较低附翼与入口、木色水平护栏、上层阳台和分组大窗。这个实例不是所有日本住宅的统一样式。

辅助真实案例：[大和ハウス vol311](https://www.daiwahouse.co.jp/jutaku/visit/vol311/index.html)。页面记录奈良县的 2024 年两层住宅，照片呈现深檐寄棟、退进与体量分节、偏置入口；用于确认现代住宅可以以结构分节与屋顶协调建立地域轮廓。实际观察 `images/v311_exterior_l.jpg`。照片仅临时目测，不再分发。

原创原型：主屋 7.1×6.9 m、檐高 6.1 m、脊高 7.95 m；右侧约 3.0 m 宽单层玄关翼，街面后退；整体面宽 10.1 m。两组缓寄棟、0.6–0.77 m 深檐、宽阳台、匹配阳台门、实体隐私栏和局部水平木栏、首层滑窗与卷帘盒、入口台阶、侧面空调与气罐均分成可识别部位。尺寸、后立面和设备排布为估算设计。它是对具体真实案例特征的原创重建，不是逐尺寸复刻其整套住宅。

适合后续提炼的规则：

1. 主屋与低玄关翼需共享墙边界；翼檐位于主檐以下，避免随机小屋相交。
2. 主/次寄棟与深檐共同控制轮廓，不能用瓦材质替代屋顶结构。
3. 阳台门底标高匹配平台，栏板、木栏、雨棚与可达入口按组合提取。
4. 面向庭/街的成组大窗和侧服务窗采用不同配方；设备在侧面服务区集中。

## 创建与检查证据

实现：`../scripts/reference_ea_houses.py`；接口为 `build_machiya(collection, materials, origin)` 与 `build_suburban(...)`，只创建数据块，由主脚本统一保存新的参考 `.blend`。

壳体采用占据域暴露面；相邻主体/附翼的内部共享面不输出；窗口与门用替换原墙面的封闭凹口，不把玻璃平面叠在完整墙上。每个部位有 `prototype_id`、`ref_part`、`geometry_role`，根对象持有来源与估算说明。

2026-10-06，独立 Blender 5.2 factory-background 内存构建检查两份模型：京都原型 12 个网格部位、日本独栋 13 个网格部位；每份壳体与每个附件均无边界边、无非流形边、无退化面，带符号体积为正。此处只记录创建时的几何检查；最终保存、重新加载及材质/灰模预览由主任务另行验收。

2026-10-07，独立后台重新打开保存后的 `Data/261006-PCG/references/261006-PCG-References.blend`，运行 `render_architecture_references.py --only EA_KYOTO_MACHIYA,EA_JP_SUBURBAN`，生成并实际观察两份原型的前/后视材质与灰模共 8 张图。未发现可见外壳缺口、悬空主体、脱离主体的入口台阶或遗漏屋面。町家前视的低二阶、平入屋顶、连续街檐、木格、虫笼窗与烟出明显；独栋的主次寄棟、深檐、玄关翼、成组开口、阳台与侧设备区明显。后立面为记录中的类型推演，辨识度低于参考街面。

灰模局限：体量、屋顶、街檐与栏杆在去材质后仍可识别；当前照明下，阴影面的小窗框与格栅对比偏低，町家后窗及独栋背面窗尤其明显。材质图与网格检查确认相应构造存在；不宣称每个灰模角度的细部阅读都已同等清晰。最终预览路径位于 `Data/261006-PCG/previews/references/EA_*_[material|gray].png` 与带 `_rear` 的对应文件。本次渲染只改独立进程内的预览状态，未保存或修改源 `.blend` 与 GUI。

本阶段不建立室内房间，不把估算尺寸当作真实建筑测绘，不把非日本地域构件加入上述配方。
