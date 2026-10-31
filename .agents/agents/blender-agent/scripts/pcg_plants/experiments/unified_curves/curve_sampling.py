"""Native world-density sampling at the curve generator's output boundary.

The accepted 65-point hierarchy remains the structure reference. This module
adds no random draw and never samples a parent from the reduced output. Radius
is interpolated as a native multiplier first, then decoded on the old world
arc and re-encoded against the new world polyline. No surface input is read.
"""
from __future__ import annotations

import bpy

from pcg_plants.build import Graph


DENSITY_PORT = 'Curve Segments per Unit'
SAMPLER_NAME = 'PCGU_CurveOutputSampling'
STAGE = 'pcg-unified-curve-output-density.v1'
PROFILE_K = .025
PROFILE_TAPER = .92
MIN_LENGTH = 1e-8
MAX_POINTS = 65537


def _transform(g, geometry, matrix, label):
    node = g.node('GeometryNodeTransform', label)
    node.inputs['Mode'].default_value = 'Matrix'
    g.put(node.inputs['Geometry'], geometry)
    g.put(node.inputs['Transform'], matrix)
    return node.outputs['Geometry']


def _curve_store(g, geometry, name, value, kind='FLOAT'):
    node = g.node('GeometryNodeStoreNamedAttribute', name, domain='CURVE', data_type=kind)
    g.put(node.inputs['Geometry'], geometry)
    node.inputs['Name'].default_value = name
    g.put(node.inputs['Value'], value)
    return node.outputs['Geometry']


def _set_radius(g, geometry, value, label):
    node = g.node('GeometryNodeSetCurveRadius', label)
    g.put(node.inputs['Curve'], geometry)
    g.put(node.inputs['Radius'], value)
    return node.outputs['Curve']


def _valid_open_curves(g, geometry, label):
    length = g.node('GeometryNodeSplineLength', label + ' world length').outputs['Length']
    positive = g.math('GREATER_THAN', length, MIN_LENGTH)
    finite = g.math('LESS_THAN', length, 3e37)
    valid = g.node('FunctionNodeBooleanMath', label + ' finite positive arc', operation='AND')
    g.put(valid.inputs[0], positive)
    g.put(valid.inputs[1], finite)
    invalid = g.node('FunctionNodeBooleanMath', label + ' reject cyclic or degenerate', operation='OR')
    g.put(invalid.inputs[0], g.math('LESS_THAN', valid.outputs[0], .5))
    g.put(invalid.inputs[1], g.node('GeometryNodeInputSplineCyclic').outputs['Cyclic'])
    delete = g.node('GeometryNodeDeleteGeometry', label, domain='CURVE')
    g.put(delete.inputs['Geometry'], geometry)
    g.put(delete.inputs['Selection'], invalid.outputs[0])
    return delete.outputs['Geometry']


