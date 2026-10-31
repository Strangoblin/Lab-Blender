---
name: blender-shader-io
description: Import/export shader node groups between .blend files
---

# 节点组文件读写

在 `.blend` 文件间追加或导出着色器节点组。先读取 [安全参考](../../agents/blender-agent/references/safety.md)，明确 source、target、group 与可选 rename；源文件保持只读，目标写入前同步用户未保存状态。

## 追加

优先使用共享脚本，路径含空格时加引号：

```powershell
python .agents/agents/blender-agent/scripts/read_scene.py --json "source.blend"
python .agents/agents/blender-agent/scripts/pre_op_save.py "Library.blend"
python .agents/agents/blender-agent/scripts/append_node_group.py --source "source.blend" --group "GroupName" --target "Library.blend" --rename "GroupName v2"
```

查看前置同步结果；无法核对交互实例或保存状态时先解决，不仅凭返回码就推定安全。若不用 rename，先检查目标同名数据块并明确复用或新增策略，避免 `.001` 名称被误认为目标。

## 导出

在打开源文件的 Blender Python 中执行；通过 [后台 CLI](../../agents/blender-agent/cli/blender-background.md) 指定源文件或通过已验证实例执行：

```python
import bpy
ng = bpy.data.node_groups["GroupName"]
if ng.type != "SHADER":
    raise ValueError("Expected ShaderNodeTree")
bpy.data.libraries.write("export.blend", {ng})
```

输出目标使用未占用路径，覆盖现有文件须在请求范围内。`libraries.write` 会携带所需依赖，不要求另建空场景。

## 验证

用 `read_scene.py --json "target.blend"` 读取磁盘结果，确认实际节点组名、类型；复杂导入再核验 `interface.items_tree`、节点链接与依赖。stdout JSON 可由 `json.loads` 解析；失败时返回 `error` 字段及非零退出码，Blender 启动日志不会混入 JSON。

后台变更完成后说明实际保存位置；同文件的交互实例需在确认没有新的未保存改动后重新载入。按 [库同步工作流](../../agents/blender-agent/workflows/shader-library-sync.md) 更新相关记忆。
