from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

rep('''    ao_raw = M(tree, "ADD", 0.78, M(tree, "MULTIPLY", strand_c, 0.14, (1120, -360)), (1300, -360))''',
    '''    ao_raw = M(tree, "ADD", 0.69, M(tree, "MULTIPLY", strand_c, 0.14, (1120, -360)), (1300, -360))''')

rep('''    cfac_raw = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.55, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1250, 560))
    cfac_highlight = M(tree, "MULTIPLY", smooth(tree, barb, 0.34, 0.52, (-1400, 720), "Feather_Highlight"), 0.90, (-1250, 760))''',
'''    cfac_raw = M(tree, "ADD", M(tree, "MULTIPLY", cell, 0.55, (-1400, 600)), M(tree, "MULTIPLY", barb, 0.25, (-1400, 460)), (-1250, 560))
    cfac_raw = M(tree, "SUBTRACT", cfac_raw, 0.12, (-1180, 560), True)
    cfac_highlight = M(tree, "MULTIPLY", smooth(tree, barb, 0.28, 0.50, (-1400, 720), "Feather_Highlight"), 1.0, (-1250, 760))''')

p.write_text(s, encoding="utf-8")
print("sixth tuning ok")
