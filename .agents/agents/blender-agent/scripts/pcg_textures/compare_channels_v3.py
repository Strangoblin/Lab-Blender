"""Compare v3 channel renders with SDS references and write side-by-side PNGs.""" 
import json
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = ROOT / "Data" / "261018-PCG-Textures" / "SDS-Texture-Template-v3"
CH = OUT / "reports" / "ab_channels"
VIS = OUT / "reports" / "ab_visuals"
SDS = Path(r"C:\Programs\Adobe\SDS")
VIS.mkdir(parents=True, exist_ok=True)
RES = 512


def load(path):
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)[::-1, :, :3].copy()
    bpy.data.images.remove(img)
    if w != RES or h != RES:
        factor = w // RES
        arr = arr.reshape(RES, factor, RES, factor, 3).mean(axis=(1, 3))
    return np.clip(arr, 0, 1)


def linear_to_srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0, None), 1 / 2.4) - 0.055)


def stats(a):
    if a.ndim == 3:
        return [stats(a[..., i]) for i in range(a.shape[2])]
    grad = np.abs(np.diff(a, axis=0)).mean() + np.abs(np.diff(a, axis=1)).mean()
    return {"mean": float(a.mean()), "std": float(a.std()), "p05": float(np.percentile(a, 5)), "p50": float(np.percentile(a, 50)), "p95": float(np.percentile(a, 95)), "grad": float(grad)}


def hist(a, bins=32):
    gray = a[..., 0] if a.ndim == 3 else a
    counts, _ = np.histogram(np.clip(gray, 0, 1), bins=bins, range=(0, 1))
    return counts / counts.sum()


def save_side(tag, channel, ref, proc):
    out = np.ones((RES, RES * 2, 4), dtype=np.float32)
    out[:, :RES, :3] = ref
    out[:, RES:, :3] = proc
    img = bpy.data.images.new(f"AB_{tag}_{channel}", width=RES * 2, height=RES, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(out.ravel())
    path = VIS / f"{tag}__{channel}.png"
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


refs = {
    "Blanks": {
        "BaseColor": (SDS / "BlanksInRow/BlanksInRow_basecolor.png", True),
        "Height": (SDS / "BlanksInRow/BlanksInRow_height.png", False),
        "Roughness": (SDS / "BlanksInRow/BlanksInRow_roughness.png", False),
        "Metallic": (SDS / "BlanksInRow/BlanksInRow_metallic.png", False),
        "Normal": (SDS / "BlanksInRow/BlanksInRow_normal.png", False),
        "AO": (SDS / "BlanksInRow/BlanksInRow_ambientocclusion.png", False),
    },
    "Wood": {
        "BaseColor": (SDS / "WoodSquareFloor/WoodSquareFloor_basecolor.png", True),
        "Height": (SDS / "WoodSquareFloor/WoodSquareFloor_height.png", False),
        "Roughness": (SDS / "WoodSquareFloor/WoodSquareFloor_roughness.png", False),
        "Metallic": (SDS / "WoodSquareFloor/WoodSquareFloor_metallic.png", False),
        "Normal": (SDS / "WoodSquareFloor/WoodSquareFloor_normal.png", False),
        "AO": (SDS / "WoodSquareFloor/WoodSquareFloor_ambientocclusion.png", False),
    },
}

report = {}
for tag, channels in refs.items():
    report[tag] = {}
    for channel, (path, is_srgb) in channels.items():
        ref = load(path)
        proc = load(CH / f"{tag}__{channel}.exr")
        if is_srgb:
            proc = linear_to_srgb(proc)
        ref_stats, proc_stats = stats(ref), stats(proc)
        entry = {
            "ref": ref_stats,
            "proc": proc_stats,
            "hist_dist": float(np.abs(hist(ref) - hist(proc)).sum() / 2),
        }
        report[tag][channel] = entry
        save_side(tag, channel, ref, proc)
        if channel in ("BaseColor", "Height", "Roughness", "AO"):
            mean_ref = np.mean([s["mean"] for s in ref_stats]) if isinstance(ref_stats, list) else ref_stats["mean"]
            mean_proc = np.mean([s["mean"] for s in proc_stats]) if isinstance(proc_stats, list) else proc_stats["mean"]
            print(f"{tag:8s} {channel:10s} mean {mean_ref:.4f} -> {mean_proc:.4f} hist {entry['hist_dist']:.4f}")

(OUT / "reports" / "ab_compare.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__SDS_T3_AB_COMPARED__", OUT / "reports" / "ab_compare.json")
