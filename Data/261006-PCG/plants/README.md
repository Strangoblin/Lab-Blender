# 植被 PCG

**[打开 PCG-Plants-Prototype.blend](output/PCG-Plants-Prototype.blend)**　[模块与方法](knowledge/README.md) · [交付记录](output/README.md) · [开发流程](workflow/README.md) · [四案例总览](workflow/prototype/previews/00_overview.png)

当前植被分部已收敛为**核心四组 + 可选表面补叶组**的模块化原型（1 树干 + 1 树枝 + 1 树叶 + 可选表面补叶，共 23 个无 Frame 递归节点组，原 `PartB` 已退场）：以 `Curve to Mesh`（主干/树枝，1:1 手柄半径 + 编辑态 `折线度`）→ `Mesh to Volume`（整树体积按 Curve-Voronoi + SDF 切分为逐枝叶簇域）→ `Volume to Mesh`（`Volume Shrink` 安全法向内缩 + $R^2$ 收缩壳层散点 + 无翻转 3D 对齐 + 逐枝平滑法线）驱动蒙德、枫丹松、银杏与沉玉 B 四树，并以独立 `Surface to Mesh` 节点组无缝弥补松树无枝尖顶，内置同步自纹理分部的新版 `PCGL • UV Cycle` 树叶着色器。

| 工作 | 入口 |
| --- | --- |
| 查四案例原型与生产流程评估 | [四案例原型说明](workflow/prototype/README.md) · [总览实渲](workflow/prototype/previews/00_overview.png) |
| 查核心节点组接口与演进 | [模块节点规范](knowledge/partb-module.md) · [检查清单](workflow/partb-validation.md) |
| 构建自定义曲线树干与枝架 | [曲线树干与枝架方法](knowledge/trunk-curve-methods.md) · [模块化开发流程](workflow/README.md) |
| 构建自定义体积树叶层 | [体积树叶层与叶簇方法](knowledge/foliage-volume-methods.md) · [树叶 UV Cycle 材质](../textures/knowledge/README.md) |
| 查物种结构差异与历史避坑 | [物种原则与避坑](knowledge/species-and-pitfalls.md) · [参考与观察点](reference/README.md) |
| 查历史阶段与旧版归档 | [当前进度与脉络](memory/README.md) · [早期实验记录](memory/early-pcg.md) · [历史归档](archive/README.md) |

上级目录的 [PCG-Plants.blend](../PCG-Plants.blend) 为 2026-10-29 历史代表文件，仅保留作结构对照。`output/` 只维护当前原型交付与记录，不堆叠备份或中间版本；历史备份与恢复区定位统一放在 `archive/`。
