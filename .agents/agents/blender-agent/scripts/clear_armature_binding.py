"""Remove armature binding from selected objects: delete all Armature modifiers
and clear all vertex groups (weights live on the mesh data, not the parent link).

Usage: paste into Blender Text Editor, or send via MCP execute.
Outputs a `result` dict with removed counts.
"""

import bpy

removed_mods = 0
removed_groups = 0

for obj in list(bpy.context.selected_objects):
    if obj.type not in {'MESH', 'CURVE', 'SURFACE', 'LATTICE'}:
        continue

    # 1. 删除所有 Armature 修改器
    for mod in list(obj.modifiers):
        if mod.type == 'ARMATURE':
            obj.modifiers.remove(mod)
            removed_mods += 1

    # 2. 清空所有顶点组（连同其中的权重数据）
    removed_groups += len(obj.vertex_groups)
    obj.vertex_groups.clear()

result = {
    "status": "ok",
    "removed_armature_modifiers": removed_mods,
    "removed_vertex_groups": removed_groups,
}
