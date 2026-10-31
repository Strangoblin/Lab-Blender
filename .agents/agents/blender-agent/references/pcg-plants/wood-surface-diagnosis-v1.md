# 树干曲线成网、表面凸起与后续细分

诊断开始于 2026-10-20，整理于 2026-10-21。对象为已接受的 `PCG-Trunk-Forms-v3.blend` 与用户原型 `D:/Blender/程序化案例/PCGFlower.blend`。本轮只读打开原文件、在临时内存中评估和渲染，未修改生成器或保存 blend。

当前已经是“曲线 → 网格”，与 PCGFlower 共享这个核心思路。当前凸起主要来自逆向截面和枝轴接头的近似，不能归为刻意添加的树皮噪声，也不能只靠平滑法线或提高细分解决。

## 实际成网链路

当前木部链路为：

```text
实测点骨架 mesh
→ Mesh to Points
→ Points to Curves（按 axis ID 分组、测量点序排序）
→ Set Curve Radius
→ Curve to Mesh（12 边圆形 profile，每轴 Fill Caps）
→ Set Position（用实测截面/圆截面覆盖每环顶点位置）
→ Set Shade Smooth
→ Stems / Trunk / Boughs / Twigs
```

它不是整体复制、变形原树 mesh。每根枝轴先生成原生 curve，再扫掠成新 mesh；最终环顶点由 `pcr_profile_*` 或 `pcr_circle_*` 的截面偏移确定。`Skeleton Curves` 保留了独立曲线输出。

当前 curve 来源是按轴组织的测量点，仍是折线语义，没有用户贝塞尔手柄和可调纵向重采样。PCGFlower 的宿主物体同样可为 MESH，不能只看物体类型判断内部是否用了 curve。

实测 PCGFlower 的 `PCG花` 分支包含：

```text
曲线/径向形态
→ Resample Curve（“纵向细分”连接 Count）
→ 曲线位置与半径形变
→ Curve to Mesh
→ 部分分支的 Set Position / Extrude / 属性存储
→ Subdivision Surface（“整体细分”连接 Level）
→ Set Material
```

其茎形变/瓣形变还使用噪声组。当前树生成器的可达图没有 Noise Texture、Resample Curve 或 Subdivision Surface，因此只有曲线成网核心与原型相同，还没有原型的两级细分控制。

## 凸起的证据与归因

**参考资产形态。** 当前 `Source Profile=1` 保留参考树的不圆截面、根部外扩和局部纵向起伏。每环只有 12 个采样，纵向沿原测量点，近看仍然是低模扫掠面，不能把它等同于连续细分曲面。

**非平面截面与半径估计。** 截面来自原表面的边 BFS 分层，不一定是严格垂直中心线的平面。恢复半径是截面点到中心的三维距离均值；轴向跨度也计入该值。将它直接作为圆管半径，会在分叉附近额外鼓包。蒙德 `axis0/node14` 的半径为约 `0.07315 m`，截面轴向跨度为 `2.40 R`，实际投影径向距离仅约 `0.27–0.53 R`。

**`Source Profile=0` 不是修复。** 固定相机近景中，蒙德切到圆截面后两个叉口反而出现更明显的圆鼓包：它去掉偏心和非平面截面，却保留了沿轴半径异常。开关前后拓扑相同，四树最大顶点位移分别为 `0.1334 / 0.1680 / 0.1221 / 0.2085 m`，证明差异属于真实几何。

**独立接枝。** 四树木部分别有 `15 / 48 / 25 / 33` 个连通 mesh 分量，恰等于枝轴数量；跨轴连边均为零。当前各轴独立扫掠、独立封口，没有融合接枝面。枝根可以交叠，但没有连续焊接的树皮表面，接头光影容易显露。没有把局部阴影斑点武断认定为 z-fighting。

**树干随机。** 非零 `Trunk Variation` 会另外改变连续弯曲、干长比例、根部 flare 与渐细，可能放大已有截面和接头问题；它没有用于树皮的高频噪声位移。默认变化为零时的表面问题不能归因于随机噪声。

**法线。** 木部 `Set Shade Smooth` 仅改变面法线插值，不增加顶点、不移动轮廓、不焊接枝轴。个人 `Smooth Normal` 用于叶部；四树开关前后 `Stems` 的坐标、拓扑、UV 几何签名完全相同。该法线组中的体积代理也不能误解为木部已经体素融合。

## 实际观察

[近景图板](../../../../../Data/261018-PCG-Plants/previews/wood-surface-20261020/clay-closeups.png)两列为蒙德、银杏；六行依次是原参考、默认实测截面、默认圆截面、树干变化 0.6、变化 0.6 圆截面、默认平面着色。每树固定相机与尺度，全部使用同一个无 normal/bump/displacement 输入的诊断黏土材质。图板及关键 640px 单图均已实际查看。

