"""Source-bound cuts for the British semi-detached extraction pilot.

This is a compiler plan, not a new geometry generator. Arithmetic equivalence
is structural (same node RNA, input values and expression order), never an
algebraic rewrite. Only clean, deterministic MeshLine domains may be shared.
Implicit fields and the three accepted surface random channels stay in their
original consumer context. The source capture and host plan are immutable
build inputs; the build receipt records their bytes.
"""
from collections import defaultdict
import hashlib
import json

SOURCE_GROUP = 'PCG2V2_BR_SEMI_DETACHED'
SOURCE_SHA = '5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d'
CAPTURE_SHA = '38863d91979adc83456844a30685911c07154b1e3c4210f8b65f26f9ce7e9777'
ROOT_GROUP = 'PCG_Recipe_BR_Semi_v1'
PUBLIC_OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
                  'Surface', 'Hosts', 'Resolved State')
MATERIAL_KEYS = ('wall', 'roof', 'trim', 'wood', 'metal', 'glass', 'door', 'base', 'secondarywall')
MATERIAL_NAMES = ('Wall Material', 'Roof Material', 'Trim Material', 'Wood Material',
                  'Metal Material', 'Glass Material', 'Door Material', 'Base Material',
                  'Secondary Wall Material')
# Source output index 0 throughout. Preserve Float math outputs exactly,
# including the original Float->Int conversions at their actual consumers.
SPEC = {
    3: 'Width', 9: 'Floor Height', 17: 'Depth', 19: 'Floors', 20: 'Main Height',
    21: 'Bay Width', 22: 'Bay Center', 23: 'Bay Projection', 24: 'Half Width',
    25: 'Half Depth', 26: 'Min X', 27: 'Front Y', 28: 'Main Front Y',
    29: 'Main Depth', 30: 'Roof Center Y', 33: 'Left Bay Min X',
    35: 'Left Bay Max X', 36: 'Right Bay Min X', 37: 'Right Bay Max X',
    38: 'Entry Gap', 39: 'Entry Pitch', 42: 'Structure State',
    44: 'Actual Bay Projection', 46: 'Roof Height', 47: 'Bay Roof Rise',
    52: 'Side Bays', 57: 'Rear Bays', 58: 'Rear Pitch',
}
SINKS = {'Boundary': 7214, 'Essential': 7218, 'Surface': 7222, 'Hosts': 7253}


class Plan:
    def __init__(self, capture):
        graph = capture['graph']
        if graph['name'] != SOURCE_GROUP or graph['node_count'] != 7255 or graph['link_count'] != 10562:
            raise ValueError('Not the accepted source leaf')
        self.graph, self.nodes, self.links = graph, graph['nodes'], graph['links']
        self.incoming = defaultdict(list)
        for edge in self.links:
            self.incoming[edge['to']['node']].append(edge)
        self._keys = {}
        geometry = self.closure(SINKS.values())
        self.lines = sorted(i for i in geometry if self.nodes[i]['bl_idname'] == 'GeometryNodeMeshLine'
                            and not any(self.nodes[j]['bl_idname'] == 'FunctionNodeRandomValue'
                                        for j in self.closure([i])))
        groups = defaultdict(list)
        for index in self.lines:
            groups[self.expression_key(index)].append(index)
        self.aliases = {index: indices[0] for indices in groups.values() for index in indices}
        self.canonical_lines = sorted(set(self.aliases.values()))
        self.domain_ids = {index: slot for slot, index in enumerate(self.canonical_lines)}
        if len(self.lines) != 366 or len(self.canonical_lines) != 30:
            raise ValueError('Installation-domain coverage changed')
        self.selected = {'Resolve': self.closure([*SPEC, 7245]) - {0, 1},
                         'Layout': self.closure(self.canonical_lines, set(SPEC)) - {0, 1}}
        for stage, sink in SINKS.items():
            self.selected[stage] = self.closure([sink], set(SPEC) | set(self.lines)) - {0, 1}
        for stage in ('Layout', 'Boundary', 'Essential', 'Hosts'):
            if any(self.nodes[i]['bl_idname'] == 'FunctionNodeRandomValue' for i in self.selected[stage]):
                raise ValueError('Surface/structure RNG leaked into deterministic stage')
        for index in self.selected['Layout']:
            if self.nodes[index]['bl_idname'] not in ('ShaderNodeMath', 'ShaderNodeCombineXYZ', 'GeometryNodeMeshLine'):
                raise ValueError('Layout is a descriptor stage, never a whole-building wrapper')

    def closure(self, starts, stop=frozenset()):
        seen, pending = set(), list(starts)
        while pending:
            index = pending.pop()
            if index in seen or index in stop:
                continue
            seen.add(index)
            pending.extend(edge['from']['node'] for edge in self.incoming[index])
        return seen

    def expression_key(self, index, socket=0):
        cache_key = index, socket
        if cache_key in self._keys:
            return self._keys[cache_key]
        node = self.nodes[index]
        if index == 0:
            value = ['public-input', socket]
        else:
            if node['bl_idname'] not in ('ShaderNodeMath', 'ShaderNodeCombineXYZ', 'GeometryNodeMeshLine'):
                raise ValueError('Only deterministic constant/domain expressions can be shared')
            inputs = {}
            for edge in self.incoming[index]:
                target = edge['to']['socket']
                if target in inputs:
                    raise ValueError('A domain expression cannot use multi-input aggregation')
                inputs[target] = edge['from']
            properties = {key: value for key, value in node['properties'].items()
                          if key not in ('location_absolute', 'warning_propagation')}
            values = []
            for item in node['inputs']:
                if item['enabled'] and not item['is_unavailable']:
                    source = inputs.get(item['index'])
                    values.append([item['index'], self.expression_key(source['node'], source['socket'])
                                   if source else item.get('default')])
            value = [node['bl_idname'], socket, properties, values]
        key = hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        self._keys[cache_key] = key
        return key

    def summary(self):
        return {'source_group': SOURCE_GROUP, 'recipe_id': 2, 'source_id': 3,
                'selected_counts': {name: len(indices) for name, indices in self.selected.items()},
                'domain_count': len(self.canonical_lines), 'source_line_count': len(self.lines),
                'domains': [{'id': self.domain_ids[index], 'canonical_source': index,
                             'expression_sha256': self.expression_key(index),
                             'source_aliases': [i for i in self.lines if self.aliases[i] == index],
                             'labels': sorted({self.nodes[i]['label'] for i in self.lines if self.aliases[i] == index})}
                            for index in self.canonical_lines]}
