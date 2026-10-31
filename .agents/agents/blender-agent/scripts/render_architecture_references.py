"""Read-only material/gray exterior previews of saved original reference studies."""
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_building_pcg import create_camera, fit_camera, material


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", default="Data/261006-PCG/previews/references")
    p.add_argument("--only", help="Comma-separated prototype IDs, or overview")
    p.add_argument("--scene", default="PCG_Reference_Studies")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Reopen the saved file in an independent background process")
    scene = bpy.data.scenes[a.scene]
    bpy.context.window.scene = scene
    records = json.loads(scene.get("reference_catalog_json", "[]"))
    out = (ROOT / a.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    gray = material("Reference_Preview_Gray", (.48, .48, .48), .88)
    building_objs = [o for o in scene.objects if o.type == "MESH" and "prototype_id" in o]
    original_slots = {o.name: list(o.data.materials) for o in building_objs}
    selected = set(a.only.split(",")) if a.only else None
    shots = []
    def render(label, camera, visible, resolution, review_center=None):
        scene.camera = camera
        scene.render.resolution_x, scene.render.resolution_y = resolution
        lights = [(o, o.rotation_euler.copy()) for o in scene.objects
                  if o.type == "LIGHT" and o.data.type == "SUN"]
        if review_center is not None:
            height = max(30, camera.data.ortho_scale)
            direction = Vector(review_center) - camera.location + Vector((height*.25, 0, -height*.45))
            for light, _ in lights:
                light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        for obj in building_objs:
            obj.hide_render = visible is not None and obj.name not in visible
        for mode in ("material", "gray"):
            # Replacing slots in memory works for both Eevee and Cycles.
            for obj in building_objs:
                for i in range(len(obj.data.materials)):
                    obj.data.materials[i] = gray if mode == "gray" else original_slots[obj.name][i]
            scene.render.filepath = str(out / (label + "_" + mode + ".png"))
            bpy.ops.render.render(write_still=True)
            shots.append({"name": label, "mode": mode, "camera": camera.name,
                          "resolution": resolution, "file": scene.render.filepath,
                          "lighting": "camera-side rear review" if review_center is not None else "scene lighting"})
        for light, rotation in lights:
            light.rotation_euler = rotation
    if a.scene == "PCG_Tower_Comparison":
        source_objs = [o for o in bpy.data.objects if o.type == "MESH" and o.get("prototype_id")
                       in ("BR_CENTRE_POINT_TOWER", "EA_SHANGHAI_WFC_TOWER")]
        building_objs = source_objs
        original_slots = {o.name: list(o.data.materials) for o in building_objs}
        render("towers_comparison", scene.camera, None, (1500, 1250))
    elif selected is None or "overview" in selected:
        camera_name = scene.get("reference_overview_camera", "Reference_Overview")
        label = "towers_native_overview" if a.scene == "PCG_Tower_Reference_Studies" else "overview"
        render(label, bpy.data.objects[camera_name], None, (1500, 1250))
    stage = bpy.data.collections[scene.get("reference_stage_collection", "Reference_Preview_Stage")]
    for r in records:
        prototype_id = r["metadata"]["prototype_id"]
        if selected is not None and prototype_id not in selected:
            continue
        objs = [bpy.data.objects[n] for n in r["parts"]]
        visible = set(r["parts"])
        scene.render.resolution_x = scene.render.resolution_y = 1100
        front = bpy.data.objects[r["camera"]]
        fit_camera(scene, front, objs, margin=.075)
        render(prototype_id, front, visible, (1100, 1100))
        pts = [o.matrix_world @ Vector(v) for o in objs for v in o.bound_box]
        center = Vector(tuple((min(v[i] for v in pts) + max(v[i] for v in pts)) / 2 for i in range(3)))
        height = max(p.z for p in pts) - min(p.z for p in pts)
        offset = Vector((-height*.62, height*1.2, height*.33)) if height > 30 else Vector((-15, 25, 13))
        rear = create_camera(prototype_id + "_RearReview", center + offset, center, max(22, height*1.15), stage)
        rear.data.clip_end = max(1000, height*10)
        fit_camera(scene, rear, objs, margin=.075)
        render(prototype_id + "_rear", rear, visible, (1100, 1100), center if height > 30 else None)
    suffix = "_" + a.scene if a.scene != "PCG_Reference_Studies" else ""
    (out / ("views" + suffix + ("_" + a.only.replace(",", "-") if a.only else "") + ".json")).write_text(
        json.dumps(shots, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__REFERENCE_PREVIEWS__" + json.dumps({"views": len(shots), "directory": str(out)}))


if __name__ == "__main__":
    main()
