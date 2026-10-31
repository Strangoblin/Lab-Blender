"""Build procedural Blender generators that mirror the SDS material flow.

The SDS packages are node graphs that output base color, height, normal,
roughness, metallic and AO.  This builder reconstructs that *process* with
Blender shader node groups: tile/strand patterns -> bevel -> colour layers ->
height -> normal/AO.  It uses no image textures for shading; the SDS exports
stay in SDS-Restoration-v1 as the reference/validation set.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v1"
BLEND_PATH = OUT / "SDS-Procedural-v1.blend"
PREVIEWS = OUT / "previews"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def ensure_dirs() -> None:
    if BLEND_PATH.exists():
        raise RuntimeError(f"Refusing to overwrite existing output: {BLEND_PATH}")
    for folder in (OUT, PREVIEWS, REPORTS, RECOVERY):
        folder.mkdir(parents=True, exist_ok=True)


def new_group(name: str, description: str) -> bpy.types.NodeTree:
    tree = bpy.data.node_groups.new(name, "ShaderNodeTree")
    tree.description = description
    return tree


def add_float(tree, name, default, minimum=0.0, maximum=10.0, description=""):
    s = tree.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketFloat")
    s.default_value = default
    s.min_value = minimum
    s.max_value = maximum
    if description:
        s.description = description
    return s


def add_color(tree, name, default, description=""):
    s = tree.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketColor")
    s.default_value = default
    if description:
        s.description = description
    return s


def add_output(tree, name, socket_type):
    return tree.interface.new_socket(name=name, in_out="OUTPUT", socket_type=socket_type)


def N(tree, bl_idname, loc=(0, 0), label=None, **props):
    node = tree.nodes.new(bl_idname)
    node.location = loc
    if label:
        node.label = label
    for key, value in props.items():
        setattr(node, key, value)
    return node


def L(tree, source, target):
    tree.links.new(source, target)


def M(tree, op, a, b=None, loc=(0, 0), clamp=False):
    node = N(tree, "ShaderNodeMath", loc)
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


def VM(tree, op, a, b=None, loc=(0, 0)):
    node = N(tree, "ShaderNodeVectorMath", loc)
    node.operation = op
    for index, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (tuple, list)):
            node.inputs[index].default_value = value
        else:
            L(tree, value, node.inputs[index])
    return node.outputs["Vector"]


def smooth(tree, value, lo, hi, loc=(0, 0)):
    node = N(tree, "ShaderNodeMapRange", loc)
    node.interpolation_type = "SMOOTHSTEP"
    L(tree, value, node.inputs["Value"])
    node.inputs["From Min"].default_value = float(lo)
    node.inputs["From Max"].default_value = float(hi)
    node.inputs["To Min"].default_value = 0.0
    node.inputs["To Max"].default_value = 1.0
    return node.outputs["Result"]


def mix_color(tree, fac, color_a, color_b, blend="MIX", loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeMixRGB", loc, label)
    node.blend_type = blend
    if isinstance(fac, (int, float)):
        node.inputs[0].default_value = float(fac)
    else:
        L(tree, fac, node.inputs[0])
    for socket, value in ((node.inputs[1], color_a), (node.inputs[2], color_b)):
        if isinstance(value, tuple):
            socket.default_value = value
        elif isinstance(value, (int, float)):
            socket.default_value = (value, value, value, 1.0)
        else:
            L(tree, value, socket)
    return node.outputs["Color"]


def color_noise(tree, vector, scale, detail=6.0, roughness=0.6, distortion=0.0, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeTexNoise", loc, label)
    if vector is not None:
        L(tree, vector, node.inputs["Vector"])
    node.inputs["Scale"].default_value = float(scale)
    node.inputs["Detail"].default_value = float(detail)
    node.inputs["Roughness"].default_value = float(roughness)
    node.inputs["Lacunarity"].default_value = 2.0
    node.inputs["Distortion"].default_value = float(distortion)
    return node


def uv_mapping(tree, scale_default=1.0, rotation_default=0.0):
    texcoord = N(tree, "ShaderNodeTexCoord", (-1600, 300))
    mapping = N(tree, "ShaderNodeMapping", (-1400, 300))
    mapping.vector_type = "POINT"
    L(tree, texcoord.outputs["UV"], mapping.inputs["Vector"])
    return texcoord, mapping


def output_node(tree, loc=(1400, 0)):
    node = N(tree, "NodeGroupOutput", loc)
    return node


def finish_group(tree, base_color, height, roughness, metallic, normal, ao):
    out = output_node(tree)
    L(tree, base_color, out.inputs["BaseColor"])
    L(tree, height, out.inputs["Height"])
    L(tree, roughness, out.inputs["Roughness"])
    L(tree, metallic, out.inputs["Metallic"])
    L(tree, normal, out.inputs["Normal"])
    L(tree, ao, out.inputs["AO"])


def bump_from_height(tree, height, strength, loc=(1000, -400)):
    bump = N(tree, "ShaderNodeBump", loc)
    bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.1
    L(tree, height, bump.inputs["Height"])
    if isinstance(strength, (int, float)):
        bump.inputs["Strength"].default_value = float(strength)
    else:
        L(tree, strength, bump.inputs["Strength"])
    return bump.outputs["Normal"]


def ao_curve(tree, raw, strength, loc=(1000, -650)):
    # raw: 1 = open, 0 = cavity.  strength: 0 keeps the surface open.
    node = N(tree, "ShaderNodeMapRange", loc, "AO strength")
    node.interpolation_type = "LINEAR"
    L(tree, raw, node.inputs["Value"])
    node.inputs["From Min"].default_value = 0.0
    node.inputs["From Max"].default_value = 1.0
    node.inputs["To Min"].default_value = 0.0
    node.inputs["To Max"].default_value = 1.0
    inv = M(tree, "SUBTRACT", 1.0, strength, (loc[0] - 200, loc[1] + 120))
    mixn = N(tree, "ShaderNodeMixRGB", (loc[0], loc[1] + 260), "AO blend")
    mixn.blend_type = "MIX"
    L(tree, inv, mixn.inputs[0])
    mixn.inputs[1].default_value = (1.0, 1.0, 1.0, 1.0)
    L(tree, raw, mixn.inputs[2])
    return mixn.outputs["Color"]

def ao_mix(tree, raw, strength, loc=(1000, -650)):
    inv = M(tree, "SUBTRACT", 1.0, strength, (loc[0] - 220, loc[1] + 120))
    scaled = M(tree, "MULTIPLY", strength, raw, (loc[0] - 220, loc[1] - 20))
    return M(tree, "ADD", inv, scaled, loc)


def generator_shell(name, description):
    tree = new_group(name, description)
    add_float(tree, "Scale", 1.0, 0.01, 100.0, "UV tiling scale, matching the SDS graph pattern scale.")
    add_float(tree, "Rotation", 0.0, -math.tau, math.tau, "UV rotation in radians.")
    add_float(tree, "Variation", 0.5, 0.0, 1.0, "Layer-to-layer colour and value variation.")
    add_float(tree, "Seed", 1.0, 0.0, 10000.0, "Random seed for per-cell variation.")
    add_float(tree, "Roughness", 0.55, 0.0, 1.0, "Base roughness for the output channel.")
    add_float(tree, "Metallic", 0.0, 0.0, 1.0, "Base metallic for the output channel.")
    add_float(tree, "Normal Strength", 1.0, 0.0, 4.0, "Bump strength derived from Height.")
    add_float(tree, "AO Strength", 1.0, 0.0, 1.0, "How strongly cavity masks darken the surface.")
    add_color(tree, "Tint", (1.0, 1.0, 1.0, 1.0), "Multiplicative tint for the generated base colour.")
    add_output(tree, "BaseColor", "NodeSocketColor")
    add_output(tree, "Height", "NodeSocketFloat")
    add_output(tree, "Roughness", "NodeSocketFloat")
    add_output(tree, "Metallic", "NodeSocketFloat")
    add_output(tree, "Normal", "NodeSocketVector")
    add_output(tree, "AO", "NodeSocketFloat")
    return tree


def build_brick():
    tree = generator_shell("SDS_Gen_Brick", "BlueBrick process: running-bond bricks -> bevel -> layered colour -> height/AO/normal.")
    add_float(tree, "Columns", 9.0, 1.0, 64.0, "Bricks across the tile (SDS tile_generator x_amount).")
    add_float(tree, "Rows", 30.0, 1.0, 128.0, "Brick rows across the tile (SDS tile_generator y_amount).")
    add_float(tree, "Mortar Width", 0.06, 0.0, 0.45, "Mortar gap width in cell units.")
    add_float(tree, "Bevel Width", 0.16, 0.0, 0.45, "Rounded brick edge width.")
    add_color(tree, "Color A", (0.756, 0.741, 0.698, 1.0), "Light brick.")
    add_color(tree, "Color B", (0.520, 0.565, 0.650, 1.0), "Blue-grey brick.")
    add_color(tree, "Color C", (0.342, 0.338, 0.315, 1.0), "Dark brick/grunge.")

    inp = N(tree, "NodeGroupInput", (-2000, 0))
    texcoord, mapping = uv_mapping(tree)
    scale_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 250))
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["X"])
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["Y"])
    scale_xyz.inputs["Z"].default_value = 1.0
    L(tree, scale_xyz.outputs["Vector"], mapping.inputs["Scale"])
    rot_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 100))
    L(tree, inp.outputs["Rotation"], rot_xyz.inputs["Z"])
    L(tree, rot_xyz.outputs["Vector"], mapping.inputs["Rotation"])
    uv = mapping.outputs["Vector"]

    cells = N(tree, "ShaderNodeCombineXYZ", (-1300, 200))
    L(tree, inp.outputs["Columns"], cells.inputs["X"])
    L(tree, inp.outputs["Rows"], cells.inputs["Y"])
    cells.inputs["Z"].default_value = 1.0
    coord = VM(tree, "MULTIPLY", uv, cells.outputs["Vector"], (-1150, 200))
    sep = N(tree, "ShaderNodeSeparateXYZ", (-980, 200))
    L(tree, coord, sep.inputs["Vector"])

    row = M(tree, "FLOOR", sep.outputs["Y"], None, (-800, 260))
    parity = M(tree, "MODULO", row, 2.0, (-640, 260))
    half = M(tree, "MULTIPLY", parity, 0.5, (-480, 260))
    x2 = M(tree, "ADD", sep.outputs["X"], half, (-320, 220))
    col = M(tree, "FLOOR", x2, None, (-160, 280))
    lx = M(tree, "FRACT", x2, None, (-160, 160))
    ly = M(tree, "FRACT", sep.outputs["Y"], None, (-160, 40))

    one_lx = M(tree, "SUBTRACT", 1.0, lx, (-20, 160))
    one_ly = M(tree, "SUBTRACT", 1.0, ly, (-20, 40))
    ex = M(tree, "MINIMUM", lx, one_lx, (120, 160))
    ey = M(tree, "MINIMUM", ly, one_ly, (120, 40))
    edge = M(tree, "MINIMUM", ex, ey, (260, 100))

    mortar = smooth(tree, edge, 0.0, 0.06, (420, 300))
    L(tree, inp.outputs["Mortar Width"], mortar.node.inputs["From Max"])
    bevel = smooth(tree, edge, 0.0, 0.16, (420, 160))
    L(tree, inp.outputs["Bevel Width"], bevel.node.inputs["From Max"])

    seed_xyz = N(tree, "ShaderNodeCombineXYZ", (-320, 380))
    L(tree, col, seed_xyz.inputs["X"])
    L(tree, row, seed_xyz.inputs["Y"])
    L(tree, inp.outputs["Seed"], seed_xyz.inputs["Z"])
    rand = N(tree, "ShaderNodeTexWhiteNoise", (-150, 420))
    rand.noise_dimensions = "3D"
    L(tree, seed_xyz.outputs["Vector"], rand.inputs["Vector"])

    coarse = color_noise(tree, uv, 3.0, 5.0, 0.65, 0.0, (120, 620), "coarse grunge")
    fine = color_noise(tree, uv, 38.0, 8.0, 0.55, 0.0, (120, 480), "fine surface noise")

    c_ab = mix_color(tree, rand.outputs["Value"], inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (420, 560), "per-brick colour")
    var_fac = M(tree, "MULTIPLY", coarse.outputs["Fac"], inp.outputs["Variation"], (420, 700))
    c_abc = mix_color(tree, var_fac, c_ab, inp.outputs["Color C"], "MIX", (600, 560), "grunge layer")
    c_tex = mix_color(tree, 0.22, c_abc, fine.outputs["Fac"], "MULTIPLY", (780, 560), "surface variation")
    base = mix_color(tree, 1.0, c_tex, inp.outputs["Tint"], "MULTIPLY", (960, 560), "tint")

    height = M(tree, "MULTIPLY", bevel, 0.9, (600, 200))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fine.outputs["Fac"], 0.06, (600, 60)), (780, 140))
    height = M(tree, "MULTIPLY", height, mortar, loc=(940, 140))

    rough_fac = M(tree, "ADD", 0.85, M(tree, "MULTIPLY", fine.outputs["Fac"], 0.3, (780, -80)), (940, -80))
    roughness = M(tree, "MULTIPLY", inp.outputs["Roughness"], rough_fac, (1100, -80), True)

    ao_raw = smooth(tree, edge, 0.0, 0.22, (600, -260))
    ao = ao_mix(tree, ao_raw, inp.outputs["AO Strength"], (900, -300))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], (1100, -450))
    finish_group(tree, base, height, roughness, inp.outputs["Metallic"], normal, ao)


def build_wood():
    tree = generator_shell("SDS_Gen_WoodPlanks", "WoodSquareFloor process: plank grid -> bevel/gaps -> grain -> colour -> height/AO/normal.")
    add_float(tree, "Columns", 1.0, 1.0, 16.0, "Planks across the tile.")
    add_float(tree, "Rows", 4.0, 1.0, 32.0, "Plank rows across the tile.")
    add_float(tree, "Gap Width", 0.02, 0.0, 0.2, "Gap between planks.")
    add_float(tree, "Bevel Width", 0.08, 0.0, 0.3, "Rounded plank edge width.")
    add_float(tree, "Grain Scale", 30.0, 1.0, 200.0, "Longitudinal grain frequency.")
    add_color(tree, "Color A", (0.357, 0.243, 0.165, 1.0), "Dark wood.")
    add_color(tree, "Color B", (0.560, 0.395, 0.250, 1.0), "Light wood.")
    add_color(tree, "Color C", (0.255, 0.165, 0.105, 1.0), "Grain darkening.")

    inp = N(tree, "NodeGroupInput", (-2000, 0))
    texcoord, mapping = uv_mapping(tree)
    scale_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 250))
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["X"])
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["Y"])
    scale_xyz.inputs["Z"].default_value = 1.0
    L(tree, scale_xyz.outputs["Vector"], mapping.inputs["Scale"])
    rot_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 100))
    L(tree, inp.outputs["Rotation"], rot_xyz.inputs["Z"])
    L(tree, rot_xyz.outputs["Vector"], mapping.inputs["Rotation"])
    uv = mapping.outputs["Vector"]

    cells = N(tree, "ShaderNodeCombineXYZ", (-1300, 200))
    L(tree, inp.outputs["Columns"], cells.inputs["X"])
    L(tree, inp.outputs["Rows"], cells.inputs["Y"])
    cells.inputs["Z"].default_value = 1.0
    coord = VM(tree, "MULTIPLY", uv, cells.outputs["Vector"], (-1150, 200))
    sep = N(tree, "ShaderNodeSeparateXYZ", (-980, 200))
    L(tree, coord, sep.inputs["Vector"])

    row = M(tree, "FLOOR", sep.outputs["Y"], None, (-800, 260))
    parity = M(tree, "MODULO", row, 2.0, (-640, 260))
    half = M(tree, "MULTIPLY", parity, 0.5, (-480, 260))
    x2 = M(tree, "ADD", sep.outputs["X"], half, (-320, 220))
    col = M(tree, "FLOOR", x2, None, (-160, 280))
    lx = M(tree, "FRACT", x2, None, (-160, 160))
    ly = M(tree, "FRACT", sep.outputs["Y"], None, (-160, 40))

    one_lx = M(tree, "SUBTRACT", 1.0, lx, (-20, 160))
    one_ly = M(tree, "SUBTRACT", 1.0, ly, (-20, 40))
    ex = M(tree, "MINIMUM", lx, one_lx, (120, 160))
    ey = M(tree, "MINIMUM", ly, one_ly, (120, 40))
    edge = M(tree, "MINIMUM", ex, ey, (260, 100))

    gap = smooth(tree, edge, 0.0, 0.02, (420, 300))
    L(tree, inp.outputs["Gap Width"], gap.node.inputs["From Max"])
    bevel = smooth(tree, edge, 0.0, 0.08, (420, 160))
    L(tree, inp.outputs["Bevel Width"], bevel.node.inputs["From Max"])

    seed_xyz = N(tree, "ShaderNodeCombineXYZ", (-320, 380))
    L(tree, col, seed_xyz.inputs["X"])
    L(tree, row, seed_xyz.inputs["Y"])
    L(tree, inp.outputs["Seed"], seed_xyz.inputs["Z"])
    rand = N(tree, "ShaderNodeTexWhiteNoise", (-150, 420))
    L(tree, seed_xyz.outputs["Vector"], rand.inputs["Vector"])

    grain_vec = VM(tree, "MULTIPLY", uv, (2.0, 34.0, 1.0), (120, 760))
    grain_noise = color_noise(tree, grain_vec, 1.0, 10.0, 0.68, 1.4, (320, 760), "stretched grain")
    wave = N(tree, "ShaderNodeTexWave", (320, 600), "grain rings")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    L(tree, grain_vec, wave.inputs["Vector"])
    wave.inputs["Scale"].default_value = 1.0
    wave.inputs["Distortion"].default_value = 9.0
    wave.inputs["Detail"].default_value = 4.0
    wave.inputs["Detail Scale"].default_value = 1.2
    wave.inputs["Detail Roughness"].default_value = 0.6
    grain = M(tree, "ADD", M(tree, "MULTIPLY", grain_noise.outputs["Fac"], 0.65, (520, 760)), M(tree, "MULTIPLY", wave.outputs["Fac"], 0.35, (520, 600)), (700, 700))

    c_ab = mix_color(tree, rand.outputs["Value"], inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (600, 920), "per-plank colour")
    c_var = mix_color(tree, M(tree, "MULTIPLY", grain, inp.outputs["Variation"], (860, 920)), c_ab, inp.outputs["Color C"], "MIX", (1020, 920), "grain darkening")
    c_tex = mix_color(tree, 0.25, c_var, grain_noise.outputs["Fac"], "MULTIPLY", (1180, 920), "grain variation")
    base = mix_color(tree, 1.0, c_tex, inp.outputs["Tint"], "MULTIPLY", (1340, 920), "tint")

    height = M(tree, "MULTIPLY", bevel, 0.75, (700, 200))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.10, (700, 60)), (860, 140))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grain_noise.outputs["Fac"], 0.02, (700, -80)), (1000, 60))
    height = M(tree, "MULTIPLY", height, gap, loc=(1140, 20))

    rough_fac = M(tree, "ADD", 0.80, M(tree, "MULTIPLY", grain, 0.40, (1000, -120)), (1160, -120))
    roughness = M(tree, "MULTIPLY", inp.outputs["Roughness"], rough_fac, (1300, -120), True)

    ao_raw = smooth(tree, edge, 0.0, 0.14, (700, -300))
    ao = ao_mix(tree, ao_raw, inp.outputs["AO Strength"], (1000, -340))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], (1180, -500))
    finish_group(tree, base, height, roughness, inp.outputs["Metallic"], normal, ao)


def build_blanks():
    tree = generator_shell("SDS_Gen_Blanks", "BlanksInRow process: row tiles -> bevel -> paper/plastic colour layers -> height/AO/normal.")
    add_float(tree, "Columns", 2.0, 1.0, 16.0, "Blanks across the tile.")
    add_float(tree, "Rows", 2.0, 1.0, 32.0, "Rows of blanks.")
    add_float(tree, "Gap Width", 0.03, 0.0, 0.3, "Gap between blanks.")
    add_float(tree, "Bevel Width", 0.12, 0.0, 0.4, "Rounded blank edge width.")
    add_float(tree, "Grunge Scale", 5.0, 0.5, 80.0, "Broad stain frequency.")
    add_color(tree, "Color A", (0.900, 0.700, 0.620, 1.0), "Blank face.")
    add_color(tree, "Color B", (1.000, 0.830, 0.750, 1.0), "Highlight face.")
    add_color(tree, "Color C", (0.740, 0.540, 0.450, 1.0), "Edge/grunge.")

    inp = N(tree, "NodeGroupInput", (-2000, 0))
    texcoord, mapping = uv_mapping(tree)
    scale_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 250))
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["X"])
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["Y"])
    scale_xyz.inputs["Z"].default_value = 1.0
    L(tree, scale_xyz.outputs["Vector"], mapping.inputs["Scale"])
    rot_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 100))
    L(tree, inp.outputs["Rotation"], rot_xyz.inputs["Z"])
    L(tree, rot_xyz.outputs["Vector"], mapping.inputs["Rotation"])
    uv = mapping.outputs["Vector"]

    cells = N(tree, "ShaderNodeCombineXYZ", (-1300, 200))
    L(tree, inp.outputs["Columns"], cells.inputs["X"])
    L(tree, inp.outputs["Rows"], cells.inputs["Y"])
    cells.inputs["Z"].default_value = 1.0
    coord = VM(tree, "MULTIPLY", uv, cells.outputs["Vector"], (-1150, 200))
    sep = N(tree, "ShaderNodeSeparateXYZ", (-980, 200))
    L(tree, coord, sep.inputs["Vector"])

    col = M(tree, "FLOOR", sep.outputs["X"], None, (-800, 280))
    row = M(tree, "FLOOR", sep.outputs["Y"], None, (-800, 160))
    lx = M(tree, "FRACT", sep.outputs["X"], None, (-800, 40))
    ly = M(tree, "FRACT", sep.outputs["Y"], None, (-800, -80))

    one_lx = M(tree, "SUBTRACT", 1.0, lx, (-620, 40))
    one_ly = M(tree, "SUBTRACT", 1.0, ly, (-620, -80))
    ex = M(tree, "MINIMUM", lx, one_lx, (-460, 40))
    ey = M(tree, "MINIMUM", ly, one_ly, (-460, -80))
    edge = M(tree, "MINIMUM", ex, ey, (-300, -20))

    gap = smooth(tree, edge, 0.0, 0.03, (-120, 180))
    L(tree, inp.outputs["Gap Width"], gap.node.inputs["From Max"])
    bevel = smooth(tree, edge, 0.0, 0.12, (-120, 40))
    L(tree, inp.outputs["Bevel Width"], bevel.node.inputs["From Max"])

    seed_xyz = N(tree, "ShaderNodeCombineXYZ", (-800, 400))
    L(tree, col, seed_xyz.inputs["X"])
    L(tree, row, seed_xyz.inputs["Y"])
    L(tree, inp.outputs["Seed"], seed_xyz.inputs["Z"])
    rand = N(tree, "ShaderNodeTexWhiteNoise", (-620, 440))
    L(tree, seed_xyz.outputs["Vector"], rand.inputs["Vector"])

    grunge_vec = VM(tree, "MULTIPLY", uv, (1.0, 0.35, 1.0), (-460, 520))
    grunge = color_noise(tree, grunge_vec, 6.0, 8.0, 0.7, 0.6, (-260, 560), "stain")
    band = color_noise(tree, uv, 2.5, 3.0, 0.6, 0.2, (-260, 400), "broad band")

    c_ab = mix_color(tree, rand.outputs["Value"], inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (0, 760), "per-blank colour")
    c_gr = mix_color(tree, M(tree, "MULTIPLY", grunge.outputs["Fac"], inp.outputs["Variation"], (0, 900)), c_ab, inp.outputs["Color C"], "MIX", (180, 760), "stain layer")
    c_tex = mix_color(tree, 0.18, c_gr, band.outputs["Fac"], "MULTIPLY", (360, 760), "band variation")
    base = mix_color(tree, 1.0, c_tex, inp.outputs["Tint"], "MULTIPLY", (540, 760), "tint")

    height = M(tree, "MULTIPLY", bevel, 0.85, (0, 200))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grunge.outputs["Fac"], 0.04, (0, 60)), (180, 140))
    height = M(tree, "MULTIPLY", height, gap, loc=(340, 100))

    rough_fac = M(tree, "ADD", 0.85, M(tree, "MULTIPLY", grunge.outputs["Fac"], 0.30, (180, -120)), (340, -120))
    roughness = M(tree, "MULTIPLY", inp.outputs["Roughness"], rough_fac, (500, -120), True)

    ao_raw = smooth(tree, edge, 0.0, 0.16, (180, -300))
    ao = ao_mix(tree, ao_raw, inp.outputs["AO Strength"], (480, -340))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], (700, -500))
    finish_group(tree, base, height, roughness, inp.outputs["Metallic"], normal, ao)


def build_fur():
    tree = generator_shell("SDS_Gen_Fur", "Fur process: waveform strands -> directional distortion -> tile clumps -> root/tip colour -> height/AO/normal.")
    add_float(tree, "Strand Scale", 45.0, 1.0, 400.0, "Strand frequency (SDS waveform/tile sampler scale).")
    add_float(tree, "Clump Scale", 10.0, 0.5, 80.0, "Clump frequency (SDS tile_sampler scale).")
    add_float(tree, "Distortion", 10.0, 0.0, 40.0, "Strand wobble.")
    add_float(tree, "Detail", 8.0, 1.0, 16.0, "Strand detail.")
    add_color(tree, "Root Color", (0.220, 0.060, 0.020, 1.0), "Deep fur / shadow colour.")
    add_color(tree, "Tip Color", (1.000, 0.760, 0.560, 1.0), "Lit fur tip colour.")
    add_color(tree, "Clump Color", (0.480, 0.140, 0.050, 1.0), "Clump shadow tint.")

    inp = N(tree, "NodeGroupInput", (-2000, 0))
    texcoord, mapping = uv_mapping(tree)
    scale_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 250))
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["X"])
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["Y"])
    scale_xyz.inputs["Z"].default_value = 1.0
    L(tree, scale_xyz.outputs["Vector"], mapping.inputs["Scale"])
    rot_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 100))
    L(tree, inp.outputs["Rotation"], rot_xyz.inputs["Z"])
    L(tree, rot_xyz.outputs["Vector"], mapping.inputs["Rotation"])
    uv = mapping.outputs["Vector"]

    wave = N(tree, "ShaderNodeTexWave", (-1100, 400), "fur strands")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.wave_profile = "SIN"
    L(tree, uv, wave.inputs["Vector"])
    L(tree, inp.outputs["Strand Scale"], wave.inputs["Scale"])
    L(tree, inp.outputs["Distortion"], wave.inputs["Distortion"])
    L(tree, inp.outputs["Detail"], wave.inputs["Detail"])
    wave.inputs["Detail Scale"].default_value = 1.4
    wave.inputs["Detail Roughness"].default_value = 0.62

    wave2 = N(tree, "ShaderNodeTexWave", (-1100, 200), "cross strands")
    wave2.wave_type = "BANDS"
    wave2.bands_direction = "Y"
    wave2.wave_profile = "SIN"
    L(tree, uv, wave2.inputs["Vector"])
    L(tree, inp.outputs["Strand Scale"], wave2.inputs["Scale"])
    L(tree, inp.outputs["Distortion"], wave2.inputs["Distortion"])
    L(tree, inp.outputs["Detail"], wave2.inputs["Detail"])
    wave2.inputs["Detail Scale"].default_value = 1.8
    wave2.inputs["Detail Roughness"].default_value = 0.55

    strands = M(tree, "MULTIPLY", wave.outputs["Fac"], 0.65, (-880, 400))
    strands = M(tree, "ADD", strands, M(tree, "MULTIPLY", wave2.outputs["Fac"], 0.35, (-880, 240)), (-700, 340))

    clump_noise = color_noise(tree, uv, 6.0, 7.0, 0.7, 0.8, (-880, 40), "clump noise")
    vor = N(tree, "ShaderNodeTexVoronoi", (-880, -140), "clump cells")
    vor.feature = "F1"
    vor.distance = "EUCLIDEAN"
    L(tree, uv, vor.inputs["Vector"])
    L(tree, inp.outputs["Clump Scale"], vor.inputs["Scale"])
    vor.inputs["Randomness"].default_value = 0.9
    clump = smooth(tree, vor.outputs["Distance"], 0.0, 0.55, (-680, -140))
    clump = M(tree, "MULTIPLY", clump, 0.65, (-520, -140))
    clump = M(tree, "ADD", clump, M(tree, "MULTIPLY", clump_noise.outputs["Fac"], 0.35, (-520, 0)), (-360, -60))

    comb = M(tree, "MULTIPLY", strands, M(tree, "ADD", 0.35, M(tree, "MULTIPLY", clump, 0.65, (-180, -60)), (-20, 20)), (140, 60))
    fine = color_noise(tree, uv, 90.0, 6.0, 0.6, 0.0, (-20, 260), "fine tips")
    height = M(tree, "ADD", comb, M(tree, "MULTIPLY", fine.outputs["Fac"], 0.12, (140, 220)), (300, 140))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", clump, 0.25, (300, 0)), (460, 100))

    root_tip = smooth(tree, height, 0.22, 0.85, (620, 420))
    c_roots = mix_color(tree, root_tip, inp.outputs["Root Color"], inp.outputs["Tip Color"], "MIX", (800, 420), "root to tip")
    c_clump = mix_color(tree, M(tree, "MULTIPLY", clump, 0.45, (620, 560)), c_roots, inp.outputs["Clump Color"], "MIX", (960, 480), "clump tint")
    c_tex = mix_color(tree, 0.20, c_clump, fine.outputs["Fac"], "MULTIPLY", (1120, 480), "fine variation")
    base = mix_color(tree, 1.0, c_tex, inp.outputs["Tint"], "MULTIPLY", (1280, 480), "tint")

    rough_fac = M(tree, "ADD", 0.82, M(tree, "MULTIPLY", fine.outputs["Fac"], 0.35, (1120, -120)), (1280, -120))
    roughness = M(tree, "MULTIPLY", inp.outputs["Roughness"], rough_fac, (1420, -120), True)

    ao_raw = smooth(tree, height, 0.0, 0.55, (800, -300))
    ao = ao_mix(tree, ao_raw, inp.outputs["AO Strength"], (1080, -340))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], (1280, -500))
    finish_group(tree, base, height, roughness, inp.outputs["Metallic"], normal, ao)


def build_feather():
    tree = generator_shell("SDS_Gen_Feather", "Bird process: feather cells + barbs -> layered colour -> height/AO/normal.")
    add_float(tree, "Feather Scale", 28.0, 1.0, 200.0, "Feather cell frequency.")
    add_float(tree, "Barb Scale", 110.0, 1.0, 600.0, "Barb frequency within feathers.")
    add_float(tree, "Distortion", 6.0, 0.0, 30.0, "Barb wobble.")
    add_color(tree, "Color A", (0.070, 0.105, 0.470, 1.0), "Deep feather colour.")
    add_color(tree, "Color B", (0.290, 0.370, 1.000, 1.0), "Lit feather colour.")
    add_color(tree, "Color C", (0.020, 0.030, 0.150, 1.0), "Feather shadow.")

    inp = N(tree, "NodeGroupInput", (-2000, 0))
    texcoord, mapping = uv_mapping(tree)
    scale_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 250))
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["X"])
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["Y"])
    scale_xyz.inputs["Z"].default_value = 1.0
    L(tree, scale_xyz.outputs["Vector"], mapping.inputs["Scale"])
    rot_xyz = N(tree, "ShaderNodeCombineXYZ", (-1550, 100))
    L(tree, inp.outputs["Rotation"], rot_xyz.inputs["Z"])
    L(tree, rot_xyz.outputs["Vector"], mapping.inputs["Rotation"])
    uv = mapping.outputs["Vector"]

    vor = N(tree, "ShaderNodeTexVoronoi", (-1150, 420), "feather cells")
    vor.feature = "F1"
    vor.distance = "EUCLIDEAN"
    L(tree, uv, vor.inputs["Vector"])
    L(tree, inp.outputs["Feather Scale"], vor.inputs["Scale"])
    vor.inputs["Randomness"].default_value = 0.85
    cell = smooth(tree, vor.outputs["Distance"], 0.0, 0.62, (-950, 420))

    barbs = N(tree, "ShaderNodeTexWave", (-1150, 180), "barbs")
    barbs.wave_type = "BANDS"
    barbs.bands_direction = "X"
    barbs.wave_profile = "SIN"
    L(tree, uv, barbs.inputs["Vector"])
    L(tree, inp.outputs["Barb Scale"], barbs.inputs["Scale"])
    L(tree, inp.outputs["Distortion"], barbs.inputs["Distortion"])
    barbs.inputs["Detail"].default_value = 6.0
    barbs.inputs["Detail Scale"].default_value = 1.5
    barbs.inputs["Detail Roughness"].default_value = 0.6

    strand = M(tree, "MULTIPLY", barbs.outputs["Fac"], 0.55, (-950, 180))
    strand = M(tree, "ADD", strand, M(tree, "MULTIPLY", cell, 0.45, (-950, 40)), (-780, 120))

    noise = color_noise(tree, uv, 38.0, 7.0, 0.65, 0.4, (-780, -160), "feather noise")
    cell_color = N(tree, "ShaderNodeSeparateColor", (-780, -340))
    L(tree, vor.outputs["Color"], cell_color.inputs["Color"])

    height = M(tree, "ADD", strand, M(tree, "MULTIPLY", noise.outputs["Fac"], 0.10, (-560, -160)), (-380, 100))
    height = M(tree, "MULTIPLY", height, M(tree, "ADD", 0.55, M(tree, "MULTIPLY", cell, 0.45, (-560, 20)), (-380, -20)), (-200, 60))

    c_ab = mix_color(tree, cell_color.outputs["Red"], inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (-200, 520), "per-feather colour")
    c_shadow = mix_color(tree, M(tree, "SUBTRACT", 1.0, cell, (-380, 620)), c_ab, inp.outputs["Color C"], "MIX", (-20, 520), "feather shadow")
    c_tex = mix_color(tree, 0.22, c_shadow, noise.outputs["Fac"], "MULTIPLY", (160, 520), "barb variation")
    base = mix_color(tree, 1.0, c_tex, inp.outputs["Tint"], "MULTIPLY", (320, 520), "tint")

    rough_fac = M(tree, "ADD", 0.80, M(tree, "MULTIPLY", noise.outputs["Fac"], 0.35, (160, -120)), (320, -120))
    roughness = M(tree, "MULTIPLY", inp.outputs["Roughness"], rough_fac, (480, -120), True)

    ao_raw = smooth(tree, height, 0.0, 0.55, (160, -300))
    ao = ao_mix(tree, ao_raw, inp.outputs["AO Strength"], (440, -340))
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], (620, -500))
    finish_group(tree, base, height, roughness, inp.outputs["Metallic"], normal, ao)


# --------------------------------------------------------------------------
# materials
# --------------------------------------------------------------------------

MATERIALS = [
    {
        "name": "SDS_P_BlueBrick",
        "label": "BlueBrick",
        "group": "SDS_Gen_Brick",
        "source": "C:/Programs/Adobe/SDS/BlueBrick/BlueBrick.sbs",
        "params": {
            "Columns": 9.0, "Rows": 30.0, "Mortar Width": 0.045, "Bevel Width": 0.16,
            "Variation": 0.55, "Seed": 7.0, "Roughness": 0.62, "Metallic": 0.0,
            "Normal Strength": 1.0, "AO Strength": 1.0,
            "Color A": (0.756, 0.741, 0.698, 1.0),
            "Color B": (0.520, 0.565, 0.650, 1.0),
            "Color C": (0.342, 0.338, 0.315, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.30, 0.26, 0.22, 1.0),
    },
    {
        "name": "SDS_P_WoodSquareFloor",
        "label": "WoodSquareFloor",
        "group": "SDS_Gen_WoodPlanks",
        "source": "C:/Programs/Adobe/SDS/WoodSquareFloor/WoodSquareFloor.sbs",
        "params": {
            "Columns": 1.0, "Rows": 4.0, "Gap Width": 0.018, "Bevel Width": 0.08,
            "Grain Scale": 34.0, "Variation": 0.45, "Seed": 3.0,
            "Roughness": 0.52, "Metallic": 0.0, "Normal Strength": 1.0, "AO Strength": 1.0,
            "Color A": (0.357, 0.243, 0.165, 1.0),
            "Color B": (0.560, 0.395, 0.250, 1.0),
            "Color C": (0.255, 0.165, 0.105, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.51, 0.37, 0.28, 1.0),
    },
    {
        "name": "SDS_P_BlanksInRow_A",
        "label": "BlanksInRow A",
        "group": "SDS_Gen_Blanks",
        "source": "C:/Programs/Adobe/SDS/BlanksInRow/BlanksInRow.sbs",
        "params": {
            "Columns": 2.0, "Rows": 2.0, "Gap Width": 0.025, "Bevel Width": 0.12,
            "Grunge Scale": 5.0, "Variation": 0.30, "Seed": 1.0,
            "Roughness": 0.42, "Metallic": 0.0, "Normal Strength": 1.0, "AO Strength": 1.0,
            "Color A": (0.900, 0.700, 0.620, 1.0),
            "Color B": (1.000, 0.830, 0.750, 1.0),
            "Color C": (0.740, 0.540, 0.450, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.90, 0.70, 0.62, 1.0),
    },
    {
        "name": "SDS_P_BlanksInRow_B",
        "label": "BlanksInRow B",
        "group": "SDS_Gen_Blanks",
        "source": "C:/Programs/Adobe/SDS/BlanksInRow/BlanksInRow.sbs (basecolor2)",
        "params": {
            "Columns": 2.0, "Rows": 2.0, "Gap Width": 0.025, "Bevel Width": 0.12,
            "Grunge Scale": 5.0, "Variation": 0.30, "Seed": 1.0,
            "Roughness": 0.42, "Metallic": 0.0, "Normal Strength": 1.0, "AO Strength": 1.0,
            "Color A": (0.908, 0.845, 0.682, 1.0),
            "Color B": (1.000, 0.980, 0.816, 1.0),
            "Color C": (0.808, 0.741, 0.576, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.91, 0.85, 0.68, 1.0),
    },
    {
        "name": "SDS_P_Fur",
        "label": "Fur",
        "group": "SDS_Gen_Fur",
        "source": "C:/Programs/Adobe/SDS/Fur/Fur.sbs",
        "params": {
            "Strand Scale": 45.0, "Clump Scale": 10.0, "Distortion": 11.0, "Detail": 8.0,
            "Variation": 0.5, "Seed": 5.0,
            "Roughness": 0.55, "Metallic": 0.0, "Normal Strength": 1.2, "AO Strength": 1.0,
            "Root Color": (0.25, 0.060, 0.020, 1.0),
            "Tip Color": (1.000, 0.500, 0.280, 1.0),
            "Clump Color": (0.480, 0.130, 0.050, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.70, 0.26, 0.15, 1.0),
    },
    {
        "name": "SDS_P_Bird_Blue",
        "label": "Bird Blue",
        "group": "SDS_Gen_Feather",
        "source": "C:/Programs/Adobe/SDS/Bird/Blue (Blue_basecolor.png)",
        "params": {
            "Feather Scale": 30.0, "Barb Scale": 120.0, "Distortion": 7.0, "Variation": 0.5, "Seed": 2.0,
            "Roughness": 0.48, "Metallic": 0.0, "Normal Strength": 1.0, "AO Strength": 0.85,
            "Color A": (0.071, 0.107, 0.471, 1.0),
            "Color B": (0.288, 0.369, 1.000, 1.0),
            "Color C": (0.020, 0.030, 0.150, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.15, 0.21, 0.70, 1.0),
    },
    {
        "name": "SDS_P_Bird_Orange",
        "label": "Bird Orange",
        "group": "SDS_Gen_Feather",
        "source": "C:/Programs/Adobe/SDS/Bird/Orange (Orange_basecolor.png)",
        "params": {
            "Feather Scale": 30.0, "Barb Scale": 120.0, "Distortion": 7.0, "Variation": 0.5, "Seed": 2.0,
            "Roughness": 0.48, "Metallic": 0.0, "Normal Strength": 1.0, "AO Strength": 0.85,
            "Color A": (0.471, 0.213, 0.071, 1.0),
            "Color B": (1.000, 0.600, 0.288, 1.0),
            "Color C": (0.150, 0.050, 0.020, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.70, 0.36, 0.15, 1.0),
    },
    {
        "name": "SDS_P_Bird_White",
        "label": "Bird White",
        "group": "SDS_Gen_Feather",
        "source": "C:/Programs/Adobe/SDS/Bird/White (White_basecolor.png)",
        "params": {
            "Feather Scale": 30.0, "Barb Scale": 120.0, "Distortion": 7.0, "Variation": 0.5, "Seed": 2.0,
            "Roughness": 0.48, "Metallic": 0.0, "Normal Strength": 1.0, "AO Strength": 0.85,
            "Color A": (0.466, 0.452, 0.316, 1.0),
            "Color B": (1.000, 1.000, 0.699, 1.0),
            "Color C": (0.250, 0.240, 0.160, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.69, 0.67, 0.46, 1.0),
    },
]


def make_material(definition):
    mat = bpy.data.materials.new(definition["name"])
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    output = N(tree, "ShaderNodeOutputMaterial", (700, 0))
    group = N(tree, "ShaderNodeGroup", (-200, 0))
    group.node_tree = bpy.data.node_groups[definition["group"]]
    group.label = definition["group"]
    for key, value in definition["params"].items():
        socket = group.inputs.get(key)
        if socket is None:
            raise KeyError(f"{definition['name']}: missing group input {key}")
        socket.default_value = value

    ao_mix = mix_color(tree, 1.0, group.outputs["BaseColor"], group.outputs["AO"], "MULTIPLY", (120, 160), "AO multiply")
    principled = N(tree, "ShaderNodeBsdfPrincipled", (380, 0))
    L(tree, ao_mix, principled.inputs["Base Color"])
    L(tree, group.outputs["Roughness"], principled.inputs["Roughness"])
    L(tree, group.outputs["Metallic"], principled.inputs["Metallic"])
    L(tree, group.outputs["Normal"], principled.inputs["Normal"])
    principled.inputs["Alpha"].default_value = 1.0
    L(tree, principled.outputs["BSDF"], output.inputs["Surface"])

    mat.diffuse_color = definition["swatch"]
    mat["sds_source_graph"] = definition["source"]
    mat["sds_flow"] = "procedural generator -> six channels -> Principled"
    mat["sds_generator"] = definition["group"]
    return mat


def make_preview(materials):
    scene = bpy.context.scene
    scene.name = "SDS_Procedural_Preview"
    world = bpy.data.worlds.new("SDS_Procedural_World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.035, 0.04, 0.05, 1.0)
    background.inputs["Strength"].default_value = 0.35
    scene.world = world

    floor_mesh = bpy.data.meshes.new("SDS_Procedural_Floor_Mesh")
    floor_mesh.from_pydata([(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("SDS_Procedural_Floor", floor_mesh)
    scene.collection.objects.link(floor)
    floor_mat = bpy.data.materials.new("SDS_Procedural_Floor_Material")
    floor_mat.use_nodes = True
    floor_principled = floor_mat.node_tree.nodes.get("Principled BSDF")
    floor_principled.inputs["Base Color"].default_value = (0.055, 0.06, 0.065, 1.0)
    floor_principled.inputs["Roughness"].default_value = 0.9
    floor_mesh.materials.append(floor_mat)

    label_mat = bpy.data.materials.new("SDS_Procedural_Label_Material")
    label_mat.use_nodes = True
    label_mat.node_tree.nodes.clear()
    emission = N(label_mat.node_tree, "ShaderNodeEmission", (0, 0))
    emission.inputs["Color"].default_value = (0.92, 0.94, 0.98, 1.0)
    emission.inputs["Strength"].default_value = 2.0
    label_out = N(label_mat.node_tree, "ShaderNodeOutputMaterial", (250, 0))
    L(label_mat.node_tree, emission.outputs[0], label_out.inputs["Surface"])

    for index, (definition, material) in enumerate(materials):
        column = index % 4
        row = index // 4
        x = (column - 1.5) * 2.55
        y = (0.5 - row) * 3.0
        bpy.ops.mesh.primitive_cube_add(size=1.55, location=(x, y, 0.82))
        obj = bpy.context.object
        obj.name = "PROC_" + definition["name"]
        obj.data.materials.append(material)
        bevel = obj.modifiers.new("SDS_Preview_Bevel", "BEVEL")
        bevel.width = 0.075
        bevel.segments = 3
        obj.rotation_euler[2] = 0.16

        curve = bpy.data.curves.new("LABEL_" + definition["name"], type="FONT")
        curve.body = definition["label"]
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.19
        label = bpy.data.objects.new("LABEL_" + definition["name"], curve)
        label.location = (x, y - 1.02, 0.55)
        label.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        label.data.materials.append(label_mat)
        scene.collection.objects.link(label)

    camera_data = bpy.data.cameras.new("SDS_Procedural_Camera")
    camera_data.lens = 52.0
    camera = bpy.data.objects.new("SDS_Procedural_Camera", camera_data)
    camera.location = (8.2, -14.0, 8.8)
    camera.rotation_euler = (Vector((0.0, 0.0, 0.85)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera

    for name, location, energy, size in (
        ("SDS_Procedural_Key", (5.0, -6.0, 8.0), 1000.0, 4.0),
        ("SDS_Procedural_Fill", (-6.0, -4.0, 6.0), 550.0, 5.0),
        ("SDS_Procedural_Rim", (0.0, 6.0, 7.0), 850.0, 3.5),
    ):
        light_data = bpy.data.lights.new(name, "AREA")
        light_data.energy = energy
        light_data.size = size
        light = bpy.data.objects.new(name, light_data)
        light.location = location
        light.rotation_euler = (Vector((0.0, 0.0, 1.0)) - light.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 1100
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "AgX"
    scene.render.film_transparent = False
    scene.render.filepath = str(PREVIEWS / "SDS-Procedural-v1.png")


def write_readme(manifest):
    lines = [
        "# SDS-Procedural-v1",
        "",
        "按 `C:\\Programs\\Adobe\\SDS` 中四套 Substance Designer 图的输出流程重建的 Blender 程序化材质库。",
        "这里复刻的是**节点组生成六通道材质的过程**，不是把 SDS 导出的贴图重新接一遍。",
        "",
        "## 流程",
        "",
        "每个 `SDS_Gen_*` 节点组都输出六条通道：",
        "",
        "- `BaseColor`：图案底色 + 分层颜色变化 + 污渍/磨损。",
        "- `Height`：图案高度、倒角、缝隙和细噪声。",
        "- `Roughness`：基础粗糙度叠加图案变化。",
        "- `Metallic`：来自 SDS 图的常量或掩膜。",
        "- `Normal`：由 `Height` 经 Bump 生成。",
        "- `AO`：由缝隙/倒角/凹陷掩膜生成的腔体遮蔽。",
        "",
        "材质外壳把 `BaseColor × AO` 接到 Principled BSDF，并接上 `Roughness`、`Metallic`、`Normal`。",
        "",
        "## 对应关系",
        "",
        "| Blender 节点组 | SDS 图 | 主要阶段 |",
        "|---|---|---|",
        "| `SDS_Gen_Brick` | BlueBrick.sbs | 9×30 砖块 tile_generator → bevel → 颜色层 → 腔体 AO |",
        "| `SDS_Gen_WoodPlanks` | WoodSquareFloor.sbs | 1×4 板条 tile_generator → 缝隙/倒角 → 木纹 → 颜色 |",
        "| `SDS_Gen_Blanks` | BlanksInRow.sbs | 2×2 blank 排列 → 倒角 → 纸/塑颜色 → 污渍 |",
        "| `SDS_Gen_Fur` | Fur.sbs | wave 毛束 → 方向扰动 → tile_sampler 毛簇 → 根/梢颜色 |",
        "| `SDS_Gen_Feather` | Bird/*_basecolor | 羽片 cell → 羽枝 wave → 分色 → 高度/AO |",
        "",
        "## 参数",
        "",
        "生成器暴露 `Scale`、`Rotation`、`Variation`、`Seed`、`Roughness`、`Metallic`、`Normal Strength`、`AO Strength`、`Tint`，以及各图案自己的行列数、缝隙、倒角、颜色。",
        "`Seed` 控制每块砖/每块板的随机差异；`Variation` 控制污渍和颜色层的强度。",
        "",
        "## 与 SDS 的差异",
        "",
        "SDS 图使用了大量库节点（Bevel、Blur HQ、Slope Blur、HBAO、Curvature Smooth 等），其中 HBAO、Curvature、Slope Blur 是多点邻域采样。",
        "本版用 Blender 的图案边缘距离、腔体掩膜和 Bump 复现同一段流程的输出语义；底色、行列数、缝隙、倒角、粗糙度和颜色取自 SDS 图的参数。",
        "因此这是可编辑的程序化重建，不是逐像素克隆；贴图基准版本仍在 `SDS-Restoration-v1`，可用于 A/B。",
        "",
        "## 文件",
        "",
        "- `SDS-Procedural-v1.blend`：材质库与 4×2 预览场景。",
        "- `previews/SDS-Procedural-v1.png`：预览渲染。",
        "- `reports/build.json`：材质、参数、节点组统计。",
        "- `reports/graphs/`：从 `.sbs` 解析出的原始节点图与依赖库蓝图（只读分析结果）。",
        "- `recovery/`：与正式文件哈希一致的恢复副本。",
        "",
        "## 来源",
        "",
        f"- SDS 根目录：`{manifest['source_root']}`",
        f"- 构建时间：`{manifest['created']}`",
        f"- Blender：`{manifest['blender']}`",
        "",
        "SDS 源目录只读；未使用 `261018-PCG-Plants` 或 `261006-PCG` 的材质与 PCG 资源。",
    ]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0

    build_brick()
    build_wood()
    build_blanks()
    build_fur()
    build_feather()

    materials = [(definition, make_material(definition)) for definition in MATERIALS]
    make_preview(materials)

    readme_probe = "\n".join([
        "SDS-Procedural-v1",
        "Procedural reconstruction of the SDS node-group output flow.",
        "Generators: " + ", ".join(sorted(g.name for g in bpy.data.node_groups)),
        "Materials: " + ", ".join(d["name"] for d, _ in materials),
    ])
    bpy.data.texts.new("SDS_Procedural_README").write(readme_probe)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)

    main_hash = hashlib_sha256(BLEND_PATH)
    recovery_blend = RECOVERY / BLEND_PATH.name
    if recovery_blend.exists():
        raise RuntimeError(f"Refusing to overwrite existing recovery: {recovery_blend}")
    shutil_copy(BLEND_PATH, recovery_blend)
    if hashlib_sha256(recovery_blend) != main_hash:
        raise RuntimeError("Recovery copy hash mismatch")

    manifest = {
        "schema": "lab-b.sds-procedural.v1",
        "created": _now(),
        "source_root": "C:\\Programs\\Adobe\\SDS",
        "output_blend": str(BLEND_PATH),
        "blender": bpy.app.version_string,
        "materials": [
            {
                "name": definition["name"],
                "generator": definition["group"],
                "source": definition["source"],
                "params": definition["params"],
                "node_count": len(bpy.data.node_groups[definition["group"]].nodes),
            }
            for definition, _ in materials
        ],
        "generators": {
            group.name: {
                "nodes": len(group.nodes),
                "inputs": [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "INPUT"],
                "outputs": [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"],
            }
            for group in bpy.data.node_groups
            if group.name.startswith("SDS_Gen_")
        },
        "recovery": {"path": str(recovery_blend), "sha256": hashlib_sha256(recovery_blend)},
        "notes": [
            "Procedural reconstruction of the SDS node-graph output flow.",
            "No image textures are used by the procedural generators.",
            "SDS-Restoration-v1 remains the baked reference for A/B.",
        ],
    }
    (REPORTS / "build.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # The graph blueprints are produced by extract_sds_graphs.py into the v1
    # reports folder; mirror them here so this release is self-contained.
    v1_graphs = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1" / "reports" / "graphs"
    if v1_graphs.is_dir():
        target = REPORTS / "graphs"
        target.mkdir(parents=True, exist_ok=True)
        for source in v1_graphs.glob("*.json"):
            shutil_copy(source, target / source.name)
    write_readme(manifest)
    print("__SDS_PROCEDURAL_BUILT__", BLEND_PATH, flush=True)


def hashlib_sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def shutil_copy(source: Path, target: Path) -> None:
    import shutil
    shutil.copy2(source, target)


def _now() -> str:
    import datetime
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


if __name__ == "__main__":
    main()
