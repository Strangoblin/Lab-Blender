"""Bounded native-GN curve distribution draft for the formal plant integration.

Bounded module only: adds nodes to an existing ``pcg_plants.build.Graph`` and
returns socket values.  No handlers, no Python refresh, no file writes, no
blend saves, no Object/Collection reads, no world/host transform.

The crown is a swept volume around each valid open source spline.  Candidates
are stratified along the distal half, offset in the local transverse plane,
suppressed by a global minimum spacing, then filtered by a stable density
score.  All random identity is derived from source-local spline root/midpoint
coordinates plus the native sample rank, never from evaluated global Index.
"""
from __future__ import annotations

import math


EPS_LENGTH = 1e-7
MIN_COUNT = 12
MAX_COUNT = 240
MAX_CANDIDATES = 8192
DENSITY_MAX = 20.
COUNT_FACTOR = .7
GOLDEN_ANGLE = 2.39996323
JITTER = .35
SPACING_FACTOR = .45
PYTHON_NAMES = (
    "_sw", "_cmp", "_vec_scale", "_mix", "_unit", "_store", "_delete",
    "_set_position", "_random", "_euler_rotation", "_rotated_prototype_normal",
)


# ---------------------------------------------------------------------------
# small native helpers (only what the shared foliage helpers do not expose)
# ---------------------------------------------------------------------------

def _vmath(g, op, a, b=None, out="Vector"):
    node = g.node("ShaderNodeVectorMath", operation=op)
    g.put(node.inputs[0], a)
    if b is not None:
        g.put(node.inputs[1], b)
    return node.outputs[out]


def _cross(g, a, b):
    return _vmath(g, "CROSS_PRODUCT", a, b)


def _dot(g, a, b):
    return _vmath(g, "DOT_PRODUCT", a, b, out="Value")


def _vadd(g, a, b, c=None):
    node = g.node("ShaderNodeVectorMath", operation="ADD")
    g.put(node.inputs[0], a)
    g.put(node.inputs[1], b)
    if c is not None:
        return _vadd(g, node.outputs['Vector'], c)
    return node.outputs["Vector"]


def _store_at(g, geometry, name, value, kind="FLOAT", domain="POINT"):
    node = g.node("GeometryNodeStoreNamedAttribute", "Store " + name,
                  data_type=kind, domain=domain)
    g.put(node.inputs["Geometry"], geometry)
    node.inputs["Name"].default_value = name
    g.put(node.inputs["Value"], value)
    return node.outputs["Geometry"]


def _switch(g, kind, condition, false, true, label=None):
    node = g.node("GeometryNodeSwitch", label, input_type=kind)
    g.put(node.inputs["Switch"], condition)
    g.put(node.inputs["False"], false)
    g.put(node.inputs["True"], true)
    return node.outputs[0]


def _compare(g, kind, operation, a, b):
    node = g.node("FunctionNodeCompare", data_type=kind, operation=operation)
    expected = {"FLOAT": "NodeSocketFloat", "INT": "NodeSocketInt"}[kind]
    active = [s for s in node.inputs
              if s.name in ("A", "B") and s.bl_idname == expected]
    if len(active) != 2:
        active = [s for s in node.inputs if s.name in ("A", "B")][:2]
    g.put(active[0], a)
    g.put(active[1], b)
    return node.outputs[0]


def _boolean(g, operation, a, b=None):
    node = g.node("FunctionNodeBooleanMath", operation=operation)
    g.put(node.inputs[0], a)
    if b is not None:
        g.put(node.inputs[1], b)
    return node.outputs[0]


def _imath(g, operation, a, b):
    node = g.node("FunctionNodeIntegerMath", operation=operation)
    g.put(node.inputs[0], a)
    g.put(node.inputs[1], b)
    return node.outputs[0]


def _float_to_int(g, value, label):
    node = g.node("FunctionNodeFloatToInt", label, rounding_mode="ROUND")
    g.put(node.inputs[0], value)
    return node.outputs[0]


def _noise(g, vector, label):
    node = g.node("ShaderNodeTexWhiteNoise", label, noise_dimensions="3D")
    g.put(node.inputs["Vector"], vector)
    return node.outputs["Value"]


def _sample(g, curves, index, factor, value, kind, label):
    node = g.node("GeometryNodeSampleCurve", label, mode="FACTOR",
                  use_all_curves=False, data_type=kind)
    g.put(node.inputs["Curves"], curves)
    g.put(node.inputs["Curve Index"], index)
    g.put(node.inputs["Factor"], factor)
    g.put(node.inputs["Value"], value)
    return node.outputs["Value"]


