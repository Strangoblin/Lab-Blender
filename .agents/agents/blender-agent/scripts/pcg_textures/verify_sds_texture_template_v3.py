"""Verify SDS-Texture-Template-v3 structure, shared post stage, wiring and files.""" 
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Template-v3"
BLEND = OUT / "SDS-Texture-Template-v3.blend"
REPORT = OUT / "reports" / "verification.json"
MANIFEST = json.loads((OUT / "reports" / "build.json").read_text(encoding="utf-8"))
EXPECTED_COUNT = len(MANIFEST["materials"])
checks = []


def check(name, ok, detail=None):
    checks.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, "" if detail is None else str(detail))


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def linked(node, name):
    socket = node.inputs.get(name)
    return socket.links[0].from_node if socket and socket.is_linked else None


main_hash = sha(BLEND)
bpy.ops.wm.open_mainfile(filepath=str(BLEND))
check("blend reopens", Path(bpy.data.filepath) == BLEND, bpy.app.version_string)
check("blend hash unchanged", sha(BLEND) == main_hash)

required_groups = {"SDS_IMG_Common", "SDS_Tex_BlanksInRow", "SDS_Tex_GrayBrickWall", "SDS_Tex_WoodSquareFloor", "SDS_Tex_RustMetalWall", "SDS_Gen_BlanksInRow", "SDS_Gen_GrayBrickWall", "SDS_Gen_WoodSquareFloor", "SDS_Gen_RustMetalWall"}
groups = {g.name for g in bpy.data.node_groups}
check("nine v3 groups present", required_groups <= groups and len(required_groups) == 9, sorted(required_groups & groups))
materials = {m.name for m in bpy.data.materials}
check("legacy BlanksInRow variants absent", "SDS_T3_BlanksInRow_A" not in materials and "SDS_T3_BlanksInRow_B" not in materials, sorted(materials & {"SDS_T3_BlanksInRow_A", "SDS_T3_BlanksInRow_B"}))
check("single BlanksInRow material present", "SDS_T3_BlanksInRow" in materials)

