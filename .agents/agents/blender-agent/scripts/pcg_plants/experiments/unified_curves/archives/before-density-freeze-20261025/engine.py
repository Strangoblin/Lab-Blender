"""Four-input native curve engine for the unified author/surface contract.

The baseline objects are immutable, identity-transform, one-spline POLY curves
with the same point count. Their points already occupy whole-tree coordinates
and Radius stores physical baseline radii. No old experimental node tree is
copied or called. All live changes are native geometry-node operations.

The fixed source-u domain is the baseline point order. Geometry deformation,
fork remapping and descendant transport tend continuously to the baseline as
strength tends to zero. Export freezes this stage before any surface noise.
"""
from __future__ import annotations

import hashlib
import math

import bpy

from pcg_plants.build import Graph


PROFILE_K = .025
PROFILE_TAPER = .92
PARENT_CAP = .8
CONTROLS = (
    ('Trunk Seed', 'NodeSocketInt', 7, 0, 1000000),
    ('Trunk Strength', 'NodeSocketFloat', 0., 0., 1.),
    ('Branch Seed', 'NodeSocketInt', 7, 0, 1000000),
    ('Branch Strength', 'NodeSocketFloat', 0., 0., 1.),
)


def _finish(g, description):
    g.tree.description = description
    g.tree.use_fake_user = True
    g.tree['pcgu_stage'] = 'unified-curve-engine.v1'
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT':
            if socket.socket_type != 'NodeSocketGeometry':
                socket.force_non_field = True
    for node in g.tree.nodes:
        if node.type in {'MATH', 'VECT_MATH', 'COMBXYZ', 'SEPXYZ'}:
            node.hide = True
    return g.tree


def _clamp(g, value, low=0., high=1.):
    return g.math('MINIMUM', g.math('MAXIMUM', value, low), high)


def _scale(g, vector, scalar):
    return g.vector('MULTIPLY', vector, g.combine(scalar, scalar, scalar))


def _mix(g, a, b, factor):
    return g.math('ADD', a, g.math('MULTIPLY', factor, g.math('SUBTRACT', b, a)))


def _vmix(g, a, b, factor):
    return g.vector('ADD', a, _scale(g, g.vector('SUBTRACT', b, a), factor))


def _switch(g, condition, false, true, kind='FLOAT'):
    node = g.node('GeometryNodeSwitch', input_type=kind)
    for name, value in (('Switch', condition), ('False', false), ('True', true)):
        g.put(node.inputs[name], value)
    return node.outputs[0]


def _length(g, vector):
    node = g.node('ShaderNodeVectorMath', operation='LENGTH')
    g.put(node.inputs[0], vector)
    return node.outputs['Value']


def _unit(g, vector):
    node = g.node('ShaderNodeVectorMath', operation='NORMALIZE')
    g.put(node.inputs[0], vector)
    return node.outputs['Vector']


def _random(g, identity, seed, salt, low, high):
    node = g.node('FunctionNodeRandomValue', 'Stable recipe/axis draw ' + str(salt), data_type='FLOAT')
    g.put(next(s for s in node.inputs if s.name == 'Min' and s.type == 'VALUE'), low)
    g.put(next(s for s in node.inputs if s.name == 'Max' and s.type == 'VALUE'), high)
    # The ID socket has an implicit field when unlinked. Merely setting its
    # default integer leaves that field geometry-dependent and a primitive's
    # single-value controls cannot evaluate it. An explicit constant link is
    # required for the whole-tree draws as well as stable axis draws.
    if not isinstance(identity, bpy.types.NodeSocket):
        constant = g.node('FunctionNodeInputInt', 'Persistent whole-tree identity')
        constant.integer = int(identity)
        identity = constant.outputs[0]
    g.put(node.inputs['ID'], identity)
    g.put(node.inputs['Seed'], g.math('ADD', seed, salt))
    return next(s for s in node.outputs if s.type == 'VALUE')


def _index(g, geometry, value, index, kind='FLOAT'):
    node = g.node('GeometryNodeSampleIndex', 'Stable baseline point-domain sample', data_type=kind, domain='POINT', clamp=True)
    for name, item in (('Geometry', geometry), ('Value', value), ('Index', index)):
        g.put(node.inputs[name], item)
    return node.outputs['Value']


