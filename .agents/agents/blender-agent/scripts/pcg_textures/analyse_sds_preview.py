"""Analyse the rendered preview for blank/coverage evidence."""
import json
from pathlib import Path
import bpy
import numpy as np

PROJECT = Path(__file__).resolve().parents[5]
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1"
PNG = OUT / "previews" / "SDS-Restoration-v1.png"
IMAGE = bpy.data.images.load(str(PNG))
width, height = IMAGE.size
values = np.empty(len(IMAGE.pixels), dtype=np.float32)
IMAGE.pixels.foreach_get(values)
rgba = values.reshape((height, width, 4))
rgb = rgba[..., :3]
luma = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
rows, cols = 6, 6
tiles = []
for r in range(rows):
    for c in range(cols):
        block = luma[r * height // rows:(r + 1) * height // rows, c * width // cols:(c + 1) * width // cols]
        tiles.append({
            "row": r, "col": c,
            "mean": float(block.mean()),
            "std": float(block.std()),
        })
report = {
    "schema": "lab-b.sds-restoration.preview.v1",
    "image": str(PNG),
    "bytes": PNG.stat().st_size,
    "width": width,
    "height": height,
    "mean_rgb": [float(rgb[..., i].mean()) for i in range(3)],
    "std_rgb": [float(rgb[..., i].std()) for i in range(3)],
    "luma_mean": float(luma.mean()),
    "luma_std": float(luma.std()),
    "non_background_fraction": float((luma > 0.02).mean()),
    "tiles": tiles,
}
(OUT / "reports" / "preview.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("PREVIEW", width, height, PNG.stat().st_size, "luma_mean=%.4f luma_std=%.4f nonbg=%.3f" % (report["luma_mean"], report["luma_std"], report["non_background_fraction"]))