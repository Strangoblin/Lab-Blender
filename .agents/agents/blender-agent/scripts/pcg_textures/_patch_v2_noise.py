from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")
old = '''def noise_fac(tree, vector, scale, detail=6.0, roughness=0.6, distortion=0.0, loc=(0, 0), label=None):
    node = v1.color_noise(tree, vector, scale, detail, roughness, distortion, loc, label)
    return node.outputs["Fac"]'''
new = '''def noise_fac(tree, vector, scale, detail=6.0, roughness=0.6, distortion=0.0, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeTexNoise", loc, label)
    if vector is not None:
        L(tree, vector, node.inputs["Vector"])
    for name, value in (("Scale", scale), ("Detail", detail), ("Roughness", roughness), ("Distortion", distortion)):
        if isinstance(value, (int, float)):
            node.inputs[name].default_value = float(value)
        else:
            L(tree, value, node.inputs[name])
    node.inputs["Lacunarity"].default_value = 2.0
    return node.outputs["Fac"]'''
if s.count(old) != 1:
    raise SystemExit("match count " + str(s.count(old)))
s = s.replace(old, new)
p.write_text(s, encoding="utf-8")
print("noise wrapper ok")
