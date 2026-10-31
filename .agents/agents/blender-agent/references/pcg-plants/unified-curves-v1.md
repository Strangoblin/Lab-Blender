# 共用单Curve工作流：实施与交付

**当前修订为2026-10-25[世界长度密度／原位应用](unified-density-freeze-20261025.md)**：同一成品原位升级，Quality改每世界单位段数、Radial Segments独立，新增保Radius的Apply as Editable Curve按钮。以下为10月24日初版历史，旧265／31项与643b86cf哈希只对应初版。

2026-10-24，按[已批准计划](unified-curve-surface-plan-v1.md)完成。成品位于[unified-curves-v1](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/README.md)，新合并入口为`PCG-Unified-Curves.blend`；原随机v2和三层手绘文件均保持已接受哈希，不把内部工作件替换为来源。

## 结果

随机曲线层实际仅4输入：Trunk Seed／Strength、Branch Seed／Strength。共用表面层只有Surface Seed／Strength两项随机；另保留一个Curve对象输入、Material和Quality，内部四个噪声坐标向量隐藏。旧Sources/Fit、宏观菜单、首枝高度、双重强度、XYZ与模式切换不在新可达图中。

新引擎直接构建原生GN，没有包装旧PCE/PCGM图。四树121轴从无表面随机的已接受65点曲线冻结基准，通过`B+sD`、明确leader链、cut侧尾输运、续干实际挂点补偿和稳定轴随机生成。树枝变化不改主干；父曲线变化时零枝强度也跟随；首轮拓扑固定。

真实共享组为`PCGU_LeaderAxis_65 / PCGU_BranchAxis_65 / PCGU_BaseRadiusAndContract_65 / PCGU_TangentTransport / PCGU_Surface`。表面器按来源、参考半径、噪声扫掠、最终输出边界分框组织，不再复制三个层级表面流程。

手绘版的7条轴合并为一个原生Curve，多样条不依赖程序ID；按公共参考规则重编码倍率以保原粗细。Bezier/POLY/NURBS使用同一表面入口。

## 半径和空间契约

原生Radius为作者倍率真值，`pgx_native_radius`仅派生缓存。无条件优先读原生Radius，避免后接Set Curve Radius后被旧缓存遮蔽。先捕获控制点倍率、完整矩阵变换、恢复原生Radius，再按原生插值重采样；支持Bezier CARDINAL等插值。

`Rbase=.025×Lworld×(1-.92uworld)×M`。曲线长度先于质量重采样求值，参考规则仅执行一次；程序输出基础半径完成递归cap后编码M，Surface不猜父级。表面因子限`[.9,1.1]`，.8基础cap留出最终严格子<父的余量。当前冻结基准的有效父挂点均为正半径，随机范围也保持该条件。

程序源按SelfObject完整矩阵重新归一化倍率，保持世界基础半径；冻结作者源保留M，编辑长度／缩放会改变公共基准粗细。这个阶段差异已写入用户说明，不能把程序外部缩放误说成作者副本行为。

Source local→完整matrix_world→WORLD采样／圆扫掠→一次inverse(host)输出。源与宿主的父级剪切、负／非均匀缩放不分解TRS；宿主不可逆输出空。`Base Curves`原生Radius保M，`Surface Curves`原生Radius重设为派生世界物理半径，仅供诊断；成网已在WORLD完成。

表面细节使用连续源参考空间，不按样条或点索引抽签。Blender5.2修改器Matrix输入无法赋值，内部改为四个隐藏Vector传递仿射噪声映射，manifest仍保存16项矩阵；不增加常用旋钮。

## 导出与用户工具

`curve_io.export_editable / set_surface_source / restore_source`负责显式冻结与切换。程序GN导出通过无profile的Curve to Mesh线框reader重建POLY，取表面前原生倍率，不读取成品表面网格。普通原生Curve直接复制数据，保Bezier手柄与插值。临时reader在finally清理。

未父级对象直接赋matrix_world会丢剪切；导出检测到这种情况时，用独立identity空物体、完整matrix_parent_inverse及identity basis冻结，副本与旧parent脱离。普通作者曲线没有manifest也可用默认规则；显式不兼容的契约／参考规则拒绝静默接入。

内嵌`PCGU_Tools.py`一次运行后提供N栏导出并切换、使用选中Curve、恢复程序源三个按钮。代码仅依赖内嵌CurveIO、bpy、stdlib与mathutils，不依赖磁盘checkout；不修改自动执行偏好。程序/手绘实时变更仍为原生GN。

## 验证证据

[独立验证](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/validation-working-2.json)265／265，246次GN读取，绑定候选SHA256`643b86cf4b4546badcced3bbaaae6259de3ecfa5142e41996d1d0156657cfce3`。[正式路径新进程读回](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/formal-readback.json)31／31，工作件、正式文件与恢复同字节，原两版及快照未变。

四树迁移位置最大`9.83e-7m`、半径`1.57e-7m`；手绘位置`3.11e-7m`、半径`3.29e-8m`。代表沉玉33轴导出无编辑回接的中心线、半径、噪声及实际网格零差异；原生剪切导出矩阵误差0。已独立测Radius改动、Bezier手柄、NURBS精确圆弧、增加／重排样条、Source/Host矩阵、质量不重抽、旧缓存不遮蔽和嵌入工具实际operators。

24组近零曲线矩阵覆盖种子7／19／53与强度0、1e-6、1e-4、1e-2、1，变化随强度趋零。观测基础根／父最大比约.800000637，考虑表面上下界仍严格<1。父查询按source-u索引保持挂接，诊断parent_u按最终世界弧长输出。

[结构图板](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/previews/review-1/structure-board.png)、[种子图板](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/previews/review-1/seeds-board.png)、手绘正侧图已实际观察。裸木轮廓和倾斜／弯曲可辨认，独立接枝的交叠仍可见；不宣称叉口融合或物种统计已完成。

首个正式QA工作报告264／265中的单失败为读取新Empty矩阵前未更新依赖图；只修reader后新进程265／265，未放宽容差或为该失败改候选。内部SurfaceReview旧嵌入工具报错不属于当前成品；历史证据保留，不合并成新通过项数。

## 制作与后续

OpenCode实际制作曲线线框快照函数`_evaluated_snapshot`，模型`opencode-go/deepseek-v4.1-flash`、low变体、会话`ses_e91834176ffemSE4xX4BYr4dpQ`；Codex完成surface、引擎、其余IO、矩阵与Radius修复、装配及独立验收。此前两个长推理会话未落地修改已中断，未将其登记为代码作者。具体见[交付记录](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/delivery.json)。

树龄、叶片生成、稀疏Bezier近似导出、叉口融合和周向树皮仍未加入。个人Smooth Normal与外部GeoTree/PCGFlower保持；日常从[成品用法](../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/README.md)进入。
