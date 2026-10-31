"""Semantic Geometry Nodes modules for the existing growing tree evaluator.

Runtime boundaries carry geometry with captured named attributes. Only Extra U
is a cross-boundary field; dimensional controls, menus and seeds are constants.
The stage builders reuse the accepted math and preserve its operation order.
"""
from __future__ import annotations

import json

from pcg_plants.build import Graph
from pcg_plants.build_reverse import VIEWS
from pcg_plants.restore_reference import LEAF_COLORS
from pcg_plants.trunk_forms import bind_form_menu
from pcg_plants.trunk_prototypes import bind_menu as bind_prototype_menu
from pcg_plants.growth_native_wood import reference_curves, deform_geometry, build_wood_surface
from pcg_plants.growth_native_foliage import family_instances, distribute_foliage, surface_foliage


STRUCTURE_VIEWS = ('All', 'Trunk', 'Boughs', 'Twigs', 'Foliage', 'Crown Groups')
OUTPUTS = ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts', 'Trunk',
           'Boughs', 'Twigs', 'Crown Hosts', 'Family Instances')
CONTROLS = (
    ('Growth', 1., 0., 1.), ('Height Scale', 1., .3, 2.), ('Width Scale', 1., .3, 2.),
    ('Trunk Scale', 1., .25, 2.), ('Source Profile', 1., 0., 1.),
    ('Trunk Seed', 7, 0, 1000000), ('Trunk Variation', 0., 0., 1.),
    ('Branch Seed', 7, 0, 1000000), ('Branch Variation', 0., 0., 1.),
    ('Branch Density', 1., 0., 1.), ('Foliage Seed', 7, 0, 1000000),
    ('Foliage Variation', 0., 0., 1.), ('Foliage Density', 1., 0., 1.),
    ('Foliage Scale', 1., .25, 2.), ('Source Shape', 1., 0., 1.),
    ('Smooth Normal', False, None, None), ('Normal Scale', 2., .5, 4.),
    ('Show Trunk', True, None, None), ('Show Boughs', True, None, None),
    ('Show Twigs', True, None, None), ('Show Foliage', True, None, None))
CONTROL_MAP = {row[0]: row for row in CONTROLS}
DEFORM_CONTROLS = ('Growth', 'Height Scale', 'Width Scale', 'Trunk Seed', 'Trunk Variation',
                   'Branch Seed', 'Branch Variation', 'Branch Density', 'Resolved Trunk Form', 'Resolved Trunk Prototype')
DISTRIBUTION_CONTROLS = DEFORM_CONTROLS + ('Foliage Seed', 'Foliage Variation', 'Foliage Density',
                                         'Foliage Scale', 'Leaf Color')
SURFACE_CONTROLS = ('Growth', 'Width Scale', 'Height Scale', 'Source Shape', 'Smooth Normal', 'Normal Scale')

CONTRACTS = {
    'Controls': {'inputs': 'Four menus and Trunk Seed constants',
                 'outputs': 'Debug Mode, Structure Mode, Resolved Trunk Form / Prototype INT and Crown Debug BOOL constants',
                 'domain': 'constant', 'owns': 'One definition of each external menu; recipe-compatible measured prototype or explicit legacy form resolution.'},
    'Sources': {'inputs': 'Unmodified scaffold Geometry',
                'outputs': 'Reference Curves / Source Hosts / Family Templates Geometry',
                'domain': 'source POINT scaffold, POINT component hosts, family INSTANCES',
                'owns': 'Read-only sources; ascending source axes and existing reverse family ordering.'},
    'Deform': {'inputs': 'Geometry, Reference Curves Geometry, scalar Growth/Trunk/Branch controls, Extra U FLOAT field',
               'outputs': 'Geometry with captured center, proper frame, radius, growth and alive attributes',
               'domain': 'POINT on the explicit input Geometry',
               'reads': 'pg_axis/u/root_offset/axis_root/role/birth/end per path level; explicit source curves',
               'writes': 'pg_center/frame_*/growth/source_u/sample_u/radius_scale/alive/trunk_* and pgr_pivot; observable prototype identity, blend and whole-tree latent fields',
               'owns': 'Only shared hierarchy evaluator. Same node group is called by wood and crown distribution. Measured C1 prototype tables compile here; no runtime Python.'},
    'WoodSurface': {'inputs': 'Deformed Scaffold / Reference Curves Geometry, Source Profile/Trunk Scale/dimensions, Bark Material',
                    'outputs': 'Skeleton Curves / Stems / Trunk / Boughs / Twigs Geometry',
                    'domain': 'POINT scaffold -> CURVE -> new wood mesh',
                    'owns': 'Existing clip, radius/profile sampling, loft, measured section relocation and bark. No smoothing repair or subdivision.'},
    'CrownDistribution': {'inputs': 'Source Hosts / Reference Curves Geometry and constants',
                         'outputs': 'Distributed Hosts Geometry with all random choices stored',
                         'domain': 'POINT, before family instancing',
                         'owns': 'Birth/density, size/roll/color and juvenile envelope; calls shared Deform with its explicit Extra U field.'},
    'FoliageSurface': {'inputs': 'Distributed Hosts / Family Templates Geometry and surface controls/material',
                       'outputs': 'Foliage / Family Instances Geometry',
                       'domain': 'POINT hosts -> INSTANCE -> realized leaf vertices',
                       'owns': 'Bounded family assembly, source affine/residual reconstruction, existing normal and material. No new random choices.'},
    'Assembly': {'inputs': 'Semantic geometry streams, Structure Mode and Show constants',
                 'outputs': list(OUTPUTS), 'domain': 'geometry only; no new random identities',
                 'owns': 'Exact existing visible-layer selection, join order and representative crown hosts.'},
}


