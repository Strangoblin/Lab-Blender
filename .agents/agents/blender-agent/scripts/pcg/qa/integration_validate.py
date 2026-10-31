"""Independent reader for the eighteen-recipe production integration.

The immutable twelve-recipe release and accepted six-family Surface package
are the oracles. This reader imports no builder, writes no blend, and does not
repeat the historical 152-case matrix. Native dependency identity is required
before finite-state evidence can be reused.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, verify_file, write_json
from pcg.core.mesh import Probe, mesh_record, named_attributes
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import interface_inventory, interface_sockets, parameter_inventory
from pcg.core.signatures import custom_properties, plain_exact, rna_properties, tree_signature
from pcg.qa.release_validate import material_inventory

ROOT = project_root()
MASTER = 'PCG_Building_Modular_v2'
REGISTRY = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v4.json'
RESEARCH = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v1.json'
PREVIOUS = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v3.json'
SOURCES = {
    'release': ('Data/261006-PCG/candidates/refactor-step6/PCG-Release-Final-v1.blend',
                '374cbda596af5230b88075bad43e6c05c3f35371049f04f12e74c15173ba95a5'),
    'batch3': ('Data/261006-PCG/candidates/batch3-surfaces/Surface-Seeds-v2.blend',
               '83a4079f51dbf1ad7bb39fc70d902b26ffad41fdf320c49115e6697f920a7dc0'),
}
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
BASIC = ('Width', 'Depth', 'Floors', 'Floor Height', 'Roof Height', 'Units')
PUBLIC = ('Building Type', 'Style', 'Typology', *BASIC, 'Surface Seed', 'Structure Seed')
FAMILIES = dict(zip(('BR-H', 'EA-H', 'BR-A', 'EA-A', 'BR-T', 'EA-T'), range(12, 18)))
SCENES = {'PCG_Modular_release': None, 'PCG_Houses': 0,
          'PCG_Apartments': 1, 'PCG_Towers': 2}
CATALOGUE = 'pcg_catalog_'


def float32(value):
    return struct.unpack('f', struct.pack('f', value))[0]


def capture(probe, parameters, output):
    """Read geometry and every non-internal attribute; keep catalogue separate."""
    import bpy
    probe.route(output)
    actual = probe.assign(parameters)
    graph, evaluated = probe.evaluate()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    try:
        record, attributes = mesh_record(mesh), named_attributes(mesh)
        catalogue = {name: value for name, value in attributes.items() if name.startswith(CATALOGUE)}
        native = {name: value for name, value in attributes.items() if not name.startswith(CATALOGUE)}
        # The source Detailed group has an empty catalogue. Set the same empty
        # mapping so accepted report hashes retain their original byte encoding.
        record['catalogue'] = {}
        return actual, {'record': record, 'mesh_sha256': record_hash(record),
                        'attributes_sha256': record_hash(native), 'catalogue': catalogue,
                        'state': native if output == 'Resolved State' else None}
    finally:
        bpy.data.meshes.remove(mesh)


def equal_output(expected, actual):
    return (expected['mesh_sha256'] == actual['mesh_sha256'] and
            expected['attributes_sha256'] == actual['attributes_sha256'])


def _object_record(obj):
    """Construction content only; collection membership/hide_set are display."""
    result = {'type': obj.type, 'custom': custom_properties(obj),
              'matrix_basis': plain_exact(obj.matrix_basis),
              'matrix_parent_inverse': plain_exact(obj.matrix_parent_inverse),
              'parent': obj.parent.name if obj.parent else None,
              'parent_type': obj.parent_type, 'parent_bone': obj.parent_bone,
              'constraints': [rna_properties(item) for item in obj.constraints],
              'instance_type': obj.instance_type,
              'instance_collection': obj.instance_collection.name if obj.instance_collection else None,
              'modifiers': [{'name': item.name, 'type': item.type,
                  'settings': rna_properties(item),
                  'node_group': getattr(getattr(item, 'node_group', None), 'name', None),
                  'inputs': parameter_inventory(item) if item.type == 'NODES' and item.node_group else {}}
                  for item in obj.modifiers]}
    if obj.type == 'MESH':
        result.update(mesh_name=obj.data.name, mesh=mesh_record(obj.data),
                      attributes=named_attributes(obj.data), mesh_custom=custom_properties(obj.data))
    return result


def dependency_snapshot(group_names):
    """Use Blender's ID reference closure, rather than a node-type allowlist."""
    import bpy
    roots = []
    for name in group_names:
        tree = bpy.data.node_groups.get(name)
        if tree is None:
            raise ValueError('Missing exact native group name: ' + name)
        roots.append(tree)
    dependencies = {}
    for dependency, users in bpy.data.user_map().items():
        for user in users:
            dependencies.setdefault(user, set()).add(dependency)
    seen, pending = set(), list(roots)
    while pending:
        value = pending.pop()
        if value in seen:
            continue
        seen.add(value)
        pending.extend(dependencies.get(value, ()))
    trees, objects, collections, material_names, ids = {}, {}, {}, set(), []
    for value in seen:
        ids.append([value.bl_rna.identifier, value.name_full])
        if isinstance(value, bpy.types.GeometryNodeTree):
            trees[value.name_full] = tree_signature(value)
            if any(not link.is_valid for link in value.links):
                raise ValueError('Invalid native link: ' + value.name_full)
        elif isinstance(value, bpy.types.Object):
            objects[value.name_full] = record_hash(_object_record(value))
        elif isinstance(value, bpy.types.Collection):
            collections[value.name_full] = record_hash({'custom': custom_properties(value),
                'objects': sorted(obj.name for obj in value.objects),
                'children': sorted(child.name for child in value.children)})
        elif isinstance(value, bpy.types.Material):
            material_names.add(value.name_full)
    materials = material_inventory(material_names)
    # User-count retention flags are serialization/presentation policy, not
    # shader content. Keep all actual shader settings, links and image pixels.
    for properties in materials['materials'].values():
        properties.pop('use_fake_user', None)
        properties.pop('use_extra_user', None)
    return {'trees': trees, 'objects': objects, 'collections': collections,
            'material_names': sorted(material_names), 'materials_sha256': record_hash(materials),
            'ids_sha256': record_hash(sorted(ids)), 'id_count': len(ids)}


