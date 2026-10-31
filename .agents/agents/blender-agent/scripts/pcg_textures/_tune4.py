from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"COUNT {n} expected {count}: {old[:100]!r}")
    s = s.replace(old, new)

# Fur: broader smooth ribbon shading, weak fibre detail
rep('M(tree, "MULTIPLY", width, 0.18, (-650, 300))', 'M(tree, "MULTIPLY", width, 0.10, (-650, 300))')
rep('M(tree, "MULTIPLY", width, 0.62, (-650, 180))', 'M(tree, "MULTIPLY", width, 0.75, (-650, 180))')
rep('cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.30, 0.26, (100, 980))', 'cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.48, 0.24, (100, 980))')
rep('M(tree, "MULTIPLY", fiber, 0.14, (250, 1200)), 1.0', 'M(tree, "MULTIPLY", fiber, 0.05, (250, 1200)), 1.0')
rep('M(tree, "MULTIPLY", fiber, 0.18, (900, 840))', 'M(tree, "MULTIPLY", fiber, 0.08, (900, 840))')
rep('M(tree, "MULTIPLY", sheen, 0.16, (1100, 1160))', 'M(tree, "MULTIPLY", sheen, 0.22, (1100, 1160))')

# Feather: replace sine bands with jittered soft ribbons along the flow
old = '''    s = M(tree, "MULTIPLY", rx, inp.outputs["Barb Scale"], (-1500, 340), label="Barb_Coordinate")
    phase = M(tree, "ADD", s, M(tree, "MULTIPLY", wc, 0.55, (-1500, 760)), (-1300, 340))
    tau = 6.283185307179586
    sin1 = N(tree, "ShaderNodeMath", (-1100, 340), "Barb_Sine")
    sin1.operation = "SINE"
    L(tree, M(tree, "MULTIPLY", phase, tau, (-1250, 420)), sin1.inputs[0])
    barb1 = M3(tree, "MULTIPLY_ADD", sin1.outputs[0], 0.5, 0.5, (-900, 340))
    sin2 = N(tree, "ShaderNodeMath", (-1100, 460), "Barb_Harmonic")
    sin2.operation = "SINE"
    L(tree, M(tree, "MULTIPLY", M(tree, "ADD", M(tree, "MULTIPLY", s, 0.50, (-1300, 520)), M(tree, "MULTIPLY", wc2, 0.40, (-1300, 600)), (-1150, 520)), tau, (-1000, 520)), sin2.inputs[0])
    barb2 = M3(tree, "MULTIPLY_ADD", sin2.outputs[0], 0.5, 0.5, (-900, 460))
    barb = M(tree, "ADD", M(tree, "MULTIPLY", barb1, 0.78, (-750, 380)), M(tree, "MULTIPLY", barb2, 0.22, (-750, 500)), (-550, 420), label="Barb_Profile")
    sc = M(tree, "FRACT", s, None, (-1300, 700))
    ridge_d = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", sc, 0.5, (-1100, 700)), None, (-950, 700))
    ridge = M(tree, "SUBTRACT", 1.0, smooth(tree, ridge_d, 0.02, 0.18, (-800, 700), "Sheen_Ridge"), (-600, 700), label="Barb_Sheen")'''
new = '''    s = M(tree, "MULTIPLY", rx, inp.outputs["Barb Scale"], (-1500, 340), label="Barb_Coordinate")
    sc = M(tree, "FRACT", s, None, (-1300, 700))
    sid = M(tree, "FLOOR", s, None, (-1300, 640))
    sid_comb = N(tree, "ShaderNodeCombineXYZ", (-1150, 640))
    L(tree, sid, sid_comb.inputs["X"])
    L(tree, inp.outputs["Seed"], sid_comb.inputs["Y"])
    srnd = white_noise(tree, sid_comb.outputs["Vector"], (-1000, 640), "Barb_Random")
    srnd2 = white_noise(tree, sid_comb.outputs["Vector"], (-1000, 560), "Barb_Random_B", w=7.7)
    center = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", srnd, 0.5, (-850, 640)), 0.24, 0.5, (-700, 640))
    width = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", srnd2, 0.5, (-850, 560)), 0.20, 0.48, (-700, 560))
    bdist = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", sc, center, (-550, 700)), None, (-400, 700))
    barb = M(tree, "SUBTRACT", 1.0, smooth(tree, bdist, M(tree, "MULTIPLY", width, 0.22, (-400, 600)), M(tree, "MULTIPLY", width, 0.78, (-400, 520)), (-250, 700), "Barb_Soft"), (-50, 700), label="Barb_Profile")
    ridge = M(tree, "SUBTRACT", 1.0, smooth(tree, bdist, 0.015, 0.10, (-250, 560), "Sheen_Ridge"), (-50, 560), label="Barb_Sheen")'''
rep(old, new)
rep('M(tree, "MULTIPLY", barb, 0.18, (-550, 980)), 0.28', 'M(tree, "MULTIPLY", barb, 0.34, (-550, 980)), 0.22')
rep('M(tree, "MULTIPLY", ridge, 0.10, (-350, 860))', 'M(tree, "MULTIPLY", ridge, 0.12, (-350, 860))')
rep('M(tree, "SUBTRACT", patch_s, 0.5, (-350, 1120)), 0.10', 'M(tree, "SUBTRACT", patch_s, 0.5, (-350, 1120)), 0.16')
rep('M(tree, "SUBTRACT", fine, 0.5, (-150, 1240)), 0.10', 'M(tree, "SUBTRACT", fine, 0.5, (-150, 1240)), 0.04')
rep('M(tree, "MULTIPLY", ridge, 0.12, (550, 1120))', 'M(tree, "MULTIPLY", ridge, 0.10, (550, 1120))')
rep('M(tree, "MULTIPLY", barb, 0.03, (350, 620))', 'M(tree, "MULTIPLY", barb, 0.04, (350, 620))')
rep('M(tree, "MULTIPLY", ridge, 0.025, (550, 500))', 'M(tree, "MULTIPLY", ridge, 0.03, (550, 500))')
rep('add_float(tree, "Barb Scale", 58.0, 8.0, 160.0', 'add_float(tree, "Barb Scale", 44.0, 8.0, 160.0')
s = s.replace('"Barb Scale": 58.0', '"Barb Scale": 44.0')

p.write_text(s, encoding="utf-8")
print("PATCHED TUNE4")
