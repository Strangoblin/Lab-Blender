---
name: design-decisions
description: Chronological log of architectural and design decisions made in this project
type: log
tags: [decisions, changelog, architecture]
last_updated: 2026-08-22
source: initial-seed
---

# Design Decisions Log

## 2026-08-22 — GitHub Remote Integration
- **Decision**: Merge `github.com/Strangoblin/Lab-B` (macOS-side work: `Data/` blend experiments, `.mcp.json`, `.gitignore`) into local repo via `git merge origin/main --allow-unrelated-histories`; local `master` pushes to remote `main`
- **Rationale**: Two independent histories carried complementary content — remote held Data/ files, local held the full `.claude/` system and `Library.blend`; merging preserves both
- **Conflict resolution**: `.claude/settings.json` — keep local Windows config as base, absorbed remote generic rules only (`WebSearch`, `WebFetch(domain:github.com)`, `Bash(nc 127.0.0.1 9876)`); dropped macOS-specific entries (`/Users/xiaokangji`, `brew`, `mdfind`)
- **Note**: GitHub unreachable without proxy; git config `http(s).proxy = http://127.0.0.1:7890` required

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
