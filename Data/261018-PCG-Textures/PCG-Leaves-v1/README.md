# PCG-Leaves-v1

`261018-PCG-Textures` 下的程序化树叶正式版，产品版本 `1.2.0`。四个家族 `Mondstadt / Fontaine_Pine / Ginkgo / Chenyu_B`，每族 4 个图集变体。正式交付只保留这一份 `.blend`；`recovery/` 只保存覆盖前的安全副本，不作为并列版本。

## 基本纹理 + 程序化分布

整个叶片纹理拆成两个可独立检查的部分：

| 部分 | 节点组 | 职责 |
|---|---|---|
| 基本纹理 | `PCGL_LeafBase_<family>` | 采样一张 512 px 叶片／针叶 sprite，输出 Detail、单通道 Mask、Normal；松树额外读取 Pivot |
| 程序化分布 | `PCGL_LeafPattern_<family>_<A-D>` | 把基本纹理放到抖动网格上，暴露 `Leaf Density` 与 `Leaf Size` |

基本纹理组只回答“一个叶片长什么样”，不包含密度或大小参数；分布组不直接采样贴图，只回答“叶片放在哪里、放多少、放多大”。分布组以 3 个（松树 2 个）`PCGL_LeafBase_*` 实例复用同一套基本纹理。

材质上的 `Leaf Pattern` 是分布组。展开它即可看到内部的 `Base Texture` 实例；改基本纹理只影响外观，改分布组只影响摆放与数量。

### 松树为什么有两个 Base 实例

松树的 Pivot 图给出每根针叶的根部和密度排名；针叶的可见采样 UV 依赖按根部缩放后的位置。如果 Pivot 与可见贴图放在同一个组实例里，UV 会依赖该实例自己的 `Root` 输出，形成循环，Blender 会把 UV 置零。因此每个针叶层使用两个同一 `PCGL_LeafBase_Fontaine_Pine` 实例：一个只读 Pivot，一个读缩放后的 Detail／Mask／Normal。二者仍是同一套基本纹理，不是两套贴图。

## 基本纹理契约

| 图像 | 色彩空间 | 用途 |
|---|---|---|
| `*-leaves-detail.png` | sRGB | 叶片颜色与细节；不参与遮罩 |
| `*-leaves-mask.png` | Non-Color，8-bit 灰度 | 唯一遮罩；Closest 采样，避免过滤／mip 产生接缝 |
| `*-leaves-normal.png` | Non-Color | 切线空间法线 |
| `Fontaine_Pine-leaves-pivot.png` | Non-Color | R/G 为针叶根 UV，B 为密度排名 |

叶片与树枝是两套独立纹理，各只有一张遮罩；材质不使用 `Separate Color` 从多通道图里拆遮罩。所有图集图在 `.blend` 内打包，`textures/` 保留可重建的 PNG 与 `atlas.json`。

## 程序化分布

- 抖动网格：`UV × grid scale → FLOOR` 得到 cell id，再用 White Noise 抖动 cell 中心；每个 cell 一个叶片根点。当前不使用 Voronoi，也不使用旧 `Noise` 密度场。
- 宽叶：3 层网格。`Density < 1` 时按概率丢弃整 cell；`Density > 1` 时第 2／3 层增加真实叶片，而不是给同一遮罩加透明度。
- 松树：2 层针叶簇，底部锚定；用程序化锥形枝冠与细枝遮罩约束轮廓；针叶按 Pivot 根部缩放，密度阈值整根针叶。
- `Leaf Size` 在分布组内围绕每个叶片／针叶自己的根点缩放；载体对象始终保持单位缩放。
- tile 边缘使用平滑窗淡出，避免硬矩形切叶。

## 载体

| 家族 | 载体 | 拓扑 |
|---|---|---|
| Mondstadt / Ginkgo / Chenyu_B | 正八面体 | 6 顶点 / 12 边 / 3 个互相垂直的四边面 |
| Fontaine_Pine | 3 张交叉竖直卡片 | 12 顶点 / 3 个四边面，不使用八面体 |

宽叶八面体的六个顶点到中心 `(0, 0, r)` 等距，所有边长相等，对象缩放为 1。每个面各自采样完整 sprite，叶片不存在被载体整体缩放的情况。

## 参数与预设

| 参数 | 范围 | 基线 | 语义 |
|---|---:|---:|---|
| `Leaf Density` | 0.25–2.0 | 1.0 | 占用 cell 比例；大于 1 增加真实叶片层 |
| `Leaf Size` | 0.55–1.60 | 1.0 | 围绕每个叶片／针叶根点缩放 |

`PCGL_Parameter_Study` 使用三组预设：`Sparse 0.55 / 0.75`、`Baseline 1.00 / 1.00`、`Dense 1.70 / 1.30`。参数在材质的 `Leaf Pattern` 组节点上，每个材质实例独立；复制材质即可派生新变体。

