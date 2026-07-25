---
name: blender-material-apply
description: Apply materials with shader node groups to scene objects
author: system
version: 1.0.0
---

# blender-material-apply

创建使用着色器节点组的材质并应用到物体。

## 参数
- `object_name` — 目标物体
- `material_name` — 新材质名
- `node_group_name` — 节点组名

## 完整流程（通过 MCP）
```python
mat = bpy.data.materials.new("material_name")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output = nodes.new("ShaderNodeOutputMaterial")
output.location = (400, 0)

group_node = nodes.new("ShaderNodeGroup")
group_node.node_tree = bpy.data.node_groups["node_group_name"]
group_node.location = (0, 0)

links.new(group_node.outputs[0], output.inputs["Surface"])

obj = bpy.data.objects["object_name"]
obj.data.materials.append(mat)
result = {"status": "ok", "material": mat.name, "object": obj.name}
```

## 预览物体约定
本项目使用空 Mesh 物体作为材质预览容器：
- 物体名格式：`<ShaderName>_Holder`
- 材质名格式：`<ShaderName>_Mat`
- 标准球体 `.copy()` 用于展示（如果有的话）
