"""Bounded baseline metrics for PCG plant geometry versus reference assets.

Import is inert: no scene changes, file writes, or CLI side effects.
The Blender API path in this draft was syntax-checked only; the author did not
execute it inside Blender. This module measures an initial baseline and does
not fit, rebuild, resample, or accept geometry.
"""

from __future__ import annotations

try:
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
except ImportError as exc:
    bpy = None
    Vector = None
    BVHTree = None
    _BLENDER_IMPORT_ERROR = exc
else:
    _BLENDER_IMPORT_ERROR = None

import numpy as np

WOOD_SAMPLE_LIMIT = 4096
LEAF_SAMPLE_LIMIT = 2048

CARRIER_LIMIT = (
    "Alpha-masked cards metric is CARRIER geometry only, "
    "not actual visible mask/canopy coverage."
)

EQUALITY_LIMIT = (
    "Exact surface equality cannot be inferred from point-to-triangle nearest "
    "distances; topology and vertex counts are reported as separate facts."
)


def measure_pair(
    pcg_wood,
    pcg_leaf,
    reference_wood,
    reference_leaf,
    placement_delta,
):
    """Measure an evaluated PCG wood/leaf pair against source-centred reference.

    pcg_wood, pcg_leaf, reference_wood, reference_leaf are Blender objects.
    PCG geometry is evaluated with its native modifiers and read in world space.
    Reference geometry is evaluated natively, then translated by
    -placement_delta so both sides share a source-centred comparison frame.
    No transforms, modifiers, materials, collections, or scene settings change.

    The returned dict is JSON serializable and states only measured facts. It
    is not evidence that fitting is complete or visually accepted.
    """
    _require_blender()
    delta = _vector3(placement_delta, "placement_delta")
    depsgraph = bpy.context.evaluated_depsgraph_get()

    pcg_wood_eval = _evaluate_mesh(pcg_wood, depsgraph)
    pcg_leaf_eval = _evaluate_mesh(pcg_leaf, depsgraph)
    ref_wood_eval = _evaluate_mesh(reference_wood, depsgraph)
    ref_leaf_eval = _evaluate_mesh(reference_leaf, depsgraph)

    pcg_wood_prep = _prepare(pcg_wood_eval, None)
    pcg_leaf_prep = _prepare(pcg_leaf_eval, None)
    ref_wood_prep = _prepare(ref_wood_eval, delta)
    ref_leaf_prep = _prepare(ref_leaf_eval, delta)

    reference_total_height = _combined_height(
        ref_wood_prep["bounds"], ref_leaf_prep["bounds"]
    )

    wood_comparison = _surface_comparison(
        "wood",
        pcg_wood_eval["object_name"],
        ref_wood_eval["object_name"],
        pcg_wood_prep,
        ref_wood_prep,
        WOOD_SAMPLE_LIMIT,
        reference_total_height,
    )
    wood_comparison["bounds_error"] = _bounds_error(
        pcg_wood_prep["bounds"], ref_wood_prep["bounds"]
    )

    leaf_comparison = _surface_comparison(
        "leaf",
        pcg_leaf_eval["object_name"],
        ref_leaf_eval["object_name"],
        pcg_leaf_prep,
        ref_leaf_prep,
        LEAF_SAMPLE_LIMIT,
        reference_total_height,
    )
    leaf_comparison["current_cardinal_bounds_error"] = _bounds_error(
        pcg_leaf_prep["bounds"], ref_leaf_prep["bounds"]
    )
    leaf_comparison["current_centroid_vector_error"] = _vector_error(
        pcg_leaf_prep["centroid"], ref_leaf_prep["centroid"]
    )
    leaf_comparison["carrier_geometry_limit"] = CARRIER_LIMIT

    object_records = {
        "pcg_wood": _object_record("pcg_wood", pcg_wood_eval, pcg_wood_prep, "world"),
        "pcg_leaf": _object_record("pcg_leaf", pcg_leaf_eval, pcg_leaf_prep, "world"),
        "reference_wood": _object_record(
            "reference_wood", ref_wood_eval, ref_wood_prep, "source_centred"
        ),
        "reference_leaf": _object_record(
            "reference_leaf", ref_leaf_eval, ref_leaf_prep, "source_centred"
        ),
    }
    object_records["reference_wood"]["bounds_evaluated_world"] = _finite_bounds(
        ref_wood_eval["world_vertices"]
    )
    object_records["reference_leaf"]["bounds_evaluated_world"] = _finite_bounds(
        ref_leaf_eval["world_vertices"]
    )

    return {
        "schema": "lab_b_reference_compare_fit_metrics/1",
        "kind": "initial_fitting_baseline_measurement",
        "implementation_status": "native Blender evaluation completed for this measurement",
        "claim": (
            "Quantitative initial baseline only; not evidence of fitting "
            "completion, visual acceptance, or geometric equality."
        ),
        "units": "blender_world_units",
        "coordinate_rule": (
            "PCG coordinates are evaluated world space. Reference coordinates "
            "are evaluated world space minus placement_delta."
        ),
        "placement_delta": _vec(delta),
        "placement_delta_source": "caller",
        "sampling": {
            "wood_sample_limit_per_side": WOOD_SAMPLE_LIMIT,
            "leaf_sample_limit_per_side": LEAF_SAMPLE_LIMIT,
            "method": (
                "Finite vertices plus triangle centroids from actual "
                "loop_triangles, combined then reduced by evenly spaced indices."
            ),
            "deterministic": True,
        },
        "nearest_distance_method": (
            "mathutils.bvhtree.BVHTree built from actual loop_triangles; "
            "BVHTree.find_nearest point-to-triangle queries against the "
            "triangulated target surface."
        ),
        "reference_total_tree_height": reference_total_height,
        "reference_total_tree_height_definition": (
            "Z extent of combined reference wood and leaf source-centred "
            "bounds after placement_delta removal."
        ),
        "objects": object_records,
        "wood": wood_comparison,
        "leaf": leaf_comparison,
        "topology_and_vertexcount": {
            "note": EQUALITY_LIMIT,
            "wood": _topology_delta(
                _counts(pcg_wood_eval), _counts(ref_wood_eval)
            ),
            "leaf": _topology_delta(
                _counts(pcg_leaf_eval), _counts(ref_leaf_eval)
            ),
        },
        "external_state": {
            "status": "not_supplied_in_this_call",
            "note": (
                "Program case, reference prototype identities, original RARA "
                "wood/leaf asset identities, candidate build identity, and any "
                "fitting parameters are supplied by the coordinator outside "
                "measure_pair. This function does not invent, reset to defaults, "
                "or randomly adjust them."
            ),
            "pending_fields": [
                "program_case",
                "reference_prototype_identity",
                "rara_wood_asset_identity",
                "rara_leaf_asset_identity",
                "candidate_build_id",
                "fitting_parameters",
            ],
        },
        "limits": [
            CARRIER_LIMIT,
            EQUALITY_LIMIT,
            (
                "Leaf bounds and distance metrics describe card carrier "
                "geometry, not evaluated alpha-masked visible silhouette."
            ),
            (
                "Evaluated geometry depends on the current depsgraph and "
                "viewport evaluation state; no modifiers or parameters were "
                "changed to make the measurement."
            ),
            (
                "No raycast surface fitting, mesh-copy-as-PCG, rebinding, or "
                "optimized profile changes were performed."
            ),
            (
                "Reference source transforms and PCG host transforms are "
                "reported, not modified."
            ),
        ],
    }


