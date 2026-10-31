from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")
old = "bump_from_height = v1.bump_from_height\n"
new = '''def bump_from_height(tree, height, strength, distance=0.1, loc=(1000, -400)):
    bump = N(tree, "ShaderNodeBump", loc)
    bump.inputs["Distance"].default_value = float(distance)
    L(tree, height, bump.inputs["Height"])
    if isinstance(strength, (int, float)):
        bump.inputs["Strength"].default_value = float(strength)
    else:
        L(tree, strength, bump.inputs["Strength"])
    return bump.outputs["Normal"]
'''
if s.count(old) != 1:
    raise SystemExit(f"unexpected match count {s.count(old)}")
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("bump wrapper ok")
