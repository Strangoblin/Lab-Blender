"""Bounded native-GN wood constraints draft; no file saves or source mutation.

The caller supplies a newly cloned formal Curve root. Its owned hierarchy is
copied again, while modified Master/Leader/Sampler groups are shared clones.
Branch shape seeds never move parent-domain attachment parameters. Root axes
and their coarse output keep their first segment along generator-local +Z.
"""
from __future__ import annotations

import bpy
from pcg_plants.build import Graph

VERSION = 'pcgp-fixed-attachments-root-z.v2'
_CACHE = {}


def _graph(tree):
    graph = Graph.__new__(Graph)
    graph.tree, graph.index = tree, len(tree.nodes)
    return graph


def _one(values, label):
    values = list(values)
    if len(values) != 1:
        raise ValueError(label + ': expected one, found ' + str(len(values)))
    return values[0]


def _source(port):
    if port.is_linked:
        return _one(port.links, port.node.name + '.' + port.name).from_socket
    value = port.default_value
    return tuple(value) if hasattr(value, '__len__') and not isinstance(value, str) else value


def _disconnect(tree, port):
    for link in list(port.links):
        tree.links.remove(link)


def _switch(g, condition, false, true, kind='VECTOR'):
    node = g.node('GeometryNodeSwitch', input_type=kind)
    for name, value in (('Switch', condition), ('False', false), ('True', true)):
        g.put(node.inputs[name], value)
    return node.outputs[0]


def _scale(g, vector, amount):
    node = g.node('ShaderNodeVectorMath', operation='SCALE')
    g.put(node.inputs[0], vector); g.put(node.inputs['Scale'], amount)
    return node.outputs['Vector']


def _split(g, vector):
    node = g.node('ShaderNodeSeparateXYZ')
    g.put(node.inputs['Vector'], vector)
    return node.outputs


def _sample(g, geometry, position, index):
    node = g.node('GeometryNodeSampleIndex', 'Candidate position, before correction',
                  data_type='FLOAT_VECTOR', domain='POINT', clamp=True)
    for name, value in (('Geometry', geometry), ('Value', position), ('Index', index)):
        g.put(node.inputs[name], value)
    return node.outputs['Value']


def _transform(g, geometry, matrix, label):
    node = g.node('GeometryNodeTransform', label)
    node.inputs['Mode'].default_value = 'Matrix'
    g.put(node.inputs['Geometry'], geometry)
    g.put(node.inputs['Transform'], matrix)
    return node.outputs['Geometry']


def _prune_owned(tree):
    """Only prune the freshly copied hierarchy, never global datablocks."""
    pending = [n for n in tree.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output]
    keep = set()
    while pending:
        node = pending.pop()
        if node.name in keep:
            continue
        keep.add(node.name)
        pending.extend(link.from_node for port in node.inputs for link in port.links)
    removed = 0
    for node in list(tree.nodes):
        if node.name not in keep and node.type not in {'GROUP_INPUT', 'GROUP_OUTPUT', 'FRAME'}:
            tree.nodes.remove(node); removed += 1
    return removed


def _upright_helper():
    name = 'PCGP_RootUprightField_v2'
    old = bpy.data.node_groups.get(name)
    if old:
        if old.get('pcgp_constraints_version') != VERSION:
            raise ValueError('Unrelated group uses ' + name)
        return old
    g = Graph(name)
    for label, kind, default in (
            ('Geometry', 'NodeSocketGeometry', None), ('Position', 'NodeSocketVector', None),
            ('First Point Index', 'NodeSocketInt', 0), ('Factor', 'NodeSocketFloat', 0.),
            ('First Factor', 'NodeSocketFloat', 1. / 64.), ('Support', 'NodeSocketFloat', 1.),
            ('Enabled', 'NodeSocketBool', True)):
        g.input(label, kind, default)
    g.output('Position', 'NodeSocketVector')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    first = inp.outputs['First Point Index']
    p0 = _sample(g, inp.outputs['Geometry'], inp.outputs['Position'], first)
    p1 = _sample(g, inp.outputs['Geometry'], inp.outputs['Position'], g.math('ADD', first, 1.))
    delta = _split(g, g.vector('SUBTRACT', p1, p0))
    # Positive rise guard is dormant on the accepted curves. It makes the
    # direction contract explicit even for an unexpectedly downward first step.
    correction = g.combine(delta['X'], delta['Y'], g.math('MINIMUM', g.math('SUBTRACT', delta['Z'], 1e-7), 0.))
    support = g.math('MAXIMUM', inp.outputs['Support'], 1e-8)

    def envelope(factor):
        t = g.math('MINIMUM', 1., g.math('MAXIMUM', g.math('DIVIDE', factor, support), 0.))
        tail = g.math('SUBTRACT', 1., t)
        return g.math('MULTIPLY', t, g.math('MULTIPLY', tail, tail))

    weight = g.math('DIVIDE', envelope(inp.outputs['Factor']),
                    g.math('MAXIMUM', envelope(inp.outputs['First Factor']), 1e-12))
    changed = g.vector('SUBTRACT', inp.outputs['Position'], _scale(g, correction, weight))
    g.put(out.inputs['Position'], _switch(g, inp.outputs['Enabled'], inp.outputs['Position'], changed))
    g.tree['pcgp_constraints_version'] = VERSION
    g.tree['pcgp_role'] = 'root-upright-field'
    g.tree.description = ('Root-only Hermite correction. First segment +local Z; root and support endpoint unchanged; '
                          'correction and derivative vanish at support. No radius or random channel.')
    g.tree.is_modifier = False
    return g.tree


