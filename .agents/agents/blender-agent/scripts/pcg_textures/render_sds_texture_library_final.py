"""Render the formal SDS texture library and the Georgian terrace case."""
from __future__ import annotations

import datetime
import hashlib
import json
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library"
BLEND = OUT / "SDS-Texture-Library.blend"
PREVIEWS = OUT / "previews"
REPORTS = OUT / "reports"


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def render_scene(scene_name, filename, width, height, camera_name=None):
    scene = bpy.data.scenes[scene_name]
    if camera_name is not None:
        scene.camera = bpy.data.objects[camera_name]
    scene.render.filepath = str(PREVIEWS / filename)
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    bpy.ops.render.render(write_still=True, scene=scene.name)
    path = PREVIEWS / filename
    return {
        "scene": scene_name,
        "path": str(path),
        "width": width,
        "height": height,
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
        "camera": scene.camera.name if scene.camera else None,
        "engine": scene.render.engine,
    }


def main():
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    renders = [
        render_scene("SDS_Texture_Template_v3_Preview", "SDS-Texture-Library.png", 1800, 760),
        render_scene("SDS_Building_Case", "SDS-Building-Case.png", 1600, 1000),
        render_scene("SDS_Building_Case", "SDS-Building-Case-Detail.png", 1600, 1000, "SDS_Case_Detail_Camera"),
    ]
    report = {
        "schema": "lab-b.sds-texture-library.renders.final.v1",
        "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "blend": {"path": str(BLEND), "sha256": sha256(BLEND)},
        "renders": renders,
    }
    (REPORTS / "renders.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__SDS_FINAL_RENDERS__", json.dumps(renders, ensure_ascii=False))


if __name__ == "__main__":
    main()
