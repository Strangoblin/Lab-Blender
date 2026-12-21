# 曲线树干与枝架方法

[PartB 模块规范](partb-module.md) · [物种原则与避坑](species-and-pitfalls.md) · [旧版曲线历史](../memory/early-pcg.md)

本页从 `sparse-curves-v6`、`handdrawn-curves-v1`、`unified-curve-modifier-density`、`trunk-forms-v1`、`macro-trunk-random-v1` 与 `wood-surface-diagnosis-v1` 中提炼出适用于**基于曲线自定义树干（Main）及多级树枝（Part）**的有效方法，去除旧版 121 轴固定拓扑与实测截面重定位。

## 1. 保留真实弯折的稀疏 Bézier 骨架

历史拟合曾把 95/121 条枝轴极限压缩为 2 个宽手柄锚点，但**当手柄长度改用于表达纯手柄粗细后，手柄会变短（约 0.05–0.15 m），2 点样条会退化为僵硬直线、丢失所有中间弯折**。经 2026-12-17 原型实证，正确的控制点密度规则是：

- **主干（Main）**：按真实弯曲和根部收分保留 **4–13 个锚点**（直干针叶 4 点、S 弯/多叉阔叶 7–13 点），关键转折与根部膨大处必须有显式控制点。
- **树枝（Part）**：在每一个真实拐肘处保留锚点，弯曲枝一般 **3–7 点**（直短枝 2–3 点），这样短手柄既能线性控粗细，又能让美术在编辑模式直接对拐肘点设置高 **`折线度`**。
- **编辑边界**：始终在编辑模式调控制点、手柄和 `折线度` 颜色属性；不在曲线源物体级别随意做非均匀缩放来充当造型参数。

## 2. 多样条单 Curve 与完整世界空间求值

历史从“固定 8 槽位”演化到“每层一个多样条 Curve 物体”（`handdrawn-curves-v1`），彻底解除了枝条数量上限：

1. **输入过滤**：任意单一 `Curve` 对象内允许自由增删多条开放样条（Bézier / POLY / NURBS），入口先过滤闭合样条和零长度退化样条。
2. **世界空间链路**：用 `Object Info (ORIGINAL)` 读取源曲线局部几何与完整世界矩阵，**先捕获原生 Radius / 手柄跨度**，再用完整矩阵变换到世界空间计算弧长、每米分段、父子查询和扫掠，输出前乘宿主世界矩阵的逆矩阵回转局部空间（不拆解 TRS，可正确保留父级剪切与负缩放）。
3. **层级组织**：按需拆为 `Trunk`（树干）与 `Branch`（树枝）两个源曲线对象，或在同一 Curve 内用样条属性区分层级；每层允许独立为空，不阻塞其余层求值。

## 3. 纵向与周向采样解耦

从 `unified-curve-modifier-density` 与 `wood-surface-diagnosis-v1` 验证的规则，与 PartB 的 `Seg Curve Per-Meter` 完全一致：

- **纵向段数按世界长度计算**：

  $$N = \max\left(2,\; \lceil L_{\text{world}} \times \text{SegmentsPerMeter} \rceil + 1\right)$$

  让长干和短枝保持一致的弯曲精度，不因枝长不同出现粗细不均的折线密度。
- **周向边数独立控制**：`Curve Circle` 的 `Resolution`（`Radial Segments`）按层级设定（例如主干 8–12 边、主枝 6–8 边、细枝 3–5 边），不与纵向段数绑定。
- **细分边界**：若近景树干需要 `Subdivision Surface`，必须放在木部 `Curve to Mesh` 之后、与树叶层合并之前；叶片绝不进入木部细分。同时注意 `Fill Caps` 的 n-gon 端盖与零半径尖端在 Catmull-Clark 下可能产生夹捏，近景树干根/梢端需留支撑环或关闭端盖细分。

## 4. 纯手柄半径驱动与编辑态“折线度”混合

经 2026-12-17 原型验证，树干与树枝均可统一采用**纯手柄长度控粗细 + 编辑模式颜色属性控折线度**，无需再维护另一套曲线半径或几何节点面板滑杆：