common = bpy.data.node_groups["SDS_IMG_Common"]
common_outputs = [s.name for s in common.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"]
check("common six outputs", common_outputs == ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"], common_outputs)
common_inputs = [s.name for s in common.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "INPUT"]
for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask", "Detail Weight", "Tone Weight", "Roughness Base", "Variation"):
    check(f"common input: {name}", name in common_inputs)

for group_name in ("SDS_Gen_BlanksInRow", "SDS_Gen_RustMetalWall", "SDS_Gen_GrayBrickWall", "SDS_Gen_WoodSquareFloor"):
    group = bpy.data.node_groups[group_name]
    outs = [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"]
    check(f"{group_name}: six channel outputs", outs == ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"], outs)
    common_nodes = [n for n in group.nodes if n.bl_idname == "ShaderNodeGroup" and n.node_tree == common]
    check(f"{group_name}: uses SDS_IMG_Common", len(common_nodes) == 1, len(common_nodes))
    if common_nodes:
        missing = [s.name for s in common_nodes[0].inputs if s.name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask") and not s.is_linked]
        check(f"{group_name}: common generation inputs wired", not missing, missing)
    images = [n for n in group.nodes if n.bl_idname == "ShaderNodeTexImage"]
    check(f"{group_name}: no image textures", not images, len(images))

for group_name in ("SDS_Tex_BlanksInRow", "SDS_Tex_RustMetalWall", "SDS_Tex_GrayBrickWall", "SDS_Tex_WoodSquareFloor"):
    group = bpy.data.node_groups[group_name]
    outs = [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"]
    expected = ["Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"]
    check(f"{group_name}: generation contract", outs == expected, outs)
    texcoord = [n for n in group.nodes if n.bl_idname == "ShaderNodeTexCoord"]
    check(f"{group_name}: UV driven", bool(texcoord), len(texcoord))
    out_node = next((n for n in group.nodes if n.bl_idname == "NodeGroupOutput"), None)
    named_inputs = [s for s in out_node.inputs if s.name] if out_node else []
    check(f"{group_name}: all outputs linked", out_node is not None and all(s.is_linked for s in named_inputs), [s.name for s in named_inputs if not s.is_linked] if out_node else None)

expected_materials = [m["name"] for m in MANIFEST["materials"]]
have_materials = {m.name for m in bpy.data.materials}
check("four template materials", len(expected_materials) == EXPECTED_COUNT and set(expected_materials) <= have_materials, sorted(have_materials & set(expected_materials)))
check("rust metal material present", "SDS_T3_RustMetalWall" in have_materials)
for item in MANIFEST["materials"]:
    mat = bpy.data.materials.get(item["name"])
    if mat is None:
        continue
    gn = next((n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeGroup"), None)
    check(f"{item['name']}: generator node", gn is not None and gn.node_tree is not None and gn.node_tree.name == item["generator"])
    p = next((n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
    check(f"{item['name']}: Principled present", p is not None)
    if p is None:
        continue
    ao = linked(p, "Base Color")
    check(f"{item['name']}: BaseColor x AO -> Principled", ao is not None and ao.bl_idname == "ShaderNodeMixRGB" and ao.blend_type == "MULTIPLY")
    check(f"{item['name']}: roughness linked", p.inputs["Roughness"].is_linked)
    check(f"{item['name']}: metallic linked", p.inputs["Metallic"].is_linked)
    check(f"{item['name']}: normal linked", p.inputs["Normal"].is_linked)
    imgs = [n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeTexImage"]
    check(f"{item['name']}: no image inputs", not imgs)
    if gn is not None:
        wrong = []
        for key, value in item["params"].items():
            socket = gn.inputs.get(key)
            if socket is None:
                wrong.append((key, "missing"))
                continue
            current = socket.default_value
            if isinstance(value, (tuple, list)):
                if any(abs(float(a) - float(b)) > 1e-5 for a, b in zip(current, value)):
                    wrong.append((key, tuple(current)))
            elif abs(float(current) - float(value)) > 1e-5:
                wrong.append((key, current))
        check(f"{item['name']}: parameters match manifest", not wrong, wrong[:3])

brick = next((item for item in MANIFEST["materials"] if item["name"] == "SDS_T3_GrayBrickWall"), None)
if brick is not None:
    spread = max(max(brick["params"][key][:3]) - min(brick["params"][key][:3]) for key in ("Color A", "Color B", "Color C"))
    check("gray brick palette is neutral", spread <= 0.03, round(spread, 5))

boards = [o for o in bpy.data.objects if o.name.startswith("SDS_T3_PROC_")]
check("four preview boards", len(boards) == EXPECTED_COUNT, len(boards))
scene = bpy.data.scenes.get("SDS_Texture_Template_v3_Preview")
check("preview scene and camera", scene is not None and scene.camera is not None)
png = OUT / "previews" / "SDS-Texture-Template-v3.png"
check("preview exists", png.is_file(), str(png))
if png.is_file():
    img = bpy.data.images.load(str(png))
    w, h = img.size
    values = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(values)
    rgba = values.reshape((h, w, 4))[..., :3]
    luma = rgba.mean(axis=2)
    check("preview not blank", float(luma.std()) > 0.02, f"mean={luma.mean():.3f} std={luma.std():.3f}")
    check("preview size 1800x760", w == 1800 and h == 760, (w, h))
    samples = []
    if scene and scene.camera:
        for obj in sorted(boards, key=lambda item: item.name):
            co = world_to_camera_view(scene, scene.camera, obj.matrix_world.translation)
            px, py = int(co.x * w), int(co.y * h)
            block = rgba[max(0, py - 8):py + 9, max(0, px - 8):px + 9]
            mean = [round(float(block[..., i].mean()), 4) for i in range(3)]
            samples.append({"object": obj.name, "pixel": [px, py], "mean_rgb": mean, "std": round(float(block.std()), 4)})
            check(f"{obj.name}: board visible", sum(mean) > 0.08, mean)
    check("four board samples", len(samples) == EXPECTED_COUNT, len(samples))
else:
    samples = []

recovery = OUT / "recovery" / BLEND.name
check("recovery copy matches", recovery.is_file() and sha(recovery) == main_hash == MANIFEST["recovery"]["sha256"])
ref_lib = Path(MANIFEST["reference_library"])
check("reference library moved under PCG textures", ref_lib.is_dir() and (ref_lib / "SD-Reference-Expansion-v1.blend").is_file(), str(ref_lib))
check("old ungrouped reference path absent", not (PROJECT / "Data" / "261019-SD-Reference-Expansion").exists())
check("references sources manifest present", (ref_lib / "references" / "sources.json").is_file())
for item in MANIFEST["materials"]:
    if item["source"].startswith("Lab-B procedural original"):
        check(f"source provenance: {item['name']}", "no SDS source graph" in item["source"], item["source"])
    else:
        source = item["source"].split(" (")[0]
        check(f"source path exists: {Path(source).name}", Path(source).exists(), source)

failures = [c for c in checks if not c["ok"]]
report = {
    "schema": "lab-b.sds-texture-template.verification.v3",
    "blend": str(BLEND),
    "blend_sha256": main_hash,
    "blender": bpy.app.version_string,
    "passed": not failures,
    "total": len(checks),
    "failed": len(failures),
    "checks": checks,
    "board_samples": samples,
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__SDS_T3_VERIFY__", "PASS" if not failures else "FAIL", len(checks) - len(failures), len(checks))
sys.exit(0 if not failures else 1)
