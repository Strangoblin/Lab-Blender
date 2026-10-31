def build_wood():
    tree = generator_shell(
        "SDS_Gen_WoodPlanks",
        "WoodSquareFloor flow: concentric mitred parquet rings around a diamond of horizontal planks; "
        "subtle long grain, bevels, height/AO/normal.",
    )
    add_float = v1.add_float
    add_color = v1.add_color
    add_float(tree, "Central Size", 0.30, 0.12, 0.45, "Half size of the central diamond in UV units.")
    add_float(tree, "Ring Spacing", 0.145, 0.05, 0.30, "Spacing of the concentric parquet rings.")
    add_float(tree, "Plank Rows", 6.0, 2.0, 12.0, "Horizontal planks inside the central diamond.")
    add_float(tree, "Gap Width", 0.012, 0.0, 0.04, "Recessed seam width.")
    add_float(tree, "Bevel Width", 0.050, 0.0, 0.12, "Bevel width around every seam.")
    add_float(tree, "Grain Scale", 1.0, 0.1, 4.0, "Long grain frequency multiplier.")
    add_color(tree, "Color A", (0.2235, 0.1139, 0.0619, 1.0), "Mid plank.")
    add_color(tree, "Color B", (0.2679, 0.1436, 0.0830, 1.0), "Light plank.")
    add_color(tree, "Color C", (0.1965, 0.0991, 0.0528, 1.0), "Dark grain and shadow.")
    add_color(tree, "Highlight Color", (0.3670, 0.2140, 0.1360, 1.0), "Sunlit bevel / grain highlight.")
    add_color(tree, "Seam Color", (0.0550, 0.0310, 0.0180, 1.0), "Recessed seam.")

    inp = N(tree, "NodeGroupInput", (-3200, 0))
    uv = apply_uv(tree, inp)
    sep = N(tree, "ShaderNodeSeparateXYZ", (-2800, 320))
    L(tree, uv, sep.inputs["Vector"])
    u = sep.outputs["X"]
    v = sep.outputs["Y"]

    # Diamond distance: constant d is a square rotated 45 degrees.
    du = M(tree, "SUBTRACT", M(tree, "ADD", u, v, (-2600, 520)), 1.0, (-2450, 520))
    dv = M(tree, "SUBTRACT", u, v, (-2600, 400))
    d = M(tree, "MAXIMUM", M(tree, "ABSOLUTE", du, None, (-2450, 520)), M(tree, "ABSOLUTE", dv, None, (-2450, 400)), (-2300, 460), label="Diamond_Distance")

    central = inp.outputs["Central Size"]
    spacing = inp.outputs["Ring Spacing"]
    b1 = M(tree, "ADD", central, spacing, (-2400, 700))
    b2 = M(tree, "ADD", b1, spacing, (-2250, 700))
    b3 = M(tree, "ADD", b2, spacing, (-2100, 700))
    b4 = M(tree, "ADD", b3, spacing, (-1950, 700))

    # Ring index and distance to the nearest ring boundary.
    rid = M(tree, "GREATER_THAN", d, central, (-2100, 820))
    rd = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", d, central, (-2200, 900)), None, (-2050, 900))
    for index, bound in enumerate((b1, b2, b3, b4)):
        gt = M(tree, "GREATER_THAN", d, bound, (-1950, 820 - index * 40))
        rid = M(tree, "ADD", rid, gt, (-1750, 820 - index * 40))
        delta = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", d, bound, (-1900, 980 - index * 40)), None, (-1700, 980 - index * 40))
        rd = M(tree, "MINIMUM", rd, delta, (-1500, 900 - index * 30))

    # Horizontal planks inside the central diamond.
    rows = inp.outputs["Plank Rows"]
    pv = M(tree, "MULTIPLY", v, rows, (-2600, 1060))
    vf = M(tree, "FRACT", pv, None, (-2450, 1060))
    vr = M(tree, "FLOOR", pv, None, (-2450, 940))
    vdist = M(tree, "MINIMUM", vf, M(tree, "SUBTRACT", 1.0, vf, (-2300, 980)), (-2150, 1060))
    vdist = M(tree, "DIVIDE", vdist, rows, (-2000, 1060), label="Plank_Row_Distance")

    row_comb = N(tree, "ShaderNodeCombineXYZ", (-2450, 1240))
    L(tree, vr, row_comb.inputs["X"])
    L(tree, inp.outputs["Seed"], row_comb.inputs["Y"])
    row_rnd = white_noise(tree, row_comb.outputs["Vector"], (-2250, 1240), "Per_Plank_Random")
    ushift = M(tree, "ADD", u, M(tree, "MULTIPLY", row_rnd, 0.72, (-2100, 1380)), (-1950, 1240))
    uh = M(tree, "MULTIPLY", ushift, 2.0, (-1800, 1240))
    uf = M(tree, "FRACT", uh, None, (-1650, 1240))
    ucol = M(tree, "FLOOR", uh, None, (-1650, 1360))
    hdist = M(tree, "MINIMUM", uf, M(tree, "SUBTRACT", 1.0, uf, (-1650, 1120)), (-1500, 1240))
    hdist = M(tree, "DIVIDE", hdist, 2.0, (-1350, 1240), label="Plank_Joint_Distance")

    cedge = M(tree, "MINIMUM", vdist, hdist, (-1200, 1180), label="Central_Seam_Distance")
    cm = M(tree, "SUBTRACT", 1.0, smooth(tree, d, central, M(tree, "ADD", central, 0.008, (-1900, 1120)), (-1750, 1120)), (-1600, 1120), label="Central_Diamond_Mask")
    edge = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", cedge, rd, (-1250, 1080)), cm, rd, (-1050, 1050), "Combined_Seam_Distance")

    face, seam = edge_band(
        tree, edge, inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (-800, 900)
    )
    gap_fac = M(tree, "SUBTRACT", 1.0, face, (-600, 760), label="Gap_Factor")

    ring_rnd = cell_random(tree, rid, vr, inp.outputs["Seed"], (-2300, 1540), "Ring_Random")
    seg_comb = N(tree, "ShaderNodeCombineXYZ", (-2200, 1680))
    L(tree, ucol, seg_comb.inputs["X"])
    L(tree, vr, seg_comb.inputs["Y"])
    L(tree, inp.outputs["Seed"], seg_comb.inputs["Z"])
    seg_rnd = white_noise(tree, seg_comb.outputs["Vector"], (-2000, 1680), "Segment_Random")

    # Long horizontal grain, gently warped, kept subtle like the SDS output.
    warp = noise_fac(tree, uv, 2.4, 3.0, 0.55, 0.35, (-2300, 1860), "Grain_Warp")
    wc = M(tree, "SUBTRACT", warp, 0.5, (-2100, 1860))
    gx = M3(tree, "MULTIPLY_ADD", u, 2.2, M(tree, "MULTIPLY", wc, 0.55, (-1950, 1980)), (-1800, 1900))
    gy = M3(tree, "MULTIPLY_ADD", v, 42.0, M(tree, "MULTIPLY", wc, 1.15, (-1950, 1860)), (-1800, 1780))
    gx = M(tree, "MULTIPLY", gx, inp.outputs["Grain Scale"], (-1650, 1900))
    gy = M(tree, "MULTIPLY", gy, inp.outputs["Grain Scale"], (-1650, 1780))
    gvec = N(tree, "ShaderNodeCombineXYZ", (-1500, 1840))
    L(tree, gx, gvec.inputs["X"])
    L(tree, gy, gvec.inputs["Y"])
    gvec.inputs["Z"].default_value = 0.0
    grain = noise_fac(tree, gvec.outputs["Vector"], 1.15, 3.0, 0.52, 0.0, (-1300, 1840), "Long_Grain")
    pores = noise_fac(tree, VM(tree, "MULTIPLY", uv, (4.0, 92.0, 1.0), (-1500, 2060)), 1.0, 2.0, 0.45, 0.0, (-1300, 2020), "Fine_Pores")

    tone = M3(tree, "MULTIPLY_ADD", ring_rnd, 0.18, 0.86, (-2000, 2120))
    tone = M(tree, "ADD", tone, M(tree, "MULTIPLY", seg_rnd, 0.10, (-1850, 2240)), (-1700, 2120))
    c_ab = mix_color(tree, M(tree, "MULTIPLY", ring_rnd, 0.32, (-1500, 2280)), inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (-1300, 2200), "Ring_Plane")
    c_ab = vscale(tree, c_ab, tone, (-1100, 2200), "Plank_Tone")
    gdark = smooth(tree, grain, 0.38, 0.68, (-1300, 2380), "Grain_Dark")
    glight = smooth(tree, grain, 0.62, 0.90, (-1300, 2500), "Grain_Light")
    c_dark = mix_color(tree, M(tree, "MULTIPLY", gdark, 0.34, (-1100, 2380)), c_ab, inp.outputs["Color C"], "MIX", (-900, 2300), "Dark_Grain")
    c_light = mix_color(tree, M(tree, "MULTIPLY", glight, 0.30, (-1100, 2500)), c_dark, inp.outputs["Highlight Color"], "MIX", (-700, 2380), "Light_Grain")
    c_pore = mix_color(tree, M(tree, "MULTIPLY", smooth(tree, pores, 0.62, 0.94, (-1100, 2620)), 0.08, (-900, 2620)), c_light, inp.outputs["Color C"], "MIX", (-500, 2420), "Pore_Layer")
    rim = smooth(tree, edge, M(tree, "ADD", inp.outputs["Gap Width"], M(tree, "MULTIPLY", inp.outputs["Bevel Width"], 0.45, (-800, 2600)), (-650, 2600)), M(tree, "ADD", inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (-650, 2720)), (-500, 2650), "Bevel_Rim")
    c_bevel = mix_color(tree, M(tree, "MULTIPLY", rim, 0.22, (-300, 2650)), c_pore, inp.outputs["Highlight Color"], "MIX", (-100, 2500), "Bevel_Light")
    base_face = mix_color(tree, gap_fac, c_bevel, inp.outputs["Seam Color"], "MIX", (100, 2400), "Seam_Color_Mix")
    base_face = mix_color(tree, 1.0, base_face, inp.outputs["Tint"], "MULTIPLY", (300, 2400), "Tint")

    height = M(tree, "ADD", 0.48, M(tree, "MULTIPLY", face, 0.27, (100, 1300)), (300, 1300), label="Parquet_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.07, (300, 1180)), (500, 1250))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", ring_rnd, 0.025, (500, 1060)), (700, 1200))
    height = M(tree, "MINIMUM", height, 0.98, (820, 1200))
    rough_delta = M3(tree, "MULTIPLY_ADD", grain, 0.10, -0.05, (500, 900))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (700, 900), True)
    ao_raw = M(tree, "ADD", 0.66, M(tree, "MULTIPLY", face, 0.30, (500, 760)), (700, 760))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", ring_rnd, 0.02, (700, 640)), (860, 740))
    ao = M(tree, "POWER", ao_raw, inp.outputs["AO Strength"], (1000, 740), True)
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.015, (1000, 520))
    finish_group(tree, base_face, height, rough, inp.outputs["Metallic"], normal, ao)


