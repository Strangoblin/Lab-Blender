"""GN interface and modifier input access: Blender 5.2 RNA and ID-property fallback."""


def simple(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if hasattr(value, 'bl_rna') and hasattr(value, 'name'):
        return {'datablock': value.name, 'type': value.bl_rna.identifier}
    if hasattr(value, 'to_dict'):
        return {str(key): simple(item) for key, item in value.to_dict().items()}
    try:
        return [simple(item) for item in value]
    except TypeError:
        raise TypeError('Unsupported RNA evidence value: ' + type(value).__name__) from None


def interface_sockets(tree, direction='INPUT'):
    result = {}
    for socket in tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == direction:
            if socket.name in result:
                raise ValueError('Duplicate ' + direction + ' socket name: ' + socket.name)
            result[socket.name] = socket
    return result


def interface_inventory(tree):
    records = []
    for socket in tree.interface.items_tree:
        if socket.item_type != 'SOCKET':
            continue
        record = {'name': socket.name, 'identifier': socket.identifier,
                  'in_out': socket.in_out, 'socket_type': socket.socket_type}
        for field in ('description', 'default_value', 'min_value', 'max_value',
                      'force_non_field', 'attribute_domain', 'hide_value'):
            if hasattr(socket, field):
                record[field] = simple(getattr(socket, field))
        records.append(record)
    return records


def typed_modifier_input(modifier, socket):
    properties = getattr(modifier, 'properties', None)
    inputs = getattr(properties, 'inputs', None)
    if inputs is None:
        return None
    try:
        return getattr(inputs, socket.identifier)
    except AttributeError:
        # A present typed interface missing its socket is corruption, not an
        # invitation to silently write a dead legacy ID property.
        raise ValueError('Typed modifier input is missing: ' + socket.identifier) from None


def modifier_value(modifier, socket):
    # A modifier's Geometry input is supplied by its object geometry. Blender
    # exposes a typed holder without a value member; it is not a scalar input.
    if socket.socket_type == 'NodeSocketGeometry':
        return None
    typed = typed_modifier_input(modifier, socket)
    value = typed.value if typed is not None else modifier.get(
        socket.identifier, getattr(socket, 'default_value', None))
    return simple(value)


def modifier_uses_attribute(modifier, socket):
    if socket.socket_type == 'NodeSocketGeometry':
        return False
    typed = typed_modifier_input(modifier, socket)
    return typed.type == 'ATTRIBUTE' if typed is not None else bool(
        modifier.get(socket.identifier + '_use_attribute', False))


def _attribute_field(typed):
    for name in ('attribute_name', 'attribute'):
        if hasattr(typed, name):
            return name
    raise ValueError('Typed input has no supported attribute-name property')


def modifier_attribute_name(modifier, socket):
    typed = typed_modifier_input(modifier, socket)
    if typed is not None:
        return getattr(typed, _attribute_field(typed)) if modifier_uses_attribute(modifier, socket) else None
    return modifier.get(socket.identifier + '_attribute_name', '') if modifier_uses_attribute(modifier, socket) else None


def _constant_mode(typed):
    if typed.type != 'ATTRIBUTE':
        return
    candidates = ('VALUE', 'CONSTANT')
    rna = getattr(typed, 'bl_rna', None)
    if rna is not None:
        enum = rna.properties.get('type')
        if enum is not None:
            identifiers = {item.identifier for item in enum.enum_items}
            candidates = tuple(mode for mode in candidates if mode in identifiers)
    if not candidates:
        raise ValueError('Typed input has no supported constant mode')
    typed.type = candidates[0]


def set_modifier_value(modifier, socket, value, *, constant=True):
    """Assign through RNA so float32/enums receive Blender's actual coercion."""
    if socket.socket_type == 'NodeSocketGeometry':
        if value is not None:
            raise ValueError('Modifier Geometry input cannot receive a scalar value')
        return None
    typed = typed_modifier_input(modifier, socket)
    if typed is not None:
        if constant:
            _constant_mode(typed)
        typed.value = value
    else:
        modifier[socket.identifier] = value
        if constant and socket.identifier + '_use_attribute' in modifier:
            modifier[socket.identifier + '_use_attribute'] = False
    return modifier_value(modifier, socket)


def set_modifier_attribute(modifier, socket, name):
    if socket.socket_type == 'NodeSocketGeometry':
        raise ValueError('Modifier Geometry input cannot use an attribute mask')
    if getattr(socket, 'force_non_field', False):
        raise ValueError('Socket is constant-only: ' + socket.name)
    if not isinstance(name, str) or not name:
        raise ValueError('Attribute name must be nonempty text')
    typed = typed_modifier_input(modifier, socket)
    if typed is not None:
        field = _attribute_field(typed)
        setattr(typed, field, name)
        typed.type = 'ATTRIBUTE'
    else:
        modifier[socket.identifier + '_attribute_name'] = name
        modifier[socket.identifier + '_use_attribute'] = True


def parameters(modifier):
    return {name: modifier_value(modifier, socket)
            for name, socket in interface_sockets(modifier.node_group).items()}


def parameter_inventory(modifier):
    return {name: {'value': modifier_value(modifier, socket),
                   'uses_attribute': modifier_uses_attribute(modifier, socket),
                   'attribute_name': modifier_attribute_name(modifier, socket)}
            for name, socket in interface_sockets(modifier.node_group).items()}


def assign_parameters(modifier, values, *, defaults=True):
    sockets = interface_sockets(modifier.node_group)
    unknown = set(values) - set(sockets)
    if unknown:
        raise ValueError('Unknown GN input(s): ' + ', '.join(sorted(unknown)))
    for name, socket in sockets.items():
        if name in values:
            set_modifier_value(modifier, socket, values[name])
        elif defaults and hasattr(socket, 'default_value'):
            set_modifier_value(modifier, socket, socket.default_value)
    return parameters(modifier)
