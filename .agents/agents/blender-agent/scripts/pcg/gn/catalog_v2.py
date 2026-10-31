"""Registry-driven direct native-recipe routing with the existing public UI."""
import json

from pcg.core.rna import interface_sockets
from pcg.gn.graph import Graph
from pcg.registry.runtime_v2 import DAILY, OUTPUTS

MASTER = 'PCG_Building_Modular_v2'


def build_catalog(registry, research, trees):
    rows = sorted(registry['recipes'], key=lambda row: row['id'])
    if set(trees) != {r['id'] for r in rows}:
        raise ValueError('Every registered native recipe must be supplied')
    old = research['public_contract']['interface']
    inputs = [(s['name'], s['type'].removeprefix('NodeSocket'),
               None if s['type'] == 'NodeSocketMenu' else s.get('default_value'))
              for s in old if s['direction'] == 'INPUT']
    graph = Graph(MASTER, inputs, [(name, 'Geometry') for name in OUTPUTS],
                  description='Type and style select a complete registered native recipe; no batch engine sits in the evaluation path.')
    sockets = interface_sockets(graph.tree)
    for row in old:
        if row['direction'] != 'INPUT':
            continue
        socket = sockets[row['name']]
        for key in ('description', 'min_value', 'max_value', 'force_non_field'):
            if key in row and hasattr(socket, key):
                setattr(socket, key, row[key])
    def menu(name, field, label):
        choices = {r[field]: r[label] for r in research['recipes']}
        node = graph.node('GeometryNodeMenuSwitch', name + ': registered categories', data_type='INT')
        node.enum_definition.enum_items.clear()
        for index in sorted(choices):
            node.enum_definition.enum_items.new(choices[index])
        graph.put(node.inputs['Menu'], graph.input.outputs[name])
        for index in sorted(choices):
            graph.put(node.inputs[choices[index]], index)
        sockets[name].default_value = next(s['default_value'] for s in old if s['name'] == name and s['direction'] == 'INPUT')
        return node.outputs[0]
    category, style = menu('Building Type', 'type', 'type_label'), menu('Style', 'style', 'style_label')
    resolved = {}
    family_selected = {}
    frames = {}
    for type_id, style_id in sorted({(r['type'], r['style']) for r in rows}):
        count = sum((r['type'], r['style']) == (type_id, style_id) for r in rows)
        resolved[type_id, style_id] = graph.math('MINIMUM', graph.math('MAXIMUM', graph.input.outputs['Typology'], 0), count - 1)
        family_selected[type_id, style_id] = graph.boolean('AND', graph.compare('EQUAL', category, type_id), graph.compare('EQUAL', style, style_id))
        sample = next(r for r in research['recipes'] if (r['type'], r['style']) == (type_id, style_id))
        frame = graph.node('NodeFrame', sample['type_label'] + ' / ' + sample['style_label'])
        frames[type_id, style_id] = frame
    outputs = {name: None for name in OUTPUTS}
    calls = []
    for row in rows:
        tree = trees[row['id']]
        node = graph.group(tree, str(row['id']) + ' / ' + row['key'])
        node.parent = frames[row['type'], row['style']]
        calls.append(node)
        for public, native in row['input_map'].items():
            graph.put(node.inputs[native], graph.input.outputs[public])
        for name, value in row.get('private_values', {}).items():
            if name in node.inputs:
                graph.put(node.inputs[name], value)
        local = resolved[row['type'], row['style']]
        selected = graph.boolean('AND', family_selected[row['type'], row['style']], graph.compare('EQUAL', local, row['typology']))
        state = node.outputs['Resolved State']
        for name, value in (('type', row['type']), ('style', row['style']),
            ('requested_typology', graph.input.outputs['Typology']), ('typology', local),
            ('recipe_id', row['id']), ('valid', 1),
            ('fallback', graph.compare('NOT_EQUAL', graph.input.outputs['Typology'], local))):
            state = graph.store(state, 'pcg_catalog_' + name, 'INT', value)
        for output in OUTPUTS:
            geometry = state if output == 'Resolved State' else node.outputs[output]
            outputs[output] = graph.switch('GEOMETRY', selected, outputs[output], geometry,
                                          label=output + ' / recipe ' + str(row['id']))
    for name, value in outputs.items():
        graph.out(name, value)
    panels = {name: graph.tree.interface.new_panel(name=name) for name in ('Classification', 'Dimensions', 'Random Seeds')}
    for socket in sockets.values():
        panel = 'Classification' if socket.name in ('Building Type', 'Style', 'Typology') else 'Random Seeds' if socket.name.endswith('Seed') else 'Dimensions'
        graph.tree.interface.move_to_parent(socket, panels[panel], 100)
    for (type_id, style_id), frame in frames.items():
        frame.location = (type_id * 1050, -style_id * 1400)
        for index, node in enumerate(n for n in calls if n.parent == frame):
            node.location = (index * 320, 0); node.width = 290
    graph.input.location = (-800, 500)
    graph.output.location = (4400, 500)
    graph.tree.is_modifier = True
    graph.tree['pcg_catalog_registry_json'] = json.dumps(rows, ensure_ascii=False, sort_keys=True)
    graph.tree['pcg_catalog_policy'] = 'Direct registered complete-recipe calls; preserve stable type/style/typology, original two seeds, source clamps and output ownership.'
    graph.tree['pcg_core_registry_version'] = 2
    return graph.tree
