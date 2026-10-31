from pathlib import Path

p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"COUNT {n} expected {count}: {old[:100]!r}")
    s = s.replace(old, new)

# ---------------- Wood: full-size diamond, six mitred rings ----------------
rep('add_float(tree, "Central Size", 0.30, 0.12, 0.45, "Half size of the central diamond in UV units.")',
    'add_float(tree, "Central Size", 0.50, 0.30, 0.50, "Half size of the central diamond in UV units.")')
rep('add_float(tree, "Ring Spacing", 0.145, 0.05, 0.30, "Spacing of the concentric parquet rings.")',
    'add_float(tree, "Ring Spacing", 0.075, 0.04, 0.12, "Spacing of the concentric parquet rings.")')
rep('''    b1 = M(tree, "ADD", central, spacing, (-2400, 700))
    b2 = M(tree, "ADD", b1, spacing, (-2250, 700))
    b3 = M(tree, "ADD", b2, spacing, (-2100, 700))
    b4 = M(tree, "ADD", b3, spacing, (-1950, 700))''',
'''    bounds = []
    for index in range(6):
        base = central if index == 0 else bounds[-1]
        bounds.append(M(tree, "ADD", base, spacing, (-2400 + index * 120, 700)))''')
rep('for index, bound in enumerate((b1, b2, b3, b4)):', 'for index, bound in enumerate(bounds):')
rep('''    ushift = M(tree, "ADD", u, M(tree, "MULTIPLY", row_rnd, 0.72, (-2100, 1380)), (-1950, 1240))
    uh = M(tree, "MULTIPLY", ushift, 2.0, (-1800, 1240))
    uf = M(tree, "FRACT", uh, None, (-1650, 1240))
    ucol = M(tree, "FLOOR", uh, None, (-1650, 1360))
    hdist = M(tree, "MINIMUM", uf, M(tree, "SUBTRACT", 1.0, uf, (-1650, 1120)), (-1500, 1240))
    hdist = M(tree, "DIVIDE", hdist, 2.0, (-1350, 1240), label="Plank_Joint_Distance")

    cedge = M(tree, "MINIMUM", vdist, hdist, (-1200, 1180), label="Central_Seam_Distance")''',
'''    cedge = M(tree, "MULTIPLY", vdist, 1.0, (-1200, 1180), label="Central_Seam_Distance")''')
rep('    L(tree, ucol, seg_comb.inputs["X"])', '    seg_comb.inputs["X"].default_value = 0.0')
rep('''    tone = M3(tree, "MULTIPLY_ADD", ring_rnd, 0.18, 0.86, (-2000, 2120))
    tone = M(tree, "ADD", tone, M(tree, "MULTIPLY", seg_rnd, 0.10, (-1850, 2240)), (-1700, 2120))''',
'''    tone = M3(tree, "MULTIPLY_ADD", ring_rnd, 0.16, 0.88, (-2000, 2120))
    tone = M(tree, "ADD", tone, M(tree, "MULTIPLY", row_rnd, 0.14, (-1950, 2300)), (-1800, 2120))
    tone = M(tree, "ADD", tone, M(tree, "MULTIPLY", seg_rnd, 0.06, (-1850, 2240)), (-1700, 2120))''')

