"""Verify SDS-Procedural-v2: structure, parameters, wiring, preview and recovery."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v2"
BLEND = OUT / "SDS-Procedural-v2.blend"
REPORT = OUT / "reports" / "verification.json"
MANIFEST = json.loads((OUT / "reports" / "build.json").read_text(encoding="utf-8"))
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
check("8 procedural materials", len(expected) == 8 and set(expected) <= have, sorted(have & set(expected)))
groups = {g.name for g in bpy.data.node_groups}
required = {"SDS_Gen_Brick", "SDS_Gen_WoodPlanks", "SDS_Gen_Blanks", "SDS_Gen_Fur", "SDS_Gen_Feather"}
check("5 generator groups", required <= groups, sorted(groups))

for group in bpy.data.node_groups:
    if group.name.startswith("SDS_Gen_"):
        outs = [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"]
        check(f"{group.name}: six channel outputs", outs == ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"], outs)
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

birds = [bpy.data.materials[n].get("sds_source_graph") for n in ("SDS_P_Bird_Blue", "SDS_P_Bird_Orange", "SDS_P_Bird_White")]
check("three distinct bird sources", len(set(birds)) == 3, birds)
colors = []
for name in ("SDS_P_Bird_Blue", "SDS_P_Bird_Orange", "SDS_P_Bird_White"):
    mat = bpy.data.materials[name]
    gn = next(n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeGroup")
    colors.append(tuple(gn.inputs["Tip Color"].default_value))
check("three distinct bird palettes", len({tuple(round(v, 4) for v in c) for c in colors}) == 3, colors)

boards = [o for o in bpy.data.objects if o.name.startswith("PROC_")]
check("8 preview boards", len(boards) == 8, len(boards))
scene = bpy.data.scenes.get("SDS_Procedural_Preview")
check("preview scene and camera", scene is not None and scene.camera is not None)

png = OUT / "previews" / "SDS-Procedural-v2.png"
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

failures = [c for c in checks if not c["ok"]]
report = {
    "schema": "lab-b.sds-procedural.verification.v2",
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
print("__SDS_PROC_V2_VERIFY__", "PASS" if not failures else "FAIL", len(checks) - len(failures), len(checks))
sys.exit(0 if not failures else 1)