def _require_blender():
    if bpy is None:
        raise RuntimeError(
            "bpy unavailable; measure_pair must run inside Blender: "
            f"{_BLENDER_IMPORT_ERROR!r}"
        )


def _vector3(value, name):
    try:
        arr = np.asarray(list(value), dtype=np.float64).reshape(-1)
    except TypeError as exc:
        raise TypeError(f"{name} must be a sequence of three numbers") from exc
    if arr.shape != (3,) or not np.isfinite(arr).all():
        raise ValueError(f"{name} must contain three finite numbers")
    return arr


def _evaluate_mesh(obj, depsgraph):
    if obj is None or not hasattr(obj, "evaluated_get"):
        raise TypeError("expected a Blender object")
    obj_eval = obj.evaluated_get(depsgraph)
    mesh = obj_eval.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
    if mesh is None:
        raise RuntimeError(f"to_mesh returned None for {getattr(obj, 'name', '?')}")
    try:
        mesh.calc_loop_triangles()
        vertex_count = len(mesh.vertices)
        co = np.empty(vertex_count * 3, dtype=np.float32)
        if vertex_count:
            mesh.vertices.foreach_get("co", co)
        local = co.reshape(vertex_count, 3).astype(np.float64)
        matrix_world = np.asarray(
            [list(row) for row in obj_eval.matrix_world], dtype=np.float64
        )
        world_vertices = local @ matrix_world[:3, :3].T + matrix_world[:3, 3]
        triangle_count = len(mesh.loop_triangles)
        tri = np.empty(triangle_count * 3, dtype=np.int32)
        if triangle_count:
            mesh.loop_triangles.foreach_get("vertices", tri)
        triangles = tri.reshape(triangle_count, 3).astype(np.int64)
        return {
            "object_name": obj.name,
            "mesh_name": mesh.name,
            "object_type": obj.type,
            "modifier_count": len(obj.modifiers),
            "matrix_world": [
                [float(value) for value in row] for row in matrix_world
            ],
            "vertex_count": vertex_count,
            "edge_count": len(mesh.edges),
            "polygon_count": len(mesh.polygons),
            "triangle_count": triangle_count,
            "world_vertices": world_vertices,
            "triangles": triangles,
        }
    finally:
        obj_eval.to_mesh_clear()