def snapshot_differences(source, candidate):
    differences = []
    for key in ('trees', 'objects', 'collections'):
        left, right = source[key], candidate[key]
        differences.extend(key+'/'+name for name in sorted(set(left) | set(right))
                           if left.get(name) != right.get(name))
    for key in ('materials_sha256', 'material_names', 'ids_sha256', 'id_count'):
        if source[key] != candidate[key]:
            differences.append(key)
    return differences


def interface_contract(original, candidate):
    """Retain the typed UI contract while permitting intentional help text."""
    without_descriptions = lambda records: [{key: value for key, value in row.items()
        if key != 'description'} for row in records]
    errors, descriptions = [], []
    if without_descriptions(original) != without_descriptions(candidate):
        errors.append('Existing interface order, names, identifiers, types, defaults or bounds changed')
    old = {(row['in_out'], row['name']): row for row in original}
    for row in candidate:
        key = row['in_out'], row['name']
        before = old.get(key, {}).get('description', '')
        after = row.get('description', '')
        allowed = row['in_out'] == 'INPUT' and row['name'] in (*BASIC, 'Building Type', 'Style', 'Typology')
        if before != after:
            descriptions.append(row['name'])
            if not allowed or before not in after:
                errors.append('Unexpected description edit: '+row['name'])
        if row['in_out'] == 'INPUT' and row['name'] in BASIC:
            if 'fixed accepted dimensions' not in after or 'Batch 3' not in after:
                errors.append('Missing explicit third-batch fixed-dimension help: '+row['name'])
        if row['in_out'] == 'INPUT' and row['name'] in ('Building Type', 'Style', 'Typology'):
            if 'stable' not in after or 'append' not in after:
                errors.append('Missing stable classification/append help: '+row['name'])
    return {'passed': not errors, 'errors': errors, 'intentional_description_changes': descriptions}


def saved_samples():
    import bpy
    result = {}
    for scene in bpy.data.scenes:
        if scene.name not in SCENES:
            continue
        result[scene.name] = {}
        for obj in scene.objects:
            if 'pcg_recipe_id' not in obj:
                continue
            modifiers = [item for item in obj.modifiers if item.type == 'NODES'
                         and item.node_group and item.node_group.name == MASTER]
            if len(modifiers) != 1:
                raise ValueError('Sample must bind the one exact catalogue: ' + obj.name)
            result[scene.name][obj.name] = {'id': obj['pcg_recipe_id'],
                'key': obj.get('pcg_recipe_key'), 'location': list(obj.location),
                'inputs': parameter_inventory(modifiers[0])}
    return result


