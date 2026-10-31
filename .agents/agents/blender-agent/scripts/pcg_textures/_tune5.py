from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"COUNT {n} expected {count}: {old[:100]!r}")
    s = s.replace(old, new)

rep('add_float(tree, "Distortion", 0.50, 0.0, 1.5, "Flow warp strength.")', 'add_float(tree, "Distortion", 0.28, 0.0, 1.0, "Flow warp strength.")')
rep('warp = noise_fac(tree, uv, 3.8, 5.0, 0.58, 0.35, (-2900, 760), "Flow_Warp")', 'warp = noise_fac(tree, uv, 2.6, 4.0, 0.58, 0.25, (-2900, 760), "Flow_Warp")')
rep('warp2 = noise_fac(tree, uv, 10.0, 3.0, 0.52, 0.15, (-2900, 900), "Flow_Warp_Fine")', 'warp2 = noise_fac(tree, uv, 7.0, 3.0, 0.52, 0.10, (-2900, 900), "Flow_Warp_Fine")')
rep('M(tree, "MULTIPLY", width, 0.10, (-650, 300))', 'M(tree, "MULTIPLY", width, 0.00, (-650, 300))')
rep('M(tree, "MULTIPLY", width, 0.75, (-650, 180))', 'M(tree, "MULTIPLY", width, 1.00, (-650, 180))')
rep('cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.48, 0.24, (100, 980))', 'cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.28, 0.34, (100, 980))')
rep('M(tree, "MULTIPLY", sheen, 0.22, (1100, 1160))', 'M(tree, "MULTIPLY", sheen, 0.12, (1100, 1160))')
rep('"Clump Scale": 5.0, "Distortion": 0.50', '"Clump Scale": 5.0, "Distortion": 0.28')

rep('add_float(tree, "Distortion", 0.40, 0.0, 2.0, "Barb wobble and irregular spacing.")', 'add_float(tree, "Distortion", 0.22, 0.0, 1.2, "Barb wobble and irregular spacing.")')
rep('warp = noise_fac(tree, uv, 3.2, 4.0, 0.58, 0.40, (-2500, 760), "Barb_Phase_Warp")', 'warp = noise_fac(tree, uv, 2.4, 4.0, 0.58, 0.25, (-2500, 760), "Barb_Phase_Warp")')
rep('warp2 = noise_fac(tree, uv, 9.0, 3.0, 0.50, 0.15, (-2500, 900), "Barb_Width_Warp")', 'warp2 = noise_fac(tree, uv, 6.0, 3.0, 0.50, 0.10, (-2500, 900), "Barb_Width_Warp")')
rep('M(tree, "MULTIPLY", width, 0.22, (-400, 600))', 'M(tree, "MULTIPLY", width, 0.00, (-400, 600))')
rep('M(tree, "MULTIPLY", width, 0.78, (-400, 520))', 'M(tree, "MULTIPLY", width, 1.00, (-400, 520))')
rep('M(tree, "MULTIPLY", barb, 0.34, (-550, 980)), 0.22', 'M(tree, "MULTIPLY", barb, 0.22, (-550, 980)), 0.32')
rep('M(tree, "MULTIPLY", ridge, 0.12, (-350, 860))', 'M(tree, "MULTIPLY", ridge, 0.06, (-350, 860))')
rep('M(tree, "SUBTRACT", patch_s, 0.5, (-350, 1120)), 0.16', 'M(tree, "SUBTRACT", patch_s, 0.5, (-350, 1120)), 0.18')
rep('M(tree, "MULTIPLY", ridge, 0.10, (550, 1120))', 'M(tree, "MULTIPLY", ridge, 0.08, (550, 1120))')
rep('add_float(tree, "Barb Scale", 44.0, 8.0, 160.0', 'add_float(tree, "Barb Scale", 38.0, 8.0, 160.0')
s = s.replace('"Barb Scale": 44.0', '"Barb Scale": 38.0')
s = s.replace('"Distortion": 0.40,', '"Distortion": 0.22,')

p.write_text(s, encoding="utf-8")
print("PATCHED TUNE5")