def _shared_clone(source, role, patch):
    if source.get('pcgp_constraints_version') == VERSION and source.get('pcgp_constraint_role') == role:
        return source
    key = (source.as_pointer(), role)
    if key in _CACHE:
        clone = _CACHE[key]
        try:
            if bpy.data.node_groups.get(clone.name) == clone:
                return clone
        except ReferenceError:
            pass
    clone = source.copy()
    clone.name = source.name + '_Constraints_v2'
    clone['pcgp_constraints_version'] = VERSION
    clone['pcgp_constraint_role'] = role
    clone['pcgp_constraint_source'] = source.name
    patch(clone)
    _CACHE[key] = clone
    return clone


def _patch_master(tree):
    g = _graph(tree)
    target = _one((n for n in tree.nodes if n.bl_idname == 'GeometryNodeCurvePrimitiveBezierSegment'
                   and n.label == 'Seeded semantic leader target'), 'Target Master')
    start, handle = _source(target.inputs['Start']), _source(target.inputs['Start Handle'])
    a, b = _split(g, start), _split(g, handle)
    positive = g.math('ADD', a['Z'], g.math('MAXIMUM', g.math('SUBTRACT', b['Z'], a['Z']), 1e-5))
    g.put(target.inputs['Start Handle'], g.combine(a['X'], a['Y'], positive))
    target.label = 'Seeded semantic leader target; start handle +local Z'
    tree.description += ' Random target starts along local +Z; upper control points keep their random shape.'


def _patch_leader(tree):
    g = _graph(tree)
    inp = _one((n for n in tree.nodes if n.type == 'GROUP_INPUT'), 'Leader input')
    move = _one((n for n in tree.nodes if n.bl_idname == 'GeometryNodeSetPosition'
                 and n.label == 'Continuous baseline plus deformation'), 'Leader Set Position')
    mesh = _source(move.inputs['Geometry'])
    old_position = _source(move.inputs['Position'])
    line = mesh.node
    count = int(line.inputs['Count'].default_value)
    if count < 3:
        raise ValueError('Leader source must have at least three points')
    index = g.node('GeometryNodeInputIndex').outputs['Index']
    helper = g.group(_upright_helper(), 'Root frame before hierarchy and physical radius contract')
    for label, value in (('Geometry', mesh), ('Position', old_position), ('First Point Index', 0),
                         ('Factor', g.math('DIVIDE', index, count - 1.)), ('First Factor', 1. / (count - 1.)),
                         ('Support', inp.outputs['Source Cut']), ('Enabled', g.math('LESS_THAN', inp.outputs['Has Parent'], .5))):
        g.put(helper.inputs[label], value)
    g.put(move.inputs['Position'], helper.outputs['Position'])
    tree.description += ' Root-only source-domain upright correction; child leaders and retained side tails bypass it.'


def _store(tree, name):
    return _one((n for n in tree.nodes if n.bl_idname == 'GeometryNodeStoreNamedAttribute'
                 and n.inputs['Name'].default_value == name), 'Store ' + name)


