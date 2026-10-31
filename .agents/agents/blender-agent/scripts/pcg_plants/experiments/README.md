# 植被独立形态实验

当前入口为 `upgrade_fit_random.py`：只读 `sources/accepted-experiment-fit-random-20261024.blend`，在已有实验图上克隆升级，写内部工作件，验证后原位替换现有v2。`fit_bezier_trunk_data.py` 完成固定端点四点稳健拟合，`fit_random_nodes.py` 构建共享 `PCFR_ControlRandom / PCFR_SurfaceRadiusRandom` 及拟合轴组，`validate_fit_random.py / preview_fit_random.py` 独立读回几何并生成有明确强度的对照。运行时均为原生GN，无需Python重新拟合或读取JSON。[功能与数据边界](../../../references/pcg-plants/bezier-fit-random-v1.md)说明实测原型、稳定轴ID随机和低频半径随机。

`finalize_fit_random.py` 仅同步最终帮助文本／组默认，独立确认全部60个网格及修改器值不变；`diagnostics/read_fit_random_delivery.py` 独立打开原交付路径，核对同字节验证链、四组默认和36件Lab，不保存文件。新检查611项与原路径41项均通过。预览默认写 `previews/fit-random-v1/generated/`，来源拟合图单独放父目录；新预览必须使用尚不存在的输出目录。

以下 builder 与226项说明属于此前的四点／半径基线；该基线代码已额外冻结于 `archives/cubic-radii-pre-fit-random-20261024/`，不应以旧检查冒充当前随机功能的验收。

2026-10-24。本目录只维护实验代码，不修改正式植被生成器。本次在 `Data/261018-PCG-Plants/experiments/bezier-cone-v1/PCG-Bezier-Cone-Experiment-v2.blend` 原位延伸四点三次贝塞尔与递归半径约束，沿用现有 v2 文件入口，不新增正式 v3。`cubic-radii-v3` 只用作修订与证据目录标记。

- `build_bezier_cone.py`：只读用户快照 `sources/accepted-experiment-session-20261024.blend`，读取实际轴控制输入和保存的修改器参数，先输出 `working/` 内的新工作件。它不直接覆盖 v2；通过独立检查后再统一替换交付入口并登记恢复副本。
- `validate_bezier_cone.py`：在独立后台进程中读取实际输出，验证曲线、控制点、父子挂点与半径、采样和源文件保护。最终暂存226／226通过，覆盖四树121轴中全部117条非根轴，详见[交付证据](../../../../../../Data/261018-PCG-Plants/experiments/bezier-cone-v1/reports/cubic-radii-v3/README.md)。
- `finalize_cubic_labels.py`：只修四个过期描述标签，另存内部暂存，比较全部24个网格对象几何与变换不变。
- `diagnostics/read_cubic_delivery.py`：独立打开原交付路径，确认与已验证暂存同字节、用户参数和恢复身份；不保存文件。
- `preview_bezier_cone.py`：读取保存的实验，输出固定机位、统一黏土材质的四列正／侧面对照及单轴基准，不保存 `.blend`。
- `diagnostics/audit_graft_radii_v2.py`：独立读取升级前 Skeleton 的 `pgx_axis / pgx_u / pgx_radius`，按父观测曲线的物理弧长插值，提供 14 条半径违规的基线证据。
- `diagnostics/inspect_user_delta.py`：比较用户快照与旧恢复，核对全部 GN 修改器参数、功能图签名、源曲线、物体矩阵、材质与场景；将节点框移动单列为展示变化。
- `diagnostics/inspect_native_nodes.py` 等：只读节点接口与源数据探针。

`PCE_AxisCurve` 使用 `GeometryNodeCurvePrimitiveBezierSegment(mode='POSITION')`。`Start / Control 1 / Control 2 / End` 是四个绝对坐标，分别接原生 `Start / Start Handle / End Handle / End`。旧二次控制 `Q0/Q1/Q2` 升阶为 `Q0 / (Q0+2Q1)/3 / (2Q1+Q2)/3 / Q2`，`S Bend=0` 保持原连续曲线形状。内部三次求值分辨率先提高，再按用户环数做弧长重采样。

