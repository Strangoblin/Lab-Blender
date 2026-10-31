"""Inspect the Georgian terrace modifier's material sockets and palette."""
import json
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
BLEND = PROJECT / "Data" / "261006-PCG" / "261006-PCG.blend"
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library" / "reports" / "building-modifier-audit.json"
TARGET = "PCG_Modular_release.12 Georgian Raised-entry Terrace [Fixed size]"

bpy.ops.wm.open_mainfile(filepath=str(BLEND))
obj = bpy.data.objects[TARGET]
modifier = obj.modifiers["Registered modular building"]
group = modifier.node_group


def value(item):
    candidate = getattr(item, "default_value", None)
    if hasattr(candidate, "name"):
        return candidate.name
    try:
        return list(candidate)
    except (TypeError, ValueError):
        pass
    return candidate


report = {
    "object": obj.name,
    "node_group": group.name,
    "interface": [
        {
            "name": item.name,
            "identifier": item.identifier,
            "in_out": item.in_out,
            "socket_type": item.socket_type,
            "default": value(item),
        }
        for item in group.interface.items_tree
        if item.item_type == "SOCKET"
    ],
    "candidate_materials": sorted(
        material.name
        for material in bpy.data.materials
        if any(token in material.name.lower() for token in ("georgian", "br_h", "terrace", "raised_", "raised-", "b3_", "b3"))
    ),
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__BUILDING_MODIFIER_AUDIT__", OUT)
print("GROUP", group.name)
for row in report["interface"]:
    if row["socket_type"] == "NodeSocketMaterial":
        print("MATERIAL_SOCKET", row)
print("MATERIALS", report["candidate_materials"])
