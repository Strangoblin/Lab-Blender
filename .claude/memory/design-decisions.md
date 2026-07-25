---
name: design-decisions
description: Chronological log of architectural and design decisions made in this project
type: log
tags: [decisions, changelog, architecture]
last_updated: 2026-07-25
source: initial-seed
---

# Design Decisions Log

## 2026-07-25 — CLI Bridge for Blender MCP
- **Decision**: Use direct TCP socket (`localhost:9876`) null-byte-delimited protocol for Blender communication in scripts, rather than relying solely on the VS Code MCP extension
- **Rationale**: The direct protocol is simpler for scripts, doesn't require the VS Code extension to be active, and works in background/headless mode
- **Alternatives considered**: ahujasid/blender-mcp PyPI package (community), but it uses a different protocol incompatible with the official addon

## 2026-07-25 — Official Blender MCP Server
- **Decision**: Install the official `blender-mcp` from `projects.blender.org/lab/blender_mcp.git` into Blender 5.2's Python, replacing the community `uvx blender-mcp` in VS Code settings
- **Rationale**: Same repository as the addon (`lab_blender_org/mcp`), protocol is naturally compatible
- **Alternatives considered**: Community PyPI package — incompatible protocol, not maintained by Blender Foundation

## 2026-07-25 — Node Group Porting Strategy
- **Decision**: Port shader node groups from Zelda source file incrementally, starting with `NormalCompressor` → `Style Normal Binary`
- **Rationale**: Incremental porting allows validation and renaming to fit the library naming convention
- **Next**: Port remaining groups (`Style Diffuse`, `Style Normal`, `Style Specular`)

## 2026-07-25 — .claude Closed Loop Architecture
- **Decision**: Adopt Hermes Agent-inspired memory-agent-platform-skill-script-memory loop for Claude Code
- **Rationale**: Ensures knowledge compounds across sessions; prevents re-discovery of known facts
- **Implementation**: `.claude/CLAUDE.md` + `MEMORY.md` + `memory/*.md` + `agents/` + `skills/` + `scripts/` + `settings.json` hooks
