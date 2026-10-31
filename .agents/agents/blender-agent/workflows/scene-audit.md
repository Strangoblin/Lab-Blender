---
name: scene-audit
description: Comprehensive scene inventory and documentation refresh
trigger: periodic
---

# 场景盘点

对指定 `.blend` 文件盘点 objects、materials、node groups 及关联，默认目标为项目 `Library.blend`。这是只读流程，不顺带清理用户场景。

1. 用共享脚本读取磁盘快照：

   ```powershell
   python .agents/agents/blender-agent/scripts/read_scene.py --json "Library.blend"
   ```

   `read_scene.py [--json] [blend_file]` 支持显式目标；stdout 为完整 JSON，stderr 为日志/错误。需要保存快照时指定本地任务输出路径。

2. 对照相关记忆检查新增物体/材质、无物体引用的材质、未登记节点组、重复材质和空 collection。默认 Cube 或未使用数据块只是候选，不自动删除。
3. 若用户正在编辑，区分磁盘与未保存快照；无需为只读盘点自动保存，可用已验证 MCP 查询当前实例并标注快照来源。
4. 根据核实结果更新 [场景结构记忆](../memory/blend-file-structure.md)，记录文件、快照来源及重要差异。发现清理需求时列出候选及引用关系，按后续请求处理。

可在导入节点组或显著场景改动后运行；周期性盘点仅为可选维护。输出为核实过的盘点和相应记忆更新，不强制每次观察暂停或 Git 提交。
