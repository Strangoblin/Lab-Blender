# 世界长度密度与原位应用曲线修订

本文记录SHA `b9875a64...`的表面世界长度密度与原位应用修订，以下面数、61项检查、35项读回和图像结论均绑定该历史版本。后续曲线密度已按用户要求移到 **Curve Generator → Curve Segments per Unit**；当前方案和验收状态见[曲线修改器密度修订](unified-curve-modifier-density-20261025.md)。直接Apply脚本v3只冻结当前修改器结果，不读取段数、不二次采样。

历史直接脚本v2曾在顶部用`CURVE_SEGMENTS_PER_UNIT=4.0`控制世界密度，四树从7865点采样为589点；[68项检查](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/curve-density-20261025/validation-3.json)和[恢复检查](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/curve-density-20261025/restore-smoke.json)只对应该方案。用户随后要求“直接在曲线层修改器设置段数，脚本不用管细节”，此方案退出当前用法，不能作为修改器采样的验收依据。更早的[55项检查](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/direct-scripts-20261025/validation.json)对应完整65点快照。

直接运行入口保留：选中程序Curve或对应Surface，在Text Editor运行[Apply_Editable_Curve.py](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/tools/Apply_Editable_Curve.py)原位转换；恢复用[Restore_Program_Curve.py](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/tools/Restore_Program_Curve.py)。不注册N栏，脚本自包含且不自动保存。下文N栏入口为可选操作。

2026-10-25，按用户实测反馈原位升级[共用工作流成品](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/README.md)，未新增正式文件版本。用户明确选择“每世界单位长度设段数，放大会增加面数”。

## 品质

旧Quality最低仍给每轴65点／16边，四树121轴合计124,146面。现在Quality为Float段数密度，默认4、范围0–128；`Count=max(2,ceil(Lworld×Quality)+1)`，安全上限65,537点。周向Radial Segments独立、默认8、范围3–64。默认四树面数从495,858变为3,986，Q0为1,210；精度相应不同，不称为等精度性能提升。

采样前保存每条曲线世界长度，采样后用`IndexInCurve/(Count-1)`作为原始均匀弧长目标`pgx_reference_u / pgx_u`，不是粗折线自己的弦长因子。这样纵向质量改变不会额外改变参考渐细规则。原生Radius仍为倍率真值，噪声仍依连续源坐标采样；世界放大改变段数、宿主变换不改变段数。

Q0每轴只剩一段，当时已实际观察到曲率和接枝位置近似损失，作为极粗预览；默认4及更高值供实际外形选择。[四密度图板](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/previews/density-freeze-20261025-final/density-board.png)记录该历史版本差异。当时曲线生成层输出仍为每轴65点；后续独立曲线输出密度修订不改内部65点评估，不能把本表面版图像和预算直接当成新曲线采样结果。

升级只替换17个共用表面修改器为`PCGU_Surface_WorldDensity`，旧Quality预设0／1／2一次映射为1／4／8段密度；Source对象、Material、Surface Seed／Strength、隐藏噪声框架保持。四树曲线图签名、参数、数据与完整矩阵被独立前后读取确认不变。

## 原生Apply限制与原位冻结

factory复现四树：原生Curve上的构造型GN Apply报`Cannot apply constructive modifiers on curve. Convert curve to mesh in order to apply`；Mesh宿主输出Curve时Apply报没有Mesh组件。直接Convert to Curve返回但未烘焙GN；Object.to_curve不返回此构造Curve组件。Curve→Mesh→Curve虽保7865点，却把全部Radius改为1。不能把这些原生操作说成已支持。

新增`curve_io.freeze_curve_in_place(source_obj, modifier_name=None)`，N栏按钮 **Apply as Editable Curve**。它从目标前缀的曲线组件读取位置和原生Radius倍率，写回**同一个Object**的新Curve数据，再移除已烘焙前缀；保名称、矩阵、parent和所有Surface引用。后置修改器求快照时临时关闭，之后保留并只执行一次；禁用的前置修改器明确拒绝，库关联／覆盖、非Object Mode等不安全上下文也拒绝。

操作保留隐藏独立`_ProgramBackup`，原data及完整modifier RNA栈仍在。共享旧data不修改。成功后`source['pgx_program_backup']`指向备份；Restore Program Curve改Surface来源到备份，冻结后的作者Curve和新编辑保留。快照失败回滚并清理新临时对象，罕见前缀删除异常通过完整modifier copier恢复typed GN输入。

按钮及CurveIO已重新嵌入`PCGU_Tools.py / PCGU_Runtime_CurveIO.py`，不依赖仓库路径；运行一次可用，重复运行注册也经过测试。不改变自动执行偏好。原生Apply菜单仍受Blender限制；保留曲线／表面分离和独立导出功能。

## 验证与交付

[增量验证](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/density-freeze-20261025/validation-working-2.json)61／61、52次Probe；只覆盖本次变更与受影响路径，不重跑历史265项。[正式路径新进程读回](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/density-freeze-20261025/formal-readback.json)35／35，工作件／正式／恢复同字节：`b9875a64d42e9e4d7fc0af717aa7fa470e0288d8b871b5f0a44711f5df2c4de7`。

数学fixture包含长短直线、折线、Bezier和NURBS，验证世界长度、ceil段数、周向面数预算、采样目标、半径、源缩放／剪切与宿主隔离。Q0/Q4分别读取四树117个子轴的实际最终采样父半径，当前测试Surface Seed19／Strength1下最大子／父比分别.830149／.801380，均严格小于1；不把基础曲线的.8比值当成任意低采样网格的精确上界。

真实975点冻结Radius误差0，前后Surface几何误差0；shareddata、双Surface引用、完整父框架、后置GN不二次烘焙、隐藏备份恢复、禁用前缀拒绝、故障清理与嵌入按钮通过。[冻结前后渲染](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/previews/density-freeze-20261025-final/index.html)像素相同，主agent已实际观察Q0／Q4和四树图板。

首个60／61报告的单失败是reader以理想Bezier代替原生离散求值曲线作为位置参考；改为独立读native evaluated参考后全通过，未放宽位置／半径容差。首次预览统计因未更新viewport依赖图而重复旧面数，保留在非final目录；正式预览已加对象update_tag，面数与独立QA一致。

升级前文件已由pre_op_save确认无打开编辑器，并保存`sources/accepted-before-density-freeze-20261025.blend`（旧643b86cf...）；源码冻结于`unified_curves/archives/before-density-freeze-20261025/`。原建筑、其他植被分支、个人Smooth Normal及外部原型不改。

品质修改由OpenCode指定模型`opencode-go/deepseek-v4.1-flash`、low变体完成，会话`ses_e91577ac0ffer3dZ1vvuRHbk8e`；Codex修正一个不存在的CurveOfPoint Curve输入，完成冻结、UI、迁移、独立检查与观察。无凭据写入文件。
