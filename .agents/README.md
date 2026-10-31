# Lab-B 共享 Agent 核心

`.agents/` 是角色、规则、技能和项目知识的唯一权威源。平台层只保留入口、配置和明确标记的兼容壳，不复制共享正文。

| 内容 | 规范位置 |
|---|---|
| 角色职责和流程 | `agents/<role>/AGENT.md` |
| Blender 记忆、CLI、平台能力、参考、脚本和工作流 | `agents/blender-agent/` |
| 体系维护记忆 | `agents/maintainer-agent/memory/` |
| 跨角色项目规则 | `rules/` |
| 可复用技能 | `skills/<name>/SKILL.md` |
| 知识路由索引 | `knowledge/` |
| 目录和客户端接入契约 | `interfaces/` |
| 离线结构及脚本检查 | `tests/` |

从根 `AGENTS.md` 选择 [角色](agents/README.md)，按 [规则](rules/README.md)、[知识](knowledge/README.md) 或 [技能](skills/README.md) 索引逐步读取。项目事实见 [Blender 记忆索引](agents/blender-agent/memory/MEMORY.md)，体系决策见 [维护记忆](agents/maintainer-agent/memory/MEMORY.md)。

新增内容先检查所属目录和索引，优先补充已有文件。角色不指定模型、客户端工具名或全局路径。旧 `.claude/` 文档和 Python 路径是兼容壳，正文和实现只在本目录编辑。角色名沿用 `blender-agent` / `maintainer-agent`。

详见 [目录契约](interfaces/project-structure.md)、[接入契约](interfaces/agent-adapters.md) 和 [迁移记录](agents/maintainer-agent/memory/2026-10-06-agent-neutral-migration.md)。
