import json
from pathlib import Path
import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1"
bpy.ops.wm.open_mainfile(filepath=str(OUT / "SDS-Restoration-v1.blend"))
scene = bpy.data.scenes["SDS_Restoration_Preview"]
camera = scene.camera
png = OUT / "previews" / "SDS-Restoration-v1.png"
image = bpy.data.images.load(str(png))
w, h = image.size
vals = np.empty(len(image.pixels), dtype=np.float32)
image.pixels.foreach_get(vals)
rgba = vals.reshape((h, w, 4))[..., :3]

samples = []
for obj in sorted((o for o in bpy.data.objects if o.name.startswith("PREVIEW_")), key=lambda o: o.name):
    co = world_to_camera_view(scene, camera, obj.matrix_world.translation)
    px, py = int(co.x * w), int(co.y * h)
    r0, r1 = max(0, py - 6), min(h, py + 7)
    c0, c1 = max(0, px - 6), min(w, px + 7)
    block = rgba[r0:r1, c0:c1]
    samples.append({
        "object": obj.name,
        "material": obj.data.materials[0].name if obj.data.materials else None,
        "uv": [round(co.x, 4), round(co.y, 4)],
        "pixel": [px, py],
        "mean_rgb": [round(float(block[..., i].mean()), 4) for i in range(3)],
        "std": round(float(block.std()), 4),
    })
print(json.dumps(samples, ensure_ascii=False, indent=1))
report = json.loads((OUT / "reports" / "preview.json").read_text(encoding="utf-8"))
report["board_samples"] = samples
(OUT / "reports" / "preview.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")