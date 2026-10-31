"""Deterministic branch/leaf atlas generator, independent of Blender.

The source is a small parameterised botanical mesh, not a copied image.  Four
complementary terminal sprays are made per atlas and orthographically rasterised
from local +Z.  All tiles share local +Y as the root-to-tip direction and a root
pivot of (0.5, 0.05) inside the tile.  Returned arrays are float32 RGBA, with row
zero at the bottom, ready for Blender Image.pixels.

``mask.RGB`` repeats the wood ID (0 leaf, 1 twig); ``mask.A`` is explicit opacity.
It contains no leaf colour, baked lighting or random green variation.  ``normal``
encodes source object-local XYZ as (n+1)/2 and repeats opacity in A.  It is NOT a
tangent-space normal texture.  A consuming shader must transform this space.
Four transparent edge pixels per tile protect neighbouring UV regions.  These
are static cluster textures, not camera-facing billboards or a growth model.

Only NumPy is required.  The public function performs no file I/O and returns
the master meshes as well, so a caller can expose source/atlas/carrier debug
views and save its own evidence without rebuilding a different source.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


VERSION = "1.0.0"
_PADDING = 4
_SUPERSAMPLE = 2
_EPS = 1e-12

_PRESETS = {
    "oak": {
        "twig_length": 0.66, "twig_radius": 0.008,
        "leaf_length": 0.225, "leaf_width": 0.135,
        "leaves_per_shoot": 5, "side_shoots": 3,
        "spread": 57.0, "bend": 0.055,
        "lobes": 3, "lobe_depth": 0.22,
        "leaf_camber": 0.10,
    },
    "spruce": {
        "twig_length": 0.77, "twig_radius": 0.005,
        "leaf_length": 0.11, "leaf_width": 0.022,
        "leaves_per_shoot": 15, "side_shoots": 12,
        "spread": 58.0, "bend": 0.025,
        "lobes": 0, "lobe_depth": 0.0,
        "leaf_camber": 0.035,
        "needles_per_side": 15, "needle_angle": 68.0,
    },
}

_RANGES = {
    "twig_length": (0.25, 1.4), "twig_radius": (0.001, 0.04),
    "leaf_length": (0.02, 0.6), "leaf_width": (0.002, 0.4),
    "leaves_per_shoot": (2, 32), "side_shoots": (0, 20),
    "spread": (15.0, 85.0), "bend": (-0.2, 0.2),
    "lobes": (0, 8), "lobe_depth": (0.0, 0.55),
    "leaf_camber": (0.0, 0.35), "needles_per_side": (3, 32),
    "needle_angle": (20.0, 85.0),
}
_COUNTS = {"leaves_per_shoot", "side_shoots", "lobes", "needles_per_side"}


def _unit(values):
    values = np.asarray(values, dtype=np.float64)
    norm = np.linalg.norm(values, axis=-1, keepdims=True)
    return np.where(norm > _EPS, values / np.maximum(norm, _EPS), [0.0, 0.0, 1.0])


def _parameters(kind, parameters):
    if kind not in _PRESETS:
        raise ValueError("kind must be 'oak' or 'spruce'")
    values = dict(_PRESETS[kind])
    if parameters is not None:
        if not isinstance(parameters, dict):
            raise ValueError("parameters must be a dictionary or None")
        unknown = sorted(set(parameters) - set(values))
        if unknown:
            raise ValueError(f"unsupported {kind} parameters: {unknown}")
        values.update(parameters)
    for name, value in values.items():
        if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.integer, np.floating)):
            raise ValueError(f"{name} must be numeric")
        if not math.isfinite(value) or not _RANGES[name][0] <= value <= _RANGES[name][1]:
            raise ValueError(f"{name} must be in {_RANGES[name]}")
        if name in _COUNTS and int(value) != value:
            raise ValueError(f"{name} must be an integer")
        values[name] = int(value) if name in _COUNTS else float(value)
    return values


class _Master:
    def __init__(self):
        self.vertices = []
        self.triangles = []
        self.wood = []
        self.outlines = []
        self.twigs = []

    def mesh(self, vertices, triangles, wood):
        first = len(self.vertices)
        points = np.asarray(vertices, dtype=np.float64)
        self.vertices.extend(points.tolist())
        for tri in triangles:
            if np.linalg.norm(np.cross(points[tri[1]] - points[tri[0]], points[tri[2]] - points[tri[0]])) <= _EPS:
                continue
            self.triangles.append([first + i for i in tri])
            self.wood.append(int(wood))

    def finish(self):
        vertices = np.asarray(self.vertices, dtype=np.float64)
        triangles = np.asarray(self.triangles, dtype=np.int32)
        face_normals = np.cross(vertices[triangles[:, 1]] - vertices[triangles[:, 0]],
                                vertices[triangles[:, 2]] - vertices[triangles[:, 0]])
        normals = np.zeros_like(vertices)
        for corner in range(3):
            np.add.at(normals, triangles[:, corner], face_normals)
        return {
            "vertices": vertices, "triangles": triangles,
            "triangle_wood": np.asarray(self.wood, dtype=np.uint8),
            "normals": _unit(normals), "outlines": self.outlines,
            "twigs": self.twigs,
        }


def _path(root, direction, length, bend, steps=11):
    root = np.asarray(root, dtype=np.float64)
    direction = _unit(direction)
    lateral = _unit([-direction[1], direction[0], 0.0])
    t = np.linspace(0.0, 1.0, steps)
    return (root + t[:, None] * length * direction
            + np.sin(math.pi * t)[:, None] * bend * lateral)


def _sample(path, u):
    lengths = np.linalg.norm(np.diff(path, axis=0), axis=1)
    arc = np.r_[0.0, np.cumsum(lengths)]
    distance = float(u) * arc[-1]
    index = min(len(lengths) - 1, max(0, int(np.searchsorted(arc, distance, side="right") - 1)))
    t = (distance - arc[index]) / max(lengths[index], _EPS)
    return path[index] * (1 - t) + path[index + 1] * t, _unit(path[index + 1] - path[index])


def _twig(master, path, radius):
    """A tapered 8-sided tube; only source geometry, never a colour texture."""
    vertices = []
    sides = 8
    for index, center in enumerate(path):
        tangent = _unit(path[min(index + 1, len(path) - 1)] - path[max(0, index - 1)])
        across = _unit([-tangent[1], tangent[0], 0.0])
        r = radius * (1.0 - 0.86 * index / (len(path) - 1))
        for angle in np.arange(sides) * (2.0 * math.pi / sides):
            vertices.append(center + r * (math.cos(angle) * across + [0.0, 0.0, math.sin(angle)]))
    triangles = []
    for index in range(len(path) - 1):
        for side in range(sides):
            a, b = index * sides + side, index * sides + (side + 1) % sides
            triangles.extend([(a, b + sides, a + sides), (a, b, b + sides)])
    master.mesh(vertices, triangles, wood=True)
    master.twigs.append({"path": path.tolist(), "base_radius": float(radius), "tip_radius": float(radius * 0.14)})


def _leaf(master, base, direction, length, width, lobes, depth, camber, rng, needle=False):
    """A ribbed leaf with an explicit parametric outline and continuous camber."""
    base = np.asarray(base, dtype=np.float64)
    direction = _unit(direction)
    across = _unit([-direction[1], direction[0], 0.0])
    segments = 6 if needle else max(12, lobes * 6 + 4)
    ts = np.linspace(0.0, 1.0, segments + 1)
    vertices = []
    left, right = [], []
    asymmetry = float(rng.uniform(-0.045, 0.045))
    # A smooth spindle with a pointed apex; shallow sinusoidal indentations
    # make oak lobes.  Endpoints close geometrically rather than by alpha hacks.
    for t in ts:
        profile = math.sin(math.pi * t) ** (0.72 if needle else 0.68)
        if lobes:
            profile *= 1.0 - depth * (0.5 + 0.5 * math.cos(2.0 * math.pi * lobes * t))
        half_width = width * 0.5 * profile
        center = base + direction * length * t
        center[2] += length * camber * math.sin(math.pi * t)
        edge_drop = length * camber * 0.65 * math.sin(math.pi * t)
        p_left = center - across * half_width * (1.0 + asymmetry)
        p_right = center + across * half_width * (1.0 - asymmetry)
        p_left[2] -= edge_drop
        p_right[2] -= edge_drop
        vertices.extend((p_left, center, p_right))
        left.append(p_left.tolist())
        right.append(p_right.tolist())
    triangles = []
    for i in range(segments):
        a, b = 3 * i, 3 * (i + 1)
        # Counter-clockwise from +Z, consistently independent of leaf side.
        triangles.extend(((a, b + 1, a + 1), (a, b, b + 1),
                          (a + 1, b + 2, a + 2), (a + 1, b + 1, b + 2)))
    master.mesh(vertices, triangles, wood=False)
    master.outlines.append({"base": base.tolist(), "tip": (base + direction * length).tolist(),
                            "length": float(length), "width": float(width),
                            "lobes": int(lobes), "needle": bool(needle),
                            "polygon": left + list(reversed(right))})


def _oak_master(params, rng, variant):
    master = _Master()
    length = params["twig_length"] * (0.97, 0.91, 1.0, 0.94)[variant]
    bend = params["bend"] * (0.8, -1.0, 0.35, -0.55)[variant]
    main = _path([0, 0, 0], [0, 1, 0], length, bend)
    _twig(master, main, params["twig_radius"])
    paths = [(main, 1.0)]
    count = params["side_shoots"]
    for index in range(count):
        u = 0.24 + 0.48 * (index + 0.5) / max(count, 1)
        root, tangent = _sample(main, u)
        side = 1 if (index + variant) % 2 == 0 else -1
        angle = math.radians(params["spread"] * float(rng.uniform(0.86, 1.09))) * side
        direction = [math.sin(angle), math.cos(angle), float(rng.uniform(-0.04, 0.06))]
        shoot_length = length * (0.37 - 0.1 * u) * float(rng.uniform(0.88, 1.1))
        branch = _path(root, direction, shoot_length, bend * 0.25)
        _twig(master, branch, params["twig_radius"] * 0.52)
        paths.append((branch, 0.87))
    for shoot_index, (path, size) in enumerate(paths):
        leaf_count = params["leaves_per_shoot"]
        for slot in range(leaf_count):
            u = 0.22 + 0.68 * (slot + 0.5) / leaf_count
            base, tangent = _sample(path, u)
            side = 1 if (slot + shoot_index + variant) % 2 == 0 else -1
            leaf_angle = math.radians(params["spread"] * float(rng.uniform(0.72, 1.05))) * side
            angle = math.atan2(tangent[0], tangent[1]) + leaf_angle
            direction = [math.sin(angle), math.cos(angle), float(rng.uniform(-0.14, 0.14))]
            leaf_length = params["leaf_length"] * size * float(rng.uniform(0.86, 1.10))
            leaf_width = params["leaf_width"] * size * float(rng.uniform(0.88, 1.12))
            # A short petiole ties each blade to its real twig anchor.
            petiole = _path(base, direction, leaf_length * 0.11, 0.0, steps=3)
            _twig(master, petiole, params["twig_radius"] * 0.18)
            _leaf(master, petiole[-1], direction, leaf_length, leaf_width,
                  params["lobes"], params["lobe_depth"], params["leaf_camber"], rng)
        base, tangent = _sample(path, 0.98)
        _leaf(master, base, tangent, params["leaf_length"] * size * 0.88,
              params["leaf_width"] * size * 0.92, params["lobes"],
              params["lobe_depth"], params["leaf_camber"], rng)
    return master.finish()


def _spruce_master(params, rng, variant):
    master = _Master()
    length = params["twig_length"] * (1.0, 0.93, 0.97, 0.88)[variant]
    main = _path([0, 0, 0], [0, 1, 0], length,
                 params["bend"] * (0.6, -1.0, 1.0, -0.3)[variant])
    _twig(master, main, params["twig_radius"])
    paths = []
    count = params["side_shoots"]
    for index in range(count):
        side = 1 if (index + variant) % 2 == 0 else -1
        pair = index // 2
        pair_count = (count + 1) // 2
        u = 0.17 + 0.64 * (pair + 0.35 + 0.16 * (index % 2)) / max(pair_count, 1)
        root, tangent = _sample(main, u)
        angle = math.radians(params["spread"] * float(rng.uniform(0.88, 1.08))) * side
        shoot_length = length * (0.49 - 0.38 * u) * float(rng.uniform(0.88, 1.09))
        branch = _path(root, [math.sin(angle), math.cos(angle), 0.0], shoot_length,
                       params["bend"] * side * 0.22)
        _twig(master, branch, params["twig_radius"] * 0.48)
        paths.append((branch, 1.0))
    # The leader also carries needles; the bare root remains a mounting region.
    paths.append((main, 0.86))
    for shoot_index, (path, size) in enumerate(paths):
        count = params["needles_per_side"] if shoot_index < len(paths) - 1 else params["leaves_per_shoot"]
        for slot in range(count):
            for side in (-1, 1):
                u = 0.16 + 0.77 * (slot + 0.45 + 0.13 * side) / count
                base, tangent = _sample(path, u)
                angle = math.atan2(tangent[0], tangent[1]) + side * math.radians(
                    params["needle_angle"] * float(rng.uniform(0.90, 1.08)))
                direction = [math.sin(angle), math.cos(angle), float(rng.uniform(-0.11, 0.11))]
                needle_length = params["leaf_length"] * size * (1.0 - 0.30 * u) * float(rng.uniform(0.85, 1.15))
                _leaf(master, base, direction, needle_length,
                      params["leaf_width"] * float(rng.uniform(0.85, 1.13)), 0, 0.0,
                      params["leaf_camber"], rng, needle=True)
        base, tangent = _sample(path, 1.0)
        _leaf(master, base, tangent, params["leaf_length"] * size * 0.8,
              params["leaf_width"], 0, 0.0, params["leaf_camber"], rng, needle=True)
    return master.finish()


def _dilate_normals(normal, occupied, iterations=_PADDING):
    """Extend only RGB; never fill alpha or wrap data across tile edges."""
    result = normal.copy()
    known = occupied.copy()
    height, width = occupied.shape
    for _ in range(iterations):
        sums = np.zeros((height, width, 3), dtype=np.float32)
        counts = np.zeros((height, width), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            source_y, source_x = slice(max(0, -dy), min(height, height - dy)), slice(max(0, -dx), min(width, width - dx))
            dest_y, dest_x = slice(max(0, dy), min(height, height + dy)), slice(max(0, dx), min(width, width + dx))
            available = known[source_y, source_x]
            sums[dest_y, dest_x] += result[source_y, source_x, :3] * available[..., None]
            counts[dest_y, dest_x] += available
        fill = (~known) & (counts > 0)
        result[fill, :3] = sums[fill] / counts[fill, None]
        known |= fill
    result[..., :3] = _unit(result[..., :3] * 2.0 - 1.0) * 0.5 + 0.5
    return result


def _rasterize(master, tile_size):
    vertices, triangles = master["vertices"], master["triangles"]
    normals = master["normals"]
    # Fixed root and physical mapping first.  Large user parameters trigger an
    # explicitly recorded uniform fit; small width edits do not auto-normalise
    # themselves away.  All four tiles use the same scale, chosen by the caller.
    xy = (vertices[:, :2] * master["atlas_scale"] + [0.5, 0.05]) * tile_size * _SUPERSAMPLE
    size = tile_size * _SUPERSAMPLE
    zbuffer = np.full((size, size), -np.inf, dtype=np.float64)
    ids = np.zeros((size, size), dtype=np.float32)
    vectors = np.zeros((size, size, 3), dtype=np.float32)
    for triangle, wood in zip(triangles, master["triangle_wood"]):
        points = xy[triangle]
        p0, p1, p2 = points
        denominator = (p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1])
        if abs(denominator) <= _EPS:
            continue
        first = np.maximum(np.floor(points.min(axis=0)).astype(int), _PADDING * _SUPERSAMPLE)
        last = np.minimum(np.ceil(points.max(axis=0)).astype(int), size - _PADDING * _SUPERSAMPLE)
        if np.any(last <= first):
            continue
        x0, y0 = first
        x1, y1 = last
        xx, yy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        w0 = ((p1[1] - p2[1]) * (xx - p2[0]) + (p2[0] - p1[0]) * (yy - p2[1])) / denominator
        w1 = ((p2[1] - p0[1]) * (xx - p2[0]) + (p0[0] - p2[0]) * (yy - p2[1])) / denominator
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
        depth = w0 * vertices[triangle[0], 2] + w1 * vertices[triangle[1], 2] + w2 * vertices[triangle[2], 2]
        region = zbuffer[y0:y1, x0:x1]
        visible = inside & (depth > region)
        if not visible.any():
            continue
        region[visible] = depth[visible]
        ids[y0:y1, x0:x1][visible] = wood
        weights = np.stack((w0[visible], w1[visible], w2[visible]), axis=1)
        vectors[y0:y1, x0:x1][visible] = _unit(weights @ normals[triangle])
    occupied = np.isfinite(zbuffer)
    shape = (tile_size, _SUPERSAMPLE, tile_size, _SUPERSAMPLE)
    counts = occupied.reshape(shape).sum(axis=(1, 3))
    divisor = np.maximum(counts, 1)
    mask = np.zeros((tile_size, tile_size, 4), dtype=np.float32)
    mask[..., :3] = (ids.reshape(shape).sum(axis=(1, 3)) / divisor)[..., None]
    mask[..., 3] = counts / _SUPERSAMPLE ** 2
    normal = np.empty_like(mask)
    normal[..., :3] = _unit(vectors.reshape((*shape, 3)).sum(axis=(1, 3))) * 0.5 + 0.5
    normal[..., 3] = mask[..., 3]
    normal = _dilate_normals(normal, counts > 0)
    return mask, normal, {
        "opacity_mean": float(mask[..., 3].mean()),
        "covered_pixels": int(np.count_nonzero(counts)),
        "partial_pixels": int(np.count_nonzero((counts > 0) & (counts < _SUPERSAMPLE ** 2))),
        "wood_covered_supersamples": int(np.count_nonzero(occupied & (ids > 0.5))),
        "leaf_covered_supersamples": int(np.count_nonzero(occupied & (ids < 0.5))),
    }


def generate_leaf_atlas(kind: str, seed: int = 7, resolution: int = 512,
                        parameters: dict | None = None) -> dict[str, Any]:
    """Return procedural ``mask``, local ``normal``, JSON ``metadata`` and masters.

    ``kind`` is ``oak`` (lobed broadleaf terminal sprays) or ``spruce`` (single
    needles on tapered feather branches).  These are stylised structural
    presets, not botanically calibrated distributions.  ``resolution`` is the
    complete square atlas width, even and in [256, 4096].  Tiles are arranged
    left-to-right, bottom row first.  ``parameters`` overrides preset fields;
    unknown or invalid values are rejected instead of silently ignored.

    Length/radius/width/bend values use a nominal module length of one, not
    metres.  Angles ``spread`` and ``needle_angle`` are degrees from the parent
    direction.  ``lobes`` is the indentation cycle count on each blade edge;
    ``lobe_depth`` and ``leaf_camber`` are ratios.  ``leaves_per_shoot`` counts
    alternating broad leaves per shoot (plus one tip blade); for spruce it is
    the needle-pair count on the main leader. ``needles_per_side`` is the pair
    count on each spruce lateral shoot. ``side_shoots`` counts actual laterals.

    ``masters`` is a list of four dictionaries containing NumPy vertices,
    indexed triangles, binary triangle_wood, vertex normals, outlines, twigs,
    and the atlas mapping scale.  They retain their unscaled geometric root at
    zero.  A carrier occupying local X [-.5,.5], Y [-.05,.95] follows the shared
    atlas pivot; multiply its dimensions by 1/metadata.atlas_scale to recover
    the original master dimensions.  All metadata can be serialised as JSON.
    """
    if isinstance(seed, (bool, np.bool_)) or not isinstance(seed, (int, np.integer)) or not 0 <= int(seed) <= 2**32 - 1:
        raise ValueError("seed must be an integer in [0, 2**32-1]")
    if isinstance(resolution, (bool, np.bool_)) or not isinstance(resolution, (int, np.integer)) or resolution % 2 or not 256 <= resolution <= 4096:
        raise ValueError("resolution must be an even integer in [256, 4096]")
    params = _parameters(kind, parameters)
    tile_size = int(resolution) // 2
    maker = _oak_master if kind == "oak" else _spruce_master
    masters = [maker(params, np.random.default_rng(np.random.SeedSequence([int(seed), index, 137])), index)
               for index in range(4)]
    all_vertices = np.concatenate([master["vertices"] for master in masters])
    # Leave the root at 5% regardless of geometry fitting; a common atlas scale
    # keeps the four selected prototypes compatible with one carrier contract.
    safe = max((_PADDING + 1) / tile_size, 0.025)
    bounds = all_vertices[:, :2]
    candidates = [1.0]
    for axis, lower, upper in ((0, -0.5 + safe, 0.5 - safe), (1, -0.05 + safe, 0.95 - safe)):
        minimum, maximum = float(bounds[:, axis].min()), float(bounds[:, axis].max())
        if minimum < lower:
            candidates.append(lower / minimum)
        if maximum > upper:
            candidates.append(upper / maximum)
    scale = float(min(candidates))
    if scale <= 0:
        raise ValueError("resolution is too low for the specified root pivot and padding")
    mask = np.zeros((resolution, resolution, 4), dtype=np.float32)
    normal = np.full_like(mask, 0.5)
    normal[..., 2] = 1.0
    normal[..., 3] = 0.0
    tiles = []
    for index, master in enumerate(masters):
        master["atlas_scale"] = scale
        tile_mask, tile_normal, statistics = _rasterize(master, tile_size)
        x, y = (index % 2) * tile_size, (index // 2) * tile_size
        mask[y:y + tile_size, x:x + tile_size] = tile_mask
        normal[y:y + tile_size, x:x + tile_size] = tile_normal
        root_uv = [(index % 2 + 0.5) * 0.5, (index // 2 + 0.05) * 0.5]
        tile_vertices = master["vertices"]
        tiles.append({
            "index": index, "variant": ("balanced", "left_sweep", "upright", "right_sweep")[index],
            "uv_rect": [x / resolution, y / resolution, (x + tile_size) / resolution, (y + tile_size) / resolution],
            "safe_uv_rect": [(x + _PADDING) / resolution, (y + _PADDING) / resolution,
                             (x + tile_size - _PADDING) / resolution, (y + tile_size - _PADDING) / resolution],
            "pivot_uv": root_uv, "pivot_tile_uv": [0.5, 0.05],
            "root": [0.0, 0.0, 0.0], "tip_axis": [0.0, 1.0, 0.0],
            "source_bbox_min": tile_vertices.min(axis=0).tolist(),
            "source_bbox_max": tile_vertices.max(axis=0).tolist(),
            "leaf_count": len(master["outlines"]), "twig_count": len(master["twigs"]),
            "source_vertices": int(len(tile_vertices)), "source_triangles": int(len(master["triangles"])),
            "outline_metadata": master["outlines"], "twig_metadata": master["twigs"],
            **statistics,
        })
    metadata = {
        "generator": "pcg_plants.leaf_texture_generator", "version": VERSION,
        "kind": kind, "seed": int(seed), "parameters": params,
        "resolution": int(resolution), "tile_size": tile_size, "tile_layout": [2, 2],
        "row_zero": "bottom", "padding_pixels": _PADDING, "supersample": _SUPERSAMPLE,
        "units": "nominal module length, dimensionless; angles in degrees",
        "mask_channels": {"RGB": "wood ID: leaf=0, twig=1; mixed at AA boundaries", "A": "opacity"},
        "normal_space": "source-object-local XYZ, encoded (n+1)/2; not tangent space",
        "normal_channels": {"RGB": "encoded unit XYZ", "A": "opacity"},
        "leaf_albedo": "runtime constant; no albedo, lighting or per-leaf colour baked",
        "atlas_scale": scale, "atlas_pivot_tile_uv": [0.5, 0.05],
        "atlas_local_window": [-0.5 / scale, -0.05 / scale, 0.5 / scale, 0.95 / scale],
        "opacity_mean": float(mask[..., 3].mean()), "tiles": tiles,
        "limitations": ["Static orthographic cluster textures; no camera-dependent views or LOD.",
                        "Spruce is a stylised needle-branch preset, not a Scots-pine fascicle model.",
                        "Atlas normals require explicit object-space transformation in a consumer."],
    }
    return {"mask": mask, "normal": normal, "metadata": metadata, "masters": masters}


def _write_png(path, pixels):
    """Write RGBA8, without a colour transform, using the standard library."""
    import struct
    import zlib

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)

    values = np.rint(np.clip(pixels[::-1], 0.0, 1.0) * 255.0).astype(np.uint8)
    height, width = values.shape[:2]
    data = b"".join(b"\x00" + row.tobytes() for row in values)
    encoded = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(data, 7)) + chunk(b"IEND", b""))
    with path.open("xb") as stream:
        stream.write(encoded)


def main(argv=None):
    """Generate a fresh atlas directory under this project's permitted roots."""
    import argparse
    import hashlib
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", choices=sorted(_PRESETS), required=True)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--resolution", type=int, default=512)
    parser.add_argument("--parameters", type=Path, help="UTF-8 JSON object of preset parameter overrides")
    parser.add_argument("--leaf-width", type=float)
    parser.add_argument("--leaf-length", type=float)
    parser.add_argument("--leaves-per-shoot", type=int)
    parser.add_argument("--spread", type=float)
    parser.add_argument("--output", type=Path, required=True, help="A new directory inside plant generated-textures/ or candidates/")
    args = parser.parse_args(argv)
    # The executable module is a canonical project script; derive the root
    # from its location, not CWD or an untrusted user-provided parent path.
    project = Path(__file__).resolve().parents[5]
    permitted = [project / "Data" / "261018-PCG-Plants" / name for name in ("generated-textures", "candidates")]
    output = args.output.resolve()
    if not any(root.resolve() in output.parents for root in permitted):
        parser.error("--output must be a new child directory of Data/261018-PCG-Plants/generated-textures or candidates")
    if output.exists():
        parser.error(f"refusing to overwrite existing directory: {output}")
    parameters = {}
    if args.parameters:
        parameters = json.loads(args.parameters.read_text(encoding="utf-8-sig"))
        if not isinstance(parameters, dict):
            parser.error("--parameters must contain a JSON object")
    for name in ("leaf_width", "leaf_length", "leaves_per_shoot", "spread"):
        if getattr(args, name) is not None:
            parameters[name] = getattr(args, name)
    result = generate_leaf_atlas(args.kind, args.seed, args.resolution, parameters)
    # Deliberately generate and validate before creating the output directory.
    # mkdir(exist_ok=False) and exclusive writes also guard a racing writer.
    output.mkdir(parents=True, exist_ok=False)
    for name in ("mask", "normal"):
        _write_png(output / f"{name}.png", result[name])
    metadata = result["metadata"]
    metadata["files"] = {name: {"path": f"{name}.png", "sha256": hashlib.sha256((output / f"{name}.png").read_bytes()).hexdigest(),
                                "encoding": "RGBA8 linear data, file rows top-to-bottom; API rows bottom-to-top"}
                         for name in ("mask", "normal")}
    metadata["source_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with (output / "metadata.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(metadata, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"output": str(output), "kind": args.kind, "seed": args.seed,
                      "opacity_mean": metadata["opacity_mean"], "atlas_scale": metadata["atlas_scale"],
                      "files": ["mask.png", "normal.png", "metadata.json"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
