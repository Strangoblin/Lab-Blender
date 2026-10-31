from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count} match, got {n}: {old[:100]!r}")
    s = s.replace(old, new)

# Brick: pass sockets into the bevel/gap node, fix MULTIPLY_ADD and SCALE.
rep(
'''    face, seam = edge_band(tree, g["edge"], 0.0, 0.10, (-400, 300))
    L(tree, inp.outputs["Mortar Width"], face.node.inputs["From Min"])
    L(tree, inp.outputs["Bevel Width"], face.node.inputs["From Max"])
    gap_mask''',
'''    face, seam = edge_band(
        tree, g["edge"], inp.outputs["Mortar Width"], inp.outputs["Bevel Width"], (-400, 300)
    )
    gap_mask''')
rep(
'''    bright = M(tree, "MULTIPLY_ADD", r2, 0.16, (-1200, 1060))
    bright.node.inputs[2].default_value = 0.92
    vec = VM(tree, "SCALE", c_abcd, bright, (-600, 780), "Brick_Brightness")''',
'''    bright = M3(tree, "MULTIPLY_ADD", r2, 0.16, 0.92, (-1200, 1060))
    vec = vscale(tree, c_abcd, bright, (-600, 780), "Brick_Brightness")''')

# Wood: pass sockets, fix SCALE.
rep(
'''    face, seam = edge_band(tree, g["edge"], 0.0, 0.06, (-400, 300))
    L(tree, inp.outputs["Gap Width"], face.node.inputs["From Min"])
    L(tree, inp.outputs["Bevel Width"], face.node.inputs["From Max"])
    gap_mask''',
'''    face, seam = edge_band(
        tree, g["edge"], inp.outputs["Gap Width"], inp.outputs["Bevel Width"], (-400, 300)
    )
    gap_mask''')
rep(
'''    grain_vec = VM(tree, "SCALE", grain_vec, inp.outputs["Grain Scale"], (-1300, 820))''',
'''    grain_vec = vscale(tree, grain_vec, inp.outputs["Grain Scale"], (-1300, 820), "Grain_Stretch")''')

# Blanks: pass sockets.
rep(
'''    face, seam = edge_band(tree, edge, 0.0, 0.05, (-1500, 300))
    L(tree, inp.outputs["Border"], face.node.inputs["From Min"])
    L(tree, inp.outputs["Bevel Width"], face.node.inputs["From Max"])
    gap_mask''',
'''    face, seam = edge_band(
        tree, edge, inp.outputs["Border"], inp.outputs["Bevel Width"], (-1500, 300)
    )
    gap_mask''')

# Fur: MULTIPLY_ADD nodes need a real third input.
rep(
'''    angle = M(tree, "MULTIPLY_ADD", r1, 0.06, (-1400, 620))
    angle.node.inputs[2].default_value = -0.03
    offset_x = M(tree, "MULTIPLY_ADD", r2, 0.30, (-1400, 480))
    offset_x.node.inputs[2].default_value = -0.15
    offset_y = M(tree, "MULTIPLY_ADD", r3, 0.30, (-1400, 340))
    offset_y.node.inputs[2].default_value = -0.15
    scale = M(tree, "MULTIPLY_ADD", r1, 0.50, (-1400, 200))
    scale.node.inputs[2].default_value = 0.75''',
'''    angle = M3(tree, "MULTIPLY_ADD", r1, 0.06, -0.03, (-1400, 620))
    offset_x = M3(tree, "MULTIPLY_ADD", r2, 0.30, -0.15, (-1400, 480))
    offset_y = M3(tree, "MULTIPLY_ADD", r3, 0.30, -0.15, (-1400, 340))
    scale = M3(tree, "MULTIPLY_ADD", r1, 0.50, 0.75, (-1400, 200))''')
rep(
'''    tintfac = M(tree, "MULTIPLY_ADD", strand_c, 0.55, (940, 420))
    tintfac.node.inputs[2].default_value = 0.25''',
'''    tintfac = M3(tree, "MULTIPLY_ADD", strand_c, 0.55, 0.25, (940, 420))''')

p.write_text(s, encoding="utf-8")
print("patch builders ok", len(s))