def validate_scene_samples(original, rows):
    import bpy
    current, errors = saved_samples(), []
    if set(bpy.data.scenes.keys()) != set(SCENES):
        errors.append('Production must contain exactly four display scenes; no research scenes')
    row_by_id = {row['id']: row for row in rows}
    for scene_name, category in SCENES.items():
        expected_ids = sorted(row['id'] for row in rows if category is None or row['type'] == category)
        samples = current.get(scene_name, {})
        if sorted(sample['id'] for sample in samples.values()) != expected_ids:
            errors.append('Wrong saved recipe samples: ' + scene_name)
        for name, sample in original.get(scene_name, {}).items():
            if samples.get(name) != sample:
                errors.append('Original sample binding/position changed: ' + name)
        for name, sample in samples.items():
            row = row_by_id.get(sample['id'])
            if row is None or row['id'] < 12:
                continue
            expected = row['sample_parameters']
            inventory = sample['inputs']
            if (set(inventory) != set(PUBLIC) or any(inventory[key]['value'] != (
                    float32(value) if key in ('Width', 'Depth', 'Floor Height', 'Roof Height') else value) or
                    inventory[key]['uses_attribute'] for key, value in expected.items())):
                errors.append('New sample public parameters do not match registry: ' + name)
        scene = bpy.data.scenes.get(scene_name)
        if scene and (scene.unit_settings.system != 'METRIC' or scene.unit_settings.scale_length != 1.):
            errors.append('Scene is not metre scale: ' + scene_name)
    return {'passed': not errors, 'errors': errors,
            'sample_count': sum(map(len, current.values())), 'samples_sha256': record_hash(current),
            'scene_recipe_ids': {name: sorted(row['id'] for row in samples.values())
                                 for name, samples in current.items()}}


def catalog_check(capture_row, row, actual, *, expected_fallback=0):
    attrs, errors = capture_row['catalogue'], []
    expected = {'type': row['type'], 'style': row['style'], 'requested_typology': actual['Typology'],
                'typology': row['typology'], 'recipe_id': row['id'], 'valid': 1,
                'fallback': expected_fallback}
    if row['id'] >= 12:
        expected.update(fixed_dimensions=1, parameter_mask=192)
        for field in BASIC:
            suffix = field.lower().replace(' ', '_')
            expected['requested_'+suffix] = actual[field]
            value = row['fixed_parameters'][field]
            expected['effective_'+suffix] = float32(value) if field not in ('Floors', 'Units') else value
    names = {CATALOGUE+key for key in expected}
    if set(attrs) != names:
        errors.append('Unexpected/missing catalogue fields: '+str(sorted(set(attrs) ^ names)))
    for key, value in expected.items():
        field = CATALOGUE+key
        attribute = attrs.get(field, {})
        kind = 'FLOAT' if key.startswith(('requested_', 'effective_')) and key.removeprefix('requested_').removeprefix('effective_') in {'width', 'depth', 'floor_height', 'roof_height'} else 'INT'
        # requested_typology is the legacy integer field.
        if (attribute.get('domain') != 'POINT' or attribute.get('data_type') != kind
                or attribute.get('values') != [value]):
            errors.append('Incorrect catalogue scalar: '+field)
    return {'passed': not errors, 'errors': errors, 'attributes_sha256': record_hash(attrs)}


