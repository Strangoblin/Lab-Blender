# 261018-PCG-Plants

**当前正式入口**：[PCG-Plants.blend](PCG-Plants.blend)、[使用说明](FORMAL.md)、[独立叶簇物体](../../.agents/agents/blender-agent/references/pcg-plants/branch-cluster-object-20261029.md)、[四种载体及案例切换预览](previews/cluster-quad-20261029/types/index.html)。Cluster 现有 Quad、双交叉、三交叉、三菱形；树叶层也可选择原案例或自定义网格。[其他结构评估](../../.agents/agents/blender-agent/references/pcg-plants/foliage-structure-review-20261029.md)仅作资料，不加入文件。默认枝根连接改善；表面极低段数或少数随机组合仍可能有缺口，叉口未焊接。本次兼容性186项、模式96项和正式重开45项通过。

**最新曲线实验入口**：[单Curve／六参数共用工作流](experiments/unified-curves-v1/README.md)已于2026-10-25原位升级。直接在Curve Generator的 **Curve Segments per Unit** 设置曲线每世界单位段数，与Surface Quality独立；Apply脚本只冻结当前结果，无需脚本配置。默认四树589曲线点／3986面，106项增量检查＋47项正式读回通过；[密度／应用预览](experiments/unified-curves-v1/previews/curve-modifier-density-20261025/index.html)保留人工对照。曲线／表面分离和导出继续保留，原生Apply菜单仍受Blender限制。生产主线独立，下文旧实验描述为对应版本的历史状态。

风格化 PCG 植被研究：树木、灌木、草本／花草与藤蔓。以曲线组织骨架，以实例组织器官。**GeoTree 与 PCGFlower只作为功能原型，结构原型来自真实物种**，首批研究松树与橡树。

**独立形态实验**：[宏观主干随机](experiments/bezier-cone-v1/README.md)继续原位升级现有实验v2：整树共用四点主曲线，显式主导链和侧向尾段保留，首枝挂点在已有容量内重映射；宏观／枝级控制点／表面种子独立。七项宏观参数放在展开面板，旧四点偏移收入高级折叠区。Macro Variation=0精确回退，蒙德Live保留6／8，对照统一65／32。[四树三种子正侧预览](experiments/bezier-cone-v1/previews/macro-handdrawn-v1/macro/index.html)供人工观察；此实验仍不替换生产主线。

**独立手绘版**：[三层世界空间曲线](experiments/handdrawn-curves-v1/README.md)已原位升级为树干／树杈／树枝三个源物体，各物体内可自由绘制多条样条，没有固定枝条槽位。按源的完整世界矩阵计算位置、弧长、父枝查询和扫掠，保留实际手绘位置；父半径识别只限制粗细，不吸附移动曲线。原生编辑实时更新，无脚本刷新；60项独立检查与20项最终读回通过，[源线／表面／宿主变换对照](experiments/handdrawn-curves-v1/previews/world-levels-v1/index.html)已实际查看。核心节点由OpenCode制作，Codex完成修正、集成与迁移；个人Smooth Normal及旧模板快照保留，接枝仍为独立封口管。

**当前主线：数据原型驱动的树干随机。**[打开 PCG-Trunk-Prototypes-v2.blend](candidates/prototype-random-v1/PCG-Trunk-Prototypes-v2.blend)，[使用说明](../../.agents/agents/blender-agent/references/pcg-plants/trunk-prototypes-v1.md)。`Trunk Form=Auto`按配方从3棵赤松或3棵橡树数据原型中选择，再作整体相关变化；新`Trunk Prototype`可固定原型，银杏暂用资产骨干。原有三层Seed、Growth、7个功能组与9节点顶层保留。默认打开蒙德固定原型裸木场景；四个`PG_*_PrototypeLab`与六种子`TrunkLab`供人工观察。主场景原调参延续，蒙德种子22及三层Variation=1保持；其余原强度为0的主对象需提高Trunk Variation观察新模式。

[同机位前后对比](previews/prototype-random-v1/comparison.html)可切换正／侧面与裸木／整树；[固定原型各六种子](previews/prototype-random-v1/pinned-prototypes/index.html)隔离树干层，[来源投影](previews/prototype-random-v1/source-projections/measured-profiles.png)显示实际拟合与QSM推断界限。原型库115项、保存后独立检查614项通过，2026-10-23完成有限图像观察；证据见[本轮记录](reports/prototype-random-v1/README.md)。新Auto比旧夸张形态收敛，尤其松类差异仍小，不宣称已全面解决同质化。`Trunk Variation=0`回到原结构，`Reference`与旧五种显式形态保留；本轮保持分枝容量，未将6个样本解释为真实物种总体分布。

此前[PCG-Plants-Modules-v1.blend](candidates/module-refactor-v1/PCG-Plants-Modules-v1.blend)及[模块说明](../../.agents/agents/blender-agent/references/pcg-plants/plant-modules-v1.md)继续保留：340项检查、312对输出快照一致，属于准确的模块化基线，不作为新非零随机的验证结果。

当前木部已是曲线成网，额外以实测截面重定位。凸起、独立接枝和细分位置见[表面诊断](../../.agents/agents/blender-agent/references/pcg-plants/wood-surface-diagnosis-v1.md)与[近景图板](previews/wood-surface-20261020/clay-closeups.png)；截面半径和接枝修正仍留作独立表面改造。[树干数据计划](../../.agents/agents/blender-agent/references/pcg-plants/trunk-data-customization-plan.md)记录历史研究及本轮实际接入，[新数据与署名](sources/trunk-prototypes-v1/README.md)逐项说明原始覆盖、许可与推断误差。

