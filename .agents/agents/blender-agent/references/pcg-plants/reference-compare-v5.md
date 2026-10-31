# 原叶簇恢复、真正原版对照与曲线拟合范围

2026-10-26。[正式文件](../../../../../Data/261018-PCG-Plants/PCG-Plants.blend)已更新并重新载入，默认打开蒙德并排场景。**用户最新限定：现阶段只要求曲线层大致符合案例，不要求表面、叶冠或网格完全相同。** 后续拟合以主干走势、主要分叉位置、枝条方向与长度为准；下文数值只作诊断，不作为美术门槛。

## 当前内容

四个程序案例恢复各自原始叶簇网格、UV与原代理法线，保留原布局绑定；只有手绘继续使用6点／12边／3张正交菱形面。手绘原型库已与蒙德库分开，后续不会因改其中一个而改变另一个。

在 `PCGP_Mondstadt`、`PCGP_Fontaine_Pine`、`PCGP_Ginkgo`、`PCGP_Chenyu_B` 场景中，**左侧PCG，右侧真正原版**。对照集合为 `PCGP_<案例>__OriginalReference`，位于产品Collection之外；Append最终三层资产时不会带上原版。两个对象按同一测量根位置对齐，仅整体横向平移，尺度与朝向保持。

原版直接来自用户的 `C:/Users/29121/Downloads/RARA的终极仿原神植物/20240501 Blender仿原神卡渲树.blend`，SHA `9913811ccea08cb641630564d8d8443bce4057963fb29db89ef10cf26ff6680a`。本轮[来源快照](../../../../../Data/261018-PCG-Plants/sources/reference-compare-v5/original-assets.blend)字节相同，没有把PCGR还原候选或PCG产物称为原版。

| 案例 | 真原叶对象 | 真原木对象 |
|---|---|---|
| 蒙德 | 蒙德树01 | 蒙德树01.001 |
| 枫丹松 | 枫丹松树01.001 | 枫丹松树01 |
| 银杏 | 归离原A银杏树叶 | 归离原A银杏树干 |
| 沉玉B | 沉玉谷B树叶 | 沉玉谷B树干 |

原始材质、图集与驱动保留。嵌套全局驱动器依赖“风方向”“主光”和frame：必须与八个原对象**同一轮Append显式导入这两个对象**，否则driver target会变None。四个对照场景设源帧480，依赖对象隐藏但不排除求值，避免额外照明与控件干扰。原4.1材质经5.2转换，不声称原4.1像素复原。

## 身份、恢复与检查

正式／候选5／恢复SHA：`6b607bc3b66b1228500c71d6e1c669b14661a1f176c2790d2efb979604519e09`。

本轮输入为用户新保存的 `1fe4a2a64e1914398f147e5f41210d0b8fa33874fc58278d1a31579eb21dbbfc`，保留手绘曲线、配色、随机参数、Surface Float Curve及Smooth面板。用户在该输入中已再次删除手绘作者修改器，本轮按实际修改器栈保留，并修正旧manifest仍声称存在的记录。

- [输入快照](../../../../../Data/261018-PCG-Plants/sources/reference-compare-v5/user-formal.blend)、[修改前恢复](../../../../../Data/261018-PCG-Plants/recovery/reference-compare-v5/before/PCG-Plants.blend)、[修改后恢复](../../../../../Data/261018-PCG-Plants/recovery/reference-compare-v5/PCG-Plants.blend)。
- [独立281项检查](../../../../../Data/261018-PCG-Plants/reports/reference-compare-v5/validation-4.json)全部通过：原叶位置最大误差约1.9e-7、源索引／全部UV／原法线，手绘数据及输出不变；八原版mesh、corner normals、递归材质输入／输出／驱动及目标值、packed图集；根对齐、左右间距、依赖隐藏和帧状态。
- [正式重开](../../../../../Data/261018-PCG-Plants/reports/reference-compare-v5/formal-readback.json)45／45；[发布回执](../../../../../Data/261018-PCG-Plants/reports/reference-compare-v5/release.json)绑定同字节文件。
- [编辑器载入](../../../../../Data/261018-PCG-Plants/reports/reference-compare-v5/editor-reload.json)成功；载入后GUI报告dirty=true，没有再保存GUI覆盖候选。

早期候选的四个原材质检查失败，原因是遗漏驱动器目标；没有降低核对标准，补齐同轮Append及求值依赖后通过。候选5另隐藏辅助对象，原驱动保持有效。

## 对照与已完成的有限实验

[八张并排预览](../../../../../Data/261018-PCG-Plants/previews/reference-compare-v5/final-5/index.html)包含四树的原材质整树和统一黏土裸木；均1440×960、8-bit，绑定正式SHA。主线程实际看了当前蒙德整树；前一候选还看过蒙德裸木，独立复核看过松裸木和沉玉整树，后者仅作为历史观察，不移作当前图像等价证明。

[曲线／表面采样诊断](../../../../../Data/261018-PCG-Plants/reports/reference-compare-v5/fit-baseline-5.json)在RAM内比较当前4／4、12／4、4／12、12／12段数，未改变保存的参数。原版B遮罩九视角192像素轮廓中，四案例恢复后的叶冠IoU为1，逐角位置／UV检查通过；这是恢复完整性的证据，**不是后续曲线拟合必须达到的指标**。

| 案例 | 木部有限采样mean | P95 | 12／12后的mean |
|---|---:|---:|---:|
| 蒙德 | .119578 | .286505 | .121374 |
| 枫丹松 | .040858 | .105192 | .040673 |
| 银杏 | .109505 | .269349 | .108982 |
| 沉玉B | .123154 | .306824 | .122045 |

单位为当前世界米制单位；双向点到三角面距离是有限样本，并非Hausdorff界或精确形态误差。两层都提高至12时，P95改善约0.8～2.3%，说明单纯增加面数不能代替曲线形态调整。曲线加密还会稍改绑定插值，故本轮没有据这些实验自动替换用户参数。

## 下一步按用户限定执行

1. 以真正原木为可视参照，逐案例调整曲线骨架：主干弯曲方向、主要分叉高度、主枝展开方向与大致长度。继续保留根部方向和父挂点约束，不要求逐顶点逆向。
2. 保持现有四点Bezier与少量语义参数；只有单段曲线明显表达不了主要转折时，才考虑有限分段，不恢复全部测量噪声或大量控制点。
3. 叶簇沿当前骨架的分布先保证冠形层次大致相符；已有原布局作为参考，不因追求数值等价而锁死半程序／手绘流程。
4. 表面截面、根部外扩和叉口差异暂只观察。它们不属于本阶段“曲线大致符合”的硬验收，不开展全局F精密优化、非圆截面重建或叉口融合。

## 实现与分工

`formal/reference_compare.py`完成原叶恢复、手绘库隔离、原版Append与并排放置；`build.py`及原v3升级流程同步改为只替换手绘载体，今后新构建也保留四案例原簇。`preview_reference_compare.py`渲染只读对照，`measure_reference_fit.py`运行有限诊断。

OpenCode Go `opencode-go/deepseek-v4.1-flash`、low，session `ses_e879f15c9ffeHBvK1pS0gBbMuY`，在 `working/reference-compare-v5/opencode/` 提供有界 `fit_metrics.py` 草稿。worker做AST与数值helper检查，未运行Blender；协调端复核后整合并在候选上运行。原版追溯与281项reader独立完成。无Git暂存／提交或外部原文件写入；原文件读取前后SHA一致。