def accepted_surface_evidence():
    """Only the accepted report and visual receipt bound to the exact source."""
    import bpy
    folder = ROOT/'Data/261006-PCG/reports/batch3-surfaces'
    evidence_path = folder/'evidence-v2.json'
    evidence = read_json(evidence_path)
    records = evidence.get('records', [])
    documents, bindings = {}, []
    for name in ('validation-v2.json', 'visual-review-v2.json'):
        path = folder/name
        binding = next((item for item in records if item.get('path') == path.relative_to(ROOT).as_posix()), None)
        if evidence.get('passed') is not True or binding is None or not verify_file(binding):
            raise ValueError('Accepted Surface evidence binding is missing/stale: '+name)
        document = read_json(path)
        if (document.get('passed') is not True or document.get('candidate', {}).get('sha256') != SOURCES['batch3'][1]):
            raise ValueError('Accepted Surface evidence does not certify exact source: '+name)
        documents[name] = document
        bindings.append(binding)
    qa = documents['validation-v2.json']
    blender = {'version': bpy.app.version_string,
               'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
    if qa.get('blender') != blender:
        raise ValueError('Accepted Surface QA uses a different Blender build')
    combinations = {}
    for family in qa.get('families', []):
        cases = family.get('combinations', [])
        if (family.get('passed') is not True or len(cases) != 9 or
                {(case['mode'], case['variant']) for case in cases} != {(b, s) for b in range(3) for s in range(3)}):
            raise ValueError('Incomplete accepted nine-state family: '+family.get('id', '<missing>'))
        combinations[family['id']] = cases
    if set(combinations) != set(FAMILIES):
        raise ValueError('Accepted report must contain all six Surface families')
    return combinations, {'passed': True, 'evidence': file_record(evidence_path), 'records': bindings,
        'blender': blender, 'scope': 'Exact native recursive definitions/assets/materials plus default eight-output and finite State/Surface route equality permit reuse of accepted geometry/contact and visual results.'}


def reader_controls(captured, row, actual, closure):
    normal = catalog_check(captured, row, actual)['passed']
    missing = json.loads(json.dumps(captured))
    missing['catalogue'].pop(CATALOGUE+'recipe_id', None)
    wrong = json.loads(json.dumps(captured))
    wrong['catalogue'][CATALOGUE+'recipe_id']['values'] = [-999]
    altered = json.loads(json.dumps(closure))
    name = next(iter(altered['trees']))
    altered['trees'][name] = '0'*64
    checks = {'valid_state_accepted': normal,
              'missing_route_rejected': not catalog_check(missing, row, actual)['passed'],
              'wrong_route_rejected': not catalog_check(wrong, row, actual)['passed'],
              'changed_native_tree_detected': bool(snapshot_differences(closure, altered))}
    return {'passed': all(checks.values()), 'checks': checks,
            'scope': 'In-memory reader controls only; no additional geometry evaluations.'}


def validate_manifest(registry, registry_record, active_rows, scope):
    import bpy
    text = bpy.data.texts.get('PCG_Integration.json')
    if text is None:
        raise ValueError('Missing saved production-integration identity')
    manifest = json.loads(text.as_string())
    if (manifest.get('schema') != 'pcg.release-integration/v1'
            or manifest.get('sources') != registry['sources']
            or manifest.get('registry') != registry_record
            or sorted(manifest.get('recipes', [])) != [row['id'] for row in active_rows]
            or manifest.get('default_scene') != 'PCG_Modular_release'
            or set(manifest.get('scope', [])) != (set(FAMILIES) if scope == 'all' else {scope})):
        raise ValueError('Saved production-integration identity differs from requested registry/scope')
    return manifest


def receipt_errors(document, candidate, registry, reader):
    """Reject wrong scope/status/identity and accidental receipt alteration."""
    errors = []
    if (document.get('schema') != 'pcg.batch3-integration-independent-qa/v1'
            or document.get('passed') is not True or document.get('mode') != 'full'
            or document.get('scope') != 'all'):
        errors.append('Expected passed full/all independent integration QA')
    expected = document.get('candidate', {})
    if any(expected.get(key) != candidate.get(key) for key in ('sha256', 'bytes')):
        errors.append('Formal candidate bytes differ from accepted QA')
    if document.get('registry') != registry or document.get('reader') != reader:
        errors.append('Accepted registry/reader identity differs from current implementation')
    if document.get('receipt_sha256') != record_hash({key: value for key, value in document.items()
                                                    if key != 'receipt_sha256'}):
        errors.append('Accepted QA receipt checksum differs')
    defaults = document.get('defaults', [])
    if (len(defaults) != 18 or {row.get('recipe_id') for row in defaults} != set(range(18))
            or any(row.get('passed') is not True or len(row.get('outputs', [])) != 8
                   or {item.get('output') for item in row['outputs']} != set(OUTPUTS)
                   or any(item.get('passed') is not True for item in row['outputs']) for row in defaults)):
        errors.append('Accepted QA lacks eighteen complete default-route comparisons')
    saved = document.get('saved_samples', {})
    if (saved.get('passed') is not True or saved.get('sample_count') != 36
            or not document.get('saved_samples_sha256')
            or document['saved_samples_sha256'] != saved.get('samples_sha256')):
        errors.append('Accepted QA lacks complete saved binding identity')
    return errors


def confirm(args):
    """Byte-bound delivery reopen with bounded route smokes, no source matrix."""
    import bpy
    from pcg.registry.runtime_v4 import load_registry
    if args.scope != 'all' or not args.accepted_qa:
        raise ValueError('Confirm requires --scope all and --accepted-qa <passed full report>')
    candidate = resolve_project_path(args.candidate, ROOT)
    accepted_path = resolve_project_path(args.accepted_qa, ROOT)
    registry_path = resolve_project_path(args.registry, ROOT)
    report_path = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-integration',
                              protected=(candidate, accepted_path, registry_path, Path(__file__)))
    if not candidate.is_file() or candidate.suffix.lower() != '.blend':
        raise ValueError('Confirm requires an existing formal blend')
    formal, accepted_record = file_record(candidate), file_record(accepted_path)
    registry_record, reader_record = file_record(registry_path), file_record(__file__)
    accepted = read_json(accepted_path)
    started = time.perf_counter()
    report = {'schema': 'pcg.release-integration-confirm/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'mode': 'confirm',
        'formal': formal, 'candidate': accepted.get('candidate'), 'accepted_qa': accepted_record,
        'reader': reader_record, 'registry': registry_record,
        'passed': False, 'errors': [], 'smokes': [], 'saved_blend': False,
        'scope': 'Exact accepted bytes reopened with saved UI, four-scene/36-binding identity, and nine representative Geometry/State route smokes; no source or finite-state matrix rerun.'}
    try:
        errors = receipt_errors(accepted, formal, registry_record, reader_record)
        if errors:
            raise ValueError('; '.join(errors))
        # Metadata-only parsing checks the current contract without rehashing
        # the two unchanged source carriers or historical reports.
        registry = load_registry(args.registry, verify=False)
        rows = sorted(registry['recipes'], key=lambda row: row['id'])
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=True)
        report['default_scene'] = bpy.context.window.scene.name
        if report['default_scene'] != 'PCG_Modular_release':
            report['errors'].append('Saved default scene is not PCG_Modular_release')
        manifest = validate_manifest(registry, registry_record, rows, 'all')
        report['saved_manifest_sha256'] = record_hash(manifest)
        if report['saved_manifest_sha256'] != accepted.get('saved_manifest_sha256'):
            report['errors'].append('Saved manifest changed from accepted QA')
        report['saved_samples'] = validate_scene_samples({}, rows)
        report['saved_bindings_sha256'] = record_hash(saved_samples())
        report['sample_count'] = report['saved_samples']['sample_count']
        if (not report['saved_samples']['passed'] or report['sample_count'] != 36
                or report['saved_bindings_sha256'] != accepted['saved_samples_sha256']):
            report['errors'].append('Saved four-scene/36-sample bindings differ from accepted QA')
        master = bpy.data.node_groups.get(MASTER)
        if master is None:
            raise ValueError('Missing production catalogue')
        if (tuple(interface_sockets(master)) != PUBLIC or tuple(interface_sockets(master, 'OUTPUT')) != OUTPUTS
                or record_hash(interface_inventory(master)) != accepted.get('interface_sha256')
                or any(not link.is_valid for link in master.links)):
            report['errors'].append('Catalogue interface or valid-link contract changed')
        defaults = {row['recipe_id']: row for row in accepted['defaults']}
        samples = saved_samples()['PCG_Modular_release']
        sample_parameters = {row['id']: {key: value['value'] for key, value in row['inputs'].items()}
                             for row in samples.values()}
        with Probe(master) as probe:
            for recipe_id in (0, 6, 8, 12, 13, 14, 15, 16, 17):
                expected_outputs = {row['output']: row for row in defaults[recipe_id]['outputs']}
                outputs = []
                for name in ('Geometry', 'Resolved State'):
                    _actual, captured = capture(probe, sample_parameters[recipe_id], name)
                    expected = expected_outputs[name]
                    passed = (equal_output(expected, captured)
                              and record_hash(captured['catalogue']) == expected['catalogue_sha256'])
                    outputs.append({'output': name, 'passed': passed,
                        'mesh_sha256': captured['mesh_sha256'], 'attributes_sha256': captured['attributes_sha256'],
                        'catalogue_sha256': record_hash(captured['catalogue'])})
                row = {'recipe_id': recipe_id, 'passed': all(output['passed'] for output in outputs), 'outputs': outputs}
                report['smokes'].append(row)
                if not row['passed']:
                    report['errors'].append('Formal route smoke differs from accepted full QA: '+str(recipe_id))
        controls = {'intact_full_accepted': not receipt_errors(accepted, formal, registry_record, reader_record)}
        for label, field, value in (('not_passed_rejected', 'passed', False),
                                   ('not_full_rejected', 'mode', 'smoke'),
                                   ('altered_receipt_rejected', 'saved_samples_sha256', '0'*64)):
            altered = dict(accepted)
            altered[field] = value
            if field in ('passed', 'mode'):
                # Isolate the status gate from the checksum gate.
                altered['receipt_sha256'] = record_hash({key: item for key, item in altered.items()
                                                         if key != 'receipt_sha256'})
            controls[label] = bool(receipt_errors(altered, formal, registry_record, reader_record))
        altered = dict(formal)
        altered['sha256'] = '0'*64
        controls['different_formal_bytes_rejected'] = bool(receipt_errors(accepted, altered, registry_record, reader_record))
        report['receipt_controls'] = {'passed': all(controls.values()), 'checks': controls}
        if not report['receipt_controls']['passed']:
            report['errors'].append('Accepted receipt rejection controls failed')
        report['passed'] = not report['errors'] and len(report['smokes']) == 9
    except Exception as exc:
        report['errors'].append(type(exc).__name__+': '+str(exc))
    report.update(formal_after=file_record(candidate), accepted_qa_after=file_record(accepted_path),
                  elapsed_seconds=time.perf_counter()-started)
    report['protected_bytes_unchanged'] = (report['formal_after'] == formal
                                         and report['accepted_qa_after'] == accepted_record)
    report['passed'] = report['passed'] and report['protected_bytes_unchanged']
    report['receipt_sha256'] = record_hash(report)
    write_json(report_path, report)
    print('__INTEGRATION_CONFIRM__', {'passed': report['passed'], 'errors': report['errors'],
                                    'smokes': len(report['smokes'])}, flush=True)
    if not report['passed']:
        raise SystemExit(2)


