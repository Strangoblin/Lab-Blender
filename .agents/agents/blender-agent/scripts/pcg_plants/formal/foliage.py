"""Native-GN foliage assembly draft for the formal plant integration.

Bounded implementation only: builds a new shared ``GeometryNodeTree``.  No
handlers, no Python refresh, no file writes, no blend saves.

Binding mode 0 samples the program's current source-u field, mode 1 samples the
current real arc (SplineParameter Factor), mode 2 ignores bound anchors and
builds stable candidates from every valid source spline.  All transport happens
in source-local space; one full source matrix and inverse host matrix boundary
is applied at the end.  Normals are re-encoded with the normal matrix, never as
positions.
"""
from __future__ import annotations

import bpy

from pcg_plants.build import Graph
from pcg_plants.experiments.unified_curves.engine import _transport_group


INPUTS = (
    ("Curve", "NodeSocketObject", None),
    ("Bound Anchors", "NodeSocketObject", None),
    ("Prototypes", "NodeSocketCollection", None),
    ("Foliage Seed", "NodeSocketInt", 7),
    ("Foliage Strength", "NodeSocketFloat", 0.),
    ("Density", "NodeSocketFloat", 1.),
    ("Scale", "NodeSocketFloat", 1.),
    ("Material", "NodeSocketMaterial", None),
    ("Carrier Material", "NodeSocketMaterial", None),
    ("Anchor Material", "NodeSocketMaterial", None),
    ("Smooth Normal", "NodeSocketBool", True),
    ("Normal Scale", "NodeSocketFloat", 1.),
    ("Binding Mode", "NodeSocketInt", 0),
    ("Debug View", "NodeSocketInt", 0),
    ('Crown Start', 'NodeSocketFloat', .45),
    ('Crown Width', 'NodeSocketFloat', .24),
    ('Direction Bias', 'NodeSocketFloat', .3),
    ('Prototype Span', 'NodeSocketFloat', .2),
)

RANGES = {
    "Foliage Strength": (0., 1.),
    "Density": (0., 20.),
    "Scale": (.1, 4.),
    "Binding Mode": (0, 2),
    "Debug View": (0, 5),
    'Crown Start': (0., .9),
    'Crown Width': (.03, .6),
    'Direction Bias': (0., 1.),
    'Prototype Span': (.01, 10.),
}

EPS = 1e-12


def _sw(g, condition, false, true, kind="FLOAT"):
    node = g.node("GeometryNodeSwitch", input_type=kind)
    g.put(node.inputs["Switch"], condition)
    g.put(node.inputs["False"], false)
    g.put(node.inputs["True"], true)
    return node.outputs[0]


def _cmp(g, a, b, epsilon=.5):
    node = g.node("ShaderNodeMath", operation="COMPARE")
    g.put(node.inputs[0], a)
    g.put(node.inputs[1], b)
    node.inputs[2].default_value = epsilon
    return node.outputs[0]


def _vec_scale(g, vector, scalar):
    return g.vector("MULTIPLY", vector, g.combine(scalar, scalar, scalar))


def _mix(g, a, b, factor):
    return g.math("ADD", a, g.math("MULTIPLY", factor, g.math("SUBTRACT", b, a)))


def _unit(g, vector):
    node = g.node("ShaderNodeVectorMath", operation="NORMALIZE")
    g.put(node.inputs[0], vector)
    return node.outputs["Vector"]


def _sep(g, vector, axis):
    node = g.node("ShaderNodeSeparateXYZ")
    g.put(node.inputs[0], vector)
    return node.outputs[axis]


def _store(g, geo, name, value, kind="FLOAT"):
    node = g.node("GeometryNodeStoreNamedAttribute", "Store " + name,
                  data_type=kind, domain="POINT")
    g.put(node.inputs["Geometry"], geo)
    node.inputs["Name"].default_value = name
    g.put(node.inputs["Value"], value)
    return node.outputs["Geometry"]


def _delete(g, geo, selection, domain="POINT"):
    node = g.node("GeometryNodeDeleteGeometry", "Stable removal",
                  domain=domain, mode="ALL")
    g.put(node.inputs["Geometry"], geo)
    g.put(node.inputs["Selection"], selection)
    return node.outputs["Geometry"]


def _set_position(g, geo, position):
    node = g.node("GeometryNodeSetPosition")
    g.put(node.inputs["Geometry"], geo)
    g.put(node.inputs["Position"], position)
    return node.outputs["Geometry"]


def _offset(g, geo, offset):
    node = g.node("GeometryNodeSetPosition")
    g.put(node.inputs["Geometry"], geo)
    g.put(node.inputs["Offset"], offset)
    return node.outputs["Geometry"]


def _transform(g, geo, matrix, label=None):
    node = g.node("GeometryNodeTransform", label)
    node.inputs["Mode"].default_value = "Matrix"
    g.put(node.inputs["Geometry"], geo)
    g.put(node.inputs["Transform"], matrix)
    return node.outputs["Geometry"]


def _sample_curve(g, curve, index, factor, value, kind, label):
    node = g.node("GeometryNodeSampleCurve", label, mode="FACTOR",
                  use_all_curves=False, data_type=kind)
    g.put(node.inputs["Curves"], curve)
    g.put(node.inputs["Curve Index"], index)
    g.put(node.inputs["Factor"], factor)
    g.put(node.inputs["Value"], value)
    return node.outputs["Value"]


def _random(g, identity, seed, low, high, salt, kind="FLOAT"):
    node = g.node("FunctionNodeRandomValue", "Stable draw " + str(salt),
                  data_type=kind)
    socket_type = 'INT' if kind == 'INT' else 'VALUE'
    g.put(next(s for s in node.inputs if s.name == "Min" and s.type == socket_type), low)
    g.put(next(s for s in node.inputs if s.name == "Max" and s.type == socket_type), high)
    g.put(node.inputs["ID"], identity)
    g.put(node.inputs["Seed"], g.math("ADD", seed, salt))
    return next(s for s in node.outputs if s.name == "Value" and s.type == socket_type)