## 场景

- `PCGL_Showcase`：四组枝条标本，含概览、正面和三分之四相机。
- `PCGL_Cluster_Library`：4 家族 × 4 图集变体的正视档案。
- `PCGL_Parameter_Study`：4 家族 × 3 预设的密度／大小对照。
- `PCGL_Branch_Card_Library`：独立树枝卡片档案，不混入叶片材质。

## 文件

- `PCG-Leaves-v1.blend`：唯一正式版。
- `textures/`：29 张 PNG 与 `atlas.json`；叶片图集 1024，单 tile 512。
- `reports/reference-distribution.json`：参考资产分布审计。
- `reports/validation-v1.json`：独立 Blender 5.2 验证报告，0 errors。
- `previews/`：正式文件的相机渲染与 `receipt.json`。
- `recovery/`：覆盖前版本，仅用于恢复，不作为活动版本。
- `tools/`：图集生成、构建、验证、预览渲染脚本。

## 验证

正式文件 SHA256 `578306d19f72388ac5e359b4842f1950abbbfedb314c6eb619b2cd21ffaff76e`。独立验证覆盖：

- 4 个基本纹理组、16 个分布组、16 个叶片材质、4 个树枝材质、4 个场景。
- 12 个宽叶网格为 6 顶点 / 12 边 / 3 面，顶点等距、边长相等、对象缩放 1；4 个松树网格为 3 张交叉卡片。
- 分布组引用正确的基本纹理实例，不直接采样图像；宽叶为 3 层、松树为 2 层，均有 White Noise 抖动网格；旧 Voronoi／Noise 密度节点为 0。
- 所有图集图已打包；遮罩为 8-bit 灰度，Mask／Pivot 使用 Closest。
- 无 Geometry Nodes；参考源 SHA `3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb` 未改变。

宽叶八面体边长实测：Mondstadt `0.368021`、Ginkgo `0.430496`、Chenyu_B `0.561997`，同族四个变体一致。

构建脚本重建一致性：16 个宽叶分布组与正式文件逐节点一致（186 节点 / 243 连线）；4 个松树组在忽略正式文件里 16 个未连接的遗留节点后同样一致。用重建文件渲染全部相机，与 `previews/` 逐像素比对，差异超过 2% 的像素占比为 0。

## 重建

```powershell
$blender = 'C:\Programs\Blender\Blender Foundation\Blender 5.2\blender.exe'
$root = 'Data/261018-PCG-Textures/PCG-Leaves-v1'

& $blender -b --factory-startup --disable-autoexec --python-exit-code 1 `
  --python "$root/tools/build_leaves_v1.py" -- `
  --atlas "$root/textures" `
  --distribution "$root/reports/reference-distribution.json" `
  --output '.tmp/PCG-Leaves-v1-candidate.blend' `
  --source-blend 'Data/261018-PCG-Plants/candidates/reference-restoration-v1/RARA-Reference-v2.blend'

& $blender -b --factory-startup --disable-autoexec '.tmp/PCG-Leaves-v1-candidate.blend' `
  --python-exit-code 1 --python "$root/tools/validate_leaves_v1.py" -- `
  --output '.tmp/validation-v1.json'

& $blender -b --factory-startup --disable-autoexec '.tmp/PCG-Leaves-v1-candidate.blend' `
  --python-exit-code 1 --python "$root/tools/render_previews.py" -- `
  --output '.tmp/leaf-review'
```

图集需要重生成时使用 `tools/leaf_atlas_v2.py`，再把 PNG 与 `atlas.json` 放入 `textures/`；构建脚本会拒绝覆盖已存在的输出。

## 已知限制与下一轮

- 松树正面仍偏柱状／片状：当前是整高卡片上的锥形遮罩。下一轮应按每个针叶簇堆叠出侧向枝瓣和逐层收尖，而不是只用一个整高窗口。
- 叶片图集是程序生成的 512 px sprite，轮廓和叶脉细节仍可继续改进；改进基本纹理会直接反映到所有分布变体，不需要改分布契约。
- 图集固定 1024、遮罩 Closest 采样；远景可能需要 mip／LOD 或烘焙版本。当前适合作为可编辑程序化源资产，不是最终游戏贴图。
- 树枝卡片是独立资产，尚未与叶片载体做接枝或风摆。
- 参考资产的叶片是特定美术风格；当前优先保证“完整叶片、无毛刺、密度／大小可控”，不追求逐叶形状等同。
- 后续方向的取舍见 `experiments/gn-bake-leaf-tile-v1/`：叶片 UV 格子法在结构上无法兼顾密布与无缝，下一步改用几何节点散布后整张烘焙。
