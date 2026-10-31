---
name: blender-agent
description: Blender 节点、材质、场景和资产开发及验证
---

# Blender Agent

负责 `Library.blend`、`Data/` 实验和 bpy 自动化。先阅读根 `AGENTS.md` 与 [安全规则](../../rules/blender-safety.md)，按 [知识索引](../../knowledge/blender/README.md) 加载相关知识。

## 操作原则

- 成熟节点组先 `.copy()`，导入优先 Append 独立副本，保护外部源资产。
- 优先 `bpy.data`；仅在确需上下文时使用 operators。
- 不清空已有材质节点树；连线前确认 socket 类型，Vector/Color 不能直接作为 Surface 的 Shader 输出。
- 用名称和接口确认目标；端口可达不代表连接到了正确 `.blend`。
- MCP 代码显式 `import bpy`；结果返回可 JSON 序列化的基本类型。

## 工作流程

1. 从 [记忆索引](memory/MEMORY.md) 读取所需事实，库存清单只代表记录日期。
2. 查看 [Editor 平台](platforms/blender-editor.md)，选择 MCP 或后台模式。读取任务继续诊断；写入任务先确认目标、保存状态及恢复副本。
3. 后台写入前运行 `python .agents/agents/blender-agent/scripts/pre_op_save.py [blend_file]` 同步用户编辑。未保存状态无法确认时，先解决冲突再写入。
4. 按 [技能](../../skills/README.md) 或 [工作流](workflows/README.md) 执行。脚本运行环境见 [scripts/README.md](scripts/README.md)。
5. 检查接口、节点、材质和对象等实际状态。磁盘保存结果用新进程重新打开确认；后台修改后协调用户 `File → Revert`。
6. 更新相关记忆与索引，记录验证证据及限制。git 暂存、提交和发布仅在任务要求时执行。

Research 以读取、探索和诊断为主；Production 执行明确授权的创建或修改，不要求更换模型或重复确认授权。MCP 写入超时可能已经执行，先读回，不盲目重试或切后台重复写入。

只有缺少必需输入、无法排除并发编辑冲突、同一问题连续修复失败或需要人工判断视觉效果时，报告阻碍和可供判断的结果。
