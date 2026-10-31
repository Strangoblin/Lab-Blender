"""Independently verify SDS-Texture-Library-v2 in a fresh Blender process."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
ROOT = PROJECT / "Data" / "261018-PCG-Textures"
V1_DIR = ROOT / "SDS-Texture-Library-v1"
OUT = ROOT / "SDS-Texture-Library-v2"
V1_BLEND = V1_DIR / "SDS-Texture-Library-v1.blend"
V1_PREVIEW = V1_DIR / "previews" / "SDS-Texture-Library-v1.png"
BLEND = OUT / "SDS-Texture-Library-v2.blend"
PREVIEW = OUT / "previews" / "SDS-Texture-Library-v2.png"
RECOVERY = OUT / "recovery" / "SDS-Texture-Library-v2.blend"
REPORT = OUT / "reports" / "verification.json"
MANIFEST_PATH = OUT / "reports" / "library.json"
EVIDENCE_PATH = OUT / "reports" / "source-evidence.json"
BUILD_PATH = OUT / "reports" / "build.json"
AUDIT_PATH = OUT / "reports" / "common-duplicate-audit.json"
PREVIEW_COMPARE_PATH = OUT / "reports" / "v1-v2-comparison.json"
CHANNEL_COMPARE_PATH = OUT / "reports" / "channel-comparison.json"
BENCH_V1_PATH = OUT / "reports" / "benchmark-v1.json"
BENCH_V2_PATH = OUT / "reports" / "benchmark-v2.json"

MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
EVIDENCE = json.loads(EVIDENCE_PATH.read_text(encoding="utf-8"))
BUILD = json.loads(BUILD_PATH.read_text(encoding="utf-8"))
AUDIT = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
PREVIEW_COMPARE = json.loads(PREVIEW_COMPARE_PATH.read_text(encoding="utf-8"))
CHANNEL_COMPARE = json.loads(CHANNEL_COMPARE_PATH.read_text(encoding="utf-8"))
BENCH_V1 = json.loads(BENCH_V1_PATH.read_text(encoding="utf-8"))
BENCH_V2 = json.loads(BENCH_V2_PATH.read_text(encoding="utf-8"))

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
ATTRS = (
    "operation",
    "blend_type",
    "use_clamp",
    "clamp_factor",
    "clamp_result",
    "interpolation_type",
    "data_type",
    "factor_mode",
    "noise_dimensions",
    "feature",
    "distribution",
    "invert",
    "normalize",
    "weight_method",
)


def check(name, ok, detail=None):
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, "" if detail is None else str(detail))


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scalar(value):
    if hasattr(value, "__len__") and not isinstance(value, str):
        return [round(float(item), 8) for item in value]
    if isinstance(value, (bool, int, str)):
        return value
    return round(float(value), 8)


def socket_signature(socket):
    return {
        "name": socket.name,
        "item_type": socket.item_type,
        "in_out": socket.in_out,
        "socket_type": socket.socket_type,
        "description": socket.description,
        "default": scalar(socket.default_value) if hasattr(socket, "default_value") else None,
        "min": scalar(socket.min_value) if hasattr(socket, "min_value") else None,
        "max": scalar(socket.max_value) if hasattr(socket, "max_value") else None,
        "subtype": getattr(socket, "subtype", None),
    }


def interface_signature(group):
    return [
        socket_signature(socket)
        for socket in group.interface.items_tree
        if socket.item_type == "SOCKET"
    ]


def interface_names(group, direction):
    return [
        socket.name
        for socket in group.interface.items_tree
        if socket.item_type == "SOCKET" and socket.in_out == direction
    ]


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
        digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
        memo[node.name] = digest
        return digest

    by_digest = defaultdict(list)
    for node in tree.nodes:
        if node.bl_idname in {"NodeGroupInput", "NodeGroupOutput", "NodeFrame", "NodeReroute"}:
            continue
        by_digest[fingerprint(node)].append(node)
    groups = [nodes for nodes in by_digest.values() if len(nodes) > 1]
    return {
        "duplicate_group_count": len(groups),
        "removable_node_count": sum(len(nodes) - 1 for nodes in groups),
        "duplicate_nodes": [[node.label or node.name for node in nodes] for nodes in groups],
    }


# ---------------------------------------------------------------------------
# Capture v1 public interfaces before opening v2.
# ---------------------------------------------------------------------------
v1_hash = sha(V1_BLEND)
v1_preview_hash = sha(V1_PREVIEW)
v1_bytes = V1_BLEND.stat().st_size
baseline = MANIFEST["baseline"]
check("v1 baseline bytes unchanged", v1_bytes == 221956, v1_bytes)
check("v1 baseline hash unchanged", v1_hash == baseline["sha256"] == BUILD["source_sha256"], v1_hash)
check("v1 baseline preview hash unchanged", v1_preview_hash == baseline["preview_sha256"], v1_preview_hash)

bpy.ops.wm.open_mainfile(filepath=str(V1_BLEND))
check("v1 baseline reopens", Path(bpy.data.filepath) == V1_BLEND, bpy.app.version_string)
v1_interfaces = {name: interface_signature(bpy.data.node_groups[name]) for name in GROUPS}
v1_common_inputs = interface_names(bpy.data.node_groups["SDS_IMG_Common"], "INPUT")
v1_common_outputs = interface_names(bpy.data.node_groups["SDS_IMG_Common"], "OUTPUT")
v1_group_counts = {name: len(bpy.data.node_groups[name].nodes) for name in GROUPS}

# ---------------------------------------------------------------------------
# Verify v2.
# ---------------------------------------------------------------------------
blend_hash = sha(BLEND)
blend_bytes = BLEND.stat().st_size
preview_hash = sha(PREVIEW)
preview_bytes = PREVIEW.stat().st_size
recovery_hash = sha(RECOVERY)
recovery_bytes = RECOVERY.stat().st_size
check("v2 blend hash matches manifest", blend_hash == MANIFEST["files"]["blend"]["sha256"], blend_hash)
check("v2 blend size matches manifest", blend_bytes == MANIFEST["files"]["blend"]["bytes"], blend_bytes)
check("v2 preview hash matches manifest", preview_hash == MANIFEST["files"]["preview"]["sha256"], preview_hash)
check("v2 preview size matches manifest", preview_bytes == MANIFEST["files"]["preview"]["bytes"], preview_bytes)
check("v2 recovery hash matches manifest", recovery_hash == MANIFEST["files"]["recovery"]["sha256"], recovery_hash)
check("v2 recovery size matches manifest", recovery_bytes == MANIFEST["files"]["recovery"]["bytes"], recovery_bytes)

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
check("v2 blend reopens", Path(bpy.data.filepath) == BLEND, bpy.app.version_string)
check("v2 blend starts with unchanged bytes", sha(BLEND) == blend_hash, sha(BLEND))
check("v2 recovery copy matches blend", recovery_hash == blend_hash, recovery_hash)

groups = sorted(group.name for group in bpy.data.node_groups if group.name.startswith("SDS_"))
check("exactly nine SDS groups", groups == sorted(GROUPS), groups)
for group_name in GROUPS:
    group = bpy.data.node_groups.get(group_name)
    expected = MANIFEST["groups"][group_name]["nodes"]
    check(f"{group_name}: node count", group is not None and len(group.nodes) == expected, None if group is None else len(group.nodes))
    if group is not None:
        check(f"{group_name}: public interface identical to v1", interface_signature(group) == v1_interfaces[group_name])

total_nodes = sum(len(bpy.data.node_groups[name].nodes) for name in GROUPS)
check("group node total is 503", total_nodes == 503 == MANIFEST["group_node_total"], total_nodes)

common = bpy.data.node_groups["SDS_IMG_Common"]
check("common node count is 63", len(common.nodes) == 63, len(common.nodes))
check("common link count is 107", len(common.links) == 107, len(common.links))
check("common six outputs", interface_names(common, "OUTPUT") == PBR_OUTPUTS, interface_names(common, "OUTPUT"))
check("common input count is 26", len(interface_names(common, "INPUT")) == 26, len(interface_names(common, "INPUT")))
check("common outputs identical to v1", interface_names(common, "OUTPUT") == v1_common_outputs)
check("common inputs identical to v1", interface_names(common, "INPUT") == v1_common_inputs)
missing_common_inputs = [name for name in [*GENERATION_OUTPUTS, "Detail Weight", "Tone Weight", "Roughness Base", "Variation"] if name not in interface_names(common, "INPUT")]
check("common generation and control inputs", not missing_common_inputs, missing_common_inputs)
duplicates = duplicate_audit(common)
check("common exact duplicate groups is 0", duplicates["duplicate_group_count"] == 0, duplicates)
check("common removable duplicate nodes is 0", duplicates["removable_node_count"] == 0, duplicates)
check("common has no image texture nodes", not [node for node in common.nodes if node.bl_idname == "ShaderNodeTexImage"])
check("stored duplicate audit matches fresh audit", AUDIT["node_count"] == 63 and AUDIT["link_count"] == 107 and AUDIT["duplicate_group_count"] == duplicates["duplicate_group_count"] and AUDIT["removable_node_count"] == duplicates["removable_node_count"], {"stored": AUDIT, "fresh": duplicates})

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

material_names = {material.name for material in bpy.data.materials if material.name in MATERIALS}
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
check("v2 preview scene and camera", scene is not None and scene.camera is not None)
check("v2 preview file exists", PREVIEW.is_file(), str(PREVIEW))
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
check("build report present", BUILD_PATH.is_file())
check("common duplicate audit present", AUDIT_PATH.is_file())
check("preview comparison present", PREVIEW_COMPARE_PATH.is_file())
check("channel comparison present", CHANNEL_COMPARE_PATH.is_file())

check("build source hash matches v1", BUILD["source_sha256"] == baseline["sha256"], BUILD["source_sha256"])
check("build output hash matches blend", BUILD["blend_sha256"] == blend_hash, BUILD["blend_sha256"])
check("build common reduction is 79 -> 63", BUILD["common"]["before_nodes"] == 79 and BUILD["common"]["after_nodes"] == 63, BUILD["common"])
check("build common link reduction is 124 -> 107", BUILD["common"]["before_links"] == 124 and BUILD["common"]["after_links"] == 107, BUILD["common"])
check("build group node total is 503", sum(BUILD["groups"].values()) == 503, sum(BUILD["groups"].values()))

check("duplicate audit reports zero duplicates", AUDIT["duplicate_group_count"] == 0 and AUDIT["removable_node_count"] == 0, AUDIT)
check("preview comparison did not exceed 1/255", PREVIEW_COMPARE["whole_image"]["pixels_over_1_255"] == 0, PREVIEW_COMPARE["whole_image"])
check("preview comparison mean is negligible", PREVIEW_COMPARE["whole_image"]["mean_abs"] < 1e-7, PREVIEW_COMPARE["whole_image"]["mean_abs"])
check("channel comparison passed 24/24", CHANNEL_COMPARE["passed"] is True and not CHANNEL_COMPARE["failed_channels"], CHANNEL_COMPARE["failed_channels"])
channel_entries = [
    CHANNEL_COMPARE["results"][material][channel]
    for material in CHANNEL_COMPARE["materials"]
    for channel in CHANNEL_COMPARE["channels"]
]
check("channel comparison has 24 entries", len(channel_entries) == 24, len(channel_entries))
check("all channels are equivalent", all(entry["equivalent"] for entry in channel_entries), [entry["equivalent"] for entry in channel_entries])
check("channel comparison overall max below 1e-5", max(entry["max_abs"] for entry in channel_entries) < 1e-5, max(entry["max_abs"] for entry in channel_entries))
check("BaseColor/Roughness/Metallic exact", all(entry["exact_equal"] for material in CHANNEL_COMPARE["materials"] for channel in ("BaseColor", "Roughness", "Metallic") for entry in [CHANNEL_COMPARE["results"][material][channel]]))
check("benchmark v1 labels and nodes", BENCH_V1["label"] == "v1" and BENCH_V1["common_nodes"] == 79 and BENCH_V1["common_links"] == 124, BENCH_V1)
check("benchmark v2 labels and nodes", BENCH_V2["label"] == "v2" and BENCH_V2["common_nodes"] == 63 and BENCH_V2["common_links"] == 107, BENCH_V2)

check("source evidence baseline hash", EVIDENCE["baseline"]["blend_sha256"] == baseline["sha256"], EVIDENCE["baseline"]["blend_sha256"])
check("source evidence baseline preview hash", EVIDENCE["baseline"]["preview_sha256"] == baseline["preview_sha256"], EVIDENCE["baseline"]["preview_sha256"])
check("source evidence v1 verification hash", EVIDENCE["sources"]["v1_verification"]["sha256"] == sha(V1_DIR / "reports" / "verification.json"), EVIDENCE["sources"]["v1_verification"]["sha256"])
check("source evidence v1 source evidence hash", EVIDENCE["sources"]["v1_source_evidence"]["sha256"] == sha(V1_DIR / "reports" / "source-evidence.json"), EVIDENCE["sources"]["v1_source_evidence"]["sha256"])
check("source evidence library manifest hash", EVIDENCE["sources"]["v2_library_manifest"]["sha256"] == sha(MANIFEST_PATH), EVIDENCE["sources"]["v2_library_manifest"]["sha256"])
for item in EVIDENCE["evidence"]:
    source = Path(item["path"])
    check(f"evidence exists: {source.name}", source.is_file(), str(source))
    if source.is_file():
        check(f"evidence size: {source.name}", source.stat().st_size == item["bytes"], source.stat().st_size)
        check(f"evidence hash: {source.name}", sha(source) == item["sha256"], sha(source))

failures = [item for item in CHECKS if not item["ok"]]
report = {
    "schema": "lab-b.sds-texture-library.verification.v2",
    "blend": str(BLEND),
    "blend_sha256": blend_hash,
    "blend_bytes": blend_bytes,
    "baseline_blend": str(V1_BLEND),
    "baseline_blend_sha256": v1_hash,
    "preview": str(PREVIEW),
    "preview_sha256": preview_hash,
    "preview_bytes": preview_bytes,
    "recovery_sha256": recovery_hash,
    "blender": bpy.app.version_string,
    "passed": not failures,
    "total": len(CHECKS),
    "failed": len(failures),
    "checks": CHECKS,
    "common": {
        "nodes": len(common.nodes),
        "links": len(common.links),
        "exact_duplicate_groups": duplicates["duplicate_group_count"],
        "removable_duplicate_nodes": duplicates["removable_node_count"],
        "interface_identical_to_v1": interface_signature(common) == v1_interfaces["SDS_IMG_Common"],
    },
    "group_node_total": total_nodes,
    "board_samples": board_samples,
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__SDS_LIBRARY_V2_VERIFY__", "PASS" if not failures else "FAIL", len(CHECKS) - len(failures), len(CHECKS))
sys.exit(0 if not failures else 1)