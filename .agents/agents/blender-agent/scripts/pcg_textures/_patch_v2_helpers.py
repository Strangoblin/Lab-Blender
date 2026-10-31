from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count} match, got {n}: {old[:80]!r}")
    s = s.replace(old, new)

rep("smooth = v1.smooth\n", "")

rep(
'''def noise_fac(tree, vector, scale, detail=6.0, roughness=0.6, distortion=0.0, loc=(0, 0), label=None):
    node = v1.color_noise(tree, vector, scale, detail, roughness, distortion, loc, label)
    return node.outputs["Fac"]
uv_mapping = v1.uv_mapping''',
'''def noise_fac(tree, vector, scale, detail=6.0, roughness=0.6, distortion=0.0, loc=(0, 0), label=None):
    node = v1.color_noise(tree, vector, scale, detail, roughness, distortion, loc, label)
    return node.outputs["Fac"]


def M3(tree, op, a, b, c, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeMath", loc, label)
    node.operation = op
    for index, value in enumerate((a, b, c)):
        if value is None:
            continue
        if isinstance(value, (int, float)):
            node.inputs[index].default_value = float(value)
        else:
            L(tree, value, node.inputs[index])
    return node.outputs[0]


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
    L(tree, value, node.inputs["Value"])
    for name, bound in (("From Min", lo), ("From Max", hi)):
        if isinstance(bound, (int, float)):
            node.inputs[name].default_value = float(bound)
        else:
            L(tree, bound, node.inputs[name])
    node.inputs["To Min"].default_value = 0.0
    node.inputs["To Max"].default_value = 1.0
    return node


def smooth(tree, value, lo, hi, loc=(0, 0), label=None):
    return map_range_node(tree, value, lo, hi, loc, label).outputs["Result"]


uv_mapping = v1.uv_mapping''')

rep(
'''def edge_band(tree, edge, gap, bevel, loc=(0, 0)):
    face = smooth(tree, edge, gap, bevel, loc, "SDS_Bevel")
    seam = smooth(tree, edge, gap, gap + max(0.004, bevel * 0.25), (loc[0] + 200, loc[1] - 160), "SDS_Gap")
    return face, seam''',
'''def edge_band(tree, edge, gap, bevel, loc=(0, 0)):
    face = map_range_node(tree, edge, gap, bevel, loc, "SDS_Bevel")
    if isinstance(bevel, (int, float)):
        quarter = max(0.004, bevel * 0.25)
    else:
        scaled = M(tree, "MULTIPLY", bevel, 0.25, (loc[0] + 60, loc[1] - 220))
        quarter = M(tree, "MAXIMUM", scaled, 0.004, (loc[0] + 200, loc[1] - 220))
    if isinstance(gap, (int, float)) and isinstance(quarter, (int, float)):
        high = gap + quarter
    else:
        high = M(tree, "ADD", gap, quarter, (loc[0] + 340, loc[1] - 280))
    seam = map_range_node(tree, edge, gap, high, (loc[0] + 200, loc[1] - 160), "SDS_Gap")
    return face.outputs["Result"], seam.outputs["Result"]''')

p.write_text(s, encoding="utf-8")
print("patch helpers ok", len(s))
