"""Build SD-Reference-Expansion-v1: eight reference-driven procedural materials."""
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

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "261019-SD-Reference-Expansion"
BLEND_PATH = OUT / "SD-Reference-Expansion-v1.blend"
PREVIEWS = OUT / "previews"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"
REFERENCES = OUT / "references"

V2_PATH = Path(__file__).with_name("build_sds_procedural_v2.py")
spec = importlib.util.spec_from_file_location("sds_v2_expansion", V2_PATH)
v2 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v2)
v1 = v2.v1

N = v2.N
L = v2.L
M = v2.M
M3 = v2.M3
VM = v2.VM
vscale = v2.vscale
noise_fac = v2.noise_fac
mix_color = v2.mix_color
smooth = v2.smooth
map_range_node = v2.map_range_node
white_noise = v2.white_noise
cell_random = v2.cell_random
grid_coords = v2.grid_coords
edge_band = v2.edge_band
apply_uv = v2.apply_uv
bump_from_height = v2.bump_from_height
generator_shell = v2.generator_shell
finish_group = v2.finish_group
make_material = v2.make_material
add_float = v1.add_float
add_color = v1.add_color


def clamp01(tree, value, loc=(0, 0), label=None):
    return M(tree, "ADD", value, 0.0, loc, clamp=True, label=label)


def sep_xyz(tree, vector, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeSeparateXYZ", loc, label)
    L(tree, vector, node.inputs["Vector"])
    return node


def voronoi_node(tree, vector, scale, feature="F1", randomness=1.0, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeTexVoronoi", loc, label)
    node.voronoi_dimensions = "3D"
    node.feature = feature
    L(tree, vector, node.inputs["Vector"])
    node.inputs["Scale"].default_value = float(scale)
    node.inputs["Randomness"].default_value = float(randomness)
    return node


def wave_node(tree, vector, scale, distortion=0.0, detail=3.0, direction="X", loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeTexWave", loc, label)
    node.wave_type = "BANDS"
    node.bands_direction = direction
    L(tree, vector, node.inputs["Vector"])
    for name, value in (("Scale", scale), ("Distortion", distortion), ("Detail", detail), ("Detail Scale", 2.0)):
        if isinstance(value, (int, float)):
            node.inputs[name].default_value = float(value)
        else:
            L(tree, value, node.inputs[name])
    node.inputs["Detail Roughness"].default_value = 0.55
    return node.outputs["Factor"]


def ao_channel(tree, raw, strength, loc=(0, 0)):
    return v1.ao_mix(tree, clamp01(tree, raw, (loc[0] - 180, loc[1])), strength, loc)


def build_plaster():
    tree = generator_shell(
        "SD_Gen_Plaster",
        "SD plaster wall: cloud mottling, sparse crack networks, paint-chip peeling, "
        "fine grain -> BaseColor/Height/Roughness/Metallic/Normal/AO.",
    )
    add_float(tree, "Stain Scale", 3.6, 0.1, 30.0, "Scale of the broad damp/stain cloud.")
    add_float(tree, "Crack Scale", 7.0, 1.0, 60.0, "Voronoi edge scale for hairline cracks.")
    add_float(tree, "Chip Amount", 0.55, 0.0, 1.0, "How much peeling paint is exposed.")
    add_color(tree, "Plaster Color", (0.70, 0.67, 0.62, 1.0), "Clean plaster base.")
    add_color(tree, "Stain Color", (0.40, 0.37, 0.33, 1.0), "Damp and dirt cloud colour.")
    add_color(tree, "Chip Color", (0.52, 0.48, 0.42, 1.0), "Exposed under-layer of chipped paint.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    coarse = noise_fac(tree, uv, inp.outputs["Stain Scale"], 6.0, 0.62, 0.18, (-2200, 720), "Plaster_Cloud")
    fine = noise_fac(tree, uv, 42.0, 10.0, 0.58, 0.0, (-2200, 540), "Plaster_Grain")

    peel_field = noise_fac(tree, uv, 6.0, 9.0, 0.66, 0.30, (-2200, 340), "Peel_Field")
    peel_lo = M(tree, "SUBTRACT", 0.60, M(tree, "MULTIPLY", inp.outputs["Chip Amount"], 0.12, (-2050, 160)), (-1900, 160))
    peel_hi = M(tree, "ADD", peel_lo, 0.07, (-1760, 160))
    peel = smooth(tree, peel_field, peel_lo, peel_hi, (-1600, 300), "Peel_Mask")

    crack_v = voronoi_node(tree, uv, 7.0, "DISTANCE_TO_EDGE", 1.0, (-2200, 80), "Crack_Voronoi")
    crack_line = M(tree, "SUBTRACT", 1.0, smooth(tree, crack_v.outputs["Distance"], 0.0, 0.010, (-1700, 80)), (-1500, 80), label="Crack_Line")
    sprinkle = smooth(tree, coarse, 0.52, 0.68, (-1700, -60), "Crack_Region")
    crack = M(tree, "MULTIPLY", crack_line, sprinkle, (-1300, 40), label="Cracks")

    c1 = mix_color(tree, M3(tree, "MULTIPLY_ADD", coarse, 0.35, 0.12, (-1550, 660)), inp.outputs["Plaster Color"], inp.outputs["Stain Color"], "MIX", (-1300, 700), "Plaster_Mottle")
    c2 = mix_color(tree, M(tree, "MULTIPLY", peel, 0.78, (-1350, 560)), c1, inp.outputs["Chip Color"], "MIX", (-1100, 700), "Peel_Color")
    c3 = mix_color(tree, M(tree, "MULTIPLY", crack, 0.40, (-1150, 500)), c2, (0.16, 0.145, 0.125, 1.0), "MIX", (-900, 700), "Crack_Color")
    base = vscale(tree, c3, inp.outputs["Tint"], (-650, 700), "Plaster_Tint")

    h = M3(tree, "MULTIPLY_ADD", fine, 0.12, 0.52, (-1400, 260))
    h = M3(tree, "MULTIPLY_ADD", coarse, 0.05, h, (-1250, 260))
    h = M3(tree, "MULTIPLY_ADD", peel, -0.16, h, (-1100, 260))
    h = M3(tree, "MULTIPLY_ADD", crack, -0.22, h, (-950, 260))
    height = clamp01(tree, h, (-800, 260), "Plaster_Height")

    rough = M3(tree, "MULTIPLY_ADD", fine, 0.10, inp.outputs["Roughness"], (-1400, -80))
    rough = M3(tree, "MULTIPLY_ADD", peel, 0.12, rough, (-1250, -80))
    rough = M3(tree, "MULTIPLY_ADD", crack, 0.15, rough, (-1100, -80))
    rough = clamp01(tree, rough, (-950, -80), "Plaster_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", crack, -0.30, 1.0, (-1250, -320))
    ao_raw = M3(tree, "MULTIPLY_ADD", peel, -0.18, ao_raw, (-1100, -320))
    ao_raw = M3(tree, "MULTIPLY_ADD", fine, -0.10, ao_raw, (-950, -320))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -320))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.08, (-520, -520))
    finish_group(tree, base, height, rough, inp.outputs["Metallic"], normal, ao)


def build_rust():
    tree = generator_shell(
        "SD_Gen_RustMetal",
        "SD layered rust: broad oxidation clouds, peeling edge bands, an anisotropic "
        "streak field, pits and grain -> six channel output.",
    )
    add_float(tree, "Rust Scale", 4.2, 0.4, 30.0, "Broad oxidation cloud scale.")
    add_float(tree, "Peel Scale", 12.0, 1.0, 80.0, "Scale of lifted rust flakes.")
    add_float(tree, "Grain Scale", 38.0, 4.0, 160.0, "Fine pitted metal grain scale.")
    add_float(tree, "Rust Amount", 0.65, 0.0, 1.0, "Coverage of the oxidation mask.")
    add_color(tree, "Metal Color", (0.34, 0.33, 0.31, 1.0), "Clean metal base.")
    add_color(tree, "Rust Color", (0.36, 0.16, 0.07, 1.0), "Main orange-brown rust.")
    add_color(tree, "Deep Rust Color", (0.15, 0.07, 0.035, 1.0), "Dark corroded pits.")
    add_color(tree, "Edge Color", (0.56, 0.29, 0.10, 1.0), "Lifted flake highlight.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    rust_field = noise_fac(tree, uv, inp.outputs["Rust Scale"], 10.0, 0.68, 0.55, (-2200, 700), "Rust_Cloud")
    low = M(tree, "SUBTRACT", 0.56, M(tree, "MULTIPLY", inp.outputs["Rust Amount"], 0.24, (-2050, 560)), (-1900, 560))
    high = M(tree, "ADD", low, 0.10, (-1760, 560))
    rust = smooth(tree, rust_field, low, high, (-1600, 660), "Rust_Mask")

    peel_field = noise_fac(tree, uv, inp.outputs["Peel Scale"], 8.0, 0.65, 0.38, (-2200, 420), "Peel_Field")
    peel = smooth(tree, peel_field, 0.52, 0.62, (-1900, 420), "Peel_Mask")
    peel = M(tree, "MULTIPLY", peel, rust, (-1700, 420), label="Rust_Flakes")
    e1 = smooth(tree, peel_field, 0.50, 0.56, (-1900, 280), "Peel_Edge_A")
    e2 = smooth(tree, peel_field, 0.56, 0.62, (-1900, 160), "Peel_Edge_B")
    peel_edge = M(tree, "SUBTRACT", e1, e2, (-1700, 220), clamp=True, label="Peel_Edge")

    aniso = VM(tree, "MULTIPLY", uv, (1.0, 0.18, 1.0), (-2200, 0), "Rust_Streak_Coords")
    streak = noise_fac(tree, aniso, 6.0, 10.0, 0.62, 1.0, (-2000, 0), "Rust_Streak")
    fine = noise_fac(tree, uv, inp.outputs["Grain Scale"], 12.0, 0.58, 0.0, (-2000, -180), "Rust_Grain")

    metal_tint = mix_color(tree, M(tree, "MULTIPLY", streak, 0.35, (-1550, 560)), inp.outputs["Metal Color"], (0.22, 0.21, 0.20, 1.0), "MIX", (-1300, 600), "Metal_Tint")
    rust_col = mix_color(tree, fine, inp.outputs["Rust Color"], inp.outputs["Deep Rust Color"], "MIX", (-1300, 440), "Rust_Color_Mix")
    c = mix_color(tree, rust, metal_tint, rust_col, "MIX", (-1050, 600), "Rust_Blend")
    c = mix_color(tree, M(tree, "MULTIPLY", peel_edge, 0.70, (-1100, 360)), c, inp.outputs["Edge Color"], "MIX", (-820, 600), "Flake_Edge_Color")
    base = vscale(tree, c, inp.outputs["Tint"], (-600, 600), "Rust_Tint")

    metallic = M(tree, "MULTIPLY", inp.outputs["Metallic"], M(tree, "SUBTRACT", 1.0, M(tree, "MULTIPLY", rust, 0.92, (-1250, 40)), (-1100, 40)), (-950, 40))
    metallic = clamp01(tree, metallic, (-800, 40), "Rust_Metallic")

    h = M3(tree, "MULTIPLY_ADD", rust, 0.09, 0.50, (-1350, -140))
    h = M3(tree, "MULTIPLY_ADD", peel_edge, 0.07, h, (-1200, -140))
    h = M3(tree, "MULTIPLY_ADD", fine, 0.07, h, (-1050, -140))
    h = M3(tree, "MULTIPLY_ADD", streak, -0.035, h, (-900, -140))
    height = clamp01(tree, h, (-750, -140), "Rust_Height")

    rough = M3(tree, "MULTIPLY_ADD", rust, 0.28, inp.outputs["Roughness"], (-1350, -340))
    rough = M3(tree, "MULTIPLY_ADD", peel_edge, 0.06, rough, (-1200, -340))
    rough = M3(tree, "MULTIPLY_ADD", fine, 0.10, rough, (-1050, -340))
    rough = clamp01(tree, rough, (-900, -340), "Rust_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", rust, -0.10, 1.0, (-1350, -540))
    ao_raw = M3(tree, "MULTIPLY_ADD", fine, -0.10, ao_raw, (-1200, -540))
    ao_raw = M3(tree, "MULTIPLY_ADD", peel_edge, -0.12, ao_raw, (-1050, -540))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -540))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.12, (-520, -720))
    finish_group(tree, base, height, rough, metallic, normal, ao)


