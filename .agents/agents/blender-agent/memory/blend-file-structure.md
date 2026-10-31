---
name: blend-file-structure
description: Known structure of collections, objects, materials, and data blocks in Library.blend
type: reference
tags: [blender, blend-file, structure, scene, inventory]
last_updated: 2026-10-06
source: scene-audit-20260725
---

# Library.blend File Structure

## File Info
- **Path**: `Library.blend（相对项目根）`
- **Blender Version**: 5.2.0 LTS
- **Saved at audit time**: Yes (clean); not a live-state guarantee

> Inventory snapshot from 2026-07-25; later geometry-node work is recorded in [Dense Voronoi Fill](dense-voronoi-fill.md). Read the actual scene before modifying.

## Objects
| Name | Type | Materials |
|------|------|-----------|
| Camera | CAMERA | — |
| Cube | MESH | Material |
| Light | LIGHT | — |
| StyleNormalBinary_Holder | MESH | StyleNormalBinary_Mat |

## Materials
| Name | Node-based | Node Groups |
|------|------------|-------------|
| Material | Yes | — (Principled BSDF only) |
| StyleNormalBinary_Mat | Yes | Style Normal Binary |

## Node Groups (Shader)
| Name | Type | Nodes |
|------|------|-------|
| Style Normal Binary | SHADER | 7 |

## Collections
- (default Scene Collection — contains all objects)

## Notes
- This inventory should be updated after significant changes
- Run a scene audit with `read_scene.py` to refresh this data
- The Zelda source file (`D:\Blender\Training\26-1-23StylizedShader.blend`) serves as the upstream for additional node groups
