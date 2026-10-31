"""Create four original architectural feature studies in a NEW isolated file.

Factory background only; refuses an existing target. Never opens or edits PCG.
All source dimensions are estimates, not measured architectural reproductions.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Vector

ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / "AGENTS.md").is_file() and (p / ".agents").is_dir())
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_building_pcg import create_camera, fit_camera, material, PCG_ROOT, pcg_catalog_path, pcg_output_allowed
from building_detail_assets import MeshBuilder
import reference_br_terrace
import reference_br_cottage
import reference_ea_houses


SPECS = [
    ("Reference_BR_Terrace", reference_br_terrace.build, (-14, 12, 0), "English Victorian terrace",
     {"wall": (.43, .155, .075), "roof": (.09, .12, .15), "trim": (.68, .61, .47),
      "wood": (.17, .11, .07), "metal": (.035, .043, .05), "glass": (.045, .115, .15),
      "door": (.095, .225, .255), "base": (.30, .31, .29)}),
    ("Reference_BR_Cottage", reference_br_cottage.build, (12, 12, 0), "Cotswold stone cottage",
     {"wall": (.62, .54, .36), "roof": (.34, .35, .28), "trim": (.73, .66, .47),
      "wood": (.27, .20, .13), "metal": (.055, .061, .053), "glass": (.08, .145, .16),
      "door": (.12, .225, .175), "base": (.37, .35, .28)}),
    ("Reference_EA_Machiya", reference_ea_houses.build_machiya, (-14, -14, 0), "Kyoto machiya",
     {"wall": (.73, .68, .54), "roof": (.12, .145, .16), "trim": (.55, .49, .37),
      "wood": (.21, .115, .054), "metal": (.065, .07, .065), "glass": (.06, .115, .125),
      "door": (.16, .08, .035), "base": (.32, .32, .28)}),
    ("Reference_EA_Suburban", reference_ea_houses.build_suburban, (12, -14, 0), "Japanese suburban house",
     {"wall": (.76, .735, .655), "roof": (.09, .12, .145), "trim": (.30, .31, .275),
      "wood": (.31, .19, .095), "metal": (.075, .085, .08), "glass": (.065, .13, .155),
      "door": (.255, .15, .07), "base": (.40, .41, .38), "secondarywall": (.39, .35, .28)}),
]


def palette(name, colors):
    result = {}
    for key, color in colors.items():
        result[key] = material(name + "_" + key, color,
            roughness=.27 if key == "glass" else .78,
            metallic=.22 if key in ("metal", "glass") else 0)
        result[key]["reference_material_role"] = key
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--target", default="Data/261006-PCG/reviews/261006-PCG-References-rebuild.blend")
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    target = (ROOT / a.target).resolve()
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError("Unsaved factory background scene required")
    if not pcg_output_allowed(target):
        raise RuntimeError("Target must be a new .blend inside Data/261006-PCG/ or an explicit Data-level destination")
    if target.exists():
        raise FileExistsError("Refusing to replace existing reference file: " + str(target))
    backup_root = PCG_ROOT if target.is_relative_to(PCG_ROOT.resolve()) else target.parent
    backup = backup_root / "backups" / (target.stem + "_initial-reference-build.blend")
    catalog = pcg_catalog_path(target)
    for companion in (backup, catalog):
        if companion.exists():
            raise FileExistsError("Refusing companion-file replacement: " + str(companion))
    scene = bpy.context.scene
    scene.name = "PCG_Reference_Studies"
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1
    records = []
    meshes = []
    for coll_name, builder, origin, label, colors in SPECS:
        coll = bpy.data.collections.new(coll_name)
        scene.collection.children.link(coll)
        study = builder(coll, palette(coll_name, colors), origin)
        study["root"]["reference_metadata_json"] = json.dumps(study["metadata"], ensure_ascii=False)
        study["root"]["reference_label"] = label
        study["root"]["reference_scope"] = "Original exterior typology study; estimated dimensions; no PCG integration"
        records.append({"collection": coll_name, "label": label, "origin": origin,
                        "metadata": study["metadata"], "parts": [o.name for o in study["objects"]]})
        meshes.extend(study["objects"])
    stage = bpy.data.collections.new("Reference_Preview_Stage")
    scene.collection.children.link(stage)
    ground = MeshBuilder([material("Reference_Ground", (.27, .30, .29), .95)])
    ground.box((0, 0, -.22), (68, 67, .35), 0)
    ground.object("Reference_Ground", stage)
    scene.world = bpy.data.worlds.new("Reference_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (.65, .71, .78, 1)
    bg.inputs["Strength"].default_value = .65
    sun_data = bpy.data.lights.new("Reference_Sun", "SUN")
    sun_data.energy = 2.8
    sun_data.angle = .12
    sun = bpy.data.objects.new("Reference_Sun", sun_data)
    stage.objects.link(sun)
    sun.rotation_euler = (.45, -.55, -.38)
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1500
    scene.render.resolution_y = 1250
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    bpy.context.view_layer.update()
    overview = create_camera("Reference_Overview", (42, -69, 52), (0, 0, 3), 62, stage)
    scene.camera = overview
    fit_camera(scene, overview, meshes, margin=.09)
    for record in records:
        objs = [bpy.data.objects[n] for n in record["parts"]]
        pts = [o.matrix_world @ Vector(v) for o in objs for v in o.bound_box]
        center = Vector(tuple((min(v[i] for v in pts) + max(v[i] for v in pts)) / 2 for i in range(3)))
        camera = create_camera(record["collection"] + "_Camera", center + Vector((15, -25, 14)), center, 22, stage)
        fit_camera(scene, camera, objs)
        record["camera"] = camera.name
    scene["reference_catalog_json"] = json.dumps(records, ensure_ascii=False)
    scene["reference_scope"] = "Four original feature studies; no downloaded geometry embedded; PCG unchanged"
    scene["preview_style"] = "material and gray feature review; no uniform precision target"
    readme = bpy.data.texts.new("README_建筑参考原型.txt")
    readme.write("建筑参考原型 / Architectural feature studies\n\n"
        "本文件独立于261006-PCG.blend。四个原型全部为原创外观模型，不含下载候选的几何。\n"
        "英伦：晚维多利亚联排、Cotswold石屋；东亚首批范围：京都町屋、日本郊区独栋。\n"
        "主要目的为恢复体量、屋顶、门窗、入口与附属部位关系；没有统一精度要求。\n"
        "尺寸与未见的背面为估算，不是实测复刻。无房间、家具或内部楼板。\n"
        "模型分为语义部位；封闭附件可能在合法安装接触位置相交/贴合，后续提炼时需定义接口。\n"
        "照片/记录、下载候选的质量与来源，见.agents/agents/blender-agent/references/reference-*.md。\n"
        "下一阶段从这些原型提炼部件、比例、组合/排斥约束，再更新PCG；本次尚未集成。\n\n"
        + json.dumps(records, ensure_ascii=False, indent=2))
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.shading.type = "MATERIAL"
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = None
    target.parent.mkdir(parents=True, exist_ok=True)
    if any(path.exists() for path in (target, backup, catalog)):
        raise FileExistsError("Destination appeared during build; refusing save")
    bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=False)
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(target, backup)
    catalog.parent.mkdir(parents=True, exist_ok=True)
    catalog.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__REFERENCE_BUILD__" + json.dumps({"file": str(target), "recovery_copy": str(backup),
          "models": len(records), "meshes": len(meshes)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