def build_cloth():
    tree = generator_shell(
        "SD_Gen_ClothWeave",
        "SD fabric generator: warp/weft sine profiles, per-cell over-under parity, "
        "thread colour randomness and fuzz -> six channel output.",
    )
    add_float(tree, "Threads", 46.0, 4.0, 200.0, "Warp and weft thread count across the tile.")
    add_float(tree, "Fuzz", 0.45, 0.0, 1.0, "Fine fibre fuzz on top of the weave.")
    add_color(tree, "Warp Color", (0.42, 0.36, 0.30, 1.0), "Warp thread colour.")
    add_color(tree, "Weft Color", (0.36, 0.31, 0.26, 1.0), "Weft thread colour.")
    add_color(tree, "Shadow Color", (0.15, 0.12, 0.10, 1.0), "Deep gap between threads.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    sep = sep_xyz(tree, uv, (-2300, 620), "Cloth_UV")
    freq = M(tree, "MULTIPLY", inp.outputs["Threads"], math.tau, (-2150, 700), label="Thread_Frequency")
    sx = M(tree, "SINE", M(tree, "MULTIPLY", sep.outputs["X"], freq, (-2020, 660)), None, (-1880, 660), label="Warp_Sine")
    sy = M(tree, "SINE", M(tree, "MULTIPLY", sep.outputs["Y"], freq, (-2020, 560)), None, (-1880, 560), label="Weft_Sine")
    wx = smooth(tree, sx, -0.55, 0.85, (-1720, 660), "Warp_Profile")
    wy = smooth(tree, sy, -0.55, 0.85, (-1720, 560), "Weft_Profile")

    gx = M(tree, "FLOOR", M(tree, "MULTIPLY", sep.outputs["X"], inp.outputs["Threads"], (-2050, 420)), None, (-1900, 420), label="Thread_X")
    gy = M(tree, "FLOOR", M(tree, "MULTIPLY", sep.outputs["Y"], inp.outputs["Threads"], (-2050, 320)), None, (-1900, 320), label="Thread_Y")
    parity = M(tree, "MODULO", M(tree, "ADD", gx, gy, (-1750, 380)), 2.0, (-1600, 380), label="Weave_Parity")
    checker = M(tree, "GREATER_THAN", parity, 0.5, (-1450, 380), label="Over_Under")
    lift = M3(tree, "MULTIPLY_ADD", checker, M(tree, "SUBTRACT", wx, wy, (-1500, 500)), wy, (-1300, 470))
    gap = M(tree, "SUBTRACT", 1.0, M(tree, "MAXIMUM", wx, wy, (-1500, 200)), (-1350, 200), clamp=True, label="Weave_Gap")

    r = cell_random(tree, gx, gy, inp.outputs["Seed"], (-1750, 120), "Thread_Random")
    amp = M3(tree, "MULTIPLY_ADD", r, 0.30, 0.80, (-1550, 240))
    lift = M(tree, "MULTIPLY", lift, amp, (-1150, 470), label="Thread_Amplitude")
    thread_scale = M3(tree, "MULTIPLY_ADD", r, 0.35, 0.82, (-1550, 120))
    thread_col = mix_color(tree, r, inp.outputs["Warp Color"], inp.outputs["Weft Color"], "MIX", (-1300, 420), "Thread_Color")
    thread_col = vscale(tree, thread_col, thread_scale, (-1100, 420), "Thread_Value")
    base = mix_color(tree, M(tree, "MULTIPLY", gap, 0.65, (-1100, 260)), thread_col, inp.outputs["Shadow Color"], "MIX", (-860, 460), "Weave_Shadow")
    base = vscale(tree, base, inp.outputs["Tint"], (-620, 460), "Cloth_Tint")

    fuzz_noise = noise_fac(tree, uv, 95.0, 12.0, 0.60, 0.0, (-2000, -80), "Cloth_Fuzz")
    fuzz = M(tree, "MULTIPLY", fuzz_noise, inp.outputs["Fuzz"], (-1650, -80), label="Fuzz_Amount")

    h = M3(tree, "MULTIPLY_ADD", lift, 0.24, 0.44, (-1400, -140))
    h = M3(tree, "MULTIPLY_ADD", fuzz, 0.10, h, (-1250, -140))
    h = M3(tree, "MULTIPLY_ADD", gap, -0.05, h, (-1100, -140))
    height = clamp01(tree, h, (-950, -140), "Cloth_Height")

    rough = M3(tree, "MULTIPLY_ADD", fuzz, 0.10, inp.outputs["Roughness"], (-1400, -340))
    rough = M3(tree, "MULTIPLY_ADD", gap, 0.06, rough, (-1250, -340))
    rough = clamp01(tree, rough, (-1100, -340), "Cloth_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", gap, -0.35, 1.0, (-1400, -540))
    ao_raw = M3(tree, "MULTIPLY_ADD", fuzz, -0.08, ao_raw, (-1250, -540))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -540))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.06, (-520, -720))
    finish_group(tree, base, height, rough, inp.outputs["Metallic"], normal, ao)