def build_blanks():
    tree = generator_shell(
        "SDS_Gen_Blanks",
        "BlanksInRow flow: ten horizontal blanks -> bevel -> soft mottling and fine horizontal streaks -> "
        "height/AO/normal.",
    )
    add_float = v1.add_float
    add_color = v1.add_color
    add_float(tree, "Panel Rows", 10.0, 1.0, 40.0, "Horizontal blanks in the tile.")
    add_float(tree, "Gap Width", 0.008, 0.0, 0.04, "Recessed seam width.")
    add_float(tree, "Bevel Width", 0.035, 0.0, 0.12, "Bevel width around each blank.")
    add_float(tree, "Cloud Scale", 2.1, 0.2, 20.0, "Soft mottling frequency.")
    add_color(tree, "Color A", (0.6409, 0.3333, 0.2490, 1.0), "Warm blank plane.")
    add_color(tree, "Color B", (0.8493, 0.4736, 0.3693, 1.0), "Light blank plane.")
    add_color(tree, "Color C", (0.9941, 0.7371, 0.6032, 1.0), "Pale highlight plane.")
    add_color(tree, "Stain Color", (0.2153, 0.1031, 0.0748, 1.0), "Stain / seam.")

    inp = N(tree, "NodeGroupInput", (-3000, 0))
    uv = apply_uv(tree, inp)
    sep = N(tree, "ShaderNodeSeparateXYZ", (-2600, 260))
    L(tree, uv, sep.inputs["Vector"])
    u = sep.outputs["X"]
    v = sep.outputs["Y"]

    rows = inp.outputs["Panel Rows"]
    pv = M(tree, "MULTIPLY", v, rows, (-2350, 400))
    vf = M(tree, "FRACT", pv, None, (-2200, 400))
    vr = M(tree, "FLOOR", pv, None, (-2200, 280))
    edge = M(tree, "MINIMUM", vf, M(tree, "SUBTRACT", 1.0, vf, (-2050, 320)), (-1900, 400))
    edge = M(tree, "DIVIDE", edge, rows, (-1750, 400), label="Panel_Seam_Distance")
    face, seam = edge_band(tree, edge, inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (-1500, 400))
    gap_fac = M(tree, "SUBTRACT", 1.0, face, (-1300, 260), label="Gap_Factor")

    row_comb = N(tree, "ShaderNodeCombineXYZ", (-2100, 620))
    L(tree, vr, row_comb.inputs["X"])
    L(tree, inp.outputs["Seed"], row_comb.inputs["Y"])
    row_rnd = white_noise(tree, row_comb.outputs["Vector"], (-1900, 620), "Per_Blank_Random")

    warp = noise_fac(tree, uv, 2.6, 4.0, 0.55, 0.30, (-2300, 820), "Surface_Warp")
    wc = M(tree, "SUBTRACT", warp, 0.5, (-2100, 820))
    fx = M3(tree, "MULTIPLY_ADD", u, 7.0, M(tree, "MULTIPLY", wc, 0.7, (-1950, 940)), (-1800, 860))
    fy = M3(tree, "MULTIPLY_ADD", v, 72.0, M(tree, "MULTIPLY", wc, 1.4, (-1950, 820)), (-1800, 740))
    fvec = N(tree, "ShaderNodeCombineXYZ", (-1650, 800))
    L(tree, fx, fvec.inputs["X"])
    L(tree, fy, fvec.inputs["Y"])
    fvec.inputs["Z"].default_value = 0.0
    fine = noise_fac(tree, fvec.outputs["Vector"], 1.0, 3.0, 0.52, 0.0, (-1450, 800), "Horizontal_Streaks")
    cloud = noise_fac(tree, uv, inp.outputs["Cloud Scale"], 5.0, 0.60, 0.30, (-1450, 1000), "Soft_Mottle")
    cloud2 = noise_fac(tree, VM(tree, "MULTIPLY", uv, (3.4, 2.1, 1.0), (-1650, 1160)), 1.2, 4.0, 0.50, 0.20, (-1450, 1160), "Broad_Tone")
    band = noise_fac(tree, VM(tree, "MULTIPLY", uv, (1.0, 7.0, 1.0), (-1650, 1320)), 1.0, 2.0, 0.50, 0.0, (-1450, 1320), "Soft_Horizontal_Band")

    cloud_sel = smooth(tree, cloud, 0.30, 0.72, (-1200, 1000), "Mottle_Select")
    fine_sel = smooth(tree, fine, 0.56, 0.90, (-1200, 800), "Streak_Select")
    broad_sel = smooth(tree, cloud2, 0.28, 0.74, (-1200, 1160), "Broad_Select")
    band_sel = smooth(tree, band, 0.30, 0.70, (-1200, 1320), "Band_Select")

    c_ab = mix_color(tree, broad_sel, inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (-1000, 1180), "Broad_Plane")
    c_ab = mix_color(tree, M(tree, "MULTIPLY", cloud_sel, 0.55, (-1000, 1040)), c_ab, inp.outputs["Color C"], "MIX", (-800, 1180), "Mottle_Plane")
    c_ab = mix_color(tree, M(tree, "MULTIPLY", band_sel, 0.08, (-900, 1320)), c_ab, inp.outputs["Color B"], "MIX", (-650, 1180), "Band_Tone")
    c_light = mix_color(tree, M(tree, "MULTIPLY", fine_sel, 0.10, (-900, 900)), c_ab, inp.outputs["Color C"], "MIX", (-500, 1180), "Fine_Highlights")
    c_dark = mix_color(tree, M(tree, "MULTIPLY", smooth(tree, fine, 0.08, 0.38, (-900, 780)), 0.055, (-700, 780)), c_light, inp.outputs["Stain Color"], "MIX", (-300, 1180), "Fine_Shadows")
    tone = M3(tree, "MULTIPLY_ADD", row_rnd, 0.14, 0.92, (-700, 1400))
    c_dark = vscale(tree, c_dark, tone, (-100, 1180), "Blank_Row_Tone")
    c_gap = mix_color(tree, gap_fac, c_dark, inp.outputs["Stain Color"], "MIX", (100, 1180), "Seam_Color")
    rim = smooth(tree, edge, M(tree, "ADD", inp.outputs["Gap Width"], M(tree, "MULTIPLY", inp.outputs["Bevel Width"], 0.35, (-100, 1500)), (-100, 1540)), M(tree, "ADD", inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (-100, 1600)), (-100, 1480), "Bevel_Rim")
    base_face = mix_color(tree, M(tree, "MULTIPLY", rim, 0.15, (250, 1500)), c_gap, inp.outputs["Color C"], "MIX", (250, 1280), "Blank_Bevel_Highlight")
    base_face = mix_color(tree, 1.0, base_face, inp.outputs["Tint"], "MULTIPLY", (450, 1280), "Tint")

    height = M(tree, "ADD", 0.70, M(tree, "MULTIPLY", face, 0.21, (250, 700)), (450, 700), label="Blank_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", M(tree, "SUBTRACT", cloud, 0.5, (250, 580)), 0.055, (450, 580)), (650, 660))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", M(tree, "SUBTRACT", fine, 0.5, (450, 460)), 0.025, (650, 460)), (850, 620))
    height = M(tree, "MINIMUM", height, 0.98, (1000, 620))
    rough_delta = M3(tree, "MULTIPLY_ADD", cloud, 0.06, -0.03, (650, 260))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (850, 260), True)
    ao_raw = M(tree, "ADD", 0.74, M(tree, "MULTIPLY", face, 0.20, (650, 100)), (850, 100))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", smooth(tree, fine, 0.05, 0.25, (650, 20)), 0.035, (800, 20)), (1000, 60))
    ao = M(tree, "POWER", ao_raw, inp.outputs["AO Strength"], (1100, 60), True)
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.010, (1100, -160))
    finish_group(tree, base_face, height, rough, inp.outputs["Metallic"], normal, ao)