def _prepare(evaluated, offset):
    vertices = evaluated["world_vertices"]
    if offset is not None:
        vertices = vertices - offset
    triangles = evaluated["triangles"]
    finite_mask = (
        np.isfinite(vertices).all(axis=1)
        if len(vertices)
        else np.zeros(0, dtype=bool)
    )
    if len(triangles):
        triangle_finite = finite_mask[triangles].all(axis=1)
        used_triangles = triangles[triangle_finite]
    else:
        used_triangles = np.empty((0, 3), dtype=np.int64)
    if len(used_triangles):
        used_vertex_indices = np.unique(used_triangles)
        remap = np.full(len(vertices), -1, dtype=np.int64)
        remap[used_vertex_indices] = np.arange(len(used_vertex_indices))
        surface_vertices = vertices[used_vertex_indices]
        surface_triangles = remap[used_triangles]
    else:
        surface_vertices = np.empty((0, 3), dtype=np.float64)
        surface_triangles = np.empty((0, 3), dtype=np.int64)
    finite_vertices = vertices[finite_mask]
    return {
        "finite_vertices": finite_vertices,
        "surface_vertices": surface_vertices,
        "surface_triangles": surface_triangles,
        "bounds": _bounds(finite_vertices),
        "centroid": _centroid(finite_vertices),
        "non_finite_vertex_count": int(len(vertices) - len(finite_vertices)),
        "non_finite_triangle_count": int(len(triangles) - len(used_triangles)),
        "finite_coordinates": bool(len(vertices) == len(finite_vertices)),
    }


def _bounds(vertices):
    if len(vertices) == 0:
        return None
    low = vertices.min(axis=0)
    high = vertices.max(axis=0)
    size = high - low
    return {
        "min": _vec(low),
        "max": _vec(high),
        "size": _vec(size),
        "height_z": float(size[2]),
    }


def _finite_bounds(vertices):
    if len(vertices) == 0:
        return None
    finite = vertices[np.isfinite(vertices).all(axis=1)]
    return _bounds(finite)


def _centroid(vertices):
    if len(vertices) == 0:
        return None
    return _vec(vertices.mean(axis=0))


