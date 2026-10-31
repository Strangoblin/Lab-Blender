"""Verify the formal SDS Texture Library v1 in an independent Blender process."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library-v1"
BLEND = OUT / "SDS-Texture-Library-v1.blend"
PREVIEW = OUT / "previews" / "SDS-Texture-Library-v1.png"
RECOVERY = OUT / "recovery" / "SDS-Texture-Library-v1.blend"
REPORT = OUT / "reports" / "verification.json"
MANIFEST_PATH = OUT / "reports" / "library.json"
EVIDENCE_PATH = OUT / "reports" / "source-evidence.json"
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
EVIDENCE = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
SOURCE_BLEND = Path(MANIFEST["source_template"]["path"])
SOURCE_PREVIEW = Path(MANIFEST["source_template"]["preview"])

GENERATION_OUTPUTS = [
    "Structure Height",
    "Detail Height",
    "Edge Distance",
    "Face Mask",
    "Seam Mask",
    "Seam Soft",
    "Bevel Lip",
    "Cell Random",
    "Cell Random B",
    "Broad Tone",
    "Fine Streak",
    "Grime Mask",
]
PBR_OUTPUTS = ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"]
GENERATORS = [
    "SDS_Gen_BlanksInRow",
    "SDS_Gen_GrayBrickWall",
    "SDS_Gen_RustMetalWall",
    "SDS_Gen_WoodSquareFloor",
]
TEXTURE_GROUPS = [
    "SDS_Tex_BlanksInRow",
    "SDS_Tex_GrayBrickWall",
    "SDS_Tex_RustMetalWall",
    "SDS_Tex_WoodSquareFloor",
]
MATERIALS = [
    "SDS_T3_BlanksInRow",
    "SDS_T3_GrayBrickWall",
    "SDS_T3_RustMetalWall",
    "SDS_T3_WoodSquareFloor",
]
GROUPS = ["SDS_IMG_Common", *TEXTURE_GROUPS, *GENERATORS]
CHECKS = []


def check(name, ok, detail=None):
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, "" if detail is None else str(detail))


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def interface_names(group, direction):
    return [
        socket.name
        for socket in group.interface.items_tree
        if socket.item_type == "SOCKET" and socket.in_out == direction
    ]


blend_hash = sha(BLEND)
preview_hash = sha(PREVIEW)
recovery_hash = sha(RECOVERY)
source_hash = sha(SOURCE_BLEND)
source_preview_hash = sha(SOURCE_PREVIEW)
blend_bytes = BLEND.stat().st_size
preview_bytes = PREVIEW.stat().st_size

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
check("formal blend reopens", Path(bpy.data.filepath) == BLEND, bpy.app.version_string)
check("formal blend starts with unchanged bytes", sha(BLEND) == blend_hash)
check("formal blend size matches manifest", blend_bytes == MANIFEST["files"]["blend"]["bytes"], blend_bytes)
check("formal blend hash matches manifest", blend_hash == MANIFEST["files"]["blend"]["sha256"], blend_hash)
check("formal blend matches v3 source bytes", blend_hash == source_hash == MANIFEST["source_template"]["sha256"], source_hash)
check("preview hash matches manifest", preview_hash == MANIFEST["files"]["preview"]["sha256"], preview_hash)
check("preview size matches manifest", preview_bytes == MANIFEST["files"]["preview"]["bytes"], preview_bytes)
check("preview matches v3 source preview", preview_hash == source_preview_hash == MANIFEST["source_template"]["preview_sha256"], source_preview_hash)
check("recovery copy matches formal blend", recovery_hash == blend_hash == MANIFEST["files"]["recovery"]["sha256"], recovery_hash)

groups = {group.name for group in bpy.data.node_groups}
check("exactly nine SDS groups", groups == set(GROUPS), sorted(groups))
for group_name in GROUPS:
    group = bpy.data.node_groups.get(group_name)
    expected = MANIFEST["groups"][group_name]["nodes"]
    check(f"{group_name}: node count", group is not None and len(group.nodes) == expected, None if group is None else len(group.nodes))

total_nodes = sum(len(bpy.data.node_groups[name].nodes) for name in GROUPS)
check("group node total matches manifest", total_nodes == MANIFEST["group_node_total"], total_nodes)

common = bpy.data.node_groups["SDS_IMG_Common"]
check("common six outputs", interface_names(common, "OUTPUT") == PBR_OUTPUTS, interface_names(common, "OUTPUT"))
common_inputs = interface_names(common, "INPUT")
required_common_inputs = [*GENERATION_OUTPUTS, "Detail Weight", "Tone Weight", "Roughness Base", "Variation"]
missing_common_inputs = [name for name in required_common_inputs if name not in common_inputs]
check("common generation and control inputs", not missing_common_inputs, missing_common_inputs)

for group_name in GENERATORS:
    group = bpy.data.node_groups[group_name]
    check(f"{group_name}: six channel outputs", interface_names(group, "OUTPUT") == PBR_OUTPUTS, interface_names(group, "OUTPUT"))
    common_nodes = [node for node in group.nodes if node.bl_idname == "ShaderNodeGroup" and node.node_tree == common]
    check(f"{group_name}: one SDS_IMG_Common instance", len(common_nodes) == 1, len(common_nodes))
    if common_nodes:
        missing = [name for name in GENERATION_OUTPUTS if not common_nodes[0].inputs[name].is_linked]
        check(f"{group_name}: generation inputs wired", not missing, missing)
    check(f"{group_name}: no image textures", not [node for node in group.nodes if node.bl_idname == "ShaderNodeTexImage"])

for group_name in TEXTURE_GROUPS:
    group = bpy.data.node_groups[group_name]
    check(f"{group_name}: generation contract", interface_names(group, "OUTPUT") == GENERATION_OUTPUTS, interface_names(group, "OUTPUT"))
    check(f"{group_name}: UV driven", any(node.bl_idname == "ShaderNodeTexCoord" for node in group.nodes))
    output_node = next((node for node in group.nodes if node.bl_idname == "NodeGroupOutput"), None)
    unlinked = [socket.name for socket in output_node.inputs if socket.name and not socket.is_linked] if output_node else ["missing output node"]
    check(f"{group_name}: all generation outputs linked", not unlinked, unlinked)

material_names = {material.name for material in bpy.data.materials if material.name.startswith("SDS_T3_") and material.name in MATERIALS}
check("exactly four production materials", material_names == set(MATERIALS), sorted(material_names))
check("legacy BlanksInRow variants absent", not material_names.intersection({"SDS_T3_BlanksInRow_A", "SDS_T3_BlanksInRow_B"}))
check("single BlanksInRow present", "SDS_T3_BlanksInRow" in material_names)
check("original rust metal present", "SDS_T3_RustMetalWall" in material_names)

for item in MANIFEST["materials"]:
    material = bpy.data.materials.get(item["name"])
    check(f"{item['name']}: material exists", material is not None)
    if material is None:
        continue
    group_nodes = [node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeGroup"]
    check(f"{item['name']}: one generator node", len(group_nodes) == 1 and group_nodes[0].node_tree and group_nodes[0].node_tree.name == item["generator"], [node.node_tree.name if node.node_tree else None for node in group_nodes])
    principled = next((node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    check(f"{item['name']}: Principled present", principled is not None)
    if principled is None:
        continue
    base = principled.inputs["Base Color"].links[0].from_node if principled.inputs["Base Color"].is_linked else None
    check(f"{item['name']}: BaseColor x AO -> Principled", base is not None and base.bl_idname == "ShaderNodeMixRGB" and base.blend_type == "MULTIPLY")
    check(f"{item['name']}: roughness linked", principled.inputs["Roughness"].is_linked)
    check(f"{item['name']}: metallic linked", principled.inputs["Metallic"].is_linked)
    check(f"{item['name']}: normal linked", principled.inputs["Normal"].is_linked)
    check(f"{item['name']}: no image textures", not [node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeTexImage"])

check("no image textures in any SDS group", not any(node.bl_idname == "ShaderNodeTexImage" for name in GROUPS for node in bpy.data.node_groups[name].nodes))

scene = bpy.data.scenes.get("SDS_Texture_Template_v3_Preview")
check("formal preview scene and camera", scene is not None and scene.camera is not None)
check("preview file exists", PREVIEW.is_file(), str(PREVIEW))
boards = [obj for obj in bpy.data.objects if obj.name.startswith("SDS_T3_PROC_")]
check("four preview boards", len(boards) == 4, len(boards))
board_samples = []
if scene and scene.camera and PREVIEW.is_file():
    image = bpy.data.images.load(str(PREVIEW))
    width, height = image.size
    values = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(values)
    rgba = values.reshape((height, width, 4))[..., :3]
    luma = rgba.mean(axis=2)
    check("preview not blank", float(luma.std()) > 0.02, f"mean={luma.mean():.3f} std={luma.std():.3f}")
    check("preview size 1800x760", width == 1800 and height == 760, (width, height))
    for obj in sorted(boards, key=lambda item: item.name):
        camera_space = world_to_camera_view(scene, scene.camera, obj.matrix_world.translation)
        px, py = int(camera_space.x * width), int(camera_space.y * height)
        block = rgba[max(0, py - 8):py + 9, max(0, px - 8):px + 9]
        mean = [round(float(block[..., index].mean()), 4) for index in range(3)]
        board_samples.append({"object": obj.name, "pixel": [px, py], "mean_rgb": mean, "std": round(float(block.std()), 4)})
        check(f"{obj.name}: board visible", sum(mean) > 0.08, mean)
    check("four board samples", len(board_samples) == 4, len(board_samples))
else:
    check("preview sampled", False)

check("README present", (OUT / "README.md").is_file())
check("library manifest present", MANIFEST_PATH.is_file())
check("source evidence present", EVIDENCE_PATH.is_file())
check("source evidence template hash", EVIDENCE["source_template"]["sha256"] == MANIFEST["source_template"]["sha256"], EVIDENCE["source_template"]["sha256"])
provenance = EVIDENCE["material_provenance"]
check("four material provenance records", len(provenance) == 4 and {item["material"] for item in provenance} == set(MATERIALS), [item["material"] for item in provenance])
for item in provenance:
    if item["source"] is None:
        check(f"provenance: {item['material']} is Lab-B original", item["kind"] == "lab-b-original", item["kind"])
        continue
    source = Path(item["source"])
    check(f"provenance source exists: {source.name}", source.is_file(), str(source))
    if source.is_file():
        check(f"provenance hash: {source.name}", sha(source) == item["sha256"], sha(source))

for item in EVIDENCE["source_evidence"]:
    source = Path(item["path"])
    check(f"evidence exists: {source.name}", source.is_file(), str(source))
    if source.is_file():
        check(f"evidence hash: {source.name}", sha(source) == item["sha256"], sha(source))

failures = [item for item in CHECKS if not item["ok"]]
report = {
    "schema": "lab-b.sds-texture-library.verification.v1",
    "blend": str(BLEND),
    "blend_sha256": blend_hash,
    "blend_bytes": blend_bytes,
    "source_template_sha256": source_hash,
    "preview": str(PREVIEW),
    "preview_sha256": preview_hash,
    "preview_bytes": preview_bytes,
    "recovery_sha256": recovery_hash,
    "blender": bpy.app.version_string,
    "passed": not failures,
    "total": len(CHECKS),
    "failed": len(failures),
    "checks": CHECKS,
    "board_samples": board_samples,
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__SDS_LIBRARY_V1_VERIFY__", "PASS" if not failures else "FAIL", len(CHECKS) - len(failures), len(CHECKS))
sys.exit(0 if not failures else 1)
