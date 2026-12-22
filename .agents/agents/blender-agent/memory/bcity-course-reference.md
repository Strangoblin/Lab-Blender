---
name: bcity-course-reference
description: BCITY 程序化城市课程的道路与 PCG 建筑取证、时间点和资产来源
type: reference
tags: [blender, geometry-nodes, bcity, course]
last_updated: 2026-12-02
source: Bilibili BV17KHX6vEza 播放画面、CG Cookie 课纲和资产目录、Blender 手册
---

# BCITY 程序化城市生成器

[原始短链](https://bili2233.cn/VkosGPK) 指向 B 站《深入学习blender几何节点课程》第 2 P，选集共 25 P。原课为 Mike Hodgetts 在 CG Cookie 的 BCITY。官方目录列有 `Download Course Files` 和可下载资源，工程包内容尚未核实。B 站简介未见直接 `.blend` 下载链接。[CG Cookie 官方课纲](https://www.cgcookie.com/courses/bcity-building-a-procedural-city-generator-with-geometry-nodes?playlist=40c69f)

## 画面核对

| 位置 | 已确认信息 |
| --- | --- |
| [P2 00:46](https://www.bilibili.com/video/BV17KHX6vEza/?p=2&t=46) | 展示道路、地块和不同高度的建筑代理，可用来核对灰盒布局。 |
| [P2 02:36](https://www.bilibili.com/video/BV17KHX6vEza/?p=2&t=156) | 提到来自 CUBICITY 的两个子集合。复刻时需确认集合及其中实例的来源。 |
| [P2 04:45](https://www.bilibili.com/video/BV17KHX6vEza/?p=2&t=285) | 指出独立的 `HVAC` 资产集合，对应屋顶设备。 |
| [P2 05:39](https://www.bilibili.com/video/BV17KHX6vEza/?p=2&t=339) | 展示实作会用到的几何节点组，并提及 `Inset`。可辨认节点组预览，内部连线仍待核对。 |
| [P3 03:19](https://www.bilibili.com/video/BV17KHX6vEza/?p=3&t=199) | 演示道路参数 `Shoulder Width`。后续应结合节点图或工程文件确认计算、默认值和范围。 |
| [P3 14:36](https://www.bilibili.com/video/BV17KHX6vEza/?p=3&t=876) | 可见道路网格轮廓和一段几何节点连线，字幕提到后续人行道步骤。 |

## 后续取证顺序

按选集目录，P3–P6 对应道路网格、工具节点组、人行道。P7–P11 对应车道曲线和标线。P12–P15 对应斑马线、红绿灯、街道实例、材质。街道搭建排后，当前先取证 P16–P22 的程序化建筑。P23 可用于成品对照，P25 补充地块切割的实现方式。[B 站选集](https://www.bilibili.com/video/BV17KHX6vEza/?p=2)

匿名播放抽查使用 640×360 画面。画面内有字幕，未确认可单独导出的字幕轨。现有证据可用于搭建灰盒和排定复刻顺序，精确的接口、自定义组内部连线、参数和原始资产仍需从清晰画面或官方工程取证。

## PCG 建筑章节取证

课程主线是用动态网格生成建筑占地轮廓，挤出建筑代理网格，把立面与屋顶分出用途，再按用途实例化模块。首轮可把单个街区边界作为测试输入，通过平面轮廓、可分格白模、首层与上层立面和屋顶四种中间结果对照视频。街区边界的具体输入形式仍待原工程确认。[BCITY 官方课纲](https://www.cgcookie.com/courses/bcity-building-a-procedural-city-generator-with-geometry-nodes)

| 环节 | 抽查画面可确认的内容 | 复刻时要核对的细节 |
| --- | --- | --- |
| 地块切割 | [P16 01:05](https://www.bilibili.com/video/BV17KHX6vEza/?p=16&t=65) 显示四个街区及其道路边界。[P16 18:18](https://www.bilibili.com/video/BV17KHX6vEza/?p=16&t=1098) 展示错列切割网格。[P17 00:54](https://www.bilibili.com/video/BV17KHX6vEza/?p=17&t=54) 把实例转换成实际网格，[06:51](https://www.bilibili.com/video/BV17KHX6vEza/?p=17&t=411) 讲解布尔，[14:26](https://www.bilibili.com/video/BV17KHX6vEza/?p=17&t=866) 展示裁切后的建筑轮廓。 | 切割网格行列与偏移、布尔输入和运算类型、狭小或不完整地块的过滤规则。 |
| 建筑代理 | [P18 09:01](https://www.bilibili.com/video/BV17KHX6vEza/?p=18&t=541) 提到 `Extrude Mesh`。[P18 15:41](https://www.bilibili.com/video/BV17KHX6vEza/?p=18&t=941) 显示不同高度的代理，说明后续会按面放窗。[P19 04:20](https://www.bilibili.com/video/BV17KHX6vEza/?p=19&t=260) 显示可用于布置立面的方格网。 | 楼高、层高、楼层数与横向面格的计算，面属性保留在哪个域。 |
| 立面分类 | [P19 04:20](https://www.bilibili.com/video/BV17KHX6vEza/?p=19&t=260) 提到住宅资产集合，[17:15](https://www.bilibili.com/video/BV17KHX6vEza/?p=19&t=1035) 设置 `Window Seed`。[P21 02:47](https://www.bilibili.com/video/BV17KHX6vEza/?p=21&t=167) 显示首层与上层的黑白分类预览，并讲到概率选择。 | 首层判定、住宅和商业的分支条件、种子的作用域和稳定性。 |
| 门窗与商业立面 | [P20 02:01](https://www.bilibili.com/video/BV17KHX6vEza/?p=20&t=121) 提到 `Mesh to Points`；[05:14](https://www.bilibili.com/video/BV17KHX6vEza/?p=20&t=314) 检查窗户尺寸。[P21 07:55](https://www.bilibili.com/video/BV17KHX6vEza/?p=21&t=475) 展示替换模块集合后的首层效果。 | 面中心、立面朝向、资产本地轴和原点、模块尺寸与插槽宽高的对应。 |
| 屋顶与结果 | [P22 09:35](https://www.bilibili.com/video/BV17KHX6vEza/?p=22&t=575) 显示屋顶实例候选点，[16:16](https://www.bilibili.com/video/BV17KHX6vEza/?p=22&t=976) 显示布置设备后的街区。[P23 06:30](https://www.bilibili.com/video/BV17KHX6vEza/?p=23&t=390) 可对照住宅、商业、公园和屋顶设备的整体效果。 | 顶面筛选、设备退边距离、点密度与模块选择。 |
| 扩展 | [P25 07:10](https://www.bilibili.com/video/BV17KHX6vEza/?p=25&t=430) 用 Repeat Zone 复现切割网格阶段的矩阵节点效果。官方另列 `Fix the Building Limit Problem`，现有 25 P 目录无同名课节。 | Repeat Zone 的循环状态与步长，以及建筑数量限制的实际原因与修法。 |

## 资产与节点参考

- **BCITY 工程**。官方课程列有 `Download Course Files`，尚未取得工程包。课程中出现的具体集合、尺寸、原点与节点默认值仍需从工程文件或更清晰的画面核对。[BCITY 课程](https://www.cgcookie.com/courses/bcity-building-a-procedural-city-generator-with-geometry-nodes)
- **CUBICITY 资产库**。CG Cookie 当前资源卡片标注 CC0，匿名点击下载返回 `Authentication Error`。CUBICITY 的独立课纲另有 `Parametric Building: Geometry Nodes Setup`、阳台及消防梯、重复资产材质随机化、屋顶出入口、天窗、水塔及 HVAC，可作为模块建模参考。资产包与 BCITY 具体集合的对应关系尚未核实。[CC0 资产入口](https://www.cgcookie.com/pages/free-downloads?item=cubicity-asset-library) · [CUBICITY 课纲](https://www.cgcookie.com/courses/cubicity-creating-and-utilizing-asset-libraries-with-blender)
- **切割与楼体实现参考**。`Realize Instances` 可将切割实例转成可编辑几何，`Mesh Boolean` 用于裁切，`Extrude Mesh` 输出 `Top` / `Side` 选择，可用来核对屋顶与侧墙拆分。课程节点组的完整连线仍待确认。[Realize Instances](https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/instances/realize_instances.html) · [Mesh Boolean](https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/mesh/operations/mesh_boolean.html) · [Extrude Mesh](https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/mesh/operations/extrude_mesh.html)
- **立面实例实现参考**。`Mesh to Points` 的 Faces 模式默认在面顶点的平均位置生成点。`Capture Attribute` 可提前保留面上的朝向或分类字段。`Collection Info` 配合 `Instance on Points` 的 `Pick Instance` 可按索引选窗、门或店面模块。[Mesh to Points](https://docs.blender.org/manual/en/4.0/modeling/geometry_nodes/mesh/operations/mesh_to_points.html) · [Capture Attribute](https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/attribute/capture_attribute.html) · [Collection Info](https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/input/scene/collection_info.html) · [Instance on Points](https://docs.blender.org/manual/en/5.0/modeling/geometry_nodes/instances/instance_on_points.html)
- **立面规则参考**。Müller 等人的论文以体块、立面细分、门窗细节分层组织规则，可作为 BCITY 后续扩展有节奏的立面和模块变体时的独立参考。[Procedural Modeling of Buildings](https://doi.org/10.1145/1179352.1141931)
