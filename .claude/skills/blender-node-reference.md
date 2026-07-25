---
name: blender-node-reference
description: Blender shader node types, socket compatibility, and safe node operations reference
author: system
version: 1.0.0
---

# blender-node-reference

Agent 操作 Blender 着色器节点时的准确参考。避免清除已有节点、连错线、类型不匹配。

---

## 核心安全规则

### 规则 1：永远不要在新材质之外使用 `nodes.clear()`
```python
# ✅ 安全：新建材质
mat = bpy.data.materials.new("NewMat")
mat.use_nodes = True
mat.node_tree.nodes.clear()

# ❌ 危险：已有材质
mat = bpy.data.materials["ExistingMat"]
mat.node_tree.nodes.clear()  # 用户的所有节点会被删除！
```
如需修改已有材质，只增删特定节点，不清空。

### 规则 2：连線前驗證 socket 类型
Blender 节点 socket 有类型系统，不兼容的类型无法连接。常见类型：
- `NodeSocketShader` (BSDF/Shader) — 只能连 Material Output 的 Surface
- `NodeSocketColor` (RGBA) — 颜色
- `NodeSocketVector` (XYZ) — 向量/法线/位置
- `NodeSocketFloat` — 单值

连接前验证：
```python
from_sock = group_node.outputs[0]
to_sock = output.inputs["Surface"]
if from_sock.bl_socket_idname == to_sock.bl_socket_idname:
    links.new(from_sock, to_sock)
else:
    # 找第一个兼容的
    for out in group_node.outputs:
        if out.bl_socket_idname == "NodeSocketShader":
            links.new(out, to_sock)
            break
```

### 规则 3：用节点组，不要手写复杂节点网络
已有的 `Style Normal Binary` 等节点组是经过验证的，直接使用 ShaderNodeGroup：
```python
group_node = nodes.new("ShaderNodeGroup")
group_node.node_tree = bpy.data.node_groups["Style Normal Binary"]
```

---

## 常用节点速查

### 输出节点
| 节点 | bl_idname | 关键输入 | 说明 |
|------|-----------|----------|------|
| Material Output | `ShaderNodeOutputMaterial` | Surface (Shader) | 唯一输出，每个材质只能有一个 |
| Group Output | `NodeGroupOutput` | 自定义 | 节点组内部使用 |

### BSDF 节点
| 节点 | bl_idname | 关键输出 | 关键输入 |
|------|-----------|----------|----------|
| Principled BSDF | `ShaderNodeBsdfPrincipled` | BSDF (Shader) | Base Color (Color), Normal (Vector), Roughness (Float) |
| Diffuse BSDF | `ShaderNodeBsdfDiffuse` | BSDF (Shader) | Color (Color), Normal (Vector), Roughness (Float) |
| Glossy BSDF | `ShaderNodeBsdfGlossy` | BSDF (Shader) | Color (Color), Roughness (Float), Normal (Vector) |
| Emission | `ShaderNodeEmission` | Emission (Shader) | Color (Color), Strength (Float) |

### 纹理节点
| 节点 | bl_idname | 关键输出 |
|------|-----------|----------|
| Image Texture | `ShaderNodeTexImage` | Color (Color), Alpha (Float) |
| Noise Texture | `ShaderNodeTexNoise` | Color (Color), Fac (Float) |
| Voronoi Texture | `ShaderNodeTexVoronoi` | Color (Color), Fac (Float) |
| Texture Coordinate | `ShaderNodeTexCoord` | UV (Vector), Normal (Vector), Object (Vector) |
| Mapping | `ShaderNodeMapping` | Vector (Vector) |

### 向量/数学节点
| 节点 | bl_idname | 关键输入/输出 |
|------|-----------|---------------|
| Vector Math | `ShaderNodeVectorMath` | Vector (Vector) → Vector (Vector) |
| Normal Map | `ShaderNodeNormalMap` | Color (Color) → Normal (Vector) |
| Bump | `ShaderNodeBump` | Height (Float) → Normal (Vector) |
| Math | `ShaderNodeMath` | Value (Float) → Value (Float) |
| Separate XYZ | `ShaderNodeSeparateXYZ` | Vector (Vector) → X/Y/Z (Float) |

### 调色/混合节点
| 节点 | bl_idname | 关键输入/输出 |
|------|-----------|---------------|
| Mix | `ShaderNodeMix` | Factor (Float), A/B (各类型) → Result |
| Color Ramp | `ShaderNodeValToRGB` | Fac (Float) → Color (Color), Alpha (Float) |
| Hue/Saturation | `ShaderNodeHueSaturation` | Color (Color) → Color (Color) |
| Shader to RGB | `ShaderNodeShaderToRGB` | Shader (Shader) → Color (Color) |
| Fresnel | `ShaderNodeFresnel` | Fac (Float) |

### 节点组
| 用法 | bl_idname |
|------|-----------|
| 组节点 | `ShaderNodeGroup` — 设置 `.node_tree` 指向目标组 |
| 组输入 | `NodeGroupInput` — 节点组内部，由 interface 定义 |
| 组输出 | `NodeGroupOutput` — 节点组内部，由 interface 定义 |

---

## 节点组 interface 操作

### 读取已有接口
```python
ng = bpy.data.node_groups["Style Normal Binary"]
for item in ng.interface.items_tree:
    if hasattr(item, 'in_out'):
        direction = 'IN' if item.in_out == 'INPUT' else 'OUT'
        print(f"[{direction}] {item.name} ({item.bl_socket_idname})")
```

### 安全连接模式
```python
# 1. 先找目标 socket
surface_input = output.inputs.get("Surface")
# 2. 遍历所有输出找兼容的
for out_sock in group_node.outputs:
    # Shader 类型连 Surface，Vector 类型连 Normal
    if surface_input and out_sock.bl_socket_idname == "NodeSocketShader":
        links.new(out_sock, surface_input)
        break
```

---

## 常见错误速查

| 错误 | 原因 | 解决 |
|------|------|------|
| `nodes.clear()` 删除所有节点 | 在已有材质上执行 | 只对新建材质使用 clear() |
| socket 连接失败 | 类型不兼容 | 检查 bl_socket_idname 是否匹配 |
| 节点组的 node_tree 为 None | 未设置 node_tree 引用 | `group_node.node_tree = bpy.data.node_groups["Name"]` |
| `result` 值不可序列化 | 返回了 bpy.types 对象 | 只返回 `str`, `int`, `float`, `list`, `dict` |
| 访问 `ng.inputs` 属性错误 | 在 CompositorNodeTree 上 | 过滤 `ng.type == 'SHADER'` |