def _at(g, geometry, value, u, count, kind='FLOAT'):
    """Linear sample in the fixed source-u domain, not final physical arc-u."""
    index = g.math('MULTIPLY', _clamp(g, u), count - 1.)
    low = g.math('FLOOR', index)
    a = _index(g, geometry, value, low, kind)
    b = _index(g, geometry, value, g.math('MINIMUM', g.math('ADD', low, 1.), count - 1.), kind)
    factor = g.math('SUBTRACT', index, low)
    return _vmix(g, a, b, factor) if kind == 'FLOAT_VECTOR' else _mix(g, a, b, factor)


def _position(g):
    return g.node('GeometryNodeInputPosition').outputs['Position']


def _tangent(g, geometry, u, count):
    delta = 1. / (count - 1.)
    p0 = _at(g, geometry, _position(g), g.math('SUBTRACT', u, delta), count, 'FLOAT_VECTOR')
    p1 = _at(g, geometry, _position(g), g.math('ADD', u, delta), count, 'FLOAT_VECTOR')
    return _unit(g, g.vector('SUBTRACT', p1, p0))


def _sample(g, curve, u):
    node = g.node('GeometryNodeSampleCurve', 'Shared semantic leader arc', mode='FACTOR', use_all_curves=True)
    g.put(node.inputs['Curves'], curve)
    g.put(node.inputs['Factor'], u)
    return node


def _curve_length(g, curve):
    node = g.node('GeometryNodeCurveLength')
    g.put(node.inputs['Curve'], curve)
    return node.outputs['Length']


def _transform(g, geometry, matrix):
    node = g.node('GeometryNodeTransform')
    g.put(node.inputs['Mode'], 'Matrix')
    g.put(node.inputs['Geometry'], geometry)
    g.put(node.inputs['Transform'], matrix)
    return node.outputs['Geometry']


def _object_geometry(g, object_socket, label):
    node = g.node('GeometryNodeObjectInfo', label, transform_space='ORIGINAL')
    g.put(node.inputs['Object'], object_socket)
    node.inputs['As Instance'].default_value = False
    return node.outputs['Geometry']


def _poly(g, positions, radii, count):
    line = g.node('GeometryNodeMeshLine', 'Fixed source-domain points', mode='OFFSET')
    line.inputs['Count'].default_value = count
    move = g.node('GeometryNodeSetPosition', 'Continuous baseline plus deformation')
    g.put(move.inputs['Geometry'], line.outputs['Mesh'])
    g.put(move.inputs['Position'], positions)
    mesh = g.store(move.outputs['Geometry'], 'pgx_base_radius', radii)
    index = g.node('GeometryNodeInputIndex').outputs[0]
    mesh = g.store(mesh, 'pgx_source_u', g.math('DIVIDE', index, count - 1.))
    convert = g.node('GeometryNodeMeshToCurve', 'One ordered open baseline axis')
    g.put(convert.inputs['Mesh'], mesh)
    return convert.outputs['Curve']


def _transport_group():
    name = 'PCGU_TangentTransport'
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    g = Graph(name)
    for name in ('Vector', 'Source Tangent', 'Target Tangent'):
        g.input(name, 'NodeSocketVector')
    g.output('Vector', 'NodeSocketVector')
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    a, b = [_unit(g, i.outputs[name]) for name in ('Source Tangent', 'Target Tangent')]
    cross = g.vector('CROSS_PRODUCT', a, b)
    dot = g.node('ShaderNodeVectorMath', operation='DOT_PRODUCT')
    g.put(dot.inputs[0], a); g.put(dot.inputs[1], b)
    magnitude = _length(g, cross)
    fallback = g.vector('CROSS_PRODUCT', a, (1., 0., 0.))
    fallback = _switch(g, g.math('LESS_THAN', _length(g, fallback), .001), fallback,
                       g.vector('CROSS_PRODUCT', a, (0., 1., 0.)), 'VECTOR')
    axis = _switch(g, g.math('LESS_THAN', magnitude, 1e-9), cross, fallback, 'VECTOR')
    rotate = g.node('ShaderNodeVectorRotate', 'Continuous proper rotation, exact coincident-tangent identity', rotation_type='AXIS_ANGLE')
    g.put(rotate.inputs['Vector'], i.outputs['Vector'])
    g.put(rotate.inputs['Axis'], axis)
    # atan2 avoids acos(dot) amplifying round-off near coincident tangents.
    g.put(rotate.inputs['Angle'], g.math('ARCTAN2', magnitude, _clamp(g, dot.outputs['Value'], -1., 1.)))
    g.put(o.inputs['Vector'], rotate.outputs['Vector'])
    return _finish(g, 'Shortest proper tangent transport. No Python callback and no random channel.')


