"""Independently read the saved classic British tower's three base states.

No generator is imported and no .blend is saved. Static signatures preserve
the other five references and the accepted apartment; only the new tower is
evaluated. Fixed-size finite probes certify modelling relationships, not loads.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import math
from pathlib import Path
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, record_hash, write_json
from pcg.core.mesh import Probe, named_attributes
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import parameter_inventory
from pcg.core.signatures import asset_record, custom_properties, plain_exact, rna_properties, tree_signature
from pcg.qa.ground_pilot_validate import clip_upper, inspect_interface, state_check
from pcg.qa.release_validate import material_inventory
from pcg.qa.study_validate import inspect_collection, mesh_audit, support_contacts

ROOT = project_root()
GROUP = 'PCG_B3_BR_Tower_Study'
SOURCE = 'Data/261006-PCG/candidates/batch3-pilot/Apartment-Deterministic-v2.blend'
SOURCE_SHA = 'dd9dcb4a124be9c1f2bac4496c4870982bd5c1bf4ea2299261c96e0e925ee059'
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
SOLIDS = ('Geometry', 'Body Shell', 'Essential Structure', 'Surface')
RETAINED = ('B3-BR-H', 'B3-EA-H', 'B3-BR-A', 'B3-EA-A', 'B3-EA-T')
SLOT_X = (-8.8, -4.4, 0.0, 4.4, 8.8)
COLUMN_X = (-11.0, -6.6, -2.2, 2.2, 6.6, 11.0)
COLUMN_Y = -8.25
FRONT_Y = (-8.6, -6.0, -2.4)
UPPER_Z = 5.4001
TOLERANCE = 3e-5


def _object_snapshot(obj):
    record = asset_record(obj)
    # matrix_world is an evaluation cache for inactive scenes. The saved
    # transform channels and parent relation determine the actual placement.
    record.update(matrix_basis=plain_exact(obj.matrix_basis),
                  matrix_parent_inverse=plain_exact(obj.matrix_parent_inverse),
                  parent=obj.parent.name if obj.parent else None,
                  constraints=[rna_properties(item) for item in obj.constraints],
                  instance_type=obj.instance_type,
                  instance_collection=obj.instance_collection.name if obj.instance_collection else None,
                  modifiers=[{'name': mod.name, 'type': mod.type,
                              'node_group': getattr(getattr(mod, 'node_group', None), 'name', None),
                              'inputs': parameter_inventory(mod) if mod.type == 'NODES' and mod.node_group else {}}
                             for mod in obj.modifiers])
    if obj.type in ('FONT', 'CAMERA', 'LIGHT'):
        record['presentation_data'] = rna_properties(obj.data)
    return record


def retained_snapshot():
    """Bounded signatures; UI and the three repacked overview scenes are excluded.

    Raw meshes include material assignments and all non-internal attributes.
    Recursive apartment groups, Object Info assets and used shader dependencies
    are signed without re-evaluating the accepted apartment's state matrix.
    """
    import bpy
    prototypes, material_names = {}, set()
    for identity in RETAINED:
        collections = [coll for coll in bpy.data.collections
                       if coll.get('b3_prototype_id') == identity]
        if len(collections) != 1:
            raise ValueError('Expected one retained prototype collection: ' + identity)
        collection = collections[0]
        objects = sorted(collection.all_objects, key=lambda obj: obj.name)
        payload = {'name': collection.name, 'metadata': custom_properties(collection),
                   'objects': [_object_snapshot(obj) for obj in objects]}
        prototypes[identity] = {'sha256': record_hash(payload), 'objects': [obj.name for obj in objects]}
        material_names.update(mat.name for obj in objects if obj.type == 'MESH'
                              for mat in obj.data.materials if mat is not None)
    apartment = bpy.data.node_groups.get('PCG_B3_BR_Apartment_Study')
    if apartment is None:
        raise ValueError('Accepted apartment group is absent')
    pending, trees, assets = [apartment], {}, {}
    while pending:
        tree = pending.pop()
        if tree.name in trees:
            continue
        trees[tree.name] = tree_signature(tree)
        for node in tree.nodes:
            nested = getattr(node, 'node_tree', None)
            if nested is not None:
                pending.append(nested)
            for socket in node.inputs:
                value = getattr(socket, 'default_value', None)
                if isinstance(value, bpy.types.Object):
                    assets[value.name] = record_hash(_object_snapshot(value))
                    if value.type == 'MESH':
                        material_names.update(mat.name for mat in value.data.materials if mat is not None)
                elif isinstance(value, bpy.types.Material):
                    material_names.add(value.name)
    samples = {obj.name: record_hash(_object_snapshot(obj)) for obj in bpy.data.objects
               if obj.get('b3_pilot') == 'BR-A' or obj.name.startswith('B3_BR_A_')}
    if len([obj for obj in bpy.data.objects if obj.get('b3_pilot') == 'BR-A']) != 3:
        raise ValueError('Expected three retained apartment modifier samples')
    scenes = {scene.name: sorted(obj.name for obj in scene.objects) for scene in bpy.data.scenes
              if scene.name.startswith('B3_BR_A_')}
    return {'prototypes': prototypes,
            'apartment': {'trees': dict(sorted(trees.items())), 'assets': dict(sorted(assets.items())),
                          'samples': dict(sorted(samples.items())), 'scenes': scenes},
            'materials_sha256': record_hash(material_inventory(material_names)),
            'material_names': sorted(material_names)}


def upper_face_record(mesh):
    faces = Counter()
    for polygon in mesh.polygons:
        points = clip_upper([tuple(mesh.vertices[index].co) for index in polygon.vertices], height=UPPER_Z)
        if len(points) < 3:
            continue
        cycle = min(tuple(points[index:] + points[:index]) for index in range(len(points)))
        material = mesh.materials[polygon.material_index] if polygon.material_index < len(mesh.materials) else None
        faces[(cycle, material.name if material else None, bool(polygon.use_smooth))] += 1
    rows = [{'coordinates': coordinates, 'material': material, 'smooth': smooth, 'multiplicity': count}
            for (coordinates, material, smooth), count in sorted(faces.items(), key=lambda item: repr(item[0]))]
    return {'height': UPPER_Z, 'coordinate_rounding_digits': 5,
            'face_count': sum(faces.values()), 'sha256': record_hash(rows)}


def _capture_mesh(probe, mode, output):
    import bpy
    probe.route(output)
    actual = probe.assign({'Base Mode': mode})
    graph, evaluated = probe.evaluate()
    return actual, bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)


def _cast(tree, origin, direction, distance):
    from mathutils import Vector
    hit, normal, face, length = tree.ray_cast(Vector(origin), Vector(direction).normalized(), distance)
    return None if hit is None else {'position': list(hit), 'face': int(face), 'distance': float(length)}


def geometry_probes(mode, tree):
    rows = []
    anchor_y = FRONT_Y[mode] - 0.08
    for slot, x in enumerate(SLOT_X):
        hit = _cast(tree, (x, -10.0, 1.8), (0, 1, 0), 13.0)
        rows.append({'name': 'host_' + str(slot) + '_front_boundary', 'expected_y': anchor_y,
                     'hit': hit, 'passed': hit is not None and abs(hit['position'][1] - anchor_y) <= 0.30})
    clear = _cast(tree, (0, -10.0, 1.8), (0, 1, 0), anchor_y + 9.65)
    rows.append({'name': 'entrance_approach_clear', 'end_y': anchor_y - 0.35,
                 'hit': clear, 'passed': clear is None})
    if mode in (1, 2):
        y = -7.2 if mode == 1 else -4.0
        hit = _cast(tree, (-12.8, y, 1.8), (1, 0, 0), 25.6)
        rows.append({'name': 'actual_front_crossing_clear', 'y': y,
                     'hit': hit, 'passed': hit is None})
    return rows


def host_check(mesh, mode):
    attributes = named_attributes(mesh)
    slots = attributes.get('b3_slot', {})
    valid = attributes.get('b3_host_valid', {})
    errors, rows = [], []
    if len(mesh.vertices) != 5 or mesh.edges or mesh.polygons:
        errors.append('Hosts must be five isolated points')
    values = slots.get('values', [])
    if (slots.get('domain') != 'POINT' or slots.get('data_type') != 'INT'
            or len(values) != len(mesh.vertices) or sorted(values) != list(range(5))):
        errors.append('Hosts require unique integer POINT b3_slot values 0..4')
    else:
        expected_y = FRONT_Y[mode] - 0.08
        for vertex, slot in zip(mesh.vertices, values):
            position = list(vertex.co)
            passed = (all(math.isfinite(float(value)) for value in position)
                      and abs(position[0] - SLOT_X[slot]) <= TOLERANCE
                      and abs(position[1] - expected_y) <= TOLERANCE
                      and abs(position[2]) <= TOLERANCE)
            rows.append({'slot': slot, 'position': position, 'expected_xy': [SLOT_X[slot], expected_y],
                         'entry': slot == 2, 'passed': passed})
        if any(not row['passed'] for row in rows):
            errors.append('Host position does not match the resolved facade')
    if (valid.get('domain') != 'POINT' or valid.get('data_type') != 'BOOLEAN'
            or valid.get('values') != [True] * 5):
        errors.append('Every declared host must carry b3_host_valid=True')
    return {'passed': not errors, 'errors': errors, 'slots': rows, 'attributes': attributes}


def _components(mesh):
    parents = list(range(len(mesh.vertices)))

    def root(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for edge in mesh.edges:
        a, b = (root(index) for index in edge.vertices)
        if a != b:
            parents[b] = a
    components = {}
    for vertex in mesh.vertices:
        components.setdefault(root(vertex.index), {'vertices': [], 'faces': []})['vertices'].append(vertex.index)
    for polygon in mesh.polygons:
        components[root(polygon.vertices[0])]['faces'].append(polygon.index)
    for component in components.values():
        component['bounds'] = [[min(float(mesh.vertices[index].co[k]) for index in component['vertices'])
                                for k in range(3)],
                               [max(float(mesh.vertices[index].co[k]) for index in component['vertices'])
                                for k in range(3)]]
    return list(components.values())


def support_checks(mesh):
    """Component-local cap rays verify each foot/shaft/capital and real soffit.

    The wide slab and rear core cannot substitute for a narrow front column.
    The column chain may penetrate the slab, which is an intentional contact.
    """
    from mathutils.bvhtree import BVHTree
    components = _components(mesh)
    points, trees = [vertex.co for vertex in mesh.vertices], {}

    def tree(component):
        key = tuple(component['faces'])
        if key not in trees:
            trees[key] = BVHTree.FromPolygons(points, [list(mesh.polygons[index].vertices) for index in key],
                                             all_triangles=False)
        return trees[key]

    def covers(component, x, y):
        low, high = component['bounds']
        return low[0] + TOLERANCE < x < high[0] - TOLERANCE and low[1] + TOLERANCE < y < high[1] - TOLERANCE

    rows = []
    for x in COLUMN_X:
        row = {'x': x, 'y': COLUMN_Y, 'segments': [], 'passed': False}
        for label, expected_low, expected_high in (('foot', 0.0, 0.25), ('shaft', 0.25, 5.05),
                                                    ('capital', 5.05, 5.4)):
            candidates = [component for component in components
                          if covers(component, x, COLUMN_Y)
                          and all(component['bounds'][1][k] - component['bounds'][0][k] < 2.5 for k in (0, 1))
                          and abs(component['bounds'][0][2] - expected_low) <= TOLERANCE
                          and abs(component['bounds'][1][2] - expected_high) <= TOLERANCE]
            segment = {'part': label, 'expected_z': [expected_low, expected_high],
                       'candidates': len(candidates), 'passed': False}
            if len(candidates) == 1:
                component = candidates[0]
                distance = expected_high - expected_low + 0.4
                low = _cast(tree(component), (x, COLUMN_Y, expected_low - .2), (0, 0, 1), distance)
                high = _cast(tree(component), (x, COLUMN_Y, expected_high + .2), (0, 0, -1), distance)
                segment.update(bottom_hit=low, top_hit=high)
                segment['passed'] = bool(low and high and abs(low['position'][2] - expected_low) <= TOLERANCE
                                          and abs(high['position'][2] - expected_high) <= TOLERANCE)
            row['segments'].append(segment)
        slabs = [component for component in components if covers(component, x, COLUMN_Y)
                 and abs(component['bounds'][0][2] - 5.0) <= TOLERANCE
                 and abs(component['bounds'][1][2] - 5.4) <= TOLERANCE
                 and component['bounds'][1][0] - component['bounds'][0][0] > 20.0
                 and component['bounds'][1][1] - component['bounds'][0][1] > 16.0]
        row['slab_candidates'] = len(slabs)
        slab_hit = _cast(tree(slabs[0]), (x, COLUMN_Y, 4.7), (0, 0, 1), 1.0) if len(slabs) == 1 else None
        row['slab_underside'] = slab_hit
        row['passed'] = (all(part['passed'] for part in row['segments']) and slab_hit is not None
                         and abs(slab_hit['position'][2] - 5.0) <= TOLERANCE)
        rows.append(row)
    core_candidates = [component for component in components if all(abs(a - b) <= TOLERANCE
                       for actual, expected in zip(component['bounds'], [[-3, 3, 0], [3, 8, 5.4]])
                       for a, b in zip(actual, expected))]
    core = {'candidates': len(core_candidates), 'passed': False}
    if len(core_candidates) == 1:
        core_tree = tree(core_candidates[0])
        front = _cast(core_tree, (0, 2, 2.0), (0, 1, 0), 7.0)
        bottom = _cast(core_tree, (0, 5.5, -.2), (0, 0, 1), 6.0)
        top = _cast(core_tree, (0, 5.5, 5.8), (0, 0, -1), 6.0)
        core.update(front_hit=front, bottom_hit=bottom, top_hit=top)
        core['passed'] = bool(front and bottom and top and abs(front['position'][1] - 3.0) <= TOLERANCE
                              and abs(bottom['position'][2]) <= TOLERANCE
                              and abs(top['position'][2] - 5.4) <= TOLERANCE)
    return {'passed': all(row['passed'] for row in rows) and core['passed'], 'columns': rows, 'core': core,
            'scope': 'Six actual foot/shaft/capital cap chains and soffit contacts; grounded rear core. Not load capacity.'}


def reader_controls(body, essential, hosts, state, normal_passed):
    """Small in-memory controls on one accepted mode; no extra evaluation/save."""
    import bpy
    started, copies, rows = time.perf_counter(), [], []
    try:
        rows.append({'name': 'normal_mode_0', 'passed': bool(normal_passed)})
        missing_host = hosts.copy()
        copies.append(missing_host)
        missing_host.attributes.remove(missing_host.attributes['b3_slot'])
        rows.append({'name': 'missing_host_slot_rejected', 'passed': not host_check(missing_host, 0)['passed']})
        missing_state = state.copy()
        copies.append(missing_state)
        missing_state.attributes.remove(missing_state.attributes['b3_base_mode'])
        rows.append({'name': 'missing_state_mode_rejected', 'passed': not state_check(missing_state, 0)['passed']})
        broken_column = essential.copy()
        copies.append(broken_column)
        selected = [part for part in _components(broken_column)
                    if abs(part['bounds'][0][0] + 11.47) <= TOLERANCE
                    and abs(part['bounds'][0][1] + 8.76) <= TOLERANCE
                    and abs(part['bounds'][0][2] - .25) <= TOLERANCE
                    and abs(part['bounds'][1][2] - 5.05) <= TOLERANCE]
        if len(selected) == 1:
            for index in selected[0]['vertices']:
                vertex = broken_column.vertices[index]
                if abs(vertex.co.z - 5.05) <= TOLERANCE:
                    vertex.co.z = 4.80
            broken_column.update()
        rows.append({'name': 'one_shortened_column_rejected', 'mutation_applied': len(selected) == 1,
                     'passed': len(selected) == 1 and not support_checks(broken_column)['passed']})
        broken_object = bpy.data.objects.new('__B3_SEGMENT_CONTROL', broken_column)
        declaration = {'support_contacts': [{'center_xy': [-11.0, COLUMN_Y], 'bottom_z': 0.0,
            'top_z': 5.4, 'segments': [[0, .25], [.25, 5.05], [5.05, 5.4]], 'slab_bottom_z': 5.0}]}
        try:
            generic = support_contacts(declaration, {'essential': [broken_object]})
            rows.append({'name': 'reference_reader_shortened_segment_rejected',
                         'passed': len(generic) == 1 and not generic[0]['passed']})
            declaration['support_contacts'][0]['segments'] = [[0, .25], [.4, 5.4]]
            invalid = support_contacts(declaration, {'essential': [broken_object]})
            rows.append({'name': 'noncontiguous_support_declaration_rejected',
                         'passed': len(invalid) == 1 and not invalid[0]['passed']})
        finally:
            bpy.data.objects.remove(broken_object)
        changed_upper = body.copy()
        copies.append(changed_upper)
        vertex = next((vertex for vertex in changed_upper.vertices if vertex.co.z > UPPER_Z + .5), None)
        if vertex is not None:
            vertex.co.x += .1
            changed_upper.update()
        rows.append({'name': 'one_changed_upper_vertex_detected', 'mutation_applied': vertex is not None,
                     'passed': vertex is not None and upper_face_record(changed_upper) != upper_face_record(body)})
        return {'passed': all(row['passed'] for row in rows), 'controls': rows,
                'elapsed_seconds': time.perf_counter() - started,
                'scope': 'Temporary copies from mode 0; no candidate mutation, extra GN evaluation or .blend save.'}
    finally:
        for mesh in copies:
            bpy.data.meshes.remove(mesh)


def inspect_mode(probe, mode):
    import bpy
    row = {'mode': mode, 'errors': [], 'solids': {}, 'upper': {}}
    objects, meshes, trees = {}, [], {}
    try:
        for output in SOLIDS:
            actual, mesh = _capture_mesh(probe, mode, output)
            meshes.append(mesh)
            obj = bpy.data.objects.new('__B3_TOWER_QA_' + output, mesh)
            objects[output] = obj
            audit, trees[output] = mesh_audit(obj)
            row['solids'][output] = audit
            row['upper'][output] = upper_face_record(mesh)
            if not audit['passed']:
                row['errors'].append('Closed component/material audit failed: ' + output)
            if actual.get('Base Mode') != mode or type(actual.get('Base Mode')) is not int:
                row['errors'].append('Base Mode did not replay as the requested integer')
            if output == 'Essential Structure':
                row['support_checks'] = support_checks(mesh)
                if not row['support_checks']['passed']:
                    row['errors'].append('A required column/slab/core relation failed')
        if row['solids']['Body Shell'].get('component_count') != 1:
            row['errors'].append('Body must be one closed connected component')
        expected_bounds = [[-13.1, -10.1, -.24], [13.1, 10.1, 43.2]]
        row['dimensions_match'] = all(abs(value - expected) <= TOLERANCE
            for actual, planned in zip(row['solids']['Geometry']['bounds'], expected_bounds)
            for value, expected in zip(actual, planned))
        if not row['dimensions_match']:
            row['errors'].append('Fixed tower/site dimensions changed')
        if trees.get('Geometry') is None:
            row['errors'].append('Complete geometry has no valid BVH')
        else:
            row['geometry_probes'] = geometry_probes(mode, trees['Geometry'])
            if any(not result['passed'] for result in row['geometry_probes']):
                row['errors'].append('A full-output geometric probe failed')
        semantic_meshes = {}
        for output, checker in (('Hosts', host_check), ('Resolved State', state_check)):
            actual, mesh = _capture_mesh(probe, mode, output)
            meshes.append(mesh)
            semantic_meshes[output] = mesh
            row[output] = checker(mesh, mode)
            if not row[output]['passed']:
                row['errors'].append(output + ' semantic check failed')
        if mode == 0 and not row['errors']:
            row['reader_controls'] = reader_controls(objects['Body Shell'].data, objects['Essential Structure'].data,
                                                     semantic_meshes['Hosts'], semantic_meshes['Resolved State'], True)
            if not row['reader_controls']['passed']:
                row['errors'].append('A focused reader control failed')
        row['passed'] = not row['errors']
        return row
    finally:
        for obj in objects.values():
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in meshes:
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--source', default=SOURCE)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if bpy.data.filepath:
        raise ValueError('Use an independent factory-startup Blender process')
    candidate, source = resolve_project_path(args.candidate, ROOT), resolve_project_path(args.source, ROOT)
    if candidate == source or candidate.suffix.lower() != '.blend' or not candidate.is_file():
        raise ValueError('Candidate must be an existing separate .blend file')
    source_before, before = file_record(source), file_record(candidate)
    if source_before['sha256'] != SOURCE_SHA:
        raise ValueError('Retained comparison must be the accepted apartment v2 bytes')
    report_path = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-tower',
                              protected=(candidate, source, Path(__file__)))
    report = {'schema': 'pcg.batch3-classic-tower-independent-qa/v1',
              'created_utc': datetime.now(timezone.utc).isoformat(), 'candidate': before,
              'source': source_before, 'reader': file_record(Path(__file__)), 'group': GROUP,
              'cases': [], 'errors': [], 'passed': False,
              'dependencies': [file_record(SCRIPTS / path) for path in
                  ('pcg/core/io.py', 'pcg/core/paths.py', 'pcg/core/mesh.py', 'pcg/core/rna.py',
                   'pcg/core/signatures.py', 'pcg/qa/study_validate.py', 'pcg/qa/quality.py',
                   'pcg/qa/ground_pilot_validate.py', 'pcg/qa/release_validate.py',
                   'pcg/registry/runtime_v2.py')],
              'limitations': ['Three fixed-size modes only; no seed or production integration certification.',
                  'Finite complete-output rays sample declared exterior spaces, not every hidden contact.',
                  'Upper invariance compares oriented coordinate/material faces clipped at Z>=5.4001m.',
                  'Six support chains and core contacts verify modelling relationships, not structural capacity.',
                  'Other five references and accepted apartment use static dependency signatures, without re-evaluation.',
                  'The reader imports no generator and never saves a .blend.']}
    started = time.perf_counter()
    try:
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
        retained_before = retained_snapshot()
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
        retained_after = retained_snapshot()
        report['retained'] = {'passed': retained_before == retained_after,
                              'source': retained_before, 'candidate': retained_after}
        if not report['retained']['passed']:
            report['errors'].append('An unaffected prototype or accepted apartment dependency changed')
        report['blender'] = {'version': bpy.app.version_string,
                             'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
        identities = sorted(collection.get('b3_prototype_id') for collection in bpy.data.collections
                            if collection.get('b3_prototype_id'))
        report['fixed_prototype_ids'] = identities
        if identities != sorted((*RETAINED, 'B3-BR-T')):
            report['errors'].append('Expected exactly the six fixed prototype identities')
        report['replacement_reference'] = inspect_collection(bpy.data.collections['B3-BR-T'])
        if not report['replacement_reference']['passed']:
            report['errors'].append('Replacement fixed British tower failed its geometry/space contract')
        tree = bpy.data.node_groups.get(GROUP)
        if tree is None:
            raise ValueError('Missing tower pilot group: ' + GROUP)
        report['interface'] = inspect_interface(tree)
        if not report['interface']['passed']:
            report['errors'].extend(report['interface']['errors'])
        stages = [node.node_tree for node in tree.nodes if node.type == 'GROUP' and node.node_tree]
        report['native_stages'] = sorted(stage.name for stage in stages)
        if report['native_stages'] != sorted('B3.BR.T.' + name for name in
                ('Resolve', 'Layout', 'Boundary', 'Essential', 'Hosts', 'Surface', 'Material', 'Assembly')):
            report['errors'].append('Expected the eight explicit native tower stages')
        samples = sorted((obj for obj in bpy.data.objects if obj.get('b3_pilot') == 'BR-T'), key=lambda obj: obj.name)
        report['sample_objects'] = [{'name': obj.name, 'mode': obj.get('b3_base_mode')} for obj in samples]
        if (len(samples) != 3 or sorted(obj.get('b3_base_mode', -1) for obj in samples) != [0, 1, 2]
                or any(not any(mod.type == 'NODES' and mod.node_group == tree for mod in obj.modifiers) for obj in samples)):
            report['errors'].append('Expected three mode-tagged samples using the saved tower group')
        if not report['errors']:
            with Probe(tree) as probe:
                report['cases'] = [inspect_mode(probe, mode) for mode in range(3)]
                report['clamp_cases'] = []
                for requested, expected in ((-1, 0), (3, 2)):
                    actual, mesh = _capture_mesh(probe, requested, 'Resolved State')
                    try:
                        clamp = state_check(mesh, expected, requested)
                        clamp['actual_input'] = actual
                        report['clamp_cases'].append(clamp)
                    finally:
                        bpy.data.meshes.remove(mesh)
            first = report['cases'][0]['upper']
            report['upper_invariant'] = all(case['upper'] == first for case in report['cases'][1:])
            if not report['upper_invariant']:
                report['errors'].append('Upper geometry/material changes between base modes')
            if any(not case['passed'] for case in report['cases']):
                report['errors'].append('One or more deterministic tower modes failed')
            if any(not case['passed'] for case in report['clamp_cases']):
                report['errors'].append('Out-of-range state clamp failed')
        report['passed'] = not report['errors'] and len(report['cases']) == 3
    except Exception as exc:
        report['errors'].append(type(exc).__name__ + ': ' + str(exc))
    after, source_after = file_record(candidate), file_record(source)
    report.update(candidate_after=after, source_after=source_after,
                  candidate_bytes_unchanged=before == after, source_bytes_unchanged=source_before == source_after,
                  elapsed_seconds=time.perf_counter() - started, saved_blend=False)
    report['passed'] = report['passed'] and report['candidate_bytes_unchanged'] and report['source_bytes_unchanged']
    write_json(report_path, report)
    print('__TOWER_PILOT_QA__', {'passed': report['passed'], 'cases': len(report['cases']),
                               'errors': report['errors']}, flush=True)
    if not report['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
