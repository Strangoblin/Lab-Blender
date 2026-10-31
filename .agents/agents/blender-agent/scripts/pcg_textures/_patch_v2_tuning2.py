from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

rep('''    bands_xyz = N(tree, "ShaderNodeCombineXYZ", (-1900, 760))
    bands_xyz.inputs["X"].default_value = 1.2
    L(tree, inp.outputs["Band Count"], bands_xyz.inputs["Y"])
    bands_xyz.inputs["Z"].default_value = 1.0
    bands_vec = VM(tree, "MULTIPLY", uv, bands_xyz.outputs["Vector"], (-1700, 760))
    band_n = noise_fac(tree, bands_vec, 1.0, 3.0, 0.55, 0.25, (-1500, 760), "Horizontal_Bands")''',
'''    band_wave = N(tree, "ShaderNodeTexWave", (-1700, 760), "Horizontal_Bands")
    band_wave.wave_type = "BANDS"
    band_wave.bands_direction = "Y"
    band_wave.wave_profile = "SAW"
    L(tree, uv, band_wave.inputs["Vector"])
    L(tree, inp.outputs["Band Count"], band_wave.inputs["Scale"])
    band_wave.inputs["Distortion"].default_value = 0.0
    band_wave.inputs["Detail"].default_value = 2.0
    band_n = band_wave.outputs["Fac"]''')
rep('band_fac = smooth(tree, band_n, 0.2, 0.8, (-1500, 1160), "Band_Contrast")',
    'band_fac = smooth(tree, band_n, 0.12, 0.88, (-1500, 1160), "Band_Contrast")')
rep('''    c_band = mix_color(tree, band_fac, inp.outputs["Color A"], inp.outputs["Color C"], "MIX", (-1200, 1160), "Band_Palette")''',
'''    c_band = mix_color(tree, band_fac, inp.outputs["Color A"], inp.outputs["Color C"], "MIX", (-1200, 1160), "Band_Palette")
    c_band = mix_color(tree, 0.35, c_band, inp.outputs["Color B"], "MIX", (-1100, 1160), "Band_Mid_Tone")''')
rep('''    height = M(tree, "ADD", 0.62, M(tree, "MULTIPLY", face, 0.10, (-1000, 600)), (-800, 600), label="Panel_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", band_n, 0.20, (-1000, 460)), (-600, 560))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fine, 0.015, (-800, 420)), (-400, 520))
    height = M(tree, "MINIMUM", height, 0.98, (-200, 520))

    rough_delta = M3(tree, "MULTIPLY_ADD", stain, 0.16, -0.08, (-600, 100))
    rough_delta = M(tree, "ADD", rough_delta, M3(tree, "MULTIPLY_ADD", fine, 0.03, -0.015, (-600, 20)), (-480, 80))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (-360, 100), True)
    ao_raw = M(tree, "ADD", 0.56, M(tree, "MULTIPLY", face, 0.44, (-600, -100)), (-400, -100))''',
'''    height = M(tree, "ADD", 0.64, M(tree, "MULTIPLY", face, 0.04, (-1000, 600)), (-800, 600), label="Panel_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", band_n, 0.28, (-1000, 460)), (-600, 560))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fine, 0.012, (-800, 420)), (-400, 520))
    height = M(tree, "MINIMUM", height, 0.98, (-200, 520))

    rough_delta = M3(tree, "MULTIPLY_ADD", band_n, 0.16, -0.08, (-600, 100))
    rough_delta = M(tree, "ADD", rough_delta, M3(tree, "MULTIPLY_ADD", stain, 0.04, -0.02, (-600, 20)), (-480, 80))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (-360, 100), True)
    ao_raw = M(tree, "ADD", 0.53, M(tree, "MULTIPLY", face, 0.47, (-600, -100)), (-400, -100))''')
rep('''    height = M(tree, "ADD", 0.40, M(tree, "MULTIPLY", strand_c, 0.16, (940, -80)), (1120, -40), label="Fur_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", clump, 0.07, (940, -240)), (1300, -80))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fiber, 0.06, (1120, -300)), (1420, -120))''',
'''    height = M(tree, "ADD", 0.36, M(tree, "MULTIPLY", strand_c, 0.18, (940, -80)), (1120, -40), label="Fur_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", clump, 0.09, (940, -240)), (1300, -80))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", fiber, 0.07, (1120, -300)), (1420, -120))''')
rep('''    ao_raw = M(tree, "ADD", 0.70, M(tree, "MULTIPLY", strand_c, 0.18, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.06, (1300, -520)), (1480, -400))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", fiber, 0.03, (1480, -560)), (1580, -440))''',
'''    ao_raw = M(tree, "ADD", 0.62, M(tree, "MULTIPLY", strand_c, 0.22, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.08, (1300, -520)), (1480, -400))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", fiber, 0.03, (1480, -560)), (1580, -440))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", root, 0.14, (1580, -600)), (1680, -460))''')
rep('cfac = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.55, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1200, 560))',
    'cfac = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.75, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1200, 560))')
rep('"Strand Width": 0.20,', '"Strand Width": 0.32,')

p.write_text(s, encoding="utf-8")
print("second tuning ok", len(s))
