from pathlib import Path
p = Path(r"C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\verify_sds_procedural_v2.py")
s = p.read_text(encoding="utf-8")

def rep(old, new, count=1):
    global s
    n = s.count(old)
    if n != count:
        raise SystemExit(f"expected {count}, got {n}: {old[:80]!r}")
    s = s.replace(old, new)

rep("import numpy as np\n", "import numpy as np\nfrom bpy_extras.object_utils import world_to_camera_view\n")
rep('''check("preview width 1800", w == 1800, w)
check("preview height 1100", h == 1100, h)''',
'''check("preview width 1800", w == 1800, w)
check("preview height 1100", h == 1100, h)

samples = []
for obj in sorted(boards, key=lambda item: item.name):
    co = world_to_camera_view(scene, scene.camera, obj.matrix_world.translation)
    px, py = int(co.x * w), int(co.y * h)
    block = rgba[max(0, py - 8):py + 9, max(0, px - 8):px + 9]
    mean = [round(float(block[..., i].mean()), 4) for i in range(3)]
    samples.append({"object": obj.name, "pixel": [px, py], "mean_rgb": mean, "std": round(float(block.std()), 4)})
    check(f"{obj.name}: board visible", sum(mean) > 0.08, mean)''')
rep('''    "checks": checks,
}''',
'''    "checks": checks,
    "board_samples": samples,
}''')

p.write_text(s, encoding="utf-8")
print("verify preview samples added")
