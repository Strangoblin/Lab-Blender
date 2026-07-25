---
name: shader-library-sync
description: Sync shader node groups from external .blend into Library
trigger: manual
---

# Shader Library Sync

## Purpose
Import shader node groups from an external source .blend file into Library.blend.

## Pipeline

1. **Discover** — Read source file's node groups:
   ```bash
   python .claude/scripts/read_scene.py --json <source.blend>
   ```

2. **Append** — Import selected node group:
   ```bash
   python .claude/scripts/append_node_group.py --source <source> --group <name> [--rename <new>]
   ```

3. **Verify** — Confirm group exists in Library.blend:
   ```bash
   python .claude/scripts/read_scene.py | grep "<group_name>"
   ```

4. **Document** — Update memory:
   - `memory/blend-file-structure.md` — add new node group entry
   - `memory/style-shader-node-group.md` — if related to Style family
   - `memory/design-decisions.md` — log the import decision

## Post-Conditions
- New node group exists in Library.blend
- Memory files updated
- Git commit checkpoint created
