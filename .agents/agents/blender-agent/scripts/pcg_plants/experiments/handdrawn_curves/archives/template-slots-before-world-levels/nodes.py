"""Input-curve resampling and radius for hand-drawn tree sources."""
import math

import bpy
from pcg_plants.build import Graph


def switch(g, flag, false, true, kind='GEOMETRY'):
    n = g.node('GeometryNodeSwitch', 'Explicit ' + kind.lower() + ' selection', input_type=kind)
    for name, value in (('Switch', flag), ('False', false), ('True', true)):
        g.put(n.inputs[name], value)
    return n.outputs[0]


def source_group():
    g = Graph('PCH_SourceCurve')
    for name, kind, default, lo, hi in [
            ('Source Curve', 'NodeSocketObject', None, None, None),
            ('Root Radius', 'NodeSocketFloat', .18, .0001, None),
            ('Tip Ratio', 'NodeSocketFloat', .08, .001, 1.),
            ('Use Curve Radius', 'NodeSocketBool', False, None, None),
            ('Radius Scale', 'NodeSocketFloat', 1., .1, 4.),
            ('Axis ID', 'NodeSocketInt', 0, None, None),
            ('Parent Axis', 'NodeSocketInt', -1, None, None),
            ('Parent U', 'NodeSocketFloat', 0., 0., 1.),
            ('Longitudinal Samples', 'NodeSocketInt', 65, 3, 257)]:
        s = g.input(name, kind, default, lo, hi)
        if kind not in ('NodeSocketGeometry', 'NodeSocketObject') and hasattr(s, 'force_non_field'):
            s.force_non_field = True
    g.output('Curve Geometry')
    g.output('Valid', 'NodeSocketBool')
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')

    info = g.node('GeometryNodeObjectInfo', 'Relative source curve', transform_space='RELATIVE')
    g.put(info.inputs['Object'], i.outputs['Source Curve'])
    info.inputs['As Instance'].default_value = False
    geom = info.outputs['Geometry']

    size = g.node('GeometryNodeAttributeDomainSize', 'Source topology', component='CURVE')
    g.put(size.inputs['Geometry'], geom)
    compare = g.node('FunctionNodeCompare', 'Exactly one spline', data_type='INT', operation='EQUAL')
    g.put(compare.inputs['A'], size.outputs['Spline Count'])
    compare.inputs['B'].default_value = 1

    cyclic = g.node('GeometryNodeInputSplineCyclic')
    sample = g.node('GeometryNodeSampleIndex', 'Cyclic of first spline',
                    data_type='BOOLEAN', domain='CURVE')
    g.put(sample.inputs['Geometry'], geom)
    g.put(sample.inputs['Index'], 0)
    g.put(sample.inputs['Value'], cyclic.outputs['Cyclic'])
    open_curve = switch(g, sample.outputs['Value'], True, False, 'BOOLEAN')
    valid = switch(g, compare.outputs['Result'], False, open_curve, 'BOOLEAN')

    resample = g.node('GeometryNodeResampleCurve', 'Uniform longitudinal samples')
    if hasattr(resample, 'mode'):
        resample.mode = 'COUNT'
    if 'Mode' in resample.inputs:
        resample.inputs['Mode'].default_value = 'Count'
    g.put(resample.inputs['Curve'], geom)
    g.put(resample.inputs['Count'], i.outputs['Longitudinal Samples'])
    line = resample.outputs['Curve']

    u = g.node('GeometryNodeSplineParameter').outputs['Factor']
    one_minus = g.math('SUBTRACT', 1., u)
    taper = g.math('ADD', one_minus, g.math('MULTIPLY', u, i.outputs['Tip Ratio']))
    input_radius = g.node('GeometryNodeInputRadius').outputs['Radius']
    multiplier = switch(g, i.outputs['Use Curve Radius'], 1., input_radius, 'FLOAT')
    radius = g.math('MULTIPLY', g.math('MAXIMUM',
                    g.math('MULTIPLY', g.math('MULTIPLY', i.outputs['Root Radius'], taper),
                           multiplier), .0001), i.outputs['Radius Scale'])

    line = g.store(line, 'pgx_radius', radius, 'FLOAT')
    line = g.store(line, 'pgx_u', u, 'FLOAT')
    line = g.store(line, 'pgx_axis', i.outputs['Axis ID'], 'INT')
    line = g.store(line, 'pgx_parent_axis', i.outputs['Parent Axis'], 'INT')
    line = g.store(line, 'pgx_parent_u', i.outputs['Parent U'], 'FLOAT')

    set_radius = g.node('GeometryNodeSetCurveRadius', 'Captured physical radius')
    g.put(set_radius.inputs['Curve'], line)
    g.put(set_radius.inputs['Radius'], g.attr('pgx_radius'))
    g.put(o.inputs['Curve Geometry'], g.switch(valid, None, set_radius.outputs['Curve']))
    g.put(o.inputs['Valid'], valid)
    g.tree.description = 'Resample one open input curve; record pgx source semantics.'
    g.tree.use_fake_user = True
    return g.tree


