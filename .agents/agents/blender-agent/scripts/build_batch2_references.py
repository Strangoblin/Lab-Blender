"""Build six fixed typology references in a NEW factory-background file.

The existing PCG, accepted references and Library are never opened or saved.
Native scenes retain metre scale; the overview uses labeled display instances.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / "AGENTS.md").is_file() and (p / ".agents").is_dir())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_building_pcg import create_camera, fit_camera, material
from build_architecture_references import palette
from building_detail_assets import MeshBuilder
import reference_batch2_houses as houses
import reference_batch2_apartments as apartments
import reference_batch2_towers as towers

PCG = ROOT / "Data/261006-PCG"
PROTECTED = (ROOT / "Library.blend", PCG / "261006-PCG.blend",
             PCG / "references/261006-PCG-References.blend")
COLORS_BR = dict(wall=(.43, .19, .105), roof=(.105, .13, .16),
                 trim=(.68, .62, .49), wood=(.22, .15, .09),
                 metal=(.07, .085, .09), glass=(.065, .145, .175),
                 door=(.10, .215, .24), base=(.38, .375, .335),
                 secondarywall=(.53, .48, .39))
COLORS_EA = dict(wall=(.77, .75, .675), roof=(.105, .125, .145),
                 trim=(.35, .385, .365), wood=(.315, .205, .11),
                 metal=(.105, .13, .135), glass=(.075, .18, .205),
                 door=(.23, .14, .085), base=(.405, .425, .405),
                 secondarywall=(.46, .49, .47))
COLORS_BR_TOWER = {**COLORS_BR, "wall": (.49, .485, .445),
                   "trim": (.67, .66, .595), "secondarywall": (.34, .355, .34)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protected_hashes():
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in PROTECTED}


def bounds(objects):
    pts = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    low = Vector(tuple(min(p[i] for p in pts) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in pts) for i in range(3)))
    return low, high


def fit_points(scene, camera, points, margin=.10):
    from bpy_extras.object_utils import world_to_camera_view
    projected = [world_to_camera_view(scene, camera, point) for point in points]
    xmin, xmax = min(p.x for p in projected), max(p.x for p in projected)
    ymin, ymax = min(p.y for p in projected), max(p.y for p in projected)
    frame = camera.data.view_frame(scene=scene)
    spanx = max(p.x for p in frame) - min(p.x for p in frame)
    spany = max(p.y for p in frame) - min(p.y for p in frame)
    shift = Vector((((xmin + xmax) / 2 - .5) * spanx,
                    ((ymin + ymax) / 2 - .5) * spany, 0))
    camera.location += camera.rotation_euler.to_quaternion() @ shift
    camera.data.ortho_scale *= max(xmax - xmin, ymax - ymin) / (1 - 2 * margin)
    bpy.context.view_layer.update()


def label(stage, name, text, location, size):
    data = bpy.data.curves.new(name, "FONT")
    data.body, data.size, data.align_x = text, size, "CENTER"
    data.extrude = .012
    data.materials.append(material(name + "_Ink", (.13, .16, .16), .9))
    obj = bpy.data.objects.new(name, data)
    stage.objects.link(obj)
    obj.location = location
    obj["reference_display_label"] = True
    return obj


def new_scene(name, ground_size):
    scene = bpy.data.scenes.new(name)
    bpy.context.window.scene = scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    stage = bpy.data.collections.new(name + "_Stage")
    scene.collection.children.link(stage)
    scene["reference_stage_collection"] = stage.name
    scene.world = bpy.data.worlds.new(name + "_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (.71, .76, .81, 1)
    bg.inputs["Strength"].default_value = .75
    light_data = bpy.data.lights.new(name + "_Sun", "SUN")
    light_data.energy, light_data.angle = 2.6, .12
    light = bpy.data.objects.new(light_data.name, light_data)
    stage.objects.link(light)
    light.rotation_euler = (.5, -.48, -.45)
    mesh = MeshBuilder([material(name + "_Ground", (.41, .435, .42), .95)])
    mesh.box((0, 0, -.22), (*ground_size, .30))
    mesh.object(name + "_Ground", stage)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1500, 1050
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene["reference_scope"] = "Fixed exterior reference studies; estimated dimensions; no runtime PCG"
    return scene, stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="Data/261006-PCG/reviews/261011-PCG-References-r1.blend")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    target = (ROOT / args.target).resolve()
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("A new unsaved factory background process is required")
    if not target.is_relative_to(PCG.resolve()) or target.suffix != ".blend":
        raise RuntimeError("The new target must be a .blend inside the PCG experiment folder")
    catalog = PCG / "catalogs" / (target.stem + ".catalog.json")
    receipt = PCG / "manifests" / (target.stem + ".build.json")
    if any(p.exists() for p in (target, catalog, receipt)):
        raise FileExistsError("Refusing to replace target or companion files")
    before = protected_hashes()
    scripts = [Path(__file__).resolve(), Path(houses.__file__), Path(apartments.__file__),
               Path(towers.__file__), Path(__file__).with_name("reference_ea_houses.py"),
               Path(__file__).with_name("building_detail_assets.py")]
    script_hashes = {p.relative_to(ROOT).as_posix(): sha(p) for p in scripts}
    # Only the disposable factory objects are removed.
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    initial = bpy.context.scene
    native = {}
    for category, title, ground in (
            ("houses", "PCG_Batch2_Houses", (75, 40)),
            ("apartments", "PCG_Batch2_Apartments", (130, 70)),
            ("towers", "PCG_Batch2_Towers", (140, 90))):
        native[category] = new_scene(title, ground)
    specs = [
        (1, "houses", houses.build_l_court, (-16, 0, 0), "EA / L COURT HOUSE", COLORS_EA),
        (2, "apartments", apartments.build_courtyard, (-27, 0, 0), "BR / COURTYARD APARTMENT", COLORS_BR),
        (3, "towers", towers.build_podium_tower, (-29, 0, 0), "EA / PODIUM SINGLE TOWER", COLORS_EA),
        (4, "houses", houses.build_semi_detached, (16, 0, 0), "BR / SEMI DETACHED", COLORS_BR),
        (5, "apartments", apartments.build_dogleg, (27, 0, 0), "EA / DOGLEG APARTMENT", COLORS_EA),
        (6, "towers", towers.build_slab_tower, (29, 0, 0), "BR / MODERNIST SLAB TOWER", COLORS_BR_TOWER),
    ]
    records = []
    for order, category, builder, origin, title, colors in specs:
        scene, stage = native[category]
        bpy.context.window.scene = scene
        coll = bpy.data.collections.new("Batch2_" + builder.__name__)
        scene.collection.children.link(coll)
        study = builder(coll, palette("Batch2_" + builder.__name__, colors), origin)
        root, objects, metadata = study["root"], study["objects"], study["metadata"]
        pid = metadata["prototype_id"]
        root["reference_metadata_json"] = json.dumps(metadata, ensure_ascii=False)
        root["reference_batch"] = "261011"
        root["implementation_order"] = order
        root["reference_scope"] = "Fixed original typology study; no Geometry Nodes integration"
        bpy.context.view_layer.update()
        low, high = bounds(objects)
        center = (low + high) / 2
        height = high.z - low.z
        offset = Vector((max(18, height * .9), -max(27, height * 1.35), max(17, height * .66)))
        camera = create_camera(pid + "_Camera", center + offset, center, max(24, height * 1.25), stage)
        scene.render.resolution_x = scene.render.resolution_y = 1100
        fit_camera(scene, camera, objects, margin=.075)
        scene.render.resolution_x, scene.render.resolution_y = 1500, 1050
        label(stage, pid + "_Label", str(order) + "  " + title,
              (origin[0], low.y - 2.8, -.06), .6 if category == "houses" else .9)
        record = dict(order=order, pilot=order <= 3, category=category, scene=scene.name,
                      collection=coll.name, root=root.name, camera=camera.name,
                      label=title, origin=origin, metadata=metadata,
                      parts=[o.name for o in objects], bounds_min=list(low), bounds_max=list(high))
        records.append(record)
        print("__BATCH2_PROTOTYPE__" + json.dumps(dict(order=order, id=pid, meshes=len(objects))))
    for category, (scene, stage) in native.items():
        bpy.context.window.scene = scene
        scene_records = [r for r in records if r["category"] == category]
        meshes = [bpy.data.objects[n] for r in scene_records for n in r["parts"]]
        low, high = bounds(meshes)
        center, height = (low + high) / 2, high.z - low.z
        camera = create_camera(scene.name + "_Overview", center + Vector((44, -80, max(42, height * .8))),
                               center, 100, stage)
        fit_camera(scene, camera, meshes, margin=.10)
        scene.camera = camera
        scene["reference_overview_camera"] = camera.name
        scene["reference_catalog_json"] = json.dumps(scene_records, ensure_ascii=False)
        scene["display_scale"] = "Native metre-scale originals; root scales equal one"
    overview, stage = new_scene("PCG_Batch2_Overview", (108, 84))
    display_bounds = []
    for i, record in enumerate(sorted(records, key=lambda r: (r["category"] != "houses",
                                                            r["category"] == "towers", r["order"]))):
        # Two columns (EA/BR order is labeled), three categories; data stay native.
        low, high = Vector(record["bounds_min"]), Vector(record["bounds_max"])
        scale = min(17 / (high.z - low.z), 31 / max(high.x - low.x, high.y - low.y))
        col, row = i % 2, i // 2
        position = Vector((-24 if col == 0 else 24, 25 - row * 25, 0))
        center = Vector(((low.x + high.x) / 2, (low.y + high.y) / 2, low.z))
        instance = bpy.data.objects.new(record["metadata"]["prototype_id"] + "_Display", None)
        instance.instance_type = "COLLECTION"
        instance.instance_collection = bpy.data.collections[record["collection"]]
        instance.scale = (scale,) * 3
        instance.location = position - center * scale
        instance["display_only_scale"] = scale
        instance["source_prototype"] = record["metadata"]["prototype_id"]
        stage.objects.link(instance)
        for x in (low.x, high.x):
            for y in (low.y, high.y):
                for z in (low.z, high.z):
                    display_bounds.append(instance.location + Vector((x, y, z)) * scale)
        label(stage, instance.name + "_Label", record["label"],
              (position.x, position.y - 10.8, -.06), .7)
        display_bounds.extend((position + Vector((-16, -12, 0)),
                               position + Vector((16, -12, 0))))
    camera = create_camera("Batch2_Display_Overview", (50, -104, 128), (0, 0, 6), 97, stage)
    fit_points(overview, camera, display_bounds)
    overview.camera = camera
    overview["reference_overview_camera"] = camera.name
    overview["display_scale"] = "Display instances fit 31m footprint / 17m height; source geometry is unscaled"
    overview["reference_catalog_json"] = json.dumps(records, ensure_ascii=False)
    overview["implementation_order"] = "1 EA L court, 2 BR courtyard, 3 EA podium tower, 4 BR semi, 5 EA dogleg, 6 BR slab tower"
    text = bpy.data.texts.new("README_261011_第二批建筑参考.txt")
    text.write("第二批建筑参考 / 261011-PCG-References\n\n"
               "六个无随机完整外观原型。顺序：L形庭院民房、院落公寓、裙房单塔，随后英伦双拼、日本折线公寓、英伦板式高楼。\n"
               "Houses / Apartments / Towers场景是米制原型；Overview仅使用带说明的展示缩放实例，不能当尺寸对照。\n"
               "全部为根据真实案例特征创作的原创类型研究；比例、背面及连接方案均为估算，不是测绘复刻。\n"
               "无室内细节。参考来源、保持关系、部位语义和后续适配约束记录于各原型根对象。\n"
               "先验收完整类型轮廓，再统一精细度与建立专属宿主，最后分层开放三种随机种。\n"
               "新的组织不能塞回旧类型作为任意平面随机。既有PCG、第一批References与Library均保持原字节。\n\n"
               + json.dumps(records, ensure_ascii=False, indent=2))
    bpy.context.window.scene = overview
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.type = "MATERIAL"
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.data.scenes.remove(initial)
    if (protected_hashes() != before or any(p.exists() for p in (target, catalog, receipt)) or
            any(sha(ROOT / p) != digest for p, digest in script_hashes.items())):
        raise RuntimeError("Protected files changed or destination appeared during build")
    for path in (target, catalog, receipt):
        path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False)
    after = protected_hashes()
    if before != after:
        raise RuntimeError("Protected disk files changed during the isolated build")
    catalog.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt.write_text(json.dumps(dict(file=str(target.relative_to(ROOT)), sha256=sha(target),
                                     protected_before=before, protected_after=after,
                                     script_sha256=script_hashes,
                                     original_mesh_imports=False, prototypes=len(records),
                                     saved_scenes=[s.name for s in bpy.data.scenes]),
                                  ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__BATCH2_BUILD__" + json.dumps(dict(file=str(target), sha256=sha(target), prototypes=len(records))))


if __name__ == "__main__":
    main()
