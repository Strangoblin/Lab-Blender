# 数据原型驱动的树干随机 v1

2026-10-21启动，2026-10-23完成v2保存、独立重开与有限图像观察。针对“树干随机功能成立，但缺乏观感”，把默认Auto从通用形态族切换为“配方对应原型 → 原型内相关变化”。保留游戏资产的分枝容量与叶冠组织，不把6棵实树样本解释为物种总体分布。

候选：[PCG-Trunk-Prototypes-v2.blend](../../../../../Data/261018-PCG-Plants/candidates/prototype-random-v1/PCG-Trunk-Prototypes-v2.blend)。来源为已接受的[Modules-v1](plant-modules-v1.md)，原文件与外部原型不覆盖；同目录`recovery/`保存独立恢复副本。构建、独立读取与观察记录见[本轮证据](../../../../../Data/261018-PCG-Plants/reports/prototype-random-v1/README.md)。v1是发现主叉容量边界问题的中间文件，v2修正挂点映射，不作为两个并列推荐版本。

## 操作

选择四个主场景中的生成对象，在`Growth Tree`修改器中操作：

| 控制 | 当前行为 |
|---|---|
| `Trunk Form = Auto` | 使用本轮数据原型模式 |
| `Trunk Prototype = Auto` | `Trunk Seed`在当前配方的数据池中选原型，并决定朝向与原型内变化 |
| `Trunk Prototype`指定名称 | 固定原型，改变`Trunk Seed`只观察该原型内的相关变化 |
| `Trunk Variation` | 从原资产骨架向目标形态混合；0精确恢复原骨架，1完整施加受限形变 |
| `Trunk Form = Reference` | 完全保持原树干形态 |
| 其他五种`Trunk Form` | 沿用旧Upright／Swept／S-Curve／Low Fork／High Fork算法，忽略新Prototype菜单 |
| `Branch Seed / Foliage Seed` | 保持原独立层级：枝系变化不改树干，叶冠变化不改木部 |

四个`PG_*_TrunkLab`继续提供六种子比较；新增四个`PG_*_PrototypeLab`提供固定原型裸木，统一Seed 7、Trunk Variation 1，枝系／叶冠Variation 0，默认关闭叶部。默认打开蒙德PrototypeLab。主生成对象原调参保留，尤其蒙德Trunk Seed 22与三层Variation 1；因此其余主对象若原Variation为0，打开后仍会保持原结构，需要提高Trunk Variation才能看到本轮效果。

结构与叶片的独立调试、统一叶色及个人GeoTree的Smooth Normal延续。主文件可交互编辑，无需运行脚本。新增库数据在构建时编译入原生GN，运行时不依赖JSON读取、Python驱动或网络。

## 原型及适用范围

| 配方 | Auto及可固定的数据池 | 依据与限制 |
|---|---|---|
| `Fontaine_Pine` | `PSYL-S1P1-T01 / T02 / T03` | 欧洲赤松TLS树干点，Zenodo 3701271，CC BY 4.0；仅有观测树干，不含实测分叉和完整树高 |
| `Mondstadt / Chenyu_B` | `OAK-CGFEL-B3 / B4 / B5` | 橡树QSM圆柱CSV，Zenodo 17491805，CC BY 4.0；精确学名未确认，父子连接及主要叉点由端点／order推断 |
| `Ginkgo` | `ASSET-Ginkgo` | 已确认资产的主导骨干；尚无真实银杏数据校准，不混入橡树原型 |

库共9条：上述7个运行时原型，另有`ASSET-Mondstadt / ASSET-Chenyu_B`两个资产对照，保留在数据层，不列入自动池。[库文件](../../../../../Data/261018-PCG-Plants/generated-trunk-data/prototypes-v1/library.json)最终SHA256为`70984c769a5c6cf792194d7452e980b8a59afc13a5fdfb368b073e65786d42ff`；原始数据、许可及提取误差见[来源说明](../../../../../Data/261018-PCG-Plants/sources/trunk-prototypes-v1/README.md)和[数据计划](trunk-data-customization-plan.md)。

