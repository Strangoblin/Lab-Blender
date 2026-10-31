---
name: blender-background-cli
description: Blender background mode command reference for batch operations
type: reference
---

# Blender 后台命令

后台进程读取磁盘文件，不含交互实例未保存的改动。写入前按 [安全参考](../references/safety.md) 同步目标状态；MCP 断开不代表后台写入安全。

## 命令接口

以下从仓库根运行；裸 `blender` 命令需可在 PATH 中找到。共享 Python 脚本自动读取本地 `BLENDER_EXE`；直接 CLI 使用该变量时，PowerShell 写作 `& $env:BLENDER_EXE --background ...`。

```powershell
blender --background "Library.blend" --python "operation.py"
blender --background "Library.blend" --python-expr "import bpy; print(bpy.data.filepath)"
blender --background --python "operation.py"
python .agents/agents/blender-agent/scripts/read_scene.py --json "Library.blend"
```

`read_scene.py [--json] [blend_file]` 的 `--json` 模式在 stdout 输出完整 JSON，可直接解析；Blender 日志和错误走 stderr。裸 Blender CLI 的 stdout 混有日志，不应直接当 JSON 解析。

## 追加节点组

```powershell
python .agents/agents/blender-agent/scripts/pre_op_save.py "Library.blend"
python .agents/agents/blender-agent/scripts/append_node_group.py --source "source.blend" --group "GroupName" --target "Library.blend" --rename "GroupName v2"
```

前置同步结果必须明确目标与保存状态；再检查名称冲突、追加结果和磁盘读回。手动编写脚本时：

```python
import bpy
with bpy.data.libraries.load("source.blend", link=False) as (source, target):
    if "GroupName" not in source.node_groups:
        raise ValueError("Node group not found in source")
    target.node_groups = ["GroupName"]
ng = target.node_groups[0]
if ng is None:
    raise RuntimeError("Append failed")
bpy.ops.wm.save_mainfile()
```

## 创建材质与预览容器

先使用 [材质应用技能](../../../skills/blender-material-apply/SKILL.md) 创建新材质，验证 `Style Normal Binary` Vector → BSDF Normal → Surface。再按需建立 holder；空 Mesh 本身没有可渲染面：

```python
import bpy
mesh = bpy.data.meshes.new("ShaderPreview_Mesh")
obj = bpy.data.objects.new("ShaderPreview_Holder", mesh)
bpy.context.collection.objects.link(obj)
obj.data.materials.append(mat)  # mat 在本次脚本中创建和验证
bpy.ops.wm.save_mainfile()
```

查看视觉效果需复制现有球体或生成预览几何体。不要对已有用户材质调用 `nodes.clear()`。

## 执行与保存

- 使用显式数据块查找；`bpy.ops` 需检查所需上下文，不能假定后台进程存在用户 active object。
- 保存前验证操作成功；未调用保存的后台变更会在退出时丢失。
- 后台变更完成后报告实际保存位置；交互实例重新加载前再次检查未保存状态。
- 超时或通信异常先读回核实变更是否已生效，避免重复追加。
