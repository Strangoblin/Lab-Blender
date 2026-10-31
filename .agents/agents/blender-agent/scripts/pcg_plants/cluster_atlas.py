"""Bake a detailed root-relative twig into small multi-view carrier atlases.

This module has no Blender dependency and performs no file I/O.  Its masks
contain a wood/leaf ID and opacity, never lighting, AO or leaf colour.  Encoded
normals are in the INPUT OBJECT'S LOCAL SPACE, not tangent space.  A consuming
shader must decode and transform that space explicitly.

Every carrier face has an independent orthographic view of the ENTIRE source;
the carrier plane does not clip source geometry.  Shell views are mapped to
their own face projections, rather than reusing a single front-facing image.
These are static local multi-view cards, not a view-dependent impostor or a
validated game export.  Back sides of crossed cards share their front atlas.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np


_PADDING = 4
_SUPERSAMPLE = 2
_EPS = 1e-12


def _unit(values: np.ndarray, fallback: np.ndarray | None = None) -> np.ndarray:
    lengths = np.linalg.norm(values, axis=-1, keepdims=True)
    result = values / np.maximum(lengths, _EPS)
    if fallback is None:
        fallback = np.array([0.0, 0.0, 1.0])
    return np.where(lengths > _EPS, result, fallback)


def _source_arrays(vertices, triangles, triangle_wood, raw_normals, smooth_normals):
    verts = np.asarray(vertices, dtype=np.float64)
    tri_input = np.asarray(triangles)
    if verts.ndim != 2 or verts.shape[1] != 3 or len(verts) < 3:
        raise ValueError("vertices must have shape (N, 3), N >= 3")
    if tri_input.ndim != 2 or tri_input.shape[1] != 3 or not len(tri_input):
        raise ValueError("triangles must have shape (M, 3), M >= 1")
    if not np.issubdtype(tri_input.dtype, np.integer):
        raise ValueError("triangle indices must be integers")
    tris = tri_input.astype(np.int64, copy=False)
    if np.any(tris < 0) or np.any(tris >= len(verts)):
        raise ValueError("triangle index out of bounds")
    woods = np.asarray(triangle_wood, dtype=np.float32)
    if woods.shape != (len(tris),) or not np.all((woods == 0) | (woods == 1)):
        raise ValueError("triangle_wood must contain M binary wood IDs")
    raw = np.asarray(raw_normals, dtype=np.float64)
    smooth = np.asarray(smooth_normals, dtype=np.float64)
    if raw.shape != verts.shape or smooth.shape != verts.shape:
        raise ValueError("raw_normals and smooth_normals must match vertices")
    if not all(np.isfinite(a).all() for a in (verts, raw, smooth)):
        raise ValueError("source positions and normals must be finite")
    if np.any(np.linalg.norm(raw, axis=1) <= _EPS):
        raise ValueError("raw_normals must have nonzero length")
    if np.any(np.linalg.norm(smooth, axis=1) <= _EPS):
        raise ValueError("smooth_normals must have nonzero length")
    return verts, tris, woods, _unit(raw), _unit(smooth)


def _outward_faces(verts, faces, center):
    result = []
    for face in faces:
        points = verts[list(face)]
        normal = np.cross(points[1] - points[0], points[2] - points[0])
        if np.dot(normal, points.mean(axis=0) - center) < 0:
            face = tuple(reversed(face))
        result.append(tuple(face))
    return result


def _carriers(source: np.ndarray) -> dict[str, tuple[np.ndarray, list[tuple], dict]]:
    lower, upper = source.min(axis=0), source.max(axis=0)
    center = (lower + upper) * 0.5
    # Planar sources still need a nondegenerate 3D comparison carrier.  The
    # extension is recorded; it is never a change to the detailed source.
    nominal_half = (upper - lower) * 0.5
    floor = max(float(np.max(nominal_half)) * 1e-4, 1e-6)
    half = np.maximum(nominal_half, floor)
    lo, hi = center - half, center + half
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    cx, cy, cz = center
    cross_verts = np.array([
        [x0, cy, z0], [x1, cy, z0], [x1, cy, z1], [x0, cy, z1],
        [cx, y0, z0], [cx, y1, z0], [cx, y1, z1], [cx, y0, z1],
        [x0, y0, cz], [x1, y0, cz], [x1, y1, cz], [x0, y1, cz],
    ], dtype=np.float64)
    box_verts = np.array([
        [x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0],
        [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1],
    ], dtype=np.float64)
    box_faces = _outward_faces(box_verts, [
        (0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4),
        (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
    ], center)
    # An octahedron with bbox half-axes alone CUTS OFF the bbox corners.
    # sum(abs((p-c)/a)) <= 1 is its containment test; enlarge all half-axes
    # by the measured maximum so the shell encloses every source vertex.
    max_l1 = float(np.max(np.sum(np.abs(source - center) / half, axis=1)))
    octa_half = half * max(max_l1, 1.0)
    octa_verts = np.concatenate((np.diag(octa_half), -np.diag(octa_half))) + center
    octa_faces = _outward_faces(octa_verts, [
        (0, 1, 2), (0, 2, 4), (0, 4, 5), (0, 5, 1),
        (3, 2, 1), (3, 4, 2), (3, 5, 4), (3, 1, 5),
    ], center)
    common = {
        "source_bbox_min": lower.tolist(), "source_bbox_max": upper.tolist(),
        "center": center.tolist(), "pivot": [0.0, 0.0, 0.0],
        "bbox_half_axes": half.tolist(), "minimum_half_axis": floor,
    }
    return {
        "cross2": (cross_verts[:8], [(0, 1, 2, 3), (4, 5, 6, 7)], dict(common)),
        "cross3": (cross_verts, [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)], dict(common)),
        "octa": (octa_verts, octa_faces, {
            **common, "max_l1_scale": max(max_l1, 1.0),
            "shell_half_axes": octa_half.tolist(),
            "source_containment_max_l1": float(np.max(np.sum(np.abs(source - center) / octa_half, axis=1))),
        }),
        "box": (box_verts, box_faces, dict(common)),
    }


def _frame(points: np.ndarray):
    origin = points.mean(axis=0)
    u = _unit(points[1] - points[0])
    normal = _unit(np.cross(points[1] - points[0], points[2] - points[0]))
    v = _unit(np.cross(normal, u))
    projected = np.column_stack(((points - origin) @ u, (points - origin) @ v))
    lower, upper = projected.min(axis=0), projected.max(axis=0)
    if np.any(upper - lower <= _EPS):
        raise ValueError("degenerate carrier projection")
    return origin, u, v, normal, lower, upper, projected


def _dilate_rgb(image: np.ndarray, occupied: np.ndarray, steps: int):
    """Extend RGB into empty pixels; alpha remains an opacity measurement."""
    result = image.copy()
    known = occupied.copy()
    height, width = known.shape
    for _ in range(steps):
        sums = np.zeros((height, width, 3), dtype=np.float32)
        counts = np.zeros((height, width), dtype=np.float32)
        for dy, dx in ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)):
            # Explicit slices avoid np.roll wrapping between opposite edges.
            ys = slice(max(0, -dy), min(height, height - dy))
            xs = slice(max(0, -dx), min(width, width - dx))
            yd = slice(max(0, dy), min(height, height + dy))
            xd = slice(max(0, dx), min(width, width + dx))
            available = known[ys, xs]
            sums[yd, xd] += result[ys, xs, :3] * available[..., None]
            counts[yd, xd] += available
        fill = (~known) & (counts > 0)
        result[fill, :3] = sums[fill] / counts[fill, None]
        known |= fill
    return result


def _rasterize(vertices, triangles, woods, raw_normals, smooth_normals, frame, resolution):
    origin, u, v, normal, lower, upper, _ = frame
    size = resolution * _SUPERSAMPLE
    points = vertices - origin
    xy = (np.column_stack((points @ u, points @ v)) - lower) / (upper - lower) * size
    depths = points @ normal  # Observer is at +normal; maximum depth wins.
    zbuffer = np.full((size, size), -np.inf, dtype=np.float64)
    ids = np.zeros((size, size), dtype=np.float32)
    raw = np.zeros((size, size, 3), dtype=np.float32)
    smooth = np.zeros_like(raw)
    hit_count = 0
    degenerate_count = 0
    for tri, wood in zip(triangles, woods):
        p0, p1, p2 = xy[tri]
        denominator = (p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1])
        if abs(denominator) < _EPS:
            degenerate_count += 1
            continue
        first = np.maximum(np.floor(np.min(xy[tri], axis=0)).astype(int), 0)
        last = np.minimum(np.ceil(np.max(xy[tri], axis=0)).astype(int), size)
        if np.any(last <= first):
            continue
        x0, y0 = first
        x1, y1 = last
        xx, yy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        w0 = ((p1[1] - p2[1]) * (xx - p2[0]) + (p2[0] - p1[0]) * (yy - p2[1])) / denominator
        w1 = ((p2[1] - p0[1]) * (xx - p2[0]) + (p0[0] - p2[0]) * (yy - p2[1])) / denominator
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-9) & (w1 >= -1e-9) & (w2 >= -1e-9)
        depth = w0 * depths[tri[0]] + w1 * depths[tri[1]] + w2 * depths[tri[2]]
        region = zbuffer[y0:y1, x0:x1]
        closer = inside & (depth > region)
        if not np.any(closer):
            continue
        hit_count += int(np.count_nonzero(closer))
        region[closer] = depth[closer]
        ids[y0:y1, x0:x1][closer] = wood
        weights = np.stack((w0[closer], w1[closer], w2[closer]), axis=1)
        geometric_normal = _unit(np.cross(vertices[tri[1]] - vertices[tri[0]], vertices[tri[2]] - vertices[tri[0]]))
        raw[y0:y1, x0:x1][closer] = _unit(weights @ raw_normals[tri], geometric_normal)
        smooth[y0:y1, x0:x1][closer] = _unit(weights @ smooth_normals[tri], geometric_normal)
    occupied = np.isfinite(zbuffer)
    sample_shape = (resolution, _SUPERSAMPLE, resolution, _SUPERSAMPLE)
    counts = occupied.reshape(sample_shape).sum(axis=(1, 3))
    alpha = counts.astype(np.float32) / (_SUPERSAMPLE ** 2)
    divisor = np.maximum(counts, 1)
    wood_value = ids.reshape(sample_shape).sum(axis=(1, 3)) / divisor
    mask = np.empty((resolution, resolution, 4), dtype=np.float32)
    mask[..., :3] = wood_value[..., None]
    mask[..., 3] = alpha
    images = {"mask": mask}
    for name, data in (("normal_raw", raw), ("normal_smooth", smooth)):
        vectors = data.reshape((*sample_shape, 3)).sum(axis=(1, 3)) / divisor[..., None]
        image = np.empty_like(mask)
        image[..., :3] = _unit(vectors) * 0.5 + 0.5
        image[..., 3] = alpha
        images[name] = image
    for name, image in images.items():
        image = _dilate_rgb(image, counts > 0, _PADDING)
        if name.startswith("normal_"):
            image[..., :3] = _unit(image[..., :3] * 2.0 - 1.0) * 0.5 + 0.5
        # Extrude content border into the cell padding so linear sampling at
        # the outermost UV does not read an unrelated tile or transparent black.
        images[name] = np.pad(image, ((_PADDING, _PADDING), (_PADDING, _PADDING), (0, 0)), mode="edge")
    return images, {
        "opacity_mean": float(alpha.mean()),
        "covered_pixels": int(np.count_nonzero(counts)),
        "opaque_pixels": int(np.count_nonzero(counts == _SUPERSAMPLE ** 2)),
        "partial_pixels": int(np.count_nonzero((counts > 0) & (counts < _SUPERSAMPLE ** 2))),
        "covered_supersamples": int(occupied.sum()),
        "wood_covered_supersamples": int(np.count_nonzero(occupied & (ids > 0.5))),
        "zbuffer_writes": hit_count,
        "projection_degenerate_triangles": degenerate_count,
    }


def bake_carriers(vertices, triangles, triangle_wood, raw_normals, smooth_normals, tile_size=256) -> dict[str, dict[str, Any]]:
    """Return ``cross2``, ``cross3``, ``octa`` and ``box`` carrier dictionaries.

    Each dictionary contains ``verts`` (XYZ lists), ``faces`` (index lists),
    ``uvs`` (one list of UV pairs PER FACE CORNER), ``images`` and ``meta``.
    Images are float32 HxWx4 RGBA arrays, row 0 at the bottom as Blender's
    ``Image.pixels`` expects.  ``mask.RGB`` repeats wood ID (0 leaf, 1 wood;
    mixed at antialiased boundaries); ``mask.A`` is source opacity.  Both
    normal images encode local XYZ as (n+1)/2 and repeat opacity in A.

    ``tile_size`` is each face's content width/height; four padding pixels
    are added on every edge.  A 2x2 box filter provides coverage AA.  All
    source triangles are two-sided for baking.  The root pivot stays (0,0,0)
    even when carrier shells are centered on the source bbox.
    """
    if isinstance(tile_size, bool) or not isinstance(tile_size, (int, np.integer)) or not 8 <= tile_size <= 2048:
        raise ValueError("tile_size must be an integer in [8, 2048]")
    source, tris, woods, raw, smooth = _source_arrays(vertices, triangles, triangle_wood, raw_normals, smooth_normals)
    result = {}
    cell_size = int(tile_size) + 2 * _PADDING
    for name, (carrier_verts, faces, shape_meta) in _carriers(source).items():
        columns = int(math.ceil(math.sqrt(len(faces))))
        rows = int(math.ceil(len(faces) / columns))
        width, height = columns * cell_size, rows * cell_size
        atlases = {key: np.zeros((height, width, 4), dtype=np.float32) for key in ("mask", "normal_raw", "normal_smooth")}
        for key in ("normal_raw", "normal_smooth"):
            atlases[key][..., :3] = [0.5, 0.5, 1.0]
        uvs, tile_meta = [], []
        for face_index, face in enumerate(faces):
            frame = _frame(carrier_verts[list(face)])
            origin, u, v, normal, lower, upper, projected = frame
            images, stats = _rasterize(source, tris, woods, raw, smooth, frame, int(tile_size))
            column, row = face_index % columns, face_index // columns
            x, y = column * cell_size, row * cell_size
            for key, image in images.items():
                atlases[key][y:y + cell_size, x:x + cell_size] = image
            local_uv = (projected - lower) / (upper - lower)
            uv = (local_uv * tile_size + [x + _PADDING, y + _PADDING]) / [width, height]
            uvs.append(uv.tolist())
            tile_meta.append({
                "face_index": face_index, "face_vertices": list(face),
                "cell_pixel_xy": [x, y], "cell_size": cell_size,
                "content_pixel_xy": [x + _PADDING, y + _PADDING],
                "content_size": int(tile_size), "padding": _PADDING,
                "origin": origin.tolist(), "u_axis": u.tolist(),
                "v_axis": v.tolist(), "view_normal": normal.tolist(),
                "projection_min": lower.tolist(), "projection_max": upper.tolist(),
                "uv_corners": uv.tolist(), "stats": stats,
            })
        result[name] = {
            "verts": carrier_verts.tolist(), "faces": [list(face) for face in faces],
            "uvs": uvs, "images": atlases,
            "meta": {
                **shape_meta, "schema": "pcg-plants-carrier-atlas-v1",
                "carrier": name, "face_count": len(faces),
                "triangle_count": sum(len(face) - 2 for face in faces),
                "source_vertices": len(source), "source_triangles": len(tris),
                "atlas_size": [width, height], "tile_size": int(tile_size),
                "atlas_grid": [columns, rows], "padding": _PADDING,
                "supersample": _SUPERSAMPLE, "row_order": "bottom_to_top",
                "mask_channels": "RGB=wood_id (0 leaf, 1 wood); A=opacity",
                "normal_channels": "RGB=(source_local_xyz+1)/2; A=opacity",
                "normal_space": "source_object_local", "texture_color_space": "Non-Color",
                "depth_test": "largest dot(source-origin, view_normal); source not clipped by carrier plane",
                "padding_method": "4px RGB dilation with unchanged interior alpha, edge-extruded RGBA border",
                "backface_projection": "front tile shared on back" if name.startswith("cross") else "individual outward shell face",
                "mean_content_opacity": float(np.mean([tile["stats"]["opacity_mean"] for tile in tile_meta])),
                "tiles": tile_meta,
                "limitations": [
                    "Offline orthographic projections, not a view-dependent impostor.",
                    "Cross-card back sides share a front projection and can reveal occlusion differences.",
                    "Object-local normals require explicit shader/instance-space handling; no game export claim.",
                    "Triangle and atlas counts do not establish GPU performance or silhouette equivalence.",
                ],
            },
        }
    return result
