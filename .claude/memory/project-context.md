---
name: project-context
description: High-level identity and purpose of this Blender shader library project
type: context
tags: [blender, project-identity, root]
last_updated: 2026-08-22
source: initial-seed
---

# Project Context: Lab-B

## Location
`c:\Programs\Blender\Blender Project\Lab-B`

## Git Remote
- **GitHub**: `https://github.com/Strangoblin/Lab-B` (remote `origin`, default branch `main`)
- Local branch is also `main` (renamed from `master` 2026-08-24), tracking `origin/main` — plain `git push` / `git pull` work
- History merged 2026-08-22: remote contributed `Data/` blend files (Toon/Ink experiments), `.mcp.json`, `.gitignore`; local contributed `.claude/` system + `Library.blend`
- **Proxy**: git requires explicit proxy config to reach GitHub: `git config http.proxy http://127.0.0.1:7890` (matches Windows system proxy; direct connection times out)

## Primary Asset
`Library.blend` — a Blender shader library file.

## Notable Contents
- **Style Normal Binary** — Custom NPR/toon shader node group (ported from Zelda model's `NormalCompressor`)
- **StyleNormalBinary_Holder** — Empty mesh object holding `StyleNormalBinary_Mat`
- **Cube** — Default cube with basic `Material` (Principled BSDF)
- **Camera** + **Light** — Default scene elements

## Purpose
This project is a curated collection of reusable Blender shader node groups and associated materials, primarily focused on **stylized / NPR (non-photorealistic) rendering**.

## External References
- Source shader file: `D:\Blender\Training\26-1-23StylizedShader.blend` (Zelda model with StylizedShader family)
  - Contains node groups: `NormalCompressor`, `Style Diffuse`, `Style Normal`, `Style Specular`
  - These are being incrementally ported to Library.blend

## Connection
Blender MCP addon (`lab_blender_org/mcp`) on port 9876.
VS Code MCP server via `blender-mcp.exe` (stdio bridge).
