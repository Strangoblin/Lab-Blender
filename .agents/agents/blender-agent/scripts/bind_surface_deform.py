"""Add a Surface Deform modifier to every selected clothing mesh, bound to the
active object (the body). Body drives clothes: works with low-poly body ->
high-poly clothes (unlike Mesh Deform, which requires cage >= target res).

Usage: select all clothing meshes, then Shift-select the body LAST (active),
run this script (Text Editor or MCP execute).
Bind at rest pose; do not edit the body's rest geometry afterwards.
"""

import bpy

body = bpy.context.object
if body is None or body.type != 'MESH':
    raise RuntimeError("活动物体必须是网格（身体），请先选衣服再 Shift 加选身体")

bound, skipped = [], []

for obj in list(bpy.context.selected_objects):
    if obj is body:
        continue
    if obj.type != 'MESH':
        skipped.append({"name": obj.name, "reason": "not a mesh"})
        continue
    try:
        # 幂等：先删除该物体上已有的表面形变修改器，再重新走流程
        for m in list(obj.modifiers):
            if m.type == 'SURFACE_DEFORM':
                obj.modifiers.remove(m)
        sd = obj.modifiers.new("Surface Deform", 'SURFACE_DEFORM')
        sd.target = body
        bpy.context.view_layer.objects.active = obj
        # 置顶：移到修改器堆栈顶部（index 0 = 最先应用，
        # 后续修改器如布料/细分都在表面形变之后执行）
        bpy.ops.object.modifier_move_to_index(modifier=sd.name, index=0)
        # 绑定：进入再退出编辑模式 → 触发自动绑定（绑定当前活动修改器）
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.object.mode_set(mode='OBJECT')
        if sd.is_bound:
            bound.append(obj.name)
        else:
            skipped.append({"name": obj.name, "reason": "bind failed"})
    except Exception as e:
        skipped.append({"name": obj.name, "reason": str(e)})
    finally:
        bpy.context.view_layer.objects.active = body  # 恢复身体为活动物体

result = {
    "status": "ok",
    "bound": bound,
    "bound_count": len(bound),
    "skipped": skipped,
}
