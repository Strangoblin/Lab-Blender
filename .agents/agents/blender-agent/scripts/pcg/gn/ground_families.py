"""Compile finite first-storey domains into eight explicit native stages.

Tables contain occupied boxes and stable installation addresses. Body assets
are only the fixed upper shell, never a completed building variant. A finite
research selector precedes seed integration and exposes no size promises.
"""
from pcg.gn.graph import Graph

OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')


def point(g, position=(0, 0, 0), **attributes):
    result = g.one_point(position)
    for name, (kind, value) in attributes.items():
        result = g.store(result, name, kind, value)
    return result


def choose(g, mode, values, kind='FLOAT'):
    if all(value == values[0] for value in values[1:]):
        return values[0]
    result = values[0]
    for index, value in enumerate(values[1:], 1):
        result = g.switch(kind, g.compare('EQUAL', mode, index), result, value)
    return result


def install(g, points, obj):
    source = g.node('GeometryNodeObjectInfo', 'Declared part ' + obj['b3_asset_group'],
                    transform_space='ORIGINAL')
    source.inputs['Object'].default_value = obj
    source.inputs['As Instance'].default_value = False
    inst = g.node('GeometryNodeInstanceOnPoints', 'Install declared component')
    g.put(inst.inputs['Points'], points)
    g.put(inst.inputs['Instance'], source.outputs['Geometry'])
    realized = g.node('GeometryNodeRealizeInstances', 'Realize at assembly boundary')
    g.put(realized.inputs['Geometry'], inst.outputs['Instances'])
    return realized.outputs['Geometry']