def _kind(default):
    return 'NodeSocketBool' if isinstance(default, bool) else 'NodeSocketInt' if isinstance(default, int) else 'NodeSocketFloat'


def add_control(g, name):
    if name in CONTROL_MAP:
        _, default, low, high = CONTROL_MAP[name]
        desc = 'Relative development, not calibrated years; 1 is the accepted reference maturity.' if name == 'Growth' else ''
        return g.input(name, _kind(default), default, low, high, description=desc)
    if name == 'Leaf Color':
        return g.input(name, 'NodeSocketColor')
    return g.input(name, 'NodeSocketInt', 0)


def _finish(g, stage):
    g.tree['pg_module_stage'] = stage
    g.tree['pg_module_contract_version'] = 1
    g.tree['pg_module_contract'] = json.dumps(CONTRACTS[stage], ensure_ascii=False, sort_keys=True)
    g.tree.description = CONTRACTS[stage]['owns']
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.socket_type != 'NodeSocketGeometry':
            socket.force_non_field = socket.name != 'Extra U'
    for node in g.tree.nodes:
        node.width = 200. if node.type == 'GROUP' else 180.
        if node.bl_idname in {'ShaderNodeMath', 'ShaderNodeVectorMath', 'ShaderNodeCombineXYZ', 'ShaderNodeSeparateXYZ'}:
            node.hide = True
    inputs = next((node for node in g.tree.nodes if node.type == 'GROUP_INPUT'), None)
    outputs = next((node for node in g.tree.nodes if node.type == 'GROUP_OUTPUT'), None)
    if inputs:
        inputs.location = (-300., 180.)
    if outputs:
        outputs.location = (max((node.location.x for node in g.tree.nodes if node != outputs), default=0.) + 300., 180.)
    return g.tree


def _module(key, stage):
    return Graph('PGM_' + key + '_' + stage)


def _link_controls(g, node, inp, names):
    for name in names:
        g.put(node.inputs[name], inp.outputs[name])


def _controls(key, recipe):
    g = _module(key, 'Controls')
    for name in ('Debug View', 'Structure View', 'Trunk Form', 'Trunk Prototype'):
        g.input(name, 'NodeSocketMenu')
    add_control(g, 'Trunk Seed')
    for name in ('Debug Mode', 'Structure Mode', 'Resolved Trunk Form', 'Resolved Trunk Prototype'):
        g.output(name, 'NodeSocketInt')
    g.output('Crown Debug', 'NodeSocketBool')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    for name, labels, output in (('Debug View', VIEWS, 'Debug Mode'), ('Structure View', STRUCTURE_VIEWS, 'Structure Mode')):
        menu = g.node('GeometryNodeMenuSwitch', name + ': single menu definition', data_type='INT')
        menu.enum_definition.enum_items.clear()
        for index, label in enumerate(labels):
            menu.enum_definition.enum_items.new(label)
        for index, label in enumerate(labels):
            menu.inputs[label].default_value = index
        g.put(menu.inputs['Menu'], inp.outputs[name])
        g.put(out.inputs[output], menu.outputs[0])
        if output == 'Structure Mode':
            g.put(out.inputs['Crown Debug'], g.math('COMPARE', menu.outputs[0], 5.))
    g.put(out.inputs['Resolved Trunk Form'], bind_form_menu(g, inp, recipe))
    g.put(out.inputs['Resolved Trunk Prototype'], bind_prototype_menu(g, inp, recipe))
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.socket_type == 'NodeSocketMenu':
            socket.default_value = {'Debug View': 'Shaded', 'Structure View': 'All', 'Trunk Form': 'Auto', 'Trunk Prototype': 'Auto'}[socket.name]
    return _finish(g, 'Controls')


