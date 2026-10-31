# 项目结构与兼容路径

根 `AGENTS.md` 是任意 agent 的入口，`CLAUDE.md` 是 Claude 根入口。共享内容归 `.agents/`，业务资产为 `Library.blend` 与 `Data/`。

```text
.agents/
  agents/blender-agent/
    AGENT.md
    memory/                   项目事实与 MEMORY.md
    references/               安全经验、错误模式
    cli/                      MCP 和后台命令
    platforms/                Blender 能力和实例
    scripts/                  唯一可编辑 Python 实现
    workflows/                场景审计和库同步
  agents/maintainer-agent/
    AGENT.md
    memory/                   体系决策与迁移记录
  rules/                      共享约束
  skills/<name>/SKILL.md       共享技能
  knowledge/                  领域路由索引
  interfaces/                 接入契约
  tests/                      离线验证
.claude/                      平台配置及旧路径薄壳
.codex/AGENTS.md               客户端入口说明
.mcp.json                     现有 MCP stdio 注册
```

| 兼容入口 | 权威目标 |
|---|---|
| `.claude/agents/<role>.md` | `.agents/agents/<role>/AGENT.md` |
| `.claude/MEMORY.md` | `.agents/agents/blender-agent/memory/MEMORY.md` |
| `.claude/memory/<file>.md` | `.agents/agents/blender-agent/memory/<file>.md` |
| `.claude/skills/<name>.md` 和 `<name>/SKILL.md` | `.agents/skills/<name>/SKILL.md` |
| `.claude/scripts/<file>.py` | `.agents/agents/blender-agent/scripts/<file>.py` |
| `.claude/cli/`、`platforms/`、`workflows/` | `.agents/agents/blender-agent/` 对应目录 |
| `.claude/learnings/` | `.agents/agents/blender-agent/references/` |
| `.claude/scripts/hooks/post-session.sh` | `.claude/hooks/post-session.sh` |

兼容文件保留原名，文档只链接，脚本只转发。`__pycache__/` 是本地缓存。迁移前快照在本机 `.git/agent-migration-backups/`，不进入版本控制；不创建系统链接或复制全局配置。
