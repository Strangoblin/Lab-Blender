---
name: shader-library-sync
description: Sync shader node groups from external .blend into Library
trigger: manual
---

# 着色器库同步

把明确选择的节点组从只读源文件追加到目标库。先读取 [安全参考](../references/safety.md)；MCP 不可达不能代替未保存状态核查。

1. 发现源组与目标名称：

   ```powershell
   python .agents/agents/blender-agent/scripts/read_scene.py --json "source.blend"
   python .agents/agents/blender-agent/scripts/read_scene.py --json "Library.blend"
   ```

   从 JSON `node_groups` 判断组名/类型；遇同名组明确复用或新增版本，不用 `grep` 代替结构核验。

2. 同步目标交互实例未保存状态。核对所有目标实例；可调用 `python .agents/agents/blender-agent/scripts/pre_op_save.py "Library.blend"`，但必须检查响应的文件身份与保存结果。无法同步时改为独立输出文件或报告阻塞。
3. 追加所选节点组，显式指定目标与可选新名称：

   ```powershell
   python .agents/agents/blender-agent/scripts/append_node_group.py --source "source.blend" --group "GroupName" --target "Library.blend" --rename "GroupName v2"
   ```

4. `read_scene.py --json "Library.blend"` 读回磁盘结果，检查实际名称、类型和关键接口；保存或通信异常先只读核查，避免重复追加。完整接口验证见 [节点参考](../../../skills/blender-node-reference/SKILL.md)。
5. 更新 [场景结构](../memory/blend-file-structure.md)；属于 Style 家族时更新 [Style 记忆](../memory/style-shader-node-group.md)；需要记录取舍时更新 [设计决策](../memory/design-decisions.md)。

完成条件：目标组、接口和依赖已验证，实际结果已保存，相关记忆反映事实。说明保存位置和交互实例重新加载方式；重新加载前核查新的未保存改动。Git checkpoint 在需要且已授权时创建，不自动暂存或提交。