def _leader_group(count, transport):
    name = 'PCGU_LeaderAxis_' + str(count)
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    g = Graph(name)
    g.input('Baseline Source', 'NodeSocketObject')
    g.input('Parent Baseline', 'NodeSocketObject')
    g.input('Parent Curve', 'NodeSocketGeometry')
    g.input('Has Parent', 'NodeSocketBool', False)
    g.input('Parent Source U', 'NodeSocketFloat', 0.)
    for name in ('Reference Master', 'Target Master'):
        g.input(name, 'NodeSocketGeometry')
    for name, default in (('Strength', 0.), ('Source Cut', 1.), ('Phase Begin', 0.), ('Phase End', 1.), ('Global Scale', 1.), ('Radius Scale', 1.)):
        g.input(name, 'NodeSocketFloat', default)
    g.output('Curve')
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    source = _object_geometry(g, i.outputs['Baseline Source'], 'Immutable accepted whole-tree baseline')
    index = g.node('GeometryNodeInputIndex').outputs[0]
    u = g.math('DIVIDE', index, count - 1.)
    base = _index(g, source, _position(g), index, 'FLOAT_VECTOR')
    cut = i.outputs['Source Cut']; begin = i.outputs['Phase Begin']; end = i.outputs['Phase End']
    slope = g.math('DIVIDE', g.math('SUBTRACT', end, begin), cut)
    phase = g.math('ADD', begin, g.math('MULTIPLY', g.math('MINIMUM', u, cut), slope))
    reference = _sample(g, i.outputs['Reference Master'], phase)
    target = _sample(g, i.outputs['Target Master'], phase)
    delta = g.vector('SUBTRACT', target.outputs['Position'], reference.outputs['Position'])
    prefix = g.vector('ADD', base, _scale(g, delta, i.outputs['Strength']))
    base_cut = _at(g, source, _position(g), cut, count, 'FLOAT_VECTOR')
    reference_cut = _sample(g, i.outputs['Reference Master'], end)
    target_cut = _sample(g, i.outputs['Target Master'], end)
    cut_position = g.vector('ADD', base_cut, _scale(g, g.vector('SUBTRACT', target_cut.outputs['Position'], reference_cut.outputs['Position']), i.outputs['Strength']))
    base_tangent = _tangent(g, source, cut, count)
    source_derivative = _scale(g, base_tangent, _curve_length(g, source))
    delta_derivative = g.vector('SUBTRACT', _scale(g, target_cut.outputs['Tangent'], _curve_length(g, i.outputs['Target Master'])),
                                _scale(g, reference_cut.outputs['Tangent'], _curve_length(g, i.outputs['Reference Master'])))
    final_tangent = g.vector('ADD', source_derivative, _scale(g, delta_derivative, g.math('MULTIPLY', i.outputs['Strength'], slope)))
    rotate = g.group(transport, 'Retain and continuously transport the cut side tail')
    g.put(rotate.inputs['Vector'], _scale(g, g.vector('SUBTRACT', base, base_cut), i.outputs['Global Scale']))
    g.put(rotate.inputs['Source Tangent'], base_tangent)
    g.put(rotate.inputs['Target Tangent'], final_tangent)
    tail = g.vector('ADD', cut_position, rotate.outputs['Vector'])
    positions = _switch(g, g.math('GREATER_THAN', u, cut), prefix, tail, 'VECTOR')
    # A semantic cut need not land on one of the fixed source-domain points.
    # Query the actual final parent segment rather than attaching a following
    # leader to the ideal unsampled master cut. This corrects only the shared
    # whole-axis translation, and vanishes continuously at zero strength.
    parent_base = _object_geometry(g, i.outputs['Parent Baseline'], 'Continuation accepted parent')
    old_parent_position = _at(g, parent_base, _position(g), i.outputs['Parent Source U'], count, 'FLOAT_VECTOR')
    new_parent_position = _at(g, i.outputs['Parent Curve'], _position(g), i.outputs['Parent Source U'], count, 'FLOAT_VECTOR')
    start_ref = _sample(g, i.outputs['Reference Master'], begin)
    start_target = _sample(g, i.outputs['Target Master'], begin)
    ideal_start_delta = _scale(g, g.vector('SUBTRACT', start_target.outputs['Position'], start_ref.outputs['Position']), i.outputs['Strength'])
    correction = g.vector('SUBTRACT', g.vector('SUBTRACT', new_parent_position, old_parent_position), ideal_start_delta)
    correction = _switch(g, i.outputs['Has Parent'], (0., 0., 0.), correction, 'VECTOR')
    positions = g.vector('ADD', positions, correction)
    radius = _index(g, source, g.node('GeometryNodeInputRadius').outputs['Radius'], index)
    radius = g.math('MULTIPLY', radius, i.outputs['Radius Scale'])
    g.put(o.inputs['Curve'], _poly(g, positions, radius, count))
    return _finish(g, 'Semantic leader B+s*(target-reference); fixed source domain and continuous retained-tail transport. Surface-free.')


