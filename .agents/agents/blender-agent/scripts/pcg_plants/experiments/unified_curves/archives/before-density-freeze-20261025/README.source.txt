# 单Curve共用工作流工具

当前成品与用法见[Data入口](../../../../../../../Data/261018-PCG-Plants/experiments/unified-curves-v1/README.md)，契约与证据见[实施记录](../../../../references/pcg-plants/unified-curves-v1.md)。本包为实验运行代码，不修改生产主线。

| 模块 | 职责 |
|---|---|
| extract_sources.py | 只读两份已保护快照，记录无表面随机的121轴及手绘7轴基准 |
| engine.py | 新原生GN曲线引擎、四参数、显式leader／稳定枝随机、父cap和倍率编码 |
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