def _euler_rotation(g, euler):
    node = g.node("FunctionNodeEulerToRotation")
    g.put(node.inputs["Euler"], euler)
    return node.outputs["Rotation"]


def _object_info(g, source, label):
    node = g.node("GeometryNodeObjectInfo", label, transform_space="ORIGINAL")
    g.put(node.inputs["Object"], source)
    node.inputs["As Instance"].default_value = False
    return node


def _empty_mesh(g):
    return g.node("GeometryNodeJoinGeometry", "Guarded empty output").outputs["Geometry"]


def _join(g, *geometries):
    node = g.node("GeometryNodeJoinGeometry", "Join geometry")
    for geometry in geometries:
        g.put(node.inputs[0], geometry)
    return node.outputs["Geometry"]


def _guard(g, geometry, valid, empty):
    return _sw(g, valid, empty, geometry, "GEOMETRY")


def _matrix_nodes(g, source_object, self_object):
    source = _object_info(g, source_object, "Source transform only")
    host = _object_info(g, self_object, "Host transform only")
    m_source = source.outputs["Transform"]
    m_host = host.outputs["Transform"]
    inv_source = g.node("FunctionNodeInvertMatrix", "Source inverse")
    g.put(inv_source.inputs["Matrix"], m_source)
    inv_host = g.node("FunctionNodeInvertMatrix", "Host inverse")
    g.put(inv_host.inputs["Matrix"], m_host)
    to_host = g.node("FunctionNodeMatrixMultiply", "Source local to host local")
    g.put(to_host.inputs["Matrix"], inv_host.outputs["Matrix"])
    g.put(to_host.inputs["Matrix_001"], m_source)
    det_source = g.node("FunctionNodeMatrixDeterminant", "Source determinant")
    g.put(det_source.inputs["Matrix"], m_source)
    det_host = g.node("FunctionNodeMatrixDeterminant", "Host determinant")
    g.put(det_host.inputs["Matrix"], m_host)
    source_ok = g.math("GREATER_THAN",
                       g.math("ABSOLUTE", det_source.outputs["Determinant"]), EPS)
    host_ok = g.math("GREATER_THAN",
                     g.math("ABSOLUTE", det_host.outputs["Determinant"]), EPS)
    valid = g.math("MULTIPLY",
                   g.math("MULTIPLY", source_ok, host_ok),
                   g.math("MULTIPLY", inv_source.outputs["Invertible"],
                          inv_host.outputs["Invertible"]))
    n_source_inv_t = g.node("FunctionNodeTransposeMatrix",
                            "Transpose inverse source")
    g.put(n_source_inv_t.inputs["Matrix"], inv_source.outputs["Matrix"])
    n_host_t = g.node("FunctionNodeTransposeMatrix", "Transpose host")
    g.put(n_host_t.inputs["Matrix"], m_host)
    normal_matrix = g.node("FunctionNodeMatrixMultiply",
                           "Host-local normal matrix")
    g.put(normal_matrix.inputs["Matrix"], n_host_t.outputs["Matrix"])
    g.put(normal_matrix.inputs["Matrix_001"], n_source_inv_t.outputs["Matrix"])
    return {
        "m_source": m_source,
        "m_host": m_host,
        "to_host": to_host.outputs["Matrix"],
        "normal_matrix": normal_matrix.outputs["Matrix"],
        "valid": valid,
    }


def _curve_read(g, curve_object, mode):
    real = g.node("GeometryNodeRealizeInstances", "Realize source")
    g.put(real.inputs["Geometry"],
          _object_info(g, curve_object, "Curve original").outputs["Geometry"])
    parts = g.node("GeometryNodeSeparateComponents", "Curve component only")
    g.put(parts.inputs["Geometry"], real.outputs["Geometry"])
    curve = parts.outputs["Curve"]

    tangent = g.node("GeometryNodeInputTangent",
                     "Native curve tangent").outputs["Tangent"]
    radius = g.node("GeometryNodeInputRadius",
                    "Native radius before transforms").outputs["Radius"]
    arc = g.node("GeometryNodeSplineParameter").outputs["Factor"]
    length = g.node("GeometryNodeSplineLength").outputs["Length"]
    position = g.node("GeometryNodeInputPosition").outputs["Position"]
    axis_float = g.math("ADD", g.attr("pgx_axis", "INT"), 0.)

    geo = _store(g, curve, "pgx_real_pos", position, "FLOAT_VECTOR")
    geo = _store(g, geo, "pgx_real_tan", tangent, "FLOAT_VECTOR")
    geo = _store(g, geo, "pgx_real_arc", arc)
    geo = _store(g, geo, "pgx_real_len", length)
    geo = _store(g, geo, "pgx_real_radius", radius)
    geo = _store(g, geo, "pgx_real_axis", axis_float)
    source_u = g.attr("pgx_source_u")
    geo = _store(g, geo, "pgx_param", _sw(g, _cmp(g, mode, 0.), arc, source_u))
    param_line = _set_position(g, geo, g.combine(g.attr("pgx_param"), 0., 0.))
    return {"real": curve, "param": param_line}


