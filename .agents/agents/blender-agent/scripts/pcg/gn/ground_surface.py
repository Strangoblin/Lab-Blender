"""Add a separate native Surface Seed channel to accepted base studies.

Only the master, Resolve and Surface trees are copied. The six other native
construction stages and all accepted infill stay shared and unchanged. Surface
variant zero bypasses the additive assembly and preserves the accepted result;
variants one and two install explicitly supplied local parts on real Hosts.

Importing this module does not require Blender. Compilation never changes its
source trees or supplied assets and refuses ambiguous or incomplete contracts.
"""
from __future__ import annotations

from pcg.gn.ground_seed import (
    FAMILY_CONFIG, SEED_MAX, SEED_MIN, STAGES, _active_socket,
    _interface_sockets, _socket_by_identifier, _stage_nodes,
)


SURFACE_CHANNEL = 41001
COMPATIBILITY_VERSION = 2
SURFACE_LEGAL_MASK = 7
SURFACE_VARIANTS = (0, 1, 2)
SHARED_STAGES = tuple(stage for stage in STAGES if stage not in ('Resolve', 'Surface'))


def _interface_named(tree, direction, name, socket_type):
    found = [socket for socket in _interface_sockets(tree, direction)
             if socket.name == name]
    if len(found) != 1 or found[0].socket_type != socket_type:
        raise ValueError(f'{tree.name}: expected one {direction} {socket_type} {name!r}')
    return found[0]


def _seed_source(tree):
    inputs = _interface_sockets(tree, 'INPUT')
    if len(inputs) != 1 or inputs[0].name != 'Structure Seed':
        raise ValueError(f'{tree.name}: expected the sole accepted Structure Seed input')
    if inputs[0].socket_type != 'NodeSocketInt' or not inputs[0].force_non_field:
        raise TypeError(f'{tree.name}: Structure Seed must be an integer building constant')


def _new_integer(tree, name, direction, minimum, maximum):
    if any(socket.name == name for socket in _interface_sockets(tree, direction)):
        raise ValueError(f'{tree.name}: refusing to duplicate interface {name!r}')
    socket = tree.interface.new_socket(name=name, in_out=direction,
                                       socket_type='NodeSocketInt')
    socket.default_value = 0
    socket.min_value = minimum
    socket.max_value = maximum
    if direction == 'INPUT':
        socket.force_non_field = True
    socket.description = ('Building-wide independent surface seed.' if name == 'Surface Seed'
                          else 'Complete legal supplementary surface kit, inclusive 0..2.')
    return socket


def _group_inputs(tree, identifier):
    sockets = [_socket_by_identifier(node.outputs, identifier)
               for node in tree.nodes if node.bl_idname == 'NodeGroupInput']
    if not sockets:
        raise ValueError(f'{tree.name}: no explicit Group Input node')
    return sockets


def _group_output(tree, name, kind):
    interface = _interface_named(tree, 'OUTPUT', name, kind)
    outputs = [node for node in tree.nodes if node.bl_idname == 'NodeGroupOutput']
    if len(outputs) != 1:
        raise ValueError(f'{tree.name}: expected one Group Output node')
    return _socket_by_identifier(outputs[0].inputs, interface.identifier)


def _validate_assets(assets):
    import bpy

    if not isinstance(assets, dict) or set(assets) != {1, 2}:
        raise ValueError('Surface assets must contain exactly variant 1 and variant 2')
    for variant, slots in assets.items():
        if type(variant) is not int or not isinstance(slots, dict) or not slots:
            raise ValueError('Each nonzero integer variant requires explicit host-slot assets')
        for slot, obj in slots.items():
            if type(slot) is not int or slot < 0:
                raise ValueError(f'Invalid surface host slot: {slot!r}')
            objects = list(obj.values()) if isinstance(obj, dict) and set(obj) == {0, 1, 2} else [obj]
            if isinstance(obj, dict) and set(obj) != {0, 1, 2}:
                raise ValueError('A mode-fitted surface asset requires all three legal base modes')
            for item in objects:
                _validate_asset(item, variant, slot)


