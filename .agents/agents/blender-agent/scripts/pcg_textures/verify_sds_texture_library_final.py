"""Independently verify the formal SDS texture library in a fresh Blender process."""
from __future__ import annotations

import hashlib
import json
import math
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
ROOT = PROJECT / "Data" / "261018-PCG-Textures"
OUT = ROOT / "SDS-Texture-Library"
BLEND = OUT / "SDS-Texture-Library.blend"
RECOVERY = OUT / "recovery" / "SDS-Texture-Library.blend"
REPORTS = OUT / "reports"
MANIFEST_PATH = REPORTS / "library.json"
EVIDENCE_PATH = REPORTS / "source-evidence.json"
BUILD_PATH = REPORTS / "build.json"
RENDERS_PATH = REPORTS / "renders.json"
BUILDING_SOURCE = PROJECT / "Data" / "261006-PCG" / "261006-PCG.blend"
ARCHIVE = ROOT / "archives"

MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
EVIDENCE = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
BUILD = json.loads(BUILD_PATH.read_text(encoding="utf-8"))
RENDERS = json.loads(RENDERS_PATH.read_text(encoding="utf-8"))

EXPECTED_GROUPS = {
    "SDS_Gen_BlanksInRow": (4, 39),
    "SDS_Gen_GrayBrickWall": (4, 40),
    "SDS_Gen_RustMetalWall": (4, 39),
    "SDS_Gen_WoodSquareFloor": (4, 39),
    "SDS_IMG_Common": (63, 107),
    "SDS_Tex_BlanksInRow": (72, 115),
    "SDS_Tex_GrayBrickWall": (93, 148),
    "SDS_Tex_RustMetalWall": (63, 90),
    "SDS_Tex_WoodSquareFloor": (196, 314),
}
GENERATORS = ["SDS_Gen_BlanksInRow", "SDS_Gen_GrayBrickWall", "SDS_Gen_RustMetalWall", "SDS_Gen_WoodSquareFloor"]
TEXTURE_GROUPS = ["SDS_Tex_BlanksInRow", "SDS_Tex_GrayBrickWall", "SDS_Tex_RustMetalWall", "SDS_Tex_WoodSquareFloor"]
MATERIAL_GENERATORS = {
    "SDS_T3_BlanksInRow": "SDS_Gen_BlanksInRow",
    "SDS_T3_GrayBrickWall": "SDS_Gen_GrayBrickWall",
    "SDS_T3_RustMetalWall": "SDS_Gen_RustMetalWall",
    "SDS_T3_WoodSquareFloor": "SDS_Gen_WoodSquareFloor",
}
CASE_MATERIALS = {
    "SDS_Case_Brick_Main", "SDS_Case_Brick_Dark", "SDS_Case_Painted_Render",
    "SDS_Case_Stone_Trim", "SDS_Case_Stone_Dark", "SDS_Case_Joinery",
    "SDS_Case_Door_Wood", "SDS_Case_Roof_Slate", "SDS_Case_Glass",
    "SDS_Case_Metal", "SDS_Case_Metal_Light", "SDS_Case_Terracotta",
    "SDS_Case_Paving",
}
CASE_MATERIAL_ROLES = {
    "SDS_Case_Roof_Slate": "slate-tile-roof",
    "SDS_Case_Metal": "clean-metal",
    "SDS_Case_Metal_Light": "clean-metal",
}
EXPECTED_DISTRIBUTION = {"0": 5, "1": 32, "2": 3279, "3": 576, "4": 234, "5": 54, "6": 36, "8": 43, "9": 450, "10": 840, "11": 18, "12": 112}
EXPECTED_BUILDING_SHA = "02aa7efb2576216c9f9521e3ee856e7c2b05ee02d5241aba2470751280af3acd"
CHECKS = []
ATTRS = (
    "operation", "blend_type", "use_clamp", "clamp_factor", "clamp_result",
    "interpolation_type", "data_type", "factor_mode", "noise_dimensions", "feature",
    "distribution", "invert", "normalize", "weight_method",
)


def check(name, ok, detail=None):
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, "" if detail is None else str(detail))


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def project_path(value):
    return PROJECT / value


def check_file_entry(name, entry):
    path = project_path(entry["path"])
    actual_hash = sha256(path) if path.is_file() else None
    actual_bytes = path.stat().st_size if path.is_file() else None
    check(f"{name}: file exists", path.is_file(), str(path))
    check(f"{name}: hash matches manifest", actual_hash == entry["sha256"], actual_hash)
    check(f"{name}: size matches manifest", actual_bytes == entry["bytes"], actual_bytes)
    return path