def _patch_sampler(tree):
    g = _graph(tree)
    inp = _one((n for n in tree.nodes if n.type == 'GROUP_INPUT'), 'Sampler input')
    inverse = _one((n for n in tree.nodes if n.bl_idname == 'FunctionNodeInvertMatrix'), 'Sampler inverse')
    count_store = _store(tree, 'pgx_curve_sample_count')
    count = _source(count_store.inputs['Value'])
    root = g.math('LESS_THAN', g.attr('pgx_parent_axis', 'INT'), 0.)
    minimum = _switch(g, root, 2, 3, 'INT')
    g.put(count_store.inputs['Value'], g.math('MAXIMUM', count, minimum))
    radius_store = _store(tree, 'pgx_curve_sample_radius')
    original = radius_store.outputs['Geometry']
    old_targets = [link.to_socket for link in list(original.links)]
    if not old_targets:
        raise ValueError('Sampler physical-radius boundary has no consumer')
    local = _transform(g, original, inverse.outputs['Matrix'], 'Coarse root frame: WORLD to source local')
    index = g.node('GeometryNodeInputIndex').outputs['Index']
    point = g.node('GeometryNodeCurveOfPoint', 'Local point index for each coarse spline')
    g.put(point.inputs['Point Index'], index)
    first = g.math('SUBTRACT', index, point.outputs['Index in Curve'])
    denominator = g.math('MAXIMUM', g.math('SUBTRACT', g.attr('pgx_curve_sample_count', 'INT'), 1.), 1.)
    helper = g.group(_upright_helper(), 'Root frame BEFORE new world chord radius normalization')
    for label, value in (('Geometry', local), ('Position', g.node('GeometryNodeInputPosition').outputs['Position']),
                         ('First Point Index', first), ('Factor', g.math('DIVIDE', point.outputs['Index in Curve'], denominator)),
                         ('First Factor', g.math('DIVIDE', 1., denominator)), ('Support', 1.), ('Enabled', root)):
        g.put(helper.inputs[label], value)
    move = g.node('GeometryNodeSetPosition', 'Coarse root +Z, endpoints preserved')
    g.put(move.inputs['Geometry'], local)
    g.put(move.inputs['Position'], helper.outputs['Position'])
    corrected = _transform(g, move.outputs['Geometry'], inp.outputs['World Matrix'], 'Coarse root frame: source local to WORLD')
    for target in old_targets:
        g.put(target, corrected)
    tree['pcgp_root_minimum_points'] = 3
    tree['pcgp_root_frame_boundary'] = 'after physical sample-radius capture; before new chord length / multiplier re-encode'
    tree.description += ' Roots use >=3 samples and local +Z correction before existing chord-length radius re-encoding.'


def apply_curve_constraints(root, key):
    """Patch the caller's new formal root without modifying loaded source IDs."""
    if root.get('pcgp_constraints_version') == VERSION:
        return root
    if root.bl_idname != 'GeometryNodeTree':
        raise TypeError('A cloned formal GeometryNodeTree is required')
    master_node = _one((n for n in root.nodes if n.type == 'GROUP' and n.get('pcgp_role') == 'master'), 'Root Master')
    master_node.node_tree = _shared_clone(master_node.node_tree, 'master', _patch_master)
    master_node['pcgp_stage_group'] = master_node.node_tree.name
    root['pcgp_master_stage'] = master_node.node_tree.name
    hierarchy_node = _one((n for n in root.nodes if n.type == 'GROUP' and n.get('pcgp_role') == 'hierarchy'), 'Root Hierarchy')
    hierarchy = hierarchy_node.node_tree.copy()
    hierarchy.name = 'PCGP_' + key + '_Hierarchy_Constraints_v2'
    hierarchy['pcgp_constraints_version'] = VERSION
    fixed = 0
    for node in hierarchy.nodes:
        if not node.name.startswith(('Axis_', 'Finalize_')):
            continue
        attachment, original = node.inputs.get('Attachment Source U'), node.inputs.get('Original Parent U')
        if attachment is not None and original is not None:
            if original.is_linked:
                raise ValueError('Original parent U must be a recipe constant: ' + node.name)
            fixed += int(attachment.is_linked)
            _disconnect(hierarchy, attachment)
            attachment.default_value = original.default_value
        if node.type == 'GROUP' and node.inputs.get('Has Parent') and node.inputs.get('Source Cut'):
            node.node_tree = _shared_clone(node.node_tree, 'leader', _patch_leader)
    hierarchy['pcgp_fixed_attachment_links'] = fixed
    hierarchy['pcgp_removed_remap_nodes'] = _prune_owned(hierarchy)
    hierarchy.description += ' Parent-domain attachment parameters are recipe constants; branch seeds only reshape branches.'
    hierarchy_node.node_tree = hierarchy
    hierarchy_node['pcgp_stage_group'] = hierarchy.name
    root['pcgp_hierarchy_stage'] = hierarchy.name
    sampler_node = root.nodes.get('Curve_Output_Density')
    if sampler_node is None or sampler_node.type != 'GROUP':
        raise ValueError('Formal root lacks the output sampler')
    sampler_node.node_tree = _shared_clone(sampler_node.node_tree, 'sampler', _patch_sampler)
    sampler_node['pcgp_stage_group'] = sampler_node.node_tree.name
    root['pcgu_curve_density_sampler'] = sampler_node.node_tree.name
    root['pcgp_constraints_version'] = VERSION
    root['pcgp_root_frame'] = 'generator local +Z; collection/object transformations remain external'
    return root
