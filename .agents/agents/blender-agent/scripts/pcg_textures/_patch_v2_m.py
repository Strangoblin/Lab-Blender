from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")
old = "M = v1.M\n"
new = '''def M(tree, op, a, b=None, loc=(0, 0), clamp=False, label=None):
    node = N(tree, "ShaderNodeMath", loc, label)
    node.operation = op
    node.use_clamp = clamp
    for index, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (int, float)):
            node.inputs[index].default_value = float(value)
        else:
            L(tree, value, node.inputs[index])
    return node.outputs[0]
'''
if s.count(old) != 1:
    raise SystemExit(f"unexpected match count {s.count(old)}")
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("M wrapper ok")