def _bound_anchors(g, anchors_object, curve_param, curve_real, mode, seed, strength, start):
    data = _object_info(g, anchors_object, "Anchor original")
    anchor_geo = data.outputs["Geometry"]
    spline = g.attr("pcgp_spline", "INT")
    factor = g.attr("pcgp_source_u")

    position = _sample_curve(g, curve_param, spline, factor,
                             g.attr("pgx_real_pos", "FLOAT_VECTOR"),
                             "FLOAT_VECTOR", "Sample real centerline position")
    tangent = _sample_curve(g, curve_param, spline, factor,
                            g.attr("pgx_real_tan", "FLOAT_VECTOR"),
                            "FLOAT_VECTOR", "Sample real tangent")
    arc = _sample_curve(g, curve_param, spline, factor,
                        g.attr("pgx_real_arc"), "FLOAT", "Sample real arc")
    length = _sample_curve(g, curve_param, spline, factor,
                           g.attr("pgx_real_len"), "FLOAT",
                           "Sample current spline length")
    axis = _sample_curve(g, curve_param, spline, factor,
                         g.attr("pgx_real_axis"), "FLOAT", "Sample axis")
    # Keep the original binding arc separate from the procedural placement arc.
    # Apply remaps the former, so an active random distribution is not applied twice.
    binding_arc = arc
    rank = g.attr('pcgp_distribution_rank')
    slots = g.math('MAXIMUM', g.attr('pcgp_distribution_count', 'INT'), 1.)
    jitter = _random(g, g.attr('pcgp_anchor_id', 'INT'), seed, -.35, .35, 1121)
    target_rank = g.math('MINIMUM', .999, g.math('MAXIMUM', .001,
        g.math('ADD', rank, g.math('DIVIDE', g.math('MULTIPLY', jitter, strength), slots))))
    target_arc = g.math('ADD', start, g.math('MULTIPLY', g.math('SUBTRACT', 1., start), target_rank))
    placement_arc = _mix(g, binding_arc, target_arc, strength)
    moved_position = _sample_curve(g, curve_real, spline, placement_arc,
                                  g.node('GeometryNodeInputPosition').outputs['Position'], 'FLOAT_VECTOR', 'Procedural crown arc position')
    moved_tangent = _sample_curve(g, curve_real, spline, placement_arc,
                                 g.node('GeometryNodeInputTangent').outputs['Tangent'], 'FLOAT_VECTOR', 'Procedural crown arc tangent')
    active = g.math('GREATER_THAN', strength, 0.)
    position = _sw(g, active, position, moved_position, 'VECTOR')
    tangent = _sw(g, active, tangent, moved_tangent, 'VECTOR')
    arc = _sw(g, active, binding_arc, placement_arc)

    u_ok = g.math("MULTIPLY",
                  g.math("GREATER_THAN", factor, -1e-7),
                  g.math("LESS_THAN", factor, 1.0000001))
    size = g.node('GeometryNodeAttributeDomainSize', component='CURVE')
    g.put(size.inputs['Geometry'], curve_param)
    spline_ok = g.math('MULTIPLY', g.math("GREATER_THAN", spline, -.5),
                       g.math('LESS_THAN', spline, size.outputs['Spline Count']))
    length_ok = g.math("GREATER_THAN", length, 1e-7)
    axis_ok = g.math("LESS_THAN",
                     g.math("ABSOLUTE",
                            g.math("SUBTRACT", axis,
                                   g.attr("pcgp_axis", "INT"))), .5)
    ordinary = g.math("MULTIPLY",
                      g.math("MULTIPLY", u_ok, spline_ok), length_ok)
    mode0 = _cmp(g, mode, 0.)
    valid = g.math("MULTIPLY", ordinary, _sw(g, mode0, 1., axis_ok))

    anchor_geo = _delete(g, anchor_geo, g.math("LESS_THAN", valid, .5))
    anchor_geo = _store(g, anchor_geo, "pcgp_current_anchor", position,
                        "FLOAT_VECTOR")
    anchor_geo = _store(g, anchor_geo, "pcgp_current_tangent", tangent,
                        "FLOAT_VECTOR")
    anchor_geo = _store(g, anchor_geo, "pcgp_current_arc", arc)
    anchor_geo = _store(g, anchor_geo, "pcgp_current_length", length)
    anchor_geo = _store(g, anchor_geo, 'pcgp_binding_arc', binding_arc)
    return anchor_geo


