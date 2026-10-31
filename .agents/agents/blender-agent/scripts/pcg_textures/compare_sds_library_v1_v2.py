"""Compare v1 and v2 previews, including per-material board regions."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
ROOT = PROJECT / "Data" / "261018-PCG-Textures"
V1_DIR = ROOT / "SDS-Texture-Library-v1"
V2_DIR = ROOT / "SDS-Texture-Library-v2"
V1_PREVIEW = V1_DIR / "previews" / "SDS-Texture-Library-v1.png"
V2_PREVIEW = V2_DIR / "previews" / "SDS-Texture-Library-v2.png"
REPORT = V2_DIR / "reports" / "v1-v2-comparison.json"


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pixels(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    width, height = image.size
    values = np.empty(len(image.pixels), dtype=np.float32)
    image.pixels.foreach_get(values)
    return width, height, values.reshape((height, width, 4))[..., :3].copy()


bpy.ops.wm.open_mainfile(filepath=str(V2_DIR / "SDS-Texture-Library-v2.blend"))
w1, h1, a = pixels(V1_PREVIEW)
w2, h2, b = pixels(V2_PREVIEW)
if (w1, h1) != (w2, h2):
    raise RuntimeError(f"Preview size mismatch: {(w1, h1)} vs {(w2, h2)}")

diff = np.abs(a - b)
mse = float(np.mean((a - b) ** 2))
psnr = float("inf") if mse == 0.0 else float(-10.0 * np.log10(mse))
whole = {
    "mean_abs": float(diff.mean()),
    "max_abs": float(diff.max()),
    "p95_abs": float(np.percentile(diff, 95)),
    "p99_abs": float(np.percentile(diff, 99)),
    "rmse": float(np.sqrt(mse)),
    "psnr_db": psnr,
    "pixels_over_1e-4": int(np.count_nonzero(diff > 1e-4)),
    "pixels_over_1_255": int(np.count_nonzero(diff > (1.0 / 255.0))),
    "pixel_count": int(diff.size),
}

scene = bpy.data.scenes["SDS_Texture_Template_v3_Preview"]
boards = []
for obj in sorted((obj for obj in bpy.data.objects if obj.name.startswith("SDS_T3_PROC_")), key=lambda item: item.name):
    co = world_to_camera_view(scene, scene.camera, obj.matrix_world.translation)
    cx, cy = int(co.x * w1), int(co.y * h1)
    half = 150
    block_a = a[max(0, cy - half):cy + half, max(0, cx - half):cx + half]
    block_b = b[max(0, cy - half):cy + half, max(0, cx - half):cx + half]
    block_diff = np.abs(block_a - block_b)
    boards.append(
        {
            "material_object": obj.name,
            "center": [cx, cy],
            "mean_abs": float(block_diff.mean()),
            "max_abs": float(block_diff.max()),
            "p99_abs": float(np.percentile(block_diff, 99)),
            "pixels_over_1_255": int(np.count_nonzero(block_diff > (1.0 / 255.0))),
        }
    )

report = {
    "schema": "lab-b.sds-texture-library.preview-compare.v1",
    "v1_preview": str(V1_PREVIEW),
    "v1_sha256": sha(V1_PREVIEW),
    "v2_preview": str(V2_PREVIEW),
    "v2_sha256": sha(V2_PREVIEW),
    "same_bytes": sha(V1_PREVIEW) == sha(V2_PREVIEW),
    "width": w1,
    "height": h1,
    "whole_image": whole,
    "board_regions": boards,
}
REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__SDS_V1_V2_COMPARE__", json.dumps(whole, ensure_ascii=False))
for board in boards:
    print("BOARD", board["material_object"], "MEAN", board["mean_abs"], "MAX", board["max_abs"], "P99", board["p99_abs"])
