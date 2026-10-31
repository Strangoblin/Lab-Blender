"""Build SDS-Texture-Library-v2 with a de-duplicated SDS_IMG_Common."""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import bpy

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
ROOT = PROJECT / "Data" / "261018-PCG-Textures"
SOURCE_DIR = ROOT / "SDS-Texture-Library-v1"
SOURCE_BLEND = SOURCE_DIR / "SDS-Texture-Library-v1.blend"
OUT = ROOT / "SDS-Texture-Library-v2"
BLEND_PATH = OUT / "SDS-Texture-Library-v2.blend"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"
V3_PATH = Path(__file__).with_name("build_sds_texture_template_v3.py")


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_v3():
    spec = importlib.util.spec_from_file_location("sds_v3_helpers_for_v2", V3_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clear_nodes(tree):
    while tree.nodes:
        tree.nodes.remove(tree.nodes[0])


def build_optimized_common(tree, v3):
    N = v3.N
    L = v3.L
    M = v3.M
    M3 = v3.M3
    VDOT = v3.VDOT
    vscale = v3.vscale
    mix_color = v3.mix_color
    smooth = v3.smooth

    clear_nodes(tree)
    inp = N(tree, "NodeGroupInput", (-2300, 0))

    # Shared centred signals: each is evaluated once and reused by height, AO and roughness.
    detail_c = M(tree, "SUBTRACT", inp.outputs["Detail Height"], 0.5, (-2000, 500), label="Detail_Centered")
    tone_c = M(tree, "SUBTRACT", inp.outputs["Broad Tone"], 0.5, (-2000, 350), label="Tone_Centered")
    fine_c = M(tree, "SUBTRACT", inp.outputs["Fine Streak"], 0.5, (-2000, 180), label="Fine_Centered")
    cell_c = M(tree, "SUBTRACT", inp.outputs["Cell Random"], 0.5, (-2000, 10), label="Cell_Centered")
    grime_c = M(tree, "SUBTRACT", inp.outputs["Grime Mask"], 0.5, (-2000, -160), label="Grime_Centered")

    face_detail = M(tree, "MULTIPLY", inp.outputs["Face Mask"], inp.outputs["Detail Weight"], (-1800, 500), label="Face_Detail_Weight")
    height = M3(tree, "MULTIPLY_ADD", detail_c, face_detail, inp.outputs["Structure Height"], (-1580, 500), label="Height_Structure_Detail")
    height = M3(tree, "MULTIPLY_ADD", tone_c, inp.outputs["Tone Weight"], height, (-1360, 500))
    height = M3(tree, "MULTIPLY_ADD", inp.outputs["Bevel Lip"], 0.060, height, (-1140, 500), label="Height_Merged")
    height = M(tree, "MAXIMUM", height, 0.0, (-940, 500))
    height = M(tree, "MINIMUM", height, 1.0, (-760, 500), label="Height")

    bump = N(tree, "ShaderNodeBump", (-500, 500), "Shared_Normal")
    bump.inputs["Distance"].default_value = 0.015
    L(tree, height, bump.inputs["Height"])
    L(tree, inp.outputs["Normal Strength"], bump.inputs["Strength"])
    normal = bump.outputs["Normal"]

    dot = VDOT(tree, normal, (0.0, 0.0, 1.0), (-300, 720), "Normal_Dot_Up")
    curv = M(tree, "SUBTRACT", 1.0, dot, (-140, 720))
    curv = smooth(tree, curv, 0.002, 0.075, (20, 720), "Curvature")
    cavity = M(tree, "SUBTRACT", 1.0, smooth(tree, height, 0.52, 0.92, (-560, 250), "Height_Cavity_Ramp"), (-400, 250), label="Height_Cavity")

    # The AO chain is a sequence of affine multiply-adds. Keeping one node per
    # contribution replaces the previous multiply+add pair while preserving the
    # original coefficients and accumulation order.
    ao = M3(tree, "MULTIPLY_ADD", inp.outputs["Seam Mask"], -0.78, 1.0, (-1800, 0), label="AO_Seam_Core")
    ao = M3(tree, "MULTIPLY_ADD", inp.outputs["Seam Soft"], -0.24, ao, (-1600, 0))
    ao = M3(tree, "MULTIPLY_ADD", cavity, -0.12, ao, (-1400, 0))
    ao = M3(tree, "MULTIPLY_ADD", curv, -0.10, ao, (-1200, 0))
    ao = M3(tree, "MULTIPLY_ADD", tone_c, 0.045, ao, (-1000, 0))
    ao = M3(tree, "MULTIPLY_ADD", fine_c, -0.057, ao, (-800, 0))
    ao = M(tree, "MAXIMUM", ao, 0.0, (-600, 0))
    ao = M(tree, "MINIMUM", ao, 1.0, (-450, 0), label="AO_Raw")
    ao = M3(tree, "MULTIPLY_ADD", ao, inp.outputs["AO Strength"], M(tree, "SUBTRACT", 1.0, inp.outputs["AO Strength"], (-600, -220)), (-280, 0), clamp=True, label="AO")

    mix_scale = M3(tree, "MULTIPLY_ADD", inp.outputs["Variation"], 0.62, 0.18, (-1650, 980), label="Palette_Range")
    fac = M3(tree, "MULTIPLY_ADD", inp.outputs["Cell Random"], mix_scale, 0.10, (-1450, 980), clamp=True)
    color = mix_color(tree, fac, inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (-1200, 980), "Cell_Palette")
    brightness = M3(tree, "MULTIPLY_ADD", inp.outputs["Cell Random B"], 0.18, 0.90, (-1500, 840), label="Cell_Brightness")
    color = vscale(tree, color, brightness, (-1000, 980), "Cell_Brightness_Apply")
    tone_f = M(tree, "MULTIPLY", smooth(tree, inp.outputs["Broad Tone"], 0.24, 0.76, (-1500, 720), "Tone_Select"), M3(tree, "MULTIPLY_ADD", inp.outputs["Variation"], 0.55, 0.20, (-1300, 720)), (-1100, 720))
    color = mix_color(tree, tone_f, color, inp.outputs["Color C"], "MIX", (-800, 980), "Broad_Tone_Color")
    grime_f = M(tree, "MULTIPLY", inp.outputs["Grime Mask"], M3(tree, "MULTIPLY_ADD", inp.outputs["Variation"], 0.36, 0.12, (-1100, 620)), (-850, 620))
    color = mix_color(tree, grime_f, color, inp.outputs["Stain Color"], "MIX", (-600, 980), "Grime_Color")
    streak = M3(tree, "MULTIPLY_ADD", inp.outputs["Fine Streak"], 0.22, 0.90, (-900, 480), label="Streak_Brightness")
    color = vscale(tree, color, streak, (-450, 980), "Streak_Brightness_Apply")
    color = mix_color(tree, M(tree, "MULTIPLY", inp.outputs["Bevel Lip"], 0.95, (-500, 760), "Lip_Factor"), color, inp.outputs["Highlight Color"], "MIX", (-250, 980), "Bevel_Highlight")
    color = mix_color(tree, M(tree, "MULTIPLY", inp.outputs["Seam Mask"], 0.92, (-250, 700), "Seam_Factor"), color, inp.outputs["Seam Color"], "MIX", (0, 980), "Seam_Color")
    color = mix_color(tree, 1.0, color, inp.outputs["Tint"], "MULTIPLY", (250, 980), "Tint")

    rough = M3(tree, "MULTIPLY_ADD", cell_c, 0.15, inp.outputs["Roughness Base"], (-1100, 300), label="Rough_Cell")
    rough = M3(tree, "MULTIPLY_ADD", tone_c, 0.15, rough, (-930, 180))
    rough = M3(tree, "MULTIPLY_ADD", fine_c, 0.09, rough, (-760, 60))
    rough = M3(tree, "MULTIPLY_ADD", detail_c, 0.06, rough, (-590, -60))
    rough = M3(tree, "MULTIPLY_ADD", grime_c, 0.06, rough, (-420, -130))
    rough = M3(tree, "MULTIPLY_ADD", inp.outputs["Bevel Lip"], 0.22, rough, (-260, -180))
    rough = M3(tree, "MULTIPLY_ADD", inp.outputs["Seam Mask"], -0.15, rough, (-120, -300))
    rough = M3(tree, "MULTIPLY_ADD", inp.outputs["Seam Soft"], -0.03, rough, (20, -420))
    quant = M(tree, "MULTIPLY", rough, 12.0, (180, -560), label="Rough_Quantize_Scale")
    quant = M(tree, "FLOOR", quant, None, (340, -560))
    quant = M(tree, "DIVIDE", quant, 12.0, (500, -560), label="Rough_Quantized")
    rough = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", quant, rough, (660, -560)), 0.18, rough, (820, -420), label="Rough_Histogram_Blend")
    rough = M(tree, "MAXIMUM", rough, 0.0, (980, -420))
    rough = M(tree, "MINIMUM", rough, 1.0, (1140, -420), label="Roughness")

    out = N(tree, "NodeGroupOutput", (1450, 0))
    L(tree, color, out.inputs["BaseColor"])
    L(tree, height, out.inputs["Height"])
    L(tree, rough, out.inputs["Roughness"])
    L(tree, inp.outputs["Metallic"], out.inputs["Metallic"])
    L(tree, normal, out.inputs["Normal"])
    L(tree, ao, out.inputs["AO"])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    RECOVERY.mkdir(parents=True, exist_ok=True)
    source_hash = sha256(SOURCE_BLEND)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE_BLEND))
    v3 = load_v3()
    common = bpy.data.node_groups["SDS_IMG_Common"]
    before_nodes = len(common.nodes)
    before_links = len(common.links)
    build_optimized_common(common, v3)
    after_nodes = len(common.nodes)
    after_links = len(common.links)

    text = bpy.data.texts.get("SDS_T3_README")
    if text is not None:
        text.clear()
        text.write("SDS-Texture-Library-v2\nCommon post stage de-duplicated; generator contracts unchanged.\n")

    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    blend_hash = sha256(BLEND_PATH)
    recovery = RECOVERY / BLEND_PATH.name
    shutil.copy2(BLEND_PATH, recovery)
    if sha256(recovery) != blend_hash:
        raise RuntimeError("Recovery copy hash mismatch")

    groups = {group.name: len(group.nodes) for group in bpy.data.node_groups if group.name.startswith("SDS_")}
    manifest = {
        "schema": "lab-b.sds-texture-library.build.v2",
        "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_library": str(SOURCE_BLEND),
        "source_sha256": source_hash,
        "output_blend": str(BLEND_PATH),
        "blend_sha256": blend_hash,
        "blend_bytes": BLEND_PATH.stat().st_size,
        "blender": bpy.app.version_string,
        "common": {
            "group": "SDS_IMG_Common",
            "before_nodes": before_nodes,
            "after_nodes": after_nodes,
            "removed_nodes": before_nodes - after_nodes,
            "before_links": before_links,
            "after_links": after_links,
            "optimizations": [
                "shared Detail Height, Broad Tone, Fine Streak, Cell Random and Grime Mask centred signals",
                "removed the reciprocal 0.5 - Fine Streak branch and folded its coefficient into the shared Fine Streak signal",
                "replaced height multiply/add chains with multiply-add fusion where algebraically equivalent",
                "replaced the AO multiply+add pair per contribution with one multiply-add node",
            ],
        },
        "groups": groups,
        "notes": [
            "v1 is preserved unchanged; v2 is a derivative with the same public Common interface.",
            "All material and generator names remain SDS_T3_* and SDS_* for downstream compatibility.",
            "No image textures are sampled by SDS_IMG_Common.",
        ],
    }
    (REPORTS / "build.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__SDS_LIBRARY_V2_BUILT__", BLEND_PATH)
    print("__COMMON_NODE_COUNT__", before_nodes, after_nodes, before_links, after_links)


if __name__ == "__main__":
    main()
