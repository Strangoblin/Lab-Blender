---
name: project-context
description: High-level identity and purpose of this Blender shader library project
type: context
tags: [blender, project-identity, root]
last_updated: 2026-10-06
source: initial-seed
---

# Project Context: Lab-B

## Location
仓库根目录，由根 `AGENTS.md` 与 `.agents/` 标识；脚本从自身位置解析。

## Git Remote
- **GitHub**: `https://github.com/Strangoblin/Lab-B` (remote `origin`, default branch `main`)
- Local branch is also `main` (renamed from `master` 2026-08-24), tracking `origin/main` — plain `git push` / `git pull` work
- History merged 2026-08-22: remote contributed `Data/` blend files (Toon/Ink experiments), `.mcp.json`, `.gitignore`; local contributed `.claude/` system + `Library.blend`
- **环境观察（2026-08-22）**：当时 GitHub 连接使用本机代理 `127.0.0.1:7890`。仅作历史记录，不自动修改 git 或其他机器网络配置。

## Primary Asset
`Library.blend` — a Blender shader library file.

## Notable Contents
- **Style Normal Binary** — Custom NPR/toon shader node group (ported from Zelda model's `NormalCompressor`)
- **StyleNormalBinary_Holder** — Empty mesh object holding `StyleNormalBinary_Mat`
- **Cube** — Default cube with basic `Material` (Principled BSDF)
- **Camera** + **Light** — Default scene elements

## Purpose
This project is a curated collection of reusable Blender shader node groups and associated materials, primarily focused on **stylized / NPR (non-photorealistic) rendering**.

## External References (historical local source)
- Source shader file: `D:\Blender\Training\26-1-23StylizedShader.blend` (Zelda model with StylizedShader family)
  - Contains node groups: `NormalCompressor`, `Style Diffuse`, `Style Normal`, `Style Specular`
  - These are being incrementally ported to Library.blend
  - Recorded on 2026-07-25; another machine must provide its actual source path via `--source`, rather than assuming this drive exists.

## Connection
Blender MCP addon (`lab_blender_org/mcp`) on port 9876.
仓库 `.mcp.json` 当前注册 `uvx --from git+https://github.com/otinori/blender-mcp-bridge blender-mcp-bridge`；直连脚本使用相同 TCP 协议。旧 VS Code 本机 bridge 安装仅为历史环境记录。

## Shared Agent Content
角色、技能、记忆和脚本唯一编辑位置为 `.agents/`；根入口 [AGENTS.md](../../../../AGENTS.md)，客户端配置见 [接入契约](../../../interfaces/agent-adapters.md)。