def _sources(key, hosts, prototypes):
    g = _module(key, 'Sources')
    g.input('Geometry', 'NodeSocketGeometry')
    for name in ('Reference Curves', 'Source Hosts', 'Family Templates'):
        g.output(name)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    g.put(out.inputs['Reference Curves'], reference_curves(g, inp.outputs['Geometry']))
    info = g.node('GeometryNodeObjectInfo', 'Measured component hosts and semantic ownership', transform_space='ORIGINAL')
    info.inputs['Object'].default_value = hosts
    g.put(out.inputs['Source Hosts'], info.outputs['Geometry'])
    g.put(out.inputs['Family Templates'], family_instances(g, prototypes))
    return _finish(g, 'Sources')


def _deform(key, recipe):
    g = _module(key, 'Deform')
    g.input('Geometry', 'NodeSocketGeometry')
    g.input('Reference Curves', 'NodeSocketGeometry')
    for name in DEFORM_CONTROLS:
        add_control(g, name)
    g.input('Extra U', 'NodeSocketFloat', 0., description='POINT field on this input Geometry; coherent crown attachment offset only.')
    g.output('Geometry')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    geometry = deform_geometry(g, inp.outputs['Geometry'], inp, recipe, inp.outputs['Reference Curves'], inp.outputs['Extra U'])
    g.put(out.inputs['Geometry'], geometry)
    return _finish(g, 'Deform')


def _wood(key, recipe):
    g = _module(key, 'WoodSurface')
    g.input('Deformed Scaffold', 'NodeSocketGeometry')
    g.input('Reference Curves', 'NodeSocketGeometry')
    for name in ('Trunk Scale', 'Source Profile', 'Width Scale', 'Height Scale'):
        add_control(g, name)
    g.input('Bark Material', 'NodeSocketMaterial')
    for name in ('Skeleton Curves', 'Stems', 'Trunk', 'Boughs', 'Twigs'):
        g.output(name)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    result = build_wood_surface(g, inp.outputs['Deformed Scaffold'], inp, recipe,
                                inp.outputs['Reference Curves'], inp.outputs['Bark Material'])
    for name, geometry in result.items():
        g.put(out.inputs[name], geometry)
    return _finish(g, 'WoodSurface')


def _distribution(key, recipe, deformer):
    g = _module(key, 'CrownDistribution')
    for name in ('Source Hosts', 'Reference Curves'):
        g.input(name, 'NodeSocketGeometry')
    for name in DISTRIBUTION_CONTROLS:
        add_control(g, name)
    g.input('Debug Mode', 'NodeSocketInt', 0)
    g.input('Crown Debug', 'NodeSocketBool', False)
    g.output('Hosts')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    def shared_deform(geometry, extra):
        node = g.group(deformer, 'Shared growth / trunk / branch evaluator for crown hosts')
        g.put(node.inputs['Geometry'], geometry)
        g.put(node.inputs['Reference Curves'], inp.outputs['Reference Curves'])
        _link_controls(g, node, inp, DEFORM_CONTROLS)
        g.put(node.inputs['Extra U'], extra)
        return node.outputs['Geometry']
    geometry = distribute_foliage(g, inp, inp.outputs['Source Hosts'], recipe,
                                  inp.outputs['Reference Curves'], inp.outputs['Debug Mode'],
                                  inp.outputs['Crown Debug'], deformer=shared_deform)
    g.put(out.inputs['Hosts'], geometry)
    return _finish(g, 'CrownDistribution')


def _foliage(key, hosts, smooth_normal):
    g = _module(key, 'FoliageSurface')
    for name in ('Hosts', 'Family Templates'):
        g.input(name, 'NodeSocketGeometry')
    for name in SURFACE_CONTROLS:
        add_control(g, name)
    g.input('Leaf Material', 'NodeSocketMaterial')
    g.output('Foliage')
    g.output('Family Instances')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    result = surface_foliage(g, inp, inp.outputs['Hosts'], inp.outputs['Family Templates'],
                             int(hosts['max_family_vertices']), smooth_normal, inp.outputs['Leaf Material'])
    for name in ('Foliage', 'Family Instances'):
        g.put(out.inputs[name], result[name])
    return _finish(g, 'FoliageSurface')


