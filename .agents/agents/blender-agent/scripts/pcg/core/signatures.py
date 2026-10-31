"""Functional graph signatures and static dependency/asset evidence.

The graph schema is versioned separately from historical snapshots. Reachable
counts include all referenced branches and never claim evaluation work counts.
"""
from collections import Counter

from .io import record_hash
from .rna import interface_inventory


def plain_exact(value):
    """Preserve exact floats and named ID references in functional snapshots."""
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return {'float_hex': value.hex()}
    if hasattr(value, 'bl_rna') and hasattr(value, 'name_full'):
        return {'id_type': type(value).__name__, 'name': value.name_full}
    if hasattr(value, 'keys'):
        return {str(key): plain_exact(value[key]) for key in sorted(value.keys())}
    if isinstance(value, set):
        return sorted(value)
    try:
        return [plain_exact(item) for item in value]
    except TypeError:
        raise TypeError('Unsupported functional snapshot value: ' + type(value).__name__) from None


def custom_properties(data):
    return {key: plain_exact(data[key]) for key in sorted(data.keys()) if key != '_RNA_UI'}


def rna_properties(data, excluded=()):
    result = {}
    for prop in data.bl_rna.properties:
        if prop.identifier in {'rna_type', *excluded} or prop.type in ('POINTER', 'COLLECTION') or prop.is_readonly:
            continue
        result[prop.identifier] = plain_exact(getattr(data, prop.identifier))
    return result


def tree_snapshot(tree, *, include_name=False):
    """Inputs, links, functional RNA, ID references, enums and interface fields.

    UI layout/selection is excluded. Nested tree content is signed separately,
    so this snapshot contains references instead of recursively duplicating it.
    """
    ui = ('select', 'location', 'width', 'width_hidden', 'height', 'hide',
          'show_options', 'show_preview', 'show_texture', 'use_custom_color', 'color', 'label')
    nodes = []
    for node in sorted(tree.nodes, key=lambda node: node.name):
        record = {'name': node.name, 'type': node.bl_idname,
                  'properties': rna_properties(node, ui), 'custom': custom_properties(node)}
        for direction in ('inputs', 'outputs'):
            record[direction] = [{'identifier': socket.identifier, 'name': socket.name,
                                   'type': socket.bl_idname,
                                   'default': plain_exact(getattr(socket, 'default_value', None))}
                                  for socket in getattr(node, direction)]
        for field in ('image', 'node_tree', 'object', 'texture'):
            if hasattr(node, field):
                record[field] = plain_exact(getattr(node, field))
        for field in ('enum_definition', 'index_switch_items', 'state_items', 'repeat_items'):
            if hasattr(node, field):
                items = getattr(node, field)
                items = getattr(items, 'enum_items', items)
                record[field] = [{'name': item.name,
                                   'identifier': getattr(item, 'identifier', None),
                                   'socket_type': getattr(item, 'socket_type', None)} for item in items]
        nodes.append(record)
    links = sorted((link.from_node.name, link.from_socket.identifier,
                    link.to_node.name, link.to_socket.identifier) for link in tree.links)
    record = {'schema': 'pcg.core.functional-tree/v1', 'custom': custom_properties(tree),
              'interface': plain_exact(interface_inventory(tree)), 'nodes': nodes, 'links': links}
    if include_name:
        record['name'] = tree.name
    return record


def tree_signature(tree):
    return record_hash(tree_snapshot(tree))


def group_inventory(tree):
    groups, objects, materials = [], [], []
    for node in tree.nodes:
        if node.type == 'GROUP':
            groups.append(node.node_tree.name if node.node_tree else None)
        if node.bl_idname == 'GeometryNodeObjectInfo':
            socket = node.inputs['Object']
            objects.append({'node': node.name,
                            'object': socket.default_value.name if socket.default_value else None,
                            'linked': socket.is_linked})
        if node.bl_idname == 'GeometryNodeSetMaterial':
            socket = node.inputs['Material']
            materials.append({'node': node.name,
                              'material': socket.default_value.name if socket.default_value else None,
                              'linked': socket.is_linked})
    return {'name': tree.name, 'nodes': len(tree.nodes), 'links': len(tree.links),
            'node_types': dict(sorted(Counter(node.bl_idname for node in tree.nodes).items())),
            'groups': sorted(set(groups), key=str), 'object_info': objects, 'set_material': materials,
            'invalid_links': sum(not link.is_valid for link in tree.links),
            'undefined_nodes': sum(node.bl_idname == 'NodeUndefined' for node in tree.nodes)}


def graph_inventory(tree):
    """Finite static walk; cycles and missing group references remain visible."""
    seen, pending, records = set(), [tree], []
    while pending:
        current = pending.pop()
        pointer = current.as_pointer()
        if pointer in seen:
            continue
        seen.add(pointer)
        records.append(group_inventory(current))
        pending.extend(node.node_tree for node in current.nodes
                       if node.type == 'GROUP' and node.node_tree is not None)
    records.sort(key=lambda item: item['name'])
    return {'schema': 'pcg.core.static-graph/v1', 'root': tree.name,
            'groups': records, 'reachable_groups': len(records),
            'static_reachable_nodes': sum(record['nodes'] for record in records),
            'static_reachable_links': sum(record['links'] for record in records),
            'scope': 'All referenced branches; static counts do not measure per-evaluation execution.'}


def asset_record(obj):
    """Raw asset dependency evidence, not an evaluated recipe result."""
    from .mesh import mesh_record, named_attributes
    record = {'object': obj.name, 'object_type': obj.type,
              'metadata': custom_properties(obj),
              'library': plain_exact(obj.library),
              'collections': sorted(collection.name for collection in obj.users_collection)}
    if obj.type == 'MESH':
        record.update(mesh=obj.data.name, raw_mesh=mesh_record(obj.data),
                      raw_attributes=named_attributes(obj.data))
    return record
