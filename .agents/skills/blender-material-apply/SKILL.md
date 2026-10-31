---
name: blender-material-apply
description: Apply materials with shader node groups to scene objects
---

# 材质应用

输入：目标 `object_name`、新材质 `material_name`、已有 `node_group_name`。先读取 [节点参考](../blender-node-reference/SKILL.md)，并确认目标文件、物体和节点组存在。

在 Blender Python 中执行以下模式；通过 MCP 执行前，按 [连接检查](../blender-mcp-connect/SKILL.md) 核对实例。仅清空刚创建的材质，不清除用户材质。

```python
import bpy
obj = bpy.data.objects["TargetObject"]
ng = bpy.data.node_groups["Style Normal Binary"]
if not hasattr(obj.data, "materials") or ng.type != "SHADER":
    raise ValueError("Target cannot use a shader material")
mat = bpy.data.materials.new("NewMaterial")
mat.use_nodes = True
nodes, links = mat.node_tree.nodes, mat.node_tree.links
nodes.clear()
output = nodes.new("ShaderNodeOutputMaterial")
output.location = (400, 0)
group = nodes.new("ShaderNodeGroup")
group.node_tree = ng
group.location = (0, 0)
bsdf = nodes.new("ShaderNodeBsdfPrincipled")
bsdf.location = (200, 0)
# Style Normal Binary 的输出为 Vector，接 BSDF Normal，再接 Surface。
normal = group.outputs["Vector"]
if normal.type != "VECTOR":
    raise ValueError("Expected Vector normal output")
links.new(normal, bsdf.inputs["Normal"])
links.new(bsdf.outputs["BSDF"], output.inputs["Surface"])
obj.data.materials.append(mat)
result = {"status": "ok", "material": mat.name, "object": obj.name}
```

其他节点组必须按实际接口连接：Shader 输出可接 Surface；Color 接 Base Color；Vector 仅在含义为法线时接 Normal。不要按输出索引猜测用途。

分配前检查材质槽，避免重复追加；修改已有材质时先复制并按名称选择节点。验证分配、连线及实际渲染后，按任务要求保存。

预览命名沿用 `<ShaderName>_Holder` 与 `<ShaderName>_Mat`；空 Mesh 只是容器，查看效果需有可见几何体，可复制已有标准球体。
