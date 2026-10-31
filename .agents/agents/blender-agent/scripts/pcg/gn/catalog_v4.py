"""Append accepted Batch 3 recipes to the existing public native catalog.

The v2 builder owns routing, menus, public input ranges, and standard catalog
State fields.  This extension only describes the fixed dimensions of the new
recipes; it never scales their geometry or feeds unused inputs into them.
"""

from pcg.core.rna import interface_sockets
from pcg.gn.catalog_v2 import MASTER, build_catalog as build_catalog_v2


DIMENSIONS = (
    ('Width', 'width', 'FLOAT'),
    ('Depth', 'depth', 'FLOAT'),
    ('Floors', 'floors', 'INT'),
    ('Floor Height', 'floor_height', 'FLOAT'),
    ('Roof Height', 'roof_height', 'FLOAT'),
    ('Units', 'units', 'INT'),
)
DIMENSION_NOTE = (
    'Batch 3 typologies use fixed accepted dimensions; '
    'these controls apply to batches 1/2.'
)
CLASSIFICATION_NOTE = (
    'Type/style identifiers and existing typology indices are stable; '
    'new recipes append to each type/style family without renumbering.'
)


def _store(tree, geometry, name, kind, value):
    """Add one POINT-domain diagnostic without touching source datablocks."""
    node = tree.nodes.new('GeometryNodeStoreNamedAttribute')
    node.name = name
    node.label = name
    node.data_type = kind
    node.domain = 'POINT'
    node.inputs['Name'].default_value = name
    node.inputs['Selection'].default_value = True
    tree.links.new(geometry, node.inputs['Geometry'])
    if hasattr(value, 'is_output'):
        if not value.is_output:
            raise TypeError('Diagnostic values must link from output sockets')
        tree.links.new(value, node.inputs['Value'])
    else:
        node.inputs['Value'].default_value = value
    return node.outputs['Geometry']


def _append_description(socket, note):
    socket.description = ' '.join(part for part in (socket.description, note) if part)


def build_catalog(registry, research, trees):
    """Build the v2 routes, then add fixed-dimension State for Batch 3 only.

    ``fixed_parameters`` records use the existing public dimension names.
    Registry validation and immutable source loading belong to runtime_v4 and
    the caller.  The caller also owns any rename of the previous master.
    """
    fixed_rows = [row for row in registry['recipes'] if row['batch'] == 3]
    # Validate before building so malformed fixed rows cannot leave a partially
    # constructed master behind merely because their two-input contract differs.
    for row in fixed_rows:
        if set(row['input_map']) != {'Surface Seed', 'Structure Seed'}:
            raise ValueError('Batch 3 native recipes accept exactly two public seeds')
        for public, _attribute, kind in DIMENSIONS:
            value = row['fixed_parameters'][public]
            legal_type = type(value) is int if kind == 'INT' else type(value) in (int, float)
            if not legal_type:
                raise TypeError('Invalid fixed dimension type: ' + public)

    tree = build_catalog_v2(registry, research, trees)
    sockets = interface_sockets(tree)
    public_input = next(node for node in tree.nodes if node.bl_idname == 'NodeGroupInput')
    for row in fixed_rows:
        calls = [node for node in tree.nodes
                 if node.bl_idname == 'GeometryNodeGroup'
                 and node.node_tree == trees[row['id']]]
        if len(calls) != 1:
            raise ValueError('Expected one direct recipe call: ' + str(row['id']))
        recipe = calls[0]
        raw_state = recipe.outputs['Resolved State']
        consumers = [link for link in tree.links if link.from_socket == raw_state]
        if len(consumers) != 1:
            raise ValueError('Raw recipe State must have exactly one consumer: ' + str(row['id']))
        original = consumers[0]
        first_store = original.to_node
        if (first_store.bl_idname != 'GeometryNodeStoreNamedAttribute'
                or first_store.inputs['Name'].default_value != 'pcg_catalog_type'
                or original.to_socket != first_store.inputs['Geometry']):
            raise ValueError('Expected the original standard catalog State chain')
        destination = original.to_socket
        tree.links.remove(original)
        state = _store(tree, raw_state, 'pcg_catalog_fixed_dimensions', 'INT', 1)
        state = _store(tree, state, 'pcg_catalog_parameter_mask', 'INT', 192)
        for public, attribute, kind in DIMENSIONS:
            state = _store(tree, state, 'pcg_catalog_requested_' + attribute,
                           kind, public_input.outputs[public])
            state = _store(tree, state, 'pcg_catalog_effective_' + attribute,
                           kind, row['fixed_parameters'][public])
        tree.links.new(state, destination)

    for public, _attribute, _kind in DIMENSIONS:
        _append_description(sockets[public], DIMENSION_NOTE)
    for name in ('Building Type', 'Style', 'Typology'):
        _append_description(sockets[name], CLASSIFICATION_NOTE)
    tree['pcg_core_registry_version'] = 4
    tree['pcg_catalog_dimension_policy'] = (
        'Batches 1/2 preserve native dimensional controls. Batch 3 uses fixed '
        'accepted dimensions, two public seeds only, and explicit requested/'
        'effective dimension State; no geometry transform or silent native input.'
    )
    return tree
