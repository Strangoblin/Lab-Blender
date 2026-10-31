"""Inspect face material-role semantics for the Georgian terrace case."""
import json
from collections import Counter, defaultdict
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
BLEND = PROJECT / "Data" / "261006-PCG" / "261006-PCG.blend"
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library" / "reports" / "building-role-audit.json"
TARGET = "PCG_Modular_release.12 Georgian Raised-entry Terrace [Fixed size]"
ATTRS = (
    "b3_material_role", "b3_slot", "b3_host_kind", "b3_host_valid",
    "b3_surface_addition", "b3_surface_slot", "b3_surface_variant",
    "b3_box_slot", "b3_box_active", "pcg2_role", "pcg_core_material_role",
    "material_index",
)


def read(attribute, index):
    raw = attribute.data[index].value
    if hasattr(raw, "__len__") and not isinstance(raw, str):
        return [round(float(v), 5) for v in raw]
    return raw.item() if hasattr(raw, "item") else raw


bpy.ops.wm.open_mainfile(filepath=str(BLEND))
obj = bpy.data.objects[TARGET]
depsgraph = bpy.context.evaluated_depsgraph_get()
evaluated = obj.evaluated_get(depsgraph)
mesh = evaluated.to_mesh()
face_attrs = {
    name: mesh.attributes[name]
    for name in ATTRS
    if name in mesh.attributes and mesh.attributes[name].domain == "FACE"
}
groups = defaultdict(lambda: {"faces": 0, "area": 0.0, "z": [1e9, -1e9], "centers": []})
index_counts = Counter()
for poly in mesh.polygons:
    signature = {"material_index": poly.material_index}
    for name, attribute in face_attrs.items():
        if name != "material_index":
            signature[name] = read(attribute, poly.index)
    key = json.dumps(signature, sort_keys=True)
    item = groups[key]
    item["faces"] += 1
    item["area"] += poly.area
    center = obj.matrix_world @ poly.center
    item["z"][0] = min(item["z"][0], center.z)
    item["z"][1] = max(item["z"][1], center.z)
    if len(item["centers"]) < 3:
        item["centers"].append([round(v, 3) for v in center])
    index_counts[poly.material_index] += 1

rows = []
for key, item in sorted(groups.items(), key=lambda pair: -pair[1]["faces"]):
    rows.append({
        **json.loads(key),
        "faces": item["faces"],
        "area": round(item["area"], 3),
        "z": [round(v, 3) for v in item["z"]],
        "centers": item["centers"],
    })

report = {
    "schema": "lab-b.pcg-texture-case.role-audit.v1",
    "blend": str(BLEND),
    "target": TARGET,
    "matrix_world": [[round(float(v), 5) for v in row] for row in obj.matrix_world],
    "dimensions": [round(float(v), 5) for v in obj.dimensions],
    "vertices": len(mesh.vertices),
    "polygons": len(mesh.polygons),
    "attributes": [
        {"name": a.name, "domain": a.domain, "data_type": a.data_type}
        for a in mesh.attributes
    ],
    "object_material_slots": [s.material.name if s.material else None for s in obj.material_slots],
    "mesh_materials": [m.name if m else None for m in mesh.materials],
    "material_index_counts": {str(k): v for k, v in sorted(index_counts.items())},
    "combinations": rows,
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
evaluated.to_mesh_clear()
print("__BUILDING_ROLE_AUDIT__", OUT)
print("INDEX_COUNTS", report["material_index_counts"])
for row in rows:
    print("ROLE", row)