`S Bend` 默认 **0.08**，沿固定源弯曲平面给两中间控制点施加方向相反的偏移，偏移长度为当前端点弦长乘参数。它不引入随机，也不表示最终曲线轮廓偏移了弦长的 8%。源三点偏移按升阶关系迁移为四点偏移；每个 `Axis_N` 的四点仍可单独编辑。

`PCE_AttachAxis` 在父新曲线的归一弧长 `parent_u` 取点，并用源父切线到目标父切线的最短正交旋转输运整条子轴。新增 `Branch Radius Limit` 默认 **0.8**，内部限制在 `0.05–0.95`。对每条非根轴读取实际请求底半径和**已完成限幅的父轴**在当前挂点处的半径，计算 `min(1, parent_radius × limit / requested_root_radius)`，把该因子施加于整条子轴轮廓。所有 117 条非根轴均参与，包括主干延续轴。后代递归使用父最终半径；`Radius Scale` 在约束前只施加一次，限幅后不再抬高最小半径。

`PCE_CircularSweepSurface` 使用单位圆和显式 `Input Radius → Curve to Mesh.Scale`，随后可选网格细分和平滑着色，没有旧截面重新定位或表面噪声。端部保留小的正半径；独立封口的截锥管仍未焊接枝干交界。个人 Smooth Normal 参考组保留，实验木部不调用它。

Live 蒙德保留用户保存的 **6 个纵向点／8 条周向边**，其他 Live 保留各自设置。四列比较固定 **65／32**：升级前用户 v2、三次 `S=0` 线性渐细、三次 `S=0.08` 实测半径、三次 `S=0.08` 线性渐细。后三列启用半径约束，参考列也按统一采样读取；单轴基准使用 65／32，比较 `S=0／0.08` 与细分 `0／1`。

元数据存于 `PCE_Experiment.json`。`pgx_axis` 是源轴 ID，`pgx_u` 为每条重采样轴的归一弧长，`pgx_radius` 为约束后的实际扫掠半径；`Control Points` 另含 `pgx_control_index=0/1/2/3`。`pgx_requested_radius`、`pgx_parent_radius`、`pgx_parent_limit_scale` 等属性用于检查整轴限幅及父子约束。

历史代码冻结于 [bezier-cone-v2-pre-cubic-radii-20261024](archives/bezier-cone-v2-pre-cubic-radii-20261024/manifest.json)，包含升级前 builder、reader、preview 和 README。v1 相机修订源码另存于 [bezier-cone-v1-pre-camera](archives/bezier-cone-v1-pre-camera/manifest.json)。数据目录中的 `sources/accepted-experiment-session-20261024.blend` 保存用户升级前状态；`recovery/PCG-Bezier-Cone-Experiment-v2.blend` 原先保存二次版交付。最终恢复身份以当次交付记录为准。

首次后台构建示例（工作目录为仓库根，输出必须是尚不存在的新工作文件／新目录）：

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/experiments/build_bezier_cone.py -- --output working/PCG-Bezier-Cone-Cubic-Radii-Review.blend
& $blender --background --factory-startup --disable-autoexec Data/261018-PCG-Plants/experiments/bezier-cone-v1/PCG-Bezier-Cone-Experiment-v2.blend --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/experiments/preview_bezier_cone.py -- --output-dir previews/cubic-radii-review
```

`$blender` 使用本机配置的 Blender 可执行文件。builder的回执固定为 `reports/cubic-radii-v3/build-working.json`；本轮已存在该回执，重跑会拒绝，即使换了工作文件名也不会覆盖历史证据。安全同步、工作件验证和原位交付必须遵循项目 Blender 安全规则；后台构建命令本身不代表已完成原位升级。
