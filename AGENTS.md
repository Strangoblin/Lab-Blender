# Lab-B — 项目 Agent 入口

Blender 着色器与几何节点实验库，主要资产为 `Library.blend` 和 `Data/`。共享 agent 内容的唯一编辑位置是 `.agents/`。本入口适用于能读取文件的任意 agent，不要求特定模型、客户端或工具名称。

## 读取顺序

1. 阅读 [.agents/README.md](.agents/README.md)，了解共享结构。
2. 按任务读取角色：Blender、bpy、材质、节点和场景操作用 [blender-agent](.agents/agents/blender-agent/AGENT.md)；agent 结构、技能、规则和记忆维护用 [maintainer-agent](.agents/agents/maintainer-agent/AGENT.md)。
3. 阅读相关 [rules](.agents/rules/README.md) 与 [knowledge](.agents/knowledge/README.md) 索引，按需加载具体文件。
4. 建筑、植被与纹理 PCG 从[部件归档](Data/261006-PCG/README.md)进入。先制作并验收独立部件，再用已验收部件组装；旧生成器资料用于历史追溯。

没有原生 skill 或子 agent 功能时，直接读取对应 `SKILL.md` 或 `AGENT.md` 并执行。支持委派时使用当前客户端的机制。

## 工作边界

- 保护用户现有改动；不隐式暂存、提交、回滚或清理工作区。
- 修改 `.blend` 前确认目标文件与实例、保存用户当前状态并保留恢复副本，遵守 [Blender 安全规则](.agents/rules/blender-safety.md)。
- 读取图片/贴图/截图时逐张处理，单轮不叠加多张大图；视觉判断先用 8-bit sRGB、长边 1024–1536 的预览，详见 [视觉输入规则](.agents/rules/visual-input.md)。
- 请求只涉及 agent 内容时，不修改 `Library.blend`、`Data/` 或外部源资产。
- 仓库路径相对仓库根，使用 `/`；安装位置通过本地配置或环境变量提供，见 [接入契约](.agents/interfaces/agent-adapters.md)。
- 完成授权范围内的工作并验证。只有缺少必需信息、需要人工观察或存在未授权的破坏操作时才交回用户。

Claude 入口见 [.claude/CLAUDE.md](.claude/CLAUDE.md)，Codex 说明见 [.codex/AGENTS.md](.codex/AGENTS.md)。其他客户端从本文件接入。