def _bound_assembly(g, anchors, seed, strength, density, scale, prototypes, width, bias):
    cluster = g.attr("pcgp_cluster_id", "INT")
    shift_r = [_random(g, cluster, seed, -1., 1., salt) for salt in (11, 12, 13)]
    identity = g.attr('pcgp_anchor_id', 'INT')
    rank = g.attr('pcgp_distribution_rank')
    count = g.attr('pcgp_distribution_count', 'INT')
    phase = g.math('MULTIPLY', strength, _random(g, identity, seed, -3.14159, 3.14159, 1131))
    angle = g.math('ADD', g.math('MULTIPLY', g.math('MULTIPLY', rank, count), 2.39996323), phase)
    tangent = _unit(g, g.attr('pcgp_rest_tangent', 'FLOAT_VECTOR'))
    cross = g.vector('CROSS_PRODUCT', tangent, (0., 0., 1.))
    magnitude = g.node('ShaderNodeVectorMath', operation='LENGTH'); g.put(magnitude.inputs[0], cross)
    cross = _sw(g, g.math('LESS_THAN', magnitude.outputs['Value'], .001), cross,
                g.vector('CROSS_PRODUCT', tangent, (1., 0., 0.)), 'VECTOR')
    side = _unit(g, cross)
    other = _unit(g, g.vector('CROSS_PRODUCT', tangent, side))
    outward = g.vector('ADD', _vec_scale(g, side, g.math('COSINE', angle)), _vec_scale(g, other, g.math('SINE', angle)))
    radial = _mix(g, _random(g, identity, 0, .05, 1., 1137), _random(g, identity, seed, .05, 1., 1137), strength)
    centered = g.math('SUBTRACT', g.math('MULTIPLY', rank, 2.), 1.)
    envelope = g.math('SQRT', g.math('MAXIMUM', .15, g.math('SUBTRACT', 1., g.math('MULTIPLY', centered, centered))))
    radius = g.math('MULTIPLY', g.math('MULTIPLY', width, g.attr('pcgp_rest_length')),
                    g.math('MULTIPLY', envelope, g.math('SQRT', radial)))
    target = g.vector('ADD', g.attr('pcgp_rest_anchor', 'FLOAT_VECTOR'), _vec_scale(g, outward, radius))
    original = g.node('GeometryNodeInputPosition').outputs['Position']
    root = g.vector('ADD', original, _vec_scale(g, g.vector('SUBTRACT', target, original), strength))
    direction = _unit(g, g.vector('ADD', g.vector('ADD', _vec_scale(g, outward, g.math('SUBTRACT', 1., bias)), _vec_scale(g, tangent, bias)), (0., 0., .2)))
    anchors = _store(g, anchors, 'pcgp_target_direction', direction, 'FLOAT_VECTOR')
    anchors = _store(g, anchors, 'pcgp_orientation_strength', strength)
    anchors = _store(g, anchors, 'pcgp_instance_root', root, 'FLOAT_VECTOR')
    euler = g.attr('pcgp_rest_rotation', 'FLOAT_VECTOR')
    rotation = _euler_rotation(g, euler)

    random_scale = _random(g, cluster, seed, .8, 1.2, 31)
    applied_scale = _mix(g, 1., random_scale, strength)
    total_scale = g.math("MULTIPLY",
                         g.math("MULTIPLY", g.attr("pcgp_base_scale"), scale),
                         applied_scale)
    scale_vec = g.combine(total_scale, total_scale, total_scale)

    anchor_id = g.attr("pcgp_anchor_id", "INT")
    fixed = _random(g, anchor_id, 0, 0., 1., 41)
    seeded = _random(g, anchor_id, seed, 0., 1., 41)
    score = _mix(g, fixed, seeded, strength)
    keep = g.math("LESS_THAN", score, density)

    points = _set_position(g, anchors, g.attr('pcgp_instance_root', 'FLOAT_VECTOR'))
    points = _delete(g, points, g.math("SUBTRACT", 1., keep))

    points = _store(g, points, 'pcgp_instance_euler', euler, 'FLOAT_VECTOR')
    prototype_instances = prototypes

    instance = g.node("GeometryNodeInstanceOnPoints", "Bound foliage instances")
    g.put(instance.inputs["Points"], points)
    g.put(instance.inputs["Instance"], prototype_instances)
    instance.inputs["Pick Instance"].default_value = True
    g.put(instance.inputs["Instance Index"], g.attr("pcgp_variant", "INT"))
    g.put(instance.inputs["Rotation"], rotation)
    g.put(instance.inputs["Scale"], scale_vec)

    magnitude = g.math("DIVIDE",
                       g.math("ADD",
                              g.math("ADD", g.math("ABSOLUTE", shift_r[0]),
                                     g.math("ABSOLUTE", shift_r[1])),
                              g.math("ABSOLUTE", shift_r[2])), 3.)
    random_amount = g.math("MULTIPLY", strength, magnitude)
    anchors_out = _store(g, anchors, "pcgp_random", random_amount)
    display = g.group(_transport_group(), 'Crown volume root follows sampled tangent')
    g.put(display.inputs['Vector'], _vec_scale(g, g.vector('SUBTRACT', root, g.attr('pcgp_rest_anchor', 'FLOAT_VECTOR')),
        g.math('DIVIDE', g.attr('pcgp_current_length'), g.math('MAXIMUM', g.attr('pcgp_rest_length'), 1e-6))))
    g.put(display.inputs['Source Tangent'], g.attr('pcgp_rest_tangent', 'FLOAT_VECTOR'))
    g.put(display.inputs['Target Tangent'], g.attr('pcgp_current_tangent', 'FLOAT_VECTOR'))
    anchors_out = _store(g, anchors_out, 'pcgp_display_anchor', g.vector('ADD', display.outputs['Vector'], g.attr('pcgp_current_anchor', 'FLOAT_VECTOR')), 'FLOAT_VECTOR')
    return anchors_out, keep, instance.outputs["Instances"]


def _prototype_instances(g, collection):
    """One packed source mesh, split into the exact coherent original groups."""
    library = g.node('GeometryNodeCollectionInfo', 'Packed original leaf assets', transform_space='ORIGINAL')
    g.put(library.inputs['Collection'], collection)
    library.inputs['Separate Children'].default_value = True
    library.inputs['Reset Children'].default_value = True
    realized = g.node('GeometryNodeRealizeInstances', 'Read packed source mesh')
    g.put(realized.inputs['Geometry'], library.outputs['Instances'])
    def ordered_instances(geometry, label):
        split = g.node('GeometryNodeSplitToInstances', label, domain='POINT')
        g.put(split.inputs['Geometry'], geometry)
        g.put(split.inputs['Group ID'], g.attr('pcgp_prototype_index', 'INT'))
        ordered = g.node('GeometryNodeSortElements', 'Dense explicit group ordering', domain='INSTANCE')
        g.put(ordered.inputs['Geometry'], split.outputs['Instances'])
        g.put(ordered.inputs['Sort Weight'], split.outputs['Group ID'])
        return ordered.outputs['Geometry']
    original = ordered_instances(realized.outputs['Geometry'], 'Original coherent groups')
    def canonical_vector(vector):
        rotate = g.node('ShaderNodeVectorRotate', 'Original group frame to canonical +Z', rotation_type='EULER_XYZ', invert=True)
        g.put(rotate.inputs['Vector'], vector)
        g.put(rotate.inputs['Rotation'], g.attr('pcgp_prototype_frame', 'FLOAT_VECTOR'))
        return rotate.outputs['Vector']
    canonical = _set_position(g, realized.outputs['Geometry'], canonical_vector(g.node('GeometryNodeInputPosition').outputs['Position']))
    canonical = _store(g, canonical, 'pcgp_prototype_normal', canonical_vector(g.attr('pcgp_prototype_normal', 'FLOAT_VECTOR')), 'FLOAT_VECTOR')
    return original, ordered_instances(canonical, 'Canonical original groups for procedural placement')