此前[PCG-Trunk-Forms-v3.blend](candidates/trunk-forms-v1/PCG-Trunk-Forms-v3.blend)、[12种子裸木](previews/trunk-forms-v1/trunk-forms-v2-auto12/front-wood.png)、[12种子整树](previews/trunk-forms-v1/trunk-forms-v2-auto12/front-whole.png)与[主干形态说明](../../.agents/agents/blender-agent/references/pcg-plants/trunk-forms-v1.md)保留为准确基线。直立／偏斜／S弯／低叉／高叉和Auto及三层随机延续；常用强度建议0.3–0.6，比较场景的0.8为放大差异。单主导干针叶配方限制低／高叉，分枝容量仍沿用测量基线。

此前[PCG-Growth-v2.blend](candidates/growth-v1/PCG-Growth-v2.blend)、[成长序列](previews/age-randomization-v1/growth-v2/growth.png)、[三层随机交接](../../.agents/agents/blender-agent/references/pcg-plants/growth-v1.md)继续保留。Growth控制相对成长阶段，三个Seed与独立语义／叶部调试延续；默认Growth=1且Variation=0保持参考布局，真实年份和新增分枝拓扑仍在后续。

此前[PCG-Reverse-v2.blend](candidates/reverse-assets-v1/PCG-Reverse-v2.blend)、[参考／生成对照](previews/reverse-assets-v1/material-v2/overview.png)与[逆向交接](../../.agents/agents/blender-agent/references/pcg-plants/reverse-assets-v1.md)保留为准确成树结构基线。新版本在其上补主导路径、骨干／细枝和39／49／54／53个语义冠团，不回写旧候选。

此前通用[PCG-Generators-v3.blend](candidates/generators-v1/PCG-Generators-v3.blend)、[树木总览](previews/generators-v1/generators-v3/overview.png)及[程序叶图](previews/generators-v1/leaf-atlases-v3/generated-atlases.png)保留。[原生成器说明](../../.agents/agents/blender-agent/references/pcg-plants/generators-v1.md)记录夏栎／云杉骨架、Folded／Crossed和离线叶图能力，不作为本次四资产结构接近度的证据。

参考资产还原已由用户确认：[RARA-Reference-v2.blend](candidates/reference-restoration-v1/RARA-Reference-v2.blend)，四个 `PCGR_*` 场景对应蒙德阔叶树、枫丹松、银杏和沉玉谷B树。[还原使用说明](../../.agents/agents/blender-agent/references/pcg-plants/reference-restoration-v1.md)。它继续作为外观与结构组织对照，不当作真实物种鉴定。

树类首轮PCG基线：[打开 Trees-v2.blend](candidates/tree-pilot-v1/Trees-v2.blend)，[查看总览](previews/tree-pilot-v1/trees-v2/overview.png)。默认场景 `PCGT_Trees`，选择 `PCGT_PSYL / PCGT_QROB`，在 `PCG Tree` 修改器中调整尺寸、结构／器官种子、器官密度和Smooth Normal。

两种树分别采用欧洲赤松的主导干／枝轮与夏栎的短共干／多优势骨干。首版固定分枝拓扑，原生GN实时控制形态与器官；保留个人GeoTree参考场景。独立重开及范围内数值检查通过，六张预览已实际观察，当前仍是研究候选，冠形、枝杈接缝和材质继续改进。完整使用与验证见 [树类试点交接](../../.agents/agents/blender-agent/references/pcg-plants/tree-pilot-v1.md)。

整体设计与后续阶段见 [研究与开发计划](../../.agents/agents/blender-agent/references/pcg-plants/research-plan-20261018.md)，花草／灌木／藤蔓尚未接入本试点。

叶片优化的 [RARA参考研究与叶簇计划](../../.agents/agents/blender-agent/references/pcg-plants/foliage-cluster-optimization-plan.md) 保留设计依据。单夏栎末枝五载体和通用双生成器为此前支线；当前四树逆向复用参考图集与小型叶片家族，以完整仿射和实测形变组装，木部由曲线和截面重建。Trees-v2、参考还原及个人Smooth Normal来源保持。

| 资料 | 用途 |
|---|---|
| [真实物种结构卡](../../.agents/agents/blender-agent/references/pcg-plants/species-reference-cards.md) | 松／栎的真实结构、物种识别与风格化边界 |
| [来源记录](sources/manifest.json) | 官网／个人GeoTree及外部PCGFlower的准确身份、版本与许可状态 |
| [官网GeoTree 0.71](sources/geotree-official-0.71/GeoTree_0.71.blend) | 2026-10-18从作者维护主题下载的原版对照 |
| [个人GeoTree 0.71保护副本](sources/geotree-user-0.71/GeoTree_0.71.blend) | 原字节保留用户加入的Smooth Normal功能，不被官网下载替换 |
| [原型静态检查](reports/research-20261018/) | 节点、接口、依赖、Smooth Normal增量与原始读回JSON |

官网核查时仍标0.71为最新版。当前开发直接以个人版为功能来源，保留原版对照；外部原型未回写。[树类运行及验证证据](reports/tree-pilot-v1/README.md)与早期静态资料分开记录，未做生产性能基准。

建议顺序：真实物种研究卡＋功能原型保真／Smooth Normal迁移 → 松／栎及选定花草的确定性结构 → 风格化样例 → 共同曲线／宿主接口和隔离种子 → 灌木、草丛、引导曲线藤蔓。开发实现归 `.agents/`；本目录保存资产、来源、候选和研究证据。
