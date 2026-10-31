from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:90]!r}")
    s = s.replace(old, new)

# Brick: widen height and roughness without moving their means.
rep('''    h_surface = M(tree, "ADD", h_surface, M(tree, "MULTIPLY", fine, 0.020, (200, 60)), (560, 220))''',
'''    h_surface = M(tree, "ADD", h_surface, M(tree, "MULTIPLY", fine, 0.020, (200, 60)), (560, 220))
    h_surface = M(tree, "ADD", h_surface, M3(tree, "MULTIPLY_ADD", r1, 0.10, -0.05, (560, 80)), (720, 200))''')
rep('''    rough_delta = M3(tree, "MULTIPLY_ADD", mid, 0.12, -0.06, (200, -100))''',
'''    rough_delta = M3(tree, "MULTIPLY_ADD", mid, 0.14, -0.07, (200, -100))''')
rep('''    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (520, -100), True)''',
'''    rough_delta = M(tree, "ADD", rough_delta, M3(tree, "MULTIPLY_ADD", r1, 0.06, -0.03, (480, -20)), (520, -90))
    rough = M(tree, "ADD", inp.outputs["Roughness"], rough_delta, (620, -100), True)''')

# Wood: stronger rare highlights, lower baseline height, wider roughness.
rep('''    highlight = M(tree, "MULTIPLY", smooth(tree, r2, 0.80, 0.98, (-1000, 1320), "Highlight_Select"), inp.outputs["Variation"], (-850, 1320))''',
'''    highlight = M(tree, "MULTIPLY", smooth(tree, r2, 0.62, 0.92, (-1000, 1320), "Highlight_Select"), M(tree, "MULTIPLY", inp.outputs["Variation"], 0.90, (-950, 1360)), (-850, 1320))''')
rep('''    height = M(tree, "ADD", 0.40, M(tree, "MULTIPLY", face, 0.33, (100, 600)), (300, 600), label="Plank_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.14, (300, 320)), (480, 520))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", pore, 0.015, (300, 180)), (660, 480))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", r1, 0.05, (660, 340)), (780, 460))''',
'''    height = M(tree, "ADD", 0.34, M(tree, "MULTIPLY", face, 0.36, (100, 600)), (300, 600), label="Plank_Height")
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.16, (300, 320)), (480, 520))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", pore, 0.015, (300, 180)), (660, 480))
    height = M(tree, "ADD", height, M(tree, "MULTIPLY", r1, 0.06, (660, 340)), (780, 460))''')
rep('''    rough_delta = M3(tree, "MULTIPLY_ADD", grain, 0.18, -0.09, (480, 0))''',
'''    rough_delta = M3(tree, "MULTIPLY_ADD", grain, 0.24, -0.12, (480, 0))''')

p.write_text(s, encoding="utf-8")
print("seventh tuning ok")
