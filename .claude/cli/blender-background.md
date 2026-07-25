---
name: blender-background-cli
description: Blender background mode command reference for batch operations
type: reference
---

# Blender Background Mode Reference

## 基础命令

```bash
blender --background [file.blend] --python-expr "..."
blender --background [file.blend] --python script.py
blender --background --python-expr "..."  # 无文件启动
```

## 常见操作

### 读取场景
```bash
blender --background "Library.blend" --python-expr "
import bpy, json
objects = [{'name': o.name, 'type': o.type, 'materials': [m.name for m in o.data.materials if m]} for o in bpy.data.objects]
print(json.dumps(objects, indent=2, ensure_ascii=False))
"
```

### 追加节点组
```bash
blender --background "Library.blend" --python-expr "
import bpy
with bpy.data.libraries.load('<source.blend>', link=False) as (df, dt):
    dt.node_groups = ['<Name>']
bpy.ops.wm.save_mainfile()
"
```

### 创建材质+物体
```bash
blender --background "Library.blend" --python-expr "
import bpy
mat = bpy.data.materials.new('Mat')
mat.use_nodes = True
mat.node_tree.nodes.clear()
out = mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
grp = mat.node_tree.nodes.new('ShaderNodeGroup')
grp.node_tree = bpy.data.node_groups['Style Normal Binary']
mat.node_tree.links.new(grp.outputs[0], out.inputs['Surface'])
mesh = bpy.data.meshes.new('Mesh')
obj = bpy.data.objects.new('Holder', mesh)
bpy.context.collection.objects.link(obj)
obj.data.materials.append(mat)
bpy.ops.wm.save_mainfile()
"
```

## 注意事项
- `--background` 模式禁用 GUI，必须用 `bpy.ops.wm.save_mainfile()` 保存
- 无用户交互：不能使用 `bpy.context.active_object` 等依赖 UI 上下文的属性
- 使用 `bpy.data` 而非 `bpy.context` 进行数据操作