def _bounds_error(current, reference):
    if current is None or reference is None:
        return None
    axes = {}
    max_abs = 0.0
    for index, axis in enumerate("xyz"):
        low_error = float(current["min"][index] - reference["min"][index])
        high_error = float(current["max"][index] - reference["max"][index])
        axis_max = max(abs(low_error), abs(high_error))
        max_abs = max(max_abs, axis_max)
        axes[axis] = {
            "min_error": low_error,
            "max_error": high_error,
            "max_abs_error": axis_max,
        }
    return {
        "definition": "pcg_minus_reference_source_centred",
        "axes": axes,
        "max_abs_error": max_abs,
    }


def _vector_error(current, reference):
    if current is None or reference is None:
        return None
    current_array = np.asarray(current, dtype=np.float64)
    reference_array = np.asarray(reference, dtype=np.float64)
    error = current_array - reference_array
    return {
        "definition": "pcg_vertex_mean_centroid_minus_reference_source_centred",
        "vector": _vec(error),
        "length": float(np.linalg.norm(error)),
        "axis_abs": {
            axis: abs(float(error[index])) for index, axis in enumerate("xyz")
        },
    }


def _sample_points(prepared, limit):
    vertex_pool = prepared["finite_vertices"]
    centroid_pool = (
        prepared["surface_vertices"][prepared["surface_triangles"]].mean(axis=1)
        if len(prepared["surface_triangles"])
        else np.empty((0, 3), dtype=np.float64)
    )
    parts = [pool for pool in (vertex_pool, centroid_pool) if len(pool)]
    pool = np.vstack(parts) if parts else np.empty((0, 3), dtype=np.float64)
    if len(pool) > limit:
        indices = np.unique(
            np.rint(np.linspace(0, len(pool) - 1, limit)).astype(np.int64)
        )
        points = pool[indices]
    else:
        points = pool
    return points, {
        "vertex_pool_count": int(len(vertex_pool)),
        "triangle_centroid_pool_count": int(len(centroid_pool)),
        "combined_pool_count": int(len(pool)),
        "sample_count": int(len(points)),
        "limit": int(limit),
        "selection": "evenly spaced indices over combined vertex+centroid pool",
    }


def _build_bvh(prepared):
    if len(prepared["surface_triangles"]) == 0:
        return None
    vertices = [tuple(float(value) for value in row) for row in prepared["surface_vertices"]]
    polygons = [
        tuple(int(value) for value in row) for row in prepared["surface_triangles"]
    ]
    return BVHTree.FromPolygons(vertices, polygons, all_triangles=True)


def _nearest_distances(points, bvh):
    if bvh is None:
        return None
    distances = np.empty(len(points), dtype=np.float64)
    for index in range(len(points)):
        point = points[index]
        hit = bvh.find_nearest(
            Vector((float(point[0]), float(point[1]), float(point[2])))
        )
        distances[index] = (
            float(hit[3]) if hit is not None and hit[3] is not None else np.nan
        )
    return distances


def _stats_payload(distances, reference_height):
    if distances is None:
        return None, None
    finite = distances[np.isfinite(distances)]
    if finite.size == 0:
        return None, None
    stats = {
        "mean": float(finite.mean()),
        "median": float(np.median(finite)),
        "p95": float(np.percentile(finite, 95)),
        "max": float(finite.max()),
    }
    normalized = None
    if reference_height is not None and reference_height > 0:
        normalized = {
            key: float(value / reference_height) for key, value in stats.items()
        }
    return stats, normalized


def _distance_block(query_name, target_name, meta, distances, reference_height):
    stats, normalized = _stats_payload(distances, reference_height)
    block = {
        "query_mesh": query_name,
        "target_mesh": target_name,
        "samplecounts": meta,
        "distances": stats,
        "normalized_by_reference_total_tree_height": normalized,
    }
    if distances is None:
        block["reason"] = "target mesh has no usable triangles"
    elif stats is None:
        block["reason"] = "no finite nearest distances"
    elif normalized is None:
        block["normalization_note"] = (
            "reference total tree height unavailable or non-positive"
        )
    return block


