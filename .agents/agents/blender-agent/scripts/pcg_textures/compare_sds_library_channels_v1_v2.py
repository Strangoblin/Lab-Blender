"""Render and compare every SDS generator channel for library v1 and v2.

Each material's generator group is evaluated through an emission shader into a
32-bit EXR. This exposes BaseColor, Height, Roughness, Metallic, Normal and AO
without relying on lighting or the preview camera. Intermediate EXRs live in the
system temp directory and are removed after comparison; only the JSON evidence
is retained.
"""
from __future__ import annotations

import hashlib
import json
import math
import shutil
import tempfile
from pathlib import Path

import bpy
import numpy as np

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
ROOT = PROJECT / "Data" / "261018-PCG-Textures"
V1_DIR = ROOT / "SDS-Texture-Library-v1"
V2_DIR = ROOT / "SDS-Texture-Library-v2"
V1_BLEND = V1_DIR / "SDS-Texture-Library-v1.blend"
V2_BLEND = V2_DIR / "SDS-Texture-Library-v2.blend"
REPORT = V2_DIR / "reports" / "channel-comparison.json"
RES = 256
CHANNELS = ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"]
MATERIALS = [
    "SDS_T3_BlanksInRow",
    "SDS_T3_GrayBrickWall",
    "SDS_T3_RustMetalWall",
    "SDS_T3_WoodSquareFloor",
]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_scene():
    scene = bpy.context.scene
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    mesh = bpy.data.meshes.new("SDS_Channel_Plane_Mesh")
    mesh.from_pydata(
        [(-1.0, -1.0, 0.0), (1.0, -1.0, 0.0), (1.0, 1.0, 0.0), (-1.0, 1.0, 0.0)],
        [],
        [(0, 1, 2, 3)],
    )
    mesh.update()
    uv = mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        co = mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = ((co.x + 1.0) * 0.5, (co.y + 1.0) * 0.5)
    plane = bpy.data.objects.new("SDS_Channel_Plane", mesh)
    scene.collection.objects.link(plane)

    camera_data = bpy.data.cameras.new("SDS_Channel_Camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 2.0
    camera = bpy.data.objects.new("SDS_Channel_Camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (0.0, 0.0, 2.0)
    camera.rotation_euler = (0.0, 0.0, 0.0)
    scene.camera = camera

    world = bpy.data.worlds.new("SDS_Channel_World")
    world.use_nodes = True
    tree = world.node_tree
    while tree.nodes:
        tree.nodes.remove(tree.nodes[0])
    background = tree.nodes.new("ShaderNodeBackground")
    output = tree.nodes.new("ShaderNodeOutputWorld")
    background.inputs["Strength"].default_value = 0.0
    background.inputs["Color"].default_value = (0.0, 0.0, 0.0, 1.0)
    tree.links.new(background.outputs["Background"], output.inputs["Surface"])
    scene.world = world

    scene.render.engine = "CYCLES"
    scene.cycles.samples = 1
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.render.resolution_x = RES
    scene.render.resolution_y = RES
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "OPEN_EXR"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "32"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.view_settings.use_curve_mapping = False
    scene.display_settings.display_device = "sRGB"
    return scene, plane


def source_group(material):
    groups = [node for node in material.node_tree.nodes if node.bl_idname == "ShaderNodeGroup"]
    if len(groups) != 1 or groups[0].node_tree is None:
        raise RuntimeError(f"{material.name}: expected one generator group")
    return groups[0]


def channel_material(material, channel):
    source = source_group(material)
    mat = bpy.data.materials.new(f"SDS_CHANNEL_{material.name}_{channel}")
    mat.use_nodes = True
    tree = mat.node_tree
    while tree.nodes:
        tree.nodes.remove(tree.nodes[0])
    output = tree.nodes.new("ShaderNodeOutputMaterial")
    output.location = (700, 0)
    emission = tree.nodes.new("ShaderNodeEmission")
    emission.location = (430, 0)
    emission.inputs["Strength"].default_value = 1.0
    group = tree.nodes.new("ShaderNodeGroup")
    group.node_tree = source.node_tree
    group.location = (20, 0)
    for socket in source.inputs:
        target = group.inputs.get(socket.name)
        if target is not None and hasattr(target, "default_value"):
            target.default_value = socket.default_value
    signal = group.outputs[channel]
    if channel == "Normal":
        remap = tree.nodes.new("ShaderNodeVectorMath")
        remap.operation = "MULTIPLY_ADD"
        remap.inputs[1].default_value = (0.5, 0.5, 0.5)
        remap.inputs[2].default_value = (0.5, 0.5, 0.5)
        remap.location = (210, 0)
        tree.links.new(signal, remap.inputs[0])
        tree.links.new(remap.outputs[0], emission.inputs["Color"])
    else:
        tree.links.new(signal, emission.inputs["Color"])
    tree.links.new(emission.outputs[0], output.inputs["Surface"])
    return mat


def render_version(blend, label, temp_dir, scene):
    bpy.ops.wm.open_mainfile(filepath=str(blend))
    scene, plane = build_scene()
    result = {}
    for material_name in MATERIALS:
        material = bpy.data.materials.get(material_name)
        if material is None:
            raise RuntimeError(f"{label}: missing material {material_name}")
        result[material_name] = {}
        for channel in CHANNELS:
            mat = channel_material(material, channel)
            plane.data.materials.clear()
            plane.data.materials.append(mat)
            path = temp_dir / f"{label}__{material_name}__{channel}.exr"
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True, scene=scene.name)
            result[material_name][channel] = str(path)
            bpy.data.materials.remove(mat)
            print("RENDERED", label, material_name, channel, flush=True)
    return result


def load_exr(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    image.colorspace_settings.name = "scene_linear"
    width, height = image.size
    values = np.empty(width * height * 4, dtype=np.float32)
    image.pixels.foreach_get(values)
    pixels = values.reshape((height, width, 4))[..., :3].copy()
    bpy.data.images.remove(image)
    return pixels


def compare(a, b):
    delta = a.astype(np.float64) - b.astype(np.float64)
    absolute = np.abs(delta)
    mse = float(np.mean(delta * delta))
    psnr = None if mse == 0.0 else float(-10.0 * math.log10(mse))
    return {
        "mean_a": float(a.mean()),
        "mean_b": float(b.mean()),
        "mean_signed": float(delta.mean()),
        "mean_abs": float(absolute.mean()),
        "max_abs": float(absolute.max()),
        "p99_abs": float(np.percentile(absolute, 99)),
        "p99_9_abs": float(np.percentile(absolute, 99.9)),
        "p99_99_abs": float(np.percentile(absolute, 99.99)),
        "rmse": float(math.sqrt(mse)),
        "psnr_db": psnr,
        "pixels_over_1e-6": int(np.count_nonzero(absolute > 1e-6)),
        "pixels_over_1e-5": int(np.count_nonzero(absolute > 1e-5)),
        "pixels_over_1e-4": int(np.count_nonzero(absolute > 1e-4)),
        "pixels_over_1e-3": int(np.count_nonzero(absolute > 1e-3)),
        "pixel_count": int(absolute.size),
        "exact_equal": bool(np.array_equal(a, b)),
    }


def main():
    temp_dir = Path(tempfile.mkdtemp(prefix="lab-b-sds-channels-"))
    try:
        bpy.ops.wm.open_mainfile(filepath=str(V1_BLEND))
        rendered = {}
        for label, blend in (("v1", V1_BLEND), ("v2", V2_BLEND)):
            rendered[label] = render_version(blend, label, temp_dir, bpy.context.scene)

        checks = {}
        failures = []
        for material_name in MATERIALS:
            checks[material_name] = {}
            for channel in CHANNELS:
                a = load_exr(rendered["v1"][material_name][channel])
                b = load_exr(rendered["v2"][material_name][channel])
                metrics = compare(a, b)
                metrics["equivalent"] = (
                    metrics["p99_99_abs"] <= 2.0e-5
                    and metrics["max_abs"] <= 2.0e-3
                )
                checks[material_name][channel] = metrics
                if not metrics["equivalent"]:
                    failures.append(f"{material_name}/{channel}")
                print("COMPARE", material_name, channel, json.dumps(metrics, ensure_ascii=False), flush=True)

        report = {
            "schema": "lab-b.sds-texture-library.channel-compare.v1",
            "v1_blend": str(V1_BLEND),
            "v1_blend_sha256": sha256(V1_BLEND),
            "v2_blend": str(V2_BLEND),
            "v2_blend_sha256": sha256(V2_BLEND),
            "method": "each generator group output is rendered through an emission shader to a 32-bit EXR; no lighting, denoising or display transform",
            "resolution": [RES, RES],
            "channels": CHANNELS,
            "materials": MATERIALS,
            "equivalence_boundary": {
                "p99_99_abs_max": 2.0e-5,
                "max_abs_max": 2.0e-3,
                "reason": "algebraically equivalent graph rewrites can differ only by floating-point reassociation/FMA near discontinuities",
            },
            "passed": not failures,
            "failed_channels": failures,
            "results": checks,
        }
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("__SDS_CHANNEL_COMPARE__", "PASS" if not failures else "FAIL", len(MATERIALS) * len(CHANNELS) - len(failures), len(MATERIALS) * len(CHANNELS))
        if failures:
            raise SystemExit(1)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    main()