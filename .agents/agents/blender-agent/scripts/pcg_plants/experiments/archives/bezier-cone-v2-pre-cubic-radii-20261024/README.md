# 植被独立形态实验

本目录不修改正式生成器。当前试验位于 `Data/261018-PCG-Plants/experiments/bezier-cone-v1/`。

- `build_bezier_cone.py`：只读 `sources/session-copy.blend`，保存新的实验文件和同字节恢复副本。恢复个人 Smooth Normal 参考组，但实验木部不调用它。
- `preview_bezier_cone.py`：读取已保存实验，输出同机位 4 列 × 4 资产的正/侧面诊断黏土预览和单轴基准；不保存修改到 `.blend`。
- `diagnostics/`：构建前的只读源数据与 Blender 节点端口探针。

每个源轴保留固定局部折线和半径，仅以起点、终点及弧长中点提取低频弯曲。三点曲线的 `Middle` 是二次 Bézier 控制点。中点弯曲偏移去除弦向分量，先限幅至弦长的 20%，再乘 1.5；实际曲线弯曲幅度至多为弦长的 15%。不逐点拟合，也不引入随机。

`PCE_AxisCurve` 独立切换折线 / 三点 Bézier / 直线及实测半径 / 线性渐细。`PCE_AttachAxis` 在父新曲线的归一弧长 `parent_u` 取点，并把源父切线到目标父切线的最短正交旋转用于整条子轴。子轴根落在该取点，原资产测量中的脱离间隙不保留。

`PCE_CircularSweepSurface` 使用单位圆和显式 `Input Radius → Curve to Mesh.Scale`，半径只应用一次。随后可选网格细分和平滑着色，没有旧截面重新定位或表面噪声。端部保留小的正半径；这些是独立封口的截锥管，未焊接枝干交界。

实验元数据存于 `PCE_Experiment.json`。`pgx_axis` 是源轴 ID，`pgx_u` 是每条重采样轴的归一弧长，`pgx_radius` 是扫掠前半径；`Control Points` 输出另含 `pgx_control_index = 0/1/2`。

调用示例（工作目录为仓库根）：

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/experiments/build_bezier_cone.py -- --output PCG-Bezier-Cone-Experiment-v2.blend
& $blender --background --factory-startup --disable-autoexec Data/261018-PCG-Plants/experiments/bezier-cone-v1/PCG-Bezier-Cone-Experiment-v2.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/experiments/preview_bezier_cone.py -- --output-dir previews/diagnostic-clay-v2
```

`$blender` 指向本地 Blender 可执行文件。构建要求新文件名；预览要求新输出目录。
