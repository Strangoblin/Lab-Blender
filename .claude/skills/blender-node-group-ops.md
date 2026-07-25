---
name: blender-node-group-ops
description: Create, clone, rename, and connect shader node groups
author: system
version: 1.0.0
---

# blender-node-group-ops

操作当前场景中的着色器节点组。

## 克隆（clone）
```python
original = bpy.data.node_groups["Style Normal Binary"]
clone = original.copy()
clone.name = "Style Normal Binary v2"
```

## 重命名（rename）
```python
ng = bpy.data.node_groups["OldName"]
ng.name = "NewName"
```

## 创建材质并连接（create + connect）
```python
mat = bpy.data.materials.new("MatName")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output = nodes.new("ShaderNodeOutputMaterial")
group_node = nodes.new("ShaderNodeGroup")
group_node.node_tree = bpy.data.node_groups["Style Normal Binary"]

# Connect first output to Surface
links.new(group_node.outputs[0], output.inputs["Surface"])
```

## 应用到物体（apply）
```python
obj = bpy.data.objects["TargetObject"]
obj.data.materials.append(mat)
```

## 列出所有（list）
```python
for ng in bpy.data.node_groups:
    if ng.type == 'SHADER':
        print(f"{ng.name}: {len(ng.nodes)} nodes, {len(ng.inputs)} inputs, {len(ng.outputs)} outputs")
```

## 注意事项
- 修改前先克隆（C1: 非破坏优先）
- 使用 `bpy.data` 而非 `bpy.ops`（更快、无状态）