def build_fur():
    tree = generator_shell(
        "SDS_Gen_Fur",
        "Fur flow: continuous 45-degree strands -> varying ribbon width -> soft clump and fibre shading -> "
        "root/tip colour -> height/AO/normal.",
    )
    add_float = v1.add_float
    add_color = v1.add_color
    add_float(tree, "Strands", 26.0, 4.0, 80.0, "Number of strands across the tile.")
    add_float(tree, "Strand Width", 0.55, 0.10, 0.95, "Ribbon width within each strand cell.")
    add_float(tree, "Clump Scale", 5.0, 1.0, 40.0, "Clump noise frequency.")
    add_float(tree, "Distortion", 0.30, 0.0, 1.5, "Flow warp strength.")
    add_color(tree, "Root Color", (0.5343, 0.1683, 0.0968, 1.0), "Root / shadow tint.")
    add_color(tree, "Tip Color", (0.8868, 0.3577, 0.2076, 1.0), "Lit tip tint.")
    add_color(tree, "Clump Color", (0.6008, 0.2052, 0.1194, 1.0), "Clump tint.")

    inp = N(tree, "NodeGroupInput", (-3400, 0))
    uv = apply_uv(tree, inp)
    sep = N(tree, "ShaderNodeSeparateXYZ", (-3000, 260))
    L(tree, uv, sep.inputs["Vector"])
    u = sep.outputs["X"]
    v = sep.outputs["Y"]

    ca = math.cos(math.radians(45.0))
    sa = math.sin(math.radians(45.0))
    rx = M(tree, "SUBTRACT", M(tree, "MULTIPLY", u, ca, (-2700, 360)), M(tree, "MULTIPLY", v, sa, (-2700, 240)), (-2500, 320), label="Flow_Across")
    ry = M(tree, "ADD", M(tree, "MULTIPLY", u, sa, (-2700, 480)), M(tree, "MULTIPLY", v, ca, (-2700, 600)), (-2500, 520), label="Flow_Along")
    warp = noise_fac(tree, uv, 3.8, 5.0, 0.58, 0.35, (-2900, 760), "Flow_Warp")
    warp2 = noise_fac(tree, uv, 10.0, 3.0, 0.52, 0.15, (-2900, 900), "Flow_Warp_Fine")
    wc = M(tree, "SUBTRACT", warp, 0.5, (-2700, 760))
    wc2 = M(tree, "SUBTRACT", warp2, 0.5, (-2700, 900))
    rx = M(tree, "ADD", rx, M(tree, "MULTIPLY", wc, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.42, (-2500, 760)), (-2300, 760)), (-2100, 320))
    ry = M(tree, "ADD", ry, M(tree, "MULTIPLY", wc2, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.28, (-2500, 900)), (-2300, 900)), (-2100, 520))

    s = M(tree, "MULTIPLY", rx, inp.outputs["Strands"], (-1900, 400), label="Strand_Coordinate")
    t = M(tree, "MULTIPLY", ry, 3.0, (-1900, 560))
    sc = M(tree, "FRACT", s, None, (-1700, 400))
    sid = M(tree, "FLOOR", s, None, (-1700, 280))
    sid_comb = N(tree, "ShaderNodeCombineXYZ", (-1500, 280))
    L(tree, sid, sid_comb.inputs["X"])
    L(tree, inp.outputs["Seed"], sid_comb.inputs["Y"])
    srnd = white_noise(tree, sid_comb.outputs["Vector"], (-1300, 280), "Strand_Random")
    srnd2 = white_noise(tree, sid_comb.outputs["Vector"], (-1300, 160), "Strand_Random_B", w=11.3)
    center = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", srnd, 0.5, (-1100, 280)), 0.18, 0.5, (-900, 280))
    width = M3(tree, "MULTIPLY_ADD", M(tree, "SUBTRACT", srnd2, 0.5, (-1100, 160)), 0.28, inp.outputs["Strand Width"], (-900, 160))
    dist = M(tree, "ABSOLUTE", M(tree, "SUBTRACT", sc, center, (-800, 420)), None, (-650, 420))
    ribbon = M(tree, "SUBTRACT", 1.0, smooth(tree, dist, M(tree, "MULTIPLY", width, 0.28, (-650, 300)), M(tree, "MULTIPLY", width, 0.68, (-650, 180)), (-500, 420), "Ribbon_Soft"), (-300, 420), label="Strand_Ribbon")

    fvec = N(tree, "ShaderNodeCombineXYZ", (-900, 620))
    L(tree, M(tree, "MULTIPLY", s, 8.0, (-1100, 680)), fvec.inputs["X"])
    L(tree, M(tree, "ADD", M(tree, "MULTIPLY", t, 1.4, (-1100, 760)), M(tree, "MULTIPLY", wc, 0.8, (-1100, 840)), (-950, 760)), fvec.inputs["Y"])
    fvec.inputs["Z"].default_value = 0.0
    fiber = noise_fac(tree, fvec.outputs["Vector"], 1.0, 3.0, 0.50, 0.0, (-450, 620), "Strand_Fibres")
    clump = noise_fac(tree, uv, inp.outputs["Clump Scale"], 5.0, 0.60, 0.35, (-500, 860), "Clump_Noise")
    clump_s = smooth(tree, clump, 0.30, 0.78, (-300, 860), "Clump_Shape")

    strand = M(tree, "MULTIPLY", ribbon, M3(tree, "MULTIPLY_ADD", clump_s, 0.22, 0.82, (-300, 700)), (100, 500), label="Strand_Shape")
    cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.50, 0.16, (100, 980))
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", M(tree, "SUBTRACT", clump_s, 0.5, (100, 860)), 0.20, (250, 860)), (420, 980), True)
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.12, (250, 1100)), (420, 1080), True)
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", M(tree, "MULTIPLY", fiber, 0.10, (250, 1200)), 1.0, (400, 1200)), (560, 1080), True)
    c_root = mix_color(tree, cfac, inp.outputs["Root Color"], inp.outputs["Tip Color"], "MIX", (700, 1000), "Root_Tip")
    c_clump = mix_color(tree, M(tree, "MULTIPLY", clump_s, 0.18, (700, 840)), c_root, inp.outputs["Clump Color"], "MIX", (900, 1000), "Clump_Tint")
    c_fiber = mix_color(tree, M(tree, "MULTIPLY", fiber, 0.06, (900, 840)), c_clump, inp.outputs["Tip Color"], "MIX", (1100, 1000), "Fibre_Tint")
    base = mix_color(tree, 1.0, c_fiber, inp.outputs["Tint"], "MULTIPLY", (1300, 1000), "Tint")

    height = M(tree, "ADD", 0.36, M(tree, "MULTIPLY", strand, 0.18, (700, 520)), (900, 520), label="Fur_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", clump_s, 0.04, (900, 400)), (1100, 480))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fiber, 0.03, (1100, 360)), (1300, 440))
    ao_raw = M(tree, "ADD", 0.54, M(tree, "MULTIPLY", strand, 0.30, (700, 180)), (900, 180))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump_s, 0.04, (900, 60)), (1100, 140))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", fiber, 0.03, (1100, 20)), (1300, 100))
    ao = M(tree, "POWER", ao_raw, inp.outputs["AO Strength"], (1500, 100), True)
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.018, (1500, -140))
    finish_group(tree, base, height, inp.outputs["Roughness"], inp.outputs["Metallic"], normal, ao)


