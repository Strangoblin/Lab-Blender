---
name: blender-node-reference
description: Blender shader node types, socket compatibility, and safe node operations reference
---

# 着色器节点参考

只对刚新建的材质使用 `nodes.clear()`；已有材质先复制，再增删指定节点。操作前检查目标树类型、节点和 socket 是否存在，所有 Blender Python 代码自行 `import bpy`。

## Socket 类型与连接

| Socket | 用途 | 常见目标 |
|---|---|---|
| `NodeSocketShader` / `SHADER` | BSDF 或 Shader | Material Output Surface |
| `NodeSocketColor` / `RGBA` | 颜色 | BSDF Base Color |
| `NodeSocketVector` / `VECTOR` | 向量、法线、位置 | 语义相符的 Vector 输入 |
| `NodeSocketFloat` / `VALUE` | 单值 | Roughness、Strength 等 |

部分非 Shader 类型之间 Blender 可隐式转换，但仍要验证语义。Vector 不能作为 Surface 的 Shader；`Style Normal Binary` 的 Vector 输出用于 BSDF Normal，再由 BSDF 输出连接 Surface。不要盲连 `outputs[0]`。

```python
import bpy
# group_node、bsdf、output 和 links 应在本次请求中从目标材质获取。
normal = group_node.outputs.get("Vector")  # Style Normal Binary 的实际输出名
if normal is None or normal.type != "VECTOR":
    raise ValueError("Expected a named Vector normal output")
links.new(normal, bsdf.inputs["Normal"])
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
```

现有组输出名称应通过接口查询确认；完整示例见 [材质应用](../blender-material-apply/SKILL.md)。Shader 组可直接将已验证的 Shader socket 连 Surface。

## 常用节点

| 节点 | `bl_idname` | 关键接口 |
|---|---|---|
| Material Output | `ShaderNodeOutputMaterial` | Surface (Shader)；可有多个，按目标与 active output 判断生效项 |
| Group Output / Input | `NodeGroupOutput` / `NodeGroupInput` | 由组 interface 定义 |
| Principled BSDF | `ShaderNodeBsdfPrincipled` | BSDF；Base Color、Normal、Roughness |
| Diffuse BSDF | `ShaderNodeBsdfDiffuse` | BSDF；Color、Normal、Roughness |
| Glossy / Anisotropic BSDF | `ShaderNodeBsdfAnisotropic` | 新版本使用 Anisotropic；旧 `ShaderNodeBsdfGlossy` 依版本验证 |
| Emission | `ShaderNodeEmission` | Emission；Color、Strength |
| Image Texture | `ShaderNodeTexImage` | Color、Alpha |
| Noise Texture | `ShaderNodeTexNoise` | Color、Fac |
| Voronoi Texture | `ShaderNodeTexVoronoi` | Color、Fac 等依 feature 设置 |
| Texture Coordinate | `ShaderNodeTexCoord` | UV、Normal、Object |
| Mapping / Vector Math | `ShaderNodeMapping` / `ShaderNodeVectorMath` | Vector，输出依 operation 设置 |
| Normal Map / Bump | `ShaderNodeNormalMap` / `ShaderNodeBump` | Normal；Color / Height |
| Math / Separate XYZ | `ShaderNodeMath` / `ShaderNodeSeparateXYZ` | Value / X、Y、Z |
| Mix | `ShaderNodeMix` | 数据类型决定 socket，应按实际接口选择 |
| Color Ramp | `ShaderNodeValToRGB` | Fac → Color、Alpha |
| Hue/Saturation | `ShaderNodeHueSaturation` | Color → Color |
| Shader to RGB | `ShaderNodeShaderToRGB` | Shader → Color；检查渲染引擎支持 |
| Fresnel | `ShaderNodeFresnel` | Fac |
| Group | `ShaderNodeGroup` | `.node_tree` 指向已有 ShaderNodeTree |

## Blender 4+ 接口读取

```python
import bpy
ng = bpy.data.node_groups["Style Normal Binary"]
if ng.type != "SHADER":
    raise ValueError("Expected ShaderNodeTree")
for item in ng.interface.items_tree:
    if item.item_type == "SOCKET":
        print(item.in_out, item.name, item.socket_type)
```

不要访问已移除的 `ng.inputs` / `ng.outputs`。`node_tree is None` 时先设置组引用；MCP `result` 只包含 JSON 基本类型。常见错误和非盲重试策略见 [错误参考](../../agents/blender-agent/references/error-patterns.md)。
