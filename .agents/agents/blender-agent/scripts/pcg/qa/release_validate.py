"""Read a saved release against accepted step-5 captures, without generators.

Full mode reuses the accepted expected records and evaluates only the new file.
Smoke mode is a saved-file confirmation, never a replacement for full acceptance.
No blend is saved. Shader inventory is bounded evidence, not a general renderer
equivalence proof. Geometry quality debts recorded by step 5 remain debts.
"""
import argparse
import math
from datetime import datetime, timezone
from pathlib import Path
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, verify_file, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.mesh import Probe, mesh_record, named_attributes
from pcg.core.rna import interface_inventory, simple
from pcg.registry.runtime_v2 import OUTPUTS

ROOT = project_root()
ACCEPTED = 'Data/261006-PCG/reports/refactor-step5/package-validation-v1.json'
EVIDENCE = 'Data/261006-PCG/reports/refactor-step5/step5-evidence.json'


def select_cases(document, scope, mode):
    """Reject incomplete expectations before launching any evaluation."""
    if document.get('schema') != 'pcg.modular-package-independent-qa/v1' or document.get('passed') is not True:
        raise ValueError('Expected passed independent package QA')
    package = document.get('candidates', {}).get(scope)
    if not package or package.get('case_count') != 152:
        raise ValueError('Expected complete 152-case accepted package')
    cases = package.get('fixtures', [])
    if len(cases) != 152 or len({case.get('id') for case in cases}) != 152:
        raise ValueError('Incomplete or duplicate accepted cases')
    for case in cases:
        if not all(key in case for key in ('id', 'recipe_id', 'route', 'actual_parameters', 'outputs')):
            raise ValueError('Missing case identity or typed parameters')
        if set(case['outputs']) != set(OUTPUTS):
            raise ValueError('Missing accepted output: ' + case['id'])
        for name, output in case['outputs'].items():
            expected = output.get('candidate', {})
            if not all(key in expected for key in ('record', 'all_legacy_attributes_sha256', 'legacy_attribute_schema')):
                raise ValueError('Missing accepted capture: ' + case['id'] + '/' + name)
            if not all(key in expected['record'] for key in ('geometry_sha256', 'nonmaterial_sha256',
                    'semantic_sha256', 'core_semantic_sha256', 'finite', 'materials_valid', 'material_slots')):
                raise ValueError('Incomplete accepted fingerprints')
    if mode == 'full':
        return cases
    if mode != 'smoke':
        raise ValueError('Unknown validation mode')
    defaults = [case for case in cases if case['id'].endswith('/default')]
    if len(defaults) != 12 or {case['recipe_id'] for case in defaults} != set(range(12)):
        raise ValueError('Expected one default per stable recipe')
    return defaults


def replay_parameters(parameters, data=None):
    """Decode accepted RNA ID references without changing their recorded identity.

    ``simple`` stores ID inputs as exactly {datablock: name, type: RNA type}.
    Replaying that JSON dictionary as a socket value is invalid: resolve it in
    the newly opened candidate and require the exact same serialized identity.
    Missing, renamed, malformed or differently typed IDs fail before evaluation.
    ``data`` permits offline negative controls without importing Blender.
    """
    if not isinstance(parameters, dict):
        raise ValueError('Expected a complete parameter mapping')
    collections = {'Object': 'objects', 'Material': 'materials'}

    def decode(value):
        nonlocal data
        if isinstance(value, dict):
            if set(value) != {'datablock', 'type'} or value.get('type') not in collections:
                raise ValueError('Unsupported or malformed serialized RNA ID: ' + repr(value))
            name = value['datablock']
            if not isinstance(name, str) or not name:
                raise ValueError('Serialized RNA ID requires a nonempty name')
            if data is None:
                import bpy
                data = bpy.data
            target = getattr(data, collections[value['type']]).get(name)
            if target is None or differences(value, simple(target)):
                raise ValueError('Missing or differently typed RNA ID: ' + repr(value))
            return target
        if isinstance(value, list):
            return [decode(item) for item in value]
        if value is None or type(value) in (bool, int, float, str):
            return value
        raise ValueError('Unsupported accepted parameter type: ' + type(value).__name__)

    return {name: decode(value) for name, value in parameters.items()}


def capture(probe, parameters, output):
    import bpy
    probe.route(output)
    actual = probe.assign(replay_parameters(parameters))
    graph, evaluated = probe.evaluate()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    try:
        attributes = named_attributes(mesh)
        legacy = {name: value for name, value in attributes.items() if not name.startswith('pcg_core_')}
        row = {'record': mesh_record(mesh), 'all_legacy_attributes_sha256': record_hash(legacy),
            'legacy_attribute_schema': {name: {key: value for key, value in attr.items() if key != 'values'}
                                        for name, attr in legacy.items()}}
        if output in ('Hosts', 'Resolved State'):
            row['core_recipe_ids'] = sorted(set(attributes.get('pcg_core_recipe_id', {}).get('values', [])))
            row['core_schema_versions'] = sorted(set(attributes.get('pcg_core_schema_version', {}).get('values', [])))
        if len(mesh.vertices) == 1 and not mesh.polygons:
            row['singleton_attributes'] = attributes
        return actual, row
    finally:
        bpy.data.meshes.remove(mesh)


