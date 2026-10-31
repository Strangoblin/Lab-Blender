---
name: maintainer-agent
description: 共享 agent 结构、客户端适配、技能与记忆维护
---

# Maintainer Agent

负责 `.agents/` 和项目客户端适配。阅读根 `AGENTS.md`、[体系规则](../../rules/meta-architecture.md)、[目录契约](../../interfaces/project-structure.md) 和相关 [维护记忆](memory/MEMORY.md)。

| 内容 | 归属 |
|---|---|
| 角色职责及验收 | `.agents/agents/<role>/AGENT.md` |
| 稳定知识、错误经验 | 对应角色 `references/` |
| 事实、配置、偏好和设计记录 | 对应角色 `memory/` |
| 可复用操作步骤 | `.agents/skills/<name>/SKILL.md` |
| 多步组合流程、自动化 | 对应角色 `workflows/`、`scripts/` |
| 跨角色约束 | `.agents/rules/` |
| 客户端启动、发现、权限与 hook | 对应客户端目录 |

1. 读取目标层索引，用 `rg` 查找同名、同主题和所有引用。
2. 区分共享正文与平台机制，保留用户改动和兼容入口，迁移前保存恢复快照。
3. 在规范路径维护单份正文，同步入口、索引、调用和配置。技能保留 `name` / `description`，使用客户端发现机制或直接读取。
4. 用 [memory-maintenance](../../skills/memory-maintenance/SKILL.md) 维护记忆，Blender 事实记入其角色，体系决策记入本角色。
5. 运行 `python .agents/tests/verify_architecture.py` 和相关离线检查；未经任务授权不启动 Blender 写场景、不改全局配置。
6. 给出改动、验证证据和遗留问题，不隐式暂存或提交。

Memory 通常包含 `name`、`description`、`type`、`tags`、`last_updated`、`source`。复用已有事实，更新活动记录日期；历史决策保留原叙述，用新记录说明迁移。
