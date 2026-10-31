"""Classic office pilot: occupied envelope domains and hosted base families.

Fixed research dimensions; only the finite ground-floor state is selectable.
The upper building is shared; no completed building variant is switched.
"""
from pcg.gn.graph import Graph

OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')


def _point(g, position=(0, 0, 0), **attributes):
    result = g.one_point(position)
    for name, (kind, value) in attributes.items():
        result = g.store(result, name, kind, value)
    return result


def _install(g, points, obj):
    source = g.node('GeometryNodeObjectInfo', 'Declared part ' + obj['b3_asset_group'],
                    transform_space='ORIGINAL')
    source.inputs['Object'].default_value = obj
    source.inputs['As Instance'].default_value = False
    inst = g.node('GeometryNodeInstanceOnPoints', 'Install at resolved address')
    g.put(inst.inputs['Points'], points)
    g.put(inst.inputs['Instance'], source.outputs['Geometry'])
    realize = g.node('GeometryNodeRealizeInstances', 'Realize declared part')
    g.put(realize.inputs['Geometry'], inst.outputs['Instances'])
    return realize.outputs['Geometry']


def compile_tower(assets, palette, specs):
    prefix = 'B3.BR.T.'
    resolve = Graph(prefix + 'Resolve', [('Base Mode', 'Int', 0)],
        [('Mode', 'Int'), ('Enclosure Y', 'Float'), ('Anchor Y', 'Float'),
         ('Glass Family', 'Bool'), ('State', 'Geometry')],
        description='Clamp a complete finite ground-floor state; no random draw.')
    raw = resolve.input.outputs['Base Mode']
    mode = resolve.integer('MINIMUM', resolve.integer('MAXIMUM', raw, 0), 2)
    is1 = resolve.compare('EQUAL', mode, 1)
    is2 = resolve.compare('EQUAL', mode, 2)
    front = resolve.switch('FLOAT', is2, resolve.switch('FLOAT', is1, -8.6, -6.0), -2.4)
    anchor = resolve.math('SUBTRACT', front, .08)
    glass = resolve.compare('GREATER_THAN', mode, 0)
    state = _point(resolve, b3_base_mode=('INT', mode), b3_requested_mode=('INT', raw),
                   b3_valid=('BOOLEAN', True))
    for name, value in (('Mode', mode), ('Enclosure Y', front), ('Anchor Y', anchor),
                        ('Glass Family', glass), ('State', state)):
        resolve.out(name, value)

    layout = Graph(prefix + 'Layout', [('Enclosure Y', 'Float'), ('Anchor Y', 'Float')],
        [('Body Domain', 'Geometry'), ('Support Domain', 'Geometry'), ('Opening Domain', 'Geometry')],
        description='Two occupied boxes, fixed support origin and five stable opening addresses.')
    front = layout.input.outputs['Enclosure Y']
    upper = _point(layout, (0, 0, 23.55), b3_size=('FLOAT_VECTOR', (24, 18, 36.3)))
    lower = _point(layout,
        layout.vector(0, layout.math('MULTIPLY', layout.math('ADD', 9, front), .5), 2.7),
        b3_size=('FLOAT_VECTOR', layout.vector(24, layout.math('SUBTRACT', 9, front), 5.4)))
    points = [_point(layout, layout.vector(x, layout.input.outputs['Anchor Y'], 0),
                     b3_slot=('INT', slot))
              for slot, x in enumerate((-8.8, -4.4, 0.0, 4.4, 8.8))]
    layout.out('Body Domain', layout.join(upper, lower))
    layout.out('Support Domain', layout.one_point())
    layout.out('Opening Domain', layout.join(*points))

    boundary = Graph(prefix + 'Boundary', [('Body Domain', 'Geometry')], [('Body', 'Geometry')],
        description='Union only occupied envelope boxes; the front void remains outside the body.')
    cube = boundary.node('GeometryNodeMeshCube', 'Closed unit cell')
    cube.inputs['Size'].default_value = (1, 1, 1)
    size, _ = boundary.named('b3_size', 'FLOAT_VECTOR')
    inst = boundary.node('GeometryNodeInstanceOnPoints', 'Occupy declared body regions')
    boundary.put(inst.inputs['Points'], boundary.input.outputs['Body Domain'])
    boundary.put(inst.inputs['Instance'], cube.outputs['Mesh'])
    boundary.put(inst.inputs['Scale'], size)
    real = boundary.node('GeometryNodeRealizeInstances', 'Shell region inputs')
    boundary.put(real.inputs['Geometry'], inst.outputs['Instances'])
    union = boundary.node('GeometryNodeMeshBoolean', 'Remove internal common faces',
                          operation='UNION', solver='EXACT')
    boundary.put(union.inputs['Mesh 2'], real.outputs['Geometry'])
    if union.inputs.get('Self Intersection'):
        union.inputs['Self Intersection'].default_value = True
    boundary.out('Body', union.outputs['Mesh'])

    hosts = Graph(prefix + 'Hosts', [('Opening Domain', 'Geometry')], [('Hosts', 'Geometry')],
        description='Preserve the five stable layout slots, including central entry slot 2.')
    hosts.out('Hosts', hosts.store(hosts.input.outputs['Opening Domain'], 'b3_host_valid', 'BOOLEAN', True))
    stage_inputs = [('Support Domain', 'Geometry'), ('Hosts', 'Geometry'), ('Glass Family', 'Bool')]
    essential = Graph(prefix + 'Essential', stage_inputs, [('Essential', 'Geometry')],
        description='Fixed slab, six column chains and rear core; required hosted doorway frames.')
    surface = Graph(prefix + 'Surface', stage_inputs, [('Surface', 'Geometry')],
        description='Shared upper facade and roof; stone or glass base parts installed on actual hosts.')
    streams = {'Essential': [], 'Surface': []}
    for key, obj in assets.items():
        spec = specs[key]
        g = essential if spec['stream'] == 'Essential' else surface
        points = g.input.outputs['Support Domain']
        if spec['domain'] == 'host':
            slot, _ = g.named('b3_slot', 'INT')
            select = g.node('GeometryNodeSeparateGeometry', 'Host slot ' + str(spec['slot']), domain='POINT')
            g.put(select.inputs['Geometry'], g.input.outputs['Hosts'])
            g.put(select.inputs['Selection'], g.compare('EQUAL', slot, spec['slot']))
            points = select.outputs['Selection']
        installed = _install(g, points, obj)
        if spec['family'] != 'all':
            installed = (g.switch('GEOMETRY', g.input.outputs['Glass Family'], installed, None)
                         if spec['family'] == 'stone' else
                         g.switch('GEOMETRY', g.input.outputs['Glass Family'], None, installed))
        streams[spec['stream']].append(installed)
    essential.out('Essential', essential.join(*streams['Essential']))
    surface.out('Surface', surface.join(*streams['Surface']))

    material = Graph(prefix + 'Material',
        [(name, 'Geometry') for name in ('Body', 'Essential', 'Surface')]
        + [(key, 'Material', value) for key, value in palette.items()],
        [(name, 'Geometry') for name in ('Body', 'Essential', 'Surface')],
        description='Assign explicit FACE material roles after geometry construction.')
    role, _ = material.named('b3_material_role', 'INT')
    for branch in ('Body', 'Essential', 'Surface'):
        geometry = material.input.outputs[branch]
        for index, key in enumerate(palette):
            if branch == 'Body' and key != 'ivory':
                continue
            node = material.node('GeometryNodeSetMaterial', branch + ' ' + key)
            material.put(node.inputs['Geometry'], geometry)
            if branch != 'Body':
                material.put(node.inputs['Selection'], material.compare('EQUAL', role, index))
            material.put(node.inputs['Material'], material.input.outputs[key])
            geometry = node.outputs['Geometry']
        material.out(branch, geometry)

    assembly = Graph(prefix + 'Assembly',
        [(name, 'Geometry') for name in ('Body', 'Essential', 'Surface', 'Hosts', 'State')],
        [(name, 'Geometry') for name in OUTPUTS],
        description='Join completed streams; no state selection or boundary repair.')
    b, e, s, h, t = (assembly.input.outputs[n] for n in ('Body', 'Essential', 'Surface', 'Hosts', 'State'))
    for name, value in zip(OUTPUTS, (assembly.join(b, e, s), b, assembly.join(e, s), b, e, s, h, t)):
        assembly.out(name, value)
    master = Graph('PCG_B3_BR_Tower_Study', [('Base Mode', 'Int', 0)],
        [(name, 'Geometry') for name in OUTPUTS],
        description='British classic office ground-floor research; fixed dimensions, three finite native states.')
    r = master.group(resolve.tree, '01 Resolve', **{'Base Mode': master.input.outputs['Base Mode']})
    l = master.group(layout.tree, '02 Layout', **{'Enclosure Y': r.outputs['Enclosure Y'], 'Anchor Y': r.outputs['Anchor Y']})
    b = master.group(boundary.tree, '03 Boundary', **{'Body Domain': l.outputs['Body Domain']})
    h = master.group(hosts.tree, '05 Hosts', **{'Opening Domain': l.outputs['Opening Domain']})
    e = master.group(essential.tree, '04 Essential', **{'Support Domain': l.outputs['Support Domain'], 'Hosts': h.outputs['Hosts'], 'Glass Family': r.outputs['Glass Family']})
    s = master.group(surface.tree, '06 Surface', **{'Support Domain': l.outputs['Support Domain'], 'Hosts': h.outputs['Hosts'], 'Glass Family': r.outputs['Glass Family']})
    m = master.group(material.tree, '07 Material', Body=b.outputs['Body'], Essential=e.outputs['Essential'], Surface=s.outputs['Surface'])
    a = master.group(assembly.tree, '08 Assembly', Body=m.outputs['Body'], Essential=m.outputs['Essential'], Surface=m.outputs['Surface'], Hosts=h.outputs['Hosts'], State=r.outputs['State'])
    for name in OUTPUTS:
        master.out(name, a.outputs[name])
    for index, node in enumerate((r, l, b, e, h, s, m, a)):
        node.location = (index * 280, 0)
    master.input.location = (-300, 0)
    master.output.location = (2400, 0)
    for stage in (resolve, layout, boundary, essential, hosts, surface, material, assembly):
        stage.tree['b3_stage'] = stage.tree.name.removeprefix(prefix)
    master.tree['b3_scope'] = 'Fixed research dimensions only; no production seed/size certification'
    master.tree.is_modifier = True
    return master.tree
