"""Read-only duplicate audit for SDS_IMG_Common in the formal v1 library."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
DEFAULT_BLEND = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library-v1" / "SDS-Texture-Library-v1.blend"
DEFAULT_REPORT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Library-v1" / "reports" / "common-duplicate-audit.json"


def option(name, default):
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return args[args.index(name) + 1] if name in args else default


BLEND = Path(option("--blend", str(DEFAULT_BLEND))).resolve()
REPORT = Path(option("--report", str(DEFAULT_REPORT))).resolve()
REPORT.parent.mkdir(parents=True, exist_ok=True)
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


bpy.ops.wm.open_mainfile(filepath=str(BLEND))
tree = bpy.data.node_groups["SDS_IMG_Common"]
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

duplicate_groups = []
for digest, nodes in sorted(by_digest.items(), key=lambda item: (-len(item[1]), item[1][0].name)):
    if len(nodes) < 2:
        continue
    duplicate_groups.append(
        {
            "fingerprint": digest,
            "count": len(nodes),
            "nodes": [
                {
                    "name": node.name,
                    "label": node.label,
                    "type": node.bl_idname,
                    "operation": getattr(node, "operation", None),
                    "location": [round(float(value), 2) for value in node.location],
                    "inputs": [
                        {
                            "socket": socket.identifier,
                            "source": f"{socket.links[0].from_node.name}:{socket.links[0].from_socket.identifier}" if socket.is_linked else None,
                            "default": None if socket.is_linked or not hasattr(socket, "default_value") else scalar(socket.default_value),
                        }
                        for socket in node.inputs
                    ],
                }
                for node in nodes
            ],
        }
    )

type_counts = Counter(node.bl_idname for node in tree.nodes)
report = {
    "schema": "lab-b.sds-common.duplicate-audit.v1",
    "blend": str(BLEND),
    "group": tree.name,
    "node_count": len(tree.nodes),
    "link_count": len(tree.links),
    "node_types": dict(sorted(type_counts.items())),
    "duplicate_group_count": len(duplicate_groups),
    "removable_node_count": sum(group["count"] - 1 for group in duplicate_groups),
    "duplicate_groups": duplicate_groups,
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__COMMON_NODES__", len(tree.nodes), "LINKS", len(tree.links))
print("__DUPLICATE_GROUPS__", len(duplicate_groups), "REMOVABLE", report["removable_node_count"])
for group in duplicate_groups:
    print("DUP", group["count"], [(node["label"], node["name"], node["operation"]) for node in group["nodes"]])
