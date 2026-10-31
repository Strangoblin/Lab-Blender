"""Render overview and three detail views without saving or changing the blend.

blender --background --factory-startup Data/261006-PCG/261006-PCG.blend
  --python-exit-code 1 --python this_script -- --output-dir Data/261006-PCG/previews/base
"""

import argparse
import json
from pathlib import Path
import sys

import bpy


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="Data/261006-PCG/previews/base")
    config = parser.parse_args(args)
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Run in a fresh background process with the test .blend open.")
    root = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
    destination = Path(config.output_dir)
    destination = destination.resolve() if destination.is_absolute() else (root / destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    objects = [bpy.data.objects[name] for name in ("PCG_Skyscraper", "PCG_Urban", "PCG_Cabin")]
    jobs = [
        ("overview", "PCG_Camera_Overview", None, (1400, 1100)),
        ("skyscraper", "PCG_Camera_Skyscraper", "PCG_Skyscraper", (1000, 1100)),
        ("urban", "PCG_Camera_Urban", "PCG_Urban", (1000, 1100)),
        ("cabin", "PCG_Camera_Cabin", "PCG_Cabin", (1000, 1100)),
    ]
    rendered = []
    for label, camera, only, resolution in jobs:
        for obj in objects:
            obj.hide_render = only is not None and obj.name != only
        scene.camera = bpy.data.objects[camera]
        scene.render.resolution_x, scene.render.resolution_y = resolution
        path = destination / (label + ".png")
        scene.render.filepath = str(path)
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        rendered.append(str(path))
        print("__PCG_RENDER__" + json.dumps({"view": label, "file": str(path)}), flush=True)
    print("__PCG_PREVIEWS__" + json.dumps(rendered))


if __name__ == "__main__":
    main()
