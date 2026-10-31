# 材质颜色、独立Smooth面板与手绘曲线修改器

> 历史修订：当前正式入口为[原版对照v5](reference-compare-v5.md)，四案例原叶簇已恢复；手绘修改器栈按最新用户输入保留。

2026-10-26，根目录[PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/PCG-Plants.blend)已更新并在确认GUI没有新编辑后重新载入。正式SHA为 `6e125a549b47456f80827e62f8e0ed8af3ffb86c8986886e6af3681883397d9e`。

## 用户设置与恢复

本轮基于用户新保存的 `915e8ebfacd6c13c04b52f1687ea962386f3794c69704033fcfb230e106eefad`，不是之前发布的c94d1e45。用户当前手绘六样条／390控制点、Seed1、Strength1、Density2、Scale2、Width约.36、Direction Bias0及已有Radius原样保留。

- 输入：[user-formal.blend](../../../../../Data/261018-PCG-Plants/sources/ui-material-v4/user-formal.blend)。
- 修改前恢复：[before/PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/recovery/ui-material-v4/before/PCG-Plants.blend)。
- 修改后恢复：[PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/recovery/ui-material-v4/PCG-Plants.blend)，与正式文件／候选相同。
- [发布回执](../../../../../Data/261018-PCG-Plants/reports/ui-material-v4/release.json)记录SHA；[编辑器载入回执](../../../../../Data/261018-PCG-Plants/reports/ui-material-v4/editor-reload.json)返回目标文件载入成功。载入后GUI报告dirty=true，没有再次保存GUI覆盖验证候选。

## 用法

**颜色归材质。** Leaf Color已从GN接口及默认几何属性链移除；选择Foliage物体，在材质属性或着色器编辑器调整 **Leaf Surface → Color** 默认值。Foliage有实际材质槽，GN Set Material引用同一个材质。四树与手绘保留各自旧颜色；手绘和蒙德使用独立材质，避免两个旧Leaf Color不同却共用一份材质而互相改色。

普通颜色输入无Attribute连线；原B遮罩、图集、纯色shader、法线与透明方式保留。白遮罩／法线Debug使用 `pcgp_debug_color` 与 `pcgp_debug_color_enabled` 专用字段，在共享shader内部临时覆盖颜色；Debug0及单簇Debug3用材质默认色。Debug3显式设置当前宿主的材质。

**Smooth Normal独立。** 同名面板只含Smooth Normal和Normal Scale，默认展开。接口默认与五个实例都设为True，个人 `PGR_Smooth_Normal_User` 功能保留。Distribution面板只留冠域、方向、密度及尺寸参数。

**手绘曲线层。** 历史正式构建一直将Handdrawn的curve_modifier设为None，没有证据说明用户误删了旧生成器。本轮补上 **PCG Author Curve**，接收当前物体内所有作者样条，`Resample=False`默认完整透传；启用后按 `ceil(世界样条长度×段数)+1`、最低2／最高65537点重采样，独立于Surface段数。

世界变换只用于测量副本的长度，Sample Index在Curve域把长度对应到原几何；实际Resample原局部曲线，Radius使用原生插值，避免空间往返及通用属性重写Cardinal／B-spline半径。作者修改器不使用程序生成器名称／标记，内嵌Apply识别为已可编辑并安全返回；编辑、删除和新增手绘样条照常传到Surface／Foliage。

## 验证

[独立检查](../../../../../Data/261018-PCG-Plants/reports/ui-material-v4/validation-1.json)124／124通过，[正式文件重开](../../../../../Data/261018-PCG-Plants/reports/ui-material-v4/formal-readback.json)37／37通过。

- 五场景木部／叶部坐标、拓扑与UV同输入一致，作者原始曲线及已有控制参数保留。
- 旧Leaf Color逐项迁移为材质Color默认值，GN无旧颜色口及默认basecolor属性；手绘材质独立。
- Smooth接口／实例默认True且独立面板正确。开关实际改变法线，最大变化约1.9958，几何位置不变。
- Debug4／5字段和shader路径保留；Density上限20、三面载体、Float Curve继续存在。
- 手绘Resample段数0／4／8实际12／67／123点，世界缩放2后4段为123点，Radius统一2的误差0。控制点编辑联动、作者Apply no-op、程序非零随机Apply／Restore通过。

[7张预览](../../../../../Data/261018-PCG-Plants/previews/ui-material-v4/candidate-1/index.html)为900×1000、8-bit，含默认、Debug3／4／5、Smooth关闭及仅改材质颜色。主线程逐张观察了材质改色图和白遮罩图，确认实际材质改色及遮罩可见；未把未逐张观察的其他图列为美术验收。

本轮只验增量几何、材质与作者曲线合同，不重跑历史原叶来源等价，也不声称渲染像素等价。默认Smooth开启的着色变化属于用户要求。

## 源码与分工

`formal/material_controls.py`进行增量迁移；`foliage.py`移除颜色口与调整面板；`author_curve.py`为原生作者输入修改器。`build.py`同步用于今后新构建，当前交付采用用户文件增量路线。

OpenCode Go `opencode-go/deepseek-v4.1-flash`、variant low，session `ses_e87b9280effefjAzYcmujt2UOt`，仅写 `working/ui-material-v4/opencode/` 叶片草稿及报告；AST通过，worker未运行Blender。协调端复核草稿并制作材质迁移、作者曲线整合、发布与GUI载入。作者modifier独立草稿的factory-startup冒烟9项通过；整合时进一步保留内建Radius插值。124项reader位于 `working/ui-material-v4/validate.py`，由独立进程只读执行。未暂存、提交、回滚其他改动或写外部源资产。