[六实测原型投影](../../../../../Data/261018-PCG-Plants/previews/prototype-random-v1/source-projections/measured-profiles.png)包含原始／拟合路径、半径及QSM推断连接。各行横轴尺度不同且明确标注，不能据此比较真实侧偏幅度。赤松样本的真实侧漂较小；B3／B4的QSM补连接与上部拟合有不确定性，B5更连续。运行时13点平滑表达不等于恢复了未测量部分的真值。

## 形变规则

树干Seed先确定原型和整体朝向，再抽取整树固定的vigor／balance／lean三个变量，联动主干尺度、收分、主要骨干长度和展开角；各主要轴仅增加小幅稳定残差。原型模式不叠加通用周期波形或逐点噪声。成长和删减不会重新抽取原型身份。

13点中心线编译为C1三次Hermite曲线与解析切线；垂向、半径采用单调限制。坐标先从原型归一化恢复，再按原配方的主导路径弧长缩放，不把局部树干样本当成整树树高。超出测量区间使用端点切线延伸，避免把连续轴堆到末端。

逆向骨架的某些轴在主导段之后仍包含侧向尾段。只有解释为主导段的前缀套用原型；后段保留实测走势，并按截点旋转和导数尺度输运，原尾段收分保留。主干续接位置保持，主要侧枝叉点按端点保持的两段单调映射调整，先限制目标首叉，再计算各挂点；两段斜率至少0.30，保留原挂点间距的30%，不会以逐挂点硬截断新增共点。这个阈值是开发约束，不是测得的物种统计。超出主干前缀容量的实测叉位受限应用；尾段挂点保持原参数。原型与原半径之比限制在0.72–1.28后再混合，避免放大QSM粗细误差。

木部与叶冠共用一个Deform，原有7功能组和9节点顶层延续。保留稳定轴ID、父子关系、叶片家族／UV缝配对及Growth时间线。可读取`pg_trunk_prototype`（配方内1起编号；旧形态／Reference为0）、`pg_trunk_prototype_mix`和三个latent属性定位当前选择；Variation为0时仍可看到所选ID，但混合量为0。`pg_path_anchor_uN / pg_path_frontN`另存每层实际挂点与生长前沿，供检查父枝到达、顺序及原有共点；旧`pg_trunk_anchor_u`只表示自身轴参数，不能误当作父挂点。

## 验收与边界

从磁盘独立重开v2，614／614项检查通过：零强度／Reference精确回到Modules-v1、旧五形态不变、自动与固定原型选择、种子稳定、三层独立、成长前沿、叶片UV缝及个人Smooth Normal。四个PrototypeLab的场景、对象／标签、相机与保留标记均在重开后核验。中间v1缺失的实验场景在v2重建并显式保留。生成器对象无驱动，原场景灯光驱动与旧文件完整一致；没有把既有灯光表达式误称为生成器Python依赖。

[前后切换对比](../../../../../Data/261018-PCG-Plants/previews/prototype-random-v1/comparison.html)固定六种子及机位，提供正／侧面和裸木／整树；[固定原型各六种子](../../../../../Data/261018-PCG-Plants/previews/prototype-random-v1/pinned-prototypes/index.html)用于区分原型间差异和原型内变化。

96张升级后对照与72张固定原型预览已生成；前后96对相机／画幅数值完全相同。实际观察采用8-bit、最长边不超过1536的图板，看到木部连续、冠叶整体跟随，未见画框截断、明显悬空脱枝或新增主叉共点挤堆。数值检查与观察分别记录，缩略图不能排除接点的小裂缝／穿插。**新版Auto比旧版夸张形态更收敛，不能声称已全面消除同质化。** 尤其3个赤松TLS原型均近直立、银杏仅一个资产骨干，明显轮廓差异仍小；下一批应补充有特征且合格的物种／情境原型，而非继续放大通用噪声。

本轮保持原分枝数量与祖先关系，主要叉点不能超出原配方的主导段容量；不会从QSM完整重建所有枝条。赤松数据不支持实测叉点，银杏尚为资产回退。仍需后续扩充经过人工筛选的物种／情境原型，并独立处理[木表面凸起与接头](wood-surface-diagnosis-v1.md)；本轮未融合接枝或增加细分。