def build_feather():
    tree = generator_shell(
        "SDS_Gen_Feather",
        "Bird plumage flow: soft 45-degree barbs with irregular phase, thin sheen ridges and broad feather patches; "
        "one generator drives the blue/orange/white palettes.",
    )
    add_float = v1.add_float
    add_color = v1.add_color
    add_float(tree, "Barb Scale", 13.0, 2.0, 60.0, "Barb frequency across the feather flow.")
    add_float(tree, "Patch Scale", 5.0, 1.0, 40.0, "Broad plumage patch frequency.")
    add_float(tree, "Distortion", 0.40, 0.0, 2.0, "Barb wobble and irregular spacing.")
    add_color(tree, "Color A", (0.0709, 0.1069, 0.4723, 1.0), "Deep feather colour.")
    add_color(tree, "Color B", (0.2851, 0.3660, 0.9873, 1.0), "Lit feather colour.")
    add_color(tree, "Color C", (0.0991, 0.1417, 0.5500, 1.0), "Rachis / shadow.")

    inp = N(tree, "NodeGroupInput", (-3000, 0))
    uv = apply_uv(tree, inp)
    sep = N(tree, "ShaderNodeSeparateXYZ", (-2600, 240))
    L(tree, uv, sep.inputs["Vector"])
    u = sep.outputs["X"]
    v = sep.outputs["Y"]
    ca = math.cos(math.radians(45.0))
    sa = math.sin(math.radians(45.0))
    rx = M(tree, "SUBTRACT", M(tree, "MULTIPLY", u, ca, (-2300, 340)), M(tree, "MULTIPLY", v, sa, (-2300, 220)), (-2100, 300), label="Barb_Across")
    ry = M(tree, "ADD", M(tree, "MULTIPLY", u, sa, (-2300, 460)), M(tree, "MULTIPLY", v, ca, (-2300, 580)), (-2100, 500), label="Barb_Along")
    warp = noise_fac(tree, uv, 3.2, 4.0, 0.58, 0.40, (-2500, 760), "Barb_Phase_Warp")
    warp2 = noise_fac(tree, uv, 9.0, 3.0, 0.50, 0.15, (-2500, 900), "Barb_Width_Warp")
    wc = M(tree, "SUBTRACT", warp, 0.5, (-2300, 760))
    wc2 = M(tree, "SUBTRACT", warp2, 0.5, (-2300, 900))
    rx = M(tree, "ADD", rx, M(tree, "MULTIPLY", wc, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.30, (-2100, 760)), (-1900, 760)), (-1700, 300))
    ry = M(tree, "ADD", ry, M(tree, "MULTIPLY", wc2, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.20, (-2100, 900)), (-1900, 900)), (-1700, 500))

    s = M(tree, "MULTIPLY", rx, inp.outputs["Barb Scale"], (-1500, 340), label="Barb_Coordinate")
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
    ridge = M(tree, "SUBTRACT", 1.0, smooth(tree, ridge_d, 0.02, 0.18, (-800, 700), "Sheen_Ridge"), (-600, 700), label="Barb_Sheen")

    patch = noise_fac(tree, uv, inp.outputs["Patch Scale"], 4.0, 0.55, 0.30, (-1500, 980), "Plumage_Patch")
    patch_s = smooth(tree, patch, 0.28, 0.72, (-1300, 980), "Patch_Select")
    fine = noise_fac(tree, VM(tree, "MULTIPLY", uv, (18.0, 18.0, 1.0), (-1500, 1140)), 1.0, 3.0, 0.50, 0.0, (-1300, 1140), "Fine_Plumage")

    cfac = M(tree, "ADD", M(tree, "MULTIPLY", barb, 0.50, (-550, 980)), 0.10, (-350, 980))
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", ridge, 0.12, (-350, 860)), (-150, 980), True)
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", M(tree, "SUBTRACT", patch_s, 0.5, (-350, 1120)), 0.20, (-200, 1120)), (0, 980), True)
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", M(tree, "SUBTRACT", fine, 0.5, (-150, 1240)), 0.06, (0, 1240)), (150, 980), True)
    c_ab = mix_color(tree, cfac, inp.outputs["Color A"], inp.outputs["Color B"], "MIX", (350, 980), "Feather_Palette")
    c_sh = mix_color(tree, M(tree, "MULTIPLY", M(tree, "SUBTRACT", 1.0, cfac, (350, 840)), 0.16, (500, 840)), c_ab, inp.outputs["Color C"], "MIX", (550, 980), "Feather_Shadow")
    c_sheen = mix_color(tree, M(tree, "MULTIPLY", ridge, 0.10, (550, 1120)), c_sh, inp.outputs["Color B"], "MIX", (750, 980), "Sheen_Colour")
    base = mix_color(tree, 1.0, c_sheen, inp.outputs["Tint"], "MULTIPLY", (950, 980), "Tint")

    height = M(tree, "ADD", 0.47, M(tree, "MULTIPLY", barb, 0.05, (350, 620)), (550, 620), label="Feather_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", ridge, 0.045, (550, 500)), (750, 580))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", patch_s, 0.02, (750, 380)), (950, 540))
    ao_raw = M(tree, "ADD", 0.92, M(tree, "MULTIPLY", patch_s, 0.05, (550, 260)), (750, 260))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", M(tree, "SUBTRACT", 1.0, barb, (550, 140)), 0.035, (700, 140)), (950, 220))
    ao = M(tree, "POWER", ao_raw, inp.outputs["AO Strength"], (1100, 220), True)
    normal = bump_from_height(tree, height, inp.outputs["Normal Strength"], 0.010, (1100, 0))
    finish_group(tree, base, height, inp.outputs["Roughness"], inp.outputs["Metallic"], normal, ao)
