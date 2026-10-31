---
name: user-preferences
description: User's Blender workflow preferences, customizations, and environment setup
type: preferences
tags: [blender, preferences, workflow, customization]
last_updated: 2026-10-06
source: initial-seed
---

# User Preferences

The installation and startup paths below describe the user's environment recorded on 2026-07-25. They are observations, not required installation paths; configure the current machine through the shared scripts' environment overrides.

## Auto-Reload on External Change
- **Startup script**: `auto_reload_on_external_change.py`
- **Location**: `%APPDATA%/Blender Foundation/Blender/5.2/scripts/startup/`
- **Behavior**: Auto-reverts clean .blend files when changes are detected on disk; shows conflict panel for dirty files

## Blender MCP Addon
- **Auto-start**: Enabled (MCP server starts when Blender launches interactively)
- **Port**: Default `9876`

## Multiple Blender Instances
- User frequently works with multiple Blender instances open simultaneously
- Each may have different .blend files
- Only one instance can use port 9876 for MCP at a time
- Background mode can be used to interact with files open in other instances

## Shader Workflow
- Source files provide shader node groups (e.g., Zelda model)
- Node groups are appended into Library.blend via Blender background mode
- Naming convention: "Style <Type>" for NPR/stylized shaders
- Empty holder objects carry materials for display/preview

## Known Blender Instances
- Blender 5.2.0 LTS: `C:\Program Files\Blender Foundation\Blender 5.2\`
  - Used for Library.blend and Zelda model file
