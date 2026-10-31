"""Add two tower studies to a saved reference file, writing a NEW review file.

Never saves the input. Leaves the accepted low-rise scene/data unchanged.
Native scale studies and a separate height-normalized comparison are provided.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / "AGENTS.md").is_file() and (p / ".agents").is_dir())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_building_pcg import create_camera, fit_camera, material, pcg_catalog_path, pcg_output_allowed
from build_architecture_references import palette
from building_detail_assets import MeshBuilder


def stage(scene, name, size):
    collection = bpy.data.collections.new(name)
    scene.collection.children.link(collection)
    ground = MeshBuilder([material(name + "_Ground", (.26, .29, .28), .95)])
    ground.box((0, 0, -.5), size, 0)
    ground.object(name + "_Ground", collection)
    world = bpy.data.worlds.new(name + "_World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (.65, .71, .78, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = .48
    scene.world = world
    sun_data = bpy.data.lights.new(name + "_Sun", "SUN")
    sun_data.energy = 3.0
    sun_data.angle = .12
    sun = bpy.data.objects.new(sun_data.name, sun_data)
    collection.objects.link(sun)
    sun.rotation_euler = (.48, -.52, -.30)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1500
    scene.render.resolution_y = 1250
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene["reference_stage_collection"] = collection.name
    return collection


def fit_points(scene, camera, points, margin=.12):
    projected = [world_to_camera_view(scene, camera, p) for p in points]
    xmin, xmax = min(p.x for p in projected), max(p.x for p in projected)
    ymin, ymax = min(p.y for p in projected), max(p.y for p in projected)
    frame = camera.data.view_frame(scene=scene)
    spanx = max(p.x for p in frame) - min(p.x for p in frame)
    spany = max(p.y for p in frame) - min(p.y for p in frame)
    offset = Vector((((xmin+xmax)*.5-.5)*spanx, ((ymin+ymax)*.5-.5)*spany, 0))
    camera.location += camera.rotation_euler.to_quaternion() @ offset
    camera.data.ortho_scale *= max(xmax-xmin, ymax-ymin) / (1-2*margin)
    bpy.context.view_layer.update()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Independent saved-file background process required")
    source = Path(bpy.data.filepath).resolve()
    output = (ROOT / args.output).resolve()
    if not pcg_output_allowed(output):
        raise RuntimeError("Review output must be inside Data/261006-PCG/ or an explicit Data-level destination")
    catalog = pcg_catalog_path(output)
    if source == output or output.exists() or catalog.exists():
        raise FileExistsError("A new review output is required")
    if hashlib.sha256(source.read_bytes()).hexdigest().lower() != args.input_sha256.lower():
        raise RuntimeError("Input changed since synchronization; refusing stale extension")
    if "PCG_Reference_Studies" not in bpy.data.scenes:
        raise RuntimeError("Accepted low-rise reference scene missing")
    if "PCG_Tower_Reference_Studies" in bpy.data.scenes:
        raise RuntimeError("Tower extension already present")
    import reference_br_tower
    import reference_ea_tower
    specs = [
        ("Reference_BR_Tower", reference_br_tower.build, (-125, 0, 0), "Centre Point / London 1966",
         {"wall": (.70, .69, .61), "roof": (.34, .35, .31), "trim": (.82, .79, .70),
          "wood": (.18, .12, .075), "metal": (.18, .22, .23), "glass": (.065, .13, .17),
          "door": (.07, .13, .16), "base": (.22, .24, .23)}),
        ("Reference_EA_Tower", reference_ea_tower.build, (125, 0, 0), "Shanghai World Financial Center / 2008",
         {"wall": (.35, .43, .49), "roof": (.17, .22, .27), "trim": (.56, .66, .71),
          "wood": (.15, .10, .06), "metal": (.34, .44, .51), "glass": (.105, .25, .34),
          "door": (.08, .14, .17), "base": (.31, .35, .36)}),
    ]
    native = bpy.data.scenes.new("PCG_Tower_Reference_Studies")
    bpy.context.window.scene = native
    records, meshes = [], []
    native_stage = stage(native, "Tower_Reference_Preview_Stage", (670, 320, .8))
    for name, builder, origin, label, colors in specs:
        collection = bpy.data.collections.new(name)
        native.collection.children.link(collection)
        study = builder(collection, palette(name, colors), origin)
        root = study["root"]
        root["reference_metadata_json"] = json.dumps(study["metadata"], ensure_ascii=False)
        root["reference_label"] = label
        root["reference_scope"] = "Original exterior feature study; inferred dimensions; not PCG integrated"
        bpy.context.view_layer.update()
        points = [o.matrix_world @ Vector(c) for o in study["objects"] for c in o.bound_box]
        lower = Vector(tuple(min(v[i] for v in points) for i in range(3)))
        upper = Vector(tuple(max(v[i] for v in points) for i in range(3)))
        center = (lower + upper) * .5
        height = upper.z - lower.z
        camera = create_camera(name + "_Camera", center + Vector((height*.62, -height*1.2, height*.33)),
                               center, height*1.15, native_stage)
        camera.data.clip_end = max(1000, height*10)
        fit_camera(native, camera, study["objects"], margin=.07)
        records.append({"collection": name, "label": label, "origin": origin,
                        "metadata": study["metadata"], "parts": [o.name for o in study["objects"]],
                        "camera": camera.name, "bounds_height_m": height,
                        "bounds_min": list(lower), "bounds_max": list(upper)})
        meshes.extend(study["objects"])
    overview = create_camera("Tower_Reference_Overview", (480, -840, 560), (0, 0, 230), 610, native_stage)
    overview.data.clip_end = 10000
    native.camera = overview
    bpy.context.view_layer.update()
    fit_camera(native, overview, meshes, margin=.07)
    native["reference_catalog_json"] = json.dumps(records, ensure_ascii=False)
    native["reference_overview_camera"] = overview.name
    native["reference_scope"] = "Two original high-rise feature studies at native inferred meter scale"
    comparison = bpy.data.scenes.new("PCG_Tower_Comparison")
    bpy.context.window.scene = comparison
    compare_stage = stage(comparison, "Tower_Comparison_Stage", (210, 130, .8))
    display_records, display_bounds = [], []
    for record, x in zip(records, (-32, 32)):
        scale = 100 / record["bounds_height_m"]
        instance = bpy.data.objects.new(record["collection"] + "_DisplayInstance", None)
        instance.instance_type = "COLLECTION"
        instance.instance_collection = bpy.data.collections[record["collection"]]
        instance.scale = (scale, scale, scale)
        instance.location = Vector((x, 0, 0)) - Vector(record["origin"]) * scale
        instance["display_scale"] = scale
        instance["display_height"] = 100.0
        instance["source_prototype"] = record["metadata"]["prototype_id"]
        instance["display_scope"] = "Height normalized for silhouette comparison; not real-world relative scale"
        comparison.collection.objects.link(instance)
        display_records.append({"instance": instance.name, "prototype_id": instance["source_prototype"],
                                "height_m_native": record["bounds_height_m"], "display_scale": scale})
        lo, hi = record["bounds_min"], record["bounds_max"]
        for dx in (lo[0], hi[0]):
            for dy in (lo[1], hi[1]):
                for dz in (lo[2], hi[2]):
                    display_bounds.append(Vector((x, 0, 0)) + (Vector((dx, dy, dz))-Vector(record["origin"]))*scale)
    camera = create_camera("Tower_Comparison_Camera", (68, -190, 96), (0, 0, 49), 123, compare_stage)
    comparison.camera = camera
    bpy.context.view_layer.update()
    fit_points(comparison, camera, display_bounds)
    frame = camera.data.view_frame(scene=comparison)
    spanx = max(p.x for p in frame) - min(p.x for p in frame)
    spany = max(p.y for p in frame) - min(p.y for p in frame)
    caption_material = material("Tower_Comparison_Captions", (.88, .91, .92), 1.0, emission=1.0)
    captions = [
        ("Tower_Comparison_Title", "HEIGHT NORMALIZED / SILHOUETTE STUDY", (-spanx*.39, spany*.45, -10), spany*.016),
        ("Tower_Comparison_BR_Label", "CENTRE POINT / LONDON 1966\nNative reference height: about 117 m", (-spanx*.45, -spany*.44, -10), spany*.014),
        ("Tower_Comparison_EA_Label", "SHANGHAI WFC / 2008\nNative reference height: 492 m", (spanx*.015, -spany*.44, -10), spany*.014),
    ]
    for name, body, location, size in captions:
        curve = bpy.data.curves.new(name, "FONT")
        curve.body, curve.size = body, size
        curve.materials.append(caption_material)
        label = bpy.data.objects.new(name, curve)
        compare_stage.objects.link(label)
        label.parent = camera
        label.location = location
        label["display_scope"] = "Comparison caption, no building geometry"
    comparison["reference_display_instances_json"] = json.dumps(display_records)
    comparison["comparison_height_m"] = 100.0
    comparison["reference_scope"] = "Two collection instances normalized to 100m display height; not reality scale"
    readme = bpy.data.texts.new("README_摩天大楼参考原型.txt")
    readme.write("摩天大楼参考原型 / Tower feature studies\n\n"
        "英伦近现代：Centre Point, London, 1966。混凝土深框格、细长体量、架空柱脚。\n"
        "东亚现代：上海环球金融中心，2008。幕墙、渐薄塔身、贯穿塔冠开口。\n"
        "依据现实资料创建原创外观研究；非测绘复刻，推测设备和隐藏部位注明于来源记录。\n"
        "PCG_Tower_Reference_Studies：米制研究尺寸。\n"
        "PCG_Tower_Comparison：两座实例均按100m展示高度归一化，用于比较轮廓，不表示实际相对尺度。\n"
        "PCG_Reference_Studies：保留原先四座低层原型。\n"
        "没有加入内部房间、楼板或PCG生成规则。\n\n" + json.dumps(records, ensure_ascii=False, indent=2))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.type = "MATERIAL"
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.context.view_layer.update()
    if output.exists() or hashlib.sha256(source.read_bytes()).hexdigest().lower() != args.input_sha256.lower():
        raise RuntimeError("Source or destination changed during creation")
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), check_existing=False)
    original_catalog = json.loads(bpy.data.scenes["PCG_Reference_Studies"]["reference_catalog_json"])
    catalog.parent.mkdir(parents=True, exist_ok=True)
    catalog.write_text(json.dumps(original_catalog + records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__TOWER_REFERENCES__" + json.dumps({"review_file": str(output), "new_models": len(records),
                                             "new_meshes": len(meshes), "comparison_scene": comparison.name}))


if __name__ == "__main__":
    main()
