# PartB 树枝模块规范

[打开 PCG-Plants-Prototype.blend](../output/PCG-Plants-Prototype.blend) · [交付记录](../output/README.md) · [检查与试装](../workflow/partb-validation.md)

> 历史演进说明：原手工基准 `PCG-Plants-PartB.blend` 已按用户指示退场销毁（2026-11-07 初版备份留存于 [历史归档](../archive/README.md)），其核心节点已升级并整合至当前统一原型 [PCG-Plants-Prototype.blend](../output/PCG-Plants-Prototype.blend) 的 7 个共用几何节点组中。本页保留其起源结构与演进校准记录。

`PCG-Plants-PartB.blend`（2026-12-17）是用户手工封装的模块化树枝基准件，在 Blender 5.2.0 LTS 读回无外部库与外部资源路径。它用两个清晰的顶层功能组把**曲线成木**与**体积成叶**解耦，后续树干与树叶层均以此接口为基石扩展。

## 场景对象与顶层拼装

| 对象 | 类型 | 作用 |
| --- | --- | --- |
| `贝塞尔曲线·BézierCurve` | `CURVE`（3D） | 单条 3 控制点 Bézier 样条，点坐标 `(-1, 0, 0)` → `(1.0277, -0.7733, 0)` → `(3.0052, -1, 0)`；`bp[0]/bp[1]` 手柄为 `ALIGNED`，梢端 `bp[2]` 左右手柄归零以自然收尖 |
| `立方体·Cube` | `MESH` | 宿主对象，挂载几何节点修改器 `几何节点·GeometryNodes`（顶层节点组 `几何节点·Geometry Nodes`） |

顶层组装数据流：

```text
Object Info (BézierCurve) ─┐
Value (Grow) ──────────────┴─▶ [Curve to Mesh] ── Geometry ─────────────────────────┬─▶ Join Geometry ─▶ Output
                                     │                                               │
                                     ├─ Geometry (Mesh) ─┐                           │
                                     └─ Tangent ─────────┤                           │
                                                         ▼                           │
UV Sphere → Transform(4,2,2) ── Volume ──────────▶ [Volume to Mesh] ── Instances ────┘
Grid (1×1, 2×2) ─────────────── Instance ────────┘
```

## 核心节点组接口

### 1. `Curve to Mesh`（曲线 → 木部网格与切线）

| 方向 | 端口名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| Input | `Curve` | Geometry | — | 输入树枝/树干曲线几何 |
| Input | `Grow` | Float | `1.0` | 接 `Trim Curve` 的 `End`（Factor 模式），控制生长裁切比例 |
| Output | `Geometry` | Geometry | — | 扫掠后的封闭网格，点域写入 `uvWS`（`FLOAT_VECTOR`） |
| Output | `Tangent` | Vector | `(0,0,0)` | 裁切后曲线在扫掠前捕获的切线字段，沿扫掠传递到木部表面 |

内部串联的三个通用子组：

| 子组 | 端口 | 职责与实现要点 |
| --- | --- | --- |
| `Get Curve-Mesh uvWS` | `Curve`, `Profile Curve` → `Curve`, `Profile Curve`, `uvWS` | 分别捕获截面曲线局部 XY 位置与主曲线 `Spline Parameter.Length`（作 Z），拼合为世界尺度三维坐标 `(profile_X, profile_Y, curve_Length)`，经 `Store Named Attribute` 存入 `uvWS`（点域），避免树皮贴图随枝长拉伸 |
| `Get Curve-Handle Radius` | `Curve` → `Curve`, `Radius` | 计算 `Length(Handle_Left - Handle_Right)`，同时驱动 `Set Curve Radius` 与输出捕获字段 `Radius` |
| `Seg Curve Per-Meter` | `Curve`, `Segments=1.0` → `Curve` | 用 `Curve Length × Segments + 1`（`MULTIPLY_ADD`）驱动 `Resample Curve (Count)`，保证不同长度曲线保持一致的每米分段密度 |

扫掠截面当前为 `Curve Circle`（`Resolution=3`，`Radius=0.2`），`Curve to Mesh` 开启 `Fill Caps`。

### 2. `Volume to Mesh`（体积包络 → 双对齐叶簇实例）

