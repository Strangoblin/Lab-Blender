# 体积树叶层与叶簇方法

[PartB 模块规范](partb-module.md) · [纹理分部 UV Cycle 树叶](../../textures/knowledge/README.md) · [物种原则与避坑](species-and-pitfalls.md)

本页将 `PartB` 的 `Volume to Mesh` 模块与历史研究（`foliage-branch-relationship-research-20261027`、`branch-cluster-object-20261029`、`foliage-profile-v3`、`PGR_Smooth_Normal_User` 以及 `textures` 分部的 `Shader UV Cycle`）整合为一套**脱离旧版样条索引硬绑定、完全基于体积与局部载体契约**的树叶层构建方法。

## 1. 最简四组架构：整体体积切分与逐枝作用域平滑法线

2026-12-18 回归**一层树干、一层树枝、一层树叶**的最简结构，在保留整树手塑体积输入（`<案例>_Tree_Volume`）的前提下，通过新增的 **`Mesh to Volume`** 与升级后的 **`Volume to Mesh`** 彻底解决“整树一体大体积导致全冠像单个大球、缺少逐枝层次光影”的问题：

```text
1. [Curve to Mesh]  ──▶ 主干
2. [Curve to Mesh]  ──▶ 树枝 (Geometry + Tangent + Curve)
3. [Mesh to Volume] ──▶ 整树体积 Mesh + 树枝 Curve ──▶ K 个独立叶簇域实例（Curve-Voronoi + SDF 切分）
4. [Volume to Mesh] ──▶ For Each Instance 逐域散点 + 双对齐 + 仅作用于该枝叶簇域的 Smooth Normal
```

### `Mesh to Volume`：为什么选用 Curve-Voronoi + SDF Grid 切分？

| 候选切分思路 | 优缺点评估 |
| --- | --- |
| 纯 `Mesh Boolean`（Voronoi 多面体求交） | 面对 24–47 根树枝时布尔求交慢且易因共面出错，切出僵硬平直的多边形棱角 |
| 纯 `Points to SDF Grid` 窄带相减 | `Points to SDF Grid` 仅在窄带内保存精确距离，超出窄带被截断为背景值，直接相减会出现空洞伪影 |
| **Curve-Voronoi 归属 + 逐枝 SDF 重建（当前采用）** | **1 次向量化 `Sample Nearest` 完成无伪影精确 3D Voronoi 划分**，再在 `For Each (CURVE)` 内逐枝 `Points to SDF Grid → SDF Grid Boolean (INTERSECT Tree_SDF) → SDF Grid Offset (Cluster Gap) → SDF Grid Mean → Grid to Mesh → Geometry to Instance`，47 枝仅耗时 ~100 ms，既严格贴合手塑整树剪影，又把硬切面柔化成蓬松圆润的独立云团 |

### `Volume to Mesh`：法向内缩（`Volume Shrink`）、$R^2$ 收缩壳层散点与无翻转 3D 下垂对齐

- 入口使用 **`For Each Geometry Element (Domain = INSTANCE)`**，每次迭代只 `Realize` **单根树枝**自己的叶簇体积 `Vol_i`；
- **分布点体积必须小于实例外包络体积**：手塑 `Tree_Volume` 定义的是叶片**外轮廓**，散点前先对 `Vol_i` 沿自身光滑法向内缩 `Volume Shrink`（按 $\min(\text{Shrink},\; \max(0,\, 0.65\cdot(P - C_i)\cdot N))$ 安全限幅，保证细小末枝至少保留 35% 局部核厚，不翻转也不秃枝）；
- **收缩壳体 $R^2$ 表面散点 + 法向内凹深度（取代 $R^3$ 体积散点）**：对针叶树等上细下粗的圆锥树冠，传统 `Distribute Points in Volume` 按 $R^3$ 体积分配会导致顶冠小域点数比底层少 50–100 倍而秃顶。改为在收缩壳体表面 `Distribute Points on Faces`（$R^2$ 面积密度）再沿 `-Normal` 随机内凹 `0–0.14 m`，既保持空心壳层厚度、杜绝顶冠秃枝，又省去逐枝重复体素化，求值提速约 **2×**（四树均在 60–116 ms）；
- **无翻转 3D 枝切线对齐**：`Align Rotation to Vector` 若先对齐 `Z` 再以 `pivot_axis=Z` 对齐 `X→Tangent`，会丢失枝条全部 3D 下垂俯仰角（导致松树叶簇变横平）；若直接 `pivot_axis=AUTO` 又会在 `-X` 半侧把叶片翻个底朝天。正确顺序为 **先 `X→Tangent (pivot Z)` 偏航 → 再 `X→Tangent (pivot Y)` 俯仰 → 最后 `Z→LocalNormal (pivot AUTO)` 微调外翻**，360° 零翻转且完整保留针叶 `-25°` 至 `-60°` 下垂裙角；
- **`Align to Normal` 与 `pcgp_leaf_normal` 平滑法线仍严格采样未收缩的 `Vol_i` 光滑壳体**，因此每团叶簇既紧贴手塑体积剪影、枝间留白分明，又保持饱满平滑的球体光影过渡。

