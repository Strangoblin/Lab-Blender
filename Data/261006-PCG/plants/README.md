# 植被 PCG

**[打开 PCG-Plants.blend](../PCG-Plants.blend)**　[模块与方法](knowledge/README.md) · [交付记录](output/README.md) · [开发流程](workflow/README.md) · [全植被总览](workflow/prototype/previews/00_overview.png)

当前植被分部已形成**树木（Tree）+ 灌木（Bush）+ 植株（Flower）三大分支**统一合入 [PCG-Plants.blend](../PCG-Plants.blend) 的模块化单文件（**9 场景、42 个无 Frame 递归几何节点组、0 重复组/贴图**）：

- **树木（`PCG_Plant_Minimal`）**：核心四组 + 可选独立 `Surface to Mesh`（1 树干 + 1 树枝 + 1 树叶 + 可选表面补叶，仅 9 参数），驱动蒙德、枫丹松、银杏与沉玉 B 四树，内置同步自纹理分部的新版 `PCGL • UV Cycle` 树叶着色器。
- **灌木（`PCG_Bush`）**：复用树木表面/体积布点、叶簇载体与平滑法线契约，支持任意网格体积（自动回退宿主 `Geometry` 或可选 `Volume Object`）与 `Surface`（Poisson Disk 表面均布）/ `Volume`（抖动三维点阵均匀填充）双模式。
- **植株（`PCG_Flower`）**：树木曲线架构的生产级变体——茎沿用 `Curve to Mesh`（1:1 手柄半径 + 编辑态 `折线度`，仅开放 `Segments`）；叶、花、蕊全部预制件化，由 `Leaf Curves` / `Petal Curves` 通过共用 `Curve to Prefab` 驱动弯曲与缩放，花蕊通过 `Endpoint to Prefab` 直接实例化于茎顶梢。

| 工作 | 入口 |
| --- | --- |
| 查总览与各分支实渲 | [全植被总览](workflow/prototype/previews/00_overview.png) · [树木四案说明](workflow/prototype/README.md) · [灌木总览](workflow/prototype/previews/05_bush_overview.png) · [植株变体](workflow/prototype/previews/08_flower_variants.png) |
| 查核心节点组接口与演进 | [模块节点规范](knowledge/partb-module.md) · [检查清单](workflow/partb-validation.md) |
| 构建曲线树干、枝架与植株 | [曲线树干与枝架方法](knowledge/trunk-curve-methods.md) · [模块化开发流程](workflow/README.md) |
| 构建体积树叶层与灌木体 | [体积树叶层与叶簇方法](knowledge/foliage-volume-methods.md) · [树叶 UV Cycle 材质](../textures/knowledge/README.md) |
| 查物种结构差异与历史避坑 | [物种原则与避坑](knowledge/species-and-pitfalls.md) · [参考与观察点](reference/README.md) |
| 查历史阶段与旧版归档 | [当前进度与脉络](memory/README.md) · [早期实验记录](memory/early-pcg.md) · [历史归档](archive/README.md) |

正式植被成果只维护上级目录的 [PCG-Plants.blend](../PCG-Plants.blend)。`output/` 仅记录交付信息，不堆叠 `.blend` 副本或备份；2026-10-29 旧版代表文件、历史备份与恢复区定位统一放在 `archive/`。
