---
name: blender-shader-io
description: Import/export shader node groups between .blend files
author: system
version: 1.0.0
---

# blender-shader-io

在 .blend 文件间导入/导出着色器节点组。

## 导入（Import）

从外部 .blend 文件追加节点组到 Library.blend：

```bash
blender --background "Library.blend" --python-expr "
import bpy
with bpy.data.libraries.load('<source_path>', link=False) as (data_from, data_to):
    data_to.node_groups = ['<group_name>']
bpy.ops.wm.save_mainfile()
# verify
ng = bpy.data.node_groups.get('<group_name>')
print('OK' if ng else 'FAIL')
"
```

## 导出（Export）

将节点组从 Library.blend 导出到目标文件：

```bash
blender --background "Library.blend" --python-expr "
import bpy
# copy group to a new minimal .blend
bpy.data.libraries.write('<target_path>', {bpy.data.node_groups['<group_name>']})
"
```

## 验证
- 操作后检查目标文件是否存在节点组
- 验证 inputs/outputs 接口完整