### 可选独立节点组 `Surface to Mesh`（弥补无枝区域的表面布叶）

对于**针叶树尖顶**等天然缺少树枝的区域，绝不为修补树叶而在骨架中塞入假树枝；改为使用独立的可选补充节点组 **`Surface to Mesh`** 直接对辅助表面网格（如开放底圆锥 `Fontaine_Pine_Tip_Surface`）布点成叶：

- **无枝依赖的坡向切线**：直接从表面光滑法线 $N$ 与重力方向 $D = (0,0,-1)$ 推导最速下降坡向切线 $T_{\text{slope}} = \text{Normalize}(D - (D\cdot N)\,N)$，圆锥表面 360° 自动沿母线向外向下垂落；
- **密度联动 Poisson Disk 均匀布点**：以 `Distance Min = 0.65 / sqrt(max(0.1, Density))` 避免小圆锥顶面局部扎堆或秃斑；
- **跨组复用与零侵入**：直接复用 `叶簇 · 实例化与逐域平滑法线` 与无翻转 3D 对齐；未绑定 `Surface Mesh` 时输出空几何，不影响其它阔叶树案例。

**两项权重如何按树种配合**：

| 参数 | 作用 | 阔叶团簇倾向（橡树/蒙德/银杏） | 针叶枝片倾向（枫丹松/云杉） |
| --- | --- | --- | --- |
| `Align to Normal` | 让叶片朝体积外轮廓张开，形成饱满蓬松的冠团剪影 | **高**（`0.7–1.0`） | **低–中**（`0.2–0.5`） |
| `Align to Tangent` | 让叶片沿最近枝轴切线方向延伸，体现枝叶生长指向 | **低–中**（`0.2–0.5`） | **高**（`0.8–1.0`） |
| 体积形状 | 控制叶片分布包络 | 球体/椭球/多团布尔合并的蓬松冠体 | 沿各层枝条贴合布置的扁平/长条体积，保留枝间留白 |

数据依据：历史对四套 RARA 案例实测显示，枫丹松叶簇主轴与枝切线点积中位数高达 **0.920**（必须沿枝展开并保留分层空隙），而蒙德/银杏仅 **0.303 / 0.481**（以末枝支撑的自由叶团为主）。因此**不能用单一球体随机朝向硬套针叶树**。

## 2. 代理体积平滑法线（Smooth Normal）

历史在个人 GeoTree 0.71 与 `PCG-Plants.blend` 中反复验证的 `PGR_Smooth_Normal_User` 是风格化植被最稳定的光影方法，其本质链路为：

```text
输入几何 ─▶ Mesh to Volume ─▶ Volume to Mesh ─▶ Set Shade Smooth
         ─▶ Capture Attribute (Normal) ─▶ Sample Nearest Surface ─▶ Store Named Attribute (smooth_normal)
```

在 `PartB` 体积架构下，这项能力可以**零冗余建模直接复用**：

1. `Volume to Mesh` 内部已经将 `Volume` 转为体素并重建光滑代理壳体 `Volume to Mesh`；在其后补一个 `Set Shade Smooth` 再捕获 `Normal`。
2. 实例化叶簇并在必要边界 `Realize Instances` 后（或直接在点域采样传入实例属性），将该平滑壳体法线通过 `Sample Nearest Surface` 写入命名属性（如 `pcgp_leaf_normal`）。
3. 着色器中读取该属性（经 `Vector Transform: Object → World` 归一化后接法线输入），即可消除单张面片硬折边与大片黑面，同时保留可控开关和 `Normal Scale`（体素分辨率调节光滑程度）。

## 3. 基础叶簇载体收敛与 1:1 尺寸继承契约

2026-12-18 经四案例实渲收敛为**两类高性价比基础载体**（全部保留干净 `0–1` UV 以对接 `PCGL • UV Cycle`）：