def build_sampling_group(name=SAMPLER_NAME):
    """Return the one shared native output sampler, creating it if absent."""
    existing = bpy.data.node_groups.get(name)
    if existing is not None:
        if existing.get('pcgu_sampling_stage') != STAGE:
            raise ValueError('Unrelated node group already uses sampler name: ' + name)
        return existing
    g = Graph(name)
    g.input('Curves', 'NodeSocketGeometry')
    matrix_port = g.input('World Matrix', 'NodeSocketMatrix')
    matrix_port.force_non_field = True
    density_port = g.input(DENSITY_PORT, 'NodeSocketFloat', 4., 0., 128.,
                           description='Independent curve output segments per world unit. Zero gives one segment per valid spline.')
    density_port.force_non_field = True
    g.output('Curves')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    inverse = g.node('FunctionNodeInvertMatrix', 'Full source inverse; singular source produces empty output')
    g.put(inverse.inputs['Matrix'], inp.outputs['World Matrix'])
    # Guard before evaluation of length and radius fields as well as at output.
    geometry = g.switch(inverse.outputs['Invertible'], None, inp.outputs['Curves'])
    native = g.node('GeometryNodeInputRadius', 'Native multiplier is authoritative').outputs['Radius']
    geometry = g.store(geometry, 'pgx_curve_input_multiplier', native)
    world = _transform(g, geometry, inp.outputs['World Matrix'], 'Source local → WORLD exactly once')
    world = _set_radius(g, world, g.attr('pgx_curve_input_multiplier'),
                        'Undo implicit transform radius scale; retain multiplier')
    world = _valid_open_curves(g, world, 'Drop invalid reference splines individually')
    old_length = g.node('GeometryNodeSplineLength', 'Accepted reference world arc').outputs['Length']
    world = _curve_store(g, world, 'pgx_curve_reference_length', old_length)
    world = _curve_store(g, world, 'pgx_curve_density', inp.outputs[DENSITY_PORT])
    density = g.math('MINIMUM', g.math('MAXIMUM', inp.outputs[DENSITY_PORT], 0.), 128.)
    count = g.math('ADD', g.math('CEIL', g.math('MULTIPLY', g.attr('pgx_curve_reference_length'), density)), 1.)
    count = g.math('MINIMUM', g.math('MAXIMUM', count, 2.), MAX_POINTS)
    world = _curve_store(g, world, 'pgx_curve_sample_count', count, 'INT')
    # Parent attributes remain diagnostics of the accepted pre-sampling graph.
    # The sampler deliberately does not infer new parents from coarse geometry.
    world = g.store(world, 'pgx_curve_reference_parent_u', g.attr('pgx_parent_u'))
    resample = g.node('GeometryNodeResampleCurve', 'Independent curve modifier output density')
    resample.inputs['Mode'].default_value = 'Count'
    g.put(resample.inputs['Curve'], world)
    g.put(resample.inputs['Count'], g.attr('pgx_curve_sample_count', 'INT'))
    curve_of_point = g.node('GeometryNodeCurveOfPoint', 'Uniform sample index on ORIGINAL world arc')
    g.put(curve_of_point.inputs['Point Index'], g.node('GeometryNodeInputIndex').outputs['Index'])
    reference_u = g.math('DIVIDE', curve_of_point.outputs['Index in Curve'],
                         g.math('SUBTRACT', g.attr('pgx_curve_sample_count', 'INT'), 1.))
    sampled_multiplier = g.node('GeometryNodeInputRadius', 'Native interpolated multiplier before physical profile').outputs['Radius']
    old_reference = g.math('MULTIPLY', PROFILE_K, g.attr('pgx_curve_reference_length'))
    old_reference = g.math('MULTIPLY', old_reference,
                           g.math('SUBTRACT', 1., g.math('MULTIPLY', PROFILE_TAPER, reference_u)))
    sample_radius = g.math('MULTIPLY', old_reference, sampled_multiplier)
    sampled = g.store(resample.outputs['Curve'], 'pgx_curve_reference_u', reference_u)
    sampled = g.store(sampled, 'pgx_curve_reference_multiplier', sampled_multiplier)
    sampled = g.store(sampled, 'pgx_curve_sample_radius', sample_radius)
    sampled = _valid_open_curves(g, sampled, 'Drop collapsed coarse splines before normalization')
    new_length = g.node('GeometryNodeSplineLength', 'New world chord arc').outputs['Length']
    new_u = g.node('GeometryNodeSplineParameter', 'New world chord fraction').outputs['Factor']
    sampled = _curve_store(g, sampled, 'pgx_curve_output_length', new_length)
    sampled = g.store(sampled, 'pgx_u', new_u)
    sampled = g.store(sampled, 'pgx_world_u', g.attr('pgx_u'))
    sampled = g.store(sampled, 'pgx_world_length', g.attr('pgx_curve_output_length'))
    new_reference = g.math('MULTIPLY', PROFILE_K, g.attr('pgx_curve_output_length'))
    new_reference = g.math('MULTIPLY', new_reference,
                           g.math('SUBTRACT', 1., g.math('MULTIPLY', PROFILE_TAPER, g.attr('pgx_u'))))
    multiplier = g.math('DIVIDE', g.attr('pgx_curve_sample_radius'), new_reference)
    sampled = g.store(sampled, 'pgx_native_radius', multiplier)
    sampled = g.store(sampled, 'pgx_base_radius', g.attr('pgx_curve_sample_radius'))
    # A physical radius alias is useful to readers; no surface factor is baked.
    sampled = g.store(sampled, 'pgx_radius', g.attr('pgx_base_radius'))
    local = _transform(g, sampled, inverse.outputs['Matrix'], 'WORLD → source local once')
    local = _set_radius(g, local, g.attr('pgx_native_radius'),
                        'Final native Radius is re-encoded M, never inverse-scaled')
    g.put(out.inputs['Curves'], g.switch(inverse.outputs['Invertible'], None, local))
    g.tree['pcgu_sampling_stage'] = STAGE
    g.tree['pcgu_sampling_profile_k'] = PROFILE_K
    g.tree['pcgu_sampling_profile_taper'] = PROFILE_TAPER
    g.tree['pcgu_sampling_max_points'] = MAX_POINTS
    g.tree['pcgu_parent_attribute_domain'] = 'Reference Curves before output sampling; no new parent inference.'
    g.tree.description = ('World density only at the curve output boundary. Native M interpolation → old physical radius → new chord-length M. '
                          'No random, parent query or surface dependency.')
    g.tree.use_fake_user = True
    for node in g.tree.nodes:
        if node.type in {'MATH', 'VECT_MATH'}:
            node.hide = True
    return g.tree


