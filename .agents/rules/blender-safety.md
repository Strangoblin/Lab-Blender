# Blender 安全规则

- 外部源文件只读；成熟节点组先克隆，导入优先 Append。
- 不对已有材质使用 `nodes.clear()`，只编辑明确目标，验证 socket 类型。
- 修改 `.blend` 前确认用户未保存状态和目标实例，获取恢复副本。`.blend1` 和 git 暂存不能代替已确认的独立副本。
- 同一个 `.blend` 只维护一条编辑时间线。后台写入前同步用户编辑，完成后协调重新加载，避免旧 GUI 状态覆盖新文件。
- MCP 代码显式导入 `bpy`，读取 `bpy.data.filepath` 和 `bpy.data.is_dirty`，确认目标比检查端口更重要。
- 写入超时不代表失败，先读回状态再决定是否重试。
- 磁盘保存结果用独立读取确认；视觉效果实际观察后才能声称通过。
- 不隐式删除用户资产、暂存、提交或重置工作区，只操作授权内容。

历史教训见 [safety.md](../agents/blender-agent/references/safety.md)。