| 载体类别 / 名称 | 拓扑规模 | 构造特征与适用树种 |
| --- | --- | --- |
| **`Diamond3` 六顶点八面体十字插片** | **6 点 / 12 边 / 3 四边面** | 6 个轴向顶点（`±X, ±Y, ±Z`）构成 3 张正交菱形面片，无冗余顶点、全方位无死角，配合逐枝 `Smooth Normal` 兼具低面数与蓬松球团光影（`01_Mondstadt`、`03_Ginkgo`） |
| **`Pine_ArchFrond` 拱垂弧面** | 24 点 / 6 四边面 | 沿 `+X` 展开的 2 段拱垂 V 形屋脊长枝片 + 底部轻度龙骨，枢轴锁在根端 `X=0` 且 `V=0` 对齐 `Roots Down=True`（`02_Fontaine_Pine`） |
| **`Chenyu_CloudPad` 双层云垫弧面** | 10 点 / 8 三角面 | 2 层错落偏转 38° 的浅凸弧面菱形云垫，水平铺展、自然形成国风分层云冠（`04_Chenyu_B`） |

**叶簇输入与参数收敛契约**：

- **实例基础大小固定为 `1.0`**：面板不再暴露多余的缩放滑杆；`Volume to Mesh` 通过 `Object Info (ORIGINAL).Scale` 直接继承载体原物体的**编辑态尺寸与物体级缩放**（忽略位移），美术可直接在载体上编辑尺寸或放到树旁 1:1 直观对比。
- **高价值面板参数收敛**：`Mesh to Volume` 仅暴露 `Crown Start`、`Crown End`、`Smooth Iterations`（体素 `0.12 m`、最大枝半径 `0.90 m`、域间隙 `0.02 m` 内部固定默认）；`Volume to Mesh` 仅暴露 `Volume Shrink`、`Density`、`Align to Normal`、`Align to Tangent`、`Smooth Normal`（壳厚 `0.28 m`、随机缩放 `±22%` 内部固定默认）。
- **枢轴与接触点**：方向性强的弧面枝片（如 `Pine_ArchFrond`）把物体原点定在**叶根/连接点**并让生长轴沿 `+X` 以配合 `Align to Tangent`；对称团簇（`Diamond3`、`Chenyu_CloudPad`）保持质心在原点。

## 4. 密度控制与六档调试视图

从 `foliage-profile-v3` 和 `formal-three-layer-20261025` 提取两项高实用性的交互设计：

- **密度增减与间距联动**：若在体积散点后加最小距离去重（如 `Merge by Distance` 或 Poisson Disk），提高 `Density` 时须同步按 `1 / sqrt(Density)` 缩小最小间距（体积内三维分布按 `Density^(-1/3)`），否则新增点会被固定间距阈值得以抹除。
- **六档 Debug View**（用于快速定位问题而不改动分布与随机种子）：
  - `0` 成品视图
  - `1` 体积散点 / 锚点（检查密度与分布范围）
  - `2` 不透明载体（关闭透明遮罩，检查交叠、朝向和面数）
  - `3` 单个载体原型（核对原点、尺寸与 UV）
  - `4` 白色遮罩（检查透明边缘覆盖率）
  - `5` 法线颜色（直接把平滑法线映射为 RGB，排查反向与断裂）

## 5. 与纹理分部树叶材质的衔接

纹理分部已于 2026-12-15 交付独立的 [PCG-Textures-Leaves.blend](../../textures/output/PCG-Textures-Leaves.blend)（Blender 5.2 `Shader UV Cycle`，内置四个家族：枫丹松、蒙德、银杏、沉玉）。

- **直接复用方式**：将 `Quad` / `Cross 2` 等带标准 `0–1` UV 的载体接入 `Volume to Mesh.Instance`，赋予 `UV Cycle` 树叶材质即可在材质内实时调节 `Leaf Count`、`Leaf Size`、`Seed` 与 `Shade / Light` 配色，无需反复烘焙或重做图集。
- **渲染与通道注意**：
  - 高 `Leaf Count` 或多层叠叶优先用 **EEVEE** 预览/渲染（Cycles 透明弹射代价高）。
  - 若回接历史 RARA 图集，须显式指定渲染 UV 层 `uv_0` 并读取 **B 通道**作轮廓遮罩，不可误读图像 Alpha 通道或空的编辑态 UV。
  - 自定义叶材若需吃平滑法线，须显式读取对应属性名（如 `pcgp_leaf_normal`），否则几何节点计算的 `Smooth Normal` 不会体现在着色上。
