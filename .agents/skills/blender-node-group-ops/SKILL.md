---
name: blender-node-group-ops
description: Create, clone, rename, and connect shader node groups
---

# 节点组操作

操作前读取 [节点参考](../blender-node-reference/SKILL.md)；涉及 Geometry Nodes / PCG 递归打组、语义前缀与节点配色时，同步遵循 [节点打组策略](../../rules/node-grouping.md)。用 `bpy.data` 做数据操作；修改用户组时先复制，并检查新名称冲突。

```python
import bpy
original = bpy.data.node_groups["Style Normal Binary"]
if original.type != "SHADER":
    raise ValueError("Expected ShaderNodeTree")
new_name = "Style Normal Binary v2"
if bpy.data.node_groups.get(new_name):
    raise ValueError("Name already exists")
clone = original.copy()
clone.name = new_name
```

重命名用户数据块应在请求范围内执行；通过数据块引用更新名称，不依赖旧字符串在后续操作中仍能查找。

```python
import bpy
ng = bpy.data.node_groups["OldName"]
if bpy.data.node_groups.get("NewName"):
    raise ValueError("Name already exists")
ng.name = "NewName"
```

创建材质、连接并应用到物体，使用 [材质应用](../blender-material-apply/SKILL.md)。`Style Normal Binary` 输出是 Vector，应连 BSDF 的 Normal，由 BSDF 连 Material Output Surface。

Blender 4+ / 5.x 的输入输出定义从 `interface.items_tree` 读取，不访问旧版 `ng.inputs` / `ng.outputs`：

```python
import bpy
for ng in bpy.data.node_groups:
    if ng.type != "SHADER":
        continue
    sockets = [i for i in ng.interface.items_tree if i.item_type == "SOCKET"]
    inputs = sum(i.in_out == "INPUT" for i in sockets)
    outputs = sum(i.in_out == "OUTPUT" for i in sockets)
    print(f"{ng.name}: {len(ng.nodes)} nodes, {inputs} inputs, {outputs} outputs")
```

验证新组接口与链接，确认所有引用指向预期版本。保存文件前核对执行实例和用户未保存状态；不要清理不相关用户数据。