def _and(g, a, b):
    n = g.node('FunctionNodeBooleanMath', 'AND', operation='AND')
    g.put(n.inputs[0], a)
    g.put(n.inputs[1], b)
    return n.outputs[0]


def _sample(g, curves, u, label):
    n = g.node('GeometryNodeSampleCurve', label, mode='FACTOR', use_all_curves=True)
    g.put(n.inputs['Curves'], curves)
    g.put(n.inputs['Factor'], u)
    return n


def _exists(g, override, label):
    info = g.node('GeometryNodeObjectInfo', 'Override ' + label, transform_space='RELATIVE')
    g.put(info.inputs['Object'], override)
    info.inputs['As Instance'].default_value = True
    size = g.node('GeometryNodeAttributeDomainSize', 'Override count ' + label, component='INSTANCES')
    g.put(size.inputs['Geometry'], info.outputs['Geometry'])
    cmp = g.node('FunctionNodeCompare', 'Override exists ' + label,
                 data_type='INT', operation='GREATER_THAN')
    g.put(cmp.inputs['A'], size.outputs['Instance Count'])
    cmp.inputs['B'].default_value = 0
    return cmp.outputs['Result']


def _menu(g, source, name, labels):
    n = g.node('GeometryNodeMenuSwitch', name, data_type='INT')
    n.enum_definition.enum_items.clear()
    for value, label in enumerate(labels):
        n.enum_definition.enum_items.new(label)
        n.inputs[label].default_value = value
    g.put(n.inputs['Menu'], source)
    return n.outputs[0]


