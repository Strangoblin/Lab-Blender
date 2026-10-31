---
name: safety
description: Safety red lines and historical lessons learned
type: reference
tags: [safety, lessons, guardrails]
last_updated: 2026-10-06
source: initial-seed; agent-neutral migration
---

# Blender 数据安全与历史经验

## 操作边界

- 保护用户节点组和材质：默认 `.copy()` 后修改版本，不删除、覆盖或重命名无关用户数据；清理仅限已确定的临时产物。
- `nodes.clear()` 只用于本次新建材质；已有材质按名称增删指定节点。
- Zelda 源文件 `26-1-23StylizedShader.blend` 保持只读，只追加/导入所需内容。
- 重大变更前保留可恢复版本；`.blend1` 是补充防线，不强制 `git add` / `git commit`，不把 Git 提交权限推定为场景修改权限。
- 查询连接时核对 [MCP 协议](../cli/blender-mcp.md) 的目标完整文件路径与 `is_dirty`；端口监听不能单独证明身份。
- 连线前读取 [节点参考](../../../skills/blender-node-reference/SKILL.md)：Shader → Surface；`Style Normal Binary` Vector → BSDF Normal → Surface。

## 后台与交互实例同步

后台读取磁盘，不包含用户未保存修改；后台写入同一个文件后，交互实例也不会自动更新。修改前：

1. 明确目标路径，核对可能打开它的交互实例，避免用户与 agent 并发编辑同一个 `.blend`。
2. 若有未保存改动，按既有请求范围保存用户版本或隔离到独立输出；不能悄悄丢弃改动。
3. 可使用 `python .agents/agents/blender-agent/scripts/pre_op_save.py "Library.blend"` 协助核查，但连接失败或结果不明不能当作放行依据。
4. 在同步后的磁盘版本上操作并读回验证。完成后报告保存位置；需要 `File → Revert` 时，先确认交互实例没有新的未保存改动。

通信超时或响应解析失败时，变更可能已执行；先只读检查状态，无法确认时停止该写入，不盲目重发或改用后台重复执行。只读观察不要求每次暂停等待确认。

## 历史经验（2026-07-25）

| 事件 | 可复用经验 |
|---|---|
| 社区 `uvx blender-mcp` 与官方 addon 混用 | addon/server 来源与协议必须匹配；本项目官方协议使用 `type: execute` 与 NUL 分隔 |
| CompositorNodeTree 无 `inputs` 属性 | 先检查树类型；Blender 4+ / 5.x shader 接口用 `interface.items_tree`，不依赖旧 `ng.inputs` |
| 后台修改后交互实例未更新 | 磁盘与内存快照不同；说明结果位置，保护新改动后再重载 |
| 并发编辑触发 mtime 冲突 | `.blend` 无法自动合并；先同步用户版本再修改，时间线保持顺序 |
| 已有材质调用 `nodes.clear()` 丢失用户节点 | 新材质模板不得直接套到用户材质；复制或增删指定节点 |
| Vector 连 Surface 失败或无效果 | 检查 socket 类型与语义，Vector 法线经 BSDF 接 Surface |

历史自动 reload / `pre_op_save.py` 只能辅助同步，不能替代多实例与未保存状态核查。具体诊断见 [错误参考](error-patterns.md)。
