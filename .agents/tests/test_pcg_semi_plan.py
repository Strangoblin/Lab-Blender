"""Source-bound, pure offline controls for the semi pilot extraction plan.

Reads the accepted JSON graph and proves deterministic expression sharing,
stage ownership and address-plan identity. No Blender connection, native graph
construction, expected mesh generation or production builder import occurs.
This certifies compiler-plan cuts; saved-file geometry is checked separately.
"""
import argparse
from collections import defaultdict
import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / '.agents/agents/blender-agent/scripts'
sys.path.insert(0, str(SCRIPTS))
from pcg.recipes.semi_plan import CAPTURE_SHA, SOURCE_SHA, Plan, SPEC, SINKS


CAPTURE_PATH = ROOT / 'Data/261006-PCG/reports/refactor-step3/source-graph.json'
ADDRESS_PATH = ROOT / 'Data/261006-PCG/reports/refactor-step3/semi-host-address-plan.json'
PLAN_PATH = SCRIPTS / 'pcg/recipes/semi_plan.py'
SHAREABLE = {'ShaderNodeMath', 'ShaderNodeCombineXYZ', 'GeometryNodeMeshLine'}
IGNORED_PROPERTIES = {'location_absolute', 'warning_propagation'}


def record(path):
    data = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}


def load_bound_capture():
    if record(CAPTURE_PATH)['sha256'] != CAPTURE_SHA:
        raise ValueError('Accepted source graph bytes changed')
    capture = json.loads(CAPTURE_PATH.read_text(encoding='utf-8'))
    source = ROOT / capture['source']['path']
    if record(source) != capture['source'] or record(source)['sha256'] != SOURCE_SHA:
        raise ValueError('Protected accepted source bytes changed')
    return capture


def incoming_edges(graph):
    edges = defaultdict(list)
    for edge in graph['links']:
        edges[edge['to']['node']].append(edge)
    return edges


def ancestors(starts, incoming, stops=frozenset()):
    pending, seen = list(starts), set()
    while pending:
        index = pending.pop()
        if index in seen or index in stops:
            continue
        seen.add(index)
        pending.extend(edge['from']['node'] for edge in incoming[index])
    return seen


def freeze(value):
    if isinstance(value, dict):
        return tuple((key, freeze(item)) for key, item in sorted(value.items()))
    if isinstance(value, list):
        return tuple(freeze(item) for item in value)
    return value


def independent_expressions(graph):
    """Compare exact immutable descriptors, independently of Plan's hashes."""
    nodes, incoming, cache = graph['nodes'], incoming_edges(graph), {}

    def expression(index, output=0):
        address = index, output
        if address in cache:
            return cache[address]
        if index == 0:
            value = ('public-input', output)
        else:
            node = nodes[index]
            if node['bl_idname'] not in SHAREABLE:
                raise ValueError('Implicit fields/RNG/non-domain geometry may not be shared')
            links = {}
            for edge in incoming[index]:
                target = edge['to']['socket']
                if target in links:
                    raise ValueError('Multiple edges cannot define a scalar/domain expression')
                links[target] = edge['from']
            properties = tuple((key, freeze(item)) for key, item in sorted(node['properties'].items())
                               if key not in IGNORED_PROPERTIES)
            inputs = []
            for socket in node['inputs']:
                if not socket['enabled'] or socket['is_unavailable']:
                    continue
                source = links.get(socket['index'])
                inputs.append((socket['index'], ('connected', expression(source['node'], source['socket']))
                               if source else ('constant', freeze(socket.get('default')))))
            value = node['bl_idname'], output, properties, tuple(inputs)
        cache[address] = value
        return value
    return expression


class PlanControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture = load_bound_capture()
        cls.plan = Plan(cls.capture)
        cls.addresses = json.loads(ADDRESS_PATH.read_text(encoding='utf-8'))

    def test_source_addresses_and_socket_edges(self):
        graph = self.capture['graph']
        self.assertEqual(len(graph['nodes']), graph['node_count'])
        self.assertEqual(len(graph['links']), graph['link_count'])
        for index, node in enumerate(graph['nodes']):
            self.assertEqual(node['index'], index)
            self.assertEqual(node['source_index'], index)
            self.assertTrue(node['name'].startswith(f'{index:05d} '))
        for edge in graph['links']:
            for direction, bank in (('from', 'outputs'), ('to', 'inputs')):
                address = edge[direction]
                socket = graph['nodes'][address['node']][bank][address['socket']]
                self.assertEqual(socket['index'], address['socket'])

    def test_366_aliases_30_complete_exact_expression_groups(self):
        expression = independent_expressions(self.capture['graph'])
        self.assertEqual(len(self.plan.lines), 366)
        self.assertEqual(len(self.plan.canonical_lines), 30)
        groups = defaultdict(list)
        for index in self.plan.lines:
            groups[expression(index)].append(index)
        self.assertEqual(len(groups), 30)
        self.assertEqual({index: min(indices) for indices in groups.values() for index in indices}, self.plan.aliases)
        for index, canonical in self.plan.aliases.items():
            self.assertEqual(expression(index), expression(canonical))
        self.assertEqual(set(self.plan.domain_ids.values()), set(range(30)))

    def test_independent_clean_line_coverage_excludes_rng_and_fields(self):
        graph, incoming = self.capture['graph'], incoming_edges(self.capture['graph'])
        geometry = ancestors(SINKS.values(), incoming)
        clean = []
        for index in geometry:
            if graph['nodes'][index]['bl_idname'] != 'GeometryNodeMeshLine':
                continue
            upstream = ancestors([index], incoming)
            if any(graph['nodes'][item]['bl_idname'] == 'FunctionNodeRandomValue' for item in upstream):
                continue
            self.assertTrue(all(item == 0 or graph['nodes'][item]['bl_idname'] in SHAREABLE for item in upstream))
            clean.append(index)
        self.assertEqual(sorted(clean), self.plan.lines)

    def test_layout_only_deterministic_descriptor_nodes(self):
        nodes = self.capture['graph']['nodes']
        self.assertTrue(all(nodes[index]['bl_idname'] in SHAREABLE for index in self.plan.selected['Layout']))
        self.assertEqual(self.plan.selected['Layout'],
                         ancestors(self.plan.canonical_lines, incoming_edges(self.capture['graph']), set(SPEC)) - {0, 1})
        self.assertEqual(sum(nodes[index]['bl_idname'] == 'GeometryNodeMeshLine'
                             for index in self.plan.selected['Layout']), 30)
        for stage in ('Layout', 'Boundary', 'Essential', 'Hosts'):
            self.assertFalse(any(nodes[index]['bl_idname'] == 'FunctionNodeRandomValue'
                                 for index in self.plan.selected[stage]))
        for edge in self.capture['graph']['links']:
            if edge['to']['node'] in self.plan.selected['Layout'] and edge['from']['node'] not in self.plan.selected['Layout']:
                self.assertIn(edge['from']['node'], SPEC)

    def test_structure_and_surface_rng_keep_separate_owners(self):
        nodes = self.capture['graph']['nodes']
        rng = {index for index, node in enumerate(nodes) if node['bl_idname'] == 'FunctionNodeRandomValue'}
        self.assertEqual(rng & self.plan.selected['Resolve'], {40})
        self.assertEqual(rng & self.plan.selected['Surface'], rng - {40})
        self.assertTrue(self.plan.selected['Resolve'].isdisjoint(self.plan.selected['Surface']))

    def test_source_and_host_address_plan_binding(self):
        self.assertEqual(self.addresses['source_graph'], record(CAPTURE_PATH))
        self.assertEqual(self.addresses['source_blend'], self.capture['source'])
        self.assertEqual((self.addresses['recipe_id'], self.addresses['source_id']), (2, 3))
        self.assertEqual(len(self.addresses['blocks']), 44)
        self.assertEqual(sorted(block['ordinal'] for block in self.addresses['blocks']), list(range(44)))
        self.assertEqual({state: sum(block['structure_state'] == state for block in self.addresses['blocks'])
                          for state in range(3)}, {0: 14, 1: 10, 2: 20})
        for block in self.addresses['blocks']:
            raw = block['outputs']['raw_hosts']
            self.assertEqual(self.capture['graph']['nodes'][raw['node']]['name'], raw['node_name'])
            self.assertIn(raw['node'], self.plan.selected['Hosts'])
        self.assertTrue(self.addresses['all_count_role_uniqueness_checks_passed'])
        self.assertFalse(self.addresses['saved_blend'])

    def test_reject_wrong_source_group_or_counts(self):
        for key, value in (('name', 'Other Building'), ('node_count', 7254), ('link_count', 10561)):
            capture = copy.deepcopy(self.capture)
            capture['graph'][key] = value
            with self.assertRaises(ValueError):
                Plan(capture)

    def test_reject_alias_changed_in_domain_mode(self):
        capture = copy.deepcopy(self.capture)
        alias = next(index for index in self.plan.lines if index != self.plan.aliases[index])
        capture['graph']['nodes'][alias]['properties']['mode'] = 'OFFSET_MUTATED'
        with self.assertRaises(ValueError):
            Plan(capture)

    def test_reject_implicit_index_field_on_domain_count(self):
        capture = copy.deepcopy(self.capture)
        index_node = next(node['index'] for node in capture['graph']['nodes'] if node['bl_idname'] == 'GeometryNodeInputIndex')
        target = self.plan.canonical_lines[0]
        edge = next(edge for edge in capture['graph']['links'] if edge['to']['node'] == target and edge['to']['socket'] == 0)
        edge['from'] = {'node': index_node, 'socket': 0}
        with self.assertRaises(ValueError):
            Plan(capture)

    def test_reject_random_dependency_on_previously_clean_domain(self):
        capture = copy.deepcopy(self.capture)
        target = self.plan.canonical_lines[0]
        edge = next(edge for edge in capture['graph']['links'] if edge['to']['node'] == target and edge['to']['socket'] == 0)
        edge['from'] = {'node': 59, 'socket': 1}
        with self.assertRaises(ValueError):
            Plan(capture)

    def test_offline_never_imports_blender_or_business_generator(self):
        self.assertNotIn('bpy', sys.modules)
        self.assertNotIn('pcg.recipes.semi_detached', sys.modules)
        self.assertNotIn('pcg.gn.extract', sys.modules)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {'schema': 'pcg-semi-plan-controls/v1', 'passed': result.wasSuccessful(),
              'controls': {'total': result.testsRun, 'failed': [str(test) for test, _ in result.errors + result.failures]},
              'validator_source': record(Path(__file__).resolve()), 'plan_source': record(PLAN_PATH),
              'source_graph': record(CAPTURE_PATH), 'address_plan': record(ADDRESS_PATH),
              'scope': 'Pure offline JSON/expression and ownership controls; native geometry/field behavior requires independent saved-file QA.'}
    if hasattr(PlanControls, 'plan'):
        report['plan'] = PlanControls.plan.summary()
        report['source_blend'] = PlanControls.capture['source']
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('xb') as stream:
            stream.write((json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