def png_info(path):
    data = Path(path).read_bytes()[:33]
    return {"width": struct.unpack(">II", data[16:24])[0], "height": struct.unpack(">II", data[16:24])[1], "bit_depth": data[24], "color_type": data[25]}


def scalar(value):
    if hasattr(value, "__len__") and not isinstance(value, str):
        return [round(float(item), 8) for item in value]
    if isinstance(value, (bool, int, str)):
        return value
    return round(float(value), 8)


def attr(node, name):
    try:
        return scalar(getattr(node, name))
    except (AttributeError, TypeError, ValueError):
        return None


def duplicate_audit(tree):
    memo = {}

    def fingerprint(node):
        if node.name in memo:
            return memo[node.name]
        parts = [node.bl_idname]
        for name in ATTRS:
            value = attr(node, name)
            if value is not None:
                parts.append(f"{name}={value}")
        for socket in node.inputs:
            if socket.is_linked:
                link = socket.links[0]
                parts.append(f"in:{socket.identifier}=<{fingerprint(link.from_node)}>:{link.from_socket.identifier}")
            elif hasattr(socket, "default_value"):
                parts.append(f"in:{socket.identifier}={scalar(socket.default_value)}")
        memo[node.name] = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
        return memo[node.name]

    by_digest = defaultdict(list)
    for node in tree.nodes:
        if node.bl_idname in {"NodeGroupInput", "NodeGroupOutput", "NodeFrame", "NodeReroute"}:
            continue
        by_digest[fingerprint(node)].append(node)
    groups = [nodes for nodes in by_digest.values() if len(nodes) > 1]
    return {"duplicate_group_count": len(groups), "removable_node_count": sum(len(nodes) - 1 for nodes in groups)}


def interface_names(group, direction):
    return [socket.name for socket in group.interface.items_tree if socket.item_type == "SOCKET" and socket.in_out == direction]


