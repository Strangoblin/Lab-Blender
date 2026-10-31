"""One world-space circular sweep for program, native and edited curves."""
import bpy

from pcg_plants.build import Graph


def _switch(g, flag, false, true, kind='GEOMETRY'):
    node = g.node('GeometryNodeSwitch', input_type=kind)
    for name, value in (('Switch', flag), ('False', false), ('True', true)):
        g.put(node.inputs[name], value)
    return node.outputs[0]


def _transform(g, geometry, matrix, label):
    node = g.node('GeometryNodeTransform', label)
    node.inputs['Mode'].default_value = 'Matrix'
    g.put(node.inputs['Geometry'], geometry)
    g.put(node.inputs['Transform'], matrix)
    return node.outputs['Geometry']


def _set_radius(g, geometry, radius, label):
    node = g.node('GeometryNodeSetCurveRadius', label)
    g.put(node.inputs['Curve'], geometry)
    g.put(node.inputs['Radius'], radius)
    return node.outputs['Curve']


def _point(g, value, matrix):
    node = g.node('FunctionNodeTransformPoint')
    g.put(node.inputs['Vector'], value)
    g.put(node.inputs['Transform'], matrix)
    return node.outputs['Vector']


def build_surface_group(name='PCGU_Surface'):
    """Build a shared modifier group; its source always contains base curves."""
    g = Graph(name)
    for label, kind, default, lo, hi in (
            ('Curve', 'NodeSocketObject', None, None, None),
            ('Surface Seed', 'NodeSocketInt', 0, 0, 1000000),
            ('Surface Strength', 'NodeSocketFloat', 0.0, 0.0, 1.0),
            ('Quality', 'NodeSocketFloat', 4.0, 0.0, 128.0),
            ('Radial Segments', 'NodeSocketInt', 8, 3, 64),
            ('Material', 'NodeSocketMaterial', None, None, None)):
        port = g.input(label, kind, default, lo, hi)
        if label == 'Quality':
            port.description = 'Longitudinal segments per world unit; 0 gives one segment per spline.'
        elif label == 'Radial Segments':
            port.description = 'Independent circular profile resolution; not scaled by world length.'
        if hasattr(port, 'force_non_field'):
            port.force_non_field = True
    for label, default in (
            ('Noise Row 0', (1.0, 0.0, 0.0)),
            ('Noise Row 1', (0.0, 1.0, 0.0)),
            ('Noise Row 2', (0.0, 0.0, 1.0)),
            ('Noise Offset', (0.0, 0.0, 0.0))):
        port = g.input(label, 'NodeSocketVector', default)
        port.hide_in_modifier = True
        port.force_non_field = True
        port.description = 'Internal source-local to shared noise-frame mapping.'
    for label in ('Geometry', 'Base Curves', 'Surface Curves', 'Debug Lines'):
        g.output(label)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')

    def section(title, color, first):
        nodes = list(g.tree.nodes)[first:]
        frame = g.node('NodeFrame', title)
        frame.label = title
        frame.use_custom_color = True
        frame.color = color
        for node in nodes:
            if node.parent is None:
                node.parent = frame

    start = len(g.tree.nodes)
    info = g.node('GeometryNodeObjectInfo', 'Complete source matrix', transform_space='ORIGINAL')
    g.put(info.inputs['Object'], inp.outputs['Curve'])
    info.inputs['As Instance'].default_value = False
    realize = g.node('GeometryNodeRealizeInstances')
    g.put(realize.inputs['Geometry'], info.outputs['Geometry'])
    components = g.node('GeometryNodeSeparateComponents')
    g.put(components.inputs['Geometry'], realize.outputs['Geometry'])
    geometry = components.outputs['Curve']
    # Native Radius is authoritative, including an author's later
    # Set Curve Radius node. Never prefer a possibly stale named cache.
    multiplier = g.node('GeometryNodeInputRadius', 'Authoritative native multiplier').outputs['Radius']
    geometry = g.store(geometry, 'pgx_native_radius', multiplier)
    axis = g.node('GeometryNodeInputNamedAttribute', 'Optional program axis', data_type='INT')
    axis.inputs['Name'].default_value = 'pgx_axis'
    index = g.node('GeometryNodeInputIndex').outputs[0]
    observed_axis = _switch(g, axis.outputs['Exists'], index, axis.outputs['Attribute'], 'INT')
    store_axis = g.node('GeometryNodeStoreNamedAttribute', 'Observed spline index fallback', data_type='INT', domain='CURVE')
    g.put(store_axis.inputs['Geometry'], geometry)
    store_axis.inputs['Name'].default_value = 'pgx_axis'
    g.put(store_axis.inputs['Value'], observed_axis)
    geometry = _transform(g, store_axis.outputs['Geometry'], info.outputs['Transform'], 'Source local to WORLD')
    geometry = _set_radius(g, geometry, g.attr('pgx_native_radius'),
                           'Restore native control radii after source matrix')
    inverse_source = g.node('FunctionNodeInvertMatrix', 'Full source inverse for continuous detail field')
    g.put(inverse_source.inputs['Matrix'], info.outputs['Transform'])
    length = g.node('GeometryNodeSplineLength').outputs['Length']
    cyclic = g.node('GeometryNodeInputSplineCyclic').outputs['Cyclic']
    invalid = g.node('FunctionNodeBooleanMath', operation='OR')
    g.put(invalid.inputs[0], cyclic)
    g.put(invalid.inputs[1], g.math('LESS_THAN', length, 1e-7))
    delete = g.node('GeometryNodeDeleteGeometry', 'Reject invalid splines individually', domain='CURVE')
    g.put(delete.inputs['Geometry'], geometry)
    g.put(delete.inputs['Selection'], invalid.outputs[0])
    geometry = g.store(delete.outputs['Geometry'], 'pgx_source_length', length)
    section('Source → world / capture native multiplier', (.18, .35, .30), start)

    start = len(g.tree.nodes)
    quality = g.math('MINIMUM', g.math('MAXIMUM', inp.outputs['Quality'], 0.), 128.)
    radial = g.math('MINIMUM', g.math('MAXIMUM', inp.outputs['Radial Segments'], 3), 64)
    # Quality is world-length segment density, not a preset. Count is the
    # number of points: one longitudinal segment per spline when Quality is 0.
    samples = g.math('CEIL', g.math('MULTIPLY', g.attr('pgx_source_length'), quality))
    samples = g.math('ADD', samples, 1.)
    samples = g.math('MINIMUM', g.math('MAXIMUM', samples, 2.), 65537.)
    store_count = g.node('GeometryNodeStoreNamedAttribute',
                         'World-length segment count per valid source spline',
                         data_type='INT', domain='CURVE')
    g.put(store_count.inputs['Geometry'], geometry)
    store_count.inputs['Name'].default_value = 'pgx_sample_count'
    g.put(store_count.inputs['Value'], samples)
    geometry = store_count.outputs['Geometry']
    sample_count = g.node('GeometryNodeInputNamedAttribute', 'Sampled segment count', data_type='INT')
    sample_count.inputs['Name'].default_value = 'pgx_sample_count'
    resample = g.node('GeometryNodeResampleCurve', 'World-length density controls longitudinal segments only')
    resample.inputs['Mode'].default_value = 'Count'
    g.put(resample.inputs['Curve'], geometry)
    g.put(resample.inputs['Count'], sample_count.outputs['Attribute'])
    # Let native Radius use its own spline interpolation (including Cardinal /
    # B-spline) before freezing the sampled multiplier as an ordinary field.
    geometry = g.store(resample.outputs['Curve'], 'pgx_native_radius',
                       g.node('GeometryNodeInputRadius', 'Native interpolated multiplier').outputs['Radius'])
    # Normalized target sampling reference from the actual sampled curve, not
    # a remeasured coarse chord length, so radius taper is quality-independent.
    curve_of_point = g.node('GeometryNodeCurveOfPoint', 'Sampled index within source spline')
    g.put(curve_of_point.inputs['Point Index'], index)
    u = g.math('DIVIDE', curve_of_point.outputs['Index in Curve'],
               g.math('SUBTRACT', sample_count.outputs['Attribute'], 1.))
    reference = g.math('MULTIPLY', .025, g.attr('pgx_source_length'))
    reference = g.math('MULTIPLY', reference, g.math('SUBTRACT', 1., g.math('MULTIPLY', .92, u)))
    base_radius = g.math('MULTIPLY', reference, g.attr('pgx_native_radius'))
    geometry = g.store(geometry, 'pgx_reference_u', u)
    geometry = g.store(geometry, 'pgx_u', u)
    geometry = g.store(geometry, 'pgx_base_radius', base_radius)
    geometry = g.store(geometry, 'pgx_radius', g.attr('pgx_base_radius'))
    position = g.node('GeometryNodeInputPosition').outputs['Position']
    geometry = g.store(geometry, 'pgx_world_position', position, 'FLOAT_VECTOR')
    base_curve = _set_radius(g, geometry, g.attr('pgx_native_radius'), 'Base output retains editable multiplier')
    section('Common radius profile / world-length density', (.32, .27, .15), start)

    start = len(g.tree.nodes)
    local = _point(g, position, inverse_source.outputs['Matrix'])
    rows = []
    for j in range(3):
        node = g.node('ShaderNodeVectorMath', 'Shared noise frame row ' + str(j), operation='DOT_PRODUCT')
        g.put(node.inputs[0], inp.outputs['Noise Row ' + str(j)])
        g.put(node.inputs[1], local)
        rows.append(node.outputs['Value'])
    coordinate = g.vector('ADD', g.combine(*rows), inp.outputs['Noise Offset'])
    noise = g.node('ShaderNodeTexNoise', 'Continuous source-frame field; no spline or point IDs', noise_dimensions='4D')
    g.put(noise.inputs['Vector'], coordinate)
    seed = inp.outputs['Surface Seed']
    frequency = g.math('SINE', g.math('MULTIPLY', seed, .73))
    frequency = g.math('FRACT', g.math('MULTIPLY', frequency, 123.45))
    frequency = g.math('ADD', .5, g.math('MULTIPLY', .5, frequency))
    g.put(noise.inputs['Scale'], frequency)
    g.put(noise.inputs['W'], g.math('MULTIPLY', seed, .137))
    noise.inputs['Detail'].default_value = 1.0
    fac = g.math('MINIMUM', g.math('MAXIMUM', noise.outputs['Fac'], 0.), 1.)
    strength = g.math('MINIMUM', g.math('MAXIMUM', inp.outputs['Surface Strength'], 0.), 1.)
    deviation = g.math('SUBTRACT', g.math('MULTIPLY', 2., fac), 1.)
    factor = g.math('ADD', 1., g.math('MULTIPLY', g.math('MULTIPLY', .1, strength), deviation))
    surface = g.store(base_curve, 'pgx_surface_factor', factor)
    surface = g.store(surface, 'pgx_radius', g.math('MULTIPLY', g.attr('pgx_base_radius'), g.attr('pgx_surface_factor')))
    surface = _set_radius(g, surface, g.attr('pgx_radius'), 'Derived final WORLD radius')
    circle = g.node('GeometryNodeCurvePrimitiveCircle', 'Unit circular profile', mode='RADIUS')
    circle.inputs['Radius'].default_value = 1.
    g.put(circle.inputs['Resolution'], radial)
    sweep = g.node('GeometryNodeCurveToMesh', 'Radius read exactly once by explicit Scale')
    g.put(sweep.inputs['Curve'], surface)
    g.put(sweep.inputs['Profile Curve'], circle.outputs['Curve'])
    input_radius = g.node('GeometryNodeInputRadius').outputs['Radius']
    g.put(sweep.inputs['Scale'], input_radius)
    sweep.inputs['Fill Caps'].default_value = True
    smooth = g.node('GeometryNodeSetShadeSmooth', 'Uniform smooth normals')
    g.put(smooth.inputs['Mesh'], sweep.outputs['Mesh'])
    smooth.inputs['Shade Smooth'].default_value = True
    material = g.node('GeometryNodeSetMaterial')
    g.put(material.inputs['Geometry'], smooth.outputs['Mesh'])
    g.put(material.inputs['Material'], inp.outputs['Material'])
    wire = g.node('GeometryNodeCurveToMesh', 'Centerlines only; never reverse a surface mesh')
    g.put(wire.inputs['Curve'], surface)
    section('Bounded detail field / circular sweep', (.27, .29, .42), start)

    start = len(g.tree.nodes)
    self_object = g.node('GeometryNodeSelfObject')
    host_info = g.node('GeometryNodeObjectInfo', 'Host full matrix only', transform_space='ORIGINAL')
    g.put(host_info.inputs['Object'], self_object.outputs['Self Object'])
    host_info.inputs['As Instance'].default_value = False
    inverse_host = g.node('FunctionNodeInvertMatrix', 'WORLD → host output boundary')
    g.put(inverse_host.inputs['Matrix'], host_info.outputs['Transform'])
    valid = g.node('FunctionNodeBooleanMath', operation='AND')
    g.put(valid.inputs[0], inverse_host.outputs['Invertible'])
    g.put(valid.inputs[1], inverse_source.outputs['Invertible'])
    outputs = (
        ('Geometry', material.outputs['Geometry']), ('Base Curves', base_curve),
        ('Surface Curves', surface), ('Debug Lines', wire.outputs['Mesh']))
    for label, value in outputs:
        value = _transform(g, value, inverse_host.outputs['Matrix'], 'Final inverse host once: ' + label)
        if label == 'Base Curves':
            value = _set_radius(g, value, g.attr('pgx_native_radius'), 'Restore multiplier after host inverse')
        elif label == 'Surface Curves':
            value = _set_radius(g, value, g.attr('pgx_radius'), 'Expose derived WORLD radius after host inverse')
        g.put(out.inputs[label], _switch(g, valid.outputs[0], None, value))
    section('Final output boundary / invalid matrix guard', (.36, .20, .22), start)
    inp.location = (-1100., 600.)
    out.location = (2500., 600.)
    g.tree.description = 'Single curve source; multiplier profile once, WORLD circular sweep, bounded source-frame details.'
    g.tree.is_modifier = True
    g.tree.use_fake_user = True
    return g.tree
