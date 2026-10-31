# 风格化植被：叶簇结构评估

范围：评估用户指定视频、RARA 本地案例和其他现代植被资产的结构。本文件是研究记录，不表示这些候选已被加入 PCG 文件。当前菜单按用户要求仅使用 Quad、Cross 2、Cross 3、Diamond 3；封闭八面体、盒壳、Folded Card、Folded Crossed 不作为候选重新推荐。

## 用户提供的视频和本地案例

[视频 BV1km421p7GX](https://www.bilibili.com/video/BV1km421p7GX/) 的公开简介未列举几何拓扑。已有[视频预览帧来源](../../../../../Data/261018-PCG-Plants/reports/foliage-cluster-research-20261018/video-keyframes/provenance.json)仅取低清关键帧，约 02:06 可见叶片载体线框，约 02:37 可见针叶整枝，约 09:07 可见“视角追踪叶片”与簇状树冠；时间为预览近似值，未完整观看视频，不能用它们确认具体节点、面数或教程全部类型。尤其 02:46 的小星形画面不足以确认其几何身份；此前将其称为星形叶簇的说法证据不足。

本地 RARA 原案例的网格、材质和实例信息比低清视频更可靠，详见 [RARA 本地审计](rara-local-audit-20261018.md)和[叶簇与枝条关系](foliage-branch-relationship-research-20261027.md)：

| 观察 | 对本项目的评价 |
|---|---|
| 蒙德案例有由多个三角组成的弯折、相交开放片，承载成组叶轮廓 | 是案例资产的现有结构；本轮不把 Folded 类型重新加入程序菜单，也不把它当作必须扩充的新基本体。 |
| 枫丹松含方向性强的整枝针叶图案与开放载体 | 优先作为枝叶一体资产接入并研究其根点、方向和沿枝覆盖；它已在现有案例范围内，不当作本轮新几何类型。 |
| 银杏含单三角与双三角开放叶卡 | 可做低面数案例对照，但叶形和簇分布需要联合观察，不能仅凭面数决定质量。 |
| 沉玉谷有四类浅凸菱形卡；部分实例矩阵随相机旋转变化 | 视角追踪是朝向策略而非额外几何类型；同一簇的多视角稳定、阴影和空间感应另测，也不能仅凭 L1–L4 命名断定为 LOD。 |

## 其他可评估结构

| 结构 | 适用性与代价 | 当前建议 |
|---|---|---|
| 轮廓裁切面片（Cutout） | 根据枝叶图案边界裁成不规则载体，减少透明空白；增加顶点、三角形和资产制作成本。 | 后续在案例贴图与自定义资产上比较，属于面片裁边方式，不必立刻增加菜单。示例见 [Stanford 图形学课程的 SpeedTree Cutout](https://gfxcourses.stanford.edu/cs248a/winter24content/media/rastpipeline/05_pipeline.pdf)。 |
| 三维枝叶模块 | 一段真实几何枝条加多片叶或针束组成可复用模块，适合近景和方向强的针叶枝；几何、动画和连接成本更高。与已讨论的“枝叶烘进一张面片”不同。 | 作为后续近景资产研究方向，不自动判定比面片快。[Epic Nanite Foliage](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage) 用可复用枝条等 Assembly 示例，但该功能明确为实验性，且依赖特定引擎。 |
| 沿中心脊延展的羽状叶（Frond） | 适合棕榈、蕨等连续叶轴，能表达弯垂、卷曲和羽片组织；制作与分布逻辑与球形叶簇不同。 | 面向后续不同植物类型的研究，不加入当前树叶簇菜单。[Unity 的 SpeedTree 9.5 说明](https://unity.com/blog/engine-platform/speedtree-9-5)介绍了羽叶卷曲和重力等操控。 |

整树 Billboard、Impostor、八面体编码视图或体素是远距表示／渲染机制，不等于本轮局部叶簇几何。遮罩、几何细分、层叠及目标平台都影响性能；[Epic 对 Nanite 内容的说明](https://dev.epicgames.com/documentation/unreal-engine/working-with-naniteenabled-content)明确讨论了植被层叠和遮罩的代价，不能只按三角面数断言某一种方案更快。

实际优先级仍是现有案例资产与 Quad／交叉载体的效果，再处理叶簇位置与枝条关系；本文的其他结构均未加入 `.blend`。