def _generic_assembly(g, curve_real, seed, strength, density, scale, prototypes):
    resample = g.node("GeometryNodeResampleCurve", "Ten source-local samples")
    resample.inputs["Mode"].default_value = "Count"
    g.put(resample.inputs["Curve"], curve_real)
    resample.inputs["Count"].default_value = 10
    curve = resample.outputs["Curve"]

    position = g.node("GeometryNodeInputPosition").outputs["Position"]
    tangent = g.node("GeometryNodeInputTangent").outputs["Tangent"]
    radius = g.node("GeometryNodeInputRadius",
                    "Current real radius").outputs["Radius"]
    arc = g.node("GeometryNodeSplineParameter").outputs["Factor"]
    curve_of_point = g.node("GeometryNodeCurveOfPoint")
    g.put(curve_of_point.inputs["Point Index"],
          g.node("GeometryNodeInputIndex").outputs[0])
    geo = _store(g, curve, "pgx_generic_pos", position, "FLOAT_VECTOR")
    geo = _store(g, geo, "pgx_generic_tan", tangent, "FLOAT_VECTOR")
    geo = _store(g, geo, "pgx_generic_radius", radius)
    geo = _store(g, geo, "pgx_generic_arc", arc)
    geo = _store(g, geo, "pgx_generic_spline",
                 curve_of_point.outputs["Curve Index"], "INT")

    to_points = g.node("GeometryNodeCurveToPoints",
                       "Generic candidate points")
    to_points.mode = "COUNT"
    g.put(to_points.inputs["Curve"], geo)
    to_points.inputs["Count"].default_value = 10

    selection = g.math("MULTIPLY",
                       g.math("GREATER_THAN", g.attr("pgx_generic_arc"), .6),
                       g.math("MULTIPLY",
                              g.math("GREATER_THAN",
                                     g.attr("pgx_generic_radius"), .001),
                              g.math("GREATER_THAN",
                                     g.attr("pgx_generic_spline"), -.5)))
    points = _delete(g, to_points.outputs["Points"],
                     g.math("LESS_THAN", selection, .5))

    pos = g.attr("pgx_generic_pos", "FLOAT_VECTOR")
    noise = g.node('ShaderNodeTexWhiteNoise', 'Source coordinate identity', noise_dimensions='3D')
    g.put(noise.inputs['Vector'], pos)
    identity = g.math('FLOOR', g.math('MULTIPLY', noise.outputs['Value'], 1000000.))
    fixed = _random(g, identity, 0, 0., 1., 41)
    seeded = _random(g, identity, seed, 0., 1., 41)
    score = _mix(g, fixed, seeded, strength)
    points = _store(g, points, 'pcgp_anchor_id', identity, 'INT')
    points = _store(g, points, 'pcgp_cluster_id', identity, 'INT')
    points = _store(g, points, 'pcgp_spline', g.attr('pgx_generic_spline', 'INT'), 'INT')
    points = _store(g, points, 'pcgp_current_anchor', pos, 'FLOAT_VECTOR')
    points = _store(g, points, 'pcgp_current_tangent', g.attr('pgx_generic_tan', 'FLOAT_VECTOR'), 'FLOAT_VECTOR')
    points = _store(g, points, 'pcgp_current_arc', g.attr('pgx_generic_arc'))
    points = _store(g, points, 'pcgp_random', g.math('MULTIPLY', strength, seeded))
    anchors = points
    points = _delete(g, points, g.math('SUBTRACT', 1., g.math('LESS_THAN', score, density)))

    tan = g.attr("pgx_generic_tan", "FLOAT_VECTOR")
    tx, ty, tz = _sep(g, tan, "X"), _sep(g, tan, "Y"), _sep(g, tan, "Z")
    xy = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", tx, tx),
                               g.math("MULTIPLY", ty, ty)))
    pitch = g.math("ARCTAN2", xy, tz)
    yaw = g.math("ARCTAN2", g.math("MULTIPLY", tx, -1.), ty)
    rotation = _euler_rotation(g, g.combine(pitch, 0., yaw))

    random_scale = _random(g, identity, seed, .8, 1.2, 31)
    applied = _mix(g, 1., random_scale, strength)
    total = g.math("MULTIPLY", g.math("MULTIPLY", .6, scale), applied)
    scale_vec = g.combine(total, total, total)
    prototype_instances = prototypes
    size = g.node('GeometryNodeAttributeDomainSize', component='INSTANCES')
    g.put(size.inputs['Geometry'], prototype_instances)
    last = g.math('MAXIMUM', 0, g.math('SUBTRACT', size.outputs['Instance Count'], 1))
    variant = _sw(g, g.math('GREATER_THAN', strength, 0.),
                  _random(g, identity, 0, 0, last, 51, 'INT'),
                  _random(g, identity, seed, 0, last, 51, 'INT'), 'INT')
    points = _store(g, points, 'pcgp_instance_euler', g.combine(pitch, 0., yaw), 'FLOAT_VECTOR')
    instance = g.node("GeometryNodeInstanceOnPoints", "Generic foliage instances")
    g.put(instance.inputs["Points"], points)
    g.put(instance.inputs["Instance"], prototype_instances)
    instance.inputs["Pick Instance"].default_value = True
    g.put(instance.inputs["Instance Index"], variant)
    g.put(instance.inputs["Rotation"], rotation)
    g.put(instance.inputs["Scale"], scale_vec)
    real = g.node("GeometryNodeRealizeInstances", "Generic realization")
    g.put(real.inputs["Geometry"], instance.outputs["Instances"])
    real.inputs["Realize All"].default_value = True
    result = _store(g, real.outputs['Geometry'], 'pcgp_leaf_normal', _rotated_prototype_normal(g), 'FLOAT_VECTOR')
    return result, anchors, instance.outputs['Instances']