def _validate_asset(obj, variant, slot):
    import bpy

    # Accept a shared local part, or explicit mode-fitted local parts. These
    # are resolved geometry fits, never a second random base-family draw.
    if not isinstance(obj, bpy.types.Object) or obj.type != 'MESH':
        raise TypeError(f'Variant {variant} slot {slot}: expected a mesh Object')
    if not obj.data.vertices or not obj.data.polygons or obj.modifiers:
        raise ValueError(f'{obj.name}: expected nonempty final local mesh data')
    if any(abs(obj.matrix_world[row][column] - float(row == column)) > 1e-8
           for row in range(4) for column in range(4)):
        raise ValueError(f'{obj.name}: surface assets must use identity object transforms')
    expected = {'b3_surface_addition': 1, 'b3_surface_slot': slot,
                'b3_surface_variant': variant}
    for name, value in expected.items():
        attribute = obj.data.attributes.get(name)
        if attribute is None or attribute.domain != 'FACE' or attribute.data_type != 'INT':
            raise ValueError(f'{obj.name}: missing FACE INT {name}')
        if len(attribute.data) != len(obj.data.polygons) or any(
                item.value != value for item in attribute.data):
            raise ValueError(f'{obj.name}: inconsistent {name} for declared kit/slot')
    role = obj.data.attributes.get('b3_material_role')
    if role is None or role.domain != 'FACE' or role.data_type != 'INT':
        raise ValueError(f'{obj.name}: shared Material stage requires FACE INT b3_material_role')


def _node(tree, kind, label, position, **properties):
    node = tree.nodes.new(kind)
    node.name = node.label = label
    node.location = position
    for name, value in properties.items():
        setattr(node, name, value)
    return node


def _equal(tree, source, value, label, position):
    node = _node(tree, 'FunctionNodeCompare', label, position,
                 data_type='INT', operation='EQUAL')
    tree.links.new(source, _active_socket(node.inputs, 'A', 'NodeSocketInt'))
    _active_socket(node.inputs, 'B', 'NodeSocketInt').default_value = value
    return node.outputs['Result']


def _publish_surface_state(tree, raw_seed, variant):
    # Update the original single version store rather than hiding an old
    # compatibility declaration behind a second write of the same attribute.
    version_nodes = [node for node in tree.nodes
                     if node.bl_idname == 'GeometryNodeStoreNamedAttribute'
                     and node.inputs['Name'].default_value == 'b3_compatibility_version']
    if len(version_nodes) != 1 or version_nodes[0].data_type != 'INT':
        raise ValueError(f'{tree.name}: expected one accepted compatibility-version store')
    version = _active_socket(version_nodes[0].inputs, 'Value', 'NodeSocketInt')
    if version.is_linked:
        raise ValueError(f'{tree.name}: compatibility version must be a declared constant')
    version.default_value = COMPATIBILITY_VERSION
    target = _group_output(tree, 'State', 'NodeSocketGeometry')
    links = list(target.links)
    if len(links) != 1:
        raise ValueError(f'{tree.name}: State must retain its original geometry source')
    geometry = links[0].from_socket
    tree.links.remove(links[0])
    values = (('b3_surface_seed', raw_seed), ('b3_surface_channel', SURFACE_CHANNEL),
              ('b3_surface_variant', variant), ('b3_surface_legal_mask', SURFACE_LEGAL_MASK))
    for index, (name, value) in enumerate(values):
        node = _node(tree, 'GeometryNodeStoreNamedAttribute', name,
                     (3050 + index * 230, -380), data_type='INT', domain='POINT')
        node.inputs['Name'].default_value = name
        node.inputs['Selection'].default_value = True
        tree.links.new(geometry, node.inputs['Geometry'])
        target_value = _active_socket(node.inputs, 'Value', 'NodeSocketInt')
        if hasattr(value, 'is_output'):
            tree.links.new(value, target_value)
        else:
            target_value.default_value = value
        geometry = node.outputs['Geometry']
    tree.links.new(geometry, target)
    target.node.location.x = max(target.node.location.x, 4100)


def _extend_resolve(tree, config):
    seed_interface = _new_integer(tree, 'Surface Seed', 'INPUT', SEED_MIN, SEED_MAX)
    variant_interface = _new_integer(tree, 'Surface Variant', 'OUTPUT', 0, 2)
    raw_seed = _group_inputs(tree, seed_interface.identifier)[0]
    random = _node(tree, 'FunctionNodeRandomValue', 'One legal supplementary surface kit',
                   (-380, -800), data_type='INT')
    _active_socket(random.inputs, 'Min', 'NodeSocketInt').default_value = 0
    _active_socket(random.inputs, 'Max', 'NodeSocketInt').default_value = 2
    channel = _node(tree, 'FunctionNodeInputInt', 'Stable building family and surface channel',
                    (-620, -960))
    channel.integer = config['salt'] + SURFACE_CHANNEL
    # An unlinked Random ID is implicitly an Index field. This explicit
    # constant keeps the draw valid for constant-only construction inputs.
    tree.links.new(channel.outputs[0], random.inputs['ID'])
    tree.links.new(raw_seed, random.inputs['Seed'])
    variant = _active_socket(random.outputs, 'Value', 'NodeSocketInt')
    tree.links.new(variant, _group_output(tree, 'Surface Variant', 'NodeSocketInt'))
    _publish_surface_state(tree, raw_seed, variant)
    return seed_interface.identifier, variant_interface.identifier


