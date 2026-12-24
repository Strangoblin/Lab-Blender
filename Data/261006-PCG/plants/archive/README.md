# 植被历史归档

本目录记录植被分部的历史备份、代表文件校验与本地恢复区定位。历史文件不直接参与当前模块化植被生产，仅作结构观察、方法对照与回溯使用。

## 本地归档与备份

| 文件 | 来源与说明 | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| [PCG-Plants-20261029.blend](legacy/PCG-Plants-20261029.blend) | 原外层 2026-10-29 历史代表文件（三层四案例与手绘示例）；2026-12-24 模块化原型升为外层 `PCG-Plants.blend` 后移入本目录 | 11,803,415 | `649cb3573fe61c26a6cf492acab78a196a4a2f279bb9c338aca0bfafe19f3975` |
| [PCG-Plants-20261026.blend1](backups/PCG-Plants-20261026.blend1) | 原根目录遗留的 2026-10-26 自动备份，2026-12-24 整理时移入本目录 | 2,570,413 | `526b22a77757d78fd9110e5c5b19b634fd87e975e74a952409b4c90f9fbe5da6` |
| [PCG-Plants-PartB.blend1](backups/PCG-Plants-PartB.blend1) | 原 `PartB` 手工树枝的 2026-11-07 初版自动备份（与原 `PCG-Plants-Manual.blend` 逐字节一致），保留原扩展名与内容；2026-12-17 活动原型升版后原 `output/PCG-Plants-PartB.blend` 已按用户指示销毁 | 112,677 | `45a2b85040368c931fa5aaa5821abda2500c978129324afd1485852e2050038c` |

需要检查 `.blend1` 时，可在 Blender 文件浏览器开启显示备份文件并打开副本，不直接覆盖当前交付文件。

## 当前正式文件校验

| 文件 | 角色 | 字节数 | SHA-256 |
| --- | --- | ---: | --- |
| [PCG-Plants.blend](../../PCG-Plants.blend) | 当前正式单文件（2026-12-24 由原 `output/PCG-Plants-Prototype.blend` 升格；5 场景、核心四组 + 独立 `Surface to Mesh` 表面补叶，23 节点组） | 11,619,987 | `69d192f007f4d632f18d952583caf6044f71f19fd98c93acae7488c6f288a990` |

## 恢复区与历史文档定位

下列路径相对于仓库根下的本地恢复区 `.tmp/pcg-reorg-20261201/recovery/261018-PCG-Plants/`（仅本机保留；迁移前完整清单见 `.tmp/pcg-reorg-20261201/inventory-before.json`）：

| 主题 | 相对路径 | 说明 |
| --- | --- | --- |
| 旧正式版说明与总览 | `README.md`、`FORMAL.md` | 2026-10-18 至 2026-10-29 完整脉络与验证口径 |
| 四载体与正式重开报告 | `reports/cluster-quad-20261029/` | `release.json`、`modes-readback.json`（96/96）、`readback.json`（45/45） |
| 稀疏曲线拟合 | `working/sparse-curves-v6/`、`reports/sparse-curves-v6/` | 95/121 轴两锚点拟合与沉玉 B 枝根检查 |
| 三层手绘曲线实验 | `experiments/handdrawn-curves-v1/` | 多样条世界空间求值与离散父线段半径约束 |
| 宏观主干与单 Curve 密度 | `experiments/bezier-cone-v1/`、`experiments/unified-curves-v1/` | 主导路径四点干形、每单位曲线段数与冻结脚本 |
| 木部表面诊断 | `reports/wood-surface-20261020/`、`previews/wood-surface-20261020/` | 实测截面鼓包归因、独立接枝与细分边界 |
| 叶簇与枝条关系研究 | `working/leaf-relationship-research/`、`working/detach-audit-20261027/` | 四案例载体主轴与枝切线点积统计及枝根粗筛 |
| 外部原型对照 | `sources/geotree-official-0.71/`、`sources/geotree-user-0.71/` | 官网 GeoTree 0.71 与含个人 `Smooth Normal` 保护副本 |
| 原手工树枝快照 | `../PCG-Plants-Manual.blend` | 2026-11-07 原件（与上方 `.blend1` 同哈希） |

对应的设计文档与验收记录保存在仓库 `.agents/agents/blender-agent/references/pcg-plants/`；已提交历史可通过 `git ls-tree -r 4271348 -- Data` 检索。
