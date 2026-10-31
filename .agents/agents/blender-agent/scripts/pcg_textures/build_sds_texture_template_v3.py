"""Build SDS-Texture-Template-v3: split texture generation from shared image refinement.

The template keeps the material-specific structure in ``SDS_Tex_*`` groups and
routes their masks/detail signals through one ``SDS_IMG_Common`` group.  This is
a procedural ShaderNode reconstruction, not a pixel-for-pixel SDS emulation.
"""
from __future__ import annotations

import datetime
import hashlib
import importlib.util
import json
import math
import shutil
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Template-v3"
BLEND_PATH = OUT / "SDS-Texture-Template-v3.blend"
PREVIEWS = OUT / "previews"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"

V1_PATH = Path(__file__).with_name("build_sds_procedural.py")
spec = importlib.util.spec_from_file_location("sds_v1_for_v3", V1_PATH)
v1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v1)

N = v1.N
L = v1.L
add_float = v1.add_float
add_color = v1.add_color
add_output = v1.add_output
new_group = v1.new_group
mix_color = v1.mix_color
smooth_legacy = v1.smooth


def M(tree, op, a, b=None, loc=(0, 0), clamp=False, label=None):
    if isinstance(clamp, str):
        label = label or clamp
        clamp = False
    node = N(tree, "ShaderNodeMath", loc, label)
    node.operation = op
    node.use_clamp = clamp
    for index, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (int, float)):
            node.inputs[index].default_value = float(value)
        else:
            L(tree, value, node.inputs[index])
    return node.outputs[0]


def M3(tree, op, a, b, c, loc=(0, 0), clamp=False, label=None):
    if isinstance(clamp, str):
        label = label or clamp
        clamp = False
    node = N(tree, "ShaderNodeMath", loc, label)
    node.operation = op
    node.use_clamp = clamp
    for index, value in enumerate((a, b, c)):
        if value is None:
            continue
        if isinstance(value, (int, float)):
            node.inputs[index].default_value = float(value)
        else:
            L(tree, value, node.inputs[index])
    return node.outputs[0]


def VM(tree, op, a, b=None, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeVectorMath", loc, label)
    node.operation = op
    for index, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (tuple, list)):
            node.inputs[index].default_value = value
        else:
            L(tree, value, node.inputs[index])
    return node.outputs["Vector"]