1. **纯手柄 1:1 物理半径（面板不重复暴露）**：Blender 5.2 中 `Curve to Mesh.Scale` 直接决定扫掠半径，不叠加曲线 `radius` 属性。将 `Length(Handle_Left - Handle_Right)` 直连 `Curve to Mesh.Scale` 并令 `Curve Circle Radius = 0.5`，则单侧手柄长度严格等于实际管半径（米），梢端手柄归零自动收尖。因粗细、弯折段数与 `折线度` 均已在曲线上由手作直接决定，顶层面板**仅暴露 `Radial Segments`**，避免程序滑杆与手作属性冲突。
2. **编辑模式逐点“折线度”（克服 Bézier 过于平滑）**：
   - 使用 Blender 5.2 新版 **`CURVES`** 对象（传统 `CURVE` 不支持自定义属性），保留 Bézier 控制柄并在 `POINT` 域添加颜色属性 **`折线度`**（`FLOAT_COLOR`，黑 `0` = 平滑 Bézier，白 `1` = 硬朗折线）。
   - 节点顺序必须是 **先采手柄半径，再做折线混合**：先执行 `Get Curve-Handle Radius` 捕获半径；再按每条样条的 `Spline Length` 计算统一采样点数 `SegCount`（捕获于 `CURVE` 域）；将 Bézier 路与 `Set Spline Type (Poly)` 路按**完全相同的 `SegCount`** 重采样，最后按点属性 `折线度`（红通道）逐点 `Mix (Position)`。这样既保持多样条 1:1 点序对齐，又不丢失手柄数据。
   - 需硬折处使用 `Free` 手柄（避免使用 `Vector` 手柄锁定手柄长度）。
3. **可选父半径约束（防止枝比干粗）**：在程序化或大批量生枝场景中，仍可沿用历史验证的离散父线段查询逻辑——子样条首点在阈值内查询父轴最近边半径，**仅等比缩小子枝半径、不自动吸移手绘坐标**。

实作参考见 [蒙德 1 对 1 原型](../workflow/prototype/README.md)。

## 5. 树干宏观形态族与随机隔离

`trunk-forms-v1` 与 `macro-trunk-random-v1` 证明：只对固定主干加高频噪声或小幅旋转会造成严重同质化或表面锯齿。若为曲线树干增加程序随机，应按以下三项设计：

1. **形态族优先于噪声**：在树干控制点层面构造低频宏观变化——`Upright（直立）`、`Swept（偏斜扫弯）`、`S-Curve（S 弯）`、`Low Fork（低叉）`、`High Fork（高叉）`，通过宏观参数（干高比、倾角上限、弯曲度、首枝高度）驱动，并按树种限制可用形态（单主导干针叶树禁用低/高叉）。
2. **整树随机 ID 必须显式接常量**：**Blender 5.2 实测坑**——`Random Value` 节点的 `ID` 端口若留空，会隐式读取当前点索引，导致同一树干逐顶点重抽形态、出现锯齿与接缝撕裂。所有树干级/整树级随机必须显式连接常量整数（如 `Integer 0`）。
3. **三层种子隔离**：`Trunk Seed`（树干形态）、`Branch Seed`（枝条变化）、`Foliage Seed`（叶层散点）各自独立；某层 `Variation / Strength = 0` 时，改变其种子不得引起几何漂移。

## 6. 枝根贴合与世界尺度 UV

- **枝根连接边界**：独立管段扫掠（`Curve to Mesh` + `Fill Caps`）在叉口处不是焊接拓扑，`Set Shade Smooth` 或直接 `Merge by Distance` 不能解决叉口融合。有效工程做法是在曲线层保证子枝根点落入父干半径内（程序枝可做受限根部贴合并沿枝平滑衰减），并避免将 `Seg Curve Per-Meter` 降到 `<= 1`（极低段数会使弦切直线把枝根拉离父轴，形成可见缺口）。
- **世界尺度 UV**：直接复用 PartB 的 `Get Curve-Mesh uvWS`，以截面局部坐标与 `Spline Parameter.Length` 写入点域 `uvWS`，让树皮材质按真实米制铺贴，改变枝长或 `Grow` 裁切比例时不拉伸纹理。