def _curve_of_point(g, label):
    node = g.node("GeometryNodeCurveOfPoint", label)
    index = g.node("GeometryNodeInputIndex").outputs["Index"]
    g.put(node.inputs["Point Index"], index)
    return node.outputs["Curve Index"], node.outputs["Index in Curve"]


def _position(g):
    return g.node("GeometryNodeInputPosition").outputs["Position"]


def _tangent(g):
    return g.node("GeometryNodeInputTangent").outputs["Tangent"]


def _spline_length(g):
    return g.node("GeometryNodeSplineLength").outputs["Length"]


# ---------------------------------------------------------------------------
# public bounded API
# ---------------------------------------------------------------------------

def build_distribution(g, curve_real, seed, strength, density, scale,
                       prototypes, span, start, width, bias):
    """Add one native curve-distribution branch to ``g``.

    ``curve_real`` and ``prototypes`` are geometry sockets in SOURCE LOCAL
    space.  Returns ``(realized_mesh, candidate_anchors, instances)``.
    """
    from pcg_plants.formal.foliage import (
        _vec_scale, _mix, _unit, _store, _delete, _set_position, _random,
        _euler_rotation, _rotated_prototype_normal,
    )

    # --- 1. reject degenerate or cyclic splines individually -------------
    cyclic = g.node("GeometryNodeInputSplineCyclic",
                    "Spline cyclic flag").outputs["Cyclic"]
    length = _spline_length(g)
    positive = _compare(g, "FLOAT", "GREATER_THAN", length, EPS_LENGTH)
    invalid = _boolean(g, "OR", cyclic, _boolean(g, "NOT", positive))
    curve = _delete(g, curve_real, invalid, "CURVE")

    # Store spline identity and length on the original curve BEFORE resampling.
    spline = g.node("GeometryNodeInputIndex",
                    "Native spline index").outputs["Index"]
    curve = _store_at(g, curve, "pcgp_dist_spline", spline, "INT", "CURVE")
    curve = _store_at(g, curve, "pcgp_dist_length", length, "FLOAT", "CURVE")

    # --- 2. per-spline stratified count ----------------------------------
    radius = g.math("MULTIPLY", width, length)
    height = g.math("MULTIPLY", g.math("SUBTRACT", 1., start), length)
    asset_span = g.math("MAXIMUM", g.math("MULTIPLY", span, scale), .03)
    area = g.math("MULTIPLY", radius,
                  g.math("ADD", height, radius))
    raw = g.math("MULTIPLY",
                 g.math("DIVIDE",
                        g.math("MULTIPLY", 2 * math.pi, area),
                        g.math("MULTIPLY", asset_span, asset_span)),
                 COUNT_FACTOR)
    base = g.math("CEIL", g.math("MAXIMUM",
                                 g.math("MINIMUM", raw, MAX_COUNT),
                                 MIN_COUNT))
    # Density is a 0..20 multiplier: below 1 thins candidates probabilistically,
    # above 1 raises the candidate budget so extra clusters are actually generated.
    density_clamped = g.math("MAXIMUM", g.math("MINIMUM", density, DENSITY_MAX), 0.)
    density_mult = g.math("MAXIMUM", density_clamped, 1.)
    countf = g.math("MINIMUM",
                    g.math("CEIL", g.math("MULTIPLY", base, density_mult)),
                    MAX_CANDIDATES)
    count = _float_to_int(g, countf, "Per-spline safe count")
    curve = _store_at(g, curve, "pcgp_dist_count", count, "INT", "CURVE")

    # --- 3. resample to count, then rank + spline BEFORE point conversion -
    resample = g.node("GeometryNodeResampleCurve",
                      "Per-spline stratified resample")
    resample.inputs["Mode"].default_value = "Count"
    g.put(resample.inputs["Curve"], curve)
    g.put(resample.inputs["Count"], g.attr("pcgp_dist_count", "INT"))
    sampled_curve = resample.outputs["Curve"]
    spline_pt, index_in_curve = _curve_of_point(
        g, "Rank index inside the resampled spline")
    rank = g.math("DIVIDE",
                  g.math("ADD", index_in_curve, .5),
                  g.math("ADD", g.attr("pcgp_dist_count", "INT"), 0.))
    sampled_curve = _store_at(g, sampled_curve, "pcgp_dist_rank", rank)
    sampled_curve = _store_at(g, sampled_curve, "pcgp_dist_spline",
                              spline_pt, "INT")

    # --- 4. curves -> points, keeping the per-spline count ---------------
    to_points = g.node("GeometryNodeCurveToPoints",
                       "One candidate seed per stratified slot")
    to_points.mode = "EVALUATED"
    g.put(to_points.inputs["Curve"], sampled_curve)
    points = to_points.outputs["Points"]

    # Curve topology fields are captured BEFORE conversion to a PointCloud.
    spline_pt = g.attr('pcgp_dist_spline', 'INT')
    count_pt = g.attr("pcgp_dist_count", "INT")
    rank = g.attr('pcgp_dist_rank')
    index_in_curve = _float_to_int(g, g.math('SUBTRACT', g.math('MULTIPLY', rank, count_pt), .5), 'Captured stratified slot index')

    # --- 5. stable identity from source-local root/midpoint + rank -------
    centerline = _position(g)
    tangent_field = _tangent(g)
    curve_length = g.attr("pcgp_dist_length")
    rank_vec = g.combine(g.math("MULTIPLY", rank, 911.),
                         g.math("MULTIPLY", rank, 613.),
                         g.math("MULTIPLY", rank, 397.))
    root = _sample(g, curve, spline_pt, 0., centerline, "FLOAT_VECTOR",
                   "Source spline root")
    mid = _sample(g, curve, spline_pt, .5, centerline, "FLOAT_VECTOR",
                  "Source spline midpoint")
    hash_vec = _vadd(g, _vec_scale(g, root, 23.17),
                     _vec_scale(g, mid, 11.71), rank_vec)
    hash_vec2 = _vadd(g, _vec_scale(g, root, 7.31),
                      _vec_scale(g, mid, 29.53),
                      g.combine(g.math("MULTIPLY", rank, 157.),
                                g.math("MULTIPLY", rank, 283.),
                                g.math("MULTIPLY", rank, 431.)))
    hash = g.math("ADD",
                  g.math("MULTIPLY", _noise(g, hash_vec, "Root hash A"), .63),
                  g.math("MULTIPLY", _noise(g, hash_vec2, "Root hash B"), .37))
    base_identity = _float_to_int(g,
                                  g.math("FLOOR", g.math("MULTIPLY", hash, 16000000.)),
                                  "Root hash integer")
    identity = _imath(g, "ADD", base_identity,
                      _imath(g, "MULTIPLY", index_in_curve, 7919))

    cluster_vec = _vadd(g, _vec_scale(g, root, 911.7),
                        g.combine(g.math("MULTIPLY", curve_length, 57.),
                                  g.math("MULTIPLY", curve_length, 31.),
                                  g.math("MULTIPLY", curve_length, 13.)))
    cluster_id = _float_to_int(g,
                               g.math("FLOOR", g.math("MULTIPLY",
                                                      _noise(g, cluster_vec,
                                                             "Spline cluster hash"),
                                                      900000.)),
                               "Cluster hash integer")

    # --- 6. longitudinal arc, always middle-to-tip -----------------------
    jitter = _random(g, identity, seed, -JITTER, JITTER, 71)
    jitter_term = g.math("DIVIDE",
                         g.math("MULTIPLY", jitter, strength),
                         g.math("ADD", count_pt, 0.))
    u = g.math("ADD", start,
               g.math("MULTIPLY",
                      g.math("SUBTRACT", 1., start),
                      g.math("MAXIMUM",
                             g.math("MINIMUM",
                                    g.math("ADD", rank, jitter_term), 1.),
                             0.)))
    points = _store_at(g, points, "pcgp_dist_u", u)

    center = _sample(g, curve, spline_pt, u, centerline, "FLOAT_VECTOR",
                     "Actual arc crown center")
    tangent = _unit(g, _sample(g, curve, spline_pt, u, tangent_field,
                               "FLOAT_VECTOR", "Actual arc tangent"))

    # --- 7. phyllotaxis transverse offset inside the swept envelope -----
    phase = _random(g, identity, seed, 0., 2 * math.pi, 73)
    angle = g.math("ADD",
                   g.math("MULTIPLY", index_in_curve, GOLDEN_ANGLE),
                   g.math("MULTIPLY", phase, strength))
    fixed_radial = _random(g, identity, 0, 0., 1., 75)
    seeded_radial = _random(g, identity, seed, 0., 1., 75)
    radial_draw = g.math("SQRT", _mix(g, fixed_radial, seeded_radial, strength))
    envelope = g.math("SQRT", g.math("MAXIMUM",
                                     g.math("SUBTRACT",
                                            1.,
                                            g.math("MULTIPLY",
                                                   g.math("SUBTRACT",
                                                          g.math("MULTIPLY", 2., rank),
                                                          1.),
                                                   g.math("SUBTRACT",
                                                          g.math("MULTIPLY", 2., rank),
                                                          1.))),
                                     .15))
    crown_radius = g.math("MULTIPLY",
                          g.math("MULTIPLY",
                                 g.math("MULTIPLY", width, curve_length),
                                 envelope),
                          radial_draw)

    # Robust transverse basis for vertical/antiparallel tangents.
    tangent_xyz = g.node('ShaderNodeSeparateXYZ', 'Tangent Z')
    g.put(tangent_xyz.inputs['Vector'], tangent)
    tz = tangent_xyz.outputs['Z']
    near_vertical = _compare(g, "FLOAT", "LESS_THAN",
                             g.math("ABSOLUTE", tz), .9)
    fallback = _switch(g, "VECTOR", near_vertical, (1., 0., 0.), (0., 0., 1.),
                       "Robust fallback axis")
    basis_u = _unit(g, _cross(g, tangent, fallback))
    basis_v = _unit(g, _cross(g, tangent, basis_u))
    cos_a = g.math("COSINE", angle)
    sin_a = g.math("SINE", angle)
    radial_dir = _unit(g, _vadd(g, _vec_scale(g, basis_u, cos_a),
                                _vec_scale(g, basis_v, sin_a)))
    position = _vadd(g, center, _vec_scale(g, radial_dir, crown_radius))
    points = _set_position(g, points, position)

    # Candidate anchors carry the pre-density candidate set.
    random_amount = g.math("MULTIPLY",
                           strength,
                           g.math("DIVIDE",
                                  g.math("ADD",
                                         g.math("ADD",
                                                g.math("ABSOLUTE", jitter),
                                                g.math("ABSOLUTE", phase)),
                                         g.math("ABSOLUTE",
                                                g.math("SUBTRACT", seeded_radial,
                                                       fixed_radial))),
                                  3.))
    points = _store_at(g, points, "pcgp_anchor_id", identity, "INT")
    points = _store_at(g, points, "pcgp_cluster_id", cluster_id, "INT")
    points = _store_at(g, points, "pcgp_spline", spline_pt, "INT")
    points = _store_at(g, points, "pcgp_current_anchor", position,
                       "FLOAT_VECTOR")
    points = _store_at(g, points, "pcgp_current_tangent", tangent,
                       "FLOAT_VECTOR")
    points = _store_at(g, points, "pcgp_current_arc", u)
    points = _store_at(g, points, "pcgp_random", random_amount)
    points = _store_at(g, points, 'pcgp_current_center', center, 'FLOAT_VECTOR')
    points = _store_at(g, points, 'pcgp_candidate_radius', crown_radius)

    # --- 8. global minimum-spacing suppression ---------------------------
    vertices = g.node("GeometryNodePointsToVertices",
                      "Spacing domain vertices")
    g.put(vertices.inputs["Points"], points)
    merge = g.node("GeometryNodeMergeByDistance",
                   "Global minimum spacing, no reference data")
    g.put(merge.inputs["Geometry"], vertices.outputs["Mesh"])
    # Spacing shrinks with sqrt(density>1) so the merge does not erase requested
    # extra candidates; density<=1 keeps the original spacing exactly.
    g.put(merge.inputs["Distance"],
          g.math("DIVIDE",
                 g.math("MULTIPLY", asset_span, SPACING_FACTOR),
                 g.math("SQRT", density_mult)))
    spaced = g.node("GeometryNodeMeshToPoints",
                    "Spacing survives as candidate points", mode="VERTICES")
    g.put(spaced.inputs["Mesh"], merge.outputs["Geometry"])
    spaced = spaced.outputs["Points"]
    # Direction and actual location survive the merge; normalize again.
    spaced = _set_position(g, spaced, _position(g))
    spaced = _store_at(g, spaced, "pcgp_current_anchor", _position(g),
                       "FLOAT_VECTOR")
    spaced = _store_at(g, spaced, "pcgp_current_tangent",
                       _unit(g, g.attr("pcgp_current_tangent", "FLOAT_VECTOR")),
                       "FLOAT_VECTOR")
    identity = g.attr('pcgp_anchor_id', 'INT')
    tangent = _unit(g, g.attr('pcgp_current_tangent', 'FLOAT_VECTOR'))
    radial_dir = _unit(g, g.vector('SUBTRACT', _position(g), g.attr('pcgp_current_center', 'FLOAT_VECTOR')))

    # --- 9. density occupancy from a stable per-ID score -----------------
    fixed_score = _random(g, identity, 0, 0., .999999, 81)
    seeded_score = _random(g, identity, seed, 0., .999999, 81)
    score = _mix(g, fixed_score, seeded_score, strength)
    occupancy = g.math("MINIMUM", density_clamped, 1.)
    keep = _compare(g, "FLOAT", "LESS_THAN", score, occupancy)

    # --- 10. scale, variant, orientation ---------------------------------
    fixed_scale = _random(g, identity, 0, .85, 1.15, 83)
    seeded_scale = _random(g, identity, seed, .85, 1.15, 83)
    applied_scale = _mix(g, fixed_scale, seeded_scale, strength)
    total_scale = g.math("MULTIPLY", applied_scale, scale)
    scale_vec = g.combine(total_scale, total_scale, total_scale)

    fixed_roll = _random(g, identity, 0, -.3, .3, 85)
    seeded_roll = _random(g, identity, seed, -.3, .3, 85)
    roll = _mix(g, fixed_roll, seeded_roll, strength)
    forward = _unit(g, _vadd(
        g,
        _vec_scale(g, radial_dir, g.math("SUBTRACT", 1., bias)),
        _vec_scale(g, tangent, bias),
        (0., 0., .2)))
    align = g.node("FunctionNodeAlignRotationToVector",
                   "Canonical +Z aligned to the swept forward", axis="Z")
    g.put(align.inputs["Vector"], forward)
    twist = g.node('FunctionNodeRotateRotation', 'Roll around canonical growth direction', rotation_space='LOCAL')
    g.put(twist.inputs['Rotation'], align.outputs['Rotation'])
    g.put(twist.inputs['Rotate By'], _euler_rotation(g, g.combine(0., 0., roll)))
    rotation_to_euler = g.node("FunctionNodeRotationToEuler",
                               "Same Euler stored and instanced")
    g.put(rotation_to_euler.inputs["Rotation"], twist.outputs["Rotation"])
    euler = rotation_to_euler.outputs['Euler']
    rotation = _euler_rotation(g, euler)
    spaced = _store_at(g, spaced, 'pcgp_forward', forward, 'FLOAT_VECTOR')
    spaced = _store_at(g, spaced, 'pcgp_instance_euler', euler, 'FLOAT_VECTOR')
    anchors = spaced
    occupied = _delete(g, spaced, _boolean(g, 'NOT', keep))

    domain_size = g.node("GeometryNodeAttributeDomainSize",
                         "Canonical prototype instance count",
                         component="INSTANCES")
    g.put(domain_size.inputs["Geometry"], prototypes)
    last = _imath(g, "MAXIMUM", 0,
                  _imath(g, "SUBTRACT",
                         domain_size.outputs["Instance Count"], 1))
    fixed_variant = _random(g, identity, 0, 0, last, 51, "INT")
    seeded_variant = _random(g, identity, seed, 0, last, 51, "INT")
    variant = _switch(g, "INT",
                      _compare(g, "FLOAT", "GREATER_THAN", strength, 0.),
                      fixed_variant, seeded_variant, "Seed-controlled variant")

    instance = g.node("GeometryNodeInstanceOnPoints",
                      "Original canonical group instances")
    g.put(instance.inputs["Points"], occupied)
    g.put(instance.inputs["Instance"], prototypes)
    instance.inputs["Pick Instance"].default_value = True
    g.put(instance.inputs["Instance Index"], variant)
    g.put(instance.inputs["Rotation"], rotation)
    g.put(instance.inputs["Scale"], scale_vec)
    instances = instance.outputs["Instances"]

    # --- 11. explicit realization, same Euler for proxy normals ----------
    realize = g.node("GeometryNodeRealizeInstances",
                     "Explicit source-local realization")
    g.put(realize.inputs["Geometry"], instances)
    realize.inputs["Realize All"].default_value = True
    realized = _store(g, realize.outputs["Geometry"], "pcgp_leaf_normal",
                      _rotated_prototype_normal(g), "FLOAT_VECTOR")
    return realized, anchors, instances
