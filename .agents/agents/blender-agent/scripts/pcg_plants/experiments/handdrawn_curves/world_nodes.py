import bpy
from pcg_plants.build import Graph


def switch(g, flag, false, true, kind='GEOMETRY'):
    node = g.node('GeometryNodeSwitch', input_type=kind)
    g.put(node.inputs['Switch'], flag)
    g.put(node.inputs['False'], false)
    g.put(node.inputs['True'], true)
    return node.outputs[0]


def transform(g, geometry, matrix):
    node = g.node('GeometryNodeTransform')
    g.put(node.inputs['Mode'], 'Matrix')
    g.put(node.inputs['Geometry'], geometry)
    g.put(node.inputs['Transform'], matrix)
    return node.outputs['Geometry']


def store_curve_int(g, geometry, name, value):
    node = g.node(
        'GeometryNodeStoreNamedAttribute',
        domain='CURVE',
        data_type='INT',
    )
    g.put(node.inputs['Geometry'], geometry)
    g.put(node.inputs['Name'], name)
    g.put(node.inputs['Value'], value)
    return node.outputs['Geometry']


def source_group():
    g = Graph('PCHW_SourceWorld')

    source_object = g.input('Source Curve', 'NodeSocketObject', None, None, None)
    root_radius = g.input('Root Radius', 'NodeSocketFloat', 0.18, 0.0, None)
    tip_ratio = g.input('Tip Ratio', 'NodeSocketFloat', 0.08, 0.0, 1.0)
    use_curve_radius = g.input('Use Curve Radius', 'NodeSocketBool', True, None, None)
    radius_scale = g.input('Radius Scale', 'NodeSocketFloat', 1.0, 0.0, None)
    layer_id = g.input('Layer ID', 'NodeSocketInt', 0, None, None)
    axis_offset = g.input('Axis Offset', 'NodeSocketInt', 0, None, None)
    longitudinal_samples = g.input('Longitudinal Samples', 'NodeSocketInt', 65, 3, 257)

    for socket in (
        root_radius,
        tip_ratio,
        use_curve_radius,
        radius_scale,
        layer_id,
        axis_offset,
        longitudinal_samples,
    ):
        if socket is not None and hasattr(socket, 'force_non_field'):
            socket.force_non_field = True

    curves_out = g.output('Curves', 'NodeSocketGeometry')
    spline_count_out = g.output('Source Spline Count', 'NodeSocketInt')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    source_object = inp.outputs['Source Curve']
    root_radius = inp.outputs['Root Radius']
    tip_ratio = inp.outputs['Tip Ratio']
    use_curve_radius = inp.outputs['Use Curve Radius']
    radius_scale = inp.outputs['Radius Scale']
    layer_id = inp.outputs['Layer ID']
    axis_offset = inp.outputs['Axis Offset']
    longitudinal_samples = inp.outputs['Longitudinal Samples']
    curves_out, spline_count_out = out.inputs['Curves'], out.inputs['Source Spline Count']

    info = g.node(
        'GeometryNodeObjectInfo',
        transform_space='ORIGINAL',
    )
    g.put(info.inputs['Object'], source_object)
    info.inputs['As Instance'].default_value = False

    separate = g.node('GeometryNodeSeparateComponents')
    g.put(separate.inputs['Geometry'], info.outputs['Geometry'])
    raw_curve = separate.outputs['Curve']

    domain_size = g.node('GeometryNodeAttributeDomainSize', component='CURVE')
    g.put(domain_size.inputs['Geometry'], raw_curve)
    g.put(spline_count_out, domain_size.outputs['Spline Count'])

    index = g.node('GeometryNodeInputIndex').outputs[0]

    geom = store_curve_int(g, raw_curve, 'pgx_source_spline', index)
    geom = store_curve_int(g, geom, 'pgx_layer', layer_id)
    axis_index = g.math('ADD', axis_offset, index)
    geom = store_curve_int(g, geom, 'pgx_axis', axis_index)

    input_radius = g.node('GeometryNodeInputRadius').outputs['Radius']
    geom = g.store(geom, 'pch_native_radius', input_radius, kind='FLOAT')

    geom = transform(g, geom, info.outputs['Transform'])

    cyclic = g.node('GeometryNodeInputSplineCyclic').outputs['Cyclic']
    spline_length = g.node('GeometryNodeSplineLength').outputs['Length']
    too_short = g.math('LESS_THAN', spline_length, 1e-7)
    invalid = g.node('FunctionNodeBooleanMath', operation='OR')
    g.put(invalid.inputs[0], cyclic)
    g.put(invalid.inputs[1], too_short)

    delete = g.node('GeometryNodeDeleteGeometry', domain='CURVE')
    g.put(delete.inputs['Geometry'], geom)
    g.put(delete.inputs['Selection'], invalid.outputs[0])
    geom = delete.outputs['Geometry']

    resample = g.node('GeometryNodeResampleCurve')
    g.put(resample.inputs['Curve'], geom)
    g.put(resample.inputs['Mode'], 'Count')
    g.put(resample.inputs['Count'], longitudinal_samples)
    geom = resample.outputs['Curve']

    u = g.node('GeometryNodeSplineParameter').outputs['Factor']
    one_minus_u = g.math('SUBTRACT', 1.0, u)
    tip_term = g.math('MULTIPLY', u, tip_ratio)
    taper = g.math('ADD', one_minus_u, tip_term)

    native_radius = g.attr('pch_native_radius', kind='FLOAT')
    native_multiplier = switch(g, use_curve_radius, 1.0, native_radius, kind='FLOAT')

    requested = g.math('MULTIPLY', root_radius, taper)
    requested = g.math('MULTIPLY', requested, native_multiplier)
    requested = g.math('MAXIMUM', requested, 1e-5)
    requested = g.math('MULTIPLY', requested, radius_scale)

    geom = g.store(geom, 'pgx_u', u, kind='FLOAT')
    geom = g.store(geom, 'pgx_requested_radius', requested, kind='FLOAT')
    geom = g.store(geom, 'pgx_radius', requested, kind='FLOAT')

    world_position = g.node('GeometryNodeInputPosition').outputs['Position']
    geom = g.store(geom, 'pgx_world_position', world_position, kind='FLOAT_VECTOR')

    geom = g.store(geom, 'pgx_parent_axis', -1, kind='INT')
    geom = g.store(geom, 'pgx_parent_u', 0.0, kind='FLOAT')
    geom = g.store(geom, 'pgx_parent_radius', 0.0, kind='FLOAT')
    geom = g.store(geom, 'pgx_parent_distance', -1.0, kind='FLOAT')

    geom = g.store(
        geom,
        'pgx_source_spline',
        g.attr('pgx_source_spline', kind='INT'),
        kind='INT',
    )
    geom = g.store(
        geom,
        'pgx_layer',
        g.attr('pgx_layer', kind='INT'),
        kind='INT',
    )
    geom = g.store(
        geom,
        'pgx_axis',
        g.attr('pgx_axis', kind='INT'),
        kind='INT',
    )

    set_radius = g.node('GeometryNodeSetCurveRadius')
    g.put(set_radius.inputs['Curve'], geom)
    g.put(set_radius.inputs['Radius'], g.attr('pgx_radius', kind='FLOAT'))
    g.put(curves_out, set_radius.outputs['Curve'])

    g.tree.description = (
        'PCHW world-space source curves with per-point source metadata.'
    )
    g.tree.use_fake_user = True

    return g.tree


