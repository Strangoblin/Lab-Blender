"""Render the v2 library with the unchanged v1 preview scene."""
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library-v2"
BLEND = OUT / "SDS-Texture-Library-v2.blend"
PREVIEW = OUT / "previews" / "SDS-Texture-Library-v2.png"
PREVIEW.parent.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
scene = bpy.data.scenes["SDS_Texture_Template_v3_Preview"]
scene.render.filepath = str(PREVIEW)
scene.render.resolution_x = 1800
scene.render.resolution_y = 760
scene.render.resolution_percentage = 100
bpy.ops.render.render(write_still=True, scene=scene.name)
print("__SDS_LIBRARY_V2_RENDERED__", PREVIEW)
