"""Render the SDS restoration preview from the saved library."""
from pathlib import Path
import bpy

PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1"
BLEND = OUT / "SDS-Restoration-v1.blend"

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
scene = bpy.data.scenes["SDS_Restoration_Preview"]
scene.render.filepath = str(OUT / "previews" / "SDS-Restoration-v1.png")
scene.render.resolution_x = 1800
scene.render.resolution_y = 1100
scene.render.resolution_percentage = 100
bpy.ops.render.render(write_still=True, scene=scene.name)
print("__SDS_RENDERED__", scene.render.filepath, flush=True)