def _extend_surface(tree, assets):
    hosts_interface = _interface_named(tree, 'INPUT', 'Hosts', 'NodeSocketGeometry')
    hosts = _group_inputs(tree, hosts_interface.identifier)[0]
    variant_interface = _new_integer(tree, 'Surface Variant', 'INPUT', 0, 2)
    variant = _group_inputs(tree, variant_interface.identifier)[0]
    mode_interface = _new_integer(tree, 'Resolved Base Mode', 'INPUT', 0, 2)
    mode = _group_inputs(tree, mode_interface.identifier)[0]
    target = _group_output(tree, 'Surface', 'NodeSocketGeometry')
    original_links = list(target.links)
    if len(original_links) != 1:
        raise ValueError(f'{tree.name}: Surface must retain its accepted geometry source')
    original = original_links[0].from_socket
    tree.links.remove(original_links[0])
    address = _node(tree, 'GeometryNodeInputNamedAttribute', 'Actual surface host address',
                    (1700, -850), data_type='INT')
    address.inputs['Name'].default_value = 'b3_slot'
    slot_field = _active_socket(address.outputs, 'Attribute', 'NodeSocketInt')
    join = _node(tree, 'GeometryNodeJoinGeometry', 'Accepted infill plus supplementary kit', (3550, -400))
    tree.links.new(original, join.inputs['Geometry'])
    asset_index = 0
    for variant_index in (1, 2):
        enabled = _equal(tree, variant, variant_index, f'Enable surface kit {variant_index}',
                         (1700, -1100 - variant_index * 200))
        for slot, obj in sorted(assets[variant_index].items()):
            row = -1800 - asset_index * 400
            asset_index += 1
            matches = _equal(tree, slot_field, slot,
                             f'Surface kit {variant_index} actual slot {slot}', (1700, row))
            selected = _node(tree, 'GeometryNodeSeparateGeometry',
                             f'Select actual surface host {variant_index}:{slot}',
                             (1950, row), domain='POINT')
            tree.links.new(hosts, selected.inputs['Geometry'])
            tree.links.new(matches, selected.inputs['Selection'])
            gate = _node(tree, 'GeometryNodeSwitch', f'Kit {variant_index} host gate {slot}',
                         (2190, row), input_type='GEOMETRY')
            tree.links.new(enabled, gate.inputs['Switch'])
            tree.links.new(selected.outputs['Selection'], gate.inputs['True'])
            variants = obj if isinstance(obj, dict) else {0: obj}
            geometry = None
            for base, local_object in sorted(variants.items()):
                source = _node(tree, 'GeometryNodeObjectInfo',
                    f'Local surface asset {variant_index}:{slot}:base{base}',
                    (2190, row-110-base*90), transform_space='ORIGINAL')
                source.inputs['Object'].default_value = local_object
                source.inputs['As Instance'].default_value = False
                if geometry is None:
                    geometry = source.outputs['Geometry']
                else:
                    active = _equal(tree, mode, base,
                        f'Fit kit {variant_index} slot {slot} to base {base}', (1950, row-180-base*90))
                    fitted = _node(tree, 'GeometryNodeSwitch', f'Resolved local fit {variant_index}:{slot}:{base}',
                        (2430, row-180-base*90), input_type='GEOMETRY')
                    tree.links.new(active, fitted.inputs['Switch'])
                    tree.links.new(geometry, fitted.inputs['False'])
                    tree.links.new(source.outputs['Geometry'], fitted.inputs['True'])
                    geometry = fitted.outputs['Output']
            install = _node(tree, 'GeometryNodeInstanceOnPoints',
                            f'Install surface kit {variant_index} at slot {slot}', (2670, row))
            tree.links.new(gate.outputs['Output'], install.inputs['Points'])
            tree.links.new(geometry, install.inputs['Instance'])
            realize = _node(tree, 'GeometryNodeRealizeInstances',
                            f'Realize surface kit {variant_index} slot {slot}', (2910, row))
            tree.links.new(install.outputs['Instances'], realize.inputs['Geometry'])
            tree.links.new(realize.outputs['Geometry'], join.inputs['Geometry'])
    baseline = _equal(tree, variant, 0, 'Preserve exact accepted surface for variant zero', (3300, -650))
    bypass = _node(tree, 'GeometryNodeSwitch', 'Variant zero bypasses supplementary assembly',
                   (3800, -400), input_type='GEOMETRY')
    tree.links.new(baseline, bypass.inputs['Switch'])
    tree.links.new(join.outputs['Geometry'], bypass.inputs['False'])
    tree.links.new(original, bypass.inputs['True'])
    tree.links.new(bypass.outputs['Output'], target)
    target.node.location.x = max(target.node.location.x, 4100)
    return variant_interface.identifier


