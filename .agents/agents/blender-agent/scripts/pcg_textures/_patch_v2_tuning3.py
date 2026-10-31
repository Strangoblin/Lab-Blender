from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

# Blanks AO: keep bright faces but lower the average.
rep('''    ao_raw = M(tree, "ADD", 0.53, M(tree, "MULTIPLY", face, 0.47, (-600, -100)), (-400, -100))''',
    '''    ao_raw = M(tree, "ADD", 0.50, M(tree, "MULTIPLY", face, 0.50, (-600, -100)), (-400, -100))''')

# Fur AO: sparse root cavities with a mostly open surface.
rep('''    ao_raw = M(tree, "ADD", 0.62, M(tree, "MULTIPLY", strand_c, 0.22, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.08, (1300, -520)), (1480, -400))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", fiber, 0.03, (1480, -560)), (1580, -440))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", root, 0.14, (1580, -600)), (1680, -460))''',
'''    ao_raw = M(tree, "ADD", 0.76, M(tree, "MULTIPLY", strand_c, 0.10, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.04, (1300, -520)), (1480, -400))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", fiber, 0.02, (1480, -560)), (1580, -440))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", root, 0.32, (1580, -600)), (1680, -460))''')

# Feather: contrast curve keeps the mean while opening the shadow/highlight tails.
rep('''    cfac = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.75, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1200, 560))''',
'''    cfac_raw = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.55, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1250, 560))
    cfac = smooth(tree, cfac_raw, 0.18, 0.62, (-1200, 560), "Feather_Contrast")''')

p.write_text(s, encoding="utf-8")
print("third tuning ok")