def build_tiles():
    tree = generator_shell(
        "SD_Gen_OldTiles",
        "SD old tiles: tile grid with grout and bevel, per-tile colour, stains, "
        "edge chips and crack networks -> six channel output.",
    )
    add_float(tree, "Columns", 16.0, 1.0, 32.0, "Tiles across the UV tile.")
    add_float(tree, "Rows", 16.0, 1.0, 32.0, "Tile rows across the UV tile.")
    add_float(tree, "Grout Width", 0.02, 0.0, 0.30, "Grout gap in cell units.")
    add_float(tree, "Bevel Width", 0.10, 0.0, 0.40, "Rounded tile edge width.")
    add_float(tree, "Chip Amount", 0.55, 0.0, 1.0, "How much of the tile edge breaks away.")
    add_color(tree, "Tile A", (0.45, 0.12, 0.10, 1.0), "Red glazed tile.")
    add_color(tree, "Tile B", (0.30, 0.07, 0.06, 1.0), "Dark red glazed tile.")
    add_color(tree, "Tile C", (0.62, 0.52, 0.40, 1.0), "Pale worn tile.")
    add_color(tree, "Grout Color", (0.30, 0.27, 0.24, 1.0), "Recessed grout.")
    add_color(tree, "Chip Color", (0.55, 0.48, 0.40, 1.0), "Broken tile body.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    g = grid_coords(tree, uv, inp.outputs["Columns"], inp.outputs["Rows"], False, (-2200, 440))
    face, _seam = edge_band(tree, g["edge"], inp.outputs["Grout Width"], inp.outputs["Bevel Width"], (-1500, 480))
    grout = M(tree, "SUBTRACT", 1.0, face, (-1250, 520), clamp=True, label="Grout_Mask")

    r1 = cell_random(tree, g["col"], g["row"], inp.outputs["Seed"], (-2050, 760), "Tile_Random_A")
    r2 = cell_random(tree, g["col"], g["row"], inp.outputs["Seed"], (-2050, 620), "Tile_Random_B", offset=17.3)
    tile_ab = mix_color(tree, r1, inp.outputs["Tile A"], inp.outputs["Tile B"], "MIX", (-1800, 760), "Tile_Plane_A_B")
    tile_abc = mix_color(tree, smooth(tree, r2, 0.45, 0.85, (-1800, 620)), tile_ab, inp.outputs["Tile C"], "MIX", (-1550, 760), "Tile_Plane_C")

    coarse = noise_fac(tree, uv, 3.2, 8.0, 0.62, 0.20, (-2050, 300), "Tile_Stain_Cloud")
    mid = noise_fac(tree, uv, 13.0, 10.0, 0.58, 0.15, (-2050, 140), "Tile_Stain_Mid")
    fine = noise_fac(tree, uv, 48.0, 12.0, 0.55, 0.0, (-2050, -20), "Tile_Grain")

    stain = smooth(tree, coarse, 0.48, 0.70, (-1700, 300), "Stain_Mask")
    tile_col = mix_color(tree, M(tree, "MULTIPLY", stain, 0.42, (-1450, 520)), tile_abc, (0.21, 0.19, 0.16, 1.0), "MIX", (-1200, 760), "Stain_Color")

    edge_prox = M(tree, "SUBTRACT", 1.0, smooth(tree, g["edge"], 0.0, 0.10, (-1750, 100), "Edge_Proximity_A"), (-1550, 100), clamp=True, label="Edge_Proximity")
    chip_thr = M3(tree, "MULTIPLY_ADD", inp.outputs["Chip Amount"], 0.10, 0.54, (-1650, -60))
    chip_hi = M(tree, "ADD", chip_thr, 0.05, (-1480, -60))
    chip = M(tree, "MULTIPLY", edge_prox, smooth(tree, fine, chip_thr, chip_hi, (-1300, -60), "Chip_Field"), (-1100, 60), label="Tile_Chips")

    crack_v = voronoi_node(tree, uv, 22.0, "DISTANCE_TO_EDGE", 1.0, (-2050, -260), "Tile_Crack_Voronoi")
    crack_line = M(tree, "SUBTRACT", 1.0, smooth(tree, crack_v.outputs["Distance"], 0.0, 0.012, (-1650, -260)), (-1450, -260), label="Tile_Crack_Line")
    crack_region = smooth(tree, mid, 0.52, 0.68, (-1650, -400), "Crack_Region")
    crack = M(tree, "MULTIPLY", M(tree, "MULTIPLY", crack_line, crack_region, (-1250, -280)), face, (-1050, -280), label="Tile_Cracks")

    c = mix_color(tree, M(tree, "MULTIPLY", chip, 0.80, (-1000, 620)), tile_col, inp.outputs["Chip Color"], "MIX", (-760, 760), "Chip_Color")
    c = mix_color(tree, M(tree, "MULTIPLY", grout, 0.92, (-760, 540)), c, inp.outputs["Grout Color"], "MIX", (-520, 760), "Grout_Color")
    base = vscale(tree, c, inp.outputs["Tint"], (-300, 760), "Tiles_Tint")

    h = M3(tree, "MULTIPLY_ADD", face, 0.45, 0.30, (-1400, -120))
    h = M3(tree, "MULTIPLY_ADD", fine, 0.05, h, (-1250, -120))
    h = M3(tree, "MULTIPLY_ADD", grout, -0.22, h, (-1100, -120))
    h = M3(tree, "MULTIPLY_ADD", chip, -0.18, h, (-950, -120))
    h = M3(tree, "MULTIPLY_ADD", crack, -0.10, h, (-800, -120))
    height = clamp01(tree, h, (-650, -120), "Tiles_Height")

    rough = M3(tree, "MULTIPLY_ADD", grout, 0.15, inp.outputs["Roughness"], (-1400, -340))
    rough = M3(tree, "MULTIPLY_ADD", stain, 0.08, rough, (-1250, -340))
    rough = clamp01(tree, rough, (-1100, -340), "Tiles_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", grout, -0.55, 1.0, (-1400, -540))
    ao_raw = M3(tree, "MULTIPLY_ADD", chip, -0.22, ao_raw, (-1250, -540))
    ao_raw = M3(tree, "MULTIPLY_ADD", crack, -0.15, ao_raw, (-1100, -540))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -540))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.10, (-520, -720))
    finish_group(tree, base, height, rough, inp.outputs["Metallic"], normal, ao)