def _rotated_prototype_normal(g):
    normal = g.node('GeometryNodeInputNamedAttribute', 'Measured original proxy normal', data_type='FLOAT_VECTOR')
    normal.inputs['Name'].default_value = 'pcgp_prototype_normal'
    vector = _sw(g, normal.outputs['Exists'], g.node('GeometryNodeInputNormal').outputs['Normal'], normal.outputs['Attribute'], 'VECTOR')
    rotate = g.node('ShaderNodeVectorRotate', 'Prototype rotation of source proxy normal', rotation_type='EULER_XYZ')
    g.put(rotate.inputs['Vector'], vector)
    g.put(rotate.inputs['Rotation'], g.attr('pcgp_instance_euler', 'FLOAT_VECTOR'))
    return rotate.outputs['Vector']


def _bound_orientation(g, vector):
    frame = g.node('ShaderNodeVectorRotate', 'Original principal growth axis', rotation_type='EULER_XYZ')
    frame.inputs['Vector'].default_value = (0., 0., 1.)
    g.put(frame.inputs['Rotation'], g.attr('pcgp_prototype_frame', 'FLOAT_VECTOR'))
    source = _unit(g, frame.outputs['Vector'])
    target = _unit(g, g.attr('pcgp_target_direction', 'FLOAT_VECTOR'))
    cross = g.vector('CROSS_PRODUCT', source, target)
    magnitude = g.node('ShaderNodeVectorMath', operation='LENGTH'); g.put(magnitude.inputs[0], cross)
    dot = g.node('ShaderNodeVectorMath', operation='DOT_PRODUCT'); g.put(dot.inputs[0], source); g.put(dot.inputs[1], target)
    fallback = g.vector('CROSS_PRODUCT', source, (1., 0., 0.))
    size = g.node('ShaderNodeVectorMath', operation='LENGTH'); g.put(size.inputs[0], fallback)
    fallback = _sw(g, g.math('LESS_THAN', size.outputs['Value'], .001), fallback,
                   g.vector('CROSS_PRODUCT', source, (0., 1., 0.)), 'VECTOR')
    axis = _sw(g, g.math('LESS_THAN', magnitude.outputs['Value'], 1e-8), cross, fallback, 'VECTOR')
    rotate = g.node('ShaderNodeVectorRotate', 'Strength blends proper orientation, never shrinks cards', rotation_type='AXIS_ANGLE')
    g.put(rotate.inputs['Vector'], vector); g.put(rotate.inputs['Axis'], axis)
    g.put(rotate.inputs['Angle'], g.math('MULTIPLY', g.attr('pcgp_orientation_strength'),
        g.math('ARCTAN2', magnitude.outputs['Value'], dot.outputs['Value'])))
    return rotate.outputs['Vector']


def _transport(g, instances, transport_tree):
    realized = g.node("GeometryNodeRealizeInstances",
                      "Explicit realization boundary")
    g.put(realized.inputs["Geometry"], instances)
    realized.inputs["Realize All"].default_value = True
    position = g.node("GeometryNodeInputPosition").outputs["Position"]
    rest_anchor = g.attr("pcgp_rest_anchor", "FLOAT_VECTOR")
    root = g.attr('pcgp_instance_root', 'FLOAT_VECTOR')
    oriented = g.vector('ADD', root, _bound_orientation(g, g.vector('SUBTRACT', position, root)))
    relative = g.vector("SUBTRACT", oriented, rest_anchor)
    ratio = g.math("DIVIDE", g.attr("pcgp_current_length"),
                   g.math("MAXIMUM", g.attr("pcgp_rest_length"), 1e-6))
    relative = _vec_scale(g, relative, ratio)
    transport = g.group(transport_tree, "PCGU_TangentTransport")
    g.put(transport.inputs["Vector"], relative)
    g.put(transport.inputs["Source Tangent"],
          g.attr("pcgp_rest_tangent", "FLOAT_VECTOR"))
    g.put(transport.inputs["Target Tangent"],
          g.attr("pcgp_current_tangent", "FLOAT_VECTOR"))
    moved = g.vector("ADD", transport.outputs["Vector"],
                     g.attr("pcgp_current_anchor", "FLOAT_VECTOR"))
    normal_transport = g.group(transport_tree, 'Proper source proxy normal transport')
    g.put(normal_transport.inputs['Vector'], _bound_orientation(g, _rotated_prototype_normal(g)))
    g.put(normal_transport.inputs['Source Tangent'], g.attr('pcgp_rest_tangent', 'FLOAT_VECTOR'))
    g.put(normal_transport.inputs['Target Tangent'], g.attr('pcgp_current_tangent', 'FLOAT_VECTOR'))
    result = _store(g, realized.outputs['Geometry'], 'pcgp_leaf_normal', normal_transport.outputs['Vector'], 'FLOAT_VECTOR')
    return _set_position(g, result, moved)


def _smooth(g, geometry, smooth_tree, flag, normal_scale):
    if smooth_tree is None:
        return geometry
    node = g.group(smooth_tree, "PGR_Smooth_Normal_User")
    for name in ("Input Geometry", "Geometry", "Input"):
        if name in node.inputs:
            g.put(node.inputs[name], geometry)
            break
    if "Normal Name" in node.inputs:
        node.inputs["Normal Name"].default_value = "pcgp_leaf_normal"
    if "Scale" in node.inputs:
        g.put(node.inputs["Scale"], normal_scale)
    return _sw(g, flag, geometry, node.outputs[0], "GEOMETRY")


def _normalize_normals(g, geometry, normal_matrix):
    stored = g.attr("pcgp_leaf_normal", "FLOAT_VECTOR")
    direction = g.node("FunctionNodeTransformDirection",
                       "Normal matrix, never position")
    g.put(direction.inputs["Direction"], stored)
    g.put(direction.inputs["Transform"], normal_matrix)
    return _store(g, geometry, "pcgp_leaf_normal",
                  _unit(g, direction.outputs["Direction"]), "FLOAT_VECTOR")


