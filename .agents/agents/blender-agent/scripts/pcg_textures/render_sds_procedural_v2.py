from pathlib import Path
import bpy
PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v2"
bpy.ops.wm.open_mainfile(filepath=str(OUT / "SDS-Procedural-v2.blend"))
scene = bpy.data.scenes["SDS_Procedural_Preview"]
scene.render.filepath = str(OUT / "previews" / "SDS-Procedural-v2.png")
scene.render.resolution_x = 2000
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
bpy.ops.render.render(write_still=True, scene=scene.name)
print("__SDS_PROC_V2_RENDERED__", scene.render.filepath)