def build_marble():
    tree = generator_shell(
        "BL_Gen_Marble",
        "Native Blender marble: distorted wave veins, cloud variation and fine grain -> "
        "six channel output.",
    )
    add_color(tree, "Stone Color", (0.79, 0.78, 0.75, 1.0), "Pale marble body.")
    add_color(tree, "Warm Color", (0.67, 0.62, 0.54, 1.0), "Warm cloud variation.")
    add_color(tree, "Vein Color", (0.28, 0.29, 0.30, 1.0), "Dark grey vein.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    vein_wave = wave_node(tree, uv, 3.2, 11.0, 7.0, "X", (-2200, 720), "Marble_Vein_Wave")
    vein = smooth(tree, vein_wave, 0.86, 0.98, (-1900, 720), "Marble_Vein")
    fine_wave = wave_node(tree, uv, 9.0, 4.0, 4.0, "DIAGONAL", (-2200, 540), "Marble_Fine_Wave")
    fine_vein = smooth(tree, fine_wave, 0.88, 0.99, (-1900, 540), "Marble_Fine_Vein")
    cloud = noise_fac(tree, uv, 4.0, 8.0, 0.62, 0.20, (-2200, 360), "Marble_Cloud")
    grain = noise_fac(tree, uv, 60.0, 8.0, 0.55, 0.0, (-2200, 180), "Marble_Grain")

    c = mix_color(tree, M(tree, "MULTIPLY", cloud, 0.22, (-1750, 420)), inp.outputs["Stone Color"], inp.outputs["Warm Color"], "MIX", (-1500, 640), "Marble_Cloud_Color")
    c = mix_color(tree, M(tree, "MULTIPLY", vein, 0.42, (-1500, 520)), c, inp.outputs["Vein Color"], "MIX", (-1250, 640), "Marble_Vein_Color")
    c = mix_color(tree, M(tree, "MULTIPLY", fine_vein, 0.25, (-1250, 420)), c, (0.48, 0.47, 0.45, 1.0), "MIX", (-1000, 640), "Marble_Fine_Color")
    base = vscale(tree, c, inp.outputs["Tint"], (-760, 640), "Marble_Tint")

    h = M3(tree, "MULTIPLY_ADD", vein, 0.012, 0.50, (-1450, 240))
    h = M3(tree, "MULTIPLY_ADD", grain, 0.012, h, (-1300, 240))
    height = clamp01(tree, h, (-1150, 240), "Marble_Height")

    rough = M3(tree, "MULTIPLY_ADD", vein, 0.05, inp.outputs["Roughness"], (-1450, 40))
    rough = M3(tree, "MULTIPLY_ADD", grain, 0.04, rough, (-1300, 40))
    rough = clamp01(tree, rough, (-1150, 40), "Marble_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", vein, -0.04, 1.0, (-1450, -160))
    ao_raw = M3(tree, "MULTIPLY_ADD", fine_vein, -0.03, ao_raw, (-1300, -160))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -360))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.04, (-520, -540))
    finish_group(tree, base, height, rough, inp.outputs["Metallic"], normal, ao)


def build_bark():
    tree = generator_shell(
        "BL_Gen_Bark",
        "Native Blender bark: anisotropic ridged noise, vertical fissures and grain -> "
        "six channel output.",
    )
    add_color(tree, "Bark Light", (0.35, 0.27, 0.18, 1.0), "Raised bark ridge.")
    add_color(tree, "Bark Dark", (0.13, 0.095, 0.065, 1.0), "Deep fissure.")
    add_color(tree, "Bark Grey", (0.26, 0.25, 0.21, 1.0), "Dry grey weathering.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    aniso = VM(tree, "MULTIPLY", uv, (8.0, 1.0, 1.0), (-2250, 660), "Bark_Anisotropic_Coords")
    ridge_noise = noise_fac(tree, aniso, 3.0, 10.0, 0.65, 1.2, (-2000, 720), "Bark_Ridge_Noise")
    ridge_wave = wave_node(tree, aniso, 4.0, 5.0, 4.0, "X", (-2050, 520), "Bark_Ridge_Wave")
    ridge = M3(tree, "MULTIPLY_ADD", ridge_wave, 0.45, M(tree, "MULTIPLY", ridge_noise, 0.55, (-1850, 640), label="Bark_Ridge_Base"), (-1650, 660), label="Bark_Ridge")
    fissure = M(tree, "SUBTRACT", 1.0, ridge, (-1450, 660), clamp=True, label="Bark_Fissure")
    fine = noise_fac(tree, uv, 35.0, 10.0, 0.55, 0.0, (-2050, 320), "Bark_Grain")

    c = mix_color(tree, M(tree, "MULTIPLY", fissure, 0.75, (-1600, 500)), inp.outputs["Bark Light"], inp.outputs["Bark Dark"], "MIX", (-1380, 620), "Bark_Ridge_Color")
    c = mix_color(tree, M(tree, "MULTIPLY", fine, 0.30, (-1380, 420)), c, inp.outputs["Bark Grey"], "MIX", (-1140, 620), "Bark_Weathering")
    base = vscale(tree, c, inp.outputs["Tint"], (-850, 620), "Bark_Tint")

    h = M3(tree, "MULTIPLY_ADD", ridge, 0.42, 0.30, (-1450, 240))
    h = M3(tree, "MULTIPLY_ADD", fine, 0.15, h, (-1300, 240))
    height = clamp01(tree, h, (-1150, 240), "Bark_Height")
    rough = M3(tree, "MULTIPLY_ADD", fine, 0.06, inp.outputs["Roughness"], (-1450, 40))
    rough = clamp01(tree, rough, (-1300, 40), "Bark_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", fissure, -0.45, 1.0, (-1450, -160))
    ao_raw = M3(tree, "MULTIPLY_ADD", fine, -0.15, ao_raw, (-1300, -160))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -360))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.18, (-520, -540))
    finish_group(tree, base, height, rough, inp.outputs["Metallic"], normal, ao)