# Oriented grain: horizontal in planks, mitred along ring edges.
anchor = '''    pores = noise_fac(tree, VM(tree, "MULTIPLY", uv, (4.0, 92.0, 1.0), (-1500, 2060)), 1.0, 2.0, 0.45, 0.0, (-1300, 2020), "Fine_Pores")'''
extra = anchor + '''

    # Mitred ring grain: long fibres follow the diamond edges; planks stay horizontal.
    qu = M(tree, "SUBTRACT", u, 0.5, (-1500, 2180))
    qv = M(tree, "SUBTRACT", v, 0.5, (-1500, 2120))
    sector = smooth(tree, M(tree, "MULTIPLY", qu, qv, (-1350, 2150)), -0.015, 0.015, (-1200, 2150), "Ring_Sector")
    diag_sum = M(tree, "ADD", u, v, (-1500, 2300))
    diag_diff = M(tree, "SUBTRACT", u, v, (-1500, 2240))
    ring_vec_a = N(tree, "ShaderNodeCombineXYZ", (-1300, 2320))
    L(tree, M3(tree, "MULTIPLY_ADD", diag_sum, 2.2, M(tree, "MULTIPLY", wc, 0.55, (-1500, 2360)), (-1350, 2320)), ring_vec_a.inputs["X"])
    L(tree, M(tree, "MULTIPLY", diag_diff, 58.0, (-1500, 2280)), ring_vec_a.inputs["Y"])
    ring_vec_a.inputs["Z"].default_value = 0.0
    ring_grain_a = noise_fac(tree, ring_vec_a.outputs["Vector"], 1.15, 3.0, 0.52, 0.0, (-1150, 2320), "Ring_Grain_Sum")
    ring_vec_b = N(tree, "ShaderNodeCombineXYZ", (-1300, 2420))
    L(tree, M(tree, "MULTIPLY", diag_diff, 2.2, (-1500, 2450)), ring_vec_b.inputs["X"])
    L(tree, M3(tree, "MULTIPLY_ADD", diag_sum, 58.0, M(tree, "MULTIPLY", wc, 0.55, (-1500, 2480)), (-1350, 2420)), ring_vec_b.inputs["Y"])
    ring_vec_b.inputs["Z"].default_value = 0.0
    ring_grain_b = noise_fac(tree, ring_vec_b.outputs["Vector"], 1.15, 3.0, 0.52, 0.0, (-1150, 2420), "Ring_Grain_Diff")
    ring_grain = M(tree, "ADD", M(tree, "MULTIPLY", ring_grain_b, M(tree, "SUBTRACT", 1.0, sector, (-1000, 2150)), (-850, 2320)), M(tree, "MULTIPLY", ring_grain_a, sector, (-850, 2420)), (-700, 2360), label="Ring_Grain")
    center_mask = smooth(tree, d, M(tree, "SUBTRACT", central, 0.004, (-1500, 2550)), M(tree, "ADD", central, 0.004, (-1350, 2550)), (-1200, 2520), "Center_Mask")
    grain = M(tree, "ADD", M(tree, "MULTIPLY", grain, M(tree, "SUBTRACT", 1.0, center_mask, (-1000, 2520)), (-850, 2480)), M(tree, "MULTIPLY", ring_grain, center_mask, (-700, 2560)), (-500, 2500), label="Grain_Oriented")'''
rep(anchor, extra)
rep('"Central Size": 0.30, "Ring Spacing": 0.145', '"Central Size": 0.50, "Ring Spacing": 0.075')

# ---------------- Fur: finer, softer strands ----------------
rep('add_float(tree, "Strands", 16.0, 4.0, 80.0, "Number of strands across the tile.")',
    'add_float(tree, "Strands", 44.0, 12.0, 120.0, "Number of strands across the tile.")')
rep('add_float(tree, "Strand Width", 0.55, 0.10, 0.95, "Ribbon width within each strand cell.")',
    'add_float(tree, "Strand Width", 0.30, 0.05, 0.60, "Ribbon width within each strand cell.")')
rep('M(tree, "SUBTRACT", srnd, 0.5, (-1100, 280)), 0.26, 0.5', 'M(tree, "SUBTRACT", srnd, 0.5, (-1100, 280)), 0.18, 0.5')
rep('M(tree, "SUBTRACT", srnd2, 0.5, (-1100, 160)), 0.36, inp.outputs["Strand Width"]', 'M(tree, "SUBTRACT", srnd2, 0.5, (-1100, 160)), 0.24, inp.outputs["Strand Width"]')
rep('M(tree, "MULTIPLY", width, 0.28, (-650, 300))', 'M(tree, "MULTIPLY", width, 0.18, (-650, 300))')
rep('M(tree, "MULTIPLY", width, 0.68, (-650, 180))', 'M(tree, "MULTIPLY", width, 0.62, (-650, 180))')
rep('L(tree, M(tree, "MULTIPLY", s, 8.0, (-1100, 680)), fvec.inputs["X"])', 'L(tree, M(tree, "MULTIPLY", s, 36.0, (-1100, 680)), fvec.inputs["X"])')
rep('M(tree, "MULTIPLY", t, 1.4, (-1100, 760))', 'M(tree, "MULTIPLY", t, 2.0, (-1100, 760))')
rep('M(tree, "MULTIPLY", wc, 0.8, (-1100, 840))', 'M(tree, "MULTIPLY", wc, 0.5, (-1100, 840))')
rep('cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.55, 0.12, (100, 980))', 'cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.30, 0.26, (100, 980))')
rep('M(tree, "SUBTRACT", clump_s, 0.5, (100, 860)), 0.25', 'M(tree, "SUBTRACT", clump_s, 0.5, (100, 860)), 0.12')
rep('M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.20', 'M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.12')
rep('M(tree, "MULTIPLY", fiber, 0.10, (250, 1200)), 1.0', 'M(tree, "MULTIPLY", fiber, 0.14, (250, 1200)), 1.0')
rep('M(tree, "MULTIPLY", fiber, 0.12, (900, 840))', 'M(tree, "MULTIPLY", fiber, 0.18, (900, 840))')
rep('M(tree, "MULTIPLY", sheen, 0.24, (1100, 1160))', 'M(tree, "MULTIPLY", sheen, 0.16, (1100, 1160))')
rep('M(tree, "MULTIPLY", strand, 0.28, (700, 520))', 'M(tree, "MULTIPLY", strand, 0.18, (700, 520))')
rep('M(tree, "MULTIPLY", strand, 0.40, (700, 180))', 'M(tree, "MULTIPLY", strand, 0.30, (700, 180))')
rep('"Strands": 16.0, "Strand Width": 0.60', '"Strands": 44.0, "Strand Width": 0.30')