def _branch_group(count, transport):
    name = 'PCGU_BranchAxis_' + str(count)
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    g = Graph(name)
    for name in ('Baseline Source', 'Parent Baseline'):
        g.input(name, 'NodeSocketObject')
    g.input('Parent Curve', 'NodeSocketGeometry')
    for name, value in (('Original Parent U', .5), ('Attachment Source U', .5), ('Strength', 0.), ('Global Scale', 1.), ('Global Radius Scale', 1.)):
        g.input(name, 'NodeSocketFloat', value)
    g.input('Seed', 'NodeSocketInt', 7)
    g.input('Random ID', 'NodeSocketInt', 0)
    g.output('Curve')
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    source = _object_geometry(g, i.outputs['Baseline Source'], 'Accepted branch baseline')
    parent_base = _object_geometry(g, i.outputs['Parent Baseline'], 'Accepted parent before deformation')
    index = g.node('GeometryNodeInputIndex').outputs[0]
    u = g.math('DIVIDE', index, count - 1.)
    b = _index(g, source, _position(g), index, 'FLOAT_VECTOR')
    root = _index(g, source, _position(g), 0, 'FLOAT_VECTOR')
    endpoint = _index(g, source, _position(g), count - 1, 'FLOAT_VECTOR')
    chord = g.vector('SUBTRACT', endpoint, root)
    length = _length(g, chord)
    unit = _unit(g, chord)
    side = g.vector('CROSS_PRODUCT', unit, (0., 0., 1.))
    side = _switch(g, g.math('LESS_THAN', _length(g, side), .001), side, g.vector('CROSS_PRODUCT', unit, (0., 1., 0.)), 'VECTOR')
    side = _unit(g, side)
    normal = _unit(g, g.vector('CROSS_PRODUCT', unit, side))
    rnd = lambda salt, lo, hi: _random(g, i.outputs['Random ID'], i.outputs['Seed'], salt, lo, hi)
    length_target = rnd(4103, .65, 1.4)
    # A smooth polynomial displacement preserves the accepted residual instead
    # of switching its model at the first nonzero strength.
    v = g.vector('SUBTRACT', b, root)
    rotate = g.node('ShaderNodeVectorRotate', 'Seed includes branch azimuth', rotation_type='AXIS_ANGLE')
    g.put(rotate.inputs['Vector'], _scale(g, v, length_target))
    rotate.inputs['Axis'].default_value = (0., 0., 1.)
    g.put(rotate.inputs['Angle'], rnd(4111, -.65, .65))
    envelope = g.math('MULTIPLY', 4., g.math('MULTIPLY', u, g.math('SUBTRACT', 1., u)))
    bend = _scale(g, side, g.math('MULTIPLY', length, g.math('MULTIPLY', envelope, rnd(4127, -.18, .18))))
    sbend = _scale(g, normal, g.math('MULTIPLY', length, g.math('MULTIPLY', g.math('MULTIPLY', envelope, g.math('SUBTRACT', g.math('MULTIPLY', u, 2.), 1.)), rnd(4133, -.18, .18))))
    elevation = _scale(g, normal, g.math('MULTIPLY', length, g.math('MULTIPLY', u, rnd(4153, -.23, .23))))
    target = g.vector('ADD', rotate.outputs['Vector'], g.vector('ADD', bend, g.vector('ADD', sbend, elevation)))
    local = _vmix(g, v, target, i.outputs['Strength'])
    base_parent_position = _at(g, parent_base, _position(g), i.outputs['Original Parent U'], count, 'FLOAT_VECTOR')
    # Preserve any small accepted baseline root offset; zero strength must not
    # silently snap a previously accepted source to a newly inferred location.
    offset = g.vector('SUBTRACT', root, base_parent_position)
    vector = _scale(g, g.vector('ADD', local, offset), i.outputs['Global Scale'])
    follow = g.group(transport, 'Follow final parent even when branch strength is zero')
    g.put(follow.inputs['Vector'], vector)
    g.put(follow.inputs['Source Tangent'], _tangent(g, parent_base, i.outputs['Original Parent U'], count))
    g.put(follow.inputs['Target Tangent'], _tangent(g, i.outputs['Parent Curve'], i.outputs['Attachment Source U'], count))
    final_parent_position = _at(g, i.outputs['Parent Curve'], _position(g), i.outputs['Attachment Source U'], count, 'FLOAT_VECTOR')
    position = g.vector('ADD', final_parent_position, follow.outputs['Vector'])
    radius = _index(g, source, g.node('GeometryNodeInputRadius').outputs['Radius'], index)
    thickness_target = g.math('MULTIPLY', g.math('SQRT', length_target), rnd(4177, .8, 1.08))
    thickness = g.math('MULTIPLY', i.outputs['Global Radius Scale'], _mix(g, 1., thickness_target, i.outputs['Strength']))
    radius = g.math('MULTIPLY', radius, thickness)
    result = _poly(g, position, radius, count)
    result = g.store(result, 'pgx_branch_length_draw', length_target)
    g.put(o.inputs['Curve'], result)
    return _finish(g, 'Stable recipe/axis branch target, one strength, parent-following placement and no surface noise.')