def build_terrazzo():
    tree = generator_shell(
        "BL_Gen_Terrazzo",
        "Native Blender terrazzo: two-scale Voronoi chips, per-chip palette, cement matrix -> "
        "six channel output.",
    )
    add_color(tree, "Chip A", (0.72, 0.69, 0.62, 1.0), "Cream aggregate chip.")
    add_color(tree, "Chip B", (0.20, 0.19, 0.18, 1.0), "Black aggregate chip.")
    add_color(tree, "Chip C", (0.48, 0.28, 0.20, 1.0), "Terracotta aggregate chip.")
    add_color(tree, "Chip D", (0.84, 0.83, 0.79, 1.0), "White aggregate chip.")
    add_color(tree, "Cement A", (0.42, 0.41, 0.38, 1.0), "Light cement matrix.")
    add_color(tree, "Cement B", (0.29, 0.28, 0.26, 1.0), "Darker cement cloud.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    main_v = voronoi_node(tree, uv, 8.5, "F1", 1.0, (-2250, 720), "Terrazzo_Main_Voronoi")
    small_v = voronoi_node(tree, uv, 24.0, "F1", 1.0, (-2250, 520), "Terrazzo_Small_Voronoi")
    chip_main = smooth(tree, main_v.outputs["Distance"], 0.018, 0.048, (-1950, 720), "Chip_Main")
    chip_small = smooth(tree, small_v.outputs["Distance"], 0.008, 0.022, (-1950, 520), "Chip_Small")
    coarse = noise_fac(tree, uv, 3.5, 8.0, 0.62, 0.18, (-2250, 320), "Terrazzo_Cloud")
    fine = noise_fac(tree, uv, 55.0, 10.0, 0.55, 0.0, (-2250, 160), "Terrazzo_Grain")
    gate = smooth(tree, coarse, 0.42, 0.62, (-1950, 320), "Small_Chip_Gate")
    chips = M(tree, "MAXIMUM", chip_main, M(tree, "MULTIPLY", chip_small, gate, (-1700, 460)), (-1500, 620), label="Terrazzo_Chips")
    gap = M(tree, "SUBTRACT", 1.0, chips, (-1300, 620), clamp=True, label="Terrazzo_Gap")

    scalar = sep_xyz(tree, main_v.outputs["Color"], (-1950, 820), "Chip_Random").outputs["X"]
    c1 = mix_color(tree, scalar, inp.outputs["Chip A"], inp.outputs["Chip B"], "MIX", (-1700, 820), "Chip_Palette_AB")
    c2 = mix_color(tree, smooth(tree, scalar, 0.45, 0.85, (-1700, 700)), c1, inp.outputs["Chip C"], "MIX", (-1450, 820), "Chip_Palette_C")
    chip_col = mix_color(tree, smooth(tree, scalar, 0.75, 1.0, (-1450, 700)), c2, inp.outputs["Chip D"], "MIX", (-1200, 820), "Chip_Palette_D")

    cement = mix_color(tree, M(tree, "MULTIPLY", coarse, 0.35, (-1450, 560)), inp.outputs["Cement A"], inp.outputs["Cement B"], "MIX", (-1200, 560), "Cement_Color")
    base = mix_color(tree, chips, cement, chip_col, "MIX", (-900, 760), "Terrazzo_Blend")
    base = vscale(tree, base, inp.outputs["Tint"], (-650, 760), "Terrazzo_Tint")

    h = M3(tree, "MULTIPLY_ADD", chips, 0.04, 0.50, (-1400, 260))
    h = M3(tree, "MULTIPLY_ADD", fine, 0.015, h, (-1250, 260))
    height = clamp01(tree, h, (-1100, 260), "Terrazzo_Height")
    rough = M3(tree, "MULTIPLY_ADD", gap, 0.18, inp.outputs["Roughness"], (-1400, 60))
    rough = M3(tree, "MULTIPLY_ADD", chips, 0.03, rough, (-1250, 60))
    rough = clamp01(tree, rough, (-1100, 60), "Terrazzo_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", gap, -0.22, 1.0, (-1400, -140))
    ao_raw = M3(tree, "MULTIPLY_ADD", fine, -0.05, ao_raw, (-1250, -140))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -340))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.05, (-520, -520))
    finish_group(tree, base, height, rough, inp.outputs["Metallic"], normal, ao)


def build_painted_metal():
    tree = generator_shell(
        "BL_Gen_PaintedMetal",
        "Native Blender painted metal: paint wear mask, fine scratches, exposed steel, "
        "edge grime -> six channel output.",
    )
    add_float(tree, "Wear", 0.45, 0.0, 1.0, "Amount of chipped and worn paint.")
    add_color(tree, "Paint Color", (0.10, 0.28, 0.30, 1.0), "Teal painted surface.")
    add_color(tree, "Metal Color", (0.40, 0.40, 0.39, 1.0), "Exposed steel.")
    add_color(tree, "Wear Color", (0.55, 0.55, 0.53, 1.0), "Bright worn edge.")

    inp = N(tree, "NodeGroupInput", (-2800, 0))
    uv = apply_uv(tree, inp)
    wear_field = noise_fac(tree, uv, 5.5, 9.0, 0.62, 0.28, (-2250, 700), "Paint_Wear_Field")
    low = M(tree, "SUBTRACT", 0.58, M(tree, "MULTIPLY", inp.outputs["Wear"], 0.12, (-2050, 560)), (-1900, 560))
    high = M(tree, "ADD", low, 0.05, (-1750, 560))
    chips = smooth(tree, wear_field, low, high, (-1580, 680), "Paint_Chips")

    scratch_v = voronoi_node(tree, uv, 26.0, "DISTANCE_TO_EDGE", 1.0, (-2250, 480), "Scratch_Voronoi")
    scratch_line = M(tree, "SUBTRACT", 1.0, smooth(tree, scratch_v.outputs["Distance"], 0.0, 0.010, (-1950, 480)), (-1750, 480), label="Scratch_Line")
    scratch_gate = smooth(tree, noise_fac(tree, uv, 3.5, 8.0, 0.60, 0.2, (-2250, 320), "Scratch_Gate_Noise"), 0.50, 0.70, (-1950, 320), "Scratch_Gate")
    scratch = M(tree, "MULTIPLY", scratch_line, scratch_gate, (-1550, 440), label="Paint_Scratches")
    chips = M(tree, "MAXIMUM", chips, M(tree, "MULTIPLY", scratch, 0.70, (-1350, 500)), (-1150, 600), label="Worn_Paint")
    fine = noise_fac(tree, uv, 65.0, 10.0, 0.55, 0.0, (-2250, 120), "Paint_Grain")

    c = mix_color(tree, chips, inp.outputs["Paint Color"], inp.outputs["Metal Color"], "MIX", (-1300, 760), "Paint_To_Metal")
    c = mix_color(tree, M(tree, "MULTIPLY", scratch, 0.60, (-1100, 640)), c, inp.outputs["Wear Color"], "MIX", (-860, 760), "Scratch_Wear_Color")
    base = vscale(tree, c, inp.outputs["Tint"], (-620, 760), "Painted_Tint")

    metallic = M3(tree, "MULTIPLY_ADD", chips, 0.90, M(tree, "MULTIPLY", inp.outputs["Metallic"], 0.10, (-1350, 340)), (-1150, 340))
    metallic = clamp01(tree, metallic, (-980, 340), "Painted_Metallic")

    h = M3(tree, "MULTIPLY_ADD", fine, 0.035, 0.55, (-1400, 160))
    h = M3(tree, "MULTIPLY_ADD", chips, -0.025, h, (-1250, 160))
    height = clamp01(tree, h, (-1100, 160), "Painted_Height")
    rough = M3(tree, "MULTIPLY_ADD", chips, 0.22, inp.outputs["Roughness"], (-1400, -40))
    rough = M3(tree, "MULTIPLY_ADD", fine, 0.06, rough, (-1250, -40))
    rough = clamp01(tree, rough, (-1100, -40), "Painted_Roughness")

    ao_raw = M3(tree, "MULTIPLY_ADD", chips, -0.08, 1.0, (-1400, -240))
    ao_raw = M3(tree, "MULTIPLY_ADD", fine, -0.04, ao_raw, (-1250, -240))
    ao = ao_channel(tree, ao_raw, inp.outputs["AO Strength"], (-700, -440))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.06, (-520, -620))
    finish_group(tree, base, height, rough, metallic, normal, ao)


def shell_params(scale=1.0, rotation=0.0, variation=0.5, seed=1.0, roughness=0.55, metallic=0.0, normal=1.0, ao=1.0):
    return {
        "Scale": scale,
        "Rotation": rotation,
        "Variation": variation,
        "Seed": seed,
        "Roughness": roughness,
        "Metallic": metallic,
        "Normal Strength": normal,
        "AO Strength": ao,
        "Tint": (1.0, 1.0, 1.0, 1.0),
    }