| 方向 | 端口名 | 类型 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| Input | `Volume` | Geometry | — | 决定叶冠范围的封闭体积网格（当前示例为缩放后的 `UV Sphere`） |
| Input | `Instance` | Geometry | — | 单个叶簇载体网格（当前占位为 1×1 `Grid`） |
| Input | `Mesh` | Geometry | — | 参考木部网格（接收 `Curve to Mesh.Geometry`），用于最近表面查询 |
| Input | `Tangent` | Vector | `(0,0,0)` | 木部网格携带的枝轴切线字段（接收 `Curve to Mesh.Tangent`） |
| Input | `Align to Normal` | Float | `1.0` | 叶片对齐体积表面外法线的权重（0–1） |
| Input | `Align to Tangent` | Float | `1.0` | 叶片对齐最近枝轴切线的权重（0–1） |
| Output | `Instances` | Geometry | — | 分布于体积内且完成双轴对齐的叶簇实例集合 |

内部两路协同机制：

1. **体素化与散点**：`Volume` 经 `Mesh to Volume`（`Resolution Mode=Amount`，`Voxel Amount=64`，`Interior Band Width=0.2`，`Density=1.0`）后，一路进 `Distribute Points in Volume`（`Random`，`Density=1.0`）生成内部叶点。
2. **外法线代理 + 枝切线对齐**：同一体积另一路进 `Volume to Mesh` → 捕获表面 `Normal` → `Sample Nearest Surface` 为每个内部叶点采样由内向外的平滑表面法线，接一级 `Align Rotation to Vector`（权重 `Align to Normal`）；再用 `Sample Nearest Surface` 从木部 `Mesh` 读取 `Tangent`，接二级 `Align Rotation to Vector`（权重 `Align to Tangent`），最后输出到 `Instance on Points`。

## 实测细节与后续扩展注意

1. **纯手柄 1:1 物理半径与不重复暴露（Blender 5.2 实测校准）**：Blender 5.2 中 `Curve to Mesh` 的 `Scale` 端口**直接替代**（而非相乘叠加）曲线自带的 `radius` 属性。因此 `Get Curve-Handle Radius` 只需输出 `Length(Handle_Left - Handle_Right)` 直连 `Curve to Mesh.Scale`，配合 `Curve Circle Radius = 0.5`，单侧手柄长度即严格等于实际管半径（1:1 所见即所得）。主干和树枝的粗细、`折线度`、纵向弯折均由曲线顶点手作控制，顶层面板**只暴露 `Radial Segments`**，不再叠放冲突的宽度或折线度滑杆。
2. **折线度与新版 `CURVES` 编辑态属性**：传统 `CURVE` 对象不支持自定义颜色属性；采用 Blender 5.2 新版 `CURVES`（保留 Bézier 手柄）可直接在点域挂接颜色属性 `折线度`，先提取手柄半径、再按 `折线度` 混合 Bézier 与 `Poly`，实现编辑模式逐点控制折线度且不破坏纯手柄控粗细。详见 [蒙德 1 对 1 原型](../workflow/prototype/README.md) 与 [曲线树干方法](trunk-curve-methods.md)。
3. **多样条分段升级**：`PartB` 的 `Seg Curve Per-Meter` 使用 `Curve Length`（全物体总长），仅适用于单条样条；在多枝 `CURVES` 对象中须改用 **`Spline Length`**（单条样条各自长度），避免短枝与长干共用总长导致段数失衡。
4. **当前未暴露到外部修改器的内部参数**：`Segments`、截面 `Resolution`、`Voxel Amount` 等细节保持在子组内部。参照建筑分部规范，**只将真正跨资产复用的控制项提升为节点组端口，不将所有内部细节堆到顶层修改器面板**。
5. **平滑法线零成本复用**：`Volume to Mesh` 已内置 `Volume to Mesh → Capture Normal → Sample Nearest Surface`，在其后补 `Set Shade Smooth` 并将采样法线存入 `pcgp_leaf_normal`，即可直接复刻历史最有效的 `Smooth Normal` 风格化光影，详见 [体积树叶层与叶簇方法](foliage-volume-methods.md)。
