from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")
old = "VM = v1.VM\n"
new = '''def VM(tree, op, a, b=None, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeVectorMath", loc, label)
    node.operation = op
    for index, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (tuple, list)):
            node.inputs[index].default_value = value
        else:
            L(tree, value, node.inputs[index])
    return node.outputs["Vector"]
'''
if s.count(old) != 1:
    raise SystemExit(f"unexpected match count {s.count(old)}")
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("VM wrapper ok")