def _assembly(key):
    g = _module(key, 'Assembly')
    for name in ('Skeleton Curves', 'Stems', 'Trunk', 'Boughs', 'Twigs', 'Foliage', 'Hosts', 'Family Instances'):
        g.input(name, 'NodeSocketGeometry')
    g.input('Structure Mode', 'NodeSocketInt', 0)
    for name in ('Show Trunk', 'Show Boughs', 'Show Twigs', 'Show Foliage'):
        add_control(g, name)
    for name in OUTPUTS:
        g.output(name)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    for name in ('Skeleton Curves', 'Stems', 'Trunk', 'Boughs', 'Twigs', 'Foliage', 'Hosts', 'Family Instances'):
        g.put(out.inputs[name], inp.outputs[name])
    representatives = g.node('GeometryNodeDeleteGeometry', 'One persistent representative per crown', domain='POINT', mode='ALL')
    g.put(representatives.inputs['Geometry'], inp.outputs['Hosts'])
    g.put(representatives.inputs['Selection'], g.math('LESS_THAN', g.attr('pg_representative', 'INT'), .5))
    g.put(out.inputs['Crown Hosts'], representatives.outputs['Geometry'])
    visible = {name: g.switch(inp.outputs['Show ' + name], None, inp.outputs[name])
               for name in ('Trunk', 'Boughs', 'Twigs', 'Foliage')}
    joined = g.node('GeometryNodeJoinGeometry', 'Visible semantic layers in original join order')
    for name in ('Trunk', 'Boughs', 'Twigs', 'Foliage'):
        g.put(joined.inputs['Geometry'], visible[name])
    select = g.node('GeometryNodeIndexSwitch', 'Existing semantic-layer display selection', data_type='GEOMETRY')
    while len(select.index_switch_items) < len(STRUCTURE_VIEWS):
        select.index_switch_items.new()
    g.put(select.inputs['Index'], inp.outputs['Structure Mode'])
    for index, geometry in enumerate([joined.outputs['Geometry'], visible['Trunk'], visible['Boughs'],
                                       visible['Twigs'], visible['Foliage'], visible['Foliage']]):
        g.put(select.inputs[index + 1], geometry)
    g.put(out.inputs['Geometry'], select.outputs[0])
    return _finish(g, 'Assembly')


def _outer_interface(g, key):
    g.input('Geometry', 'NodeSocketGeometry')
    for name, default, low, high in CONTROLS:
        add_control(g, name)
    for name in ('Debug View', 'Structure View'):
        g.input(name, 'NodeSocketMenu')
    g.input('Trunk Form', 'NodeSocketMenu', description='Auto uses measured Trunk Prototype. Reference restores source. Other named forms retain legacy procedural shapes. Variation 0 retains reference.')
    g.input('Trunk Prototype', 'NodeSocketMenu', description='Measured source prototype, active only with Trunk Form Auto; fix it to inspect bounded within-prototype seed variation.')
    g.input('Leaf Color', 'NodeSocketColor', LEAF_COLORS[key])
    for name in OUTPUTS:
        g.output(name)


