"""Render saved batch-2 references without saving Blender data.

Per-type front/rear previews and three pilot plan views use native metre-scale
geometry. The six-type overview is explicitly a display-scale comparison.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_building_pcg import create_camera, fit_camera, material


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="Data/261006-PCG/previews/references-batch2")
    parser.add_argument("--scene", help="One native scene or PCG_Batch2_Overview; default renders all")
    parser.add_argument("--resolution", type=int, default=1100)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Independently reopen a saved reference file")
    source = Path(bpy.data.filepath)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    out = (ROOT / args.output_dir).resolve()
    if not out.is_relative_to((ROOT / "Data/261006-PCG/previews").resolve()):
        raise RuntimeError("Preview outputs must remain inside the PCG previews folder")
    out.mkdir(parents=True, exist_ok=True)
    originals = {o.name: list(o.data.materials) for o in bpy.data.objects
                 if o.type == "MESH" and o.get("prototype_id")}
    gray = material("Batch2_Review_Gray", (.55, .55, .55), .9)
    scenes = [bpy.data.scenes[args.scene]] if args.scene else [bpy.data.scenes[n] for n in
              ("PCG_Batch2_Houses", "PCG_Batch2_Apartments", "PCG_Batch2_Towers", "PCG_Batch2_Overview")]
    shots = []
    for scene in scenes:
        bpy.context.window.scene = scene
        bpy.context.view_layer.update()
        stage = bpy.data.collections[scene["reference_stage_collection"]]
        records = json.loads(scene["reference_catalog_json"])
        objects = [o for o in scene.objects if o.name in originals]
        text_objects = [o for o in scene.objects if o.type == "FONT"]
        lights = [o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"]
        def render(name, camera, visible=None, center=None, plan=False, overview=False):
            scene.camera = camera
            scene.render.resolution_x = int(args.resolution * 1.42) if overview else args.resolution
            scene.render.resolution_y = args.resolution
            for obj in objects:
                obj.hide_render = visible is not None and obj.name not in visible
            for obj in text_objects:
                obj.hide_render = visible is not None
            # Front/rear views use equivalent camera-side lighting so feature
            # visibility is comparable; original scene lighting stays on disk.
            rotations = [o.rotation_euler.copy() for o in lights]
            if center is not None:
                height = max(20, camera.data.ortho_scale)
                ray = Vector(center) - camera.location + Vector((height * .20, 0, -height * .30))
                for light in lights:
                    light.rotation_euler = ray.to_track_quat("-Z", "Y").to_euler()
            for mode in ("material", "gray"):
                for objname, mats in originals.items():
                    obj = bpy.data.objects[objname]
                    for i, mat in enumerate(mats):
                        obj.data.materials[i] = gray if mode == "gray" else mat
                path = out / (name + "_" + mode + ".png")
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True)
                shots.append(dict(name=name, mode=mode, scene=scene.name, camera=camera.name,
                                  file=path.relative_to(ROOT).as_posix(), source_sha256=before,
                                  resolution=[scene.render.resolution_x, scene.render.resolution_y],
                                  scope="display-scale overview" if scene.name.endswith("Overview") else "native metre-scale",
                                  lighting="camera-side review" if center is not None else "saved scene lighting"))
            for obj, rotation in zip(lights, rotations):
                obj.rotation_euler = rotation
        render(scene.name, bpy.data.objects[scene["reference_overview_camera"]], overview=True)
        if scene.name == "PCG_Batch2_Overview":
            continue
        for record in records:
            pid = record["metadata"]["prototype_id"]
            model = [bpy.data.objects[n] for n in record["parts"]]
            visible = set(record["parts"])
            low, high = Vector(record["bounds_min"]), Vector(record["bounds_max"])
            center, height = (low + high) / 2, high.z - low.z
            scene.render.resolution_x = scene.render.resolution_y = args.resolution
            front = bpy.data.objects[record["camera"]]
            fit_camera(scene, front, model, margin=.075)
            render(pid + "_front", front, visible, center)
            offset = Vector((-max(18, height * .8), max(27, height * 1.35), max(17, height * .66)))
            rear = create_camera(pid + "_RearReview", center + offset, center, max(24, height * 1.25), stage)
            fit_camera(scene, rear, model, margin=.075)
            render(pid + "_rear", rear, visible, center)
            if record["pilot"]:
                plan = create_camera(pid + "_PlanReview", center + Vector((0, 0, max(90, height * 3))),
                                     center, max(high.x - low.x, high.y - low.y) * 1.25, stage)
                fit_camera(scene, plan, model, margin=.09)
                render(pid + "_plan", plan, visible, center, plan=True)
        for obj in objects:
            obj.hide_render = False
        for obj in text_objects:
            obj.hide_render = False
    if hashlib.sha256(source.read_bytes()).hexdigest() != before:
        raise RuntimeError("Source file changed during read-only rendering")
    suffix = args.scene or "all"
    (out / ("views_" + suffix + ".json")).write_text(
        json.dumps(dict(source=source.relative_to(ROOT).as_posix(), source_sha256=before,
                        views=shots, saved_blend=False), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__BATCH2_PREVIEWS__" + json.dumps(dict(views=len(shots), scene=suffix, sha256=before)))


if __name__ == "__main__":
    main()
