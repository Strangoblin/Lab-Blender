"""Verify SD-Reference-Expansion-v1: structure, wiring, references, preview and recovery."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "261019-SD-Reference-Expansion"
BLEND = OUT / "SD-Reference-Expansion-v1.blend"
REPORT = OUT / "reports" / "verification.json"
MANIFEST = json.loads((OUT / "reports" / "build.json").read_text(encoding="utf-8"))
SOURCES = json.loads((OUT / "references" / "sources.json").read_text(encoding="utf-8"))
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

expected = [m["name"] for m in MANIFEST["materials"]]
have = {m.name for m in bpy.data.materials}
check("8 reference materials", len(expected) == 8 and set(expected) <= have, sorted(have & set(expected)))

required_groups = {m["generator"] for m in MANIFEST["materials"]}
groups = {g.name for g in bpy.data.node_groups}
check("8 generator groups", len(required_groups) == 8 and required_groups <= groups, sorted(required_groups))

required_outputs = ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"]
for group in bpy.data.node_groups:
    if group.name not in required_groups:
        continue
    outs = [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"]
    check(f"{group.name}: six channel outputs", outs == required_outputs, outs)
    out_node = next((n for n in group.nodes if n.bl_idname == "NodeGroupOutput"), None)
    check(f"{group.name}: group output node", out_node is not None)
    if out_node is not None:
        linked_outputs = [name for name in required_outputs if out_node.inputs[name].is_linked]
        check(f"{group.name}: all outputs wired", linked_outputs == required_outputs, linked_outputs)
    images = [n for n in group.nodes if n.bl_idname == "ShaderNodeTexImage"]
    check(f"{group.name}: no image texture nodes", not images, len(images))
    texcoord = [n for n in group.nodes if n.bl_idname == "ShaderNodeTexCoord"]
    check(f"{group.name}: UV driven", bool(texcoord), len(texcoord))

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
    kind = mat.get("ref_kind")
    expected_kind = "substance-designer" if item["name"].startswith("SDS_") else "blender-native"
    check(f"{item['name']}: source kind", kind == expected_kind, kind)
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

file_images = [img for img in bpy.data.images if img.source == "FILE"]
check("blend has no external image datablocks", not file_images, [img.name for img in file_images])

boards = [o for o in bpy.data.objects if o.name.startswith("PROC_")]
check("8 preview boards", len(boards) == 8, len(boards))
scene = bpy.data.scenes.get("SD_Reference_Expansion_Preview")
check("preview scene and camera", scene is not None and scene.camera is not None)

png = OUT / "previews" / "SD-Reference-Expansion-v1.png"
check("preview file exists", png.is_file(), str(png))
img = bpy.data.images.load(str(png))
w, h = img.size
values = np.empty(len(img.pixels), dtype=np.float32)
img.pixels.foreach_get(values)
rgba = values.reshape((h, w, 4))[..., :3]
luma = rgba.mean(axis=2)
check("preview not blank", float(luma.std()) > 0.02, f"mean={luma.mean():.3f} std={luma.std():.3f}")
check("preview width 2000", w == 2000, w)
check("preview height 1200", h == 1200, h)

samples = []
for obj in sorted(boards, key=lambda item: item.name):
    co = world_to_camera_view(scene, scene.camera, obj.matrix_world.translation)
    px, py = int(co.x * w), int(co.y * h)
    block = rgba[max(0, py - 8):py + 9, max(0, px - 8):px + 9]
    mean = [round(float(block[..., i].mean()), 4) for i in range(3)]
    samples.append({"object": obj.name, "pixel": [px, py], "mean_rgb": mean, "std": round(float(block.std()), 4)})
    check(f"{obj.name}: board visible", sum(mean) > 0.08, mean)

recovery = OUT / "recovery" / BLEND.name
check("recovery copy matches", recovery.is_file() and sha(recovery) == main_hash == MANIFEST["recovery"]["sha256"])

check("source registry has 9 entries", len(SOURCES["sources"]) == 9, len(SOURCES["sources"]))
check("8 reference sources have local files", sum(1 for item in SOURCES["sources"] if item["available"]) == 8)
source_ok = True
source_bad = []
for item in SOURCES["sources"]:
    for file in item["files"]:
        path = OUT / file["path"]
        if not path.is_file() or sha(path) != file["sha256"]:
            source_ok = False
            source_bad.append(file["path"])
check("reference file hashes match", source_ok, source_bad[:5])
check("SD reference images present", all((OUT / p).is_file() for p in [
    "references/sd/plaster_render.jpg",
    "references/sd/rust_node_graph.jpg",
    "references/sd/cloth_generator.jpg",
    "references/sd/old_tiles.jpg",
]))
check("CC0 PBR reference sets present", all((OUT / p).is_dir() for p in [
    "references/flat/Plaster001",
    "references/flat/Metal063",
    "references/flat/Fabric085",
    "references/flat/Tiles141",
]))

failures = [c for c in checks if not c["ok"]]
report = {
    "schema": "lab-b.sd-reference-expansion.verification.v1",
    "blend": str(BLEND),
    "blend_sha256": main_hash,
    "blender": bpy.app.version_string,
    "passed": not failures,
    "total": len(checks),
    "failed": len(failures),
    "checks": checks,
    "board_samples": samples,
    "source_count": len(SOURCES["sources"]),
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__SD_REFERENCE_EXPANSION_VERIFY__", "PASS" if not failures else "FAIL", len(checks) - len(failures), len(checks))
sys.exit(0 if not failures else 1)
