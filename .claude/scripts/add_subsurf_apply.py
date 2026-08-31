"""Add a level-1 Subdivision Surface modifier to all selected mesh objects,
move it to the top of the modifier stack (index 0 = applied first), then apply it.

Usage: paste into Blender Text Editor, or send via MCP execute.
Outputs a `result` dict with applied/skipped lists.
"""

import bpy


def process_object(obj):
    """Add subdiv, move to stack top, apply. Raises on failure."""
    # 1. Add level-1 subdivision surface (actual unique name tracked via mod.name)
    mod = obj.modifiers.new("Subdivision Surface", 'SUBSURF')
    mod.levels = 1
    mod.render_levels = 1

    # 2. Move to top of the modifier stack (index 0)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)

    # 3. Apply — operator refuses multi-user data, so detach first
    if obj.data.users > 1:
        obj.data = obj.data.copy()
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


applied, skipped = [], []

# Operators need OBJECT mode; safe no-op when nothing is active
if bpy.context.object is not None:
    try:
        bpy.ops.object.mode_set(mode='OBJECT')
    except RuntimeError:
        pass

for obj in list(bpy.context.selected_objects):
    if obj.type != 'MESH':
        skipped.append({"name": obj.name, "reason": "not a mesh"})
        continue
    try:
        process_object(obj)
        applied.append(obj.name)
    except Exception as e:
        skipped.append({"name": obj.name, "reason": str(e)})

result = {
    "status": "ok",
    "applied_count": len(applied),
    "applied": applied,
    "skipped": skipped,
}
