# PartB 与衍生模块检查清单

[模块规范](../knowledge/partb-module.md) · [开发流程](README.md) · [交付记录](../output/README.md)

每次修改 `PartB`、新增曲线树干或体积树叶层并准备交付前，在干净副本中逐项核对以下条目。

## 1. 独立重开与依赖检查

使用 Blender 5.2 无插件启动做只读核查（不写回原文件）：

```powershell
blender -b --factory-startup ./output/PCG-Plants-Prototype.blend --python-expr "import bpy; print('libs:', len(bpy.data.libraries), 'unpacked_imgs:', [i.name for i in bpy.data.images if i.filepath and not i.packed_file], 'ngs:', sorted(g.name for g in bpy.data.node_groups if g.bl_idname == 'GeometryNodeTree'))"
```

- 确认 `libs: 0`，无悬空外部路径。
- 确认顶层修改器面板干净，个体微调参数保留在各自功能节点组内部。

## 2. 曲线与木部检查（`Curve to Mesh` / `Main`）

- **编辑实时性**：在编辑模式移动一个控制点、调整一处手柄（或 `Alt+S` 改点半径），确认网格、切线和下游叶层同步更新，无需脚本刷新。
- **生长与分段**：将 `Grow` 在 `0.2 / 0.6 / 1.0` 之间切换，将 `Segments` 在低档与默认档切换，检查枝根是否拉出父干、树皮 `uvWS` 是否随长度拉伸。
- **父半径与接缝**：若已接入树干+树枝组合，检查子枝根部是否比父干更粗、在目标视角下是否出现明显枝根悬空缺口（不把独立管段未焊接误判为可由平滑着色修复的问题）。
- **随机稳定性（如已加随机）**：`Variation / Strength = 0` 时切换随机种子，确认几何零变化；非零强度下检查树干表面无逐顶点锯齿（排查 `Random Value` 未接常量 `ID`）。

## 3. 体积与树叶层检查（`Volume to Mesh` / `Detail`）

- **单木/单叶隔离**：分别只看木部、只看体积散点、只看不透明载体与法线颜色，确认散点密度、载体原点和朝向符合目标物种（阔叶外扩、针叶沿枝）。
- **双对齐权重**：分别将 `Align to Normal` 和 `Align to Tangent` 置 `0 / 1` 切换，确认两个对齐轴向生效且无翻转。
- **载体与材质契约**：移动/缩放源载体对象，确认叶层只读取局部几何不受源场景变换影响；接入 [树叶 UV Cycle](../../textures/output/PCG-Textures-Leaves.blend) 或目标材质后，在 EEVEE 中检查遮罩边缘、平铺与 `Smooth Normal` 明暗过渡。
