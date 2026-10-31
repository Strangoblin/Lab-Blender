# 单Curve共用工作流工具

当前成品与用法见[Data入口](../../../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/README.md)，当前修订见[曲线修改器密度](../../../../references/pcg-plants/unified-curve-modifier-density-20261025.md)，初版契约见[实施记录](../../../../references/pcg-plants/unified-curves-v1.md)。本包为实验运行代码，不修改生产主线。

直接Run Script入口由`direct_scripts.py`实现，`bundle_direct_scripts.py`将CurveIO和入口代码打成Data下两个自包含文件，见[直接脚本](../../../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/tools/README.md)。当前v3调用`run_apply(context)`，只执行`freeze_curve_in_place(source)`，没有密度参数、重采样调用或面板注册。重打包仅覆盖哈希仍匹配manifest的已生成文件，保护用户自行修改。

曲线密度由`curve_sampling.py`在原生GN最终输出边界实现，修改器输入为`Curve Segments per Unit`，Float默认4、范围0–128，与Surface Quality独立。内部65点结构／随机／挂点／父半径约束不变；`Reference Curves`输出未采样参考，`Curves`输出世界长度密度采样后曲线。重编码M保新点的物理半径，父域诊断属性仍属原参考域，不当作稀疏父曲线的重新查询。已冻结Curve重跑Apply保持现状；需改段数先恢复生成器，再调修改器。

旧v2曾在脚本顶部用`CURVE_SEGMENTS_PER_UNIT`采样，其68项`validate_curve_density.py`报告为历史；55项`validate_direct_scripts.py`对应更早完整65点快照。兼容API `freeze_curve_in_place(..., density=None)`与`resample_curve_in_place(...)`仍保留，当前直接脚本不使用其中的密度功能。

2026-10-25当前升级入口为`upgrade_curve_modifier_density.py`，读取已同步独立快照，复制成熟曲线root后新增输出采样，迁移16个生成修改器并保留原四随机值与全部17个Surface参数；只写新工作件。`validate_curve_modifier_density.py`本轮106项独立验收通过，`read_curve_modifier_delivery.py`正式路径新进程47项通过；默认589曲线点／3986面。`preview_curve_modifier_density.py`展示曲线密度1／4／8与直接Apply，应用前后PNG同字节。

前一轮`upgrade_density_freeze.py`克隆17个表面到世界长度密度组；`Quality`为Float段数／世界单位，另有独立`Radial Segments`。[表面密度修订](../../../../references/pcg-plants/unified-density-freeze-20261025.md)记录该版61项增量验收与35项正式读回。

`validate_density_freeze.py / preview_density_freeze.py / read_density_delivery.py`覆盖前一版表面采样与原位应用。下表`build.py / validate.py / read_delivery.py`为初版装配与265／31历史证据，不能重跑当成当前品质合同；初版源码冻结于`archives/before-density-freeze-20261025/`。

| 模块 | 职责 |
|---|---|
| extract_sources.py | 只读两份已保护快照，记录无表面随机的121轴及手绘7轴基准 |
| engine.py | 新原生GN曲线引擎、四参数、显式leader／稳定枝随机、父cap和倍率编码 |
| curve_sampling.py | 复制成熟root，在65点参考之后增加独立世界长度密度输出；保留参考输出供QA |
| upgrade_curve_modifier_density.py | 只读来源快照，迁移曲线修改器并嵌入直接脚本，写新工作件 |
| validate_curve_modifier_density.py | 独立读取原65点参考、采样曲线及实际Apply结果，不保存blend |
| surface.py | 单Curve世界空间扫掠、两个随机参数、质量和隐藏噪声框架 |
| curve_io.py | 独立可编辑副本、完整仿射冻结、显式使用／恢复；可脱离仓库嵌入Text |
| addon.py | 可选N栏按钮；显式注册，不改自动执行偏好 |
| build.py | 从只读基准创建新工作文件、示例场景和内嵌工具，保护旧图内容 |
| validate.py / qa_helpers.py | 独立几何与行为期望、一次性夹具，不保存blend |
| preview.py | 固定机位正／侧与三种子图，不保存blend |
| read_delivery.py | 正式路径与QA同字节确认、31项新进程读回 |

所有输出使用尚不存在的路径。新工作件由build生成、独立验证，再按哈希复制到成品与恢复目录；不让builder直接覆盖已交付文件。`--skip-export`只用于内部组装探针，不作为正式构建方式。

```powershell
& $blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/experiments/unified_curves/build.py -- --output <新工作件绝对路径>
& $blender --background --factory-startup --disable-autoexec <工作件> --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/experiments/unified_curves/validate.py -- --report Data/261018-PCG-Plants/experiments/unified-curves-v1/reports/<新报告>.json
```

`$blender`取本机配置，命令示例不代表已完成预操作保存。旧文件写入仍遵守项目安全规则；本轮来源独立快照与旧两版成品均未覆盖。公开表面`Base Curves`的原生Radius为倍率，`Surface Curves`为派生世界物理半径，不能混作作者源再次计算参考规则。
