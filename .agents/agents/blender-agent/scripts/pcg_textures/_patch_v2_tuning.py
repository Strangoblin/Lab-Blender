from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

# --- Brick tuning -------------------------------------------------------
rep('add_color(tree, "Color D", (0.3290, 0.2843, 0.2420, 1.0), "Lighter brick.")',
    'add_color(tree, "Color D", (0.3730, 0.3247, 0.2762, 1.0), "Lighter brick highlight.")')
rep('''    var = M(tree, "MULTIPLY", coarse, inp.outputs["Variation"], (-1300, 900))
    c_abc = mix_color(tree, var, c_ab, inp.outputs["Color C"], "MIX", (-1000, 780), "Grunge_Layer")
    mottle = M(tree, "MULTIPLY", mid, 0.35, (-1300, 1020))
    c_abcd = mix_color(tree, mottle, c_abc, inp.outputs["Color D"], "MIX", (-800, 780), "Mottle_Layer")
    bright = M3(tree, "MULTIPLY_ADD", r2, 0.16, 0.92, (-1200, 1060))''',
'''    var = M(tree, "MULTIPLY", coarse, M(tree, "MULTIPLY", inp.outputs["Variation"], 1.45, (-1400, 920)), (-1300, 900))
    c_abc = mix_color(tree, var, c_ab, inp.outputs["Color C"], "MIX", (-1000, 780), "Grunge_Layer")
    mottle = M(tree, "MULTIPLY", mid, 0.52, (-1300, 1020))
    c_abcd = mix_color(tree, mottle, c_abc, inp.outputs["Color D"], "MIX", (-800, 780), "Mottle_Layer")
    bright = M3(tree, "MULTIPLY_ADD", r2, 0.20, 0.90, (-1200, 1060))''')
rep('''    h_surface = M(tree, "ADD", 0.31, M(tree, "MULTIPLY", face, 0.18, (0, 300)), (200, 300), label="Brick_Height")
    h_surface = M(tree, "ADD", h_surface, M(tree, "MULTIPLY", coarse, 0.035, (200, 180)), (380, 260))
    h_surface = M(tree, "ADD", h_surface, M(tree, "MULTIPLY", fine, 0.015, (200, 60)), (560, 220))

    rough = M(tree, "ADD", inp.outputs["Roughness"], M(tree, "MULTIPLY", mid, 0.06, (200, -100)), (380, -100), True)
    ao_raw = M(tree, "ADD", 0.80, M(tree, "MULTIPLY", face, 0.17, (200, -260)), (380, -260))''',
'''    h_surface = M(tree, "ADD", 0.28, M(tree, "MULTIPLY", face, 0.17, (0, 300)), (200, 300), label="Brick_Height")
    h_surface = M(tree, "ADD", h_surface, M(tree, "MULTIPLY", coarse, 0.065, (200, 180)), (380, 260))
    h_surface = M(tree, "ADD", h_surface, M(tree, "MULTIPLY", fine, 0.020, (200, 60)), (560, 220))

    rough_delta = M3(tree, "MULTIPLY_ADD", mid, 0.12, -0.06, (200, -100))
    rough_delta = M(tree, "ADD", rough_delta, M3(tree, "MULTIPLY_ADD", coarse, 0.05, -0.025, (200, -180)), (380, -120))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (520, -100), True)
    ao_raw = M(tree, "ADD", 0.82, M(tree, "MULTIPLY", face, 0.18, (200, -260)), (380, -260))''')

# --- Wood tuning --------------------------------------------------------
rep('add_color(tree, "Color B", (0.2679, 0.1436, 0.0830, 1.0), "Light plank.")',
    'add_color(tree, "Color B", (0.2680, 0.1436, 0.0830, 1.0), "Light plank.")')
rep('add_color(tree, "Seam Color", (0.0300, 0.0180, 0.0100, 1.0), "Plank gap.")',
    'add_color(tree, "Highlight Color", (0.3670, 0.2140, 0.1360, 1.0), "Rare sunlit plank highlight.")\n    add_color(tree, "Seam Color", (0.0300, 0.0180, 0.0100, 1.0), "Plank gap.")')
rep('r1 = cell_random(tree, g["col"], g["row"], inp.outputs["Seed"], (-1900, 620), "Per_Plank_Random")',
    'r1 = cell_random(tree, g["col"], g["row"], inp.outputs["Seed"], (-1900, 620), "Per_Plank_Random")\n    r2 = cell_random(tree, g["col"], g["row"], inp.outputs["Seed"], (-1900, 520), "Per_Plank_Random_B", offset=7.1)')
rep('''    c_ab = mix_color(tree, r1, inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (-900, 1060), "Plank_Plane_Mix")''',
'''    c_ab = mix_color(tree, r1, inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (-900, 1060), "Plank_Plane_Mix")
    highlight = M(tree, "MULTIPLY", smooth(tree, r2, 0.80, 0.98, (-1000, 1320), "Highlight_Select"), inp.outputs["Variation"], (-850, 1320))
    c_ab = mix_color(tree, highlight, c_ab, inp.outputs["Highlight Color"], "MIX", (-780, 1060), "Highlight_Layer")''')
