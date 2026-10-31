from pathlib import Path
import bpy
PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "261019-SD-Reference-Expansion"
bpy.ops.wm.open_mainfile(filepath=str(OUT / "SD-Reference-Expansion-v1.blend"))
scene = bpy.data.scenes["SD_Reference_Expansion_Preview"]
scene.render.filepath = str(OUT / "previews" / "SD-Reference-Expansion-v1.png")
scene.render.resolution_x = 2000
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
bpy.ops.render.render(write_still=True, scene=scene.name)
print("__SD_REFERENCE_EXPANSION_RENDERED__", scene.render.filepath)
