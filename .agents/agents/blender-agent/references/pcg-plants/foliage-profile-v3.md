# 统一三面叶簇、扩大密度与自定义半径

> 历史修订：当前正式入口为[材质与面板v4](ui-material-v4.md)。本页SHA、接口及104项报告仍只对应v3候选。

2026-10-26，已更新根目录[PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/PCG-Plants.blend)。保留三层Collection、源曲线、用户面板参数、固定挂点、根部方向、Apply／Restore与个人Smooth Normal。

## 身份与恢复

- 正式文件／候选／恢复SHA256：`c94d1e454e75c7105b6dbe7b9916cc236321a9b95bc45e45d72d0d066fc41740`。
- 输入为用户实际保存的版本 `429021163a0d025562525d9d56aac96eac075b9418bb53f8064cd515ecde208b`，不是上一轮发布的f13aa485。快照：[user-formal.blend](../../../../../Data/261018-PCG-Plants/sources/foliage-profile-v3/user-formal.blend)。
- 修改前恢复：[before/PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/recovery/foliage-profile-v3/before/PCG-Plants.blend)；修改后恢复：[PCG-Plants.blend](../../../../../Data/261018-PCG-Plants/recovery/foliage-profile-v3/PCG-Plants.blend)。
- [发布回执](../../../../../Data/261018-PCG-Plants/reports/foliage-profile-v3/release.json)绑定上述文件。后台写入前两次pre_op_save确认无编辑器，并在替换前核对用户文件SHA。

## 三项行为

**Density 0～20。** 0清空；0～1沿用稳定概率删减。手绘模式超过1时，单样条基础候选数乘密度并取整，合并距离除以密度平方根，避免新增点又被旧间距抹掉。基础预算12～240，单样条硬上限8192。程序模式保留Density1的原绑定组，额外数量进入曲线冠域分布；不是复制重叠原簇，也不把Density2解释为原参考组数量严格翻倍。Strength0的种子隔离延续。

**叶簇6点／12边／3面。** 按用户给出的拓扑制作三张正交菱形四边面，共享六个端点；渲染三角化时为6三角。每个参考联动组仍有对应variant，沿用其尺度、frame、原图集区域及绑定，但重新铺设UV；不继续声称原几何或逐角UV等价。原四图集字节与B遮罩、sRGB、统一Leaf Color保留。源原网格数据保留，新的载体使用径向代理法线及既有Smooth Normal路径。自定义贴图生成器暂未接入。

**Radius Profile浮点曲线。** 打开Surface节点组 → ResampleProfile → Radius Profile。横轴为每样条归一化位置，0根／1末端；默认两点 `(0,1)`、`(1,.08)` 与原线性项等价。负值钳为0，正值允许超过1。

```text
Surface最终半径 = .025 × 世界样条长度 × max(0,F(u)) × 原生Radius × 原表面扰动
```

程序Curve的原固定参考编码不改，否则新F会被同时修改的编码抵消。曲线段数、Surface段数、Radius插值、扰动与扫掠都沿用现有流程；原生Radius只乘一次。五示例共享一条F，需要逐树独立时复制Surface根组及ResampleProfile子组。

原Curve物理半径的父子cap保持；任意非线性F可能改变最终Surface父子粗细比例，本轮没有新增表面级父半径采样或融合叉口。

## 检查与观察

[独立检查](../../../../../Data/261018-PCG-Plants/reports/foliage-profile-v3/validation-2.json)104／104通过，[正式重开](../../../../../Data/261018-PCG-Plants/reports/foliage-profile-v3/formal-readback.json)37／37通过：

- 五场景默认木部与用户文件一致，现有曲线及面板值保留，包括手绘Seed21／Strength1／Scale2／Width约.36／Bias1。
- 四族全部variant逐组满足6／12／3quad；原四个packed图集及Smooth Normal保留。
- Density0、.5、1、2、5实际叶面递增；Strength0换种子保持。手绘Density20实测2130簇／6390面。
- 程序Density2的88个额外锚点分布正常，显示字段与实际位置误差0；混合几何不能用全局Exists判断逐点字段有无。
- 非线性半径公式误差约8e-8，67个实际扫掠环误差约9e-8；Radius翻倍误差0。中心线、点数、叶冠不随F改变。
- 木部／叶部非零随机、Density1.7下内嵌Apply与Restore保持几何；磁盘输入不变。

首次验证100／101的唯一失败是验证器移除CurveMapping中点时复用失效RNA引用；改为逐次取当前中点后，完整104项通过，没有产品修复或候选SHA变更。

[11图预览](../../../../../Data/261018-PCG-Plants/previews/foliage-profile-v3/candidate-1/index.html)为900×1000、8-bit，绑定同一候选SHA。主线程逐张看了手绘Density3及单簇；独立复核逐张看了四树默认图。未见严重大片黑面或整体缺簇；枫丹松中下层的菱形尖角与大面片轮廓较明显，局部可见平面交叠。未把单一视角复核解释为全视角或用户美术批准。

## 实现与委派

增量升级器为 `formal/revise_foliage_profile.py`；`build.py`的今后全新构建也调用同一升级函数，当前发布走用户文件增量路线。`foliage.py`、`distribution.py`负责密度；`preview_foliage_profile.py`负责只读图像。

OpenCode Go `opencode-go/deepseek-v4.1-flash`、variant low，session `ses_e87ed92d8ffeWMOrNK0ASjlP9O`，限定草稿在 `working/foliage-profile-v3/opencode/`；AST自检已执行，worker未运行Blender。协调端审查后修正了其Geometry Switch类型／真假分支及混合Anchors的显示字段，自行整合、构建和正式重开。独立reader位于 `working/foliage-profile-v3/validate.py`。无Git暂存、提交或外部源资产写入。