def tree_group(source_tree, parent_tree, surface_tree, binding):
    from .world_assembly import tree_group as assemble
    return assemble(source_tree, parent_tree, surface_tree, binding)


def sample_index(g, geometry, domain, index, value, kind='FLOAT'):
    node = g.node('GeometryNodeSampleIndex', data_type=kind, domain=domain)
    g.put(node.inputs['Geometry'], geometry)
    g.put(node.inputs['Value'], value)
    g.put(node.inputs['Index'], index)
    return node.outputs['Value']


def parent_group():
    g = Graph('PCHW_ParentRadius')

    curves_port = g.input('Curves', 'NodeSocketGeometry', None, None, None)
    parent_curves_port = g.input('Parent Curves', 'NodeSocketGeometry', None, None, None)
    radius_limit_port = g.input('Branch Radius Limit', 'NodeSocketFloat', 0.8, 0.05, 0.95)
    search_distance_port = g.input(
        'Parent Search Distance', 'NodeSocketFloat', 0.15, 0.0, 1000.0
    )

    for socket in (radius_limit_port, search_distance_port):
        if socket is not None and hasattr(socket, 'force_non_field'):
            socket.force_non_field = True

    curves_out = g.output('Curves', 'NodeSocketGeometry')

    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    curves = inp.outputs['Curves']
    parent_curves = inp.outputs['Parent Curves']
    radius_limit = inp.outputs['Branch Radius Limit']
    search_distance = inp.outputs['Parent Search Distance']
    curves_out = out.inputs['Curves']

    input_index = g.node('GeometryNodeInputIndex').outputs[0]
    input_position = g.node('GeometryNodeInputPosition').outputs['Position']

    curve_of_point = g.node('GeometryNodeCurveOfPoint')
    g.put(curve_of_point.inputs['Point Index'], input_index)
    index_in_curve = curve_of_point.outputs['Index in Curve']

    negate_index = g.node('FunctionNodeIntegerMath', operation='MULTIPLY')
    g.put(negate_index.inputs[0], index_in_curve)
    g.put(negate_index.inputs[1], -1)

    offset_point = g.node('GeometryNodeOffsetPointInCurve')
    g.put(offset_point.inputs['Point Index'], input_index)
    g.put(offset_point.inputs['Offset'], negate_index.outputs[0])
    first_index = offset_point.outputs['Point Index']

    root_position = sample_index(
        g, curves, 'POINT', first_index, input_position, 'FLOAT_VECTOR'
    )
    root_requested = sample_index(
        g, curves, 'POINT', first_index, g.attr('pgx_radius', kind='FLOAT'), 'FLOAT'
    )

    geom = g.store(curves, 'pch_root_position', root_position, kind='FLOAT_VECTOR')
    geom = g.store(geom, 'pch_requested_root', root_requested, kind='FLOAT')

    query_root_position = g.attr('pch_root_position', kind='FLOAT_VECTOR')
    query_requested_root = g.attr('pch_requested_root', kind='FLOAT')

    curve_to_mesh = g.node('GeometryNodeCurveToMesh')
    g.put(curve_to_mesh.inputs['Curve'], parent_curves)
    parent_mesh = curve_to_mesh.outputs['Mesh']

    edge_count_node = g.node('GeometryNodeAttributeDomainSize', component='MESH')
    g.put(edge_count_node.inputs['Geometry'], parent_mesh)
    edge_count = edge_count_node.outputs['Edge Count']

    nearest = g.node('GeometryNodeSampleNearest', domain='EDGE')
    g.put(nearest.inputs['Geometry'], parent_mesh)
    g.put(nearest.inputs['Sample Position'], query_root_position)
    edge_index = nearest.outputs['Index']

    edge_vertices = g.node('GeometryNodeInputMeshEdgeVertices')
    vertex1 = edge_vertices.outputs['Vertex Index 1']
    vertex2 = edge_vertices.outputs['Vertex Index 2']
    position1 = edge_vertices.outputs['Position 1']
    position2 = edge_vertices.outputs['Position 2']

    a = sample_index(g, parent_mesh, 'EDGE', edge_index, position1, 'FLOAT_VECTOR')
    b = sample_index(g, parent_mesh, 'EDGE', edge_index, position2, 'FLOAT_VECTOR')
    vertex1 = sample_index(g, parent_mesh, 'EDGE', edge_index, vertex1, 'INT')
    vertex2 = sample_index(g, parent_mesh, 'EDGE', edge_index, vertex2, 'INT')

    radius_a = sample_index(
        g, parent_mesh, 'POINT', vertex1, g.attr('pgx_radius', kind='FLOAT'), 'FLOAT'
    )
    radius_b = sample_index(
        g, parent_mesh, 'POINT', vertex2, g.attr('pgx_radius', kind='FLOAT'), 'FLOAT'
    )
    u_a = sample_index(
        g, parent_mesh, 'POINT', vertex1, g.attr('pgx_u', kind='FLOAT'), 'FLOAT'
    )
    u_b = sample_index(
        g, parent_mesh, 'POINT', vertex2, g.attr('pgx_u', kind='FLOAT'), 'FLOAT'
    )
    axis = sample_index(
        g, parent_mesh, 'POINT', vertex1, g.attr('pgx_axis', kind='INT'), 'INT'
    )

    d = g.node('ShaderNodeVectorMath', operation='SUBTRACT')
    g.put(d.inputs[0], b)
    g.put(d.inputs[1], a)
    delta = d.outputs['Vector']

    dot_d = g.node('ShaderNodeVectorMath', operation='DOT_PRODUCT')
    g.put(dot_d.inputs[0], delta)
    g.put(dot_d.inputs[1], delta)
    denominator = g.math('MAXIMUM', dot_d.outputs['Value'], 1e-15)

    root_minus_a = g.node('ShaderNodeVectorMath', operation='SUBTRACT')
    g.put(root_minus_a.inputs[0], query_root_position)
    g.put(root_minus_a.inputs[1], a)

    numerator = g.node('ShaderNodeVectorMath', operation='DOT_PRODUCT')
    g.put(numerator.inputs[0], root_minus_a.outputs['Vector'])
    g.put(numerator.inputs[1], delta)

    t = g.math('DIVIDE', numerator.outputs['Value'], denominator)
    t = g.math('MAXIMUM', t, 0.0)
    t = g.math('MINIMUM', t, 1.0)

    closest_offset = g.node('ShaderNodeVectorMath', operation='SCALE')
    g.put(closest_offset.inputs[0], delta)
    g.put(closest_offset.inputs['Scale'], t)

    closest_sum = g.node('ShaderNodeVectorMath', operation='ADD')
    g.put(closest_sum.inputs[0], a)
    g.put(closest_sum.inputs[1], closest_offset.outputs['Vector'])
    closest = closest_sum.outputs['Vector']

    distance_node = g.node('ShaderNodeVectorMath', operation='DISTANCE')
    g.put(distance_node.inputs[0], query_root_position)
    g.put(distance_node.inputs[1], closest)
    distance = distance_node.outputs['Value']

    radius_span = g.math('SUBTRACT', radius_b, radius_a)
    parent_radius = g.math('MULTIPLY', t, radius_span)
    parent_radius = g.math('ADD', radius_a, parent_radius)

    u_span = g.math('SUBTRACT', u_b, u_a)
    parent_u = g.math('MULTIPLY', t, u_span)
    parent_u = g.math('ADD', u_a, parent_u)

    has_edge = g.node('FunctionNodeCompare', data_type='FLOAT', operation='GREATER_THAN')
    g.put(has_edge.inputs[0], edge_count)
    g.put(has_edge.inputs[1], 0)

    within_distance = g.node(
        'FunctionNodeCompare', data_type='FLOAT', operation='LESS_EQUAL'
    )
    g.put(within_distance.inputs[0], distance)
    g.put(within_distance.inputs[1], search_distance)

    has_parent = g.node('FunctionNodeBooleanMath', operation='AND')
    g.put(has_parent.inputs[0], has_edge.outputs[0])
    g.put(has_parent.inputs[1], within_distance.outputs[0])

    limit = g.math('MAXIMUM', radius_limit, 0.05)
    limit = g.math('MINIMUM', limit, 0.95)

    limit_radius = g.math('MULTIPLY', parent_radius, limit)
    own_root = g.math('MAXIMUM', query_requested_root, 1e-20)
    ratio = g.math('DIVIDE', limit_radius, own_root)
    factor = g.math('MINIMUM', ratio, 1.0)
    factor = switch(g, has_parent.outputs[0], 1.0, factor, kind='FLOAT')

    final_radius = g.math('MULTIPLY', g.attr('pgx_requested_radius'), factor)
    geom = g.store(geom, 'pgx_radius', final_radius, kind='FLOAT')

    parent_axis = switch(g, has_parent.outputs[0], -1, axis, kind='INT')
    parent_u_value = switch(g, has_parent.outputs[0], 0.0, parent_u, kind='FLOAT')
    parent_radius_value = switch(
        g, has_parent.outputs[0], 0.0, parent_radius, kind='FLOAT'
    )
    parent_distance_value = switch(
        g, has_edge.outputs[0], -1.0, distance, kind='FLOAT'
    )

    geom = g.store(geom, 'pgx_parent_axis', parent_axis, kind='INT')
    geom = g.store(geom, 'pgx_parent_u', parent_u_value, kind='FLOAT')
    geom = g.store(geom, 'pgx_parent_radius', parent_radius_value, kind='FLOAT')
    geom = g.store(geom, 'pgx_parent_distance', parent_distance_value, kind='FLOAT')
    geom = g.store(geom, 'pgx_parent_limit_scale', factor, kind='FLOAT')

    set_radius = g.node('GeometryNodeSetCurveRadius')
    g.put(set_radius.inputs['Curve'], geom)
    g.put(set_radius.inputs['Radius'], g.attr('pgx_radius', kind='FLOAT'))
    g.put(curves_out, set_radius.outputs['Curve'])

    g.tree.description = (
        'PCHW child curves tapered against nearest parent branch segment.'
    )
    g.tree.use_fake_user = True

    return g.tree
