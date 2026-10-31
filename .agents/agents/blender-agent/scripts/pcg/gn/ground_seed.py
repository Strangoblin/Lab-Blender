"""Seed complete accepted ground-floor states without cloning their geometry.

Only a master and its Resolve tree are copied. The seven construction stages
remain shared with the accepted deterministic study. One family/channel draw
feeds every original mode consumer before the original clamp and parameter
resolution; no individual component makes its own random choice.

Importing this module does not require Blender. Compilation requires an open
Blender file containing the accepted deterministic source groups.
"""
from __future__ import annotations


BASE_CHANNEL = 31001
COMPATIBILITY_VERSION = 1
BASE_LEGAL_MASK = 7
UPPER_VARIANT = 0
SEED_MIN = -2147483648
SEED_MAX = 2147483647
STAGES = ('Resolve', 'Layout', 'Boundary', 'Essential', 'Hosts', 'Surface',
          'Material', 'Assembly')

# These salts are stable recipe identities, not positions in a mutable list.
FAMILY_CONFIG = {
    'BR-H': {'source_group': 'PCG_B3_BR_House_Study',
                'seeded_group': 'PCG_B3_BR_House_Seeded', 'salt': 11211},
    'EA-H': {'source_group': 'PCG_B3_EA_House_Study',
                'seeded_group': 'PCG_B3_EA_House_Seeded', 'salt': 22313},
    'BR-A': {'source_group': 'PCG_B3_BR_Apartment_Study',
                'seeded_group': 'PCG_B3_BR_Apartment_Seeded', 'salt': 33427},
    'EA-A': {'source_group': 'PCG_B3_EA_Apartment_Study',
                'seeded_group': 'PCG_B3_EA_Apartment_Seeded', 'salt': 44531},
    'BR-T': {'source_group': 'PCG_B3_BR_Tower_Study',
                'seeded_group': 'PCG_B3_BR_Tower_Seeded', 'salt': 55633},
    'EA-T': {'source_group': 'PCG_B3_EA_Tower_Study',
                'seeded_group': 'PCG_B3_EA_Tower_Seeded', 'salt': 66739},
}
CONFIG_MAP = FAMILY_CONFIG


def _interface_sockets(tree, direction):
    return [item for item in tree.interface.items_tree
            if item.item_type == 'SOCKET' and item.in_out == direction]


def _interface_input(tree):
    sockets = _interface_sockets(tree, 'INPUT')
    if len(sockets) != 1 or sockets[0].name != 'Base Mode':
        raise ValueError(f'{tree.name}: expected the sole Base Mode research input')
    if sockets[0].socket_type != 'NodeSocketInt':
        raise TypeError(f'{tree.name}: Base Mode must be an integer interface')
    return sockets[0]


def _socket_by_identifier(sockets, identifier):
    candidates = [socket for socket in sockets if socket.identifier == identifier]
    if len(candidates) != 1:
        raise ValueError(f'Expected one socket with identifier {identifier!r}')
    return candidates[0]


def _active_socket(sockets, name, kind):
    candidates = [socket for socket in sockets
                  if socket.name == name and socket.bl_idname == kind and socket.enabled]
    if len(candidates) != 1:
        raise ValueError(f'Expected one enabled {kind} socket named {name!r}')
    return candidates[0]


def _stage_nodes(tree):
    groups = [node for node in tree.nodes if node.bl_idname == 'GeometryNodeGroup']
    stages = {}
    for node in groups:
        stage = node.node_tree.get('b3_stage') if node.node_tree else None
        if stage in stages or stage not in STAGES:
            raise ValueError(f'{tree.name}: ambiguous or undeclared stage {stage!r}')
        stages[stage] = node
    if len(groups) != 8 or set(stages) != set(STAGES):
        raise ValueError(f'{tree.name}: expected the eight accepted native stages')
    return stages


def _rename_seed_input(tree):
    interface = _interface_input(tree)
    identifier = interface.identifier
    interface.name = 'Structure Seed'
    interface.default_value = 0
    interface.min_value = SEED_MIN
    interface.max_value = SEED_MAX
    interface.force_non_field = True
    interface.description = 'Whole-building structure seed; one legal complete first-storey state.'
    if interface.identifier != identifier:
        raise RuntimeError('Interface rename unexpectedly changed its stable identifier')
    return identifier


def _publish_state(tree, raw_seed):
    outputs = [node for node in tree.nodes if node.bl_idname == 'NodeGroupOutput']
    state_interface = [socket for socket in _interface_sockets(tree, 'OUTPUT')
                       if socket.name == 'State']
    if len(outputs) != 1 or len(state_interface) != 1:
        raise ValueError(f'{tree.name}: expected one Resolve State output')
    target = _socket_by_identifier(outputs[0].inputs, state_interface[0].identifier)
    links = list(target.links)
    if len(links) != 1:
        raise ValueError(f'{tree.name}: State must retain its original geometry source')
    geometry = links[0].from_socket
    tree.links.remove(links[0])
    values = (
        ('b3_structure_seed', raw_seed),
        ('b3_structure_channel', BASE_CHANNEL),
        ('b3_compatibility_version', COMPATIBILITY_VERSION),
        ('b3_upper_variant', UPPER_VARIANT),
        ('b3_base_legal_mask', BASE_LEGAL_MASK),
    )
    for index, (name, value) in enumerate(values):
        node = tree.nodes.new('GeometryNodeStoreNamedAttribute')
        node.name = node.label = name
        node.data_type = 'INT'
        node.domain = 'POINT'
        node.location = (1650 + index * 230, -380)
        node.inputs['Name'].default_value = name
        node.inputs['Selection'].default_value = True
        tree.links.new(geometry, node.inputs['Geometry'])
        value_socket = _active_socket(node.inputs, 'Value', 'NodeSocketInt')
        if hasattr(value, 'is_output'):
            tree.links.new(value, value_socket)
        else:
            value_socket.default_value = value
        geometry = node.outputs['Geometry']
    tree.links.new(geometry, target)
    outputs[0].location.x = max(outputs[0].location.x, 2900)


