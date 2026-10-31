---
name: global-route
description: 当前项目内部的 Blender 与 agent 维护任务路由
type: configuration
tags: [routing, blender, agents]
last_updated: 2026-10-06
source: agent-neutral migration
---

# 项目任务路由

本文件只描述 Lab-B 内的任务，不把其他 Blender 项目的会话重定向到本仓库。

- Blender 节点、材质、几何、bpy 或场景任务：读取 [blender-agent](../AGENT.md)。
- agent 结构、技能、规则、适配和记忆维护：读取 [maintainer-agent](../../maintainer-agent/AGENT.md)。
- 项目入口：[AGENTS.md](../../../../AGENTS.md) → [共享索引](../../../README.md)。

MCP 默认本地端口 9876，连接实例不一定打开 Library.blend；先读取实际 filepath。其他客户端直接读取共享文件，见 [接入契约](../../../interfaces/agent-adapters.md)。