def compile_surface(source_tree, identity, assets):
    """Return an independent two-seed master for fixed research dimensions.

    ``assets`` is exactly ``{1: {host_slot: local_mesh_object}, 2: {...}}``.
    Parts are additive surface details, never whole-building alternatives.
    The compatibility-v2 table permits upper variant 0, base states 0..2 and
    supplementary surface variants 0..2; dimensions and roof variants remain
    outside this study's contract.
    """
    import bpy

    if identity not in FAMILY_CONFIG:
        raise KeyError(f'Unknown ground-floor family: {identity!r}')
    config = FAMILY_CONFIG[identity]
    if source_tree.name != config['seeded_group']:
        raise ValueError(f'{identity}: expected source {config["seeded_group"]!r}')
    if source_tree.get('b3_seeded_family_id') != identity or source_tree.get('b3_compatibility_version') != 1:
        raise ValueError(f'{source_tree.name}: expected the accepted compatibility-v1 seeded family')
    source_stages = _stage_nodes(source_tree)
    source_resolve = source_stages['Resolve'].node_tree
    source_surface = source_stages['Surface'].node_tree
    _seed_source(source_tree)
    _seed_source(source_resolve)
    _validate_assets(assets)
    names = (source_tree.name.removesuffix('_Seeded') + '_Detailed',
             source_resolve.name + '.Detailed', source_surface.name + '.Detailed')
    for name in names:
        if bpy.data.node_groups.get(name) is not None:
            raise ValueError(f'Refusing to replace node group: {name}')
    created = []
    try:
        for tree in (source_tree, source_resolve, source_surface):
            created.append(tree.copy())
        master, resolved, surface = created
        for tree, name in zip(created, names):
            tree.name = name
        stages = _stage_nodes(master)
        stages['Resolve'].node_tree = resolved
        stages['Surface'].node_tree = surface
        resolve_seed, resolve_variant = _extend_resolve(resolved, config)
        surface_variant = _extend_surface(surface, assets)
        master_seed = _new_integer(master, 'Surface Seed', 'INPUT', SEED_MIN, SEED_MAX)
        raw_seed = _group_inputs(master, master_seed.identifier)[0]
        master.links.new(raw_seed, _socket_by_identifier(stages['Resolve'].inputs, resolve_seed))
        master.links.new(_socket_by_identifier(stages['Resolve'].outputs, resolve_variant),
                         _socket_by_identifier(stages['Surface'].inputs, surface_variant))
        master.links.new(stages['Resolve'].outputs['Mode'], stages['Surface'].inputs['Resolved Base Mode'])
        properties = {
            'b3_detail_source_group': source_tree.name,
            'b3_detail_source_resolve': source_resolve.name,
            'b3_detail_source_surface': source_surface.name,
            'b3_surface_channel': SURFACE_CHANNEL,
            'b3_surface_random_id': config['salt'] + SURFACE_CHANNEL,
            'b3_surface_legal_mask': SURFACE_LEGAL_MASK,
            'b3_compatibility_version': COMPATIBILITY_VERSION,
            'b3_surface_seed_algorithm': 'FunctionNodeRandomValue INT inclusive 0..2; explicit family+41001 ID',
            'b3_compatibility_table': 'upper=0; base=0..2; surface=0..2; all nine pairs legal',
        }
        for tree in created:
            for key, value in properties.items():
                tree[key] = value
        master['b3_scope'] = 'Fixed-dimension two-seed study; no production sizes or roof variation certification'
        master.description = 'Independent Structure/Surface Seed study; complete base states and additive host-local kits.'
        resolved.description = 'Independent building-wide base and surface channels, compatibility-v2 State.'
        surface.description = 'Accepted surface retained; optional local kits use actual host slots; variant zero bypass.'
        master.is_modifier = True
        for stage in SHARED_STAGES:
            if stages[stage].node_tree != source_stages[stage].node_tree:
                raise RuntimeError(f'{stage}: construction stage lost its accepted shared source')
        inputs = _interface_sockets(master, 'INPUT')
        if [socket.name for socket in inputs] != ['Structure Seed', 'Surface Seed']:
            raise RuntimeError('Detailed master must expose only the two independent seeds')
        return master
    except Exception:
        for tree in created:
            bpy.data.node_groups.remove(tree, do_unlink=True)
        raise
