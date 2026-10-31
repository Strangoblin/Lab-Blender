from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

rep('''    ao_raw = M(tree, "ADD", 0.50, M(tree, "MULTIPLY", face, 0.50, (-600, -100)), (-400, -100))''',
    '''    ao_raw = M(tree, "ADD", 0.48, M(tree, "MULTIPLY", face, 0.48, (-600, -100)), (-400, -100))''')

rep('''    ao_raw = M(tree, "ADD", 0.76, M(tree, "MULTIPLY", strand_c, 0.10, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.04, (1300, -520)), (1480, -400))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", fiber, 0.02, (1480, -560)), (1580, -440))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", root, 0.32, (1580, -600)), (1680, -460))''',
'''    root_dark = smooth(tree, ry, -0.58, -0.42, (1480, -620), "Root_Cavity")
    ao_raw = M(tree, "ADD", 0.69, M(tree, "MULTIPLY", strand_c, 0.14, (1120, -360)), (1300, -360))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", clump, 0.05, (1300, -520)), (1480, -400))
    ao_raw = M(tree, "ADD", ao_raw, M(tree, "MULTIPLY", fiber, 0.02, (1480, -560)), (1580, -440))
    ao_raw = M(tree, "SUBTRACT", ao_raw, M(tree, "MULTIPLY", root_dark, 0.35, (1680, -600)), (1780, -460))''')

rep('''    cfac_raw = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.55, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1250, 560))
    cfac = smooth(tree, cfac_raw, 0.18, 0.62, (-1200, 560), "Feather_Contrast")''',
'''    cfac_raw = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.55, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1250, 560))
    cfac_highlight = M(tree, "MULTIPLY", smooth(tree, cell, 0.68, 0.92, (-1400, 720), "Feather_Highlight"), 0.90, (-1250, 760))
    cfac = M(tree, "MAXIMUM", cfac_raw, cfac_highlight, (-1150, 620), label="Feather_Color_Factor")''')

p.write_text(s, encoding="utf-8")
print("fourth tuning ok")