def compile_seeded(source_tree, identity):
    """Return a seed-driven native master, preserving its accepted source.

    The current compatibility table contains exactly three legal base states
    for upper variant 0. Additional upper states must version that table before
    changing the draw; this function intentionally makes no size or Surface
    Seed promises.
    """
    import bpy

    if identity not in FAMILY_CONFIG:
        raise KeyError(f'Unknown ground-floor family: {identity!r}')
    config = FAMILY_CONFIG[identity]
    if source_tree.name != config['source_group']:
        raise ValueError(f'{identity}: expected source {config["source_group"]!r}')
    source_stages = _stage_nodes(source_tree)
    source_resolve = source_stages['Resolve'].node_tree
    _interface_input(source_tree)
    _interface_input(source_resolve)
    master_name = config['seeded_group']
    resolve_name = source_resolve.name + '.Seeded'
    for name in (master_name, resolve_name):
        if bpy.data.node_groups.get(name) is not None:
            raise ValueError(f'Refusing to replace node group: {name}')

    master = None
    resolved = None
    try:
        master = source_tree.copy()
        master.name = master_name
        resolved = source_resolve.copy()
        resolved.name = resolve_name
        stages = _stage_nodes(master)
        stages['Resolve'].node_tree = resolved
        _rename_seed_input(master)
        raw_identifier = _rename_seed_input(resolved)

        # Collect every former raw-mode consumer before adding the Seed link.
        # In particular b3_requested_mode now records the selected mode, while
        # the unmodified original clamp still defines b3_base_mode.
        raw_sockets = [_socket_by_identifier(node.outputs, raw_identifier)
                       for node in resolved.nodes if node.bl_idname == 'NodeGroupInput']
        if not raw_sockets:
            raise ValueError(f'{resolved.name}: no group input node')
        consumers = []
        for raw in raw_sockets:
            for link in list(raw.links):
                consumers.append(link.to_socket)
                resolved.links.remove(link)
        if not consumers:
            raise ValueError(f'{resolved.name}: Base Mode has no consumers')

        random = resolved.nodes.new('FunctionNodeRandomValue')
        random.name = random.label = 'One legal complete base state'
        random.data_type = 'INT'
        random.location = (-380, -380)
        _active_socket(random.inputs, 'Min', 'NodeSocketInt').default_value = 0
        _active_socket(random.inputs, 'Max', 'NodeSocketInt').default_value = 2
        # Unlinked ID has an implicit Index field even when default_value is
        # assigned. A linked integer constant makes this a building constant,
        # so the resolved mode can enter constant-only construction stages.
        channel = resolved.nodes.new('FunctionNodeInputInt')
        channel.name = channel.label = 'Stable building family and base channel'
        channel.integer = config['salt'] + BASE_CHANNEL
        channel.location = (-620, -540)
        resolved.links.new(channel.outputs[0], random.inputs['ID'])
        resolved.links.new(raw_sockets[0], random.inputs['Seed'])
        draw = _active_socket(random.outputs, 'Value', 'NodeSocketInt')
        for consumer in consumers:
            resolved.links.new(draw, consumer)
        _publish_state(resolved, raw_sockets[0])

        properties = {
            'b3_seed_source_group': source_tree.name,
            'b3_seed_source_resolve': source_resolve.name,
            'b3_seeded_family_id': identity,
            'b3_structure_channel': BASE_CHANNEL,
            'b3_family_salt': config['salt'],
            'b3_random_id': config['salt'] + BASE_CHANNEL,
            'b3_base_legal_mask': BASE_LEGAL_MASK,
            'b3_compatibility_version': COMPATIBILITY_VERSION,
            'b3_upper_variant': UPPER_VARIANT,
            'b3_seed_algorithm': 'FunctionNodeRandomValue INT inclusive 0..2; explicit family+channel ID',
        }
        for tree in (master, resolved):
            for key, value in properties.items():
                tree[key] = value
        master['b3_scope'] = 'Fixed-dimension Structure Seed study; no production size or Surface Seed certification'
        master.description = 'Seed-resolved complete legal first-storey states; seven accepted construction stages shared.'
        resolved.description = 'One stable family/channel draw precedes the accepted complete mode resolution.'
        master.is_modifier = True

        # Deliberately fail rather than silently baking or independently
        # cloning any accepted construction stage.
        for stage in STAGES[1:]:
            if stages[stage].node_tree != source_stages[stage].node_tree:
                raise RuntimeError(f'{stage}: construction stage lost its accepted shared source')
        return master
    except Exception:
        if master is not None:
            bpy.data.node_groups.remove(master, do_unlink=True)
        if resolved is not None:
            bpy.data.node_groups.remove(resolved, do_unlink=True)
        raise
