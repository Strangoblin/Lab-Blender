# 植被工作流

[四案例统一原型](prototype/README.md) · [模块规范](../knowledge/partb-module.md) · [曲线树干方法](../knowledge/trunk-curve-methods.md) · [体积树叶方法](../knowledge/foliage-volume-methods.md) · [检查与试装](partb-validation.md)

植被开发遵循“**手作定骨架与轮廓 → 程序切分与布叶 → 独立验收交付**”的分工，不再把会被手作直接控制的属性重复暴露到修改器面板，也不为修补树叶而往树枝骨架塞假树枝。

## 一、主干与树枝（`1–2. Curve to Mesh`）

1. **编辑态直接控形**：在 Blender 5.2 `CURVES` 对象（`<案例>_Main_Trunk`、`<案例>_Part_Branches`）的编辑模式中布置保留真实弯折的稀疏 Bézier 曲线（主干 4–13 点、树枝 2–7 点）。
2. **1:1 手柄半径与点属性 `折线度`**：截面圆半径设为 `0.5`，单侧手柄长度即严格等于实际管半径（米），梢端手柄归零自然收尖；在控制点上通过 `Control Points → Set Attribute` 调整点颜色属性 **`折线度`** 控制平滑曲线与硬朗折线过渡。修改器面板仅暴露 **`Radial Segments`**。
3. **验证木部与折线度**：切换 `Debug View = 1` 核对裸木骨架与粗细，`Debug View = 3` 查看折线度热力图。

## 二、整体体积切分叶簇域（`3. Mesh to Volume`）

1. **手塑单份整树体积**：只维护一个低面整树外壳 `<案例>_Tree_Volume`（无需逐枝手摆几十个小球），即可直接驱动整树冠层剪影。
2. **自动切分逐枝叶簇域**：`Mesh to Volume` 按 `Crown Start` / `Crown End` 跳过裸枝基部，经 3D Curve-Voronoi 归属与逐枝 SDF 重建输出 $K$ 个互不粘连的圆润枝域实例；切换 `Debug View = 2` 按颜色核对每根树枝的叶簇域分配与 `Smooth Iterations`。

## 三、逐枝叶簇与表面补叶（`4. Volume to Mesh` + 可选 `5. Surface to Mesh`）

1. **分布域法向内缩与布点**：通过 `Volume Shrink` 将每个叶簇域沿法向安全内缩（抵消叶簇载体物理半径，避免冠层蓬胀），在收缩壳体表面按 $R^2$ 密度散点并叠加无翻转 3D 枝切线/外法线双对齐。
2. **两类基础载体与 1:1 尺寸继承**：圆团阔叶（蒙德/银杏）选用 6 顶点八面体十字插片 `Diamond3`，针叶与分层云冠（枫丹松/沉玉 B）使用定制弧面（`Pine_ArchFrond` / `Chenyu_CloudPad`）。实例缩放固定为 `1.0`，直接继承载体原物体的编辑态尺寸与缩放，便于在树旁 1:1 修改对照。
3. **无枝区域用 `Surface to Mesh` 单独补叶**：如针叶树尖顶缺少树枝时，在 `Assets → Surface Mesh` 指定开放圆锥等辅助表面（如 `Fontaine_Pine_Tip_Surface`），由 `Surface to Mesh` 沿表面最速下降坡向均匀布点并复用平滑法线，不污染树枝骨架。

## 四、灌木分支（`PCG_Bush`）与植株分支（`PCG_Flower`）

1. **任意体积灌木（`PCG_Bush`，见 [build_bush.py](bush/build_bush.py)）**：直接将 `PCG_Bush` 修改器挂在任意封闭网格体积上（或指定 `Volume Object`），按造型需求在 `Scatter Mode` 中切换 `Surface`（表面均匀壳层）与 `Volume`（三维内部填充）；结合 `Volume Shrink` 抵消叶簇半径、切换 `Debug View = 1 / 2 / 3` 校验布点、内缩代理与平滑法线。
2. **纯曲线预制件植株（`PCG_Flower`，见 [build_flower.py](flower/build_flower.py)）**：按树木曲线方法在 `Stem Curves` 编辑主茎形态、1:1 手柄粗细与 `折线度`（面板仅调 `Segments`）；在 `Leaf Curves`、`Petal Curves` 中直接手绘/增删样条控制叶与花瓣的布局、弯曲、长短与 `Tilt`/`Radius`，并在 `Flower_Prefabs` 中按需编辑或替换 `Prefab_Leaf` / `Prefab_Petal` / `Prefab_Stamen`（花蕊自动落于每根茎梢）。
3. **三分支合入（[merge_plants.py](merge_plants.py)）**：统一合入外层 `PCG-Plants.blend`，自动去重共享曲线/叶簇/`PCGL` 节点组与贴图，保证 0 重复组、0 重复贴图且原四树顶点数/面数不变。

## 五、试装、复核与交付

1. 按 [检查与试装清单](partb-validation.md) 使用 Blender 5.2 `--factory-startup --background` 独立重开，核对树木/灌木/植株各场景求值、外部依赖（0 外部库、0 未打包贴图）及 42 个无 Frame 递归节点组（0 失效连线、0 `.001` 重复几何节点组）。
2. 验收通过后更新外层 `PCG-Plants.blend` 与 `output/README.md` 中的 SHA-256，同步刷新受影响的 `knowledge/` 与 [阶段记录](../memory/README.md)；不在 `output/` 堆叠重复 `.blend` 或 `.blend1`。
