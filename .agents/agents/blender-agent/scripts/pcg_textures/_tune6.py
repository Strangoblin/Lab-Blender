from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"COUNT {n} expected {count}: {old[:100]!r}")
    s = s.replace(old, new)

# Fur: stronger per-strand and clump variation, less stripe contrast
rep('cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.28, 0.34, (100, 980))', 'cfac = M3(tree, "MULTIPLY_ADD", ribbon, 0.22, 0.38, (100, 980))')
rep('M(tree, "SUBTRACT", clump_s, 0.5, (100, 860)), 0.12', 'M(tree, "SUBTRACT", clump_s, 0.5, (100, 860)), 0.16')
rep('M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.12', 'M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.20')

# Feather: irregular strand tone, width and wobble
rep('add_float(tree, "Distortion", 0.22, 0.0, 1.2, "Barb wobble and irregular spacing.")', 'add_float(tree, "Distortion", 0.30, 0.0, 1.2, "Barb wobble and irregular spacing.")')
rep('M(tree, "SUBTRACT", srnd2, 0.5, (-850, 560)), 0.20, 0.48', 'M(tree, "SUBTRACT", srnd2, 0.5, (-850, 560)), 0.30, 0.48')
rep('''    cfac = M(tree, "ADD", M(tree, "MULTIPLY", barb, 0.22, (-550, 980)), 0.32, (-350, 980))
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", ridge, 0.06, (-350, 860)), (-150, 980), True)''',
'''    cfac = M(tree, "ADD", M(tree, "MULTIPLY", barb, 0.22, (-550, 980)), 0.32, (-350, 980))
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", M(tree, "SUBTRACT", srnd, 0.5, (-550, 900)), 0.18, (-400, 900)), (-250, 980), True)
    cfac = M(tree, "ADD", cfac, M(tree, "MULTIPLY", ridge, 0.06, (-350, 860)), (-150, 980), True)''')
rep('M(tree, "SUBTRACT", fine, 0.5, (-150, 1240)), 0.04', 'M(tree, "SUBTRACT", fine, 0.5, (-150, 1240)), 0.07')
s = s.replace('"Distortion": 0.22,', '"Distortion": 0.30,')

p.write_text(s, encoding="utf-8")
print("PATCHED TUNE6")
