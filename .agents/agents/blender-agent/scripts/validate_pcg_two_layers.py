"""Read-only audit of the restored first-batch surface/structure public wrapper.

Run in a fresh saved-file Blender process. The finite probes evaluate the actual
nine-input wrapper, restore every modifier value and never save the blend. This
does not re-certify every historical manual mode or arbitrary parameter range.
"""
import argparse
from array import array
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_building_pcg import ROOT, PCG_ROOT
from compact_pcg_parameters import geometry_signature, tree_signature
import pcg_structure_core as core
from validate_building_pcg import (
    audit_node_trees, interface_sockets, modifier_value,
    modifier_uses_attribute, refresh,
)
from validate_pcg_structures import Router, point_records, read_mesh, topology
from validate_pcg_variation import _geometry_hash

MASTER = 'PCG_Building_TwoLayers'
ENGINE = 'PCG_Building_Structures'
INPUTS = ('Building Type', 'Width', 'Depth', 'Floors', 'Floor Height',
          'Roof Height', 'Units', 'Surface Seed', 'Structure Seed')
MAPPING = dict(zip(INPUTS, ('Profile', 'Width', 'Depth', 'Floors',
                          'Floor Height', 'Roof Height', 'Units',
                          'Seed', 'Structure Seed')))
SEEDS = (0, 1, 7, 19, 41, 73, 99)
HIDDEN = {'Details': True, 'Wing': True, 'Variation': True,
          'Structure Variation': True, 'Wing Mode': 1}
HIDDEN.update({name: 0 for name, *_ in core.STRUCTURE_INPUTS
               if name.endswith('Mode') and name != 'Wing Mode'})


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def record_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def comparison_snapshot(scene):
    """Stable snapshot shared with the builder; only original matrix fixtures."""
    result = []
    for obj in sorted(scene.objects, key=lambda item: item.name):
        if not obj.name.startswith('PCGS_Matrix_') or obj.type != 'MESH':
            continue
        modifiers = []
        for mod in obj.modifiers:
            if mod.type == 'NODES':
                modifiers.append(dict(name=mod.name, group=mod.node_group.name,
                                      parameters={name: modifier_value(mod, socket)
                                                  for name, socket in
                                                  interface_sockets(mod.node_group).items()}))
        result.append(dict(object=obj.name, modifiers=modifiers,
                           location=list(obj.location), rotation=list(obj.rotation_euler),
                           scale=list(obj.scale)))
    return result


class Checks:
    def __init__(self):
        self.tests = []

    def check(self, name, passed, evidence=None):
        self.tests.append(dict(name=name, passed=bool(passed), evidence=evidence))
        if not passed:
            print('__PCG_TWO_LAYER_FAIL__ ' + name, flush=True)


def mesh_record(mesh, audited=False, single=False):
    # Exact visual fingerprint includes coordinates, topology and materials.
    # The legacy topology helper separately reports closed/outward components.
    used = sorted(set(p.material_index for p in mesh.polygons))
    result = dict(vertices=len(mesh.vertices), edges=len(mesh.edges),
                  faces=len(mesh.polygons),
                  shape_sha256=_geometry_hash(mesh),
                  material_slots=[m.name if m else None for m in mesh.materials],
                  used_material_indices=used,
                  used_materials_valid=bool(mesh.polygons) and all(
                      0 <= index < len(mesh.materials)
                      and mesh.materials[index] is not None for index in used))
    # Surface palette selection may recolor the body/supports. Preserve the
    # stronger exact coordinate/topology/smoothing checks while separating
    # material assignments, so palette changes cannot count as shape changes.
    nonmaterial = hashlib.sha256()
    nonmaterial.update(json.dumps((len(mesh.vertices), len(mesh.edges),
                                   len(mesh.polygons))).encode('ascii'))
    for collection, field, count, kind in (
            (mesh.vertices, 'co', len(mesh.vertices) * 3, 'f'),
            (mesh.edges, 'vertices', len(mesh.edges) * 2, 'i'),
            (mesh.polygons, 'loop_start', len(mesh.polygons), 'i'),
            (mesh.polygons, 'loop_total', len(mesh.polygons), 'i'),
            (mesh.loops, 'vertex_index', len(mesh.loops), 'i'),
            (mesh.polygons, 'use_smooth', len(mesh.polygons), 'b')):
        values = array(kind, [0]) * count
        if count:
            collection.foreach_get(field, values)
        nonmaterial.update(values.tobytes())
    result['nonmaterial_sha256'] = nonmaterial.hexdigest()
    assigned = array('i', [0]) * len(mesh.polygons)
    if mesh.polygons:
        mesh.polygons.foreach_get('material_index', assigned)
    materials = hashlib.sha256(assigned.tobytes())
    materials.update(json.dumps(result['material_slots'], ensure_ascii=False).encode('utf-8'))
    result['material_assignment_sha256'] = materials.hexdigest()
    if mesh.vertices:
        result['bounds'] = [[min(float(v.co[k]) for v in mesh.vertices) for k in range(3)],
                            [max(float(v.co[k]) for v in mesh.vertices) for k in range(3)]]
    if audited:
        result['topology'] = topology(mesh, single=single)
    return result


