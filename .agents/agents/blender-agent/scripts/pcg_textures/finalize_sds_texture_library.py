"""Write the formal manifest and source evidence for the SDS texture library."""
from __future__ import annotations

import datetime
import hashlib
import json
import shutil
import struct
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
ROOT = PROJECT / "Data" / "261018-PCG-Textures"
OUT = ROOT / "SDS-Texture-Library"
BLEND = OUT / "SDS-Texture-Library.blend"
RECOVERY = OUT / "recovery" / "SDS-Texture-Library.blend"
REPORTS = OUT / "reports"
BUILDING_SOURCE = PROJECT / "Data" / "261006-PCG" / "261006-PCG.blend"
ARCHIVE = ROOT / "archives"
V1 = ARCHIVE / "SDS-Texture-Library-v1"
V2 = ARCHIVE / "SDS-Texture-Library-v2"
INHERITED_REPORTS = [
    "common-duplicate-audit.json",
    "channel-comparison.json",
    "v1-v2-comparison.json",
    "benchmark-v1.json",
    "benchmark-v2.json",
]


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def relative(path):
    return str(Path(path).resolve().relative_to(PROJECT.resolve())).replace(chr(92), "/")


def file_entry(path):
    path = Path(path)
    return {"path": relative(path), "bytes": path.stat().st_size, "sha256": sha256(path)}


def png_entry(path, width=None, height=None):
    data = Path(path).read_bytes()[:33]
    actual_width, actual_height = struct.unpack(">II", data[16:24])
    if width is not None and (actual_width, actual_height) != (width, height):
        raise RuntimeError(f"Unexpected PNG dimensions for {path}: {actual_width}x{actual_height}")
    return {**file_entry(path), "width": actual_width, "height": actual_height, "bit_depth": data[24], "color_type": data[25]}


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    for name in INHERITED_REPORTS:
        source = V2 / "reports" / name
        if source.is_file():
            shutil.copy2(source, REPORTS / name)

    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    build = json.loads((REPORTS / "build.json").read_text(encoding="utf-8"))
    renders = json.loads((REPORTS / "renders.json").read_text(encoding="utf-8"))
    case = bpy.data.objects["SDS_Case_Georgian_Terrace"]
    scene = bpy.data.scenes["SDS_Building_Case"]
    groups = {
        group.name: {"nodes": len(group.nodes), "links": len(group.links)}
        for group in bpy.data.node_groups
        if group.name.startswith("SDS_")
    }
    material_names = sorted(material.name for material in bpy.data.materials if material.name.startswith("SDS_"))
    material_map = json.loads(case["sds_material_map"])
    case_materials = [material.name for material in case.data.materials]
    preview_paths = {
        "texture_library": OUT / "previews" / "SDS-Texture-Library.png",
        "building_case": OUT / "previews" / "SDS-Building-Case.png",
        "building_case_detail": OUT / "previews" / "SDS-Building-Case-Detail.png",
    }
    render_by_path = {Path(item["path"]): item for item in renders["renders"]}
    previews = {}
    for key, path in preview_paths.items():
        expected = render_by_path[path]
        previews[key] = png_entry(path, expected["width"], expected["height"])
        previews[key]["scene"] = expected["scene"]
        previews[key]["camera"] = expected["camera"]
    archives = {}
    for name, directory, blend_name in (
        ("v1", V1, "SDS-Texture-Library-v1.blend"),
        ("v2", V2, "SDS-Texture-Library-v2.blend"),
    ):
        current = directory / blend_name
        archives[name] = {
            "original_path": relative(ROOT / directory.name / blend_name),
            "archive_path": relative(ARCHIVE / directory.name / blend_name),
            "bytes": current.stat().st_size,
            "sha256": sha256(current),
        }
    evidence = {}
    for name in INHERITED_REPORTS:
        path = REPORTS / name
        if path.is_file():
            evidence[name] = file_entry(path)
    manifest = {
        "schema": "lab-b.sds-texture-library.final.v1",
        "created": now(),
        "formal_entry": relative(BLEND),
        "formal_entry_only": True,
        "blender": bpy.app.version_string,
        "files": {
            "blend": file_entry(BLEND),
            "recovery": file_entry(RECOVERY),
            "build_report": file_entry(REPORTS / "build.json"),
            "render_report": file_entry(REPORTS / "renders.json"),
            "building_case_report": file_entry(REPORTS / "building-case.json"),
            "previews": previews,
        },
        "groups": groups,
        "group_node_total": sum(item["nodes"] for item in groups.values()),
        "materials": material_names,
        "scenes": sorted(scene.name for scene in bpy.data.scenes),
        "building_case": {
            "scene": scene.name,
            "object": case.name,
            "source_object": case["sds_source_object"],
            "vertices": len(case.data.vertices),
            "polygons": len(case.data.polygons),
            "modifiers": [modifier.name for modifier in case.modifiers],
            "uv_layers": [layer.name for layer in case.data.uv_layers],
            "uv_tile_m": case["sds_uv_tile_m"],
            "material_slots": case_materials,
            "material_roles": build["case_scene"]["material_roles"],
            "material_map": material_map,
            "material_index_distribution": build["case"]["material_index_distribution"],
            "camera": "SDS_Case_Camera",
            "detail_camera": "SDS_Case_Detail_Camera",
        },
        "sources": {
            "building_source": file_entry(BUILDING_SOURCE),
            "archived_baselines": archives,
        },
        "evidence": evidence,
    }
    (REPORTS / "library.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    source_evidence = {
        "schema": "lab-b.sds-texture-library.source-evidence.v1",
        "created": now(),
        "formal": file_entry(BLEND),
        "source_library": build["source_library"],
        "building_source": {**file_entry(BUILDING_SOURCE), "unchanged": sha256(BUILDING_SOURCE) == "02aa7efb2576216c9f9521e3ee856e7c2b05ee02d5241aba2470751280af3acd"},
        "archived_baselines": archives,
        "common_contract": {"nodes": 63, "links": 107, "shared_generators": 4, "image_textures": False},
        "inherited_evidence": evidence,
        "notes": [
            "The formal library derives from the deduplicated v2 Common implementation.",
            "The four original materials and nine SDS groups retain their public names and contracts.",
            "The Georgian terrace is a static evaluated copy and does not modify the PCG source blend.",
            "v1 and v2 are archived as historical baselines; only one formal entry remains.",
        ],
    }
    (REPORTS / "source-evidence.json").write_text(json.dumps(source_evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__SDS_MANIFEST_WRITTEN__", REPORTS / "library.json")


if __name__ == "__main__":
    main()