# ---------------- Feather: fine fibres instead of broad sine bands ----------------
rep('add_float(tree, "Barb Scale", 38.0, 2.0, 120.0, "Barb frequency across the feather flow.")',
    'add_float(tree, "Barb Scale", 58.0, 8.0, 160.0, "Barb frequency across the feather flow.")')
rep('add_float(tree, "Patch Scale", 5.0, 1.0, 40.0, "Broad plumage patch frequency.")',
    'add_float(tree, "Patch Scale", 7.0, 1.0, 40.0, "Broad plumage patch frequency.")')
rep('M(tree, "MULTIPLY", barb, 0.30, (-550, 980)), 0.18', 'M(tree, "MULTIPLY", barb, 0.18, (-550, 980)), 0.28')
rep('M(tree, "MULTIPLY", ridge, 0.20, (-350, 860))', 'M(tree, "MULTIPLY", ridge, 0.10, (-350, 860))')
rep('M(tree, "SUBTRACT", patch_s, 0.5, (-350, 1120)), 0.20', 'M(tree, "SUBTRACT", patch_s, 0.5, (-350, 1120)), 0.10')
rep('M(tree, "SUBTRACT", fine, 0.5, (-150, 1240)), 0.06', 'M(tree, "SUBTRACT", fine, 0.5, (-150, 1240)), 0.10')
rep('    fine = noise_fac(tree, VM(tree, "MULTIPLY", uv, (18.0, 18.0, 1.0), (-1500, 1140)), 1.0, 3.0, 0.50, 0.0, (-1300, 1140), "Fine_Plumage")',
'''    fine_vec = N(tree, "ShaderNodeCombineXYZ", (-1500, 1140))
    L(tree, M3(tree, "MULTIPLY_ADD", rx, 34.0, M(tree, "MULTIPLY", wc, 0.7, (-1900, 1140)), (-1700, 1140)), fine_vec.inputs["X"])
    L(tree, M(tree, "MULTIPLY", ry, 2.4, (-1700, 1080)), fine_vec.inputs["Y"])
    fine_vec.inputs["Z"].default_value = 0.0
    fine = noise_fac(tree, fine_vec.outputs["Vector"], 1.0, 3.0, 0.50, 0.0, (-1300, 1140), "Fine_Plumage")''')
rep('M(tree, "MULTIPLY", ridge, 0.16, (550, 1120))', 'M(tree, "MULTIPLY", ridge, 0.12, (550, 1120))')
rep('M(tree, "MULTIPLY", barb, 0.05, (350, 620))', 'M(tree, "MULTIPLY", barb, 0.03, (350, 620))')
rep('M(tree, "MULTIPLY", ridge, 0.045, (550, 500))', 'M(tree, "MULTIPLY", ridge, 0.025, (550, 500))')
s = s.replace('"Barb Scale": 38.0', '"Barb Scale": 58.0')

p.write_text(s, encoding="utf-8")
print("PATCHED", p)
