# Lab-B — Claude 项目入口

本目录是客户端适配层，共享正文唯一编辑位置为 `.agents/`。

读取根 [AGENTS.md](../AGENTS.md) → [.agents/README.md](../.agents/README.md)，按任务加载共享角色、规则、技能和知识。

- `agents/*.md` 与 `skills/<name>/SKILL.md` 提供角色/技能发现，正文指向 `.agents/`。
- 旧 memory、CLI、平台、工作流、learnings 文档是兼容入口；`scripts/*.py` 转发规范实现。
- `settings.json` 只保存 Claude 权限，本机路径和个人设置使用客户端本地覆盖。
- 根 `.mcp.json` 注册 bridge，接入说明见 [agent-adapters.md](../.agents/interfaces/agent-adapters.md)。

没有原生 skill 或子 agent 功能时直接读取共享文件。结束时维护对应角色记忆，不隐式暂存或提交。