def tree_group(source_tree, attach_tree, surface_tree, binding):
    g = Graph('PCH_HanddrawnTree')
    slots = binding['slots']

    def panel(name):
        return g.tree.interface.new_panel(name, default_closed=True)

    panels = {'sources': panel('Sources'), 'shape': panel('Shape / Surface'),
              'debug': panel('Debug')}
    for index in range(1, len(slots) + 1):
        panels['branch %d' % index] = panel('Branch %d' % index)
    order = {}

    def port(name, kind, default=None, lo=None, hi=None, panel=None):
        s = g.tree.interface.new_socket(name=name, in_out='INPUT', socket_type=kind)
        if default is not None:
            s.default_value = default
        if lo is not None:
            s.min_value = lo
        if hi is not None:
            s.max_value = hi
        if panel is not None:
            position = order.get(panel, 0)
            g.tree.interface.move_to_parent(s, panels[panel], position)
            order[panel] = position + 1
        return s

    port('Trunk Curve', 'NodeSocketObject', binding['trunk'], panel='sources')
    port('Branch Curve', 'NodeSocketObject', binding['template'], panel='sources')
    port('Branch Count', 'NodeSocketInt', 6, 0, 8, panel='sources')
    port('Trunk Radius', 'NodeSocketFloat', .18, .0001, None, panel='shape')
    port('Trunk Tip Ratio', 'NodeSocketFloat', .08, .001, 1., panel='shape')
    port('Use Curve Radius', 'NodeSocketBool', False, panel='shape')
    port('Follow Tangent', 'NodeSocketBool', True, panel='shape')
    port('Longitudinal Samples', 'NodeSocketInt', 65, 3, 257, panel='shape')
    port('Radial Segments', 'NodeSocketInt', 32, 8, 128, panel='shape')
    port('Wood Subdivision', 'NodeSocketInt', 0, 0, 2, panel='shape')
    port('Radius Scale', 'NodeSocketFloat', 1., .1, 4., panel='shape')
    port('Branch Radius Limit', 'NodeSocketFloat', .8, .05, .95, panel='shape')
    port('Bark Material', 'NodeSocketMaterial', binding['bark'], panel='shape')
    port('Debug View', 'NodeSocketMenu', panel='debug')
    for index, slot in enumerate(slots, 1):
        key = 'branch %d' % index
        port('Branch %d Curve' % index, 'NodeSocketObject', slot.get('curve'), panel=key)
        port('Branch %d Parent' % index, 'NodeSocketInt',
             max(0, min(index - 1, int(slot['parent']))), 0, index - 1, panel=key)
        port('Branch %d U' % index, 'NodeSocketFloat',
             max(0., min(1., float(slot['u']))), 0., 1., panel=key)
        port('Branch %d Radius' % index, 'NodeSocketFloat',
             max(.0001, float(slot['radius'])), .0001, None, panel=key)
        port('Branch %d Tip Ratio' % index, 'NodeSocketFloat',
             max(.001, min(1., float(slot['tip_ratio']))), .001, 1., panel=key)
        port('Branch %d Angle' % index, 'NodeSocketFloat',
             max(-180., min(180., float(slot['angle']))), -180., 180., panel=key)
    for name in ('Geometry', 'Skeleton Curves', 'Attachment Points'):
        g.output(name)
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')

    trunk = g.group(source_tree, 'Source trunk')
    g.put(trunk.inputs['Source Curve'], i.outputs['Trunk Curve'])
    g.put(trunk.inputs['Root Radius'], i.outputs['Trunk Radius'])
    g.put(trunk.inputs['Tip Ratio'], i.outputs['Trunk Tip Ratio'])
    g.put(trunk.inputs['Use Curve Radius'], i.outputs['Use Curve Radius'])
    g.put(trunk.inputs['Radius Scale'], i.outputs['Radius Scale'])
    trunk.inputs['Axis ID'].default_value = 0
    trunk.inputs['Parent Axis'].default_value = -1
    trunk.inputs['Parent U'].default_value = 0.
    g.put(trunk.inputs['Longitudinal Samples'], i.outputs['Longitudinal Samples'])
    trunk_curve = trunk.outputs['Curve Geometry']
    trunk_valid = trunk.outputs['Valid']

    built = {0: trunk_curve}
    valid_flags = {0: trunk_valid}
    for index, slot in enumerate(slots, 1):
        override = i.outputs['Branch %d Curve' % index]
        present = _exists(g, override, 'branch %d' % index)
        source_curve = switch(g, present, i.outputs['Branch Curve'], override, 'OBJECT')

        clamped_parent = g.math('MINIMUM',
                                g.math('MAXIMUM', i.outputs['Branch %d Parent' % index], 0),
                                index - 1)
        parent_curve = None
        for candidate in range(index):
            equal = g.node('FunctionNodeCompare', 'Parent is %d for branch %d' % (candidate, index),
                           data_type='FLOAT', operation='EQUAL')
            g.put(equal.inputs['A'], clamped_parent)
            equal.inputs['B'].default_value = float(candidate)
            parent_curve = switch(g, equal.outputs['Result'], parent_curve, built[candidate])
        parent_size = g.node('GeometryNodeAttributeDomainSize',
                             'Parent topology branch %d' % index, component='CURVE')
        g.put(parent_size.inputs['Geometry'], parent_curve)
        parent_exists = g.node('FunctionNodeCompare', 'Parent exists branch %d' % index,
                               data_type='INT', operation='GREATER_THAN')
        g.put(parent_exists.inputs['A'], parent_size.outputs['Spline Count'])
        parent_exists.inputs['B'].default_value = 0
        over_count = g.node('FunctionNodeCompare', 'Branch above count %d' % index,
                            data_type='INT', operation='GREATER_THAN')
        over_count.inputs['A'].default_value = index
        g.put(over_count.inputs['B'], i.outputs['Branch Count'])
        within_count = g.node('FunctionNodeBooleanMath', 'Branch within count %d' % index,
                              operation='NOT')
        g.put(within_count.inputs[0], over_count.outputs['Result'])

        source = g.group(source_tree, 'Source branch %d' % index)
        g.put(source.inputs['Source Curve'], source_curve)
        g.put(source.inputs['Root Radius'], i.outputs['Branch %d Radius' % index])
        g.put(source.inputs['Tip Ratio'], i.outputs['Branch %d Tip Ratio' % index])
        g.put(source.inputs['Use Curve Radius'], i.outputs['Use Curve Radius'])
        g.put(source.inputs['Radius Scale'], i.outputs['Radius Scale'])
        source.inputs['Axis ID'].default_value = index
        g.put(source.inputs['Parent Axis'], clamped_parent)
        g.put(source.inputs['Parent U'], i.outputs['Branch %d U' % index])
        g.put(source.inputs['Longitudinal Samples'], i.outputs['Longitudinal Samples'])
        local = source.outputs['Curve Geometry']

        pivot = _sample(g, local, 0., 'Source first point %d' % index).outputs['Position']
        parent_point = _sample(g, parent_curve, i.outputs['Branch %d U' % index],
                               'Current parent attachment %d' % index)
        tangent = switch(g, i.outputs['Follow Tangent'], parent_point.outputs['Tangent'],
                         slot['rest_tangent'], 'VECTOR')

        relative = g.vector('SUBTRACT', g.node('GeometryNodeInputPosition').outputs['Position'], pivot)
        turn = g.node('ShaderNodeVectorRotate', 'Pre-rotate branch %d' % index,
                      rotation_type='AXIS_ANGLE')
        g.put(turn.inputs['Vector'], relative)
        g.put(turn.inputs['Axis'], tangent)
        g.put(turn.inputs['Angle'],
              g.math('MULTIPLY', i.outputs['Branch %d Angle' % index], math.pi / 180.))
        rotated = g.node('GeometryNodeSetPosition', 'Rigid branch rotation %d' % index)
        g.put(rotated.inputs['Geometry'], local)
        g.put(rotated.inputs['Position'], g.vector('ADD', turn.outputs['Vector'], pivot))

        attach = g.group(attach_tree, 'Attach branch %d' % index)
        g.put(attach.inputs['Local Curve'], rotated.outputs['Geometry'])
        g.put(attach.inputs['Parent Curve'], parent_curve)
        attach.inputs['Has Parent'].default_value = True
        g.put(attach.inputs['Parent Axis'], clamped_parent)
        g.put(attach.inputs['Parent U'], i.outputs['Branch %d U' % index])
        g.put(attach.inputs['Branch Radius Limit'], i.outputs['Branch Radius Limit'])
        g.put(attach.inputs['Source Parent Tangent'], tangent)
        attach.inputs['Root Origin'].default_value = (0., 0., 0.)
        valid = _and(g, source.outputs['Valid'], within_count.outputs[0])
        valid = _and(g, valid, parent_exists.outputs['Result'])
        built[index] = switch(g, valid, None, attach.outputs['Curve'])
        valid_flags[index] = valid

    joined = g.node('GeometryNodeJoinGeometry', 'Trunk and valid branches')
    for index in range(len(slots) + 1):
        g.put(joined.inputs['Geometry'], built[index])
    curves = joined.outputs['Geometry']

    surface = g.group(surface_tree, 'Unit circle sweep')
    g.put(surface.inputs['Curves'], curves)
    g.put(surface.inputs['Radial Segments'], i.outputs['Radial Segments'])
    g.put(surface.inputs['Wood Subdivision'], i.outputs['Wood Subdivision'])
    g.put(surface.inputs['Bark Material'], i.outputs['Bark Material'])
    mesh = surface.outputs['Mesh']

    markers = []
    for index in range(len(slots) + 1):
        point = g.node('GeometryNodePoints', 'Attachment point %d' % index)
        point.inputs['Count'].default_value = 1
        g.put(point.inputs['Position'], _sample(g, built[index], 0.,
              'Attachment sample %d' % index).outputs['Position'])
        marker = g.store(point.outputs['Points'], 'pgx_axis', index, 'INT')
        markers.append(switch(g, valid_flags[index], None, marker))
    marker_join = g.node('GeometryNodeJoinGeometry', 'Valid attachment points')
    for marker in markers:
        g.put(marker_join.inputs['Geometry'], marker)
    sphere = g.node('GeometryNodeMeshIcoSphere', 'Attachment marker radius')
    sphere.inputs['Radius'].default_value = .025
    sphere.inputs['Subdivisions'].default_value = 1
    instanced = g.node('GeometryNodeInstanceOnPoints', 'Attachment markers')
    g.put(instanced.inputs['Points'], marker_join.outputs['Geometry'])
    g.put(instanced.inputs['Instance'], sphere.outputs['Mesh'])
    realize = g.node('GeometryNodeRealizeInstances', 'Realized attachment markers')
    g.put(realize.inputs['Geometry'], instanced.outputs['Instances'])
    attachments = realize.outputs['Geometry']

    debug = _menu(g, i.outputs['Debug View'], 'Debug View', ('Surface', 'Skeleton', 'Attachments'))
    result = switch(g, g.math('COMPARE', debug, 1), mesh, curves)
    result = switch(g, g.math('COMPARE', debug, 2), result, attachments)

    g.put(o.inputs['Geometry'], result)
    g.put(o.inputs['Skeleton Curves'], curves)
    g.put(o.inputs['Attachment Points'], attachments)

    for socket in g.tree.interface.items_tree:
        if socket.item_type != 'SOCKET' or socket.in_out != 'INPUT':
            continue
        if socket.socket_type == 'NodeSocketMenu' and hasattr(socket, 'default_value'):
            try:
                socket.default_value = 'Surface'
            except (TypeError, ValueError):
                pass
        if socket.socket_type not in ('NodeSocketGeometry', 'NodeSocketObject') and hasattr(
                socket, 'force_non_field'):
            socket.force_non_field = True
    g.tree.description = ('Assemble one trunk and eight bounded branch axes with stable '
                          'pgx semantics; native GN attachment and circular sweep only.')
    g.tree.is_modifier = True
    g.tree.use_fake_user = True
    return g.tree
