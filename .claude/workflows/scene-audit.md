---
name: scene-audit
description: Comprehensive scene inventory and documentation refresh
trigger: periodic
---

# Scene Audit

## Purpose
Complete inventory of Library.blend: objects, materials, node groups, and their relationships.

## Pipeline

1. **Dump**: `python .claude/scripts/read_scene.py --json > /tmp/scene_audit.json`

2. **Catalog**: Review JSON output for:
   - New objects or materials since last audit
   - Orphaned materials (not assigned to any object)
   - Node groups not documented in memory

3. **Update**: Refresh `memory/blend-file-structure.md` with current inventory

4. **Prune**: Identify cleanup candidates:
   - Default unused objects (Cube with default Material)
   - Duplicate materials
   - Empty collections

## When to Run
- After importing new node groups
- After significant scene changes
- Weekly as housekeeping

## Output
Updated `memory/blend-file-structure.md` with current snapshot.
