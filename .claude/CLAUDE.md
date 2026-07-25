# Lab-B — Blender Shader Library Project

You are working on **Lab-B**, a Blender shader library project at `c:\Programs\BlenderProjects\Lab-B`. The primary asset is `Library.blend`, a curated collection of reusable shader node groups and materials, primarily focused on **stylized / NPR (non-photorealistic) rendering**.

---

## Closed Learning Loop Mandate

This project implements a **memory → agent → platform → skill → script → memory** closed learning loop, inspired by the Hermes Agent architecture. Every session should leave the project smarter than it found it.

### Startup Protocol

At the start of **every session**, read `MEMORY.md` to discover what's known about the project. Load relevant memory files from `.claude/memory/` based on the task at hand. This ensures accumulated knowledge compounds across sessions.

### Shutdown Protocol

At the end of significant work:
1. Update relevant memory files with new discoveries
2. Log design decisions in `memory/design-decisions.md`
3. Use `Skill(memory-maintenance)` to audit the memory index

---

## Blender MCP Platform

### Connection Details
| Item | Value |
|------|-------|
| Addon | `lab_blender_org/mcp` (Blender Foundation official) |
| Port | `localhost:9876` |
| Protocol | Null-byte-delimited JSON over TCP |
| Request format | `{"type": "execute", "code": "...", "strict_json": true}\0` |
| VS Code Bridge | `blender-mcp.exe` (installed in Blender 5.2 Python Scripts) |

### How to Interact
- **Direct TCP** (preferred for scripts): Send `{"type": "execute", "code": "<python>", "strict_json": true}\0` to `localhost:9876`
- **Background mode**: `blender --background Library.blend --python-expr "..."` for ops that need full Blender context
- **VS Code MCP**: Available when Blender is running with the addon active

### Available via MCP

The MCP addon accepts arbitrary Python code via `{"type": "execute", "code": "..."}`. Code runs in Blender's Python environment with full access to `bpy`. Use `result = {"key": value}` to return data.

---

## Blender Python Coding Standards

```python
# DO: Use bpy.data for traversal (fast, declarative)
for mat in bpy.data.materials:
    print(mat.name)

# DO: Return structured dicts via MCP
result = {"status": "ok", "objects": [o.name for o in bpy.data.objects]}

# DO: Clone before modifying established node groups
clone = bpy.data.node_groups["Style Normal Binary"].copy()

# AVOID: Operators when bpy.data suffices
# bpy.ops.object.select_all(action='SELECT')  # slow, stateful

# PREFER: Direct data manipulation
obj = bpy.data.objects["Cube"]
obj.location = (1.0, 0.0, 0.0)
```

---

## Memory & Skill Philosophy

### Memory Files (`.claude/memory/`)
- Store **declarative facts** — what exists, what was decided, how things work
- Each file has YAML frontmatter: `name`, `description`, `type`, `tags`, `last_updated`, `source`
- Update `last_updated` when modifying; add new files to `MEMORY.md` index

### Skills (`.claude/skills/`)
- Store **procedural knowledge** — reusable workflows and recipes
- Invoke via `Skill(skill-name)` or `/skill-name`
- Skills should be self-contained: state their purpose, prerequisites, and procedure

### When to Write Memory
- New node group or material discovered in a .blend file
- MCP connection details change
- Design decision made (log it)
- User preference expressed
- Troubleshooting solution found

---

## Project Agents

Custom agent types are defined in `.claude/agents/`. Spawn them via `SendMessage` for specialized work:

| Agent | For |
|-------|-----|
| `blender-shader-agent` | Node group creation, modification, analysis |
| `blender-scene-agent` | Scene inspection, object/material inventory |
| `memory-review-agent` | Background review of conversations for memory capture |

---

## Key Reference Files

- `D:\Blender\Training\26-1-23StylizedShader.blend` — Source of stylized shader node groups (Zelda model)
- `Library.blend` — The shader library being built
- Blender MCP addon source: `%APPDATA%/Blender Foundation/Blender/5.2/extensions/lab_blender_org/mcp/`

---

## Model Notes

This project uses DeepSeek as the LLM backend. Be mindful of:
- Tool use patterns may differ from Claude-native behavior
- Context window management: prefer targeted memory loading over loading everything
- Use agents (`SendMessage`) to keep main context lean for complex multi-step work
