# 曲线修改器段数与直接应用修订

2026-10-25，按用户最后明确要求“直接在曲线层修改器设置段数，脚本不用管细节”原位升级同一成品。106项独立增量检查与47项正式路径新进程读回通过，正式／工作件／恢复SHA均为`70a8b9bc76e4a1664e01bb6934fe358fe361d9b56b5b7138fa5db288d5b30bcf`，见[交付记录](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/delivery.json)。

## 当前用法

1. 选中`PCGU_<树名>_ProgramCurves`，在 **PCG Curve Generator → Curve Segments per Unit** 设置曲线段数密度。
2. 该参数为Float，默认4、范围0–128，表示每世界单位长度的段数；每条曲线至少2点，上限65,537点。它独立于Surface的Quality，放大Curve源会增加段数。
3. 需要编辑时，选中该Curve或对应Surface，在Text Editor运行[Apply_Editable_Curve.py](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/tools/Apply_Editable_Curve.py)，无需修改脚本或注册N栏。转换后直接Tab编辑，Alt+S调原生点Radius。
4. 需要重新设置段数时运行[Restore_Program_Curve.py](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/tools/Restore_Program_Curve.py)，当前场景相关Surface切回隐藏生成器备份；作者Curve和其编辑保留。选中恢复的程序Curve调段数后再转换。

Apply脚本v3只冻结当前生成修改器的结果，不读取密度、不二次采样；同Object、当前点数、原生Radius倍率、Surface引用和完整父矩阵保留。已冻结Curve再次运行Apply直接保持现状。脚本不自动保存文件，Blender原生构造型Curve修改器的Apply限制仍存在。

## 曲线输出边界

`curve_sampling.clone_with_curve_density`复制成熟曲线root，保留四个随机输入身份与值，新增独立Float输入`Curve Segments per Unit`。内部随机、挂点、父半径cap仍在原65点参考上计算，最后才进行输出采样：

`N = min(65537, max(2, ceil(L_reference_world × Curve Segments per Unit) + 1))`

`Curves`输出采样后的曲线，新增`Reference Curves`输出原65点参考，供独立检查内部结构是否保持。改变输出密度不会重新抽取随机。原`pgx_parent_u`等父域诊断仍指向参考曲线，不能当作新稀疏曲线域重新解释。

采样在完整世界矩阵下计算，涵盖父级剪切、非均匀与负缩放。先插值原生Radius倍率，再用旧世界长度和目标弧长求物理半径；采样后按新折线世界长度与弦长因子重新编码倍率，保持新控制点处的实际粗细。曲线降采样会近似中心线，不能宣称相对65点参考的网格无损。Apply不额外改变这份已采样曲线。

Surface组、参数、材质和噪声框架不在本轮改动范围。Surface的Quality继续表示输入曲线每世界单位的纵向段数，Radial Segments独立控制周向边数；曲线输出折线长度可能随采样改变，因此旧表面版的面数预算不能直接套用。

## 来源与验证状态

升级前已同步编辑状态并保留独立来源副本`sources/accepted-before-curve-modifier-density-20261025.blend`，SHA为`b9875a64d42e9e4d7fc0af717aa7fa470e0288d8b871b5f0a44711f5df2c4de7`。旧脚本与源码归档于`tools/archives/before-modifier-density-20261025/`。升级器只写新工作件，验收后才替换同一正式入口及恢复文件。

本轮[106项独立验收](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/curve-modifier-density-20261025/validation.json)直接读回保留旧引擎，与新Reference Curves数值一致；检查密度0／.5／4／8、位置与半径重编码、世界剪切／负缩放、随机隔离、Surface Quality独立，以及实际自包含脚本的应用／重复执行／恢复行为。Apply在曲线密度.5与8分别冻结31／130点，点、原生M及Surface网格误差均0；后置修改器只执行一次。factory另覆盖奇异矩阵空输出、闭合及退化样条过滤，报告和探针保存在同一报告目录。

默认四树密度4输出77／175／147／190点，共589点（旧7,865点）；Surface Quality=4、周向8边时仍为526／1112／1026／1322面，共3,986面。[47项正式读回](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/curve-modifier-density-20261025/formal-readback.json)确认16个生成修改器、4个克隆root、旧组签名与17个Surface参数保护、内嵌／外部工具一致及恢复同字节。

[本轮预览](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/previews/curve-modifier-density-20261025/index.html)固定Surface Quality=4，展示Curve密度1／4／8及密度4应用后。应用前后PNG字节完全相同；主agent逐张观察密度1与4，低1会显露直线与接枝近似。它是稀疏曲线的取舍，不把65点参考与降点结果说成网格无损。

历史脚本v2在脚本顶部设置密度，其68项报告只对应旧方案；完整65点脚本的55项、表面密度版61项／35项、初版265项／31项分别保留，不累加为本轮验收。历史图像与零差结论也只对应各自已绑定的资产与代码。

本轮不覆盖旧随机版、三层手绘版、外部功能原型或个人Smooth Normal参考。树枝仍各自封口，未新增叉口融合、叶片或树龄功能。