def build_modular_tree(key, recipe, hosts, prototypes, smooth, leaf, bark, interface_template=None):
    """Build semantic modules; optional template keeps exact external socket IDs."""
    if interface_template is None:
        g = Graph('PGR_Tree_' + key)
        _outer_interface(g, key)
    else:
        g = Graph.__new__(Graph)
        g.tree, g.index = interface_template.copy(), 0
        g.tree.name = 'PGM_Tree_' + key
        g.tree.nodes.clear()
        if not any(s.name == 'Trunk Prototype' and s.in_out == 'INPUT' for s in g.tree.interface.items_tree):
            g.input('Trunk Prototype', 'NodeSocketMenu', description='Measured source prototype. Active only in Trunk Form Auto; fix this menu before comparing seeds.')
        for socket in g.tree.interface.items_tree:
            if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.name == 'Trunk Form':
                socket.description = 'Auto uses measured Trunk Prototype. Reference restores source. Other named forms retain legacy procedural shapes.'
    g.tree.is_modifier = True
    g.tree.description = 'Measured tree: sources -> shared hierarchy -> wood/crown surfaces -> semantic assembly.'
    modules = {'Controls': _controls(key, recipe), 'Sources': _sources(key, hosts, prototypes),
               'Deform': _deform(key, recipe), 'WoodSurface': _wood(key, recipe)}
    modules['CrownDistribution'] = _distribution(key, recipe, modules['Deform'])
    modules['FoliageSurface'] = _foliage(key, hosts, smooth)
    modules['Assembly'] = _assembly(key)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    nodes = {stage: g.group(tree, '%02d  %s' % (index + 1, stage))
             for index, (stage, tree) in enumerate(modules.items())}
    controls, sources, deform, wood, distribution, foliage, assembly = [nodes[name] for name in modules]
    for name in ('Debug View', 'Structure View', 'Trunk Form', 'Trunk Prototype', 'Trunk Seed'):
        g.put(controls.inputs[name], inp.outputs[name])
    g.put(sources.inputs['Geometry'], inp.outputs['Geometry'])
    g.put(deform.inputs['Geometry'], inp.outputs['Geometry'])
    g.put(deform.inputs['Reference Curves'], sources.outputs['Reference Curves'])
    for name in DEFORM_CONTROLS:
        g.put(deform.inputs[name], controls.outputs[name] if name.startswith('Resolved Trunk ') else inp.outputs[name])
    g.put(wood.inputs['Deformed Scaffold'], deform.outputs['Geometry'])
    g.put(wood.inputs['Reference Curves'], sources.outputs['Reference Curves'])
    _link_controls(g, wood, inp, ('Trunk Scale', 'Source Profile', 'Width Scale', 'Height Scale'))
    g.put(wood.inputs['Bark Material'], bark)
    g.put(distribution.inputs['Source Hosts'], sources.outputs['Source Hosts'])
    g.put(distribution.inputs['Reference Curves'], sources.outputs['Reference Curves'])
    for name in DISTRIBUTION_CONTROLS:
        g.put(distribution.inputs[name], controls.outputs[name] if name.startswith('Resolved Trunk ') else inp.outputs[name])
    g.put(distribution.inputs['Debug Mode'], controls.outputs['Debug Mode'])
    g.put(distribution.inputs['Crown Debug'], controls.outputs['Crown Debug'])
    g.put(foliage.inputs['Hosts'], distribution.outputs['Hosts'])
    g.put(foliage.inputs['Family Templates'], sources.outputs['Family Templates'])
    _link_controls(g, foliage, inp, SURFACE_CONTROLS)
    g.put(foliage.inputs['Leaf Material'], leaf)
    for name in ('Skeleton Curves', 'Stems', 'Trunk', 'Boughs', 'Twigs'):
        g.put(assembly.inputs[name], wood.outputs[name])
    for name in ('Foliage', 'Family Instances'):
        g.put(assembly.inputs[name], foliage.outputs[name])
    g.put(assembly.inputs['Hosts'], distribution.outputs['Hosts'])
    g.put(assembly.inputs['Structure Mode'], controls.outputs['Structure Mode'])
    _link_controls(g, assembly, inp, ('Show Trunk', 'Show Boughs', 'Show Twigs', 'Show Foliage'))
    for name in OUTPUTS:
        g.put(out.inputs[name], assembly.outputs[name])
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT':
            if socket.socket_type != 'NodeSocketGeometry':
                socket.force_non_field = True
            if socket.socket_type == 'NodeSocketMenu':
                socket.default_value = {'Debug View': 'Shaded', 'Structure View': 'All', 'Trunk Form': 'Auto', 'Trunk Prototype': 'Auto'}[socket.name]
    positions = {'Controls': (-1100., 700.), 'Sources': (-1100., 160.), 'Deform': (-650., 560.),
                 'WoodSurface': (-180., 560.), 'CrownDistribution': (-650., -280.),
                 'FoliageSurface': (-180., -280.), 'Assembly': (350., 360.)}
    colors = {'Controls': (.23, .31, .46), 'Sources': (.22, .39, .32), 'Deform': (.40, .29, .18),
              'WoodSurface': (.36, .25, .16), 'CrownDistribution': (.21, .38, .21),
              'FoliageSurface': (.24, .40, .23), 'Assembly': (.30, .25, .41)}
    for stage, node in nodes.items():
        node.name = stage
        node.location, node.width = positions[stage], 320.
        node.use_custom_color, node.color = True, colors[stage]
    inp.location, out.location = (-1550., 740.), (900., 360.)
    inp.width, out.width = 300., 260.
    g.tree['pg_module_stage'] = 'Tree'
    g.tree['pg_module_contract_version'] = 1
    g.tree['pg_modules'] = json.dumps({stage: tree.name for stage, tree in modules.items()}, sort_keys=True)
    return g.tree
