---
name: project-context
description: High-level identity and purpose of this Blender shader library project
type: context
tags: [blender, project-identity, root]
last_updated: 2026-07-25
source: initial-seed
---

# Project Context: Lab-B

## Location
`c:\Programs\BlenderProjects\Lab-B`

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