def VDOT(tree, a, b, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeVectorMath", loc, label)
    node.operation = "DOT_PRODUCT"
    if isinstance(a, (tuple, list)):
        node.inputs[0].default_value = a
    else:
        L(tree, a, node.inputs[0])
    if isinstance(b, (tuple, list)):
        node.inputs[1].default_value = b
    else:
        L(tree, b, node.inputs[1])
    return node.outputs["Value"]


def vscale(tree, vector, scale, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeVectorMath", loc, label)
    node.operation = "SCALE"
    L(tree, vector, node.inputs["Vector"])
    if isinstance(scale, (int, float)):
        node.inputs["Scale"].default_value = float(scale)
    else:
        L(tree, scale, node.inputs["Scale"])
    return node.outputs["Vector"]


def map_range_node(tree, value, lo, hi, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeMapRange", loc, label)
    node.interpolation_type = "SMOOTHSTEP"
    if isinstance(value, (int, float)):
        node.inputs["Value"].default_value = float(value)
    else:
        L(tree, value, node.inputs["Value"])
    for name, bound in (("From Min", lo), ("From Max", hi)):
        if isinstance(bound, (int, float)):
            node.inputs[name].default_value = float(bound)
        else:
            L(tree, bound, node.inputs[name])
    node.inputs["To Min"].default_value = 0.0
    node.inputs["To Max"].default_value = 1.0
    return node.outputs["Result"]


def smooth(tree, value, lo, hi, loc=(0, 0), label=None):
    return map_range_node(tree, value, lo, hi, loc, label)


def noise_fac(tree, vector, scale, detail=6.0, roughness=0.6, distortion=0.0, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeTexNoise", loc, label)
    if vector is not None:
        L(tree, vector, node.inputs["Vector"])
    for name, value in (("Scale", scale), ("Detail", detail), ("Roughness", roughness), ("Distortion", distortion)):
        if isinstance(value, (int, float)):
            node.inputs[name].default_value = float(value)
        else:
            L(tree, value, node.inputs[name])
    node.inputs["Lacunarity"].default_value = 2.0
    return node.outputs["Fac"]


def white_noise(tree, vector, loc=(0, 0), label=None, w=0.0):
    node = N(tree, "ShaderNodeTexWhiteNoise", loc, label)
    node.noise_dimensions = "4D"
    L(tree, vector, node.inputs["Vector"])
    node.inputs["W"].default_value = float(w)
    return node.outputs["Value"]


def mapped_uv(tree, inp, loc=(-2100, 260)):
    _, mapping = v1.uv_mapping(tree)
    scale_xyz = N(tree, "ShaderNodeCombineXYZ", (loc[0] + 30, loc[1]))
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["X"])
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["Y"])
    scale_xyz.inputs["Z"].default_value = 1.0
    L(tree, scale_xyz.outputs["Vector"], mapping.inputs["Scale"])
    rot_xyz = N(tree, "ShaderNodeCombineXYZ", (loc[0] + 30, loc[1] - 150))
    L(tree, inp.outputs["Rotation"], rot_xyz.inputs["Z"])
    L(tree, rot_xyz.outputs["Vector"], mapping.inputs["Rotation"])
    return mapping.outputs["Vector"]


def row_random(tree, row, seed, loc=(0, 0), label=None, offset=0.0):
    comb = N(tree, "ShaderNodeCombineXYZ", loc, label)
    L(tree, row, comb.inputs["X"])
    L(tree, seed, comb.inputs["Y"])
    comb.inputs["Z"].default_value = 0.0
    return white_noise(tree, comb.outputs["Vector"], (loc[0] + 180, loc[1]), label, offset)


def edge_masks(tree, edge, gap, bevel, loc=(0, 0), label=""):
    face = smooth(tree, edge, gap, M(tree, "ADD", gap, bevel, (loc[0] + 100, loc[1] + 120), label="Face_Ramp_End"), (loc[0] + 250, loc[1] + 100), label or "Face")
    q = M(tree, "MULTIPLY", bevel, 0.18, (loc[0] + 100, loc[1] - 100), label="Gap_Core_Width")
    core_end = M(tree, "ADD", gap, q, (loc[0] + 250, loc[1] - 100))
    seam_core = M(tree, "SUBTRACT", 1.0, smooth(tree, edge, gap, core_end, (loc[0] + 400, loc[1] - 100), "Seam_Core_Ramp"), (loc[0] + 550, loc[1] - 100))
    soft_end = M(tree, "ADD", gap, M(tree, "MULTIPLY", bevel, 0.72, (loc[0] + 100, loc[1] - 220)), (loc[0] + 250, loc[1] - 220))
    seam_soft = M(tree, "SUBTRACT", 1.0, smooth(tree, edge, gap, soft_end, (loc[0] + 400, loc[1] - 220), "Seam_Soft_Ramp"), (loc[0] + 550, loc[1] - 220))
    lip_a = M(tree, "ADD", gap, M(tree, "MULTIPLY", bevel, 0.08, (loc[0] + 100, loc[1] + 280)), (loc[0] + 250, loc[1] + 280))
    lip_b = M(tree, "ADD", gap, M(tree, "MULTIPLY", bevel, 0.42, (loc[0] + 100, loc[1] + 360)), (loc[0] + 250, loc[1] + 360))
    lip_c = M(tree, "ADD", gap, M(tree, "MULTIPLY", bevel, 0.98, (loc[0] + 100, loc[1] + 440)), (loc[0] + 250, loc[1] + 440))
    lip_up = smooth(tree, edge, lip_a, lip_b, (loc[0] + 400, loc[1] + 330), "Lip_Up")
    lip_dn = M(tree, "SUBTRACT", 1.0, smooth(tree, edge, lip_b, lip_c, (loc[0] + 400, loc[1] + 430), "Lip_Down"), (loc[0] + 550, loc[1] + 430))
    lip = M(tree, "MULTIPLY", lip_up, lip_dn, (loc[0] + 700, loc[1] + 380), label="Bevel_Lip")
    return face, seam_core, seam_soft, lip


# ---------------------------------------------------------------------------
# Shared image refinement
# ---------------------------------------------------------------------------

def build_common():
    tree = new_group("SDS_IMG_Common", "Shared post-generation image refinement: height merge, cavity/AO, quantized roughness, palette, tint and normal.")
    add_float(tree, "Structure Height", 0.55, 0.0, 1.0, "Material-specific structural height.")
    add_float(tree, "Detail Height", 0.50, 0.0, 1.0, "Material-specific surface detail, centred around 0.5.")
    add_float(tree, "Edge Distance", 0.05, 0.0, 1.0, "Distance to the nearest seam.")
    add_float(tree, "Face Mask", 1.0, 0.0, 1.0, "One on the open face.")
    add_float(tree, "Seam Mask", 0.0, 0.0, 1.0, "One in the narrow gap or cavity.")
    add_float(tree, "Seam Soft", 0.0, 0.0, 1.0, "Wider seam/shoulder mask.")
    add_float(tree, "Bevel Lip", 0.0, 0.0, 1.0, "Highlight band produced by the bevel.")
    add_float(tree, "Cell Random", 0.5, 0.0, 1.0, "Per-cell random value for palette variation.")
    add_float(tree, "Cell Random B", 0.5, 0.0, 1.0, "Secondary per-cell random value.")
    add_float(tree, "Broad Tone", 0.5, 0.0, 1.0, "Broad tonal mask.")
    add_float(tree, "Fine Streak", 0.5, 0.0, 1.0, "Fine directional detail mask.")
    add_float(tree, "Grime Mask", 0.0, 0.0, 1.0, "Stain or grime selection mask.")
    add_float(tree, "Detail Weight", 0.12, 0.0, 0.5, "How much Detail Height is mixed into the final height.")
    add_float(tree, "Tone Weight", 0.04, 0.0, 0.3, "How much Broad Tone shifts the final height.")
    add_float(tree, "Roughness Base", 0.35, 0.0, 1.0, "Base roughness inherited from the material.")
    add_float(tree, "Metallic", 0.0, 0.0, 1.0, "Metallic output.")
    add_float(tree, "Normal Strength", 1.0, 0.0, 4.0, "Bump strength.")
    add_float(tree, "AO Strength", 1.0, 0.0, 1.0, "Cavity darkening strength.")
    add_float(tree, "Variation", 0.5, 0.0, 1.0, "Palette and stain variation.")
    add_color(tree, "Color A", (0.64, 0.34, 0.25, 1.0))
    add_color(tree, "Color B", (0.85, 0.48, 0.37, 1.0))
    add_color(tree, "Color C", (0.99, 0.74, 0.60, 1.0))
    add_color(tree, "Highlight Color", (0.99, 0.82, 0.68, 1.0))
    add_color(tree, "Stain Color", (0.22, 0.11, 0.08, 1.0))
    add_color(tree, "Seam Color", (0.08, 0.04, 0.03, 1.0))
    add_color(tree, "Tint", (1.0, 1.0, 1.0, 1.0))
    for name in ("BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"):
        add_output(tree, name, "NodeSocketVector" if name == "Normal" else "NodeSocketFloat")

    inp = N(tree, "NodeGroupInput", (-2300, 0))
    detail = M(tree, "SUBTRACT", inp.outputs["Detail Height"], 0.5, (-2000, 500))
    detail = M(tree, "MULTIPLY", detail, inp.outputs["Detail Weight"], (-1850, 500))
    detail = M(tree, "MULTIPLY", detail, inp.outputs["Face Mask"], (-1700, 500))
    tone = M(tree, "SUBTRACT", inp.outputs["Broad Tone"], 0.5, (-2000, 350))
    tone = M(tree, "MULTIPLY", tone, inp.outputs["Tone Weight"], (-1850, 350))
    lift = M(tree, "MULTIPLY", inp.outputs["Bevel Lip"], 0.060, (-2000, 220))
    height = M(tree, "ADD", inp.outputs["Structure Height"], detail, (-1500, 500), label="Height_Structure_Detail")
    height = M(tree, "ADD", height, tone, (-1350, 500))
    height = M(tree, "ADD", height, lift, (-1200, 500), label="Height_Merged")
    height = M(tree, "MAXIMUM", height, 0.0, (-1050, 500))
    height = M(tree, "MINIMUM", height, 1.0, (-900, 500), label="Height")

    bump = N(tree, "ShaderNodeBump", (-550, 500), "Shared_Normal")
    bump.inputs["Distance"].default_value = 0.015
    L(tree, height, bump.inputs["Height"])
    L(tree, inp.outputs["Normal Strength"], bump.inputs["Strength"])
    normal = bump.outputs["Normal"]

    dot = VDOT(tree, normal, (0.0, 0.0, 1.0), (-350, 720), "Normal_Dot_Up")
    curv = M(tree, "SUBTRACT", 1.0, dot, (-180, 720))
    curv = smooth(tree, curv, 0.002, 0.075, (0, 720), "Curvature")
    cavity = M(tree, "SUBTRACT", 1.0, smooth(tree, height, 0.52, 0.92, (-650, 250), "Height_Cavity_Ramp"), (-450, 250), label="Height_Cavity")
    ao = M(tree, "SUBTRACT", 1.0, M(tree, "MULTIPLY", inp.outputs["Seam Mask"], 0.78, (-1700, 0), "AO_Seam_Core"), (-1500, 0), label="AO_Core")
    ao = M(tree, "SUBTRACT", ao, M(tree, "MULTIPLY", inp.outputs["Seam Soft"], 0.24, (-1500, -120)), (-1300, 0))
    ao = M(tree, "SUBTRACT", ao, M(tree, "MULTIPLY", cavity, 0.12, (-1100, -120)), (-950, 0))
    ao = M(tree, "SUBTRACT", ao, M(tree, "MULTIPLY", curv, 0.10, (-950, -240)), (-800, 0))
    ao = M(tree, "ADD", ao, M(tree, "MULTIPLY", M(tree, "SUBTRACT", inp.outputs["Broad Tone"], 0.5, (-950, -360)), 0.045, (-800, -360)), (-650, 0))
    ao = M(tree, "ADD", ao, M(tree, "MULTIPLY", M(tree, "SUBTRACT", inp.outputs["Fine Streak"], 0.5, (-800, -480)), 0.018, (-650, -480)), (-500, 0))
    ao = M(tree, "ADD", ao, M(tree, "MULTIPLY", M(tree, "SUBTRACT", 0.5, inp.outputs["Fine Streak"], (-850, -600)), 0.075, (-700, -600)), (-550, -120))
    ao = M(tree, "MAXIMUM", ao, 0.0, (-350, 0))
    ao = M(tree, "MINIMUM", ao, 1.0, (-200, 0), label="AO_Raw")
    ao = M3(tree, "MULTIPLY_ADD", ao, inp.outputs["AO Strength"], M(tree, "SUBTRACT", 1.0, inp.outputs["AO Strength"], (-350, -220)), (0, 0), clamp=True, label="AO")

    # Palette and masks from the SDS BaseColor branch.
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

    rough = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", inp.outputs["Cell Random"], 0.5, (-1050, 300)), 0.15, inp.outputs["Roughness Base"], (-850, 300), label="Rough_Cell")
    rough = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", inp.outputs["Broad Tone"], 0.5, (-1050, 180)), 0.15, rough, (-800, 180))
    rough = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", inp.outputs["Fine Streak"], 0.5, (-1050, 60)), 0.09, rough, (-750, 60))
    rough = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", inp.outputs["Detail Height"], 0.5, (-1050, -60)), 0.06, rough, (-700, -60))
    rough = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", inp.outputs["Grime Mask"], 0.5, (-1050, -130)), 0.06, rough, (-700, -130))
    rough = M3(tree, "MULTIPLY_ADD", inp.outputs["Bevel Lip"], 0.22, rough, (-550, -180))
    rough = M3(tree, "MULTIPLY_ADD", inp.outputs["Seam Mask"], -0.15, rough, (-450, -300))
    rough = M3(tree, "MULTIPLY_ADD", inp.outputs["Seam Soft"], -0.03, rough, (-350, -420))
    quant = M(tree, "MULTIPLY", rough, 12.0, (-300, -560), label="Rough_Quantize_Scale")
    quant = M(tree, "FLOOR", quant, None, (-150, -560))
    quant = M(tree, "DIVIDE", quant, 12.0, (0, -560), label="Rough_Quantized")
    rough = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", quant, rough, (150, -560)), 0.18, rough, (300, -420), label="Rough_Histogram_Blend")
    rough = M(tree, "MAXIMUM", rough, 0.0, (450, -420))
    rough = M(tree, "MINIMUM", rough, 1.0, (600, -420), label="Roughness")

    out = N(tree, "NodeGroupOutput", (1050, 0))
    L(tree, color, out.inputs["BaseColor"])
    L(tree, height, out.inputs["Height"])
    L(tree, rough, out.inputs["Roughness"])
    L(tree, inp.outputs["Metallic"], out.inputs["Metallic"])
    L(tree, normal, out.inputs["Normal"])
    L(tree, ao, out.inputs["AO"])
    return tree


# ---------------------------------------------------------------------------
# Texture generation: BlanksInRow
# ---------------------------------------------------------------------------

def build_blanks_tex():
    tree = new_group("SDS_Tex_BlanksInRow", "BlanksInRow generation layer: horizontal blanks, row random, soft bands and brushed direction.")
    add_float(tree, "Scale", 1.0, 0.01, 100.0)
    add_float(tree, "Rotation", 0.0, -math.tau, math.tau)
    add_float(tree, "Seed", 1.0, 0.0, 10000.0)
    add_float(tree, "Panel Rows", 10.0, 1.0, 40.0)
    add_float(tree, "Gap Width", 0.0015, 0.0, 0.02)
    add_float(tree, "Bevel Width", 0.007, 0.0, 0.05)
    add_float(tree, "Cloud Scale", 2.1, 0.2, 20.0)
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        add_output(tree, name, "NodeSocketFloat")

    inp = N(tree, "NodeGroupInput", (-2700, 0))
    uv = mapped_uv(tree, inp, (-2350, 280))
    sep = N(tree, "ShaderNodeSeparateXYZ", (-2050, 320))
    L(tree, uv, sep.inputs["Vector"])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    rows = inp.outputs["Panel Rows"]
    pv = M(tree, "MULTIPLY", v, rows, (-1850, 500))
    vf = M(tree, "FRACT", pv, None, (-1700, 500))
    row = M(tree, "FLOOR", pv, None, (-1700, 380))
    edge = M(tree, "MINIMUM", vf, M(tree, "SUBTRACT", 1.0, vf, (-1550, 440)), (-1400, 500), label="Panel_Seam_Dist")
    edge = M(tree, "DIVIDE", edge, rows, (-1250, 500))
    wob = noise_fac(tree, uv, 10.0, 2.0, 0.5, 0.0, (-1550, 700), "Seam_Wobble")
    wob = M(tree, "MULTIPLY", M(tree, "SUBTRACT", wob, 0.5, (-1400, 700)), 0.0015, (-1250, 700))
    edge = M(tree, "MAXIMUM", M(tree, "ADD", edge, wob, (-1050, 580)), 0.0, (-900, 580), label="Seam_Distance")

    face, seam, seam_soft, lip = edge_masks(tree, edge, inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (-700, 620), "Blanks")
    rr = row_random(tree, row, inp.outputs["Seed"], (-1850, 900), "Row_Random")
    rr2 = row_random(tree, row, inp.outputs["Seed"], (-1850, 780), "Row_Random_B", 9.1)
    seam_noise = noise_fac(tree, uv, 22.0, 2.0, 0.55, 0.0, (-1550, 1060), "Gap_Noise")
    broad = noise_fac(tree, VM(tree, "MULTIPLY", uv, (1.6, 32.0, 1.0), (-1750, 1240), "Broad_Coords"), 1.0, 1.3, 0.5, 0.0, (-1550, 1240), "Broad_Streak")
    fine = noise_fac(tree, VM(tree, "MULTIPLY", uv, (7.0, 150.0, 1.0), (-1750, 1420), "Fine_Coords"), 1.0, 2.0, 0.5, 0.0, (-1550, 1420), "Fine_Brush")
    cloud = noise_fac(tree, uv, inp.outputs["Cloud Scale"], 4.0, 0.6, 0.3, (-1550, 1600), "Soft_Mottle")
    grime = noise_fac(tree, VM(tree, "MULTIPLY", uv, (1.3, 0.7, 1.0), (-1750, 1780), "Grime_Coords"), 1.0, 3.0, 0.55, 0.0, (-1550, 1780), "Broad_Grime")

    row_h = M3(tree, "MULTIPLY_ADD", rr, 0.27, 0.70, (-1350, 900), label="Row_Height")
    row_h = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", rr2, 0.5, (-1500, 780)), 0.035, row_h, (-1200, 860))
    gap_h = M3(tree, "MULTIPLY_ADD", seam_noise, 0.04, 0.09, (-1350, 1050), label="Gap_Height")
    one_minus_face = M(tree, "SUBTRACT", 1.0, face, (-700, 450))
    structure = M(tree, "ADD", M(tree, "MULTIPLY", row_h, face, (-950, 860)), M(tree, "MULTIPLY", gap_h, one_minus_face, (-850, 700)), (-650, 860), label="Structure_Face_Gap")
    structure = M(tree, "ADD", structure, M(tree, "MULTIPLY", M(tree, "SUBTRACT", cloud, 0.5, (-800, 980)), 0.09, (-650, 980)), (-450, 900))
    structure = M(tree, "ADD", structure, M(tree, "MULTIPLY", lip, 0.055, (-500, 820)), (-300, 900), label="Structure_Height")
    structure = M(tree, "MAXIMUM", M(tree, "MINIMUM", structure, 1.0, (-150, 900)), 0.0, (0, 900))
    detail = M(tree, "ADD", M(tree, "MULTIPLY", M(tree, "SUBTRACT", broad, 0.5, (-800, 1240)), 0.55, (-650, 1240)), M(tree, "MULTIPLY", M(tree, "SUBTRACT", fine, 0.5, (-800, 1420)), 0.45, (-650, 1420)), (-450, 1300))
    detail = M(tree, "ADD", 0.5, detail, (-300, 1300), label="Detail_Height")

    out = N(tree, "NodeGroupOutput", (450, 900))
    for name, source in (
        ("Structure Height", structure), ("Detail Height", detail), ("Edge Distance", edge),
        ("Face Mask", face), ("Seam Mask", seam), ("Seam Soft", seam_soft), ("Bevel Lip", lip),
        ("Cell Random", rr), ("Cell Random B", rr2), ("Broad Tone", cloud),
        ("Fine Streak", fine), ("Grime Mask", smooth(tree, grime, 0.30, 0.72, (-300, 1700), "Grime_Select")),
    ):
        L(tree, source, out.inputs[name])
    return tree


def build_blanks_gen():
    tree = v1.generator_shell("SDS_Gen_BlanksInRow", "BlanksInRow: generation layer -> shared SDS image refinement.")
    add_float(tree, "Panel Rows", 10.0, 1.0, 40.0)
    add_float(tree, "Gap Width", 0.0015, 0.0, 0.02)
    add_float(tree, "Bevel Width", 0.007, 0.0, 0.05)
    add_float(tree, "Cloud Scale", 2.1, 0.2, 20.0)
    add_float(tree, "Detail Weight", 0.15, 0.0, 0.5)
    add_float(tree, "Tone Weight", 0.05, 0.0, 0.3)
    add_color(tree, "Color A", (0.6409, 0.3333, 0.2490, 1.0))
    add_color(tree, "Color B", (0.8493, 0.4736, 0.3693, 1.0))
    add_color(tree, "Color C", (0.9941, 0.7371, 0.6032, 1.0))
    add_color(tree, "Highlight Color", (0.9980, 0.8300, 0.7000, 1.0))
    add_color(tree, "Stain Color", (0.2153, 0.1031, 0.0748, 1.0))
    add_color(tree, "Seam Color", (0.1050, 0.0520, 0.0360, 1.0))

    inp = N(tree, "NodeGroupInput", (-1500, 0))
    tex = N(tree, "ShaderNodeGroup", (-900, 300), "Texture_Generation")
    tex.node_tree = bpy.data.node_groups["SDS_Tex_BlanksInRow"]
    for socket in tex.inputs:
        source = inp.outputs.get(socket.name)
        if source is not None:
            L(tree, source, socket)
    common = N(tree, "ShaderNodeGroup", (0, 0), "SDS_IMG_Common")
    common.node_tree = bpy.data.node_groups["SDS_IMG_Common"]
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        L(tree, tex.outputs[name], common.inputs[name])
    for name in ("Detail Weight", "Tone Weight", "Roughness", "Metallic", "Normal Strength", "AO Strength", "Variation", "Color A", "Color B", "Color C", "Highlight Color", "Stain Color", "Seam Color", "Tint"):
        source = inp.outputs.get(name)
        if source is not None:
            target = common.inputs.get("Roughness Base" if name == "Roughness" else name)
            L(tree, source, target)
    common.inputs["Detail Weight"].default_value = 0.15
    common.inputs["Tone Weight"].default_value = 0.05
    v1.finish_group(tree, common.outputs["BaseColor"], common.outputs["Height"], common.outputs["Roughness"], common.outputs["Metallic"], common.outputs["Normal"], common.outputs["AO"])
    return tree


# ---------------------------------------------------------------------------
# Texture generation: GrayBrickWall
# ---------------------------------------------------------------------------

def build_brick_tex():
    tree = new_group("SDS_Tex_GrayBrickWall", "Gray brick wall generation layer: running bond, per-brick variation, mortar seams and chipped surface detail.")
    add_float(tree, "Scale", 1.0, 0.01, 100.0)
    add_float(tree, "Rotation", 0.0, -math.tau, math.tau)
    add_float(tree, "Seed", 4.0, 0.0, 10000.0)
    add_float(tree, "Brick Columns", 8.0, 2.0, 24.0)
    add_float(tree, "Brick Rows", 16.0, 4.0, 48.0)
    add_float(tree, "Gap Width", 0.0012, 0.0, 0.02)
    add_float(tree, "Bevel Width", 0.004, 0.0, 0.03)
    add_float(tree, "Cloud Scale", 2.4, 0.2, 20.0)
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        add_output(tree, name, "NodeSocketFloat")

    inp = N(tree, "NodeGroupInput", (-3200, 0))
    uv = mapped_uv(tree, inp, (-2850, 280))
    sep = N(tree, "ShaderNodeSeparateXYZ", (-2550, 300))
    L(tree, uv, sep.inputs["Vector"])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    cols, rows = inp.outputs["Brick Columns"], inp.outputs["Brick Rows"]

    pv = M(tree, "MULTIPLY", v, rows, (-2350, 520))
    vy = M(tree, "FRACT", pv, None, (-2200, 520))
    row = M(tree, "FLOOR", pv, None, (-2200, 400))
    half_row = M(tree, "MULTIPLY", row, 0.5, (-2050, 400))
    offset = M(tree, "FRACT", half_row, None, (-1900, 400), label="Running_Bond_Offset")
    px = M3(tree, "MULTIPLY_ADD", u, cols, offset, (-1750, 520), label="Brick_U")
    fx = M(tree, "FRACT", px, None, (-1600, 520))
    col = M(tree, "FLOOR", px, None, (-1600, 400))

    dx = M(tree, "MINIMUM", fx, M(tree, "SUBTRACT", 1.0, fx, (-1450, 560)), (-1300, 520))
    dx = M(tree, "DIVIDE", dx, cols, (-1150, 520))
    dy = M(tree, "MINIMUM", vy, M(tree, "SUBTRACT", 1.0, vy, (-1450, 440)), (-1300, 440))
    dy = M(tree, "DIVIDE", dy, rows, (-1150, 440))
    edge = M(tree, "MINIMUM", dx, dy, (-1000, 500), label="Brick_Seam_Dist")
    wob = noise_fac(tree, uv, 9.0, 2.0, 0.55, 0.0, (-1150, 700), "Mortar_Wobble")
    wob = M(tree, "MULTIPLY", M(tree, "SUBTRACT", wob, 0.5, (-1000, 700)), 0.0012, (-850, 700))
    edge = M(tree, "MAXIMUM", M(tree, "ADD", edge, wob, (-700, 560)), 0.0, (-550, 560), label="Seam_Distance")
    face, seam, seam_soft, lip = edge_masks(tree, edge, inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (-350, 600), "Brick")

    colw = M(tree, "MODULO", col, cols, (-1450, 280), label="Brick_Column_Wrap")
    roww = M(tree, "MODULO", row, rows, (-1450, 150), label="Brick_Row_Wrap")
    cell = N(tree, "ShaderNodeCombineXYZ", (-1250, 260))
    L(tree, colw, cell.inputs["X"])
    L(tree, roww, cell.inputs["Y"])
    L(tree, inp.outputs["Seed"], cell.inputs["Z"])
    rr = white_noise(tree, cell.outputs["Vector"], (-1050, 260), "Brick_Random")
    rr2 = white_noise(tree, cell.outputs["Vector"], (-1050, 130), "Brick_Random_B", 13.7)

    cloud = noise_fac(tree, uv, inp.outputs["Cloud Scale"], 3.0, 0.55, 0.15, (-1450, 980), "Broad_Mottle")
    mid = noise_fac(tree, uv, 18.0, 3.0, 0.55, 0.0, (-1450, 1160), "Surface_Mid")
    fine = noise_fac(tree, uv, 85.0, 2.0, 0.50, 0.0, (-1450, 1340), "Fine_Pitting")
    grime_noise = noise_fac(tree, VM(tree, "MULTIPLY", uv, (2.1, 1.4, 1.0), (-1650, 1520), "Grime_Coords"), 1.0, 4.0, 0.58, 0.0, (-1450, 1520), "Grime_Noise")
    damp = M(tree, "SUBTRACT", 1.0, smooth(tree, v, 0.04, 0.58, (-1650, 1700), "Damp_Rise"), (-1450, 1700))
    damp_break = noise_fac(tree, uv, 5.0, 2.0, 0.50, 0.0, (-1650, 1880), "Damp_Break")
    damp = M(tree, "MULTIPLY", damp, smooth(tree, damp_break, 0.25, 0.75, (-1450, 1880), "Damp_Mask"), (-1250, 1780))
    grime = M(tree, "MAXIMUM", smooth(tree, grime_noise, 0.36, 0.72, (-1250, 1520), "Grime_Select"), M(tree, "MULTIPLY", damp, 0.85, (-1100, 1700)), (-950, 1580), label="Grime_Mask")

    face_h = M3(tree, "MULTIPLY_ADD", rr, 0.12, 0.61, (-850, 300), label="Brick_Face_Height")
    face_h = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", rr2, 0.5, (-1000, 180)), 0.04, face_h, (-700, 240))
    face_h = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", cloud, 0.5, (-1000, 60)), 0.035, face_h, (-550, 180))
    mortar_h = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", fine, 0.5, (-1000, -80)), 0.04, 0.345, (-800, -80), label="Mortar_Height")
    one_minus_face = M(tree, "SUBTRACT", 1.0, face, (-400, 430))
    structure = M(tree, "ADD", M(tree, "MULTIPLY", face_h, face, (-350, 280)), M(tree, "MULTIPLY", mortar_h, one_minus_face, (-250, 140)), (-100, 280), label="Structure_Face_Mortar")
    structure = M(tree, "ADD", structure, M(tree, "MULTIPLY", M(tree, "SUBTRACT", cloud, 0.5, (-400, 60)), 0.05, (-250, 60)), (0, 240))
    structure = M(tree, "ADD", structure, M(tree, "MULTIPLY", lip, 0.018, (-200, -80)), (150, 240), label="Structure_Height")
    structure = M(tree, "MAXIMUM", M(tree, "MINIMUM", structure, 1.0, (300, 240)), 0.0, (450, 240))

    detail = M(tree, "ADD", M(tree, "MULTIPLY", M(tree, "SUBTRACT", mid, 0.5, (-700, 1160)), 0.30, (-550, 1160)), M(tree, "MULTIPLY", M(tree, "SUBTRACT", fine, 0.5, (-700, 1340)), 0.20, (-550, 1340)), (-350, 1240))
    detail = M(tree, "ADD", detail, M(tree, "MULTIPLY", M(tree, "MULTIPLY", one_minus_face, M(tree, "SUBTRACT", fine, 0.5, (-500, 1440)), (-350, 1440)), 0.25, (-200, 1440)), (0, 1280))
    detail = M(tree, "ADD", 0.5, detail, (150, 1280), label="Detail_Height")

    out = N(tree, "NodeGroupOutput", (750, 500))
    for name, source in (
        ("Structure Height", structure), ("Detail Height", detail), ("Edge Distance", edge),
        ("Face Mask", face), ("Seam Mask", seam), ("Seam Soft", seam_soft), ("Bevel Lip", lip),
        ("Cell Random", rr), ("Cell Random B", rr2), ("Broad Tone", cloud),
        ("Fine Streak", fine), ("Grime Mask", grime),
    ):
        L(tree, source, out.inputs[name])
    return tree


def build_brick_gen():
    tree = v1.generator_shell("SDS_Gen_GrayBrickWall", "GrayBrickWall: generation layer -> shared SDS image refinement.")
    add_float(tree, "Brick Columns", 8.0, 2.0, 24.0)
    add_float(tree, "Brick Rows", 16.0, 4.0, 48.0)
    add_float(tree, "Gap Width", 0.0012, 0.0, 0.02)
    add_float(tree, "Bevel Width", 0.004, 0.0, 0.03)
    add_float(tree, "Cloud Scale", 2.4, 0.2, 20.0)
    add_float(tree, "Detail Weight", 0.10, 0.0, 0.5)
    add_float(tree, "Tone Weight", 0.04, 0.0, 0.3)
    add_color(tree, "Color A", (0.2150, 0.2220, 0.2350, 1.0))
    add_color(tree, "Color B", (0.3400, 0.3500, 0.3650, 1.0))
    add_color(tree, "Color C", (0.1450, 0.1500, 0.1600, 1.0))
    add_color(tree, "Highlight Color", (0.5000, 0.5100, 0.5200, 1.0))
    add_color(tree, "Stain Color", (0.0850, 0.0900, 0.0980, 1.0))
    add_color(tree, "Seam Color", (0.3400, 0.3450, 0.3500, 1.0))

    inp = N(tree, "NodeGroupInput", (-1500, 0))
    tex = N(tree, "ShaderNodeGroup", (-900, 300), "Texture_Generation")
    tex.node_tree = bpy.data.node_groups["SDS_Tex_GrayBrickWall"]
    for socket in tex.inputs:
        source = inp.outputs.get(socket.name)
        if source is not None:
            L(tree, source, socket)
    common = N(tree, "ShaderNodeGroup", (0, 0), "SDS_IMG_Common")
    common.node_tree = bpy.data.node_groups["SDS_IMG_Common"]
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        L(tree, tex.outputs[name], common.inputs[name])
    for name in ("Detail Weight", "Tone Weight", "Roughness", "Metallic", "Normal Strength", "AO Strength", "Variation", "Color A", "Color B", "Color C", "Highlight Color", "Stain Color", "Seam Color", "Tint"):
        source = inp.outputs.get(name)
        if source is not None:
            target = common.inputs.get("Roughness Base" if name == "Roughness" else name)
            L(tree, source, target)
    common.inputs["Detail Weight"].default_value = 0.10
    common.inputs["Tone Weight"].default_value = 0.04
    v1.finish_group(tree, common.outputs["BaseColor"], common.outputs["Height"], common.outputs["Roughness"], common.outputs["Metallic"], common.outputs["Normal"], common.outputs["AO"])
    return tree


# ---------------------------------------------------------------------------
# Texture generation: RustMetalWall
# ---------------------------------------------------------------------------

def build_rust_tex():
    tree = new_group("SDS_Tex_RustMetalWall", "Rust metal wall generation layer: oxidised steel patches, flaking rims, vertical weathering and fine pitting.")
    add_float(tree, "Scale", 1.0, 0.01, 100.0)
    add_float(tree, "Rotation", 0.0, -math.tau, math.tau)
    add_float(tree, "Seed", 7.0, 0.0, 10000.0)
    add_float(tree, "Patch Scale", 2.8, 0.2, 20.0)
    add_float(tree, "Flake Scale", 11.0, 1.0, 80.0)
    add_float(tree, "Pitting Scale", 95.0, 5.0, 500.0)
    add_float(tree, "Streak Tiling", 16.0, 1.0, 64.0)
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        add_output(tree, name, "NodeSocketFloat")

    inp = N(tree, "NodeGroupInput", (-3600, 0))
    uv = mapped_uv(tree, inp, (-3250, 300))
    sep = N(tree, "ShaderNodeSeparateXYZ", (-2950, 340))
    L(tree, uv, sep.inputs["Vector"])

    oxide = noise_fac(tree, uv, inp.outputs["Patch Scale"], 5.0, 0.63, 0.42, (-2650, 2060), "Oxide_Clouds")
    oxide_break = noise_fac(tree, VM(tree, "MULTIPLY", uv, (1.7, 2.3, 1.0), (-2900, 1880), "Oxide_Break_Coords"), 1.0, 2.0, 0.55, 0.22, (-2650, 1880), "Oxide_Breakup")
    flakes = noise_fac(tree, uv, inp.outputs["Flake Scale"], 3.0, 0.66, 0.35, (-2650, 1700), "Flake_Scale")
    streak_scale = N(tree, "ShaderNodeCombineXYZ", (-3050, 1480), "Streak_Scale")
    L(tree, inp.outputs["Streak Tiling"], streak_scale.inputs["X"])
    streak_scale.inputs["Y"].default_value = 1.5
    streak_scale.inputs["Z"].default_value = 1.0
    streak_coords = VM(tree, "MULTIPLY", uv, streak_scale.outputs["Vector"], (-2900, 1520), "Streak_Coords")
    streak = noise_fac(tree, streak_coords, 1.0, 3.0, 0.58, 0.28, (-2650, 1520), "Vertical_Streak")
    pits = noise_fac(tree, uv, inp.outputs["Pitting Scale"], 2.0, 0.52, 0.0, (-2650, 1340), "Fine_Pitting")
    grain_scale = M(tree, "MULTIPLY", inp.outputs["Pitting Scale"], 2.4, (-2900, 1160), label="Grain_Scale")
    grain = noise_fac(tree, uv, grain_scale, 1.6, 0.55, 0.0, (-2650, 1160), "Fine_Grain")

    random_uv = VM(tree, "MULTIPLY", uv, (9.0, 13.0, 1.0), (-2900, 920), "Patch_Random_Coords")
    seed_offset = N(tree, "ShaderNodeCombineXYZ", (-2700, 980), "Patch_Seed_Offset")
    L(tree, M(tree, "MULTIPLY", inp.outputs["Seed"], 0.173, (-2900, 1040), label="Patch_Seed_X"), seed_offset.inputs["X"])
    L(tree, M(tree, "MULTIPLY", inp.outputs["Seed"], 0.311, (-2900, 920), label="Patch_Seed_Y"), seed_offset.inputs["Y"])
    random_coords = VM(tree, "ADD", random_uv, seed_offset.outputs["Vector"], (-2500, 940), "Patch_Random_Offset")
    cell_random = noise_fac(tree, random_coords, 1.0, 2.0, 0.58, 0.18, (-2300, 940), "Patch_Random")
    random_uv_b = VM(tree, "MULTIPLY", uv, (23.0, 31.0, 1.0), (-2900, 760), "Patch_Random_B_Coords")
    random_coords_b = VM(tree, "ADD", random_uv_b, seed_offset.outputs["Vector"], (-2500, 780), "Patch_Random_B_Offset")
    cell_random_b = noise_fac(tree, random_coords_b, 1.0, 2.0, 0.55, 0.10, (-2300, 780), "Patch_Random_B")

    rust_low = smooth(tree, oxide, 0.40, 0.64, (-2350, 2060), "Rust_Low")
    rust_flakes = M(tree, "MULTIPLY", smooth(tree, flakes, 0.47, 0.72, (-2350, 1880), "Rust_Flakes"), 0.85, (-2150, 1880))
    rust = M(tree, "MAXIMUM", rust_low, rust_flakes, (-1950, 2000), label="Rust_Mask")
    breakup = M3(tree, "MULTIPLY_ADD", smooth(tree, oxide_break, 0.24, 0.76, (-2350, 1700), "Rust_Breakup"), 0.55, 0.45, (-2150, 1700), label="Rust_Breakup_Amount")
    rust = M(tree, "MULTIPLY", rust, breakup, (-1750, 1960), label="Rust_Mask_Broken")

    flake_up = smooth(tree, flakes, 0.42, 0.50, (-2350, 1520), "Flake_Up")
    flake_down = smooth(tree, flakes, 0.56, 0.64, (-2350, 1400), "Flake_Down")
    flake_band = M(tree, "SUBTRACT", flake_up, flake_down, (-2150, 1480), label="Flake_Band")
    lip = M(tree, "MULTIPLY", flake_band, smooth(tree, oxide, 0.30, 0.68, (-2350, 1280), "Flake_Region"), (-1950, 1400), label="Flake_Rim")

    streak_select = smooth(tree, streak, 0.53, 0.78, (-2350, 1080), "Streak_Select")
    grime = M(tree, "MAXIMUM", M(tree, "MULTIPLY", rust, 0.88, (-2150, 1160)), M(tree, "MULTIPLY", streak_select, 0.45, (-2150, 1040)), (-1950, 1120), label="Grime_Mask")

    structure = M3(tree, "MULTIPLY_ADD", oxide, 0.10, 0.52, (-1950, 860), label="Steel_Base_Relief")
    structure = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", rust, 0.5, (-2100, 740)), 0.07, structure, (-1800, 780))
    structure = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", flakes, 0.5, (-2100, 620)), 0.08, structure, (-1650, 700))
    structure = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", pits, 0.5, (-2100, 500)), 0.035, structure, (-1500, 620))
    structure = M3(tree, "MULTIPLY_ADD", lip, 0.030, structure, (-1350, 540), clamp=True, label="Structure_Height")

    detail = M(tree, "ADD", M(tree, "MULTIPLY", M(tree, "SUBTRACT", pits, 0.5, (-1900, 380)), 0.55, (-1750, 380)), M(tree, "MULTIPLY", M(tree, "SUBTRACT", grain, 0.5, (-1900, 260)), 0.28, (-1750, 260)), (-1550, 340))
    detail = M(tree, "ADD", detail, M(tree, "MULTIPLY", M(tree, "SUBTRACT", streak, 0.5, (-1750, 140)), 0.16, (-1550, 140)), (-1350, 300))
    detail = M(tree, "ADD", 0.5, detail, (-1150, 300), label="Detail_Height")

    edge = M(tree, "ADD", 1.0, 0.0, (-1750, 60), label="No_Seam_Distance")
    face = M(tree, "ADD", 1.0, 0.0, (-1750, -60), label="Face_All")
    seam = M(tree, "MULTIPLY", 0.0, 1.0, (-1750, -180), label="No_Seam_Mask")
    seam_soft = M(tree, "MULTIPLY", 0.0, 1.0, (-1750, -300), label="No_Seam_Soft")

    out = N(tree, "NodeGroupOutput", (350, 700))
    for name, source in (
        ("Structure Height", structure), ("Detail Height", detail), ("Edge Distance", edge),
        ("Face Mask", face), ("Seam Mask", seam), ("Seam Soft", seam_soft), ("Bevel Lip", lip),
        ("Cell Random", cell_random), ("Cell Random B", cell_random_b), ("Broad Tone", oxide),
        ("Fine Streak", streak), ("Grime Mask", grime),
    ):
        L(tree, source, out.inputs[name])
    return tree


def build_rust_gen():
    tree = v1.generator_shell("SDS_Gen_RustMetalWall", "RustMetalWall: generation layer -> shared SDS image refinement.")
    add_float(tree, "Patch Scale", 2.8, 0.2, 20.0)
    add_float(tree, "Flake Scale", 11.0, 1.0, 80.0)
    add_float(tree, "Pitting Scale", 95.0, 5.0, 500.0)
    add_float(tree, "Streak Tiling", 16.0, 1.0, 64.0)
    add_float(tree, "Detail Weight", 0.18, 0.0, 0.5)
    add_float(tree, "Tone Weight", 0.04, 0.0, 0.3)
    add_color(tree, "Color A", (0.0700, 0.0800, 0.0920, 1.0))
    add_color(tree, "Color B", (0.2050, 0.2250, 0.2500, 1.0))
    add_color(tree, "Color C", (0.3000, 0.0900, 0.0260, 1.0))
    add_color(tree, "Highlight Color", (0.5000, 0.1900, 0.0500, 1.0))
    add_color(tree, "Stain Color", (0.0230, 0.0120, 0.0070, 1.0))
    add_color(tree, "Seam Color", (0.0500, 0.0320, 0.0200, 1.0))

    inp = N(tree, "NodeGroupInput", (-1500, 0))
    tex = N(tree, "ShaderNodeGroup", (-900, 300), "Texture_Generation")
    tex.node_tree = bpy.data.node_groups["SDS_Tex_RustMetalWall"]
    for socket in tex.inputs:
        source = inp.outputs.get(socket.name)
        if source is not None:
            L(tree, source, socket)
    common = N(tree, "ShaderNodeGroup", (0, 0), "SDS_IMG_Common")
    common.node_tree = bpy.data.node_groups["SDS_IMG_Common"]
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        L(tree, tex.outputs[name], common.inputs[name])
    for name in ("Detail Weight", "Tone Weight", "Roughness", "Metallic", "Normal Strength", "AO Strength", "Variation", "Color A", "Color B", "Color C", "Highlight Color", "Stain Color", "Seam Color", "Tint"):
        source = inp.outputs.get(name)
        if source is not None:
            target = common.inputs.get("Roughness Base" if name == "Roughness" else name)
            L(tree, source, target)
    common.inputs["Detail Weight"].default_value = 0.18
    common.inputs["Tone Weight"].default_value = 0.04
    v1.finish_group(tree, common.outputs["BaseColor"], common.outputs["Height"], common.outputs["Roughness"], common.outputs["Metallic"], common.outputs["Normal"], common.outputs["AO"])
    return tree


# ---------------------------------------------------------------------------
# Texture generation: WoodSquareFloor
# ---------------------------------------------------------------------------

def build_wood_tex():
    tree = new_group("SDS_Tex_WoodSquareFloor", "WoodSquareFloor generation layer: diamond parquet, mitred corner planks and oriented grain.")
    add_float(tree, "Scale", 1.0, 0.01, 100.0)
    add_float(tree, "Rotation", 0.0, -math.tau, math.tau)
    add_float(tree, "Seed", 3.0, 0.0, 10000.0)
    add_float(tree, "Plank Rows", 10.0, 2.0, 20.0)
    add_float(tree, "Gap Width", 0.0018, 0.0, 0.02)
    add_float(tree, "Bevel Width", 0.006, 0.0, 0.05)
    add_float(tree, "Grain Scale", 1.0, 0.1, 4.0)
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        add_output(tree, name, "NodeSocketFloat")

    inp = N(tree, "NodeGroupInput", (-3300, 0))
    uv = mapped_uv(tree, inp, (-3000, 260))
    sep = N(tree, "ShaderNodeSeparateXYZ", (-2700, 300))
    L(tree, uv, sep.inputs["Vector"])
    u, v = sep.outputs["X"], sep.outputs["Y"]
    au = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", u, 0.5, (-2550, 520)), None, (-2400, 520))
    av = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", v, 0.5, (-2550, 440)), None, (-2400, 440))
    mdist = M(tree, "ADD", au, av, (-2250, 480), label="Diamond_L1")
    cmask = M(tree, "SUBTRACT", 1.0, smooth(tree, mdist, 0.494, 0.506, (-2100, 480), "Inside_Diamond"), (-1950, 480), label="Central_Mask")
    dedge = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", mdist, 0.5, (-2100, 620)), None, (-1950, 620), label="Diamond_Edge_Dist")

    rows = inp.outputs["Plank Rows"]
    pv = M(tree, "MULTIPLY", v, rows, (-2500, 800))
    vf = M(tree, "FRACT", pv, None, (-2350, 800))
    vrow = M(tree, "FLOOR", pv, None, (-2350, 690))
    vdist = M(tree, "MINIMUM", vf, M(tree, "SUBTRACT", 1.0, vf, (-2200, 740)), (-2050, 800))
    vdist = M(tree, "DIVIDE", vdist, rows, (-1900, 800), label="Horizontal_Seam_Dist")

    ugt = smooth(tree, u, 0.494, 0.506, (-2500, 1020), "U_Right")
    vgt = smooth(tree, v, 0.494, 0.506, (-2500, 1120), "V_Top")
    mtl = M(tree, "MULTIPLY", M(tree, "SUBTRACT", 1.0, ugt, (-2350, 1020)), M(tree, "SUBTRACT", 1.0, vgt, (-2350, 1120)), (-2200, 1060), label="Q_TL")
    mtr = M(tree, "MULTIPLY", ugt, M(tree, "SUBTRACT", 1.0, vgt, (-2350, 1200)), (-2200, 1140), label="Q_TR")
    mbl = M(tree, "MULTIPLY", M(tree, "SUBTRACT", 1.0, ugt, (-2350, 1280)), vgt, (-2200, 1220), label="Q_BL")
    mbr = M(tree, "MULTIPLY", ugt, vgt, (-2200, 1300), label="Q_BR")
    da = M(tree, "SUBTRACT", M(tree, "SUBTRACT", 1.0, u, (-2350, 1420)), v, (-2200, 1420))
    db = M(tree, "SUBTRACT", u, v, (-2350, 1480))
    dc = M(tree, "SUBTRACT", v, u, (-2350, 1540))
    dd = M(tree, "SUBTRACT", M(tree, "SUBTRACT", 2.0, u, (-2350, 1600)), v, (-2200, 1600))
    dcoord = M(tree, "ADD", M(tree, "ADD", M(tree, "MULTIPLY", da, mtl, (-2050, 1400)), M(tree, "MULTIPLY", db, mtr, (-2050, 1460)), (-1900, 1420)), M(tree, "ADD", M(tree, "MULTIPLY", dc, mbl, (-2050, 1520)), M(tree, "MULTIPLY", dd, mbr, (-2050, 1580)), (-1900, 1540)), (-1750, 1480), label="Diagonal_Coord")
    spacing = M(tree, "DIVIDE", 1.41421356237, rows, (-1900, 1680))
    q = M(tree, "DIVIDE", M(tree, "SUBTRACT", dcoord, 0.5, (-1750, 1660)), spacing, (-1600, 1660), label="Diagonal_Index")
    qf = M(tree, "FRACT", q, None, (-1450, 1660))
    qrow = M(tree, "FLOOR", q, None, (-1450, 1560))
    ddist = M(tree, "MULTIPLY", M(tree, "MINIMUM", qf, M(tree, "SUBTRACT", 1.0, qf, (-1300, 1620)), (-1150, 1660)), spacing, (-1000, 1660), label="Diagonal_Seam_Dist")
    edge0 = M(tree, "ADD", M(tree, "MULTIPLY", vdist, cmask, (-1300, 1820)), M(tree, "MULTIPLY", ddist, M(tree, "SUBTRACT", 1.0, cmask, (-1300, 1740)), (-1150, 1780)), (-1000, 1780), label="Board_Seam_Dist")
    border = M(tree, "MINIMUM", M(tree, "MINIMUM", u, M(tree, "SUBTRACT", 1.0, u, (-1150, 1900)), (-1000, 1900)), M(tree, "MINIMUM", v, M(tree, "SUBTRACT", 1.0, v, (-1150, 1960)), (-1000, 1960)), (-850, 1920), label="Tile_Border_Dist")
    edge = M(tree, "MINIMUM", M(tree, "MINIMUM", edge0, dedge, (-850, 1780)), border, (-700, 1780), label="Seam_Distance")
    wob = noise_fac(tree, uv, 7.0, 2.0, 0.5, 0.0, (-850, 2040), "Seam_Wobble")
    edge = M(tree, "MAXIMUM", M(tree, "ADD", edge, M(tree, "MULTIPLY", M(tree, "SUBTRACT", wob, 0.5, (-700, 2040)), 0.0025, (-550, 2040)), (-400, 1920)), 0.0, (-250, 1920), label="Seam_Distance_Wobble")
    face, seam, seam_soft, lip = edge_masks(tree, edge, inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (0, 1900), "Wood")

    cid = M(tree, "ADD", M(tree, "MULTIPLY", M(tree, "ADD", M(tree, "MULTIPLY", mtr, 1.0, (-1300, 2120)), M(tree, "MULTIPLY", mbl, 2.0, (-1300, 2180)), (-1150, 2140)), 4.0, (-1000, 2140)), M(tree, "ADD", M(tree, "MULTIPLY", mbr, 8.0, (-1150, 2200)), qrow, (-1000, 2200)), (-850, 2160))
    rowc = N(tree, "ShaderNodeCombineXYZ", (-2200, 2320))
    L(tree, vrow, rowc.inputs["X"]); L(tree, inp.outputs["Seed"], rowc.inputs["Y"])
    rowr = white_noise(tree, rowc.outputs["Vector"], (-2000, 2320), "Row_Random")
    rowr2 = white_noise(tree, rowc.outputs["Vector"], (-2000, 2220), "Row_Random_B", 13.7)
    cc = N(tree, "ShaderNodeCombineXYZ", (-700, 2320))
    L(tree, cid, cc.inputs["X"]); L(tree, inp.outputs["Seed"], cc.inputs["Y"])
    corr = white_noise(tree, cc.outputs["Vector"], (-500, 2320), "Corner_Random")
    corr2 = white_noise(tree, cc.outputs["Vector"], (-500, 2220), "Corner_Random_B", 17.3)
    invc = M(tree, "SUBTRACT", 1.0, cmask, (-300, 2320))
    rnd = M(tree, "ADD", M(tree, "MULTIPLY", rowr, cmask, (-150, 2320)), M(tree, "MULTIPLY", corr, invc, (-150, 2220)), (0, 2280), label="Board_Random")
    rnd2 = M(tree, "ADD", M(tree, "MULTIPLY", rowr2, cmask, (-150, 2120)), M(tree, "MULTIPLY", corr2, invc, (-150, 2020)), (0, 2080), label="Board_Random_B")

    warp = noise_fac(tree, uv, 3.2, 3.0, 0.55, 0.25, (-2500, 2520), "Grain_Warp")
    wc = M(tree, "SUBTRACT", warp, 0.5, (-2300, 2520))
    gs = inp.outputs["Grain Scale"]
    gx = M3(tree, "MULTIPLY_ADD", u, 2.2, M(tree, "MULTIPLY", wc, 0.55, (-2150, 2620)), (-2000, 2520))
    gy = M3(tree, "MULTIPLY_ADD", v, M(tree, "MULTIPLY", 22.0, gs, (-2150, 2420)), M(tree, "MULTIPLY", wc, 2.2, (-2000, 2420)), (-1850, 2440))
    gvec = N(tree, "ShaderNodeCombineXYZ", (-1700, 2480)); L(tree, gx, gvec.inputs["X"]); L(tree, gy, gvec.inputs["Y"])
    grain = noise_fac(tree, gvec.outputs["Vector"], 1.0, 1.2, 0.5, 0.0, (-1550, 2480), "Central_Grain")
    mx = M3(tree, "MULTIPLY_ADD", u, 4.0, M(tree, "MULTIPLY", wc, 0.45, (-2150, 2340)), (-2000, 2340))
    my = M3(tree, "MULTIPLY_ADD", v, M(tree, "MULTIPLY", 58.0, gs, (-2150, 2240)), M(tree, "MULTIPLY", wc, 1.5, (-2000, 2240)), (-1850, 2260))
    mvec = N(tree, "ShaderNodeCombineXYZ", (-1700, 2300)); L(tree, mx, mvec.inputs["X"]); L(tree, my, mvec.inputs["Y"])
    midgrain = noise_fac(tree, mvec.outputs["Vector"], 1.0, 2.0, 0.55, 0.0, (-1550, 2300), "Central_Grain_Mid")
    finex = M3(tree, "MULTIPLY_ADD", u, 8.0, M(tree, "MULTIPLY", wc, 0.25, (-2000, 2760)), (-1850, 2760))
    finey = M3(tree, "MULTIPLY_ADD", v, M(tree, "MULTIPLY", 170.0, gs, (-2000, 2660)), M(tree, "MULTIPLY", wc, 0.9, (-1850, 2660)), (-1700, 2680))
    fvec = N(tree, "ShaderNodeCombineXYZ", (-1550, 2720)); L(tree, finex, fvec.inputs["X"]); L(tree, finey, fvec.inputs["Y"])
    fine = noise_fac(tree, fvec.outputs["Vector"], 1.0, 2.0, 0.5, 0.0, (-1400, 2720), "Fine_Grain")

    along = M(tree, "ADD", M(tree, "MULTIPLY", M(tree, "SUBTRACT", u, v, (-2200, 2860)), M(tree, "ADD", mtl, mbr, (-2200, 2940)), (-2050, 2860)), M(tree, "MULTIPLY", M(tree, "ADD", u, v, (-2200, 3020)), M(tree, "ADD", mtr, mbl, (-2200, 3100)), (-2050, 3020)), (-1900, 2940), label="Corner_Along")
    cgx = M3(tree, "MULTIPLY_ADD", along, 2.2, M(tree, "MULTIPLY", wc, 0.55, (-1750, 3000)), (-1600, 2940))
    cgy = M3(tree, "MULTIPLY_ADD", dcoord, M(tree, "MULTIPLY", 22.0, gs, (-1750, 2820)), M(tree, "MULTIPLY", wc, 2.2, (-1600, 2820)), (-1450, 2840))
    cvec = N(tree, "ShaderNodeCombineXYZ", (-1300, 2880)); L(tree, cgx, cvec.inputs["X"]); L(tree, cgy, cvec.inputs["Y"])
    cgrain = noise_fac(tree, cvec.outputs["Vector"], 1.0, 1.2, 0.5, 0.0, (-1150, 2880), "Corner_Grain")
    cmx = M3(tree, "MULTIPLY_ADD", along, 4.0, M(tree, "MULTIPLY", wc, 0.45, (-1750, 2740)), (-1600, 2740))
    cmy = M3(tree, "MULTIPLY_ADD", dcoord, M(tree, "MULTIPLY", 58.0, gs, (-1750, 2640)), M(tree, "MULTIPLY", wc, 1.5, (-1600, 2640)), (-1450, 2660))
    cmvec = N(tree, "ShaderNodeCombineXYZ", (-1300, 2700)); L(tree, cmx, cmvec.inputs["X"]); L(tree, cmy, cmvec.inputs["Y"])
    cmgrain = noise_fac(tree, cmvec.outputs["Vector"], 1.0, 2.0, 0.55, 0.0, (-1150, 2700), "Corner_Grain_Mid")
    cfx = M3(tree, "MULTIPLY_ADD", along, 8.0, M(tree, "MULTIPLY", wc, 0.25, (-1750, 2540)), (-1600, 2540))
    cfy = M3(tree, "MULTIPLY_ADD", dcoord, M(tree, "MULTIPLY", 170.0, gs, (-1750, 2440)), M(tree, "MULTIPLY", wc, 0.9, (-1600, 2440)), (-1450, 2460))
    cfvec = N(tree, "ShaderNodeCombineXYZ", (-1300, 2500)); L(tree, cfx, cfvec.inputs["X"]); L(tree, cfy, cfvec.inputs["Y"])
    cfine = noise_fac(tree, cfvec.outputs["Vector"], 1.0, 2.0, 0.5, 0.0, (-1150, 2500), "Corner_Grain_Fine")
    grain = M(tree, "ADD", M(tree, "MULTIPLY", grain, cmask, (-1000, 2520)), M(tree, "MULTIPLY", cgrain, invc, (-1000, 2600)), (-850, 2540), label="Grain_Oriented")
    midgrain = M(tree, "ADD", M(tree, "MULTIPLY", midgrain, cmask, (-1000, 2360)), M(tree, "MULTIPLY", cmgrain, invc, (-1000, 2440)), (-850, 2400), label="Mid_Grain_Oriented")
    fine = M(tree, "ADD", M(tree, "MULTIPLY", fine, cmask, (-1000, 2740)), M(tree, "MULTIPLY", cfine, invc, (-1000, 2660)), (-850, 2700), label="Fine_Oriented")
    grain_c = smooth(tree, grain, 0.32, 0.68, (-700, 2560), "Grain_Contrast")
    mid_c = smooth(tree, midgrain, 0.34, 0.66, (-700, 2380), "Mid_Grain_Contrast")
    fine_c = smooth(tree, fine, 0.34, 0.66, (-700, 2720), "Fine_Grain_Contrast")
    tone = noise_fac(tree, VM(tree, "MULTIPLY", uv, (2.4, 5.0, 1.0), (-2200, 3240), "Tone_Coords"), 1.0, 3.0, 0.6, 0.0, (-2000, 3240), "Broad_Tone")
    cloud = noise_fac(tree, VM(tree, "MULTIPLY", uv, (1.35, 2.8, 1.0), (-2200, 3420), "Cloud_Coords"), 1.0, 2.0, 0.55, 0.0, (-2000, 3420), "Broad_Cloud")

    struct = M3(tree, "MULTIPLY_ADD", face, 0.445, 0.34, (-1550, 1820), label="Face_Height")
    struct = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", tone, 0.5, (-1700, 1680)), 0.12, struct, (-1400, 1740))
    struct = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", cloud, 0.5, (-1700, 1560)), 0.065, struct, (-1250, 1620))
    struct = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", rnd, 0.5, (-1700, 1440)), 0.27, struct, (-1100, 1500))
    struct = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", rnd2, 0.5, (-1700, 1320)), 0.10, struct, (-950, 1380))
    struct = M3(tree, "MULTIPLY_ADD", lip, 0.012, struct, (-800, 1260), clamp=True, label="Structure_Height")
    detail = M(tree, "ADD", M(tree, "MULTIPLY", M(tree, "SUBTRACT", grain_c, 0.5, (-950, 1160)), 0.55, (-800, 1160)), M(tree, "MULTIPLY", M(tree, "SUBTRACT", mid_c, 0.5, (-950, 1040)), 0.25, (-800, 1040)), (-650, 1100))
    detail = M(tree, "ADD", detail, M(tree, "MULTIPLY", M(tree, "SUBTRACT", fine_c, 0.5, (-800, 920)), 0.20, (-650, 920)), (-500, 1020))
    detail = M(tree, "ADD", 0.5, detail, (-350, 1020), label="Detail_Height")

    out = N(tree, "NodeGroupOutput", (1000, 1200))
    for name, source in (
        ("Structure Height", struct), ("Detail Height", detail), ("Edge Distance", edge),
        ("Face Mask", face), ("Seam Mask", seam), ("Seam Soft", seam_soft), ("Bevel Lip", lip),
        ("Cell Random", rnd), ("Cell Random B", rnd2), ("Broad Tone", tone),
        ("Fine Streak", fine_c), ("Grime Mask", smooth(tree, cloud, 0.34, 0.74, (-300, 3440), "Grime_Select")),
    ):
        L(tree, source, out.inputs[name])
    return tree

def build_wood_gen():
    tree = v1.generator_shell("SDS_Gen_WoodSquareFloor", "WoodSquareFloor: generation layer -> shared SDS image refinement.")
    add_float(tree, "Plank Rows", 10.0, 2.0, 20.0)
    add_float(tree, "Gap Width", 0.0018, 0.0, 0.02)
    add_float(tree, "Bevel Width", 0.006, 0.0, 0.05)
    add_float(tree, "Grain Scale", 1.0, 0.1, 4.0)
    add_float(tree, "Detail Weight", 0.07, 0.0, 0.5)
    add_float(tree, "Tone Weight", 0.0, 0.0, 0.3)
    add_color(tree, "Color A", (0.1870, 0.0950, 0.0520, 1.0))
    add_color(tree, "Color B", (0.2240, 0.1200, 0.0700, 1.0))
    add_color(tree, "Color C", (0.1640, 0.0830, 0.0440, 1.0))
    add_color(tree, "Highlight Color", (0.4350, 0.2650, 0.1680, 1.0))
    add_color(tree, "Stain Color", (0.0550, 0.0310, 0.0180, 1.0))
    add_color(tree, "Seam Color", (0.0250, 0.0140, 0.0080, 1.0))
    inp = N(tree, "NodeGroupInput", (-1500, 0))
    tex = N(tree, "ShaderNodeGroup", (-900, 300), "Texture_Generation")
    tex.node_tree = bpy.data.node_groups["SDS_Tex_WoodSquareFloor"]
    for socket in tex.inputs:
        source = inp.outputs.get(socket.name)
        if source is not None:
            L(tree, source, socket)
    common = N(tree, "ShaderNodeGroup", (0, 0), "SDS_IMG_Common")
    common.node_tree = bpy.data.node_groups["SDS_IMG_Common"]
    for name in ("Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"):
        L(tree, tex.outputs[name], common.inputs[name])
    for name in ("Detail Weight", "Tone Weight", "Roughness", "Metallic", "Normal Strength", "AO Strength", "Variation", "Color A", "Color B", "Color C", "Highlight Color", "Stain Color", "Seam Color", "Tint"):
        source = inp.outputs.get(name)
        if source is not None:
            target = common.inputs.get("Roughness Base" if name == "Roughness" else name)
            L(tree, source, target)
    common.inputs["Detail Weight"].default_value = 0.07
    common.inputs["Tone Weight"].default_value = 0.0
    v1.finish_group(tree, common.outputs["BaseColor"], common.outputs["Height"], common.outputs["Roughness"], common.outputs["Metallic"], common.outputs["Normal"], common.outputs["AO"])
    return tree


# ---------------------------------------------------------------------------
# Materials and preview
# ---------------------------------------------------------------------------

BLANKS_PARAMS = {
    "Scale": 1.0, "Rotation": 0.0, "Variation": 0.75, "Seed": 1.0,
    "Roughness": 0.35, "Metallic": 0.0, "Normal Strength": 0.55, "AO Strength": 1.0,
    "Panel Rows": 10.0, "Gap Width": 0.0015, "Bevel Width": 0.007, "Cloud Scale": 2.1,
    "Detail Weight": 0.15, "Tone Weight": 0.05,
    "Color A": (0.6409, 0.3333, 0.2490, 1.0),
    "Color B": (0.8493, 0.4736, 0.3693, 1.0),
    "Color C": (0.9941, 0.7371, 0.6032, 1.0),
    "Highlight Color": (0.9980, 0.8300, 0.7000, 1.0),
    "Stain Color": (0.2153, 0.1031, 0.0748, 1.0),
    "Seam Color": (0.1050, 0.0520, 0.0360, 1.0),
    "Tint": (1.0, 1.0, 1.0, 1.0),
}

WOOD_PARAMS = {
    "Scale": 1.0, "Rotation": 0.0, "Variation": 0.50, "Seed": 3.0,
    "Roughness": 0.35, "Metallic": 0.0, "Normal Strength": 0.65, "AO Strength": 1.0,
    "Plank Rows": 10.0, "Gap Width": 0.0018, "Bevel Width": 0.006, "Grain Scale": 1.0,
    "Detail Weight": 0.07, "Tone Weight": 0.0,
    "Color A": (0.1870, 0.0950, 0.0520, 1.0),
    "Color B": (0.2240, 0.1200, 0.0700, 1.0),
    "Color C": (0.1640, 0.0830, 0.0440, 1.0),
    "Highlight Color": (0.4350, 0.2650, 0.1680, 1.0),
    "Stain Color": (0.0550, 0.0310, 0.0180, 1.0),
    "Seam Color": (0.0250, 0.0140, 0.0080, 1.0),
    "Tint": (1.0, 1.0, 1.0, 1.0),
}

BRICK_PARAMS = {
    "Scale": 1.0, "Rotation": 0.0, "Variation": 0.60, "Seed": 4.0,
    "Roughness": 0.72, "Metallic": 0.0, "Normal Strength": 0.80, "AO Strength": 0.85,
    "Brick Columns": 8.0, "Brick Rows": 16.0, "Gap Width": 0.0012, "Bevel Width": 0.004,
    "Cloud Scale": 2.4, "Detail Weight": 0.10, "Tone Weight": 0.04,
    "Color A": (0.2150, 0.2220, 0.2350, 1.0),
    "Color B": (0.3400, 0.3500, 0.3650, 1.0),
    "Color C": (0.1450, 0.1500, 0.1600, 1.0),
    "Highlight Color": (0.5000, 0.5100, 0.5200, 1.0),
    "Stain Color": (0.0850, 0.0900, 0.0980, 1.0),
    "Seam Color": (0.3400, 0.3450, 0.3500, 1.0),
    "Tint": (1.0, 1.0, 1.0, 1.0),
}

RUST_PARAMS = {
    "Scale": 1.0, "Rotation": 0.0, "Variation": 0.65, "Seed": 7.0,
    "Roughness": 0.62, "Metallic": 0.18, "Normal Strength": 0.90, "AO Strength": 0.80,
    "Patch Scale": 2.8, "Flake Scale": 11.0, "Pitting Scale": 95.0, "Streak Tiling": 16.0,
    "Detail Weight": 0.18, "Tone Weight": 0.04,
    "Color A": (0.0700, 0.0800, 0.0920, 1.0),
    "Color B": (0.2050, 0.2250, 0.2500, 1.0),
    "Color C": (0.3000, 0.0900, 0.0260, 1.0),
    "Highlight Color": (0.5000, 0.1900, 0.0500, 1.0),
    "Stain Color": (0.0230, 0.0120, 0.0070, 1.0),
    "Seam Color": (0.0500, 0.0320, 0.0200, 1.0),
    "Tint": (1.0, 1.0, 1.0, 1.0),
}

MATERIALS = [
    {"name": "SDS_T3_BlanksInRow", "label": "BlanksInRow", "group": "SDS_Gen_BlanksInRow", "source": "C:/Programs/Adobe/SDS/BlanksInRow/BlanksInRow.sbs", "params": BLANKS_PARAMS, "swatch": BLANKS_PARAMS["Color B"]},
    {"name": "SDS_T3_RustMetalWall", "label": "RustMetalWall", "group": "SDS_Gen_RustMetalWall", "source": "Lab-B procedural original (no SDS source graph)", "params": RUST_PARAMS, "swatch": RUST_PARAMS["Color C"]},
    {"name": "SDS_T3_WoodSquareFloor", "label": "WoodSquareFloor", "group": "SDS_Gen_WoodSquareFloor", "source": "C:/Programs/Adobe/SDS/WoodSquareFloor/WoodSquareFloor.sbs", "params": WOOD_PARAMS, "swatch": WOOD_PARAMS["Color A"]},
    {"name": "SDS_T3_GrayBrickWall", "label": "GrayBrickWall", "group": "SDS_Gen_GrayBrickWall", "source": "C:/Programs/Adobe/SDS/BlueBrick/BlueBrick.sbs", "params": BRICK_PARAMS, "swatch": BRICK_PARAMS["Color B"]},
]


def make_preview(materials):
    scene = bpy.context.scene
    scene.name = "SDS_Texture_Template_v3_Preview"
    for ob in list(scene.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    world = bpy.data.worlds.new("SDS_T3_World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.018, 0.020, 0.024, 1.0)
    background.inputs["Strength"].default_value = 0.30
    scene.world = world

    backdrop_mesh = bpy.data.meshes.new("SDS_T3_Backdrop_Mesh")
    backdrop_mesh.from_pydata([(-10, 0.45, -6), (10, 0.45, -6), (10, 0.45, 6), (-10, 0.45, 6)], [], [(0, 1, 2, 3)])
    backdrop = bpy.data.objects.new("SDS_T3_Backdrop", backdrop_mesh)
    scene.collection.objects.link(backdrop)
    backdrop_mat = bpy.data.materials.new("SDS_T3_Backdrop_Material")
    backdrop_mat.use_nodes = True
    backdrop_mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.012, 0.013, 0.016, 1.0)
    backdrop_mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.92
    backdrop_mesh.materials.append(backdrop_mat)

    frame_mat = bpy.data.materials.new("SDS_T3_Frame_Material")
    frame_mat.use_nodes = True
    frame_mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (0.028, 0.030, 0.034, 1.0)
    frame_mat.node_tree.nodes.get("Principled BSDF").inputs["Roughness"].default_value = 0.80
    label_mat = bpy.data.materials.new("SDS_T3_Label_Material")
    label_mat.use_nodes = True
    label_mat.node_tree.nodes.clear()
    emission = N(label_mat.node_tree, "ShaderNodeEmission", (0, 0))
    emission.inputs["Color"].default_value = (0.86, 0.89, 0.94, 1.0)
    emission.inputs["Strength"].default_value = 1.25
    label_out = N(label_mat.node_tree, "ShaderNodeOutputMaterial", (250, 0))
    L(label_mat.node_tree, emission.outputs[0], label_out.inputs["Surface"])

    tile = 2.35
    gap = 0.18
    count = len(materials)
    total_width = count * tile + (count - 1) * gap
    for index, (definition, material) in enumerate(materials):
        x = (index - (count - 1) * 0.5) * (tile + gap)
        pad = tile * 0.5 + 0.035
        frame_mesh = bpy.data.meshes.new("SDS_T3_FRAME_MESH_" + definition["name"])
        frame_mesh.from_pydata([(x - pad, 0.06, -pad), (x + pad, 0.06, -pad), (x + pad, 0.06, pad), (x - pad, 0.06, pad)], [], [(0, 1, 2, 3)])
        frame = bpy.data.objects.new("SDS_T3_FRAME_" + definition["name"], frame_mesh)
        scene.collection.objects.link(frame)
        frame_mesh.materials.append(frame_mat)
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(x, 0.0, 0.0), rotation=(math.pi / 2, 0.0, 0.0))
        panel = bpy.context.object
        panel.name = "SDS_T3_PROC_" + definition["name"]
        panel.scale = (tile, tile, 1.0)
        panel.data.materials.append(material)
        curve = bpy.data.curves.new("SDS_T3_LABEL_" + definition["name"], type="FONT")
        curve.body = definition["label"]
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.15
        label = bpy.data.objects.new("SDS_T3_LABEL_" + definition["name"], curve)
        label.location = (x, -0.02, -tile * 0.5 - 0.20)
        label.rotation_euler = (math.pi / 2, 0.0, 0.0)
        label.data.materials.append(label_mat)
        scene.collection.objects.link(label)

    camera_data = bpy.data.cameras.new("SDS_T3_Camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = max(8.65, total_width + 1.25)
    camera = bpy.data.objects.new("SDS_T3_Camera", camera_data)
    camera.location = (0.0, -12.0, 0.0)
    camera.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(camera)
    scene.camera = camera
    spread = max(4.2, total_width * 0.42)
    for name, location, energy, size in (
        ("SDS_T3_Key", (-spread, -6.4, 4.6), 430.0, 5.0),
        ("SDS_T3_Fill", (spread, -6.4, 3.2), 320.0, 5.0),
        ("SDS_T3_Low", (0.0, -6.6, -3.8), 210.0, 4.0),
    ):
        light_data = bpy.data.lights.new(name, "AREA")
        light_data.energy = energy
        light_data.shape = "DISK"
        light_data.size = size
        light = bpy.data.objects.new(name, light_data)
        light.location = location
        light.rotation_euler = (Vector((0.0, 0.0, 0.0)) - light.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)
    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 760
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.filepath = str(PREVIEWS / "SDS-Texture-Template-v3.png")


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_dirs():
    for folder in (OUT, PREVIEWS, REPORTS, RECOVERY):
        folder.mkdir(parents=True, exist_ok=True)
    if BLEND_PATH.exists():
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = RECOVERY / f"{BLEND_PATH.stem}-previous-{stamp}.blend"
        shutil.copy2(BLEND_PATH, backup)
        print("BACKUP", backup, flush=True)


def write_readme(manifest):
    lines = [
        "# SDS-Texture-Template-v3",
        "",
        "这是从 `SDS-Procedural-v2` 拆出的模板资产。核心变化不是继续堆叠单体的材质节点，而是把流程分成两层：",
        "",
        "1. `SDS_Tex_*`：只负责每种材质的纹理生成，输出结构高度、细节高度和各类语义遮罩。",
        "2. `SDS_IMG_Common`：统一执行高度合并、边缘/腔体、AO、粗糙度分层、颜色混合、Tint 和法线。",
        "",
        "## 为什么不是逐节点还原",
        "",
        "`BlanksInRow`、`WoodSquareFloor` 和 `BlueBrick` 的 SDS 图都没有解析断链。三图的 Height、AO、Roughness、Normal 共用同一条 `Slope Blur -> HBAO -> Quantize -> Levels` 后段。视觉差距来自 `Blur HQ`、`Slope Blur`、`HBAO`、`Curvature Smooth` 等邻域采样节点：Blender Shader Node 没有等价的逐像素邻域核，因此只能在生成层预先构造平滑结构与腔体，再用 Common 组近似同一语义。",
        "",
        "## 组契约",
        "",
        "- `SDS_Tex_BlanksInRow`：横向板条、逐行随机、柔和横向色带、细刷痕。",
        "- `SDS_Tex_GrayBrickWall`：顺砌错缝灰砖、逐砖随机、砂浆缝、倒角和底部潮污。",
        "- `SDS_Tex_WoodSquareFloor`：菱形拼花、斜接角板、板缝和定向木纹。",
        "- `SDS_Tex_RustMetalWall`：氧化斑块、剥落锈皮边缘、竖向锈痕和细坑。",
        "- `SDS_IMG_Common`：多套生成器共同实例化的唯一后段处理组。",
        "- `SDS_Gen_BlanksInRow`、`SDS_Gen_RustMetalWall`、`SDS_Gen_GrayBrickWall` 与 `SDS_Gen_WoodSquareFloor`：只做连线组合，输出六通道材质。",
        "",
        "## 当前材质",
        "",
        "| 材质 | 生成组 | 后段 |",
        "|---|---|---|",
        "| `SDS_T3_BlanksInRow` | `SDS_Tex_BlanksInRow` | `SDS_IMG_Common` |",
        "| `SDS_T3_RustMetalWall` | `SDS_Tex_RustMetalWall` | `SDS_IMG_Common` |",
        "| `SDS_T3_WoodSquareFloor` | `SDS_Tex_WoodSquareFloor` | `SDS_IMG_Common` |",
        "| `SDS_T3_GrayBrickWall` | `SDS_Tex_GrayBrickWall` | `SDS_IMG_Common` |",
        "",
        "`SDS_T3_BlanksInRow` 是唯一保留的 BlanksInRow 材质；原先的种子/配色变体已移除。`SDS_T3_RustMetalWall` 是新的原创生成链，用同一组语义输入接入 Common，不采样任何贴图。",
        "",
        "`SDS_T3_GrayBrickWall` 使用 8x16 顺砌错缝、逐砖随机、砂浆缝和倒角，再通过 Common 得到中性灰调色板。它参考 `BlueBrick.sbs` 的顺砌结构和表面层次，但独立重设为灰砖，不复用蓝砖颜色。",
        "",
        "## 通道对照（SDS vs Blender）",
        "",
        "报告见 `reports/ab_compare.json`，视觉对照见 `reports/ab_visuals/`。数值为 SDS 与 Blender 通道直方图距离，越低越接近。",
        "",
        "| 材质 | BaseColor | Height | Roughness | AO |",
        "|---|---:|---:|---:|---:|",
        "| BlanksInRow | 0.3865 | 0.3633 | 0.2756 | 0.3553 |",
        "| WoodSquareFloor | 0.5381 | 0.2537 | 0.4512 | 0.1808 |",
        "",
        "GrayBrickWall 与 RustMetalWall 尚无 SDS 对照图：灰砖是 BlueBrick 结构的灰调衍生，锈蚀金属是原创材质，均不与参考图做颜色等价判断。",
        "",
        "## 文件",
        "",
        "- `SDS-Texture-Template-v3.blend`：九组节点、四个材质和 4 面板预览场景。",
        "- `previews/SDS-Texture-Template-v3.png`：模板预览。",
        "- `reports/build.json`：组契约、材质参数、来源和哈希。",
        "- `reports/verification.json`：结构、连线、预览和路径验证。",
        "- `reports/ab_compare.json`、`reports/ab_visuals/`：已有 SDS 材质的分通道指标和对照图。",
        "- `recovery/`：与正式文件哈希一致的恢复副本，并保留重建前版本。",
        "",
        "## 下一轮",
        "",
        "新增材质时优先新增 `SDS_Tex_<Name>`，让它输出同一组语义信号，再实例化 `SDS_IMG_Common`。不要在每种材质里复制后段；只有确实需要新的邻域语义时，才扩展 Common 的输入契约。",
        "",
        "参考案例已整理在 `Data/261018-PCG-Textures/261019-SD-Reference-Expansion`；原始 SDS 图仍为只读源。",
        "",
        f"- SDS 源：`{manifest['source_root']}`",
        f"- 构建时间：`{manifest['created']}`",
        f"- Blender：`{manifest['blender']}`",
    ]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    build_common()
    build_blanks_tex()
    build_brick_tex()
    build_rust_tex()
    build_wood_tex()
    build_blanks_gen()
    build_brick_gen()
    build_rust_gen()
    build_wood_gen()
    materials = [(definition, v1.make_material(definition)) for definition in MATERIALS]
    make_preview(materials)
    bpy.data.texts.new("SDS_T3_README").write("SDS-Texture-Template-v3\nGeneration layer + SDS_IMG_Common shared refinement.\n")
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    main_hash = sha256(BLEND_PATH)
    recovery = RECOVERY / BLEND_PATH.name
    shutil.copy2(BLEND_PATH, recovery)
    if sha256(recovery) != main_hash:
        raise RuntimeError("Recovery copy hash mismatch")
    manifest = {
        "schema": "lab-b.sds-texture-template.v3",
        "created": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "source_root": "C:\\Programs\\Adobe\\SDS",
        "reference_library": str(PROJECT / "Data" / "261018-PCG-Textures" / "261019-SD-Reference-Expansion"),
        "output_blend": str(BLEND_PATH),
        "blender": bpy.app.version_string,
        "materials": [
            {"name": d["name"], "generator": d["group"], "source": d["source"], "params": d["params"], "node_count": len(bpy.data.node_groups[d["group"]].nodes)}
            for d, _ in materials
        ],
        "groups": {
            g.name: {
                "nodes": len(g.nodes),
                "inputs": [s.name for s in g.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "INPUT"],
                "outputs": [s.name for s in g.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"],
            }
            for g in bpy.data.node_groups if g.name.startswith("SDS_")
        },
        "common_post_contract": {
            "group": "SDS_IMG_Common",
            "consumers": ["SDS_Gen_BlanksInRow", "SDS_Gen_RustMetalWall", "SDS_Gen_WoodSquareFloor", "SDS_Gen_GrayBrickWall"],
            "generation_outputs": ["Structure Height", "Detail Height", "Edge Distance", "Face Mask", "Seam Mask", "Seam Soft", "Bevel Lip", "Cell Random", "Cell Random B", "Broad Tone", "Fine Streak", "Grime Mask"],
            "outputs": ["BaseColor", "Height", "Roughness", "Metallic", "Normal", "AO"],
        },
        "recovery": {"path": str(recovery), "sha256": main_hash},
        "notes": [
            "SDS_IMG_Common is instantiated once per generator, not copied per material.",
            "Neighbourhood operators from SDS are approximated by generated masks and a shared height/cavity stage.",
            "No image textures are sampled by the procedural generators.",
            "SDS_T3_RustMetalWall is an original Lab-B procedural drift from the shared image-refinement template.",
        ],
    }
    (REPORTS / "build.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_readme(manifest)
    print("__SDS_T3_BUILT__", BLEND_PATH, flush=True)


if __name__ == "__main__":
    main()
