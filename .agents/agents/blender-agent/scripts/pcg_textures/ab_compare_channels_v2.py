"""Compare v2 procedural channel renders against the SDS reference exports."""
import json
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = ROOT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v2"
CH = OUT / "reports" / "ab_channels"
SDS = Path(r"C:\Programs\Adobe\SDS")
RES = 512


def load(path, resize=RES):
    img = bpy.data.images.load(str(path), check_existing=False)
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)[::-1, :, :3].copy()
    bpy.data.images.remove(img)
    if w != resize or h != resize:
        factor = w // resize
        arr = arr.reshape(resize, factor, resize, factor, 3).mean(axis=(1, 3))
    return arr


def srgb_to_linear(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def stats(a):
    if a.ndim == 3:
        return [stats(a[..., i]) for i in range(a.shape[2])]
    grad = np.abs(np.diff(a, axis=0)).mean() + np.abs(np.diff(a, axis=1)).mean()
    return {
        "mean": float(a.mean()),
        "std": float(a.std()),
        "p05": float(np.percentile(a, 5)),
        "p50": float(np.percentile(a, 50)),
        "p95": float(np.percentile(a, 95)),
        "grad": float(grad),
    }


def peak(a):
    gray = a[..., 0] if a.ndim == 3 else a
    gray = gray - gray.mean()
    power = np.abs(np.fft.fftshift(np.fft.fft2(gray))) ** 2
    cy, cx = np.array(power.shape) // 2
    yy, xx = np.mgrid[-cy:power.shape[0] - cy, -cx:power.shape[1] - cx]
    radius = np.sqrt((yy / power.shape[0]) ** 2 + (xx / power.shape[1]) ** 2)
    power[radius < 0.01] = 0
    idx = np.unravel_index(np.argmax(power), power.shape)
    return {
        "fy": float((idx[0] - cy) / power.shape[0]),
        "fx": float((idx[1] - cx) / power.shape[1]),
        "freq": float(radius[idx]),
        "power_ratio": float(power[idx] / power.sum()),
    }


def hist(a, bins=32):
    gray = a[..., 0] if a.ndim == 3 else a
    counts, _ = np.histogram(np.clip(gray, 0, 1), bins=bins, range=(0, 1))
    return counts / counts.sum()


def hist_dist(h1, h2):
    return float(np.abs(h1 - h2).sum() / 2)


def ascii_map(a, n=28):
    gray = a[..., 0] if a.ndim == 3 else a
    h, w = gray.shape
    fh, fw = h // n, w // n
    small = gray[:n * fh, :n * fw].reshape(n, fh, n, fw).mean(axis=(1, 3))
    lo, hi = np.percentile(small, 2), np.percentile(small, 98)
    small = np.clip((small - lo) / max(hi - lo, 1e-6), 0, 1)
    chars = " .:-=+*#%@"
    return "\n".join("".join(chars[min(len(chars) - 1, int(v * (len(chars) - 1)))] for v in row) for row in small)


refs = {
    "Brick": {
        "BaseColor": (SDS / "BlueBrick/BlueBrick_basecolor.png", True),
        "Height": (SDS / "BlueBrick/BlueBrick_height.png", False),
        "Roughness": (SDS / "BlueBrick/BlueBrick_roughness.png", False),
        "Metallic": (SDS / "BlueBrick/BlueBrick_metallic.png", False),
        "AO": (SDS / "BlueBrick/BlueBrick_ambientocclusion.png", False),
        "Normal": (SDS / "BlueBrick/BlueBrick_normal.png", False),
    },
    "Wood": {
        "BaseColor": (SDS / "WoodSquareFloor/WoodSquareFloor_basecolor.png", True),
        "Height": (SDS / "WoodSquareFloor/WoodSquareFloor_height.png", False),
        "Roughness": (SDS / "WoodSquareFloor/WoodSquareFloor_roughness.png", False),
        "Metallic": (SDS / "WoodSquareFloor/WoodSquareFloor_metallic.png", False),
        "AO": (SDS / "WoodSquareFloor/WoodSquareFloor_ambientocclusion.png", False),
        "Normal": (SDS / "WoodSquareFloor/WoodSquareFloor_normal.png", False),
    },
    "Blanks": {
        "BaseColor": (SDS / "BlanksInRow/BlanksInRow_basecolor.png", True),
        "Height": (SDS / "BlanksInRow/BlanksInRow_height.png", False),
        "Roughness": (SDS / "BlanksInRow/BlanksInRow_roughness.png", False),
        "Metallic": (SDS / "BlanksInRow/BlanksInRow_metallic.png", False),
        "AO": (SDS / "BlanksInRow/BlanksInRow_ambientocclusion.png", False),
        "Normal": (SDS / "BlanksInRow/BlanksInRow_normal.png", False),
    },
    "Fur": {
        "BaseColor": (SDS / "Fur/Fur_basecolor.png", True),
        "Height": (SDS / "Fur/Fur_height.png", False),
        "Roughness": (SDS / "Fur/Fur_roughness.png", False),
        "Metallic": (SDS / "Fur/Fur_metallic.png", False),
        "AO": (SDS / "Fur/Fur_ambientocclusion.png", False),
        "Normal": (SDS / "Fur/Fur_normal.png", False),
    },
    "FeatherBlue": {"BaseColor": (SDS / "Bird/Blue/Blue_basecolor.png", True)},
    "FeatherOrange": {"BaseColor": (SDS / "Bird/Orange/Orange_basecolor.png", True)},
    "FeatherWhite": {"BaseColor": (SDS / "Bird/White/White_basecolor.png", True)},
}

report = {}
for tag, channels in refs.items():
    report[tag] = {}
    for channel, (path, is_srgb) in channels.items():
        ref = load(path)
        if is_srgb:
            ref = srgb_to_linear(ref)
        proc = load(CH / f"{tag}__{channel}.exr")
        ref_stats, proc_stats = stats(ref), stats(proc)
        entry = {
            "ref": ref_stats,
            "proc": proc_stats,
            "hist_dist": hist_dist(hist(ref), hist(proc)),
            "ref_peak": peak(ref),
            "proc_peak": peak(proc),
        }
        report[tag][channel] = entry
        if channel in ("BaseColor", "Height", "AO", "Roughness"):
            mean_ref = np.mean([s["mean"] for s in ref_stats]) if isinstance(ref_stats, list) else ref_stats["mean"]
            mean_proc = np.mean([s["mean"] for s in proc_stats]) if isinstance(proc_stats, list) else proc_stats["mean"]
            print(f"{tag:13s} {channel:10s} mean {mean_ref:.4f} -> {mean_proc:.4f}  hist {entry['hist_dist']:.4f}")

(OUT / "reports" / "ab_compare.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__SDS_AB_COMPARED__", OUT / "reports" / "ab_compare.json")