def compile_family(config, plans, assets, specs, palette):
    if len(plans) != 3 or [p['mode'] for p in plans] != [0, 1, 2]:
        raise ValueError('Three ordered deterministic plans are required')
    boxes = [{item['key']: item for item in plan['body_boxes']} for plan in plans]
    hosts = [{item['slot']: item for item in plan['opening_hosts']} for plan in plans]
    if any(set(table) != set(boxes[0]) for table in boxes) or any(set(table) != set(hosts[0]) for table in hosts):
        raise ValueError('Finite states must preserve box and host addresses')
    if set(assets) != set(specs):
        raise ValueError('Every asset needs one explicit assembly specification')
    prefix = config['prefix']
    resolve = Graph(prefix + 'Resolve', [('Base Mode', 'Int', 0)],
        [('Mode', 'Int'), ('State', 'Geometry')], description='Resolve a complete finite first-storey state.')
    raw = resolve.input.outputs['Base Mode']
    mode = resolve.integer('MINIMUM', resolve.integer('MAXIMUM', raw, 0), 2)
    resolve.out('Mode', mode)
    resolve.out('State', point(resolve, b3_base_mode=('INT', mode),
        b3_requested_mode=('INT', raw), b3_valid=('BOOLEAN', True)))

    layout = Graph(prefix + 'Layout', [('Mode', 'Int')],
        [('Body Domain', 'Geometry'), ('Support Domain', 'Geometry'), ('Opening Domain', 'Geometry')],
        description='Occupied box descriptors, fixed support origin and stable semantic host slots.')
    mode = layout.input.outputs['Mode']
    box_points = []
    for slot, key in enumerate(boxes[0]):
        rows = [table[key] for table in boxes]
        coordinates = [choose(layout, mode, [row['center'][axis] for row in rows]) for axis in range(3)]
        sizes = [choose(layout, mode, [row['size'][axis] for row in rows]) for axis in range(3)]
        roles = [list(palette).index(row['material']) for row in rows]
        box_points.append(point(layout, layout.vector(*coordinates),
            b3_size=('FLOAT_VECTOR', layout.vector(*sizes)), b3_box_slot=('INT', slot),
            b3_material_role=('INT', choose(layout, mode, roles, 'INT')),
            b3_box_active=('BOOLEAN', choose(layout, mode, [row.get('active', True) for row in rows], 'BOOLEAN'))))
    occupied = layout.node('GeometryNodeSeparateGeometry', 'Active occupied cells only', domain='POINT')
    layout.put(occupied.inputs['Geometry'], layout.join(*box_points))
    active, _ = layout.named('b3_box_active', 'BOOLEAN')
    layout.put(occupied.inputs['Selection'], active)
    host_points = []
    kinds = sorted({row['kind'] for table in hosts for row in table.values()})
    for slot in sorted(hosts[0]):
        rows = [table[slot] for table in hosts]
        position = layout.vector(*[choose(layout, mode, [row['position'][axis] for row in rows]) for axis in range(3)])
        host_points.append(point(layout, position, b3_slot=('INT', slot),
            b3_host_kind=('INT', choose(layout, mode, [kinds.index(row['kind']) for row in rows], 'INT'))))
    layout.out('Body Domain', occupied.outputs['Selection'])
    layout.out('Support Domain', layout.one_point())
    layout.out('Opening Domain', layout.join(*host_points))

    boundary = Graph(prefix + 'Boundary', [('Body Domain', 'Geometry'), ('Support Domain', 'Geometry')],
        [('Body', 'Geometry')], description='Union occupied envelope regions only; real recesses stay external.')
    cube = boundary.node('GeometryNodeMeshCube', 'Closed unit occupied cell')
    cube.inputs['Size'].default_value = (1, 1, 1)
    size, _ = boundary.named('b3_size', 'FLOAT_VECTOR')
    inst = boundary.node('GeometryNodeInstanceOnPoints', 'Occupy body descriptors')
    boundary.put(inst.inputs['Points'], boundary.input.outputs['Body Domain'])
    boundary.put(inst.inputs['Instance'], cube.outputs['Mesh'])
    boundary.put(inst.inputs['Scale'], size)
    realize = boundary.node('GeometryNodeRealizeInstances', 'Realize occupied cells')
    boundary.put(realize.inputs['Geometry'], inst.outputs['Instances'])
    role, _ = boundary.named('b3_material_role', 'INT')
    cells = boundary.store(realize.outputs['Geometry'], 'b3_material_role', 'INT', role, domain='FACE')
    parts = [cells]
    for key, spec in specs.items():
        if spec['stream'] == 'Body':
            if spec['domain'] != 'fixed' or sorted(spec['modes']) != [0, 1, 2]:
                raise ValueError('Only one fixed upper shell may be an asset in Boundary')
            parts.append(install(boundary, boundary.input.outputs['Support Domain'], assets[key]))
    union = boundary.node('GeometryNodeMeshBoolean', 'Remove interior common envelope faces',
                          operation='UNION', solver='EXACT')
    # Independently transformed adjacent cells can disagree by a float32 ulp.
    # Normalize occupied-boundary coordinates to the declared 0.1 mm grid
    # before CSG, so coplanar interfaces cannot create microscopic slivers.
    position = boundary.node('GeometryNodeInputPosition', 'Occupied coordinate')
    scaled = boundary.node('ShaderNodeVectorMath', 'Boundary precision units', operation='SCALE')
    boundary.put(scaled.inputs[0], position.outputs['Position'])
    scaled.inputs['Scale'].default_value = 10000.0
    biased = boundary.vector_add(scaled.outputs['Vector'], (.5, .5, .5))
    snap = boundary.node('ShaderNodeVectorMath', 'Nearest occupied grid coordinate', operation='SNAP')
    boundary.put(snap.inputs[0], biased)
    snap.inputs[1].default_value = (1, 1, 1)
    restored = boundary.node('ShaderNodeVectorMath', 'Boundary coordinates in metres', operation='SCALE')
    boundary.put(restored.inputs[0], snap.outputs['Vector'])
    restored.inputs['Scale'].default_value = .0001
    set_position = boundary.node('GeometryNodeSetPosition', 'Normalize occupied boundaries before union')
    boundary.put(set_position.inputs['Geometry'], boundary.join(*parts))
    boundary.put(set_position.inputs['Position'], restored.outputs['Vector'])
    boundary.put(union.inputs['Mesh 2'], set_position.outputs['Geometry'])
    if union.inputs.get('Self Intersection'):
        union.inputs['Self Intersection'].default_value = True
    boundary.out('Body', union.outputs['Mesh'])

    host_stage = Graph(prefix + 'Hosts', [('Opening Domain', 'Geometry')], [('Hosts', 'Geometry')],
        description='Stable addresses from resolved Layout; final mesh indices are never installation IDs.')
    host_stage.out('Hosts', host_stage.store(host_stage.input.outputs['Opening Domain'],
                                          'b3_host_valid', 'BOOLEAN', True))
    stage_inputs = [('Mode', 'Int'), ('Support Domain', 'Geometry'), ('Hosts', 'Geometry')]
    essential = Graph(prefix + 'Essential', stage_inputs, [('Essential', 'Geometry')],
        description='Required supports, thresholds, platforms and protective structure.')
    surface = Graph(prefix + 'Surface', stage_inputs, [('Surface', 'Geometry')],
        description='Upper facade and compatible local infill on resolved installation addresses.')
    streams = {'Essential': [], 'Surface': []}
    for key, spec in specs.items():
        if spec['stream'] == 'Body':
            continue
        g = essential if spec['stream'] == 'Essential' else surface
        points = g.input.outputs['Support Domain']
        if spec['domain'] == 'host':
            address, _ = g.named('b3_slot', 'INT')
            select = g.node('GeometryNodeSeparateGeometry', 'Actual host ' + str(spec['slot']), domain='POINT')
            g.put(select.inputs['Geometry'], g.input.outputs['Hosts'])
            g.put(select.inputs['Selection'], g.compare('EQUAL', address, spec['slot']))
            points = select.outputs['Selection']
        installed = install(g, points, assets[key])
        if sorted(spec['modes']) != [0, 1, 2]:
            allowed = False
            for index in spec['modes']:
                allowed = g.boolean('OR', allowed, g.compare('EQUAL', g.input.outputs['Mode'], index))
            installed = g.switch('GEOMETRY', allowed, None, installed)
        streams[spec['stream']].append(installed)
    essential.out('Essential', essential.join(*streams['Essential']))
    surface.out('Surface', surface.join(*streams['Surface']))

    material = Graph(prefix + 'Material',
        [(name, 'Geometry') for name in ('Body', 'Essential', 'Surface')]
        + [(key, 'Material', value) for key, value in palette.items()],
        [(name, 'Geometry') for name in ('Body', 'Essential', 'Surface')],
        description='Assign explicit FACE material roles after envelope and detail construction.')
    role, _ = material.named('b3_material_role', 'INT')
    for branch in ('Body', 'Essential', 'Surface'):
        geometry = material.input.outputs[branch]
        for index, key in enumerate(palette):
            node = material.node('GeometryNodeSetMaterial', branch + ' material ' + key)
            material.put(node.inputs['Geometry'], geometry)
            material.put(node.inputs['Selection'], material.compare('EQUAL', role, index))
            material.put(node.inputs['Material'], material.input.outputs[key])
            geometry = node.outputs['Geometry']
        material.out(branch, geometry)
    assembly = Graph(prefix + 'Assembly',
        [(name, 'Geometry') for name in ('Body', 'Essential', 'Surface', 'Hosts', 'State')],
        [(name, 'Geometry') for name in OUTPUTS], description='Join completed streams and publish the eight standard outputs.')
    b, e, s, h, t = (assembly.input.outputs[n] for n in ('Body', 'Essential', 'Surface', 'Hosts', 'State'))
    for name, value in zip(OUTPUTS, (assembly.join(b, e, s), b, assembly.join(e, s), b, e, s, h, t)):
        assembly.out(name, value)
    master = Graph(config['group'], [('Base Mode', 'Int', 0)], [(name, 'Geometry') for name in OUTPUTS],
        description=config['title'] + '; fixed research dimensions, three complete finite first-storey states.')
    r = master.group(resolve.tree, '01 Resolve', **{'Base Mode': master.input.outputs['Base Mode']})
    l = master.group(layout.tree, '02 Layout', Mode=r.outputs['Mode'])
    b = master.group(boundary.tree, '03 Boundary', **{'Body Domain': l.outputs['Body Domain'], 'Support Domain': l.outputs['Support Domain']})
    h = master.group(host_stage.tree, '05 Hosts', **{'Opening Domain': l.outputs['Opening Domain']})
    e = master.group(essential.tree, '04 Essential', Mode=r.outputs['Mode'], **{'Support Domain': l.outputs['Support Domain'], 'Hosts': h.outputs['Hosts']})
    s = master.group(surface.tree, '06 Surface', Mode=r.outputs['Mode'], **{'Support Domain': l.outputs['Support Domain'], 'Hosts': h.outputs['Hosts']})
    m = master.group(material.tree, '07 Material', Body=b.outputs['Body'], Essential=e.outputs['Essential'], Surface=s.outputs['Surface'])
    a = master.group(assembly.tree, '08 Assembly', Body=m.outputs['Body'], Essential=m.outputs['Essential'], Surface=m.outputs['Surface'], Hosts=h.outputs['Hosts'], State=r.outputs['State'])
    for name in OUTPUTS:
        master.out(name, a.outputs[name])
    for index, node in enumerate((r, l, b, e, h, s, m, a)):
        node.location = (index * 280, 0)
    master.input.location = (-300, 0)
    master.output.location = (2400, 0)
    master.tree.is_modifier = True
    master.tree['b3_study_id'] = config['id']
    master.tree['b3_boundary_grid_metres'] = .0001
    master.tree['b3_scope'] = 'Fixed-size finite study; no random seed or production certification'
    for stage in (resolve, layout, boundary, essential, host_stage, surface, material, assembly):
        stage.tree['b3_stage'] = stage.tree.name.removeprefix(prefix)
    return master.tree
