from pathlib import Path
import bpy
PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v1"
bpy.ops.wm.open_mainfile(filepath=str(OUT / "SDS-Procedural-v1.blend"))
scene = bpy.data.scenes["SDS_Procedural_Preview"]
scene.render.filepath = str(OUT / "previews" / "SDS-Procedural-v1.png")
scene.render.resolution_x = 1800
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100
bpy.ops.render.render(write_still=True, scene=scene.name)
print("__SDS_PROC_RENDERED__", scene.render.filepath)