from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")
old = 'wobble = M(tree, "SINE", M(tree, "MULTIPLY", ry, 6.2832, (-800, -80)), (-600, -80))'
new = 'wobble = M(tree, "SINE", M(tree, "MULTIPLY", ry, 6.2832, (-800, -80)), None, (-600, -80))'
if s.count(old) != 1:
    raise SystemExit("match count " + str(s.count(old)))
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("sine call ok")
