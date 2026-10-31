"""Independent verification of the SDS restoration .blend.

Opens the saved library in a fresh Blender session, walks the shader graphs,
checks image colour spaces, relative paths, hashes, the recovery copy and the
preview scene.  Writes reports/verification.json.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import bpy

PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1"
BLEND = OUT / "SDS-Restoration-v1.blend"
REPORT = OUT / "reports" / "verification.json"
MANIFEST = json.loads((OUT / "reports" / "build.json").read_text(encoding="utf-8"))

CHECKS: list[dict] = []


def check(name: str, ok: bool, detail=None) -> None:
    CHECKS.append({"check": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name, "" if detail is None else detail, flush=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def linked(node, socket_name):
    socket = node.inputs.get(socket_name)
    if socket is None or not socket.is_linked:
        return None
    return socket.links[0].from_node


def image_of(node):
    return node.image if node is not None and node.bl_idname == "ShaderNodeTexImage" else None


def find_node(tree, bl_idname, label=None):
    for node in tree.nodes:
        if node.bl_idname == bl_idname and (label is None or node.label == label):
            return node
    return None


def trace_to_image(node, depth=0):
    if node is None or depth > 6:
        return None
    image = image_of(node)
    if image is not None:
        return image
    for socket in node.inputs:
        if socket.is_linked:
            found = trace_to_image(socket.links[0].from_node, depth + 1)
            if found is not None:
                return found
    return None


def main() -> int:
    if not BLEND.is_file():
        print("FAIL blend file missing", flush=True)
        return 1

    main_hash = sha256(BLEND)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    check("blend reopens in Blender", Path(bpy.data.filepath) == BLEND, bpy.app.version_string)
    check("blend hash unchanged on open", sha256(BLEND) == main_hash)

    expected_materials = [item["name"] for item in MANIFEST["materials"]]
    actual_materials = {mat.name for mat in bpy.data.materials}
    check(
        "all 8 SDS materials exist",
        set(expected_materials) <= actual_materials,
        sorted(actual_materials & set(expected_materials)),
    )

    expected_groups = [name + "_NodeGroup" for name in expected_materials]
    actual_groups = {group.name for group in bpy.data.node_groups}
    check("all node groups exist", set(expected_groups) <= actual_groups, sorted(actual_groups))

    param_names = [
        "Scale",
        "Rotation",
        "Normal Strength",
        "Height Strength",
        "Roughness Scale",
        "AO Strength",
        "Tint",
        "Flip Green",
    ]

    for item in MANIFEST["materials"]:
        name = item["name"]
        mat = bpy.data.materials.get(name)
        if mat is None:
            check(f"{name}: material present", False)
            continue
        group_node = find_node(mat.node_tree, "ShaderNodeGroup")
        check(f"{name}: uses shader node group", group_node is not None and group_node.node_tree is not None)
        if group_node is None or group_node.node_tree is None:
            continue
        tree = group_node.node_tree
        output = find_node(mat.node_tree, "ShaderNodeOutputMaterial")
        check(
            f"{name}: group feeds Material Output",
            output is not None
            and output.inputs["Surface"].is_linked
            and output.inputs["Surface"].links[0].from_node == group_node,
        )

        interface_inputs = {
            entry.name: entry
            for entry in tree.interface.items_tree
            if entry.item_type == "SOCKET" and entry.in_out == "INPUT"
        }
        check(f"{name}: exposes 8 parameters", set(param_names) <= set(interface_inputs), sorted(interface_inputs))
        flip_entry = interface_inputs.get("Flip Green")
        expected_flip = bool(item["normal"]["flip_g"])
        check(
            f"{name}: Flip Green default matches manifest",
            flip_entry is not None and bool(flip_entry.default_value) == expected_flip,
            None if flip_entry is None else bool(flip_entry.default_value),
        )

        bsdf = find_node(tree, "ShaderNodeBsdfPrincipled")
        check(f"{name}: Principled BSDF present", bsdf is not None)
        if bsdf is None:
            continue

        base_node = linked(bsdf, "Base Color")
        ao_node = linked(base_node, "Color2") if base_node is not None else None
        tint_node = linked(base_node, "Color1") if base_node is not None else None
        base_image = image_of(linked(tint_node, "Color1")) if tint_node is not None else None
        ao_image = image_of(ao_node) or trace_to_image(ao_node)
        check(
            f"{name}: base colour from basecolor map through tint",
            base_image is not None
            and ("basecolor" in base_image.name.lower())
            and base_image.colorspace_settings.name == "sRGB",
            None if base_image is None else (base_image.name, base_image.colorspace_settings.name),
        )
        check(
            f"{name}: AO map multiplied into base colour",
            ao_image is not None and ao_image.name.lower().endswith("_ao"),
            None if ao_image is None else ao_image.name,
        )

        rough_image = trace_to_image(linked(bsdf, "Roughness"))
        check(
            f"{name}: roughness map wired",
            rough_image is not None
            and "roughness" in rough_image.name.lower()
            and rough_image.colorspace_settings.name == "Non-Color",
            None if rough_image is None else rough_image.name,
        )
        metal_image = trace_to_image(linked(bsdf, "Metallic"))
        check(
            f"{name}: metallic map wired",
            metal_image is not None
            and "metallic" in metal_image.name.lower()
            and metal_image.colorspace_settings.name == "Non-Color",
            None if metal_image is None else metal_image.name,
        )

        bump = linked(bsdf, "Normal")
        check(f"{name}: Bump feeds Principled Normal", bump is not None and bump.bl_idname == "ShaderNodeBump")
        normal_map = linked(bump, "Normal") if bump is not None else None
        check(
            f"{name}: Normal Map feeds Bump",
            normal_map is not None and normal_map.bl_idname == "ShaderNodeNormalMap",
        )
        height_image = trace_to_image(linked(bump, "Height")) if bump is not None else None
        check(
            f"{name}: height map wired into Bump",
            height_image is not None
            and "height" in height_image.name.lower()
            and height_image.colorspace_settings.name == "Non-Color",
            None if height_image is None else height_image.name,
        )
        normal_image = trace_to_image(linked(normal_map, "Color")) if normal_map is not None else None
        check(
            f"{name}: normal map wired into Normal Map",
            normal_image is not None
            and "normal" in normal_image.name.lower()
            and normal_image.colorspace_settings.name == "Non-Color",
            None if normal_image is None else normal_image.name,
        )
        green = normal_map.inputs["Color"].links[0].from_node if normal_map is not None else None
        green_inputs = {s.name for s in green.inputs} if green is not None else set()
        check(
            f"{name}: Flip Green drives a reconstructable green channel",
            green is not None and green.bl_idname == "ShaderNodeCombineColor" and "Green" in green_inputs,
        )
        strength = bump.inputs.get("Strength") if bump is not None else None
        check(
            f"{name}: Height Strength linked to Bump",
            strength is not None and strength.is_linked,
        )
        nstrength = normal_map.inputs.get("Strength") if normal_map is not None else None
        check(
            f"{name}: Normal Strength linked to Normal Map",
            nstrength is not None and nstrength.is_linked,
        )

    # Images: relative paths, hashes, colour spaces, no PCG assets.
    images = [image for image in bpy.data.images if image.name.startswith("SDS_")]
    check("SDS image datablocks present", len(images) >= 10, len(images))
    absolute_paths = [image.filepath for image in images if not image.filepath.startswith("//")]
    check("all SDS images use relative paths", not absolute_paths, absolute_paths[:5])

    manifest_dest = {}
    for item in MANIFEST["materials"]:
        manifest_dest[Path(item["basecolor"]["destination"]).name] = item["basecolor"]["sha256"]
        for record in item["maps"].values():
            manifest_dest[Path(record["destination"]).name] = record["sha256"]

    missing = []
    bad_hash = []
    bad_space = []
    for image in images:
        resolved = Path(bpy.path.abspath(image.filepath))
        if not resolved.is_file():
            missing.append(str(resolved))
            continue
        expected = manifest_dest.get(resolved.name)
        if expected is None or sha256(resolved) != expected:
            bad_hash.append(resolved.name)
        wants_srgb = "basecolor" in resolved.name.lower()
        actual_space = image.colorspace_settings.name
        if (wants_srgb and actual_space != "sRGB") or (not wants_srgb and actual_space != "Non-Color"):
            bad_space.append((resolved.name, actual_space))
    check("every referenced texture exists", not missing, missing[:5])
    check("every texture hash matches the manifest", not bad_hash, bad_hash[:5])
    check("colour spaces are correct", not bad_space, bad_space[:5])

    pcg_leaks = [
        image.filepath
        for image in images
        if "261018-PCG-Plants" in image.filepath or "261006-PCG" in image.filepath
    ]
    check("no plant/building PCG assets referenced", not pcg_leaks, pcg_leaks[:5])

    changed_sources = [
        entry["source"]
        for entry in MANIFEST["copied_maps"]
        if not Path(entry["source"]).is_file() or sha256(Path(entry["source"])) != entry["sha256"]
    ]
    check("SDS source files unchanged since build", not changed_sources, changed_sources[:5])

    recovery = OUT / "recovery" / BLEND.name
    check(
        "recovery copy matches published blend",
        recovery.is_file() and sha256(recovery) == main_hash == MANIFEST["recovery"]["sha256"],
        None if not recovery.is_file() else sha256(recovery),
    )

    preview_objects = [obj for obj in bpy.data.objects if obj.name.startswith("PREVIEW_")]
    check("8 preview material boards", len(preview_objects) == 8, len(preview_objects))
    scene = bpy.data.scenes.get("SDS_Restoration_Preview")
    check("preview scene present with camera", scene is not None and scene.camera is not None)
    lights = [obj for obj in bpy.data.objects if obj.type == "LIGHT"]
    check("three preview lights", len(lights) == 3, len(lights))
    check("preview engine is EEVEE", scene is not None and scene.render.engine == "BLENDER_EEVEE", None if scene is None else scene.render.engine)
    check("readme text datablock present", bpy.data.texts.get("SDS_Restoration_README") is not None)

    failures = [item for item in CHECKS if not item["ok"]]
    report = {
        "schema": "lab-b.sds-restoration.verification.v1",
        "blend": str(BLEND),
        "blend_sha256": main_hash,
        "blender": bpy.app.version_string,
        "passed": not failures,
        "total": len(CHECKS),
        "failed": len(failures),
        "checks": CHECKS,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__SDS_VERIFY__", "PASS" if not failures else "FAIL", len(CHECKS) - len(failures), len(CHECKS), flush=True)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())