def _finalize_group(count):
    name = 'PCGU_BaseRadiusAndContract_' + str(count)
    if name in bpy.data.node_groups:
        return bpy.data.node_groups[name]
    g = Graph(name)
    for name in ('Curve', 'Parent Curve'):
        g.input(name, 'NodeSocketGeometry')
    for name, default in (('Axis ID', 0), ('Parent Axis', -1), ('Is Leader', 0)):
        g.input(name, 'NodeSocketInt', default)
    for name, default in (('Attachment Source U', 0.), ('Original Parent U', 0.)):
        g.input(name, 'NodeSocketFloat', default)
    g.input('Has Parent', 'NodeSocketBool', False)
    g.input('World Matrix', 'NodeSocketMatrix')
    g.output('Curve')
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    curve = g.store(i.outputs['Curve'], 'pgx_u', g.node('GeometryNodeSplineParameter').outputs['Factor'])
    own_root = _index(g, curve, g.attr('pgx_base_radius'), 0)
    parent_radius = _at(g, i.outputs['Parent Curve'], g.attr('pgx_base_radius'), i.outputs['Attachment Source U'], count)
    cap = g.math('MINIMUM', 1., g.math('DIVIDE', g.math('MULTIPLY', parent_radius, PARENT_CAP), g.math('MAXIMUM', own_root, 1e-12)))
    cap = _switch(g, i.outputs['Has Parent'], 1., cap)
    curve = g.store(curve, 'pgx_requested_base_radius', g.attr('pgx_base_radius'))
    curve = g.store(curve, 'pgx_base_radius', g.math('MULTIPLY', g.attr('pgx_requested_base_radius'), cap))
    parent_arc = _at(g, i.outputs['Parent Curve'], g.attr('pgx_world_u'), i.outputs['Attachment Source U'], count)
    for name, value, kind in (
        ('pgx_axis', i.outputs['Axis ID'], 'INT'),
        ('pgx_parent_axis', i.outputs['Parent Axis'], 'INT'),
        ('pgx_is_leader', i.outputs['Is Leader'], 'INT'),
        ('pgx_parent_u', _switch(g, i.outputs['Has Parent'], 0., parent_arc), 'FLOAT'),
        ('pgx_source_parent_u', i.outputs['Original Parent U'], 'FLOAT'),
        ('pgx_attachment_source_u', i.outputs['Attachment Source U'], 'FLOAT'),
        ('pgx_parent_radius', _switch(g, i.outputs['Has Parent'], 0., parent_radius), 'FLOAT'),
        ('pgx_parent_limit_scale', cap, 'FLOAT'),
    ):
        curve = g.store(curve, name, value, kind)
    world = _transform(g, curve, i.outputs['World Matrix'])
    world = g.store(world, 'pgx_world_u', g.node('GeometryNodeSplineParameter').outputs['Factor'])
    index = g.node('GeometryNodeInputIndex').outputs[0]
    world_u = _index(g, world, g.attr('pgx_world_u'), index)
    world_length = _curve_length(g, world)
    reference_radius = g.math('MULTIPLY', PROFILE_K, g.math('MULTIPLY', world_length, g.math('SUBTRACT', 1., g.math('MULTIPLY', PROFILE_TAPER, world_u))))
    multiplier = g.math('DIVIDE', g.attr('pgx_base_radius'), g.math('MAXIMUM', reference_radius, 1e-12))
    curve = g.store(curve, 'pgx_native_radius', multiplier)
    curve = g.store(curve, 'pgx_world_u', world_u)
    curve = g.store(curve, 'pgx_u', world_u)
    curve = g.store(curve, 'pgx_world_length', world_length)
    radius = g.node('GeometryNodeSetCurveRadius', 'Encode physical base radius as native point multiplier once')
    g.put(radius.inputs['Curve'], curve)
    g.put(radius.inputs['Radius'], g.attr('pgx_native_radius'))
    g.put(o.inputs['Curve'], radius.outputs['Curve'])
    return _finish(g, 'Recursive .8 physical parent cap, then world-length reference normalization. Native Radius is a multiplier; surface remains unapplied.')


