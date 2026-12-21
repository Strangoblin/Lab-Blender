# Toon · 成人素体、头脸与程序化发型

**Blender 5.2 LTS　|　2026-12-21　|　静态 A 姿**

**单网格连续体型 × 连续体态制作器（主工作文件）**　从 [ToonBody.blend](ToonBody.blend) 开始。选中 `ToonBody`，打开修改器 **身体原型**（双面板：`全局控制` / `细节控制`）：在 **全局控制** 中选 `性别`（女/男）、拖动 **`体型`（0.00 小型 ↔ 0.50 中型 ↔ 1.00 高挑）** 连续生成任意身高体型（女 142.5–173.5 cm / 男 147.0–178.5 cm）、拖动 **`体态`（0.00–1.00）** 连续调节性别化特征（女：清瘦低脂 ↔ 标准 ↔ 丰腴曲线；男：清瘦 ↔ 精干 ↔ 强壮宽肩厚肌）、切换 `细分`（LOD 0/1/2）；在 **细节控制** 中调节 7 项男女通用比例（`肩宽 / 手臂长度 / 手臂粗细 / 腿长 / 腿粗 / 身体宽度 / 头部宽度`）。同性别共享同一套 HM08 裸模拓扑（9,264 点 / 9,242 四边面 / 统一 UV / 15 组衣物区顶点组），后续衣物层在 `体型 = 0.50` 绑定一次即可自动适配全区间体型。按 F12 检查二阶明暗，拖动第 1–80 帧检查光向。只想对照头脸法线时打开 [ToonFace.blend](ToonFace.blend)。

头发制作统一使用 [ToonHair.blend](ToonHair.blend)。同一场景保留 Pelica、Chen 的参考、A 基础扫掠和 B 独立束与合纵束。先读[曲线分层制作流程](hair/workflow/README.md#layering)。查看[分层避让对照](hair/output/Avoidance/Stages.png)、[合纵束开缝与拓扑](hair/output/Avoidance/ToonHair-Joins.png)、[整头对照](hair/output/Avoidance/ToonHair-AB.png)和[操作说明](hair/workflow/README.md)。

| 分部 | 参考 | 工作流 | 开发记录 | 输出 |
| --- | --- | --- | --- | --- |
| [身体](body/README.md) | [宿主与许可](body/reference/README.md) | [建模和验证](body/workflow/README.md) | [拓扑与驱动](body/memory/README.md) | [预览与验证](body/output/README.md) |
| [面部](face/README.md) | [PMX 与贴图](face/reference/README.md) | [换脸接口](face/workflow/README.md) | [局部坐标](face/memory/README.md) | [接缝与法线](face/output/README.md) |
| [头发](hair/README.md) | [曲线与头模](hair/reference/README.md) | [编辑与复查](hair/workflow/README.md) | [扫掠与拼合](hair/memory/README.md) | [预览与验证](hair/output/README.md) |

各工作文件均可独立打开。发型文件使用静态头模对位。身体文件内置脸模副本，改动 ToonFace 后需要重新装配。男女共用一张脸。颈口伸入头部，脸与后脑分件对齐，未焊接。当前交付用于比例、造型和着色检查，尚无动作骨架、表情绑定或引擎自动 LOD。

本机可查看 [体型对照](body/output/ToonBody-Forms.png)、[体态对照](body/output/ToonBody-Presets.png)、[默认着色](body/output/ToonBody-Cycles.png) 和 [头脸三视图](face/output/ToonFace-Fit.png)。预览仅在本地保存。
