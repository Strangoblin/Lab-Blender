---
name: style-shader-node-group
description: Documentation of the Style Normal Binary shader node group and related NPR shader family
type: reference
tags: [blender, shader, node-group, npr, style-normal-binary, normalcompressor]
last_updated: 2026-10-06
source: initial-seed
---

# Style Shader Node Group Family

## Style Normal Binary (formerly `NormalCompressor`)

### Source
Ported from `D:\Blender\Training\26-1-23StylizedShader.blend` (Zelda model).

This is the local source path recorded on 2026-07-25; use the actual source path on another machine.

### Location
`Library.blend` → NodeTree data block → `Style Normal Binary`

### Interface
| Direction | Name | Type |
|-----------|------|------|
| INPUT | DirWS | Vector |
| INPUT | NormalWS | Vector |
| INPUT | Value | Float |
| OUTPUT | Vector | Vector |

### Internal Structure (7 nodes)
- Group Input / Group Output
- 4× Vector Math nodes
- 1× Math node

### Applied Material
- **Material**: `StyleNormalBinary_Mat`
- **Object**: `StyleNormalBinary_Holder` (empty mesh, serves as display container)

## Source File Node Groups (pending import)

Located in `D:\Blender\Training\26-1-23StylizedShader.blend`:

| Name | Nodes | Inputs | Outputs |
|------|-------|--------|---------|
| `Style Diffuse` | 21 | normalWS, BaseColor, HSV1, HSV2 | Diffuse |
| `Style Normal` | 21 | Weight, normalOS | style, normalOS |
| `Style Specular` | 15 | style, normalWS, Brightness | Specular, Brightness |

## Usage Pattern
1. Clone the node group before modifying (preserve the original)
2. Create a material with `use_nodes = True`
3. Add a `ShaderNodeGroup` pointing to the node group
4. Inspect output socket types: Style Normal Binary outputs Vector, so connect it to a suitable BSDF Normal input; connect that BSDF's Shader output to Material Output Surface
5. Assign to object via `obj.data.materials.append(mat)`