def _surface_comparison(
    label,
    pcg_name,
    reference_name,
    pcg_prepared,
    reference_prepared,
    limit,
    reference_height,
):
    pcg_points, pcg_meta = _sample_points(pcg_prepared, limit)
    reference_points, reference_meta = _sample_points(reference_prepared, limit)

    reference_bvh = _build_bvh(reference_prepared)
    pcg_bvh = _build_bvh(pcg_prepared)

    pcg_to_reference = _nearest_distances(pcg_points, reference_bvh)
    reference_to_pcg = _nearest_distances(reference_points, pcg_bvh)

    combined_parts = []
    if pcg_to_reference is not None:
        combined_parts.append(pcg_to_reference[np.isfinite(pcg_to_reference)])
    if reference_to_pcg is not None:
        combined_parts.append(reference_to_pcg[np.isfinite(reference_to_pcg)])
    combined = (
        np.concatenate(combined_parts)
        if combined_parts
        else np.empty(0, dtype=np.float64)
    )
    combined_stats, combined_normalized = _stats_payload(combined, reference_height)
    combined_block = {
        "definition": (
            "all finite nearest distances from both directions pooled; not a "
            "per-direction metric"
        ),
        "samplecounts": {
            "pcg_to_reference": pcg_meta["sample_count"],
            "reference_to_pcg": reference_meta["sample_count"],
            "total_queries": pcg_meta["sample_count"] + reference_meta["sample_count"],
        },
        "distances": combined_stats,
        "normalized_by_reference_total_tree_height": combined_normalized,
    }
    if combined_stats is None:
        combined_block["reason"] = "no finite nearest distances in either direction"
    elif combined_normalized is None:
        combined_block["normalization_note"] = (
            "reference total tree height unavailable or non-positive"
        )

    return {
        "label": label,
        "sample_limit_per_side": limit,
        "pcg_to_reference": _distance_block(
            pcg_name,
            reference_name,
            pcg_meta,
            pcg_to_reference,
            reference_height,
        ),
        "reference_to_pcg": _distance_block(
            reference_name,
            pcg_name,
            reference_meta,
            reference_to_pcg,
            reference_height,
        ),
        "bidirectional_combined": combined_block,
    }


def _object_record(role, evaluated, prepared, frame):
    record = {
        "role": role,
        "object_name": evaluated["object_name"],
        "mesh_name": evaluated["mesh_name"],
        "object_type": evaluated["object_type"],
        "modifier_count": evaluated["modifier_count"],
        "matrix_world": evaluated["matrix_world"],
        "coordinate_frame": (
            "evaluated_world"
            if frame == "world"
            else "evaluated_world_minus_placement_delta"
        ),
        "vertex_count": evaluated["vertex_count"],
        "edge_count": evaluated["edge_count"],
        "polygon_count": evaluated["polygon_count"],
        "triangle_count": evaluated["triangle_count"],
        "finite_coordinates": prepared["finite_coordinates"],
        "non_finite_vertex_count": prepared["non_finite_vertex_count"],
        "non_finite_triangle_count": prepared["non_finite_triangle_count"],
        "centroid": prepared["centroid"],
    }
    if frame == "world":
        record["bounds_world"] = prepared["bounds"]
    else:
        record["bounds_source_centred"] = prepared["bounds"]
    return record


def _counts(evaluated):
    return {
        "vertex_count": evaluated["vertex_count"],
        "edge_count": evaluated["edge_count"],
        "polygon_count": evaluated["polygon_count"],
        "triangle_count": evaluated["triangle_count"],
    }


def _topology_delta(pcg_counts, reference_counts):
    delta = {
        key: int(pcg_counts[key] - reference_counts[key])
        for key in pcg_counts
    }
    return {
        "pcg": pcg_counts,
        "reference": reference_counts,
        "delta_pcg_minus_reference": delta,
        "exact_equality_inferred": False,
    }


def _combined_height(*bounds_values):
    values = [value for value in bounds_values if value is not None]
    if not values:
        return None
    low = min(value["min"][2] for value in values)
    high = max(value["max"][2] for value in values)
    return float(high - low)


def _vec(array):
    return [float(value) for value in np.asarray(array, dtype=np.float64).reshape(3)]
