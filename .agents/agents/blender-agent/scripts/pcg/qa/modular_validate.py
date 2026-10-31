"""Independently reopen and certify all three modular PCG packages.

Only immutable registry facts and core RNA/mesh readers are imported. Neither
the native compilers nor the assembly builder is imported. Every original
fixture is evaluated again; forced first-batch locks target the registered
native leaf, while public fixtures exercise the direct classified master.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, sha256, verify_file, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.mesh import Probe, mesh_record, named_attributes
from pcg.core.rna import interface_inventory, interface_sockets, parameter_inventory
from pcg.registry.runtime_v2 import load_registry, DAILY, OUTPUTS

ROOT = project_root()
MASTER = 'PCG_Building_Modular_v2'
STAGES = ('Resolve', 'Layout', 'Boundary', 'Essential', 'Hosts', 'Surface', 'Material', 'Assembly')
EQUIVALENCE_KEYS = ('vertices', 'edges', 'faces', 'geometry_sha256', 'nonmaterial_sha256',
                    'semantic_sha256', 'material_slots', 'finite', 'materials_valid',
                    'bounds', 'state', 'catalogue')
FROZEN_KEYS = ('vertices', 'edges', 'faces', 'geometry_sha256', 'nonmaterial_sha256',
               'semantic_sha256', 'material_slots', 'bounds', 'finite', 'materials_valid')
checks = []


def check(name, passed, details=None):
    row = {'name': name, 'passed': bool(passed)}
    if details is not None:
        row['details'] = details
    checks.append(row)
    if not passed:
        print('__MODULAR_QA_FAIL__', name, flush=True)


def compile_cases(baseline, registry, research):
    cases = []
    for fixture in baseline['fixtures']:
        cases.append({'id': fixture['id'], 'kind': 'frozen', 'recipe_id': fixture['recipe_id'],
            'source_tree': fixture['tree'], 'params': fixture['requested_parameters'], 'fixture': fixture,
            'forced': fixture['scope'] == 'batch1_forced_grammar'})
    families = defaultdict(list)
    for row in registry['recipes']:
        families[row['type'], row['style']].append(row)
    originals = {r['id']: r for r in research['recipes']}
    for (type_id, style_id), rows in sorted(families.items()):
        rows.sort(key=lambda r: r['typology'])
        base = originals[rows[0]['id']]['accepted_sample_requested_parameters']
        for label, requested, selected in (('lower', -99, rows[0]), ('upper', 99, rows[-1])):
            cases.append({'id': f'family-clamp/{type_id}/{style_id}/{label}', 'kind': 'family_clamp',
                'recipe_id': selected['id'], 'source_tree': research['public_contract']['master'],
                'params': base | {'Typology': requested}, 'forced': False,
                'expected_local_typology': selected['typology']})
    if len(cases) != 152 or len({r['id'] for r in cases}) != 152:
        raise ValueError('Expected exactly 140 frozen fixtures and twelve distinct family clamps')
    return cases


def native_parameters(case, row, tree):
    raw = case['params']
    available = interface_sockets(tree)
    values = {name: value for name, value in row['private_values'].items() if name in available}
    for public, native in row['input_map'].items():
        source = 'Seed' if public == 'Surface Seed' else public
        if source in raw:
            values[native] = raw[source]
    for name, value in raw.items():
        mapped = 'Surface Seed' if name == 'Seed' else name
        if mapped in available:
            values[mapped] = value
    return values


def capture(probe, params, output):
    import bpy
    probe.route(output)
    actual = probe.assign(params)
    graph, evaluated = probe.evaluate()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    try:
        attributes = named_attributes(mesh)
        old = {name: value for name, value in attributes.items() if not name.startswith('pcg_core_')}
        row = {'record': mesh_record(mesh), 'all_legacy_attributes_sha256': record_hash(old),
               'legacy_attribute_schema': {name: {k: v for k, v in attribute.items() if k != 'values'}
                                           for name, attribute in old.items()}}
        if output in ('Hosts', 'Resolved State'):
            row['core_recipe_ids'] = sorted(set(attributes.get('pcg_core_recipe_id', {}).get('values', [])))
            row['core_schema_versions'] = sorted(set(attributes.get('pcg_core_schema_version', {}).get('values', [])))
        if len(mesh.vertices) == 1 and not mesh.polygons:
            row['singleton_attributes'] = attributes
        return actual, row
    finally:
        bpy.data.meshes.remove(mesh)


def native_structure(tree, row, scope):
    prefix = scope + '/recipe' + str(row['id'])
    inputs = interface_sockets(tree)
    outputs = interface_sockets(tree, 'OUTPUT')
    check(prefix + '/eight_public_outputs', tuple(outputs) == OUTPUTS)
    visible = [s.name for s in inputs.values() if not s.hide_in_modifier]
    check(prefix + '/daily_parameters', set(visible) == set(row['input_map'].values()), visible)
    for name in row['input_map'].values():
        socket = inputs.get(name)
        check(prefix + '/constant/' + name, socket is not None and socket.force_non_field)
    calls = [n for n in tree.nodes if n.type == 'GROUP']
    by_stage = {n.label: n.node_tree for n in calls}
    check(prefix + '/real_eight_stage_root', len(calls) == 8 and set(by_stage) == set(STAGES)
          and len([n for n in tree.nodes if n.type not in ('FRAME', 'REROUTE')]) == 10)
    check(prefix + '/root_only_wiring', all(n.type in ('GROUP', 'GROUP_INPUT', 'GROUP_OUTPUT', 'FRAME', 'REROUTE') for n in tree.nodes))
    check(prefix + '/root_valid_links', all(link.is_valid for link in tree.links))
    edges = {(link.from_node.label, link.to_node.label) for link in tree.links
             if link.from_node.type == 'GROUP' and link.to_node.type == 'GROUP'}
    for source, target in (('Resolve', 'Layout'), ('Layout', 'Boundary'), ('Layout', 'Essential'),
            ('Layout', 'Hosts'), ('Hosts', 'Surface'), ('Surface', 'Material'), ('Material', 'Assembly')):
        check(prefix + '/major_edge/' + source + '_to_' + target, (source, target) in edges)
    # This is the independent policy used by the earlier native pilots:
    # Layout may create clean descriptor MeshLines; neither it nor the final
    # material/projection modules may reconstruct or weld building geometry.
    forbidden_modelling = {'GeometryNodeObjectInfo', 'GeometryNodeCollectionInfo',
        'GeometryNodeInstanceOnPoints', 'GeometryNodeRealizeInstances', 'GeometryNodeMeshBoolean',
        'GeometryNodeMergeByDistance', 'GeometryNodeSetPosition', 'GeometryNodeTransform',
        'GeometryNodeExtrudeMesh', 'GeometryNodeSubdivideMesh', 'GeometryNodeSubdivisionSurface',
        'GeometryNodeGeometryToInstance', 'GeometryNodeInstanceOnFaces', 'GeometryNodeCurveToMesh',
        'GeometryNodeVolumeToMesh', 'GeometryNodePointsToVolume', 'GeometryNodeConvexHull',
        'GeometryNodeScaleInstances', 'GeometryNodeRotateInstances', 'GeometryNodeTranslateInstances'}
    for stage, module in by_stage.items():
        check(prefix + '/' + stage + '/native_only', not any(n.type == 'GROUP' for n in module.nodes))
        check(prefix + '/' + stage + '/valid_links', all(l.is_valid for l in module.links))
        if stage not in ('Resolve', 'Surface'):
            check(prefix + '/' + stage + '/no_random', not any(n.bl_idname == 'FunctionNodeRandomValue' for n in module.nodes))
        if stage in ('Layout', 'Material', 'Assembly'):
            offenders = [node.bl_idname for node in module.nodes if node.bl_idname in forbidden_modelling
                or (node.bl_idname.startswith('GeometryNodeMesh') and node.bl_idname != 'GeometryNodeMeshLine')]
            check(prefix + '/' + stage + '/no_building_modelling', not offenders, offenders or None)
            if stage != 'Layout':
                check(prefix + '/' + stage + '/no_descriptor_creation', not any(node.bl_idname == 'GeometryNodeMeshLine' for node in module.nodes))
        for socket in interface_sockets(module).values():
            if socket.socket_type not in ('NodeSocketGeometry', 'NodeSocketObject', 'NodeSocketMaterial'):
                check(prefix + '/' + stage + '/constant_frontier/' + socket.name, socket.force_non_field)
    return {'group': tree.name, 'inputs': interface_inventory(tree), 'major_stage_edges': [list(edge) for edge in sorted(edges)],
            'stage_groups': {name: {'name': group.name, 'nodes': len(group.nodes), 'links': len(group.links)}
                             for name, group in by_stage.items()}}


def package_structure(registry, research, build, scope):
    import bpy
    master = bpy.data.node_groups.get(MASTER)
    if master is None:
        raise ValueError('Missing saved modular master')
    check(scope + '/master/public_outputs', tuple(interface_sockets(master, 'OUTPUT')) == OUTPUTS)
    expected = {s['name']: s for s in research['public_contract']['interface'] if s['direction'] == 'INPUT'}
    actual = {s['name']: s for s in interface_inventory(master) if s['in_out'] == 'INPUT'}
    check(scope + '/master/basic_classification_and_two_seeds', set(actual) == set(expected))
    for name, source in expected.items():
        target = actual.get(name, {})
        check(scope + '/master/interface/' + name,
            all(target.get(key) == source.get(key) for key in ('default_value', 'min_value', 'max_value', 'force_non_field') if key in source)
            and target.get('socket_type') == source['type'])
    direct = [n for n in master.nodes if n.type == 'GROUP']
    check(scope + '/master/direct_twelve_native_recipes', len(direct) == 12
          and Counter(n.node_tree.name for n in direct) == Counter(row['root_group'] for row in registry['recipes']))
    check(scope + '/master/valid_links', all(link.is_valid for link in master.links))
    definitions = {row['id']: native_structure(bpy.data.node_groups[row['root_group']], row, scope)
                   for row in registry['recipes']}
    historical = build.get('prototypes', {}).get(scope, [])
    for index, item in enumerate(historical):
        collection = getattr(bpy.data, item['kind'])
        check(scope + f'/historical/{index}/preserved', collection.get(item['study_name']) is not None)
        check(scope + f'/historical/{index}/scoped_name', item['study_name'].startswith('HistoricalStudy'))
    if scope != 'release':
        check(scope + '/historical/source_scenes_present', any(item['kind'] == 'scenes' for item in historical))
    old_names = {research['public_contract']['master'], 'PCG_Building_Structures', 'PCG_Building_TwoLayers', 'PCG_Building_Batch2'}
    check(scope + '/no_unscoped_old_runtime', not old_names.intersection(bpy.data.node_groups.keys()))
    return definitions


def evaluate_cases(cases, rows_by_id, kind):
    import bpy
    grouped = defaultdict(list)
    for case in cases:
        name = case['source_tree'] if kind == 'source' else rows_by_id[case['recipe_id']]['root_group'] if case['forced'] else MASTER
        grouped[name].append(case)
    records = {}
    for name, group in grouped.items():
        tree = bpy.data.node_groups[name]
        cache = {}
        with Probe(tree) as probe:
            for case in group:
                params = native_parameters(case, rows_by_id[case['recipe_id']], tree) if kind != 'source' and case['forced'] else case['params']
                key = record_hash(params)
                if key not in cache:
                    outputs = {}
                    for output in OUTPUTS:
                        actual, captured = capture(probe, params, output)
                        outputs[output] = captured
                    cache[key] = {'actual_parameters': actual, 'outputs': outputs}
                records[case['id']] = cache[key]
                print('__MODULAR_QA_CASE__', kind, case['id'], flush=True)
    return records


def compare_source_frozen(cases, records):
    debt = []
    for case in cases:
        row = records[case['id']]
        prefix = 'source/' + case['id']
        if 'fixture' in case:
            check(prefix + '/frozen_typed_parameters', row['actual_parameters'] == case['fixture']['actual_parameters'])
        for output, result in row['outputs'].items():
            record = result['record']
            if 'fixture' in case:
                expected = case['fixture']['outputs'][output]
                check(prefix + '/' + output + '/frozen_fingerprint',
                      all(record.get(key) == expected.get(key) for key in FROZEN_KEYS))
            if record['faces'] and not record['materials_valid']:
                debt.append({'case': case['id'], 'output': output, 'kind': 'source_referenced_empty_material',
                             'geometry_sha256': record['geometry_sha256']})
        if case['kind'] == 'family_clamp':
            catalog = row['outputs']['Resolved State']['record']['catalogue']
            check(prefix + '/classification_clamp', catalog.get('pcg_catalog_recipe_id') == case['recipe_id']
                  and catalog.get('pcg_catalog_typology') == case['expected_local_typology']
                  and catalog.get('pcg_catalog_fallback') == 1)
    return debt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--registry', default='.agents/agents/blender-agent/scripts/pcg/registry/recipes.v2.json')
    parser.add_argument('--build-report', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    import bpy
    if bpy.data.filepath:
        raise ValueError('Use a separate factory-startup process')
    registry_path = resolve_project_path(args.registry, ROOT)
    registry = load_registry(registry_path)
    research_path = ROOT / registry['research_registry']['path']
    research = read_json(research_path)
    build_path = resolve_project_path(args.build_report, ROOT)
    build = read_json(build_path)
    if not build['saved'] or build['registry'] != file_record(registry_path):
        raise ValueError('Saved package is bound to a different registry')
    if set(build['outputs']) != {'release', 'batch1-study', 'batch2-study'}:
        raise ValueError('All three independently saved package files are required')
    baseline_path = ROOT / 'Data/261006-PCG/baselines/refactor-step1/behavior.json'
    baseline = read_json(baseline_path)
    baseline_validation_path = baseline_path.with_name('validation.json')
    baseline_validation = read_json(baseline_validation_path)
    accepted = baseline_validation['documents'][baseline_path.relative_to(ROOT).as_posix()]
    if (not baseline_validation['passed'] or sha256(baseline_path) != accepted['sha256']
            or baseline_path.stat().st_size != accepted['size_bytes']
            or any(baseline['source'][key] != registry['source'][key] for key in ('path', 'sha256'))):
        raise ValueError('Accepted 140-fixture source evidence changed')
    report_path = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/refactor-step5', suffixes=('.json',))
    if report_path.exists():
        raise FileExistsError('Independent QA report must be new')
    source_path = ROOT / registry['source']['path']
    protected = [ROOT / 'Library.blend', *(ROOT / r['path'] for r in research['artifacts'][:3])]
    for values in build['outputs'].values():
        for name in ('candidate', 'recovery'):
            if not verify_file(values[name]):
                raise ValueError('Stale saved package/recovery')
            protected.append(ROOT / values[name]['path'])
        if values['candidate']['sha256'] != values['recovery']['sha256']:
            raise ValueError('Independent recovery bytes differ')
    before = [file_record(path) for path in protected]
    rows_by_id = {r['id']: r for r in registry['recipes']}
    cases = compile_cases(baseline, registry, research)
    bpy.ops.wm.open_mainfile(filepath=str(source_path), load_ui=False)
    source_rows = evaluate_cases(cases, rows_by_id, 'source')
    debt = compare_source_frozen(cases, source_rows)
    candidates = {}
    first_core = {}
    for scope in ('release', 'batch1-study', 'batch2-study'):
        candidate = build['outputs'][scope]['candidate']
        bpy.ops.wm.open_mainfile(filepath=str(ROOT / candidate['path']), load_ui=False)
        structure = package_structure(registry, research, build, scope)
        captured = evaluate_cases(cases, rows_by_id, scope)
        results = []
        for case in cases:
            reference, actual = source_rows[case['id']], captured[case['id']]
            label = scope + '/' + case['id']
            if not case['forced']:
                check(label + '/typed_public_parameters', reference['actual_parameters'] == actual['actual_parameters'])
            comparisons = {}
            for output in OUTPUTS:
                old, new = reference['outputs'][output], actual['outputs'][output]
                differences = [key for key in EQUIVALENCE_KEYS if old['record'].get(key) != new['record'].get(key)]
                check(label + '/' + output + '/geometry_materials_old_semantics', not differences, differences or None)
                attributes_equal = (old['all_legacy_attributes_sha256'] == new['all_legacy_attributes_sha256']
                                    and old['legacy_attribute_schema'] == new['legacy_attribute_schema'])
                check(label + '/' + output + '/all_old_attributes', attributes_equal)
                if output in ('Hosts', 'Resolved State') and new['record']['vertices']:
                    check(label + '/' + output + '/native_recipe_identity', new.get('core_recipe_ids') == [case['recipe_id']])
                    check(label + '/' + output + '/native_schema', new.get('core_schema_versions') == [1])
                core_key = case['id'], output
                core_hash = new['record']['core_semantic_sha256']
                if scope == 'release':
                    first_core[core_key] = core_hash
                else:
                    check(label + '/' + output + '/same_native_contract_as_release', core_hash == first_core[core_key])
                comparisons[output] = {'differences': differences, 'all_old_attributes_equal': attributes_equal,
                    'source': old, 'candidate': new}
            results.append({'id': case['id'], 'kind': case['kind'], 'recipe_id': case['recipe_id'],
                'route': rows_by_id[case['recipe_id']]['root_group'] if case['forced'] else MASTER,
                'requested_parameters': case['params'], 'actual_parameters': actual['actual_parameters'], 'outputs': comparisons})
        candidates[scope] = {'candidate': candidate, 'recovery': build['outputs'][scope]['recovery'],
            'fixture_count': sum(c['kind'] == 'frozen' for c in cases),
            'clamp_count': sum(c['kind'] == 'family_clamp' for c in cases),
            'case_count': len(results), 'output_comparison_count': len(results) * len(OUTPUTS),
            'native_structure': structure, 'fixtures': results}
    after = [file_record(path) for path in protected]
    check('protected_files_unchanged', before == after)
    failures = [r for r in checks if not r['passed']]
    sources = [Path(__file__).resolve(), registry_path, research_path, build_path, baseline_path, baseline_validation_path,
               SCRIPTS / 'pcg/registry/runtime_v2.py', *(SCRIPTS / 'pcg/core').glob('*.py')]
    write_json(report_path, {'schema': 'pcg.modular-package-independent-qa/v1', 'checked_at': datetime.now(timezone.utc).isoformat(),
        'passed': not failures, 'source': file_record(source_path), 'registry': file_record(registry_path),
        'build_report': file_record(build_path), 'accepted_behavior': file_record(baseline_path),
        'validator': file_record(__file__), 'dependencies': [file_record(path) for path in sorted(set(sources))],
        'saved_blend': False, 'source_fixture_count': sum(c['kind'] == 'frozen' for c in cases),
        'clamp_count': sum(c['kind'] == 'family_clamp' for c in cases),
        'output_comparison_count': len(cases) * len(OUTPUTS) * len(candidates),
        'source_fixtures': [{'id': case['id'], 'kind': case['kind'], 'recipe_id': case['recipe_id'], **source_rows[case['id']]}
                            for case in cases],
        'candidates': candidates, 'total': len(checks), 'pass_count': len(checks) - len(failures),
        'fail_count': len(failures), 'checks': checks, 'inherited_debt': debt,
        'protected_before': before, 'protected_after': after,
        'scope': 'Independent full reopen: 140 immutable source fixtures plus lower/upper clamps for all six families, eight outputs in every one of three saved packages. Full old attribute byte projections include unprefixed first-batch fields and catalogue attributes; new core fields are compared between packages. Source material debt is preserved explicitly. No new topology repair, visual observation or speed certification.'})
    print('__MODULAR_QA_RESULT__', {'passed': not failures, 'checks': len(checks), 'failures': len(failures),
                                  'packages': len(candidates), 'cases_per_package': len(cases)}, flush=True)
    if failures:
        raise RuntimeError('Independent modular package QA failed')


if __name__ == '__main__':
    main()
