from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

rep('''    root_dark = smooth(tree, ry, -0.58, -0.42, (1480, -620), "Root_Cavity")
    ao_raw = M(tree, "ADD", 0.69, M(tree, "MULTIPLY", strand_c, 0.14, (1120, -360)), (1300, -360))''',
'''    root_dark = M(tree, "SUBTRACT", 1.0, smooth(tree, ry, -0.52, -0.30, (1480, -620), "Root_Side"), (1560, -620), label="Root_Cavity")
    ao_raw = M(tree, "ADD", 0.78, M(tree, "MULTIPLY", strand_c, 0.14, (1120, -360)), (1300, -360))''')

rep('''    cfac_highlight = M(tree, "MULTIPLY", smooth(tree, cell, 0.68, 0.92, (-1400, 720), "Feather_Highlight"), 0.90, (-1250, 760))''',
'''    cfac_highlight = M(tree, "MULTIPLY", smooth(tree, barb, 0.34, 0.52, (-1400, 720), "Feather_Highlight"), 0.90, (-1250, 760))''')

p.write_text(s, encoding="utf-8")
print("fifth tuning ok")