def build_foliage_group(name="PCGP_Foliage", smooth_group=None):
    """Build a new shared foliage geometry-node tree.  Does not save a file."""
    g = Graph(name)
    tree = g.tree
    tree.description = ("Formal foliage assembly. Bound program anchors or "
                        "generic source splines; native GN only, no Python "
                        "refresh.")
    tree.use_fake_user = True
    tree["pcgp_role"] = "foliage-root"

    for socket_name, kind, default in INPUTS:
        low, high = RANGES.get(socket_name, (None, None))
        g.input(socket_name, kind, default, low, high)
    for socket_name in ("Geometry", "Anchors", "Instances", "Carrier"):
        g.output(socket_name)

    i = g.node("NodeGroupInput")
    o = g.node("NodeGroupOutput")
    stages, seen = [], {n.name for n in tree.nodes}

    def mark(label):
        nonlocal seen
        now = {n.name for n in tree.nodes}
        stages.append((label, now - seen))
        seen = now

    self_object = g.node("GeometryNodeSelfObject",
                         "Self transform only").outputs["Self Object"]
    matrices = _matrix_nodes(g, i.outputs["Curve"], self_object)
    empty = _empty_mesh(g)
    mark('Transforms')

    seed = i.outputs["Foliage Seed"]
    strength = i.outputs["Foliage Strength"]
    density = i.outputs["Density"]
    scale = i.outputs["Scale"]
    mode = i.outputs["Binding Mode"]
    debug = i.outputs["Debug View"]

    read = _curve_read(g, i.outputs["Curve"], mode)
    mark('CurveRead')
    prototype_set, canonical_set = _prototype_instances(g, i.outputs['Prototypes'])
    mark('PrototypeLibrary')
    anchors = _bound_anchors(g, i.outputs['Bound Anchors'], read['param'], read['real'], mode,
                             seed, strength, i.outputs['Crown Start'])
    mark('AnchorSample')
    anchors_out, occupied, bound_instances = _bound_assembly(
        g, anchors, seed, strength, density, scale, prototype_set, i.outputs['Crown Width'], i.outputs['Direction Bias'])
    mark('CrownAssembly')

    bound_source = _transport(g, bound_instances, _transport_group())
    mark('BoundTransport')
    from pcg_plants.formal.distribution import build_distribution
    is_generic = _cmp(g, mode, 2.)
    # Density is a 0..20 multiplier.  The bound reference set keeps the original
    # thinning contract (density>=1 keeps every bound anchor).  Density above 1
    # adds extra clusters in bound modes via the generic curve-volume branch:
    # originals retain their binding at Density 1, extras are curve-volume
    # distributed.  Mode 2 uses that generic branch directly.
    generic_density = _sw(g, is_generic,
                          g.math("MAXIMUM", g.math("SUBTRACT", density, 1.), 0.),
                          density)
    generic_source, generic_anchors, generic_instances = build_distribution(
        g, read['real'], seed, strength, generic_density, scale, canonical_set,
        i.outputs['Prototype Span'], i.outputs['Crown Start'], i.outputs['Crown Width'], i.outputs['Direction Bias'])
    mark('GenericAssembly')
    extras = g.math("GREATER_THAN", density, 1.)
    combined = _sw(g, is_generic, _join(g, bound_source, generic_source),
                   generic_source, "GEOMETRY")

    original_normal = g.node('GeometryNodeInputNamedAttribute', 'Transported source normal', data_type='FLOAT_VECTOR')
    original_normal.inputs['Name'].default_value = 'pcgp_leaf_normal'
    combined = _store(g, combined, 'pcgp_leaf_normal',
                      _sw(g, original_normal.outputs['Exists'], g.node('GeometryNodeInputNormal').outputs['Normal'],
                          original_normal.outputs['Attribute'], 'VECTOR'), 'FLOAT_VECTOR')
    combined = _smooth(g, combined, smooth_group, i.outputs["Smooth Normal"],
                       i.outputs["Normal Scale"])
    final = _transform(g, combined, matrices["to_host"],
                       "One source-to-host boundary")
    final = _normalize_normals(g, final, matrices["normal_matrix"])

    material_node = g.node("GeometryNodeSetMaterial", "Final foliage material")
    g.put(material_node.inputs["Geometry"], final)
    g.put(material_node.inputs["Material"], i.outputs["Material"])
    final = material_node.outputs["Geometry"]
    mark('NormalsOutput')

    # Both branches carry the explicit display field before joining: Exists
    # tests the whole component, so relying on per-point fallback would put
    # generic extras at zero when the bound branch supplies this attribute.
    generic_anchors = _store(g, generic_anchors, 'pcgp_display_anchor',
                             g.attr('pcgp_current_anchor', 'FLOAT_VECTOR'), 'FLOAT_VECTOR')
    anchors_bound = _sw(g, extras, anchors_out,
                        _join(g, anchors_out, generic_anchors), 'GEOMETRY')
    anchors_out = _sw(g, is_generic, anchors_bound, generic_anchors, 'GEOMETRY')
    display = g.node('GeometryNodeInputNamedAttribute', data_type='FLOAT_VECTOR')
    display.inputs['Name'].default_value = 'pcgp_display_anchor'
    anchors_out = _set_position(g, anchors_out, _sw(g, display.outputs['Exists'], g.attr('pcgp_current_anchor', 'FLOAT_VECTOR'), display.outputs['Attribute'], 'VECTOR'))
    anchors_out = _transform(g, anchors_out, matrices['to_host'], 'Anchors host local')
    anchors_out = _guard(g, anchors_out, matrices['valid'], empty)

    instances_bound = _sw(g, extras, bound_instances,
                          _join(g, bound_instances, generic_instances), 'GEOMETRY')
    instances_out = _transform(g, instances_bound, matrices["to_host"],
                               "Instances host local")
    instances_out = _sw(g, is_generic, instances_out,
                        _transform(g, generic_instances, matrices["to_host"],
                                   "Generic instances"), "GEOMETRY")
    instances_out = _guard(g, instances_out, matrices["valid"], empty)

    carrier_material = g.node("GeometryNodeSetMaterial", "Carrier material")
    g.put(carrier_material.inputs["Geometry"], final)
    g.put(carrier_material.inputs["Material"], i.outputs["Carrier Material"])
    carrier = _guard(g, carrier_material.outputs["Geometry"], matrices["valid"],
                     empty)

    ico = g.node("GeometryNodeMeshIcoSphere", "Debug anchor sphere")
    ico.inputs["Radius"].default_value = .02
    ico.inputs["Subdivisions"].default_value = 1
    ico_material = g.node("GeometryNodeSetMaterial", "Anchor material")
    g.put(ico_material.inputs["Geometry"], ico.outputs["Mesh"])
    g.put(ico_material.inputs["Material"], i.outputs["Anchor Material"])
    debug_one = g.node("GeometryNodeInstanceOnPoints", "Debug anchors")
    g.put(debug_one.inputs["Points"], anchors_out)
    g.put(debug_one.inputs["Instance"], ico_material.outputs["Geometry"])
    debug_one_out = debug_one.outputs["Instances"]

    origin = g.node("GeometryNodeMeshLine", "Origin point", mode="OFFSET")
    origin.inputs["Count"].default_value = 1
    debug_three = g.node("GeometryNodeInstanceOnPoints",
                         "Prototype at origin")
    g.put(debug_three.inputs["Points"], origin.outputs["Mesh"])
    g.put(debug_three.inputs["Instance"], prototype_set)
    debug_three.inputs["Pick Instance"].default_value = True
    debug_three.inputs["Instance Index"].default_value = 0
    prototype_real = g.node('GeometryNodeRealizeInstances', 'Single prototype mesh')
    g.put(prototype_real.inputs['Geometry'], debug_three.outputs['Instances'])
    debug_three_out = _store(g, prototype_real.outputs['Geometry'], 'pcgp_leaf_normal',
                             _rotated_prototype_normal(g), 'FLOAT_VECTOR')
    debug_three_out = _transform(g, debug_three_out, matrices['to_host'], 'Prototype source origin')
    debug_three_out = _normalize_normals(g, debug_three_out, matrices['normal_matrix'])
    debug_three_material = g.node("GeometryNodeSetMaterial",
                                  "Prototype material")
    g.put(debug_three_material.inputs["Geometry"], debug_three_out)
    g.put(debug_three_material.inputs["Material"], i.outputs["Material"])
    debug_three_out = debug_three_material.outputs["Geometry"]

    white = (1., 1., 1., 1.)
    final_white = _store(g, final, "pcgp_debug_color", white, "FLOAT_COLOR")
    final_white = _store(g, final_white, "pcgp_debug_color_enabled", 1.)
    normal = g.attr("pcgp_leaf_normal", "FLOAT_VECTOR")
    normal_color = g.vector("ADD", _vec_scale(g, normal, .5), (.5, .5, .5))
    final_normal = _store(g, final, "pcgp_debug_color", normal_color,
                          "FLOAT_COLOR")
    final_normal = _store(g, final_normal, "pcgp_debug_color_enabled", 1.)

    debug_sets = ((1, debug_one_out), (2, carrier), (3, debug_three_out),
                  (4, final_white), (5, final_normal))
    geometry = final
    for index, candidate in debug_sets:
        geometry = _sw(g, _cmp(g, debug, index, .5), geometry, candidate,
                       "GEOMETRY")
    geometry = _guard(g, geometry, matrices["valid"], empty)

    g.put(o.inputs["Geometry"], geometry)
    g.put(o.inputs["Anchors"], anchors_out)
    g.put(o.inputs["Instances"], instances_out)
    g.put(o.inputs["Carrier"], carrier)
    mark('DebugOutput')

    for socket in tree.interface.items_tree:
        if socket.item_type != "SOCKET" or socket.in_out != "INPUT":
            continue
        socket.hide_in_modifier = socket.name in {'Binding Mode', 'Prototype Span'}
    for panel_name, port_names in (
            ('Smooth Normal', ('Smooth Normal', 'Normal Scale')),
            ('Distribution', ('Crown Start', 'Crown Width', 'Direction Bias', 'Density', 'Scale')),
            ('Sources and Materials', ('Curve', 'Bound Anchors', 'Prototypes', 'Prototype Span', 'Material', 'Carrier Material', 'Anchor Material', 'Binding Mode'))):
        panel = tree.interface.new_panel(
            panel_name, default_closed=False if panel_name == 'Smooth Normal' else True)
        for index, port_name in enumerate(port_names):
            port = next(s for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT' and s.name == port_name)
            tree.interface.move_to_parent(port, panel, index)
    from pcg.gn.extract import extract_stage
    from pcg_plants.formal.modularize import _ordered_external_links, _build_cuts, _insert_stage
    for label, selected in stages:
        incoming, outgoing = _ordered_external_links(tree, selected)
        if not outgoing:
            continue
        cuts_in, cuts_out, action_in, action_out = _build_cuts(tree, incoming, outgoing, {}, label)
        stage = extract_stage(tree, name + '_' + label, selected, cuts_in, cuts_out).tree
        stage.description = 'Native foliage stage: ' + label
        stage['pcgp_role'] = label
        _insert_stage(tree, selected, stage, action_in, action_out, label, role=label)
    for index, node in enumerate(n for n in tree.nodes if n.type == 'GROUP'):
        node.location = (index * 310., 0.); node.width = 265.
    i.location = (-330., 0.); o.location = (len(stages) * 310., 0.)
    return tree
