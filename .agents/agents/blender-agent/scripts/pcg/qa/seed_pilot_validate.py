"""Independently certify a finite-state Structure Seed research wrapper.

The six accepted deterministic studies remain the geometry oracle.  Each seeded
wrapper shares its seven construction stages and copies only Resolve.  State
sampling plus three representative eight-output comparisons prove the bounded
change; this reader does not repeat the accepted topology/ray/visual matrices,
import a generator, or save the opened blend.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, verify_file, write_json
from pcg.core.mesh import Probe, mesh_record, named_attributes
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import interface_sockets, parameter_inventory
from pcg.core.signatures import custom_properties, tree_signature
from pcg.qa.release_validate import material_inventory
from pcg.qa.tower_pilot_validate import _object_snapshot

ROOT = project_root()
SOURCE = 'Data/261006-PCG/candidates/batch3-families/Four-Families-v2.blend'
SOURCE_SHA = '48407e5edc6dd2944d331b3d6f37ee332c8a00baf064d29de0082fb8a781d0f0'
TEXT = 'B3_Structure_Seed.json'
SCHEMA = 'pcg.batch3-structure-seed/v1'
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
STAGES = ('Resolve', 'Layout', 'Boundary', 'Essential', 'Hosts', 'Surface', 'Material', 'Assembly')
FAMILIES = {
    'BR-H': ('PCG_B3_BR_House_Study', 11211),
    'EA-H': ('PCG_B3_EA_House_Study', 22313),
    'BR-A': ('PCG_B3_BR_Apartment_Study', 33427),
    'EA-A': ('PCG_B3_EA_Apartment_Study', 44531),
    'BR-T': ('PCG_B3_BR_Tower_Study', 55633),
    'EA-T': ('PCG_B3_EA_Tower_Study', 66739),
}
CHANNEL = 31001
BOUNDARIES = (-2147483648, -1, 2147483647)
EXTRA_STATE = {'b3_structure_seed', 'b3_structure_channel', 'b3_compatibility_version',
               'b3_upper_variant', 'b3_base_legal_mask'}


def retained_snapshot(expected=None):
    """Sign accepted definitions, dependencies and old samples without evaluation.

    On the candidate, use the exact source scene names; new Seeded scenes are
    additions and must not change the comparison's scope.
    """
    import bpy
    prototypes, studies, material_names = {}, {}, set()
    for identity in FAMILIES:
        found = [c for c in bpy.data.collections if c.get('b3_prototype_id') == 'B3-'+identity]
        if len(found) != 1:
            raise ValueError('Expected exactly one preserved fixed prototype: ' + identity)
        collection = found[0]
        objects = sorted(collection.all_objects, key=lambda obj: obj.name)
        prototypes[identity] = record_hash({'name': collection.name,
            'metadata': custom_properties(collection),
            'objects': [_object_snapshot(obj) for obj in objects]})
        material_names.update(m.name for obj in objects if obj.type == 'MESH'
                              for m in obj.data.materials if m is not None)
        group, unused_salt = FAMILIES[identity]
        tree = bpy.data.node_groups.get(group)
        if tree is None:
            raise ValueError('Missing accepted study group: ' + group)
        trees, assets, pending = {}, {}, [tree]
        while pending:
            current = pending.pop()
            if current.name in trees:
                continue
            trees[current.name] = tree_signature(current)
            for node in current.nodes:
                nested = getattr(node, 'node_tree', None)
                if nested is not None:
                    pending.append(nested)
                for socket in node.inputs:
                    value = getattr(socket, 'default_value', None)
                    if isinstance(value, bpy.types.Object):
                        assets[value.name] = record_hash(_object_snapshot(value))
                        if value.type == 'MESH':
                            material_names.update(m.name for m in value.data.materials if m is not None)
                    elif isinstance(value, bpy.types.Material):
                        material_names.add(value.name)
        samples = [obj for obj in bpy.data.objects if obj.get('b3_pilot') == identity]
        if len(samples) != 3 or sorted(obj.get('b3_base_mode', -1) for obj in samples) != [0, 1, 2]:
            raise ValueError('Expected three accepted deterministic samples: ' + identity)
        studies[identity] = {'trees': trees, 'assets': assets,
            'samples': {obj.name: record_hash(_object_snapshot(obj)) for obj in samples}}
    scene_names = (expected['scenes'] if expected is not None else
        sorted(scene.name for scene in bpy.data.scenes))
    scenes = {}
    for name in scene_names:
        scene = bpy.data.scenes.get(name)
        if scene is None:
            raise ValueError('Missing accepted scene: ' + name)
        scenes[name] = sorted(obj.name for obj in scene.objects)
    return {'prototypes': prototypes, 'studies': studies, 'scenes': scenes,
            'materials_sha256': record_hash(material_inventory(material_names)),
            'material_names': sorted(material_names)}


def validate_document(document, mode, scope):
    if not isinstance(document, dict) or document.get('schema') != SCHEMA:
        raise ValueError('Unknown saved Structure Seed schema')
    families = document.get('families')
    if not isinstance(families, list) or not families:
        raise ValueError('Structure Seed contract requires family records')
    ids, seeded_groups = [], []
    for family in families:
        required = {'id', 'source_group', 'seeded_group', 'salt', 'legal_modes', 'representative_seeds'}
        if not isinstance(family, dict) or not required <= set(family):
            raise ValueError('Incomplete saved seed-family contract')
        identity = family['id']
        if identity not in FAMILIES or identity in ids:
            raise ValueError('Unknown or duplicate seed-family identity')
        group, salt = FAMILIES[identity]
        seeds = family['representative_seeds']
        if (family['source_group'] != group or family['seeded_group'] != group.replace('_Study', '_Seeded')
                or type(family['salt']) is not int or family['salt'] != salt
                or family['legal_modes'] != [0, 1, 2]
                or not isinstance(seeds, list) or len(seeds) != 3 or len(set(seeds)) != 3
                or any(type(s) is not int or not -2147483648 <= s <= 2147483647 for s in seeds)):
            raise ValueError('Invalid group, legal-state catalogue, salt or representative seeds: ' + identity)
        ids.append(identity); seeded_groups.append(family['seeded_group'])
    if len(seeded_groups) != len(set(seeded_groups)):
        raise ValueError('Families must own distinct seeded masters')
    if mode == 'full' and scope == 'all' and set(ids) != set(FAMILIES):
        raise ValueError('Full all-family acceptance requires all six seeded families')
    if scope != 'all' and scope not in ids:
        raise ValueError('Requested family is absent from saved contract: ' + scope)
    return [family for family in families if scope == 'all' or family['id'] == scope]


def state_check(record, seed, mode=None):
    attrs = record.get('attributes', {})
    actual_modes = attrs.get('b3_base_mode', {}).get('values', [])
    selected = actual_modes[0] if len(actual_modes) == 1 else None
    expected = {
        'b3_base_mode': ('INT', selected), 'b3_requested_mode': ('INT', selected),
        'b3_valid': ('BOOLEAN', True), 'b3_structure_seed': ('INT', seed),
        'b3_structure_channel': ('INT', CHANNEL), 'b3_compatibility_version': ('INT', 1),
        'b3_upper_variant': ('INT', 0), 'b3_base_legal_mask': ('INT', 7),
    }
    errors = []
    if (record.get('vertices') != 1 or record.get('edges') != 0 or record.get('faces') != 0
            or not record.get('finite') or type(selected) is not int or selected not in (0, 1, 2)
            or (mode is not None and selected != mode)):
        errors.append('Resolved State must be one finite point selecting one complete legal base state')
    for name, (kind, value) in expected.items():
        attr = attrs.get(name, {})
        if (attr.get('domain') != 'POINT' or attr.get('data_type') != kind
                or attr.get('values') != [value]):
            errors.append('Missing or inconsistent typed State attribute: ' + name)
    return {'passed': not errors, 'seed': seed, 'mode': selected, 'errors': errors,
            'attributes': attrs}


def _stage_nodes(tree):
    result = {}
    for node in tree.nodes:
        if node.type != 'GROUP' or node.node_tree is None:
            continue
        stage = node.node_tree.get('b3_stage')
        if stage not in STAGES or stage in result:
            raise ValueError('Expected unique eight-stage native flow: ' + tree.name)
        result[stage] = node
    if set(result) != set(STAGES):
        raise ValueError('Missing native stage: ' + tree.name)
    return result


def _socket(node, name):
    sockets = [socket for socket in node.inputs if socket.name == name and socket.enabled]
    if len(sockets) != 1:
        raise ValueError('Expected one active socket: ' + node.name + '.' + name)
    return sockets[0]


def inspect_flow(family):
    import bpy
    source = bpy.data.node_groups.get(family['source_group'])
    seeded = bpy.data.node_groups.get(family['seeded_group'])
    errors, shares = [], {}
    if source is None or seeded is None:
        raise ValueError('Missing source or seeded master: ' + family['id'])
    inputs, outputs = interface_sockets(seeded), interface_sockets(seeded, 'OUTPUT')
    input_socket = inputs.get('Structure Seed')
    if (set(inputs) != {'Structure Seed'} or input_socket is None
            or input_socket.socket_type != 'NodeSocketInt' or not input_socket.force_non_field
            or input_socket.min_value != -2147483648 or input_socket.max_value != 2147483647
            or list(outputs) != list(OUTPUTS)
            or any(s.socket_type != 'NodeSocketGeometry' for s in outputs.values())
            or not seeded.is_modifier):
        errors.append('Seeded modifier must expose only a constant signed-int32 Structure Seed and eight standard outputs')
    originals, stages = _stage_nodes(source), _stage_nodes(seeded)
    for name in STAGES:
        same = originals[name].node_tree == stages[name].node_tree
        shares[name] = {'source': originals[name].node_tree.name,
                       'candidate': stages[name].node_tree.name, 'same_datablock': same}
        if same == (name == 'Resolve'):
            errors.append('Only Resolve may be copied; seven construction groups must be shared: ' + name)
    resolve = stages['Resolve'].node_tree
    randoms = [node for node in resolve.nodes if node.bl_idname == 'FunctionNodeRandomValue']
    # Blender's Random Value geometry node has the FunctionNodeRandomValue id.
    if len(randoms) != 1 or randoms[0].data_type != 'INT':
        errors.append('Resolve requires one native integer Random Value')
        random_record = {'count': len(randoms)}
    else:
        node = randoms[0]
        minimum, maximum, channel, seed = (_socket(node, name) for name in ('Min', 'Max', 'ID', 'Seed'))
        seed_link = seed.links[0] if len(seed.links) == 1 else None
        id_link = channel.links[0] if len(channel.links) == 1 else None
        id_value = (id_link.from_node.integer if id_link is not None and
                    id_link.from_node.bl_idname == 'FunctionNodeInputInt' else None)
        random_record = {'data_type': node.data_type, 'min': minimum.default_value,
            'max': maximum.default_value, 'id': id_value,
            'seed_source': [seed_link.from_node.name, seed_link.from_socket.name] if seed_link else None}
        if (minimum.is_linked or maximum.is_linked
                or minimum.default_value != 0 or maximum.default_value != 2
                or id_value != family['salt']+CHANNEL or seed_link is None
                or seed_link.from_node.type != 'GROUP_INPUT' or seed_link.from_socket.name != 'Structure Seed'):
            errors.append('Random draw must use legal catalogue 0..2, direct raw seed and stable family/channel ID')
    resolve_input = stages['Resolve'].inputs.get('Structure Seed')
    link = resolve_input.links[0] if resolve_input and len(resolve_input.links) == 1 else None
    if link is None or link.from_node.type != 'GROUP_INPUT' or link.from_socket.name != 'Structure Seed':
        errors.append('Master Structure Seed must enter the copied Resolve directly')
    invalid = sum(not link.is_valid for tree in (seeded, resolve) for link in tree.links)
    if invalid:
        errors.append('Seed wrapper contains invalid saved links')
    return {'passed': not errors, 'errors': errors, 'stages': shares, 'random': random_record,
            'invalid_links': invalid}, source, seeded


def capture(probe, values, output):
    """Compact record plus full attribute hashes; no large arrays in the report."""
    import bpy
    probe.route(output)
    actual = probe.assign(values)
    graph, evaluated = probe.evaluate()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    try:
        record, attrs = mesh_record(mesh), named_attributes(mesh)
        return actual, record, attrs
    finally:
        bpy.data.meshes.remove(mesh)


def compare_output(source_probe, seeded_probe, mode, seed, output):
    source_actual, original, old_attrs = capture(source_probe, {'Base Mode': mode}, output)
    seed_actual, candidate, new_attrs = capture(seeded_probe, {'Structure Seed': seed}, output)
    missing = sorted(set(old_attrs)-set(new_attrs))
    changed = sorted(name for name in old_attrs if name in new_attrs and old_attrs[name] != new_attrs[name])
    added = sorted(set(new_attrs)-set(old_attrs))
    attrs_passed = not missing and not changed and (set(added) == EXTRA_STATE if output == 'Resolved State' else not added)
    state = state_check({**candidate, 'attributes': new_attrs}, seed, mode) if output == 'Resolved State' else None
    passed = (original == candidate and attrs_passed and source_actual.get('Base Mode') == mode
              and seed_actual.get('Structure Seed') == seed and (state is None or state['passed']))
    row = {'output': output, 'passed': bool(passed), 'mesh_record_equal': original == candidate,
        'source_record_sha256': record_hash(original), 'candidate_record_sha256': record_hash(candidate),
        'vertices': candidate['vertices'], 'faces': candidate['faces'],
        'source_attributes_sha256': record_hash(old_attrs),
        'candidate_old_attributes_sha256': record_hash({n: new_attrs[n] for n in old_attrs if n in new_attrs}),
        'old_attributes_equal': attrs_passed, 'missing_attributes': missing,
        'changed_attributes': changed, 'added_attributes': added}
    if state is not None:
        row['state'] = state
    return row


def reader_controls(document, record, seed):
    """One bounded dictionary control set, with no new Blender evaluations."""
    rows = [{'name': 'normal_state_accepted', 'passed': state_check(record, seed)['passed']}]
    for name, field, value in (('missing_seed_rejected', 'b3_structure_seed', None),
            ('illegal_mode_rejected', 'b3_base_mode', 3),
            ('invalid_legal_mask_rejected', 'b3_base_legal_mask', 3)):
        altered = json.loads(json.dumps(record))
        if value is None:
            altered['attributes'].pop(field, None)
        else:
            altered['attributes'][field]['values'] = [value]
        rows.append({'name': name, 'passed': not state_check(altered, seed)['passed']})
    altered = json.loads(json.dumps(document)); altered['schema'] = SCHEMA+'-unknown'
    rejected = False
    try:
        validate_document(altered, 'smoke', 'all')
    except ValueError:
        rejected = True
    rows.append({'name': 'unknown_contract_schema_rejected', 'passed': rejected})
    return {'passed': all(row['passed'] for row in rows), 'controls': rows,
            'scope': 'One in-memory State/contract dictionary control set; no additional GN evaluations.'}


def inspect_family(family, smoke=False):
    import bpy
    row = {'id': family['id'], 'errors': [], 'state_cases': [], 'representatives': []}
    row['flow'], source, seeded = inspect_flow(family)
    row['errors'].extend(row['flow']['errors'])
    samples = sorted((obj for obj in bpy.data.objects if obj.get('b3_seed_pilot') == family['id']),
                     key=lambda obj: obj.name)
    expected_seeds = family['representative_seeds']
    row['samples'] = []
    if len(samples) != 3 or sorted(obj.get('b3_structure_seed', 2147483648) for obj in samples) != sorted(expected_seeds):
        row['errors'].append('Expected exactly three saved seeded samples matching representative seeds')
    for obj in samples:
        seed = obj.get('b3_structure_seed')
        mods = [m for m in obj.modifiers if m.type == 'NODES' and m.node_group == seeded]
        saved = parameter_inventory(mods[0]).get('Structure Seed', {}) if len(mods) == 1 else {}
        passed = len(mods) == 1 and saved.get('value') == seed and saved.get('uses_attribute') is False
        row['samples'].append({'name': obj.name, 'seed': seed, 'mode_tag': obj.get('b3_base_mode'),
                               'saved_input': saved, 'passed': passed})
        if not passed:
            row['errors'].append('Saved sample group/input binding differs: ' + obj.name)
    first_state = None
    if not row['errors']:
        with Probe(source) as original, Probe(seeded) as candidate:
            states = {}

            def inspect_seed(seed):
                nonlocal first_state
                if seed in states:
                    return states[seed]
                actual, record = candidate.capture({'Structure Seed': seed}, 'Resolved State')
                result = state_check(record, seed)
                result['input_roundtrip'] = actual.get('Structure Seed') == seed
                result['passed'] = result['passed'] and result['input_roundtrip']
                states[seed] = result
                row['state_cases'].append(result)
                if first_state is None:
                    first_state = (record, seed)
                return result

            for seed in ([expected_seeds[0]] if smoke else list(range(16))+list(BOUNDARIES)):
                inspect_seed(seed)
            if not smoke and {r['mode'] for r in states.values()} != {0, 1, 2}:
                for seed in range(16, 64):
                    inspect_seed(seed)
                    if {r['mode'] for r in states.values()} == {0, 1, 2}:
                        break
            for seed in expected_seeds:
                inspect_seed(seed)
            selected = expected_seeds[:1] if smoke else expected_seeds
            modes = [states[s]['mode'] for s in expected_seeds]
            row['representative_modes'] = modes
            if sorted(modes) != [0, 1, 2]:
                row['errors'].append('Saved representative seeds must cover all three legal states')
            for sample in row['samples']:
                if sample['mode_tag'] is not None and sample['mode_tag'] != states[sample['seed']]['mode']:
                    row['errors'].append('Saved sample mode tag differs from its evaluated seed: ' + sample['name'])
            row['repeat_cases'] = []
            for seed in dict.fromkeys(selected+([] if smoke else list(BOUNDARIES))):
                actual, record = candidate.capture({'Structure Seed': seed}, 'Resolved State')
                repeated = state_check(record, seed)
                passed = repeated == {key: value for key, value in states[seed].items() if key != 'input_roundtrip'}
                row['repeat_cases'].append({'seed': seed, 'mode': repeated['mode'],
                    'passed': passed and actual.get('Structure Seed') == seed})
            if any(not state['passed'] for state in states.values()):
                row['errors'].append('Sampled signed-int32 seed/state schema failed')
            if any(not repeat['passed'] for repeat in row['repeat_cases']):
                row['errors'].append('Repeated seed did not reproduce the same complete typed State')
            for seed in selected:
                mode = states[seed]['mode']
                outputs = [compare_output(original, candidate, mode, seed, output) for output in OUTPUTS]
                row['representatives'].append({'seed': seed, 'mode': mode,
                    'passed': all(output['passed'] for output in outputs), 'outputs': outputs})
            if any(not case['passed'] for case in row['representatives']):
                row['errors'].append('Seeded representative differs from the accepted deterministic mode')
    row['passed'] = not row['errors'] and len(row['representatives']) == (1 if smoke else 3)
    return row, first_state


def baseline_evidence():
    """Read only the three relevant acceptance receipts and their byte bindings."""
    import bpy
    docs, records = [], []
    for folder, name in (('batch3-pilot', 'validation-v2.json'),
                         ('batch3-tower', 'validation-v5.json'),
                         ('batch3-families', 'validation-v2.json')):
        evidence_path = ROOT/'Data/261006-PCG/reports'/folder/'evidence-v1.json'
        path = evidence_path.parent/name
        evidence = read_json(evidence_path)
        bindings = evidence.get('records', evidence.get('reports', []))
        binding = next((r for r in bindings
                        if r['path'] == path.relative_to(ROOT).as_posix()), None)
        if evidence.get('passed') is not True or binding is None or not verify_file(binding):
            raise ValueError('Prior finite-state QA lacks intact evidence binding: ' + folder)
        document = read_json(path)
        if document.get('passed') is not True:
            raise ValueError('Prior finite-state QA did not pass: ' + folder)
        blender = {'version': bpy.app.version_string,
                   'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
        if document.get('blender') != blender:
            raise ValueError('Prior finite-state QA uses a different Blender build: ' + folder)
        visual_name = 'visual-v1.json' if folder == 'batch3-pilot' else 'visual-review-v1.json'
        visual_path = path.parent/visual_name
        visual_binding = next((r for r in bindings
                               if r['path'] == visual_path.relative_to(ROOT).as_posix()), None)
        if visual_binding is None or not verify_file(visual_binding):
            raise ValueError('Prior visual receipt lacks intact evidence binding: ' + folder)
        visual = read_json(visual_path)
        if visual.get('passed') is not True or visual.get('candidate') != document.get('candidate'):
            raise ValueError('Prior visual receipt is not accepted for the deterministic candidate: ' + folder)
        docs.append(document)
        records.append({'quality_report': binding, 'visual_receipt': visual_binding,
                        'evidence': file_record(evidence_path), 'blender': blender})
    if (docs[2]['candidate']['sha256'] != SOURCE_SHA
            or docs[2]['source']['sha256'] != docs[1]['candidate']['sha256']
            or docs[1]['source']['sha256'] != docs[0]['candidate']['sha256']
            or docs[1].get('retained', {}).get('passed') is not True
            or docs[2].get('retained', {}).get('passed') is not True):
        raise ValueError('Accepted deterministic quality chain does not reach the locked source')
    return {'passed': True, 'records': records,
        'scope': 'Accepted 18 finite-state geometry/upper-invariance and visual baseline; retained dependency chain plus new exact eight-output equivalence. No topology/ray/visual matrix rerun.'}


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--source', default=SOURCE)
    parser.add_argument('--report', required=True)
    parser.add_argument('--scope', choices=('all', *FAMILIES), default='all')
    parser.add_argument('--mode', choices=('smoke', 'full'), default='full')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Use an independent factory-startup Blender process')
    source, candidate = (resolve_project_path(value, ROOT) for value in (args.source, args.candidate))
    if source == candidate or not candidate.is_file() or candidate.suffix.lower() != '.blend':
        raise ValueError('Candidate must be a separate existing .blend file')
    source_before, before = file_record(source), file_record(candidate)
    if source_before['sha256'] != SOURCE_SHA:
        raise ValueError('Source must match the accepted six-family deterministic bytes')
    report_path = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-seeds',
                              protected=(candidate, source, Path(__file__)))
    report = {'schema': 'pcg.batch3-structure-seed-independent-qa/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'mode': args.mode, 'scope': args.scope,
        'candidate': before, 'source': source_before, 'reader': file_record(Path(__file__)),
        'families': [], 'errors': [], 'passed': False,
        'dependencies': [file_record(SCRIPTS/path) for path in (
            'pcg/core/io.py', 'pcg/core/paths.py', 'pcg/core/mesh.py', 'pcg/core/rna.py',
            'pcg/core/signatures.py', 'pcg/qa/tower_pilot_validate.py',
            'pcg/qa/ground_pilot_validate.py', 'pcg/qa/study_validate.py',
            'pcg/qa/quality.py', 'pcg/qa/release_validate.py', 'pcg/registry/runtime_v2.py')],
        'limitations': ['Fixed accepted dimensions and three complete base states per family; no new shape or material family certified.',
            'Full checks seeds 0..15, extends toward 63 only for state coverage, and three signed-int32 boundary seeds; not exhaustive over all int32 values.',
            'Only three representative seeds per family receive eight-output equivalence; other seeds receive typed State checks.',
            'Smoke covers one family representative; it is not all-state/all-family acceptance.',
            'Upper invariance and spatial quality reuse byte-bound accepted finite states after dependency preservation and output equivalence.',
            'No Surface Seed interaction, arbitrary dimensions or production registration certified.',
            'This independent reader imports no generator and never saves a blend.']}
    started = time.perf_counter()
    try:
        report['baseline_reuse'] = baseline_evidence()
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
        retained_before = retained_snapshot()
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
        retained_after = retained_snapshot(retained_before)
        report['retained'] = {'passed': retained_before == retained_after,
            'source_sha256': record_hash(retained_before), 'candidate_sha256': record_hash(retained_after),
            'source': retained_before, 'candidate': retained_after}
        if not report['retained']['passed']:
            report['errors'].append('A fixed reference, deterministic sample, dependency or old scene membership changed')
        report['blender'] = {'version': bpy.app.version_string,
                            'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
        if TEXT not in bpy.data.texts:
            raise ValueError('Missing saved Structure Seed contract: ' + TEXT)
        document = json.loads(bpy.data.texts[TEXT].as_string())
        families = validate_document(document, args.mode, args.scope)
        report['contract_sha256'] = record_hash(document)
        controls_pending = args.mode == 'full'
        for family in families:
            row, control_input = inspect_family(family, smoke=args.mode == 'smoke')
            report['families'].append(row)
            if controls_pending and control_input is not None:
                record, seed = control_input
                report['reader_controls'] = reader_controls(document, record, seed)
                controls_pending = False
                if not report['reader_controls']['passed']:
                    report['errors'].append('Focused State/contract reader controls failed')
            print('__SEED_FAMILY_READER__', {'id': row['id'], 'passed': row['passed'], 'errors': row['errors']}, flush=True)
        if any(not family['passed'] for family in report['families']):
            report['errors'].append('One or more seeded-family wrappers failed')
        report['passed'] = not report['errors'] and bool(report['families'])
    except Exception as exc:
        report['errors'].append(type(exc).__name__ + ': ' + str(exc))
    after, source_after = file_record(candidate), file_record(source)
    report.update(candidate_after=after, source_after=source_after,
        candidate_bytes_unchanged=before == after, source_bytes_unchanged=source_before == source_after,
        elapsed_seconds=time.perf_counter()-started, saved_blend=False)
    report['passed'] = report['passed'] and report['candidate_bytes_unchanged'] and report['source_bytes_unchanged']
    write_json(report_path, report)
    print('__SEED_PILOT_QA__', {'passed': report['passed'], 'families': len(report['families']),
                              'errors': report['errors']}, flush=True)
    if not report['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
