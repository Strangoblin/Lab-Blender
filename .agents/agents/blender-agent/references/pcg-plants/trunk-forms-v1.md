# 主干形态族与主叉布局

2026-10-21后续：当前[节点模块化候选](plant-modules-v1.md)保持本版造型及随机功能，顶层整理为7个功能组；关于“功能有了但观感不足”的下一步见[真实树干数据计划](trunk-data-customization-plan.md)，表面凸起与细分见[诊断](wood-surface-diagnosis-v1.md)。本文候选与原证据继续作为准确基线。

2026-10-20。用户指出成长版树干随机严重同质化。旧实现主要在固定主干上作小幅旋转与整轴粗细变化，主叉高度、主干长短和主叉比例基本固定。本轮将树干随机升级为形态族、主叉挂点与主导段比例，而非单纯提高噪声幅度。

候选：[PCG-Trunk-Forms-v3.blend](../../../../../Data/261018-PCG-Plants/candidates/trunk-forms-v1/PCG-Trunk-Forms-v3.blend)。[12种子裸木](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-forms-v2-auto12/front-wood.png)、[12种子整树](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-forms-v2-auto12/front-whole.png)、[带标签观察页](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-forms-v2-auto12/index.html)。旧版同种子对照见[裸木](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/old-growth-v2-auto12/front-wood.png)。四行依次为蒙德、枫丹松、银杏、沉玉B，列为不同Trunk Seed，枝系／叶冠种子均固定。v3仅修正六树比较场景的相机，几何及节点与v2一致，复用关系由独立签名检查绑定。

## 使用

`PG_<key>`场景仍使用同名对象的 `Growth Tree`。新增 `Trunk Form`，建议先将 `Trunk Variation` 调至0.3–0.6，再选择形态或改变种子。`Variation=0`保留原参考布局。

每树另有 `PG_<key>_TrunkLab`，已放置六个可编辑Auto种子实例，强度0.8，其他层保持固定；可直接同框观察，再单独选择对象调节。0.8用于放大差异，S弯松树侧视会较夸张，高叉蒙德会偏细长、树冠高悬，不代表每个样本都适合常规使用。

保存场景的六树实际渲染：[蒙德](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-labs-camera-v3/Mondstadt-six-trunk-seeds.png)、[枫丹松](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-labs-camera-v3/Fontaine_Pine-six-trunk-seeds.png)、[银杏](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-labs-camera-v3/Ginkgo-six-trunk-seeds.png)、[沉玉B](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-labs-camera-v3/Chenyu_B-six-trunk-seeds.png)。四张均已实际观察，六树与种子标签完整入镜。使用 `Show Foliage` 可去叶检查木部。

| Trunk Form | 行为 |
|---|---|
| Auto | Trunk Seed从该配方允许的形态族中选择，并改变族内比例／方向 |
| Reference | 关闭树干宏观与微观变化；枝系、叶冠仍由各自参数独立控制 |
| Upright | 抑制部分参考侧向弯曲，强调直立主导和较长主干 |
| Swept | 连续偏斜／扫弯，配合主导段比例和主骨干布局 |
| S-Curve | 沿解释的主导路径连续转向，配合缓慢的垂直方向变化 |
| Low Fork | 压低现有主叉挂点，调整续干与侧向主骨干的长度平衡 |
| High Fork | 抬高现有主叉挂点，增加裸干并调整上部主骨干比例 |

枫丹松只允许Upright／Swept／S-Curve，显式选择Low／High Fork会回退Upright，保留单主导干解释。不是所有树种共用自由低叉／多主干规则。

树干种子拥有主导曲线、主要挂点、主骨干的大尺度开角／伸展、根部膨大和沿干锥度；Branch Seed继续控制枝系局部变化，Foliage Seed控制冠团。移动主叉后，后代和叶簇共同跟随，新挂点也参与成长到达门槛。

## 实现与边界

新增 `trunk_forms.py`，由 `growth_native_wood.py`共享形变接入木部和叶冠。主导曲线沿跨测量轴的累计弧长构造，截面和下游偏移使用变形后切线的proper rotation，根中心固定、基部首圈保留原朝向。Zero Variation和Reference保持参考重建路径。

这是对既有测量轴容量的形态和布局改造。低／高叉搬动现有挂点，并不插入新分叉；蒙德某根源轴在主叉后仍延续侧向，保留的原始容量会限制部分自由形态。依然没有真实年份、老树衰败、风摆或引擎性能结论。

原PCG-Growth-v2及各来源文件保持原字节。升级前九个源码模块已按SHA冻结到 [archives/growth-v2-20261019](../../scripts/pcg_plants/archives/growth-v2-20261019/manifest.json)，作为历史构建身份；当前活动源码继续正常开发，归档不是运行入口。

## 证据

- [旧版分布](../../../../../Data/261018-PCG-Plants/reports/trunk-forms-v1/old-growth-v2-distribution.json)：同12种子描述裸干比例、尖端偏移、曲率及沿高厚度比。
- [本版定向检查](../../../../../Data/261018-PCG-Plants/reports/trunk-forms-v1/trunk-forms-validation-v2.json)：v2独立重开，401／401通过；比较固定SHA旧成长版，检查形态身份、确定性、零变化还原、根位置、层级隔离及几何描述分布。
- [成长回归](../../../../../Data/261018-PCG-Plants/reports/trunk-forms-v1/growth-regression-v2.json)：同一旧成长读取器重新验证实际v2候选，562／562通过，覆盖成长前沿、父子存在、UV缝、显示和个人Smooth Normal。
- [形态族多视角](../../../../../Data/261018-PCG-Plants/previews/trunk-forms-v1/trunk-forms-v2-families/index.html)：蒙德与枫丹松，固定Seed7，参考／直立／偏斜／S弯／低叉／高叉的前／侧／后观察。
- [相机迁移回执](../../../../../Data/261018-PCG-Plants/reports/trunk-forms-v1/camera-migration-v3.json)与[独立v2／v3签名和取景检查](../../../../../Data/261018-PCG-Plants/reports/trunk-forms-v1/camera-revision-v3.json)：55／55通过，限制改动为四个比较相机；119网格、23节点组、21材质、18图像、275个非目标对象、17场景、2文本及实际24树／24标签几何相同，再复用上述401／562项报告。
- 最终候选／恢复、来源保护、脚本与证据身份见 [delivery-v3.json](../../../../../Data/261018-PCG-Plants/reports/trunk-forms-v1/delivery-v3.json)。

已实际观察同画幅旧／新12种子木部和整树、形态族前／侧／后图。新样本可区分短干低叉、长干高叉、单向扫弯及S形，差异传递到完整树冠。各树裸干高度／树高的跨种子范围从旧版约0.0166／0.00122／0.0195／0.00317，扩大至0.2396／0.03153／0.1445／0.2955；这些只是描述变化幅度，不能单独当作美术质量判据。同族仍能看出参考枝序，当前称主干形态随机增强，不声称拓扑已自由生成。

v1中间候选曾出现整树随机逐顶点重抽的问题，造成主干锯齿和叶缝裂开；其视觉及失败回归证据保留，不作为交付。Blender 5.2的Random Value节点，未接线ID会使用隐式点身份，写默认0不能代替常量接线。本版所有整树随机显式接缓存Integer0，检查同一树的形态族只有一个值。仅有限／非仿射变化检查不足以发现全部形态问题，因此去叶多种子图是必要证据。