可直接对比[蒙德默认](../../../../../Data/261018-PCG-Plants/previews/wood-surface-20261020/Mondstadt-default.png)与[蒙德圆截面](../../../../../Data/261018-PCG-Plants/previews/wood-surface-20261020/Mondstadt-circle.png)：圆截面不是统一光滑的最终解。平面着色对照进一步显示低模截面与纵向面片；光滑着色只是柔化其明暗。

## 后续细分位置与前置修正

应先修正**中心线垂直平面中的径向半径/轮廓拟合**，分别控制原资产不规则程度、截面轴向残差和沿轴半径平滑，再处理主叉过渡。这样能保留风格化外形，同时避免把非平面测量层的轴向跨度当作圆管半径。近景主叉需要单独的接枝面与内部端盖策略。

随后将质量控制放入 `WoodSurface` 层，独立于树形与叶冠：

- **纵向采样**放在 `Curve to Mesh` 之前。只对折线 `Resample Curve` 不会自动柔化原拐角；需要受控曲线插值/平滑，并同步采样半径、实测 profile、方向框架及相关属性。保留 axis/parent/挂点身份，整数语义 ID 不参与连续插值。
- **周向分段**放在截面生成层。当前 12 个 `pcr_profile_*` 属性和 Index Switch 与环分辨率绑定，不能只把 Circle Resolution 拉高到 24；额外索引没有对应截面数据。应一起重采样 profile 或改为按周向参数采样截面。
- **Subdivision Surface**放在 `WoodSurface` 内的截面 `Set Position` 之后，或独立木部输出之后，并在木叶合并之前。可作为可选表面质量档位，不能代替正确的半径或接枝拓扑。
- **端盖与接枝**先处理。封口 n-gon、半径零的塌缩尖端可能在 Catmull–Clark 下收缩/夹捏，需要端部拓扑、支撑环或折痕。未焊接各轴不会因细分自动融合；简单 Merge by Distance 也不能替代接枝求解。
- **叶片**不进入木部细分。对合并后的整树加细分会改变参考叶卡轮廓、UV/缝组、法线及三角形预算。

结构曲线用于控制树形、树龄和挂点，表面网格用于控制截面、接枝及细分；两者应保留可单独调试的输出。

## 可复核材料

2026-10-24按[单Curve／六参数计划](unified-curve-surface-plan-v1.md)完成[共用工作流](unified-curves-v1.md)：曲线层与表面层分离，手绘合并为一个多样条Curve，点Radius保留倍率语义，表面前导出、编辑回接。265项独立检查和31项正式读回通过，旧实验和三层手绘成品保留；本合并实验没有修复上文生产主线的实测截面或融合叉口。

本实验后续扩展为[宏观整体主干](macro-trunk-random-v1.md)和独立[手绘源曲线版](handdrawn-curves-v1.md)。宏观版继续原位升级实验v2，手绘版在新目录制作；两者沿用单位圆显式半径扫掠与递归父半径限制。宏观主干由整树相关四点决定，旧控制点偏移折叠；手绘版直接编辑原生曲线，不做拟合。这些变化没有为上文生产主线增加叉口融合。

2026-10-24的[独立曲线实验](../../../../../Data/261018-PCG-Plants/experiments/bezier-cone-v1/README.md)已在现有实验v2上延伸为四点稳健拟合、控制点随机和低频半径随机，旧手动S弯保留。它以单位圆和显式半径扫掠隔离中心线／半径问题；`Branch Radius Limit` 在表面半径变化之后读取父挂点最终半径，递归缩小整条子轴，覆盖全部117条非根轴。默认两层随机0，观测场景单独提供非零示例。主线仍沿用上文诊断的实测截面方案，实验尚未实现叉口融合。

- [完整只读诊断](../../../../../Data/261018-PCG-Plants/reports/wood-surface-20261020/diagnosis.json)：节点与连线、参数、截面数值、连通性、渲染 manifest。
- [当次读取脚本](../../../../../Data/261018-PCG-Plants/reports/wood-surface-20261020/inspect_wood_surface.py)：不导入生成器作为期望，不保存 blend。
- [报告目录说明](../../../../../Data/261018-PCG-Plants/reports/wood-surface-20261020/findings.md)：完整证据身份；当次生成模块源码按 `.source.txt` 存档并绑定 SHA。

v3 SHA256 为 `1c200729f815766820f5e77ccd77227ead560290223cd827553a2b84fdef8043`；PCGFlower 为 `533864e8a7ccfa5d11ffc10948b89aa41396a01d54983881632eb19d95cea8fb`；reader 为 `7acd8feb95babd2f47be823bb7adc484c8510ca217750cc631cd8a1bf41f5a45`。候选、PCGFlower、已接受 RARA 还原源的前后 SHA 均保持不变。