def frame_state(record):
    return {key: value for key, value in record.items() if key.startswith('frame_')}


def verify(build, checks):
    tree = bpy.data.node_groups[MASTER]
    engine = bpy.data.node_groups[ENGINE]
    sockets = interface_sockets(tree)
    checks.check('public/nine_basic_and_two_seed_inputs', tuple(sockets) == INPUTS,
                 list(sockets))
    outputs = [s.name for s in tree.interface.items_tree
               if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT']
    checks.check('public/eight_semantic_outputs', outputs == list(core.OUTPUTS), outputs)
    checks.check('public/no_frame_seed_or_frame_engine',
                 not any('Frame' in name for name in sockets)
                 and not any(t.name.startswith('PCG_Building_Frames')
                             for t in bpy.data.node_groups))
    checks.check('public/modifier_group', tree.is_modifier)
    graph, errors = audit_node_trees(tree)
    checks.check('public/valid_reachable_graph', not errors, dict(errors=errors, graph=graph))
    rule_nodes = [node for node in tree.nodes
                  if node.type == 'GROUP' and node.node_tree == engine]
    checks.check('public/single_unchanged_structure_engine', len(rule_nodes) == 1,
                 [n.name for n in rule_nodes])
    if build.get('engine_tree_signature'):
        checks.check('public/engine_matches_restored_baseline',
                     tree_signature(engine) == build['engine_tree_signature'])
    if len(rule_nodes) == 1:
        rules = rule_nodes[0]
        for public, private in MAPPING.items():
            links = list(rules.inputs[private].links)
            checks.check('mapping/' + public, len(links) == 1
                         and links[0].from_node.type == 'GROUP_INPUT'
                         and links[0].from_socket.name == public)
        for name, value in HIDDEN.items():
            socket = rules.inputs[name]
            checks.check('hidden/' + name, not socket.is_linked
                         and socket.default_value == value, socket.default_value)
        for output in core.OUTPUTS:
            out = next(n for n in tree.nodes if n.type == 'GROUP_OUTPUT'
                       and n.is_active_output)
            links = list(out.inputs[output].links)
            checks.check('output/' + output, len(links) == 1
                         and links[0].from_node == rules
                         and links[0].from_socket.name == output)

    scene = bpy.data.scenes['PCG_Structure_Lab']
    checks.check('scene/default_structure_lab', bpy.context.scene.name == scene.name)
    bpy.context.window.scene = scene
    lab_objects = [o for o in scene.objects if o.name.startswith('PCGS_')
                   and o.type == 'MESH' and o.modifiers.get('PCG Structures')]
    checks.check('scene/six_live_default_samples', len(lab_objects) == 6,
                 [o.name for o in lab_objects])
    comparison = build.get('comparison', {})
    other = bpy.data.scenes['PCG_Structure_Comparison']
    matrix = comparison_snapshot(other)
    checks.check('comparison/54_original_live_samples', len(matrix) == 54)
    checks.check('comparison/original_engine',
                 all(len(row['modifiers']) == 1 and
                     row['modifiers'][0]['group'] == ENGINE for row in matrix))
    if comparison.get('snapshot') is not None:
        checks.check('comparison/exact_objects_and_parameters',
                     matrix == comparison['snapshot'])
    expected_hash = comparison.get('snapshot_sha256')
    checks.check('comparison/snapshot_hash_present', bool(expected_hash))
    if expected_hash:
        checks.check('comparison/exact_parameter_snapshot_hash',
                     record_hash(matrix) == expected_hash,
                     dict(actual=record_hash(matrix), expected=expected_hash))

    router = Router(tree)
    samples = []
    try:
        for sample in build['samples']:
            obj = scene.objects[sample['object']]
            mod = obj.modifiers['PCG Structures']
            params = sample['parameters']
            pid = int(params['Building Type'])
            prefix = str(pid) + '/' + obj.name
            checks.check(prefix + '/wrapper_active', mod.node_group == tree)
            checks.check(prefix + '/nine_saved_values',
                         set(params) == set(INPUTS)
                         and all(modifier_value(mod, sockets[name]) == value
                                 for name, value in params.items()))
            checks.check(prefix + '/constant_inputs',
                         all(not modifier_uses_attribute(mod, s) for s in sockets.values()))

            def capture(output, values, audit=False):
                with router.use(obj, mod, output, values):
                    signature = geometry_signature(obj, refresh(obj))
                    mesh = read_mesh(obj)
                    try:
                        record = mesh_record(mesh, audited=audit,
                                             single=output == 'Body Shell')
                        record['geometry'] = signature
                        if output in ('Hosts', 'Resolved State'):
                            record['points'] = point_records(mesh)
                            record['contract_sha256'] = record_hash(record['points'])
                        return record
                    finally:
                        bpy.data.meshes.remove(mesh)

            def audit_case(name, data):
                audit = data['topology']
                checks.check(name + '/closed_outward_nondegenerate', not audit['errors'],
                             dict(errors=audit['errors'], vertices=audit['vertices'],
                                  faces=audit['faces'],
                                  components=len(audit['components']),
                                  min_volume=min((r['volume'] for r in audit['components']),
                                                 default=None)))
                checks.check(name + '/valid_used_materials', data['used_materials_valid'],
                             dict(slots=data['material_slots'],
                                  used=data['used_material_indices']))

            def state_case(name, data):
                points = data['points']
                legal = len(points) == 1 and bool(points[0].get('pcg_valid'))
                checks.check(name + '/valid_resolved_candidate', legal, points)
                return points[0] if len(points) == 1 else {}

            baseline = {output: capture(output, params, audit=True)
                        for output in ('Geometry', 'Body Shell',
                                       'Essential Structure', 'Surface')}
            baseline.update({output: capture(output, params)
                             for output in ('Shell', 'Details', 'Hosts', 'Resolved State')})
            for output in ('Geometry', 'Body Shell', 'Essential Structure', 'Surface'):
                audit_case(prefix + '/default/' + output, baseline[output])
            checks.check(prefix + '/restored_baseline_exact_geometry',
                         baseline['Geometry']['geometry'] == sample['baseline_geometry'],
                         dict(actual=baseline['Geometry']['geometry'],
                              expected=sample['baseline_geometry']))
            if sample.get('baseline_outputs'):
                for output in core.OUTPUTS:
                    expected = sample['baseline_outputs'][output]
                    checks.check(prefix + '/restored_output_exact/' + output,
                                 baseline[output]['geometry'] == {
                                     key: value for key, value in expected.items()
                                     if key != 'point_record_sha256'})
                    if output in ('Hosts', 'Resolved State'):
                        checks.check(prefix + '/restored_contract_exact/' + output,
                                     baseline[output]['contract_sha256']
                                     == expected['point_record_sha256'])
            initial = state_case(prefix + '/default', baseline['Resolved State'])
            initial_frame = frame_state(initial)
            checks.check(prefix + '/explicit_frame_state', bool(initial_frame), initial_frame)
            hosts = baseline['Hosts']['points']
            host_ids = [h.get('host_id') for h in hosts]
            checks.check(prefix + '/default/host_ids_unique', bool(host_ids)
                         and None not in host_ids and len(host_ids) == len(set(host_ids)))
            checks.check(prefix + '/default/host_positions_actual', all(
                h.get('position') == h['point_position'] for h in hosts))
            checks.check(prefix + '/default/host_positive_dimensions', all(
                'nominal_size' in h and all(math.isfinite(c) and c > 0
                                           for c in h['nominal_size']) for h in hosts))

            seed_cases = {}
            for layer in ('Surface Seed', 'Structure Seed'):
                cases = []
                for seed in SEEDS:
                    varied = dict(params, **{layer: seed})
                    tag = prefix + '/' + layer + '-' + str(seed)
                    data = capture('Geometry', varied, audit=True)
                    audit_case(tag, data)
                    state = state_case(tag, capture('Resolved State', varied))
                    case = dict(seed=seed, parameters=varied,
                                candidate_id=state.get('candidate_id'),
                                geometry_sha256=data['geometry']['geometry_sha256'],
                                shape_sha256=data['topology']['geometry_sha256'],
                                geometry=data['geometry'], resolved_state=state,
                                bounds=data.get('bounds'))
                    if layer == 'Surface Seed':
                        for stable in ('Body Shell', 'Essential Structure', 'Hosts'):
                            actual = capture(stable, varied)
                            key = ('contract_sha256' if stable == 'Hosts' else 'shape_sha256')
                            evidence = dict(actual=actual[key], baseline=baseline[stable][key])
                            if stable != 'Hosts':
                                evidence.update(
                                    exact_nonmaterial_equal=actual['nonmaterial_sha256']
                                    == baseline[stable]['nonmaterial_sha256'],
                                    material_assignment_changed=actual['material_assignment_sha256']
                                    != baseline[stable]['material_assignment_sha256'],
                                    full_fingerprint_changed=actual['geometry']
                                    != baseline[stable]['geometry'])
                            checks.check(tag + '/preserves_' + stable,
                                         actual[key] == baseline[stable][key]
                                         and (stable == 'Hosts' or evidence['exact_nonmaterial_equal']),
                                         evidence)
                        checks.check(tag + '/preserves_structure_candidate',
                                     state.get('candidate_id') == initial.get('candidate_id'))
                    else:
                        checks.check(tag + '/preserves_frame_domain',
                                     frame_state(state) == initial_frame,
                                     frame_state(state))
                    cases.append(case)
                unique = len({case['shape_sha256'] for case in cases})
                checks.check(prefix + '/' + layer + '/real_geometry_variation', unique > 1,
                             dict(unique=unique, seeds=list(SEEDS)))
                if layer == 'Structure Seed':
                    categories = {case['candidate_id'] for case in cases}
                    checks.check(prefix + '/structure/multiple_legal_candidates',
                                 len(categories) > 1, sorted(categories))
                seed_cases[layer] = cases
                # A nondefault switch followed by the default is deterministic.
                restored = capture('Geometry', params)
                restored_state = capture('Resolved State', params)
                checks.check(prefix + '/' + layer + '/seed_restoration_exact',
                             restored['geometry'] == baseline['Geometry']['geometry']
                             and restored_state['points'] == baseline['Resolved State']['points'])

            dimension_cases = []
            dimensions = [('Width', params['Width'] * 1.10),
                          ('Depth', params['Depth'] * 1.10),
                          ('Floors', params['Floors'] - 1 if pid == 2
                           and params['Floors'] >= 2 else params['Floors'] + 1)]
            for key, value in dimensions:
                varied = dict(params, **{key: value})
                tag = prefix + '/basic/' + key
                data = capture('Geometry', varied, audit=True)
                audit_case(tag, data)
                state = state_case(tag, capture('Resolved State', varied))
                frame_key = {'Width': 'frame_width', 'Depth': 'frame_depth',
                             'Floors': 'frame_floors'}[key]
                if pid == 1 and key == 'Floors':
                    checks.check(tag + '/documented_one_storey_clamp',
                                 state.get(frame_key) == initial.get(frame_key) == 1
                                 and data['geometry'] == baseline['Geometry']['geometry'])
                else:
                    checks.check(tag + '/actual_domain_and_geometry_response',
                                 state.get(frame_key) != initial.get(frame_key)
                                 and data['geometry'] != baseline['Geometry']['geometry'],
                                 dict(frame_before=initial.get(frame_key),
                                      frame_after=state.get(frame_key)))
                dimension_cases.append(dict(parameter=key, value=value,
                                            geometry=data['geometry'],
                                            resolved_state=state))
            checks.check(prefix + '/parameters_restored', all(
                modifier_value(mod, sockets[name]) == value for name, value in params.items()))
            samples.append(dict(id=pid, object=obj.name, parameters=params,
                                baseline=baseline, seed_cases=seed_cases,
                                dimension_cases=dimension_cases))
            print('__PCG_TWO_LAYER_TYPE__' + json.dumps(
                dict(id=pid, object=obj.name,
                     failed=sum(not r['passed'] for r in checks.tests)),
                ensure_ascii=False), flush=True)
    finally:
        router.close()
    checks.check('scene/matrix_preserved_after_all_probes',
                 comparison_snapshot(other) == matrix)
    return samples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', default='Data/261006-PCG/manifests/261006-PCG.two-layers.build.json')
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    source = Path(bpy.data.filepath).resolve()
    target = (ROOT / args.report).resolve()
    if not bpy.app.background or not source.is_file():
        raise RuntimeError('A fresh saved-file background process is required')
    if target.parent != (PCG_ROOT / 'reports').resolve() or target.exists():
        raise RuntimeError('Provide a NEW report in the package reports directory')
    before = sha(source)
    build_path = (ROOT / args.manifest).resolve()
    build = json.loads(build_path.read_text(encoding='utf-8'))
    checks = Checks()
    report = dict(source=source.relative_to(ROOT).as_posix(), source_sha256=before,
                  manifest=build_path.relative_to(ROOT).as_posix(), manifest_sha256=sha(build_path),
                  checked_at_utc=datetime.now(timezone.utc).isoformat(), saved_blend=False,
                  read_only=True, seed_set=list(SEEDS),
                  coverage='Six first-batch defaults; seven finite seeds independently per surface/structure layer; '
                           'width/depth/floor response within typology support; 54 preserved original comparison fixtures. '
                           'No arbitrary/manual-mode or exhaustive parameter certification.')
    try:
        checks.check('source/exact_candidate_hash', before == build['candidate_sha256'])
        checks.check('source/pre_frame_structure_baseline',
                     build['baseline_sha256'].startswith('60a4'))
        checks.check('source/independent_historical_baseline_bytes',
                     sha(ROOT / build['source']) == build['baseline_sha256'])
        for path, digest in build['protected_hashes'].items():
            checks.check('protected/' + path, sha(ROOT / path) == digest)
        report['samples'] = verify(build, checks)
    except Exception:
        report['exception'] = traceback.format_exc()
        print(report['exception'], flush=True)
        checks.check('audit/no_exception', False, report['exception'])
    checks.check('source/read_only_blend_bytes_unchanged', sha(source) == before)
    checks.check('source/build_receipt_unchanged', sha(build_path) == report['manifest_sha256'])
    report['tests'] = checks.tests
    report['total_checks'] = len(checks.tests)
    report['passed_checks'] = sum(row['passed'] for row in checks.tests)
    report['failures'] = [row for row in checks.tests if not row['passed']]
    report['passed'] = not report['failures']
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCG_TWO_LAYER_VERIFY__' + json.dumps(
        dict(passed=report['passed'], total_checks=report['total_checks'],
             passed_checks=report['passed_checks'], source_sha256=before)), flush=True)
    if not report['passed']:
        raise RuntimeError('Two-layer saved-file audit failed; inspect report')


if __name__ == '__main__':
    main()
