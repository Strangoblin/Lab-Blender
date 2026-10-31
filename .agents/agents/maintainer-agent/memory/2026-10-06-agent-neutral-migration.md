---
name: agent-neutral-migration
description: 参考 Unity Lab 将 Lab-B 迁移为共享核心与薄适配
type: log
tags: [architecture, migration, adapters]
last_updated: 2026-10-06
source: 用户要求参考 Unity Lab；本地文件审查与迁移
---

# 2026-10-06 — Agent 无关结构

参考 Unity Lab 的根入口、`.agents/` 单源和平台薄适配分层，保留原角色 `blender-agent` / `maintainer-agent`。没有导入 Unity 专用门禁、全局配置或客户端权限假设。

共享角色、规则、skills、记忆、CLI、平台说明、工作流与 Python 实现归 `.agents/`。原 `.claude/` 路径保留文档和脚本兼容壳；任意客户端读取根入口，不要求专属 skill 或委派工具。

迁移前完整 `.claude/`（含未跟踪文件）、`.mcp.json` 和 `.gitignore` 快照在本机 `.git/agent-migration-backups/before-20261006-141503.zip`。保留用户改动，不暂存或提交，不改 Blender 资产。

历史记录保留叙述，活动路径同步更新。执行脚本从项目结构解析默认资产，并使用环境变量覆盖配置；平台 hook 只汇报，不自动暂存。

验收限于结构、链接、JSON、Python 语法和离线脚本检查，不启动或连接 Blender。客户端自动发现和场景效果需在实际使用时验证。

实际验证：51 个必需入口、157 个本地链接、6 个共享技能及 6 个 Claude 技能适配格式、25 个 Python 文件语法、20 项离线回归均通过。新旧五个 CLI 的 `--help` 从其他工作目录运行通过，两层 hook 的 Bash 语法与转发通过。6 个 bpy 业务脚本与备份逐字节一致，历史设计记录保留原文。

旧脚本经 `mcp_send.py` 发送时自动读取共享正文，并显式建立 `__main__` 上下文；独立 fake bpy 检查通过。直接粘贴旧 Python 壳应改用规范脚本正文；依赖 `__file__` 的远端执行需显式指定 Blender 主机路径，相关依赖须在接收端存在。
