from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"COUNT {n} expected {count}: {old[:100]!r}")
    s = s.replace(old, new)

rep('M3(tree, "MULTIPLY_ADD", ring_rnd, 0.16, 0.88, (-2000, 2120))', 'M3(tree, "MULTIPLY_ADD", ring_rnd, 0.16, 0.78, (-2000, 2120))')
rep('ao_raw = M(tree, "ADD", 0.34, M(tree, "MULTIPLY", face, 0.64, (500, 760)), (700, 760))', 'ao_raw = M(tree, "ADD", 0.30, M(tree, "MULTIPLY", face, 0.64, (500, 760)), (700, 760))')
rep('tone = M3(tree, "MULTIPLY_ADD", row_rnd, 0.14, 0.92, (-700, 1400))', 'tone = M3(tree, "MULTIPLY_ADD", row_rnd, 0.14, 0.84, (-700, 1400))')
rep('ao_raw = M(tree, "ADD", 0.55, M(tree, "MULTIPLY", face, 0.39, (650, 100)), (850, 100))', 'ao_raw = M(tree, "ADD", 0.60, M(tree, "MULTIPLY", face, 0.39, (650, 100)), (850, 100))')
rep('height = M(tree, "ADD", 0.30, M(tree, "MULTIPLY", strand, 0.18, (700, 520)), (900, 520), label="Fur_Height")', 'height = M(tree, "ADD", 0.37, M(tree, "MULTIPLY", strand, 0.18, (700, 520)), (900, 520), label="Fur_Height")')
rep('ao_raw = M(tree, "ADD", 0.46, M(tree, "MULTIPLY", strand, 0.30, (700, 180)), (900, 180))', 'ao_raw = M(tree, "ADD", 0.64, M(tree, "MULTIPLY", strand, 0.30, (700, 180)), (900, 180))')

p.write_text(s, encoding="utf-8")
print("PATCHED TUNE7")
