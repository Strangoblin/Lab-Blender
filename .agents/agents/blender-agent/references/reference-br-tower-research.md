# 英伦近现代摩天楼原型：Centre Point

日期：2026-10-07。目标是恢复能辨认的建筑特征，为后续 PCG 提炼提供实体样本；无统一精度要求。原型由本项目代码原创建模，未导入第三方几何，也不是实测或完整历史复刻。

实现：[reference_br_tower.py](../scripts/reference_br_tower.py)，`build(collection, materials, origin)`，ID `BR_CENTRE_POINT_TOWER`。前立面为局部 `-Y`，窄板长轴为 `X`。模型只包含独立主塔，未把低层东楼、道路上方连接体或周边街区纳入独立建筑原型。

## 参考依据与实际观察

| 来源 | 本次读取/观察 | 提供的依据 |
|---|---|---|
| [Historic England 官方登录记录 1113172](https://historicengland.org.uk/listing/the-list/list-entry/1113172) | 阅读官方记录 | 1961–66 年；Richard Seifert and Partners，主设计 George Marsh；细长塔楼、略凸长面、端面中央内退与两侧斜凸；深折面预制构件随高度减薄；8 组成对收腰支柱；顶部观景层及锯齿檐口 |
| [Conran and Partners 恢复设计页面](https://conranandpartners.com/project/centre-point/) | 页面可访问，下载并实际查看其 [CP-EXTERIOR-2.jpg](https://conranandpartners.com/wp-content/uploads/2022/03/CP-EXTERIOR-2.jpg) | 底部密集遮阳肋的几何端点、浅 V 形横向边框、退入框架的窗面、玻璃细分 |
| [Multiplex 项目记录](https://www.multiplex.global/projects/centre-point/) | 阅读项目介绍；未下载其照片 | 117 m 的名义真实塔高与 1960 年代预制构件背景 |
| [Manchester History 建筑照片页](https://www.manchesterhistory.net/architecture/1960/centrepoint.html) | 实际下载并查看照片 1、2、4、6、9、12 | 全塔长板轮廓、长面网格、端面轮廓、2019 年底部、冠部标志与檐口 |

实际查看的全塔照片地址：

- [长立面与冠部，照片 1](https://www.manchesterhistory.net/architecture/1960/centrepoint1.jpg)
- [底部过渡与细肋，照片 2](https://www.manchesterhistory.net/architecture/1960/centrepoint2.jpg)
- [端面与整体比例，照片 4](https://www.manchesterhistory.net/architecture/1960/centrepoint4.jpg)
- [2019 年主塔与连接楼关系，照片 6](https://www.manchesterhistory.net/architecture/1960/centrepoint6.jpg)
- [端部三分之四视角，照片 9](https://www.manchesterhistory.net/architecture/1960/centrepoint9.jpg)
- [底部与重复框架，照片 12](https://www.manchesterhistory.net/architecture/1960/centrepoint12.jpg)

照片 7、8、10 也下载并实际查看，内容主要为连接楼、东楼和 White Lion House；这些未被误用为主塔形制。Historic England 与 Wikimedia 的图片请求返回 403；恢复设计师和独立建筑照片补足了可实际观察的图像。照片只供观察，未嵌入模型或作为模型贴图使用。

## 现成模型候选与可核实质量

| 候选 | 列表信息 | 实际检查状态与决定 |
|---|---|---|
| [3D Warehouse / Jon：Centre Point](https://embed-3dwarehouse-classic.sketchup.com/model/64b7afd7d2220e50b882ad554dfb6f53/Centre-Point) | 页面标注 168 polygons、26 materials、约 1 MB，英寸单位 | 只读取索引/列表，未获得可检查模型文件；不能据此宣称拓扑、尺寸或部件质量合格。未采用其几何。 |
| [Sketchfab / nathan2012：Centre Point](https://sketchfab.com/3d-models/centre-point-0d83702821694b10a1f33fd27f2beab1) | 索引标注 122.2k triangles、56.1k vertices | 直接页面请求 403，未取得模型；数字只是发布者列表信息，未测量、未判断许可及网格质量。未采用其几何。 |

已授权的原创回退适合本轮目标：把框格的真实体积、塔身与入口关系拆成可观察部位，不依赖未知候选的贴图或下载环境。

## 原型已恢复的部位

| 部位 | 本原型的实体处理 | 后续可提炼内容 |
|---|---|---|
| 细长体量 | 约 42 × 16.6 m，长面微凸，短端中央竖槽 | 长板域、凸立面边界、端槽占据规则 |
| 重复结构框架 | 两长面各 16 列 × 32 行；窗格间为深折面竖构件和浅 V 形水平构件；投影深度从约 0.86 m 递减至 0.55 m | 带高度渐变的预制框格库；几何节奏与朝向 |
| 玻璃面 | 玻璃与窄不透明裙带直接封闭壳体，位于外结构后方；独立金属细框 | 玻璃填充域、裙带比例、框架/窗面深度接口 |
| 底部 | 8 组成对收腰支柱，内缩玻璃大厅，网格与大厅间的过渡层 | 底部支撑族；入口层独立规则 |
| 局部遮阳肋 | 左侧立面区域密集竖肋，宽窄变化形成近六角端点 | 主立面局部覆盖域与稠密节奏 |
| 冠部 | 内缩暗色观景层、浅锯齿檐口、两长面的 `CENTRE POINT` 标志 | 冠部层级与檐口语法；文字仅为此地标特有部件 |
| 入口 | 现代恢复配置的街面玻璃框、入口把手、轻薄雨篷 | 大厅内缩与可识别的街面入口 |
| 屋顶 | 低位内缩设备与百叶，保留平顶轮廓 | 平顶设备保留区；本轮设备是推测，不是现实设备记录 |

这是一座英国 1960 年代商业现代主义实例，不代表所有英国摩天楼。其特征来自结构外骨架、深浅关系和底部/冠部层级；不能仅替换颜色或附加旗帜就形成这种类型。

## 精度与推测边界

- 117 m 是来源支持的名义塔高；平面尺寸、开间、层距和具体层级高度均根据照片估算。设备可能略高于名义檐口。
- 官方与其他记录的 33/34 层计数存在口径差异；本模型的 32 排重复网格是特征表达，不是逐层测绘。
- 端面凹槽以官方文字和三分之四照片推定，未取得施工图；背面入口及设备排布是合理补全。
- 冠部观景层用暗色封闭外表面表达退入空间，不生成真实内部观景廊、房间、楼板或楼梯。
- 整体继承原来的 1960 年代塔身，街面入口参考恢复后的状态；未还原已经移除的喷泉、水池或旧外部旋转楼梯。
- 支柱、文字、框格、设备等附件可以在安装位置接触或嵌入；每个构造体自身封闭且朝外。主壳只有一个连续边界。

## 已完成的质量检查

使用 Blender 5.2 的 `--background --factory-startup --disable-autoexec` 独立进程构建测试，未打开、保存或修改用户 `.blend`。10 个语义网格合计 62,268 顶点、48,376 面；主壳为一个连通组件。

- 所有网格组件封闭，非流形边、面绕序不一致、退化面、非正体积组件均为 0。
- 材质与灰模的正面、背面共 4 张试图已实际观察；发现并修正了背面标志的镜像问题，然后重新构建和渲染。
- 灰模正面可见窗框深度、浅 V 形节奏与底部收腰支柱；背面固定日光较弱，集成预览可用独立补光来检查其细节。
- 根对象含来源、估算、推测、未来提炼候选元数据；全部模型对象含 `prototype_id`、`ref_part`、`geometry_role`。不存在下载几何、外部贴图依赖或 live Geometry Nodes。

根流程仍需在最终保存文件中独立重开，核对前四个原型未改变，并执行集成几何验证和最终预览。本模块测试不替代最终保存文件的验证。