def main():
    blend_path = check_file_entry("formal blend", MANIFEST["files"]["blend"])
    recovery_path = check_file_entry("recovery copy", MANIFEST["files"]["recovery"])
    check("recovery hash equals formal blend", sha256(recovery_path) == sha256(blend_path))
    check_file_entry("build report", MANIFEST["files"]["build_report"])
    check_file_entry("render report", MANIFEST["files"]["render_report"])
    check_file_entry("building-case report", MANIFEST["files"]["building_case_report"])
    check("one formal entry flag", MANIFEST.get("formal_entry_only") is True)
    check("formal entry path", project_path(MANIFEST["formal_entry"]) == BLEND)
    unarchived_libraries = [path for path in ROOT.rglob("SDS-Texture-Library*.blend") if ARCHIVE not in path.parents and "recovery" not in path.parts]
    check("exactly one formal library blend outside archives", unarchived_libraries == [BLEND], [str(path) for path in unarchived_libraries])

    for key, expected_size in (("texture_library", (1800, 760)), ("building_case", (1600, 1000)), ("building_case_detail", (1600, 1000))):
        entry = MANIFEST["files"]["previews"][key]
        path = check_file_entry(f"preview {key}", entry)
        info = png_info(path) if path.is_file() else {}
        check(f"preview {key}: dimensions", (info.get("width"), info.get("height")) == expected_size, info)
        check(f"preview {key}: 8-bit sRGB PNG", info.get("bit_depth") == 8 and info.get("color_type") in {2, 6}, info)
    check("case and detail renders use different cameras", MANIFEST["files"]["previews"]["building_case"]["camera"] != MANIFEST["files"]["previews"]["building_case_detail"]["camera"])

    check("building source hash unchanged", sha256(BUILDING_SOURCE) == EXPECTED_BUILDING_SHA, sha256(BUILDING_SOURCE))
    check("source evidence marks building unchanged", EVIDENCE["building_source"]["unchanged"] is True)
    for name, archive in MANIFEST["sources"]["archived_baselines"].items():
        archive_path = project_path(archive["archive_path"])
        check(f"archived baseline {name}: exists", archive_path.is_file(), str(archive_path))
        check(f"archived baseline {name}: hash", archive_path.is_file() and sha256(archive_path) == archive["sha256"], archive["sha256"])
    for name, entry in MANIFEST["evidence"].items():
        check_file_entry(f"inherited evidence {name}", entry)

    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    check("formal blend reopens", Path(bpy.data.filepath) == BLEND, bpy.app.version_string)
    check("formal blend hash unchanged by reopen", sha256(BLEND) == MANIFEST["files"]["blend"]["sha256"])
    check("no linked or appended libraries", len(bpy.data.libraries) == 0, [library.filepath for library in bpy.data.libraries])
    check("exactly two scenes", sorted(scene.name for scene in bpy.data.scenes) == ["SDS_Building_Case", "SDS_Texture_Template_v3_Preview"])

    group_names = sorted(group.name for group in bpy.data.node_groups if group.name.startswith("SDS_"))
    check("exactly nine SDS groups", group_names == sorted(EXPECTED_GROUPS), group_names)
    for name, (expected_nodes, expected_links) in EXPECTED_GROUPS.items():
        group = bpy.data.node_groups.get(name)
        check(f"{name}: node count", group is not None and len(group.nodes) == expected_nodes, len(group.nodes) if group else None)
        check(f"{name}: link count", group is not None and len(group.links) == expected_links, len(group.links) if group else None)
    total_nodes = sum(len(bpy.data.node_groups[name].nodes) for name in EXPECTED_GROUPS)
    check("group node total is 503", total_nodes == 503, total_nodes)

    common = bpy.data.node_groups["SDS_IMG_Common"]
    check("common six output contract", interface_names(common, "OUTPUT") == ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"])
    check("common has 63 nodes and 107 links", (len(common.nodes), len(common.links)) == (63, 107))
    check("common has no image texture nodes", not [node for node in common.nodes if node.bl_idname == "ShaderNodeTexImage"])
    duplicates = duplicate_audit(common)
    check("common has zero exact duplicate groups", duplicates["duplicate_group_count"] == 0, duplicates)
    check("common has zero removable duplicate nodes", duplicates["removable_node_count"] == 0, duplicates)
    inherited_audit = json.loads((REPORTS / "common-duplicate-audit.json").read_text(encoding="utf-8"))
    check("stored common audit agrees", inherited_audit["node_count"] == 63 and inherited_audit["link_count"] == 107 and inherited_audit["duplicate_group_count"] == 0 and inherited_audit["removable_node_count"] == 0, inherited_audit)

    for name in GENERATORS:
        group = bpy.data.node_groups[name]
        common_nodes = [node for node in group.nodes if node.bl_idname == "ShaderNodeGroup" and node.node_tree == common]
        check(f"{name}: one shared Common instance", len(common_nodes) == 1, len(common_nodes))
        check(f"{name}: no image texture nodes", not [node for node in group.nodes if node.bl_idname == "ShaderNodeTexImage"])
    for name in TEXTURE_GROUPS:
        group = bpy.data.node_groups[name]
        check(f"{name}: UV driven", any(node.bl_idname == "ShaderNodeTexCoord" for node in group.nodes))
        check(f"{name}: no image texture nodes", not [node for node in group.nodes if node.bl_idname == "ShaderNodeTexImage"])

    for name, generator in MATERIAL_GENERATORS.items():
        material = bpy.data.materials.get(name)
        check(f"{name}: material exists", material is not None)
        if material is None:
            continue
        group_nodes = [node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeGroup"]
        check(f"{name}: one expected generator", len(group_nodes) == 1 and group_nodes[0].node_tree and group_nodes[0].node_tree.name == generator, [node.node_tree.name if node.node_tree else None for node in group_nodes])
        check(f"{name}: no image texture nodes", not [node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeTexImage"])
    check("four production materials present", all(bpy.data.materials.get(name) is not None for name in MATERIAL_GENERATORS))
    check("all case materials present", CASE_MATERIALS.issubset({material.name for material in bpy.data.materials}), sorted(CASE_MATERIALS - {material.name for material in bpy.data.materials}))
    check("no image texture nodes in SDS materials", not any(node.bl_idname == "ShaderNodeTexImage" for material in bpy.data.materials if material.name.startswith("SDS_") and material.node_tree for node in material.node_tree.nodes))
    for material_name, role in CASE_MATERIAL_ROLES.items():
        material = bpy.data.materials.get(material_name)
        check(f"{material_name}: case role", material is not None and material.get("sds_case_role") == role, material.get("sds_case_role") if material else None)
        check(f"{material_name}: no rust generator reference", material is not None and not any(node.bl_idname == "ShaderNodeGroup" and node.node_tree and "RustMetalWall" in node.node_tree.name for node in material.node_tree.nodes))

    roof = bpy.data.materials.get("SDS_Case_Roof_Slate")
    roof_shader = next((node for node in roof.node_tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled"), None) if roof else None
    check("roof uses staggered tile texture", roof is not None and any(node.bl_idname == "ShaderNodeTexBrick" for node in roof.node_tree.nodes))
    check("roof is non-metallic slate", roof_shader is not None and roof_shader.inputs["Metallic"].default_value == 0.0, roof_shader.inputs["Metallic"].default_value if roof_shader else None)
    for material_name in ("SDS_Case_Metal", "SDS_Case_Metal_Light"):
        metal = bpy.data.materials.get(material_name)
        metal_shader = next((node for node in metal.node_tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled"), None) if metal else None
        check(f"{material_name}: metallic clean-metal response", metal_shader is not None and metal_shader.inputs["Metallic"].default_value >= 0.4, metal_shader.inputs["Metallic"].default_value if metal_shader else None)

    scene = bpy.data.scenes.get("SDS_Building_Case")
    case = bpy.data.objects.get("SDS_Case_Georgian_Terrace")
    check("building-case scene exists", scene is not None)
    check("building-case object exists", case is not None and case.type == "MESH")
    if scene is not None and case is not None:
        check("building-case main camera", scene.camera and scene.camera.name == "SDS_Case_Camera", scene.camera.name if scene.camera else None)
        check("building-case detail camera", bpy.data.objects.get("SDS_Case_Detail_Camera") is not None)
        check("building-case ground", bpy.data.objects.get("SDS_Case_Ground") is not None)
        check("building-case lighting", all(bpy.data.objects.get(name) is not None for name in ("SDS_Case_Key", "SDS_Case_Fill", "SDS_Case_Rim", "SDS_Case_Sun")))
        check("case object linked in case scene", case.name in scene.objects)
        check("case object absent from texture preview", case.name not in bpy.data.scenes["SDS_Texture_Template_v3_Preview"].objects)
        check("case has no modifiers", len(case.modifiers) == 0, [modifier.name for modifier in case.modifiers])
        check("case has exactly 7612 vertices", len(case.data.vertices) == 7612, len(case.data.vertices))
        check("case has exactly 5679 polygons", len(case.data.polygons) == 5679, len(case.data.polygons))
        dimensions = [round(value, 3) for value in case.dimensions]
        check("case dimensions match source", dimensions == [18.1, 13.14, 15.7], dimensions)
        uv_layers = list(case.data.uv_layers)
        check("case has box-projection UV", any(layer.name == "SDS_BoxProjection" for layer in uv_layers), [layer.name for layer in uv_layers])
        if uv_layers:
            uv_layer = next(layer for layer in uv_layers if layer.name == "SDS_BoxProjection")
            finite_uvs = all(math.isfinite(value) for loop in uv_layer.data for value in loop.uv)
            check("case UV coordinates finite", finite_uvs)
        slots = list(case.data.materials)
        check("case has 15 material slots", len(slots) == 15, len(slots))
        check("case material slots are populated", all(material is not None for material in slots), [material.name if material else None for material in slots])
        check("case material slots are SDS case materials", all(material is not None and material.name.startswith("SDS_Case_") for material in slots))
        distribution = {str(index): count for index, count in sorted(Counter(polygon.material_index for polygon in case.data.polygons).items())}
        check("case polygon material distribution", distribution == EXPECTED_DISTRIBUTION, distribution)
        check("case every material index valid", all(0 <= polygon.material_index < len(slots) for polygon in case.data.polygons))
        material_map = json.loads(case["sds_material_map"])
        check("case material map covers 15 source materials", len(material_map) == 15, len(material_map))
        check("case material map targets populated slots", all(bpy.data.materials.get(name) is not None for name in material_map.values()))
        check("case is a static evaluated copy", case.get("sds_static_mesh") is True)

    check("no image textures anywhere in SDS node trees", not any(node.bl_idname == "ShaderNodeTexImage" for group in bpy.data.node_groups if group.name.startswith("SDS_") for node in group.nodes))
    check("render report references formal blend", Path(RENDERS["blend"]["path"]) == BLEND)
    check("render report blend hash matches", RENDERS["blend"]["sha256"] == MANIFEST["files"]["blend"]["sha256"])
    check("build report output hash matches", BUILD["output"]["sha256"] == MANIFEST["files"]["blend"]["sha256"])
    check("build report group total is 503", BUILD["group_node_total"] == 503)

    passed = sum(1 for item in CHECKS if item["ok"])
    failed = len(CHECKS) - passed
    report = {
        "schema": "lab-b.sds-texture-library.verification.final.v1",
        "blend": {"path": str(BLEND), "sha256": sha256(BLEND)},
        "summary": {"passed": passed, "failed": failed, "total": len(CHECKS)},
        "checks": CHECKS,
    }
    (REPORTS / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"__SDS_FINAL_VERIFICATION__ {passed}/{len(CHECKS)} PASS, {failed} FAIL")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
