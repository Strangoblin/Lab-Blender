# 植被节点模块化与树干表面后续

2026-10-21（10月20日启动）。用户确认随机功能后，要求按树干数据改善观感、解释表面凸起与细分，并参考建筑PCG整理真实节点组。本轮将节点按职责拆分，保持此前造型；表面问题与树干数据分别形成可复核诊断和下一步方案。

候选：[PCG-Plants-Modules-v1.blend](../../../../../Data/261018-PCG-Plants/candidates/module-refactor-v1/PCG-Plants-Modules-v1.blend)。仍从 `PG_Mondstadt / PG_Fontaine_Pine / PG_Ginkgo / PG_Chenyu_B` 及各自 `TrunkLab` 进入，选择树对象的 `Growth Tree`，在 Geometry Nodes 编辑器按 Home 查看整体。每个功能组可 Tab 进入；原参数、菜单、独立叶部／结构调试及10个输出保留。

## 结构与修改入口

借鉴建筑PCG的阶段职责与显式数据交接，植被顶层分为7个功能组。它们是实际被调用的Geometry Node Groups，组间以Geometry和明确常量交接；内部计算并未仅用Frame包围。

四树顶层均为9节点／71连线（7功能组及输入／输出），原来分别为3236／4173／3158／4994节点。内部共享Deform按原测量深度仍有1388／1846／1388／2304节点；本次只整理职责与共享实现，不声称消除全部内部复杂度或提升运行性能。

| 功能组 | 职责与以后适合修改的内容 |
|---|---|
| Controls | 一次定义Debug／Structure／Trunk Form菜单，解析合法整树形态，输出常量模式 |
| Sources | 从实测点骨架生成参考曲线，读取叶片宿主及小叶片家族；后续原型数据的读取入口 |
| Deform | 共用树龄／主干／枝系形变、挂点跟随、根位置及稳定随机身份；以后接入物种原型约束 |
| WoodSurface | 骨架截取、半径／截面采样、曲线成网、实测环重定位、木部材质与分层输出；以后修截面、接枝和木部细分 |
| CrownDistribution | 在骨架约束下生成冠团位置、密度、大小与幼叶阶段，调用同一个Deform组 |
| FoliageSurface | 小叶片家族装配、实测形变、UV／源法线、个人Smooth Normal与叶部材质 |
| Assembly | 原顺序装配、Show开关、Structure选择和全部公开输出；不重抽随机、不改挂点 |

```mermaid
flowchart LR
    C[Controls] --> D[Deform]
    S[Sources] --> D
    D --> W[WoodSurface]
    S --> CD[CrownDistribution]
    C --> CD
    CD --> F[FoliageSurface]
    S --> F
    W --> A[Assembly]
    F --> A
    CD --> A
    C --> A
```

图中省略了尺寸等常量和多输出连线。CrownDistribution内部调用与木部相同的Deform节点组，不复制另一套几千节点的数学。`pg_axis / pg_u / pg_center / pg_frame_* / pg_radius_scale / pg_alive`等数据在各自输入Geometry上求值并存储后跨组传递；叶冠的`Extra U`是显式POINT字段。随机仍使用稳定部件ID和分层Seed，未改为按求值Index抽样。

外部输出保持 `Geometry / Skeleton Curves / Stems / Foliage / Hosts / Trunk / Boughs / Twigs / Crown Hosts / Family Instances`。源骨架、运行时宿主与成品表面分开，使后续换树干数据和修表面有明确入口。

## 成网、凸起与细分

当前确实采用曲线成网，实际链路是“测量点 → 曲线 → Curve to Mesh → 实测截面Set Position → 光滑着色”。最后的截面重定位与每轴独立封口，导致它和PCGFlower的普通扫掠面并不完全相同。

完整解释与近景见[树干表面诊断](wood-surface-diagnosis-v1.md)。已证实部分分叉截面有明显轴向跨度，旧半径估计把这部分也算进圆管半径；`Source Profile=0`甚至会让蒙德叉口更鼓。木部各枝轴仍为独立网格分量。个人Smooth Normal用于叶部，未制造木部凸起。