def main(argv=None):
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--registry', default=REGISTRY)
    parser.add_argument('--mode', choices=('smoke', 'full', 'confirm'), default='full')
    parser.add_argument('--accepted-qa', help='Passed full/all QA receipt, required only for confirm')
    parser.add_argument('--scope', choices=('all', *FAMILIES), default='all')
    args = parser.parse_args(argv if argv is not None else sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Use an independent factory-startup Blender process')
    if args.mode == 'confirm':
        return confirm(args)
    candidate = resolve_project_path(args.candidate, ROOT)
    source_paths = {role: ROOT/value[0] for role, value in SOURCES.items()}
    report_path = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-integration',
                              protected=(candidate, *source_paths.values(), Path(__file__)))
    if candidate in source_paths.values() or not candidate.is_file() or candidate.suffix.lower() != '.blend':
        raise ValueError('Candidate must be a separate existing blend')
    protected = [file_record(path) for path in (candidate, *source_paths.values())]
    for index, role in enumerate(source_paths):
        if protected[index+1]['sha256'] != SOURCES[role][1]:
            raise ValueError('Immutable comparison bytes differ: '+role)
    started = time.perf_counter()
    report = {'schema': 'pcg.batch3-integration-independent-qa/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'candidate': protected[0],
        'sources': {role: protected[index+1] for index, role in enumerate(source_paths)},
        'reader': file_record(__file__), 'mode': args.mode, 'scope': args.scope,
        'blender': {'version': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')},
        'passed': False, 'errors': [], 'defaults': [], 'finite_states': [], 'dimension_diagnostics': [],
        'fallbacks': [], 'saved_blend': False,
        'limits': ['Fixed-study-v1 new families accept two seeds; six requested dimension inputs are diagnosed and intentionally ignored.',
                   'Finite 3x3 accepted structure/surface states, not every int32 seed or arbitrary geometry dimension.',
                   'Legacy twelve defaults and immutable native dependency preservation replace an unnecessary rerun of the 152-case historical matrix.',
                   'Geometry/material equivalence preserves accepted legacy defects; no debt repair or universal topology certificate.',
                   'Accepted visual results are reused; this reader performs no new visual judgement.']}
    try:
        from pcg.registry.runtime_v4 import load_registry
        registry = load_registry(args.registry)
        rows = sorted(registry['recipes'], key=lambda row: row['id'])
        previous = read_json(ROOT/PREVIOUS)
        if [row for row in rows if row['id'] < 12] != previous['recipes']:
            raise ValueError('First twelve registry entries must remain unchanged')
        if [row['id'] for row in rows] != list(range(18)):
            raise ValueError('Expected stable eighteen-recipe registry')
        research = read_json(ROOT/RESEARCH)
        old_params = {row['id']: row['accepted_sample_requested_parameters'] for row in research['recipes']}
        parameters = {row['id']: old_params[row['id']] if row['id'] < 12 else row['sample_parameters'] for row in rows}
        selected = rows if args.scope == 'all' else [row for row in rows if row['id'] == FAMILIES[args.scope]]
        active_rows = rows if args.scope == 'all' else [row for row in rows
            if row['id'] < 12 or row['id'] == FAMILIES[args.scope]]
        finite, report['accepted_surface_reuse'] = accepted_surface_evidence()
        baseline, closures = {}, {}
        old_samples, original_interface = None, None
        for role, path in source_paths.items():
            bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
            role_rows = [row for row in active_rows if (row['id'] < 12) == (role == 'release')]
            closures[role] = dependency_snapshot([row['root_group'] for row in role_rows])
            if role == 'release':
                old_samples, original_interface = saved_samples(), interface_inventory(bpy.data.node_groups[MASTER])
            for row in selected:
                if row not in role_rows:
                    continue
                tree = bpy.data.node_groups[MASTER if role == 'release' else row['root_group']]
                values = parameters[row['id']] if role == 'release' else {
                    native: parameters[row['id']][public] for public, native in row['input_map'].items()}
                with Probe(tree) as probe:
                    baseline[row['id']] = {name: capture(probe, values, name)[1] for name in OUTPUTS}
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
        master = bpy.data.node_groups.get(MASTER)
        if master is None:
            raise ValueError('Missing production catalogue')
        manifest = validate_manifest(registry, file_record(ROOT/args.registry), active_rows, args.scope)
        report['saved_manifest_sha256'] = record_hash(manifest)
        report['native_dependencies'] = {}
        for role in source_paths:
            role_rows = [row for row in active_rows if (row['id'] < 12) == (role == 'release')]
            current = dependency_snapshot([row['root_group'] for row in role_rows])
            changed = snapshot_differences(closures[role], current)
            report['native_dependencies'][role] = {'passed': not changed, 'differences': changed,
                'source_sha256': record_hash(closures[role]), 'candidate_sha256': record_hash(current),
                'trees': len(current['trees']), 'objects': len(current['objects']),
                'materials': len(current['material_names']), 'id_count': current['id_count']}
            if changed:
                report['errors'].append('Native dependency content/name changed: '+role)
        current_interface = interface_inventory(master)
        report['interface_contract'] = interface_contract(original_interface, current_interface)
        if not report['interface_contract']['passed'] or tuple(interface_sockets(master)) != PUBLIC or tuple(interface_sockets(master, 'OUTPUT')) != OUTPUTS:
            report['errors'].append('Existing public eleven-input/eight-output interface changed')
        report['interface_sha256'] = record_hash(current_interface)
        report['saved_samples'] = validate_scene_samples(old_samples, active_rows)
        report['saved_samples_sha256'] = report['saved_samples']['samples_sha256']
        if not report['saved_samples']['passed']:
            report['errors'].extend(report['saved_samples']['errors'])
        if any(not item['passed'] for item in report['native_dependencies'].values()):
            raise ValueError('Refusing evidence reuse after changed native dependency')
        if any(not link.is_valid for link in master.links):
            raise ValueError('Catalogue contains invalid saved links')
        control = None
        with Probe(master) as probe:
            cache = {}

            def read(values, output):
                key = (record_hash(values), output)
                if key not in cache:
                    cache[key] = capture(probe, values, output)
                return cache[key]

            for row in selected:
                values, outputs = parameters[row['id']], []
                for output in OUTPUTS:
                    actual, captured = read(values, output)
                    original = baseline[row['id']][output]
                    equal = equal_output(original, captured)
                    cat = catalog_check(captured, row, actual) if output == 'Resolved State' else None
                    catalogue_equal = (original['catalogue'] == captured['catalogue'] if row['id'] < 12
                                       else output == 'Resolved State' or not captured['catalogue'])
                    passed = equal and catalogue_equal and (cat is None or cat['passed'])
                    outputs.append({'output': output, 'passed': passed,
                        'source_mesh_sha256': original['mesh_sha256'], 'mesh_sha256': captured['mesh_sha256'],
                        'attributes_sha256': captured['attributes_sha256'],
                        'catalogue_sha256': record_hash(captured['catalogue']),
                        'catalogue_errors': cat['errors'] if cat else []})
                    if row['id'] >= 12 and output == 'Resolved State' and control is None:
                        control = (captured, row, actual)
                case = {'recipe_id': row['id'], 'passed': all(output['passed'] for output in outputs), 'outputs': outputs}
                report['defaults'].append(case)
                if not case['passed']:
                    report['errors'].append('Default route differs from immutable source: '+str(row['id']))
                print('__INTEGRATION_DEFAULT__', row['id'], case['passed'], flush=True)
            new_rows = [row for row in selected if row['id'] >= 12]
            for row in new_rows:
                identity = next(key for key, value in FAMILIES.items() if value == row['id'])
                combinations = finite[identity] if args.mode == 'full' else finite[identity][:1]
                hashes, states = [], set()
                for case in combinations:
                    values = {**parameters[row['id']], 'Structure Seed': case['structure_seed'],
                              'Surface Seed': case['surface_seed']}
                    expected_outputs = {output['output']: output for output in case['outputs']}
                    accepted = []
                    for name in ('Resolved State', 'Surface'):
                        actual, result = read(values, name)
                        equal = equal_output(expected_outputs[name], result)
                        checked = catalog_check(result, row, actual) if name == 'Resolved State' else None
                        accepted.append(equal and (checked is None or checked['passed']))
                        hashes.append([case['mode'], case['variant'], name, result['mesh_sha256'], result['attributes_sha256']])
                        if name == 'Resolved State':
                            native = result['state']
                            state = (native.get('b3_base_mode', {}).get('values'), native.get('b3_surface_variant', {}).get('values'))
                            if state != ([case['mode']], [case['variant']]):
                                accepted[-1] = False
                            states.add((case['mode'], case['variant']))
                    if not all(accepted):
                        report['errors'].append('Finite route state/surface mismatch: '+identity+'/'+str(case['mode'])+'/'+str(case['variant']))
                report['finite_states'].append({'family': identity, 'recipe_id': row['id'],
                    'combinations': len(combinations), 'state_surface_comparisons': len(hashes),
                    'captures_sha256': record_hash(hashes), 'covered_states': sorted(states),
                    'passed': not any(error.startswith('Finite route state/surface mismatch: '+identity+'/') for error in report['errors'])})
                changed = dict(parameters[row['id']])
                for name in BASIC:
                    changed[name] = changed[name]+(1 if name in ('Floors', 'Units') else 0.5)
                actual, result = read(changed, 'Resolved State')
                diagnostic = catalog_check(result, row, actual)
                _, geometry = read(changed, 'Geometry')
                native_equal = equal_output(baseline[row['id']]['Resolved State'], result)
                geometry_equal = equal_output(baseline[row['id']]['Geometry'], geometry)
                passed = diagnostic['passed'] and native_equal and geometry_equal
                report['dimension_diagnostics'].append({'recipe_id': row['id'], 'passed': passed,
                    'requested_parameters': {name: actual[name] for name in BASIC},
                    'effective_parameters': row['fixed_parameters'], 'native_state_unchanged': native_equal,
                    'geometry_unchanged': geometry_equal, 'errors': diagnostic['errors']})
                if not passed:
                    report['errors'].append('Fixed-dimension diagnostic failed: '+identity)
            if args.mode == 'full':
                family_rows = {}
                for row in rows:
                    family_rows.setdefault((row['type'], row['style']), []).append(row)
                for key, family in sorted(family_rows.items()):
                    ordered = sorted(family, key=lambda row: row['typology'])
                    for requested, target in ((-1, ordered[0]), (32, ordered[-1])):
                        values = {**parameters[target['id']], 'Typology': requested}
                        actual, result = read(values, 'Resolved State')
                        checked = catalog_check(result, target, actual, expected_fallback=1)
                        passed = checked['passed'] and actual['Typology'] == requested
                        report['fallbacks'].append({'type': key[0], 'style': key[1], 'requested': requested,
                            'expected_recipe_id': target['id'], 'passed': passed, 'errors': checked['errors'],
                            'state_sha256': result['mesh_sha256'], 'catalogue_sha256': record_hash(result['catalogue'])})
                        if not passed:
                            report['errors'].append('Family boundary fallback failed: '+str(key)+'/'+str(requested))
            report['candidate_unique_evaluations'] = len(cache)
        if control is not None:
            report['reader_controls'] = reader_controls(*control, closures['batch3'])
            if not report['reader_controls']['passed']:
                report['errors'].append('Focused independent reader controls failed')
        report['passed'] = not report['errors'] and bool(report['defaults'])
    except Exception as exc:
        report['errors'].append(type(exc).__name__+': '+str(exc))
    after = [file_record(ROOT/item['path']) for item in protected]
    report.update(protected_before=protected, protected_after=after,
                  protected_bytes_unchanged=protected == after, elapsed_seconds=time.perf_counter()-started)
    report['passed'] = report['passed'] and report['protected_bytes_unchanged']
    report['dependencies'] = [file_record(SCRIPTS/path) for path in (
        'pcg/core/io.py', 'pcg/core/paths.py', 'pcg/core/mesh.py', 'pcg/core/rna.py',
        'pcg/core/signatures.py', 'pcg/qa/release_validate.py', 'pcg/registry/runtime_v4.py')]
    report['registry'] = file_record(ROOT/args.registry)
    report['receipt_sha256'] = record_hash(report)
    write_json(report_path, report)
    print('__INTEGRATION_QA__', {'passed': report['passed'], 'errors': report['errors'],
                               'defaults': len(report['defaults'])}, flush=True)
    if not report['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