def _master(g, key, reference, seed, strength):
    identity = int.from_bytes(hashlib.sha256(('pcgu/' + key).encode()).digest()[:4], 'little') & 0x7fffffff
    rnd = lambda salt, lo, hi: _random(g, identity, seed, salt, lo, hi)
    controls = reference['reference_fit']['controls']
    origin = reference['root_origin']
    height = float(reference['reference_height'])
    scale_target = rnd(3011, .8, 1.22)
    global_scale = _mix(g, 1., scale_target, strength)
    radius_target = g.math('MULTIPLY', scale_target, rnd(3017, .85, 1.2))
    radius_scale = _mix(g, 1., radius_target, strength)
    h = g.math('MULTIPLY', height, g.math('MULTIPLY', scale_target, rnd(3023, .85, 1.18)))
    phi = rnd(3037, -math.pi, math.pi)
    direction = g.combine(g.math('COSINE', phi), g.math('SINE', phi), 0.)
    side = g.combine(g.math('MULTIPLY', g.math('SINE', phi), -1.), g.math('COSINE', phi), 0.)
    displacement = g.vector('ADD', _scale(g, direction, g.math('MULTIPLY', h, rnd(3049, .015, .42))), g.combine(0., 0., h))
    p3 = g.vector('ADD', origin, displacement)
    c_bend = rnd(3061, -.14, .14)
    s_bend = rnd(3073, -.18, .18)
    p1 = g.vector('ADD', origin, g.vector('ADD', _scale(g, displacement, rnd(3089, .22, .4)), _scale(g, side, g.math('MULTIPLY', h, g.math('ADD', c_bend, s_bend)))))
    p2 = g.vector('ADD', origin, g.vector('ADD', _scale(g, displacement, rnd(3109, .62, .84)), _scale(g, side, g.math('MULTIPLY', h, g.math('SUBTRACT', c_bend, s_bend)))))
    result = []
    for label, points in (('Accepted reference fit', controls), ('Seeded semantic leader target', (origin, p1, p2, p3))):
        node = g.node('GeometryNodeCurvePrimitiveBezierSegment', label, mode='POSITION')
        node.inputs['Resolution'].default_value = 512
        for name, value in zip(('Start', 'Start Handle', 'End Handle', 'End'), points):
            g.put(node.inputs[name], value)
        result.append(node.outputs['Curve'])
    return (*result, global_scale, radius_scale, identity)


