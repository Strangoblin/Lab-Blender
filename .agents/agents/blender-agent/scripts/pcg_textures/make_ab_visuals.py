"""Create side-by-side visual comparisons: SDS reference (left) vs procedural render (right)."""
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = ROOT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v2"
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


refs = {
    "Brick": {"BaseColor": (SDS / "BlueBrick/BlueBrick_basecolor.png", True), "Height": (SDS / "BlueBrick/BlueBrick_height.png", False), "AO": (SDS / "BlueBrick/BlueBrick_ambientocclusion.png", False), "Roughness": (SDS / "BlueBrick/BlueBrick_roughness.png", False)},
    "Wood": {"BaseColor": (SDS / "WoodSquareFloor/WoodSquareFloor_basecolor.png", True), "Height": (SDS / "WoodSquareFloor/WoodSquareFloor_height.png", False), "AO": (SDS / "WoodSquareFloor/WoodSquareFloor_ambientocclusion.png", False), "Roughness": (SDS / "WoodSquareFloor/WoodSquareFloor_roughness.png", False)},
    "Blanks": {"BaseColor": (SDS / "BlanksInRow/BlanksInRow_basecolor.png", True), "Height": (SDS / "BlanksInRow/BlanksInRow_height.png", False), "AO": (SDS / "BlanksInRow/BlanksInRow_ambientocclusion.png", False), "Roughness": (SDS / "BlanksInRow/BlanksInRow_roughness.png", False)},
    "Fur": {"BaseColor": (SDS / "Fur/Fur_basecolor.png", True), "Height": (SDS / "Fur/Fur_height.png", False), "AO": (SDS / "Fur/Fur_ambientocclusion.png", False), "Roughness": (SDS / "Fur/Fur_roughness.png", False)},
    "FeatherBlue": {"BaseColor": (SDS / "Bird/Blue/Blue_basecolor.png", True)},
    "FeatherOrange": {"BaseColor": (SDS / "Bird/Orange/Orange_basecolor.png", True)},
    "FeatherWhite": {"BaseColor": (SDS / "Bird/White/White_basecolor.png", True)},
}


def save_side(tag, channel, ref, proc):
    h, w = RES, RES
    out = np.ones((h, w * 2, 4), dtype=np.float32)
    out[:, :w, :3] = ref
    out[:, w:, :3] = proc
    img = bpy.data.images.new(f"AB_{tag}_{channel}", width=w * 2, height=h, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(out.ravel())
    path = VIS / f"{tag}__{channel}.png"
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    return path


made = []
for tag, channels in refs.items():
    for channel, (ref_path, is_srgb) in channels.items():
        ref = load(ref_path)
        proc = load(CH / f"{tag}__{channel}.exr")
        if is_srgb:
            proc = linear_to_srgb(proc)
        made.append(save_side(tag, channel, ref, proc))

print("__AB_VISUALS__", len(made))
for path in made:
    print(path)