MATERIALS = [
    {
        "name": "SDS_Ref_PlasterWall",
        "group": "SD_Gen_Plaster",
        "label": "SD / Plaster Wall",
        "source": "https://80.lv/articles/realistic-plaster-wall-material-made-with-substance-3d-designer",
        "swatch": (0.52, 0.48, 0.43, 1.0),
        "params": {
            **shell_params(variation=0.55, seed=3.0, roughness=0.86, normal=0.95),
            "Stain Scale": 3.6,
            "Crack Scale": 7.0,
            "Chip Amount": 0.55,
            "Plaster Color": (0.70, 0.67, 0.62, 1.0),
            "Stain Color": (0.40, 0.37, 0.33, 1.0),
            "Chip Color": (0.52, 0.48, 0.42, 1.0),
        },
    },
    {
        "name": "SDS_Ref_RustMetal",
        "group": "SD_Gen_RustMetal",
        "label": "SD / Rust Metal",
        "source": "https://alicehalley.artstation.com/projects/y4RY6K",
        "swatch": (0.36, 0.22, 0.14, 1.0),
        "params": {
            **shell_params(variation=0.65, seed=11.0, roughness=0.60, metallic=0.85, normal=1.15),
            "Rust Scale": 4.2,
            "Peel Scale": 12.0,
            "Grain Scale": 38.0,
            "Rust Amount": 0.65,
            "Metal Color": (0.34, 0.33, 0.31, 1.0),
            "Rust Color": (0.36, 0.16, 0.07, 1.0),
            "Deep Rust Color": (0.15, 0.07, 0.035, 1.0),
            "Edge Color": (0.56, 0.29, 0.10, 1.0),
        },
    },
    {
        "name": "SDS_Ref_ClothWeave",
        "group": "SD_Gen_ClothWeave",
        "label": "SD / Cloth Weave",
        "source": "https://80.lv/articles/free-fabric-generator-for-substance",
        "swatch": (0.39, 0.34, 0.29, 1.0),
        "params": {
            **shell_params(variation=0.50, seed=5.0, roughness=0.82, normal=1.40),
            "Threads": 46.0,
            "Fuzz": 0.45,
            "Warp Color": (0.42, 0.36, 0.30, 1.0),
            "Weft Color": (0.36, 0.31, 0.26, 1.0),
            "Shadow Color": (0.15, 0.12, 0.10, 1.0),
        },
    },
    {
        "name": "SDS_Ref_OldTiles",
        "group": "SD_Gen_OldTiles",
        "label": "SD / Old Tiles",
        "source": "https://80.lv/articles/free-guide-creating-old-tiles-in-substance-designer",
        "swatch": (0.40, 0.18, 0.15, 1.0),
        "params": {
            **shell_params(variation=0.55, seed=9.0, roughness=0.38, normal=1.10),
            "Columns": 16.0,
            "Rows": 16.0,
            "Grout Width": 0.02,
            "Bevel Width": 0.10,
            "Chip Amount": 0.55,
            "Tile A": (0.45, 0.12, 0.10, 1.0),
            "Tile B": (0.30, 0.07, 0.06, 1.0),
            "Tile C": (0.62, 0.52, 0.40, 1.0),
            "Grout Color": (0.30, 0.27, 0.24, 1.0),
            "Chip Color": (0.55, 0.48, 0.40, 1.0),
        },
    },
    {
        "name": "BL_Ref_Marble",
        "group": "BL_Gen_Marble",
        "label": "BL / Marble",
        "source": "https://ambientcg.com/view?id=Plaster001",
        "swatch": (0.76, 0.74, 0.70, 1.0),
        "params": {
            **shell_params(variation=0.45, seed=2.0, roughness=0.24, normal=0.55, ao=0.90),
            "Stone Color": (0.79, 0.78, 0.75, 1.0),
            "Warm Color": (0.67, 0.62, 0.54, 1.0),
            "Vein Color": (0.28, 0.29, 0.30, 1.0),
        },
    },
    {
        "name": "BL_Ref_Bark",
        "group": "BL_Gen_Bark",
        "label": "BL / Bark",
        "source": "https://ambientcg.com/view?id=Tiles141",
        "swatch": (0.27, 0.20, 0.13, 1.0),
        "params": {
            **shell_params(variation=0.50, seed=4.0, roughness=0.90, normal=1.60),
            "Bark Light": (0.35, 0.27, 0.18, 1.0),
            "Bark Dark": (0.13, 0.095, 0.065, 1.0),
            "Bark Grey": (0.26, 0.25, 0.21, 1.0),
        },
    },
    {
        "name": "BL_Ref_Terrazzo",
        "group": "BL_Gen_Terrazzo",
        "label": "BL / Terrazzo",
        "source": "https://ambientcg.com/view?id=Fabric085",
        "swatch": (0.46, 0.43, 0.38, 1.0),
        "params": {
            **shell_params(variation=0.50, seed=6.0, roughness=0.32, normal=0.70, ao=0.90),
            "Chip A": (0.72, 0.69, 0.62, 1.0),
            "Chip B": (0.20, 0.19, 0.18, 1.0),
            "Chip C": (0.48, 0.28, 0.20, 1.0),
            "Chip D": (0.84, 0.83, 0.79, 1.0),
            "Cement A": (0.42, 0.41, 0.38, 1.0),
            "Cement B": (0.29, 0.28, 0.26, 1.0),
        },
    },
    {
        "name": "BL_Ref_PaintedMetal",
        "group": "BL_Gen_PaintedMetal",
        "label": "BL / Painted Metal",
        "source": "https://ambientcg.com/view?id=Metal063",
        "swatch": (0.15, 0.31, 0.32, 1.0),
        "params": {
            **shell_params(variation=0.50, seed=8.0, roughness=0.38, normal=0.80, ao=0.90),
            "Wear": 0.45,
            "Paint Color": (0.10, 0.28, 0.30, 1.0),
            "Metal Color": (0.40, 0.40, 0.39, 1.0),
            "Wear Color": (0.55, 0.55, 0.53, 1.0),
        },
    },
]


SOURCES = [
    {
        "id": "sd-plaster-wall",
        "kind": "substance-designer-reference",
        "title": "Realistic Plaster Wall Material Made with Substance 3D Designer",
        "author": "Lev Poroshin",
        "publisher": "80 Level (article by Emma Collins)",
        "date": "2025-05-19",
        "url": "https://80.lv/articles/realistic-plaster-wall-material-made-with-substance-3d-designer",
        "license": "All rights reserved; third-party visual reference only",
        "local": "references/sd/plaster_render.jpg",
        "use": "Look development reference for mottling, paint chips and scratches; never loaded by a generator.",
    },
    {
        "id": "sd-rust-breakdown",
        "kind": "substance-designer-reference",
        "title": "Rust Material + Breakdown",
        "author": "Alice Halley",
        "publisher": "ArtStation",
        "url": "https://alicehalley.artstation.com/projects/y4RY6K",
        "license": "All rights reserved; third-party visual reference only",
        "local": "references/sd/rust_node_graph.jpg",
        "use": "Look development reference for layered oxidation, lifted edges and rust colour.",
    },
    {
        "id": "sd-rust-metal-floor",
        "kind": "substance-designer-reference",
        "title": "Material Development: Metal Floor (Rusted)",
        "author": "Rigel Pascual",
        "publisher": "rigelpascual.com",
        "url": "https://rigelpascual.com/metalfloorrusted",
        "license": "All rights reserved; third-party visual reference only",
        "local": None,
        "use": "Secondary flow reference for blending a clean metal and a rust layer.",
    },
    {
        "id": "sd-cloth-generator",
        "kind": "substance-designer-reference",
        "title": "Free Fabric Generator for Substance",
        "author": "Jaakko Saari (cited by 80 Level)",
        "publisher": "80 Level",
        "date": "2019-07-22",
        "url": "https://80.lv/articles/free-fabric-generator-for-substance",
        "license": "Free generator; article and screenshots remain third-party visual reference only",
        "local": "references/sd/cloth_generator.jpg",
        "use": "Look development reference for warp/weft weave, random pattern and blended variation.",
    },
    {
        "id": "sd-old-tiles",
        "kind": "substance-designer-reference",
        "title": "Free Guide: Creating Old Tiles in Substance Designer",
        "author": "Timothy Dries (cited by 80 Level)",
        "publisher": "80 Level",
        "date": "2017-07-17",
        "url": "https://80.lv/articles/free-guide-creating-old-tiles-in-substance-designer",
        "license": "Free guide; article and screenshots remain third-party visual reference only",
        "local": "references/sd/old_tiles.jpg",
        "use": "Look development reference for tile grid, grout, chips, cracks and stains.",
    },
    {
        "id": "ambientcg-plaster001",
        "kind": "flat-pbr-reference",
        "title": "Plaster 001",
        "author": "ambientCG",
        "publisher": "ambientCG",
        "url": "https://ambientcg.com/view?id=Plaster001",
        "license": "CC0 1.0",
        "local_dir": "references/flat/Plaster001",
        "use": "PBR channel comparison for the plaster wall generator.",
    },
    {
        "id": "ambientcg-metal063",
        "kind": "flat-pbr-reference",
        "title": "Metal 063",
        "author": "ambientCG",
        "publisher": "ambientCG",
        "url": "https://ambientcg.com/view?id=Metal063",
        "license": "CC0 1.0",
        "local_dir": "references/flat/Metal063",
        "use": "PBR channel comparison for the rust and painted metal generators.",
    },
    {
        "id": "ambientcg-fabric085",
        "kind": "flat-pbr-reference",
        "title": "Fabric 085",
        "author": "ambientCG",
        "publisher": "ambientCG",
        "url": "https://ambientcg.com/view?id=Fabric085",
        "license": "CC0 1.0",
        "local_dir": "references/flat/Fabric085",
        "use": "PBR channel comparison for the cloth weave generator.",
    },
    {
        "id": "ambientcg-tiles141",
        "kind": "flat-pbr-reference",
        "title": "Tiles 141",
        "author": "ambientCG",
        "publisher": "ambientCG",
        "url": "https://ambientcg.com/view?id=Tiles141",
        "license": "CC0 1.0",
        "local_dir": "references/flat/Tiles141",
        "use": "PBR channel comparison for the old tile generator.",
    },
]


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(path):
    return {
        "path": str(path.relative_to(OUT)).replace("\\", "/"),
        "bytes": path.stat().st_size,
        "sha256": sha256_file(path),
    }