rep('''    height = M(tree, "ADD", 0.40, M(tree, "MULTIPLY", face, 0.40, (100, 600)), (300, 600), label="Plank_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.06, (300, 320)), (480, 520))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", pore, 0.015, (300, 180)), (660, 480))
    height = M(tree, "MINIMUM", height, 0.98, (840, 480))

    rough = M(tree, "ADD", inp.outputs["Roughness"], M(tree, "MULTIPLY", grain, 0.07, (480, 0)), (660, 0), True)
    ao_raw = M(tree, "ADD", 0.35, M(tree, "MULTIPLY", face, 0.63, (480, -180)), (660, -180))''',
'''    height = M(tree, "ADD", 0.40, M(tree, "MULTIPLY", face, 0.33, (100, 600)), (300, 600), label="Plank_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.14, (300, 320)), (480, 520))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", pore, 0.015, (300, 180)), (660, 480))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", r1, 0.05, (660, 340)), (780, 460))
    height = M(tree, "MINIMUM", height, 0.98, (840, 480))

    rough_delta = M3(tree, "MULTIPLY_ADD", grain, 0.18, -0.09, (480, 0))
    rough_delta = M(tree, "ADD", rough_delta, M3(tree, "MULTIPLY_ADD", pore, 0.04, -0.02, (480, -90)), (620, 0))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (720, 0), True)
    ao_raw = M(tree, "ADD", 0.37, M(tree, "MULTIPLY", face, 0.62, (480, -180)), (660, -180))''')

# --- Blanks tuning ------------------------------------------------------
rep('''    stain_fac = M(tree, "MULTIPLY", stain, M(tree, "MULTIPLY", inp.outputs["Variation"], 1.15, (-1300, 1400)), (-1100, 1400))''',
'''    stain_mask = smooth(tree, stain, 0.56, 0.92, (-1350, 1430), "Stain_Select")
    stain_fac = M(tree, "MULTIPLY", stain_mask, M(tree, "MULTIPLY", inp.outputs["Variation"], 0.42, (-1250, 1400)), (-1100, 1400))''')
rep('''    height = M(tree, "ADD", 0.66, M(tree, "MULTIPLY", face, 0.14, (-1000, 600)), (-800, 600), label="Panel_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", band_n, 0.07, (-1000, 460)), (-600, 560))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fine, 0.012, (-800, 420)), (-400, 520))
    height = M(tree, "MINIMUM", height, 0.98, (-200, 520))

    rough = M(tree, "ADD", inp.outputs["Roughness"], M(tree, "MULTIPLY", stain, 0.07, (-600, 100)), (-400, 100), True)
    ao_raw = M(tree, "ADD", 0.55, M(tree, "MULTIPLY", face, 0.40, (-600, -100)), (-400, -100))''',
'''    height = M(tree, "ADD", 0.62, M(tree, "MULTIPLY", face, 0.10, (-1000, 600)), (-800, 600), label="Panel_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", band_n, 0.20, (-1000, 460)), (-600, 560))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fine, 0.015, (-800, 420)), (-400, 520))
    height = M(tree, "MINIMUM", height, 0.98, (-200, 520))

    rough_delta = M3(tree, "MULTIPLY_ADD", stain, 0.16, -0.08, (-600, 100))
    rough_delta = M(tree, "ADD", rough_delta, M3(tree, "MULTIPLY_ADD", fine, 0.03, -0.015, (-600, 20)), (-480, 80))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (-360, 100), True)
    ao_raw = M(tree, "ADD", 0.56, M(tree, "MULTIPLY", face, 0.44, (-600, -100)), (-400, -100))''')

# --- Fur tuning ---------------------------------------------------------
rep('''    clump_n = noise_fac(tree, uv, inp.outputs["Clump Scale"], 5.0, 0.62, 0.5, (0, -300), "Clump_Noise")''',
'''    fiber = noise_fac(tree, uv, 70.0, 4.0, 0.50, 0.0, (-200, -420), "Fiber_Detail")
    clump_n = noise_fac(tree, uv, inp.outputs["Clump Scale"], 5.0, 0.62, 0.5, (0, -300), "Clump_Noise")''')
rep('''    height = M(tree, "ADD", 0.25, M(tree, "MULTIPLY", strand_c, 0.30, (940, -80)), (1120, -40), label="Fur_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", clump, 0.08, (940, -240)), (1300, -80))

    tintfac = M3(tree, "MULTIPLY_ADD", strand_c, 0.55, 0.25, (940, 420))''',
'''    height = M(tree, "ADD", 0.40, M(tree, "MULTIPLY", strand_c, 0.16, (940, -80)), (1120, -40), label="Fur_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", clump, 0.07, (940, -240)), (1300, -80))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fiber, 0.06, (1120, -300)), (1420, -120))

    tintfac = M3(tree, "MULTIPLY_ADD", strand_c, 0.55, 0.30, (940, 420))''')
rep('''    ao_raw = M(tree, "ADD", 0.42, M(tree, "MULTIPLY", strand_c, 0.40, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.10, (1300, -520)), (1480, -400))''',
'''    ao_raw = M(tree, "ADD", 0.70, M(tree, "MULTIPLY", strand_c, 0.18, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.06, (1300, -520)), (1480, -400))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", fiber, 0.03, (1480, -560)), (1580, -440))''')

p.write_text(s, encoding="utf-8")
print("tuning patch ok", len(s))
