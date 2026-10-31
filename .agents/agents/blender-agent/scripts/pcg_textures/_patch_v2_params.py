from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:80]!r}")
    s = s.replace(old, new)

rep('"Color D": (0.3290, 0.2843, 0.2420, 1.0),', '"Color D": (0.3730, 0.3247, 0.2762, 1.0),')
rep('''            "Roughness": 0.32, "Metallic": 0.0, "Normal Strength": 0.20, "AO Strength": 1.0,
            "Color A": (0.2235, 0.1139, 0.0619, 1.0),
            "Color B": (0.2679, 0.1436, 0.0830, 1.0),
            "Color C": (0.1965, 0.0991, 0.0528, 1.0),''',
'''            "Roughness": 0.35, "Metallic": 0.0, "Normal Strength": 0.20, "AO Strength": 1.0,
            "Color A": (0.2235, 0.1139, 0.0619, 1.0),
            "Color B": (0.2679, 0.1436, 0.0830, 1.0),
            "Color C": (0.1965, 0.0991, 0.0528, 1.0),
            "Highlight Color": (0.3670, 0.2140, 0.1360, 1.0),''')
rep('''            "Variation": 0.75, "Seed": 1.0, "Roughness": 0.30, "Metallic": 0.0,''',
    '''            "Variation": 0.75, "Seed": 1.0, "Roughness": 0.35, "Metallic": 0.0,''')
rep('''            "Variation": 0.70, "Seed": 2.0, "Roughness": 0.30, "Metallic": 0.0,''',
    '''            "Variation": 0.70, "Seed": 2.0, "Roughness": 0.35, "Metallic": 0.0,''')

p.write_text(s, encoding="utf-8")
print("material params ok")