def ensure_dirs():
    for folder in (OUT, PREVIEWS, REPORTS, RECOVERY, REFERENCES):
        folder.mkdir(parents=True, exist_ok=True)
    if BLEND_PATH.exists():
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = RECOVERY / f"{BLEND_PATH.stem}-previous-{stamp}.blend"
        shutil.copy2(BLEND_PATH, backup)
        print("BACKUP", backup, flush=True)


def make_preview(materials):
    scene = bpy.context.scene
    scene.name = "SD_Reference_Expansion_Preview"
    for ob in list(scene.objects):
        bpy.data.objects.remove(ob, do_unlink=True)

    world = bpy.data.worlds.new("SD_Reference_Expansion_World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.018, 0.020, 0.024, 1.0)
    background.inputs["Strength"].default_value = 0.30
    scene.world = world

    backdrop_mesh = bpy.data.meshes.new("SD_Reference_Expansion_Backdrop_Mesh")
    backdrop_mesh.from_pydata([(-9, 0.45, -5.2), (9, 0.45, -5.2), (9, 0.45, 5.2), (-9, 0.45, 5.2)], [], [(0, 1, 2, 3)])
    backdrop = bpy.data.objects.new("SD_Reference_Expansion_Backdrop", backdrop_mesh)
    scene.collection.objects.link(backdrop)
    backdrop_mat = bpy.data.materials.new("SD_Reference_Expansion_Backdrop_Material")
    backdrop_mat.use_nodes = True
    bp = backdrop_mat.node_tree.nodes.get("Principled BSDF")
    bp.inputs["Base Color"].default_value = (0.012, 0.013, 0.016, 1.0)
    bp.inputs["Roughness"].default_value = 0.92
    backdrop_mesh.materials.append(backdrop_mat)

    frame_mat = bpy.data.materials.new("SD_Reference_Expansion_Frame_Material")
    frame_mat.use_nodes = True
    fp = frame_mat.node_tree.nodes.get("Principled BSDF")
    fp.inputs["Base Color"].default_value = (0.028, 0.030, 0.034, 1.0)
    fp.inputs["Roughness"].default_value = 0.80

    label_mat = bpy.data.materials.new("SD_Reference_Expansion_Label_Material")
    label_mat.use_nodes = True
    label_mat.node_tree.nodes.clear()
    emission = N(label_mat.node_tree, "ShaderNodeEmission", (0, 0))
    emission.inputs["Color"].default_value = (0.86, 0.89, 0.94, 1.0)
    emission.inputs["Strength"].default_value = 1.25
    label_out = N(label_mat.node_tree, "ShaderNodeOutputMaterial", (250, 0))
    L(label_mat.node_tree, emission.outputs[0], label_out.inputs["Surface"])

    tile = 2.44
    gap_x = 0.18
    gap_y = 0.48
    step_x = tile + gap_x
    step_y = tile + gap_y
    for index, (definition, material) in enumerate(materials):
        column = index % 4
        row = index // 4
        x = (column - 1.5) * step_x
        z = (0.5 - row) * step_y + 0.10

        frame_mesh = bpy.data.meshes.new("FRAME_MESH_" + definition["name"])
        pad = tile * 0.5 + 0.035
        frame_mesh.from_pydata([(x - pad, 0.06, z - pad), (x + pad, 0.06, z - pad), (x + pad, 0.06, z + pad), (x - pad, 0.06, z + pad)], [], [(0, 1, 2, 3)])
        frame_obj = bpy.data.objects.new("FRAME_PLANE_" + definition["name"], frame_mesh)
        scene.collection.objects.link(frame_obj)
        frame_mesh.materials.append(frame_mat)

        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(x, 0.0, z), rotation=(math.pi / 2, 0.0, 0.0))
        panel = bpy.context.object
        panel.name = "PROC_" + definition["name"]
        panel.scale = (tile, tile, 1.0)
        panel.data.materials.append(material)

        curve = bpy.data.curves.new("LABEL_" + definition["name"], type="FONT")
        curve.body = definition["label"]
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.125
        label = bpy.data.objects.new("LABEL_" + definition["name"], curve)
        label.location = (x, -0.02, z - tile * 0.5 - 0.20)
        label.rotation_euler = (math.pi / 2, 0.0, 0.0)
        label.data.materials.append(label_mat)
        scene.collection.objects.link(label)

    camera_data = bpy.data.cameras.new("SD_Reference_Expansion_Camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 11.55
    camera = bpy.data.objects.new("SD_Reference_Expansion_Camera", camera_data)
    camera.location = (0.0, -12.0, 0.10)
    camera.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(camera)
    scene.camera = camera

    for name, location, energy, size in (
        ("SD_Reference_Expansion_Key", (-4.2, -6.4, 4.6), 430.0, 5.0),
        ("SD_Reference_Expansion_Fill", (4.4, -6.4, 3.2), 320.0, 5.0),
        ("SD_Reference_Expansion_Low", (0.0, -6.6, -3.8), 210.0, 4.0),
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
    scene.render.resolution_x = 2000
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.filepath = str(PREVIEWS / "SD-Reference-Expansion-v1.png")


def write_sources(created):
    payload = {
        "schema": "lab-b.reference-sources.v1",
        "created": created,
        "policy": (
            "Third-party Substance Designer images are local look-development references only. "
            "They are not loaded by any Blender generator and are not redistributed as texture inputs. "
            "ambientCG sets are CC0 and are used for PBR channel comparison only."
        ),
        "sources": [],
    }
    for source in SOURCES:
        item = dict(source)
        files = []
        if item.get("local"):
            path = OUT / item["local"]
            if path.is_file():
                files.append(file_record(path))
        if item.get("local_dir"):
            folder = OUT / item["local_dir"]
            if folder.is_dir():
                for path in sorted(p for p in folder.rglob("*") if p.is_file()):
                    files.append(file_record(path))
        item["files"] = files
        item["available"] = bool(files)
        payload["sources"].append(item)
    path = REFERENCES / "sources.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def write_readme(manifest):
    lines = [
        "# SD-Reference-Expansion-v1",
        "",
        "参考 Substance Designer 材质流程与公开 PBR 扫描，新增的 Blender 程序化材质库。",
        "四套 SD 参考用于外观与流程对照，四套 ambientCG 素材用于六通道 PBR 对照；生成器本身完全程序化，运行时不读取任何参考图。",
        "",
        "## 材质",
        "",
        "| Blender 材质 | 生成器 | 参考类型 | 主要阶段 |",
        "|---|---|---|---|",
        "| `SDS_Ref_PlasterWall` | `SD_Gen_Plaster` | SD 石膏墙 | 噪声斑驳 -> 裂缝网络 -> 掉漆层 -> 细颗粒 -> 高度/AO/法线 |",
        "| `SDS_Ref_RustMetal` | `SD_Gen_RustMetal` | SD 锈金属 | 氧化云 -> 剥落边缘 -> 拉长流痕 -> 凹坑 -> 金属度分离 |",
        "| `SDS_Ref_ClothWeave` | `SD_Gen_ClothWeave` | SD 织物生成器 | 经纬正弦 -> 上下交织 -> 线股随机 -> 绒毛 -> 高度/AO/法线 |",
        "| `SDS_Ref_OldTiles` | `SD_Gen_OldTiles` | SD 旧瓷砖 | 砖格与灰缝 -> 倒角 -> 崩瓷 -> 裂缝 -> 污渍 |",
        "| `BL_Ref_Marble` | `BL_Gen_Marble` | Blender 原生 | 扭曲波纹脉络 -> 云状色差 -> 细颗粒 |",
        "| `BL_Ref_Bark` | `BL_Gen_Bark` | Blender 原生 | 各向异性噪声 -> 竖向脊线 -> 深裂缝 -> 风化色 |",
        "| `BL_Ref_Terrazzo` | `BL_Gen_Terrazzo` | Blender 原生 | 双尺度 Voronoi 骨料 -> 逐块配色 -> 水泥基质 |",
        "| `BL_Ref_PaintedMetal` | `BL_Gen_PaintedMetal` | Blender 原生 | 掉漆遮罩 -> 细划痕 -> 露出钢底 -> 金属度/粗糙度分离 |",
        "",
        "每个生成器输出 `BaseColor`、`Height`、`Roughness`、`Metallic`、`Normal`、`AO` 六条通道；",
        "材质外壳把 `BaseColor x AO`、`Roughness`、`Metallic`、`Normal` 接到 Principled BSDF。",
        "",
        "## 使用",
        "",
        "所有生成器共享 `Scale`、`Rotation`、`Variation`、`Seed`、`Roughness`、`Metallic`、`Normal Strength`、`AO Strength`、`Tint`，并各自暴露图案参数。",
        "`Seed` 控制逐块瓷砖、逐根线股或逐块骨料的随机差异；`Variation` 控制污渍和色层的整体强度。",
        "八个材质位于 4x2 预览场景中，可直接替换到使用 UV 的平面上。",
        "",
        "## 参考库",
        "",
        "- `references/sd/`：四张第三方 Substance Designer 参考图，仅作外观与流程对照。",
        "- `references/flat/Plaster001`、`Metal063`、`Fabric085`、`Tiles141`：ambientCG 1K PBR 贴图与 1K `.blend` 预览，CC0。",
        "- `references/sources.json`：逐项记录作者、来源 URL、许可、本地文件和 SHA-256。",
        "",
        "第三方 SD 参考图版权归原作者所有，本库只保留本地对照用途，不把它们作为生成器输入或对外纹理分发。",
        "",
        "## 与 SD 的差异",
        "",
        "SDS 图中的 Bevel、Blur HQ、Slope Blur、HBAO、Curvature Smooth 依赖多点邻域采样。",
        "本版用 Blender 的边距、Voronoi 边距、噪声阈值、Bump 和腔体遮罩复现同一段输出语义；它是可编辑的程序化近似，不是逐像素克隆。",
        "四套 Blender 原生材质用于补充程序纹理参考语汇，不声称对应某个具体 SDS 图。",
        "",
        "## 文件",
        "",
        "- `SD-Reference-Expansion-v1.blend`：八个材质、八个生成器和 4x2 预览场景。",
        "- `previews/SD-Reference-Expansion-v1.png`：预览渲染。",
        "- `reports/build.json`：材质、参数、生成器和哈希清单。",
        "- `reports/verification.json`：结构与预览验证结果。",
        "- `recovery/`：与正式文件哈希一致的恢复副本。",
        "- `references/`：SD 与 PBR 参考素材及来源记录。",
        "",
        "## 来源",
        "",
    ]
    for source in SOURCES:
        lines.append(f"- {source['title']} — {source['author']}，{source['url']}（{source['license']}）")
    lines.extend([
        "",
        f"- 构建时间：`{manifest['created']}`",
        f"- Blender：`{manifest['blender']}`",
    ])
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0

    build_plaster()
    build_rust()
    build_cloth()
    build_tiles()
    build_marble()
    build_bark()
    build_terrazzo()
    build_painted_metal()

    materials = []
    for definition in MATERIALS:
        material = make_material(definition)
        material["ref_source"] = definition["source"]
        material["ref_label"] = definition["label"]
        material["ref_kind"] = "substance-designer" if definition["group"].startswith("SD_") else "blender-native"
        material["ref_flow"] = "procedural generator -> six channels -> Principled"
        materials.append((definition, material))

    make_preview(materials)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    shutil.copy2(BLEND_PATH, RECOVERY / BLEND_PATH.name)

    created = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    sources_payload = write_sources(created)
    blend_hash = sha256_file(BLEND_PATH)

    manifest = {
        "schema": "lab-b.sd-reference-expansion.v1",
        "created": created,
        "output_blend": str(BLEND_PATH),
        "blender": bpy.app.version_string,
        "reference_root": str(REFERENCES),
        "materials": [
            {
                "name": definition["name"],
                "generator": definition["group"],
                "label": definition["label"],
                "source": definition["source"],
                "params": definition["params"],
                "node_count": len(material.node_tree.nodes),
            }
            for definition, material in materials
        ],
        "generators": [],
        "preview": {
            "scene": "SD_Reference_Expansion_Preview",
            "path": str(PREVIEWS / "SD-Reference-Expansion-v1.png"),
            "width": 2000,
            "height": 1200,
        },
        "references": {
            "sources_json": str(REFERENCES / "sources.json"),
            "source_count": len(sources_payload["sources"]),
            "available_count": sum(1 for item in sources_payload["sources"] if item["available"]),
        },
        "blend": {
            "path": str(BLEND_PATH),
            "bytes": BLEND_PATH.stat().st_size,
            "sha256": blend_hash,
        },
        "recovery": {
            "path": str(RECOVERY / BLEND_PATH.name),
            "sha256": sha256_file(RECOVERY / BLEND_PATH.name),
        },
    }
    for group in sorted(bpy.data.node_groups, key=lambda item: item.name):
        if not (group.name.startswith("SD_Gen_") or group.name.startswith("BL_Gen_")):
            continue
        outputs = [
            socket.name
            for socket in group.interface.items_tree
            if socket.item_type == "SOCKET" and socket.in_out == "OUTPUT"
        ]
        inputs = [
            socket.name
            for socket in group.interface.items_tree
            if socket.item_type == "SOCKET" and socket.in_out == "INPUT"
        ]
        manifest["generators"].append({
            "name": group.name,
            "nodes": len(group.nodes),
            "links": len(group.links),
            "outputs": outputs,
            "inputs": inputs,
        })

    (REPORTS / "build.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_readme(manifest)
    print("__SD_REFERENCE_EXPANSION_BUILD__ PASS", len(materials), "materials", len(manifest["generators"]), "generators", flush=True)
    print("BLEND", BLEND_PATH, blend_hash, flush=True)


if __name__ == "__main__":
    main()

