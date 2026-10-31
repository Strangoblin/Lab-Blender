"""Read a saved compact PCG candidate in a fresh background Blender process.

This verifier changes temporary in-memory probes only and never saves a blend.
The seed checks certify finite samples, not every possible random seed.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import traceback

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_frame_core as core
from compact_pcg_parameters import geometry_signature, tree_signature, preservation_signature
from validate_building_pcg import (audit_node_trees, interface_sockets,
                                  modifier_value, modifier_uses_attribute)

MASTER = 'PCG_Building_Frames'
ENGINE = 'PCG_Building_Frames_Internal'
ARCHIVE = 'Archive_PCG_Building_Frames_Advanced'
BASIC = ('Building Type', 'Footprint Width', 'Footprint Depth', 'Floors',
         'Floor Height', 'Roof Height', 'Units')
PUBLIC = BASIC + ('Surface Seed', 'Structure Seed', 'Frame Seed')
MAPPING = {name: ('Seed' if name == 'Surface Seed' else name) for name in PUBLIC}
HIDDEN = tuple(spec[0] for spec in core.INPUTS if spec[0] not in MAPPING.values())
AUTO = {name: (True if name in ('Frame Variation', 'Structure Variation',
                              'Variation', 'Details') else 0) for name in HIDDEN}
SEEDS = tuple(range(8))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Checks:
    def __init__(self):
        self.tests = []

    def check(self, name, passed, evidence=None):
        item = dict(name=name, passed=bool(passed), evidence=evidence)
        self.tests.append(item)
        if not passed:
            print('__PCGF_COMPACT_FAIL__' + name, flush=True)


def outputs(tree):
    return [s.name for s in tree.interface.items_tree
            if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT']


def actual_values(modifier):
    return {name: modifier_value(modifier, sock)
            for name, sock in interface_sockets(modifier.node_group).items()}


def equal_values(left, right):
    if set(left) != set(right):
        return False
    return all(abs(float(left[k]) - float(right[k])) <= 1.e-5
               if isinstance(left[k], (int, float, bool))
               and isinstance(right[k], (int, float, bool))
               else left[k] == right[k] for k in left)


def set_values(modifier, values):
    sockets = interface_sockets(modifier.node_group)
    unknown = set(values) - set(sockets)
    if unknown:
        raise RuntimeError('Unknown probe parameters: ' + str(sorted(unknown)))
    for name, value in values.items():
        base.set_modifier_input(modifier, sockets[name].identifier, value)


def signature(obj):
    obj.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    return geometry_signature(obj, graph)


def same_geometry(left, right):
    keys = ('vertices', 'edges', 'faces', 'geometry_sha256')
    return all(left.get(k) == right.get(k) for k in keys)


def wrapper_checks(checks, tree):
    prefix = 'wrapper/' + tree.name + '/'
    inputs = interface_sockets(tree)
    checks.check(prefix + 'exact_ten_public_inputs', tuple(inputs) == PUBLIC,
                 list(inputs))
    checks.check(prefix + 'exact_thirteen_outputs', outputs(tree) == list(core.OUTPUTS),
                 outputs(tree))
    checks.check(prefix + 'schema', tree.get('pcgf_compact_schema') == 1)
    policy = tree.get('pcgf_compact_policy')
    checks.check(prefix + 'policy', policy in ('auto', 'fixture'), policy)
    checks.check(prefix + 'engine_metadata', tree.get('pcgf_engine_group') == ENGINE)
    hidden = json.loads(tree.get('pcgf_hidden_settings_json', '{}'))
    checks.check(prefix + 'all_fifteen_hidden_settings', set(hidden) == set(HIDDEN), hidden)
    if policy == 'auto':
        checks.check(prefix + 'automatic_unlocked_settings', hidden == AUTO, hidden)
    group_nodes = [n for n in tree.nodes if n.bl_idname == 'GeometryNodeGroup']
    engines = [n for n in group_nodes if n.name == 'Internal Rules']
    checks.check(prefix + 'one_internal_rule_node', len(group_nodes) == 1
                 and len(engines) == 1)
    if len(engines) != 1:
        return
    node = engines[0]
    checks.check(prefix + 'internal_rule_pointer', node.node_tree == bpy.data.node_groups[ENGINE])
    for public, internal in MAPPING.items():
        links = list(node.inputs[internal].links)
        correct = (len(links) == 1
                   and links[0].from_node.bl_idname == 'NodeGroupInput'
                   and links[0].from_socket.name == public)
        checks.check(prefix + 'forward/' + public, correct)
    for name in HIDDEN:
        checks.check(prefix + 'constant/' + name, name in hidden
                     and not node.inputs[name].is_linked
                     and equal_values({name: node.inputs[name].default_value},
                                      {name: hidden.get(name)}))
    active = [n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput' and n.is_active_output]
    checks.check(prefix + 'one_active_output', len(active) == 1)
    if len(active) == 1:
        for name in core.OUTPUTS:
            links = list(active[0].inputs[name].links)
            checks.check(prefix + 'output/' + name, len(links) == 1
                         and links[0].from_node == node
                         and links[0].from_socket.name == name)
    for name, socket in inputs.items():
        checks.check(prefix + 'public_visible/' + name,
                     not getattr(socket, 'hide_in_modifier', False))
        checks.check(prefix + 'constant_public_socket/' + name,
                     getattr(socket, 'force_non_field', False))
    panels = [item.name for item in tree.interface.items_tree
              if item.item_type == 'PANEL']
    checks.check(prefix + 'basic_and_seed_panels',
                 panels == ['Basic Parameters', 'Random Seeds'], panels)


class Probe:
    def __init__(self):
        self.original_scene = bpy.context.window.scene
        self.scene = bpy.data.scenes.new('__PCGF_COMPACT_VERIFY')
        bpy.context.window.scene = self.scene
        self.mesh = bpy.data.meshes.new('__PCGF_COMPACT_PROBE_MESH')
        self.object = bpy.data.objects.new('__PCGF_COMPACT_PROBE', self.mesh)
        self.scene.collection.objects.link(self.object)
        self.modifier = self.object.modifiers.new('Compact verification', 'NODES')
        self.diagnostics = {}

    def tree(self, original, output='Geometry'):
        if output == 'Geometry':
            return original
        key = (original.name, output)
        if key not in self.diagnostics:
            tree = original.copy()
            tree.name = '__PCGF_COMPACT_DIAGNOSTIC_' + output
            active = next(n for n in tree.nodes if n.bl_idname == 'NodeGroupOutput'
                          and n.is_active_output)
            source = active.inputs[output].links[0].from_socket
            for link in list(active.inputs['Geometry'].links):
                tree.links.remove(link)
            tree.links.new(source, active.inputs['Geometry'])
            self.diagnostics[key] = tree
        return self.diagnostics[key]

    def evaluate(self, tree, parameters, output='Geometry'):
        self.modifier.node_group = self.tree(tree, output)
        set_values(self.modifier, parameters)
        return signature(self.object)

    def close(self):
        self.modifier.node_group = None
        bpy.data.objects.remove(self.object, do_unlink=True)
        bpy.data.meshes.remove(self.mesh)
        for tree in self.diagnostics.values():
            bpy.data.node_groups.remove(tree)
        bpy.context.window.scene = self.original_scene
        bpy.data.scenes.remove(self.scene)


def migration_checks(checks, receipt, probe, verify_geometry=True):
    rows = receipt.get('migrations', [])
    policies = {p: [r for r in rows if r.get('policy') == p] for p in ('auto', 'fixture')}
    checks.check('migration/exact_sixty_two_addresses', len(rows) == 62
                 and len({(r['object'], r['modifier']) for r in rows}) == 62)
    checks.check('migration/eight_auto_fifty_four_fixtures',
                 len(policies['auto']) == 8 and len(policies['fixture']) == 54)
    covered_types = []
    engine = bpy.data.node_groups[ENGINE]
    for row in rows:
        obj = bpy.data.objects.get(row['object'])
        prefix = 'migration/' + row['object'] + '/'
        checks.check(prefix + 'object_exists', obj is not None)
        if obj is None:
            continue
        mod = obj.modifiers.get(row['modifier'])
        checks.check(prefix + 'modifier_exists', mod is not None and mod.type == 'NODES')
        if mod is None or mod.type != 'NODES':
            continue
        checks.check(prefix + 'wrapper_pointer', mod.node_group is not None
                     and mod.node_group.name == row['wrapper'])
        values = actual_values(mod)
        checks.check(prefix + 'exact_saved_public_values',
                     equal_values(values, row['public_parameters']), values)
        checks.check(prefix + 'constant_parameter_sources',
                     all(not modifier_uses_attribute(mod, s)
                         for s in interface_sockets(mod.node_group).values()))
        saved = probe.evaluate(mod.node_group, values) if verify_geometry else None
        if verify_geometry:
            checks.check(prefix + 'saved_equals_build_result', same_geometry(saved, row['geometry_after']), saved)
        if row['policy'] == 'fixture':
            if verify_geometry:
                checks.check(prefix + 'original_geometry_preserved',
                             same_geometry(saved, row['geometry_before']), saved)
        else:
            covered_types.append(values['Building Type'])
            checks.check(prefix + 'automatic_master', mod.node_group.name == MASTER)
            if verify_geometry:
                direct = probe.evaluate(engine, row['parameters_after'])
                checks.check(prefix + 'equals_direct_automatic_engine', same_geometry(saved, direct),
                             dict(wrapper=saved, engine=direct))
            hidden = json.loads(mod.node_group['pcgf_hidden_settings_json'])
            expected = dict(hidden, **{MAPPING[k]: v for k, v in values.items()})
            checks.check(prefix + 'complete_engine_parameter_mapping',
                         equal_values(expected, row['parameters_after']))
    checks.check('migration/auto_all_eight_types', sorted(covered_types) == list(range(8)), covered_types)
    return policies


def seed_checks(checks, policies, probe):
    by_type = {r['public_parameters']['Building Type']: r for r in policies['auto']}
    master = bpy.data.node_groups[MASTER]
    results = []
    for seed_name, typ, invariants in (
        ('Surface Seed', 4, ('Frame Specification', 'Facade Segments')),
        ('Structure Seed', 3, ('Frame Specification',)),
        ('Frame Seed', 4, ())):
        parameters = dict(by_type[typ]['public_parameters'])
        signatures = []
        unchanged = {output: [] for output in invariants}
        for seed in SEEDS:
            sampled = dict(parameters, **{seed_name: seed})
            signatures.append(probe.evaluate(master, sampled))
            for output in invariants:
                unchanged[output].append(probe.evaluate(master, sampled, output))
        unique = len({s['geometry_sha256'] for s in signatures})
        checks.check('seed/' + seed_name + '/actual_geometry_varies', unique > 1,
                     dict(building_type=typ, seeds=SEEDS, unique_geometries=unique))
        checks.check('seed/' + seed_name + '/all_samples_nonempty',
                     all(s['vertices'] > 0 and s['faces'] > 0 for s in signatures))
        for output, values in unchanged.items():
            checks.check('seed/' + seed_name + '/invariant/' + output,
                         all(same_geometry(values[0], s) for s in values[1:]), values)
        repeat = probe.evaluate(master, dict(parameters, **{seed_name: SEEDS[0]}))
        checks.check('seed/' + seed_name + '/reproducible', same_geometry(signatures[0], repeat))
        results.append(dict(seed_input=seed_name, building_type=typ, seeds=list(SEEDS),
                            unique_geometries=unique, samples=signatures,
                            invariants=list(invariants)))
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--build-receipt', default='Data/261006-PCG/manifests/261006-PCG.compact.build.json')
    parser.add_argument('--skip-seed-probes', action='store_true')
    parser.add_argument('--skip-geometry-probes', action='store_true',
                        help='Formal byte-identical confirmation only; full candidate validation is still required.')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if args.skip_geometry_probes and not args.skip_seed_probes:
        raise RuntimeError('Static formal confirmation must also skip the previously validated seed probes')
    source = Path(bpy.data.filepath).resolve()
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError('A fresh background process with a saved PCG file is required')
    report_path = (base.ROOT / args.report).resolve()
    if not report_path.is_relative_to((base.PCG_ROOT / 'reports').resolve()) or report_path.suffix != '.json':
        raise RuntimeError('Report must be a JSON under the PCG reports directory')
    receipt_path = (base.ROOT / args.build_receipt).resolve()
    digest = sha(source)
    receipt_digest = sha(receipt_path)
    receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
    checks = Checks()
    report = dict(source=str(source), source_sha256=digest,
                  build_receipt=str(receipt_path), build_receipt_sha256=receipt_digest,
                  read_only=True, seed_probes_skipped=args.skip_seed_probes,
                  geometry_probes_skipped=args.skip_geometry_probes,
                  finite_seed_scope='Seeds 0 through 7 on typologies 4 and 3; no all-seed claim.',
                  checked_at_utc=datetime.now(timezone.utc).isoformat())
    probe = None
    try:
        checks.check('file/exact_candidate_bytes', digest == receipt['candidate_sha256'])
        checks.check('file/recovery_exact_source_bytes',
                     sha((base.ROOT / receipt['recovery_path']).resolve()) == receipt['source_sha256'])
        for name in (MASTER, ENGINE, ARCHIVE):
            checks.check('group/exists/' + name, name in bpy.data.node_groups)
        engine, archive = bpy.data.node_groups[ENGINE], bpy.data.node_groups[ARCHIVE]
        checks.check('master/automatic_policy',
                     bpy.data.node_groups[MASTER].get('pcgf_compact_policy') == 'auto')
        checks.check('engine/exact_twenty_five_inputs',
                     tuple(interface_sockets(engine)) == tuple(s[0] for s in core.INPUTS))
        checks.check('engine/rules_match_preserved_archive', tree_signature(engine) == tree_signature(archive))
        checks.check('engine/rules_match_build_baseline',
                     tree_signature(engine) == receipt['rule_graph_sha256'])
        checks.check('preservation/unrelated_datablocks_exact',
                     preservation_signature(receipt['preservation_names'])
                     == receipt['preservation_sha256'])
        wrappers = {bpy.data.node_groups[MASTER]}
        for row in receipt.get('migrations', []):
            tree = bpy.data.node_groups.get(row['wrapper'])
            if tree:
                wrappers.add(tree)
        for tree in sorted(wrappers, key=lambda item: item.name):
            wrapper_checks(checks, tree)
        _, errors = audit_node_trees(bpy.data.node_groups[MASTER])
        checks.check('graph/native_valid_links', not errors, errors)
        if not args.skip_geometry_probes:
            probe = Probe()
        policies = migration_checks(checks, receipt, probe, not args.skip_geometry_probes)
        if not args.skip_seed_probes:
            report['seed_probes'] = seed_checks(checks, policies, probe)
    except Exception:
        report['exception'] = traceback.format_exc()
        checks.check('execution/no_exception', False, report['exception'])
    finally:
        if probe is not None:
            probe.close()
    checks.check('file/input_unchanged', sha(source) == digest)
    checks.check('file/build_receipt_unchanged', sha(receipt_path) == receipt_digest)
    report.update(tests=checks.tests, total_checks=len(checks.tests),
                  passed_checks=sum(t['passed'] for t in checks.tests),
                  passed=all(t['passed'] for t in checks.tests),
                  file_unchanged=sha(source) == digest)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCGF_COMPACT_VALIDATION__' + json.dumps({k: v for k, v in report.items()
          if k not in ('tests', 'seed_probes', 'exception')}, ensure_ascii=False), flush=True)
    if not report['passed']:
        raise RuntimeError('Compact PCG verification failed; see ' + str(report_path))


if __name__ == '__main__':
    main()