后续先修正垂直于中心线的截面拟合与半径，处理主叉过渡和内部端盖；再在WoodSurface中接纵向采样、同步周向轮廓采样及可选Subdivision Surface。细分放在截面重定位之后、木叶合并之前。当前12个截面样本与索引绑定，不能只把圆的分辨率改为24；单独增加曲线采样也不会自动抹平原折线。未焊接的枝轴不会因细分而自动融合。

本候选保留原表面作为等价基线，没有将上述表面问题记作已修复。

## 数据定制随机

[树干数据与定制计划](trunk-data-customization-plan.md)已核实赤松树干TLS、Wytham与橡树QSM、TreeML等入口，并区分真实内容、物种映射、情境和许可。先选少量固定裸木，按物种／林分或开阔情境建立原型卡，再在同类原型内相关取样中心线、收分、主叉与续干。当前通用S弯不继续作为所有树形的共同默认。

数据来源和取得状态见[来源清单](../../../../../Data/261018-PCG-Plants/reports/trunk-data-20261020/sources.json)。点云／QSM须经过清洗和原型还原，不能把点云噪声或圆柱接缝直接复制成树皮。新资料不代表已标定完整物种分布。

已通过HTTP Range取得[一个欧洲赤松stem-only原始小样](../../../../../Data/261018-PCG-Plants/sources/field-trunk-sample-v1/README.md)：159,683点，约7.35MB，CC BY 4.0，原ZIP成员CRC与独立SHA均匹配，累计传输约3.11MB。`h`覆盖到16m只表示扫描覆盖，不作为核实树高；它尚未拟合成中心线、补全枝序或接入生成器。

## 保存、验证与边界

操作前检测到用户在旧v3中有未保存调参。已用保存副本方式冻结[用户会话](../../../../../Data/261018-PCG-Plants/candidates/module-refactor-v1/recovery/user-session-before-modules-20261020.blend)，原GUI文件和dirty状态保持。独立[差异记录](../../../../../Data/261018-PCG-Plants/reports/module-refactor-v1/session-delta.json)确认节点、网格、材质和registry与接受v3相同，唯一造型输入变化是用户的蒙德种子22及三层Variation=1。新候选沿用这份调参；与候选同字节的恢复副本另存于 `recovery/PCG-Plants-Modules-v1.blend`。

源码入口为 `growth_modules.py / upgrade_growth_modules.py`，活动 `build_growth.py`也使用同一模块工厂；木部和叶部阶段函数保留此前构造顺序。升级前九个活动模块已按SHA归档至[pre-modules归档](../../scripts/pcg_plants/archives/trunk-forms-v3-pre-modules-20261020/manifest.json)。旧v3、个人GeoTree、PCGFlower和建筑资产不作为写入目标。

独立读取器 `validate_modules.py`不导入构建器；对比10个公开输出、成长、形态族、三层随机／密度、截面、尺寸、Smooth Normal、显示和菜单。[验证报告](../../../../../Data/261018-PCG-Plants/reports/module-refactor-v1/validation-v1.json) **340／340通过**。分组前四树各78个输出快照已绑定源SHA及读取器／依赖身份，准确复用312份原快照，再在独立新进程评估候选312份；实际坐标／拓扑、命名属性、UV、材质和corner normals逐项一致。节点整理不自动增加新分叉拓扑、真实树龄或表面融合能力。

候选SHA为 `ce65ec112a369f2d499a1424f4df0a65623834f47dd0cbb5b236ac187244fdce`，恢复副本同字节。构建与来源保护见[回执](../../../../../Data/261018-PCG-Plants/reports/module-refactor-v1/build-v1.json)，最终来源／证据身份见[交付清单](../../../../../Data/261018-PCG-Plants/reports/module-refactor-v1/delivery-v1.json)。