def differences(expected, actual, prefix=''):
    """Exact recursive comparator, including missing keys and new attributes."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        result = []
        for key in sorted(set(expected) | set(actual)):
            label = prefix + '/' + key if prefix else key
            if key not in expected or key not in actual:
                result.append(label)
            else:
                result.extend(differences(expected[key], actual[key], label))
        return result
    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            return [prefix or '<length>']
        return [item for index, (left, right) in enumerate(zip(expected, actual))
                for item in differences(left, right, prefix + '/' + str(index))]
    # Python equality conflates bool/int/float; typed GN parameters must not.
    equal = type(expected) is type(actual) and expected == actual
    if isinstance(expected, float):
        equal = equal and math.isfinite(expected) and math.isfinite(actual)
    return [] if equal else [prefix or '<value>']


def scalar_rna(value):
    """Writable scalar/array node settings; pointers represented by ID names."""
    result = {}
    for prop in value.bl_rna.properties:
        key = prop.identifier
        if key in {'rna_type', 'name', 'label', 'location', 'width', 'height', 'dimensions', 'select', 'parent'}:
            continue
        if prop.type in {'BOOLEAN', 'INT', 'FLOAT', 'STRING', 'ENUM'} and not prop.is_readonly:
            result[key] = simple(getattr(value, key))
        elif prop.type == 'POINTER':
            target = getattr(value, key)
            if target is not None and hasattr(target, 'name'):
                result[key] = {'name': target.name, 'rna': target.bl_rna.identifier}
    return result


def shader_record(tree):
    nodes = []
    for node in tree.nodes:
        row = {'name': node.name, 'type': node.bl_idname, 'properties': scalar_rna(node),
               'inputs': [{'name': socket.name, 'identifier': socket.identifier,
                           'default': simple(socket.default_value) if hasattr(socket, 'default_value') else None}
                          for socket in node.inputs]}
        if hasattr(node, 'color_ramp'):
            ramp = node.color_ramp
            row['ramp'] = {'properties': scalar_rna(ramp), 'elements':
                           [[item.position, list(item.color)] for item in ramp.elements]}
        if hasattr(node, 'mapping') and hasattr(node.mapping, 'curves'):
            row['curves'] = {'properties': scalar_rna(node.mapping), 'curves':
                [[{'location': list(point.location), 'handle_type': point.handle_type}
                  for point in curve.points] for curve in node.mapping.curves]}
        nodes.append(row)
    return {'nodes': sorted(nodes, key=lambda row: row['name']),
            'links': sorted((link.from_node.name, link.from_socket.identifier,
                             link.to_node.name, link.to_socket.identifier) for link in tree.links)}


def material_inventory(names):
    """Observe used material settings and recursive shader groups/images."""
    import bpy
    materials, trees, images = {}, {}, {}
    pending = []
    for name in sorted(names):
        material = bpy.data.materials.get(name)
        if material is None:
            raise ValueError('Missing expected material: ' + name)
        materials[name] = scalar_rna(material)
        if material.use_nodes:
            if material.node_tree is None:
                raise ValueError('Material has no node tree: ' + name)
            pending.append(material.node_tree)
    while pending:
        tree = pending.pop()
        if tree.name in trees:
            continue
        trees[tree.name] = shader_record(tree)
        for node in tree.nodes:
            if getattr(node, 'node_tree', None) is not None:
                pending.append(node.node_tree)
            image = getattr(node, 'image', None)
            if image is not None and image.name not in images:
                # Pixel hash includes loaded/generated/packed content, outside timings.
                from array import array
                pixels = array('f', [0.0]) * len(image.pixels)
                if pixels:
                    image.pixels.foreach_get(pixels)
                import hashlib
                images[image.name] = {'properties': scalar_rna(image), 'size': list(image.size),
                                      'pixels_sha256': hashlib.sha256(pixels.tobytes()).hexdigest()}
    return {'materials': materials, 'shader_trees': trees, 'images': images}


def scene_inventory():
    import bpy
    return [{'name': scene.name, 'objects': len(scene.objects), 'camera': scene.camera.name if scene.camera else None}
            for scene in sorted(bpy.data.scenes, key=lambda scene: scene.name)]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--mode', choices=('full', 'smoke'), default='full')
    parser.add_argument('--expected-scope', choices=('release', 'batch1-study', 'batch2-study'), default='release')
    parser.add_argument('--expected-report', default=ACCEPTED)
    parser.add_argument('--acceptance-evidence', default=EVIDENCE)
    args = parser.parse_args(argv if argv is not None else sys.argv[sys.argv.index('--') + 1:])
    import bpy
    if bpy.data.filepath:
        raise ValueError('Use a separate factory-startup process')
    candidate = resolve_project_path(args.candidate, ROOT)
    expected_path = resolve_project_path(args.expected_report, ROOT)
    evidence_path = resolve_project_path(args.acceptance_evidence, ROOT)
    evidence = read_json(evidence_path)
    accepted_record = next((row for row in evidence['records'] if row['path'] == expected_path.relative_to(ROOT).as_posix()), None)
    if evidence.get('passed') is not True or accepted_record is None or not verify_file(accepted_record):
        raise ValueError('Expected QA lacks an intact acceptance binding')
    expected = read_json(expected_path)
    cases = select_cases(expected, args.expected_scope, args.mode)
    package = expected['candidates'][args.expected_scope]
    accepted_path = ROOT / package['candidate']['path']
    if not verify_file(package['candidate']):
        raise ValueError('Accepted comparison file changed')
    report = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/refactor-step6',
                         protected=(candidate, accepted_path, expected_path, evidence_path))
    before = [file_record(path) for path in dict.fromkeys((candidate, accepted_path))]
    material_names = {name for case in expected['candidates'][args.expected_scope]['fixtures']
                      for output in case['outputs'].values()
                      for name in output['candidate']['record']['material_slots'] if name is not None}
    bpy.ops.wm.open_mainfile(filepath=str(accepted_path), load_ui=False)
    old_materials = material_inventory(material_names)
    bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
    saved_scenes = scene_inventory()
    # Validate all stored pointer identities before the numerical matrix starts.
    # This also covers forced-native fixtures even when public fixtures lead.
    for case in cases:
        replay_parameters(case['actual_parameters'])
    new_materials = material_inventory(material_names)
    material_differences = differences(old_materials, new_materials)
    failures = [{'case': '<materials>', 'differences': material_differences}] if material_differences else []
    captures, outputs_count, elapsed = [], 0, time.perf_counter()
    grouped = {}
    for case in cases:
        grouped.setdefault(case['route'], []).append(case)
    for route, group in grouped.items():
        tree = bpy.data.node_groups.get(route)
        if tree is None:
            failures.append({'route': route, 'error': 'missing saved node group'})
            continue
        with Probe(tree) as probe:
            cache = {}
            for case in group:
                key = record_hash(case['actual_parameters'])
                if key not in cache:
                    cache[key] = {name: capture(probe, case['actual_parameters'], name) for name in OUTPUTS}
                digest = {}
                for name, (actual, row) in cache[key].items():
                    diff = differences(case['outputs'][name]['candidate'], row)
                    if differences(case['actual_parameters'], actual):
                        diff.append('typed_actual_parameters')
                    if diff:
                        failures.append({'case': case['id'], 'output': name, 'differences': diff})
                    digest[name] = record_hash(row)
                    outputs_count += 1
                captures.append({'case': case['id'], 'outputs_sha256': record_hash(digest)})
                print('__RELEASE_QA_CASE__', case['id'], flush=True)
    after = [file_record(ROOT / row['path']) for row in before]
    if before != after:
        failures.append({'case': '<files>', 'error': 'protected bytes changed'})
    write_json(report, {'schema': 'pcg.release-qa/v1', 'checked_utc': datetime.now(timezone.utc).isoformat(),
        'passed': not failures, 'mode': args.mode, 'expected_scope': args.expected_scope,
        'candidate': before[0], 'accepted_qa': file_record(expected_path),
        'acceptance_evidence': file_record(evidence_path), 'accepted_file': package['candidate'],
        'expected_package': args.expected_scope, 'case_count': len(captures), 'output_comparisons': outputs_count,
        'material_dependencies_equal': not material_differences,
        'capture_matrix_sha256': record_hash(captures), 'seconds': time.perf_counter() - elapsed,
        'failures': failures, 'failure_count': len(failures), 'scenes': saved_scenes,
        'material_inventory_sha256': record_hash(new_materials),
        'material_count': len(new_materials['materials']), 'shader_tree_count': len(new_materials['shader_trees']),
        'master_interface': interface_inventory(bpy.data.node_groups['PCG_Building_Modular_v2']),
        'protected_before': before, 'protected_after': after, 'saved_blend': False,
        'reader': file_record(__file__),
        'dependencies': [file_record(SCRIPTS / 'pcg/core' / (name + '.py')) for name in ('io', 'paths', 'mesh', 'rna')],
        'inherited_debt': expected['inherited_debt'],
        'scope': 'Exact saved outputs, all legacy attributes and separate core semantics. Expected 152-case captures are reused, never generated by current code. Material scalar RNA, sockets, links, ramps, curves, recursive shader groups and image pixels are compared; not a universal asset/driver equivalence certificate. Full evaluates 152 cases; smoke checks twelve defaults only. No topology debt repair, new visual certification or speed claim.'})
    if failures:
        raise RuntimeError('Release QA failed: ' + str(len(failures)))


if __name__ == '__main__':
    main()