def clone_with_curve_density(old_tree, name=None):
    """Clone an accepted root and append sampling after all 65-point logic.

    Input socket identities of the four random controls remain unchanged. The
    added ``Curve Segments per Unit`` is an independent precision control. The
    extra ``Reference Curves`` output exposes exactly the unchanged pre-sampler
    geometry so structure, seed isolation and parent caps can be checked there.
    """
    if old_tree is None or old_tree.bl_idname != 'GeometryNodeTree':
        raise ValueError('Expected an accepted geometry-node curve root')
    inputs = {s.name for s in old_tree.interface.items_tree
              if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}
    required = {'Trunk Seed', 'Trunk Strength', 'Branch Seed', 'Branch Strength'}
    if not required.issubset(inputs):
        raise ValueError('The accepted root lacks the four curve random controls')
    if DENSITY_PORT in inputs or old_tree.get('pcgu_curve_density_stage'):
        raise ValueError('The root already has a curve output density stage')
    if name is not None and bpy.data.node_groups.get(name) is not None:
        raise ValueError('Destination curve root already exists: ' + name)
    old_outputs = [n for n in old_tree.nodes if n.type == 'GROUP_OUTPUT']
    active = [n for n in old_outputs if n.is_active_output]
    old_output = active[0] if active else (old_outputs[0] if len(old_outputs) == 1 else None)
    if old_output is None or 'Curves' not in old_output.inputs or not old_output.inputs['Curves'].is_linked:
        raise ValueError('Expected a linked Curves output on the accepted root')
    tree = old_tree.copy()
    tree.name = name or (old_tree.name + '_CurveDensity')
    try:
        g = Graph.__new__(Graph)
        g.tree = tree
        g.index = len(tree.nodes)
        density = g.input(DENSITY_PORT, 'NodeSocketFloat', 4., 0., 128.,
                           description='Independent curve output segments per world unit. Structure uses the unchanged internal 65-point reference.')
        density.force_non_field = True
        existing_outputs = {s.name for s in tree.interface.items_tree
                            if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT'}
        if 'Reference Curves' not in existing_outputs:
            g.output('Reference Curves')
        output = tree.nodes[old_output.name]
        original_curve = output.inputs['Curves'].links[0].from_socket
        input_node = next(n for n in tree.nodes if n.type == 'GROUP_INPUT')
        self_object = g.node('GeometryNodeSelfObject', 'Sampler source object frame only')
        info = g.node('GeometryNodeObjectInfo', 'Sampler full source MATRIX; no self geometry', transform_space='ORIGINAL')
        g.put(info.inputs['Object'], self_object.outputs['Self Object'])
        sampler = g.group(build_sampling_group(), 'Output curve precision; internal hierarchy unchanged')
        sampler.name = 'Curve_Output_Density'
        g.put(sampler.inputs['Curves'], original_curve)
        g.put(sampler.inputs['World Matrix'], info.outputs['Transform'])
        g.put(sampler.inputs[DENSITY_PORT], input_node.outputs[DENSITY_PORT])
        g.put(output.inputs['Curves'], sampler.outputs['Curves'])
        g.put(output.inputs['Reference Curves'], original_curve)
        frame = g.node('NodeFrame', 'Curve output precision')
        frame.label = 'Curve output density / original hierarchy stays at 65 points'
        frame.use_custom_color = True
        frame.color = (.20, .36, .30)
        for index, node in enumerate((self_object, info, sampler)):
            node.parent = frame
            node.location = (index * 240., 0.)
        tree['pcgu_curve_density_stage'] = STAGE
        tree['pcgu_curve_density_source'] = old_tree.name
        tree['pcgu_curve_density_sampler'] = SAMPLER_NAME
        tree['pcgu_curve_density_reference_output'] = 'Reference Curves'
        tree.description = ('Accepted fixed-topology 65-point structure with independent curve output segments per world unit. '
                            'Four random controls plus one curve precision input; no surface dependency.')
        tree.use_fake_user = True
        tree.is_modifier = True
        return tree
    except Exception:
        bpy.data.node_groups.remove(tree)
        raise