def build_engine(key, recipe, baseline_sources, reference=None, samples=65):
    """Build a fresh four-input curve graph without any old active branches.

    ``baseline_sources`` maps integer axis IDs to immutable identity-transform
    Curve objects, in whole-tree local coordinates, with physical point radii.
    ``reference`` is the accepted explicit semantic leader record. The caller
    should pass the matching embedded macro recipe map; this function does not
    evaluate old runtime graphs or fit a different baseline at build time.
    """
    if reference is None:
        raise ValueError('An explicit accepted semantic leader reference is required')
    if samples < 3:
        raise ValueError('At least three fixed baseline samples are required')
    axes = {int(a['id']): a for a in recipe['axes']}
    sources = {int(identity): obj for identity, obj in baseline_sources.items()}
    if set(axes) != set(sources):
        raise ValueError('Baseline source IDs must match every recipe axis')
    for identity, obj in sources.items():
        if obj.type != 'CURVE' or len(obj.data.splines) != 1:
            raise ValueError('Expected one baseline Curve spline for axis ' + str(identity))
        spline = obj.data.splines[0]
        if spline.type != 'POLY' or spline.use_cyclic_u or len(spline.points) != samples:
            raise ValueError('Baseline must be an open POLY with fixed reference sample count')
        if max(abs(obj.matrix_world[r][c] - (1. if r == c else 0.)) for r in range(4) for c in range(4)) > 1e-8:
            raise ValueError('Baseline source objects must have identity world matrices')
    g = Graph('PCGU_' + key + '_CurveEngine')
    for name, kind, default, low, high in CONTROLS:
        g.input(name, kind, default, low, high)
    g.output('Curves')
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    ts, bs = _clamp(g, i.outputs['Trunk Strength']), _clamp(g, i.outputs['Branch Strength'])
    master_ref, master_target, global_scale, radius_scale, tree_id = _master(g, key, reference, i.outputs['Trunk Seed'], ts)
    self_object = g.node('GeometryNodeSelfObject', 'Source object frame, without self geometry dependency')
    self_info = g.node('GeometryNodeObjectInfo', 'Complete source matrix, including parent shear', transform_space='ORIGINAL')
    g.put(self_info.inputs['Object'], self_object.outputs['Self Object'])
    transport = _transport_group()
    leader_tree = _leader_group(samples, transport)
    branch_tree = _branch_group(samples, transport)
    finalize_tree = _finalize_group(samples)
    leaders = {int(value) for value in reference['leader_ids']}
    root_id = int(reference['leader_ids'][0])
    first = float(reference['first_source_u'])
    cut = float(reference['source_cuts'][str(root_id)])
    capacity = reference['first_branch_capacity_source_u']
    target_first = _random(g, tree_id, i.outputs['Branch Seed'], 4201, *capacity)
    moved_first = _mix(g, first, target_first, bs)
    built, frames = {}, {}
    pending = dict(axes)
    while pending:
        ready = sorted(identity for identity, axis in pending.items() if int(axis['parent']) < 0 or int(axis['parent']) in built)
        if not ready:
            raise ValueError('Recipe hierarchy contains missing parents or a cycle')
        for identity in ready:
            axis = pending.pop(identity)
            parent = int(axis['parent'])
            original_u = float(axis['parent_u'])
            attach_u = original_u
            if parent == root_id and identity in reference['primary_branch_ids']:
                if original_u <= first:
                    attach_u = g.math('MULTIPLY', moved_first, original_u / max(first, 1e-12))
                else:
                    attach_u = g.math('ADD', moved_first, g.math('MULTIPLY', g.math('SUBTRACT', cut, moved_first), (original_u - first) / max(cut - first, 1e-12)))
            if identity in leaders:
                axis_node = g.group(leader_tree, 'Semantic leader axis ' + str(identity))
                g.put(axis_node.inputs['Baseline Source'], sources[identity])
                for name, value in (('Reference Master', master_ref), ('Target Master', master_target), ('Strength', ts),
                                    ('Source Cut', reference['source_cuts'][str(identity)]),
                                    ('Phase Begin', reference['phase_intervals'][str(identity)][0]),
                                    ('Phase End', reference['phase_intervals'][str(identity)][1]),
                                    ('Global Scale', global_scale), ('Radius Scale', radius_scale),
                                    ('Has Parent', parent >= 0), ('Parent Source U', original_u)):
                    g.put(axis_node.inputs[name], value)
                if parent >= 0:
                    g.put(axis_node.inputs['Parent Baseline'], sources[parent])
                    g.put(axis_node.inputs['Parent Curve'], built[parent].outputs['Curve'])
            else:
                if parent < 0:
                    raise ValueError('All root axes must be explicit semantic leader axes')
                axis_node = g.group(branch_tree, 'Branch axis ' + str(identity))
                rid = int.from_bytes(hashlib.sha256(('pcgu/' + key + '/' + str(identity)).encode()).digest()[:4], 'little') & 0x7fffffff
                for name, value in (('Baseline Source', sources[identity]), ('Parent Baseline', sources[parent]),
                                    ('Parent Curve', built[parent].outputs['Curve']), ('Original Parent U', original_u),
                                    ('Attachment Source U', attach_u), ('Seed', i.outputs['Branch Seed']), ('Strength', bs),
                                    ('Random ID', rid), ('Global Scale', global_scale), ('Global Radius Scale', radius_scale)):
                    g.put(axis_node.inputs[name], value)
            axis_node.name = 'Axis_' + str(identity)
            finish = g.group(finalize_tree, 'Physical parent cap and native multiplier ' + str(identity))
            finish.name = 'Finalize_' + str(identity)
            for name, value in (('Curve', axis_node.outputs['Curve']), ('Axis ID', identity), ('Parent Axis', parent),
                                ('Is Leader', int(identity in leaders)), ('Attachment Source U', attach_u),
                                ('Original Parent U', original_u), ('Has Parent', parent >= 0), ('World Matrix', self_info.outputs['Transform'])):
                g.put(finish.inputs[name], value)
            if parent >= 0:
                g.put(finish.inputs['Parent Curve'], built[parent].outputs['Curve'])
            built[identity] = finish
            depth = 0
            ancestor = parent
            while ancestor >= 0:
                depth += 1
                ancestor = int(axes[ancestor]['parent'])
            if depth not in frames:
                frame = g.node('NodeFrame', 'Fixed topology depth ' + str(depth))
                frame.label = 'Depth ' + str(depth) + ' / surface-free curves'
                frames[depth] = frame
            axis_node.parent = frames[depth]; finish.parent = frames[depth]
            axis_node.location = (identity % 6 * 480, -(identity // 6) * 300)
            finish.location = (axis_node.location.x + 235, axis_node.location.y)
    join = g.node('GeometryNodeJoinGeometry', 'Single multi-spline curve contract')
    for identity in sorted(built):
        g.put(join.inputs['Geometry'], built[identity].outputs['Curve'])
    g.put(o.inputs['Curves'], join.outputs['Geometry'])
    g.tree['pcgu_recipe'] = key
    g.tree['pcgu_sample_count'] = samples
    g.tree['pcgu_axis_count'] = len(axes)
    g.tree['pcgu_profile_k'] = PROFILE_K
    g.tree['pcgu_profile_taper'] = PROFILE_TAPER
    g.tree['pcgu_parent_cap'] = PARENT_CAP
    g.tree['pcgu_leader_ids'] = sorted(leaders)
    g.tree['pcgu_transform_radius_policy'] = 'Program graph preserves physical base radii while normalizing M using current world length. Frozen author curves preserve M instead.'
    return _finish(g, 'Four random controls only. Continuous semantic leader and stable branch targets; one recursive physical radius cap, native multiplier output, no surface layer or legacy mode branches.')
