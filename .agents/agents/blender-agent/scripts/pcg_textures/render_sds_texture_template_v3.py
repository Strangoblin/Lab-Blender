from pathlib import Path
import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Template-v3"
bpy.ops.wm.open_mainfile(filepath=str(OUT / "SDS-Texture-Template-v3.blend"))
scene = bpy.data.scenes["SDS_Texture_Template_v3_Preview"]
scene.render.filepath = str(OUT / "previews" / "SDS-Texture-Template-v3.png")
scene.render.resolution_x = 1800
scene.render.resolution_y = 760
scene.render.resolution_percentage = 100
bpy.ops.render.render(write_still=True, scene=scene.name)
print("__SDS_T3_RENDERED__", scene.render.filepath)
