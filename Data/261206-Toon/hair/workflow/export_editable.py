"""Create a standalone A/B curves edition from the local study. Never save the source."""
import sys
from pathlib import Path
import bpy

data, ctx = bpy.data, bpy.context
assert bpy.app.background and not data.is_dirty
assert '--' in sys.argv and ctx.scene.get('刘海版本') == '参考重建 1'
dest = Path(sys.argv[-1]).resolve()
assert dest.suffix == '.blend' and not dest.exists()
assert not ctx.scene.get('curves_only')
for ob in list(data.objects):
    if (ob.type == 'MESH' and not ob.name.startswith('截面 | ')) or ' · REF | ' in ob.name or 'REFERENCE' in ob.name:
        data.objects.remove(ob, do_unlink=True)
for group in list(data.collections):
    if ' · REF | ' in group.name:
        data.collections.remove(group)
data.orphans_purge(do_recursive=True)
scene = ctx.scene
scene['curves_only'] = True
scene.name = 'ToonHair · Editable A B'
scene.camera.name = '正面 | A B'
scene.camera.location.x = .276
scene.camera.data.ortho_scale = 1.46
scene.render.resolution_x = 1200
scene.render.resolution_y = 1440
scene.render.resolution_percentage = 100
scene.render.filepath = '//ToonHair-Editable.png'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '8'
for screen in data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            space = area.spaces.active
            space.region_3d.view_location = (.276, 0., -.094)
            space.region_3d.view_distance = 1.5
for ob in data.objects:
    if ob.type == 'FONT' and 'P0' in ob.data.body:
        ob.data.body = ob.data.body.replace('P0', 'LAYERED')
        ob.name = ob.data.body
text = data.texts['README · ToonHair']
body = text.as_string()
text.from_string("""ToonHair  /  EDITABLE CURVES    ·    Blender 5.2
上排 Pelica，下排 Chen。左列 A 基础扫掠，右列 B 独立束与合纵束。
此版只展示曲线发区。未包含原始头发、后脑发域、鬓底、耳羽和头模。留空处可配合自己的模型制作。
""" + body[body.index('选中 Chen'):body.index('原网格和脸模')] +
    body[body.index('分层避让 ·'):body.index('参考重建 1 ·')] +
    body[body.index('Chen 前刘海的合纵组'):body.index('「束号」')] +
    '操作与复查见 hair/workflow/README.md。\n')
ctx.view_layer.update()
assert len(data.meshes) == 6 and all(m.name.startswith('截面 | ') and len(m.vertices)<=10 for m in data.meshes)
assert len(data.hair_curves) == 8 and not data.libraries and not data.images
assert not bpy.utils.blend_paths()
assert bpy.ops.wm.save_as_mainfile(filepath=str(dest), compress=True, copy=True) == {'FINISHED'}
