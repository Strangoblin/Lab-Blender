"""Read the saved deterministic British-apartment ground-floor GN pilot.

The reader imports no study generator, creates only temporary Probe datablocks,
and never saves the candidate. Three declared modes are the bounded acceptance
matrix; this is not a random-seed or production-integration certificate.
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
from pcg.core.mesh import Probe, mesh_record, named_attributes
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import interface_inventory, interface_sockets
from pcg.qa.study_validate import mesh_audit

ROOT = project_root()
GROUP = 'PCG_B3_BR_Apartment_Study'
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
SOLIDS = ('Geometry', 'Body Shell', 'Essential Structure', 'Surface')
UPPER_Z = 3.8001
SLOT_X = (-7.17, -3.5, 3.5, 7.17, 0.0)
COLUMN_X = (-8.84, -5.5, -1.5, 1.5, 5.5, 8.84)
STATE_ATTRIBUTE = 'b3_base_mode'
TOLERANCE = 3e-5


def _cycle(points):
    return min(tuple(points[i:] + points[:i]) for i in range(len(points)))


def clip_upper(points, height=UPPER_Z):
    """Clip a polygon to the upper half-space, without vertex-index identity."""
    result = []
    for previous, current in zip(points[-1:] + points[:-1], points):
        inside_a, inside_b = previous[2] >= height, current[2] >= height
        if inside_a != inside_b:
            fraction = (height - previous[2]) / (current[2] - previous[2])
            result.append(tuple(previous[k] + fraction * (current[k] - previous[k])
                                for k in range(3)))
        if inside_b:
            result.append(tuple(current))
    result = [tuple(round(float(value), 5) for value in point) for point in result]
    # Remove repeated and collinear vertices introduced by a boundary grid.
    unique = []
    for point in result:
        if not unique or point != unique[-1]:
            unique.append(point)
    if len(unique) > 1 and unique[0] == unique[-1]:
        unique.pop()
    changed = True
    while changed and len(unique) >= 3:
        changed = False
        for index in range(len(unique)):
            a, b, c = unique[index-1], unique[index], unique[(index+1) % len(unique)]
            ab = [b[k]-a[k] for k in range(3)]
            bc = [c[k]-b[k] for k in range(3)]
            cross = (ab[1]*bc[2]-ab[2]*bc[1], ab[2]*bc[0]-ab[0]*bc[2],
                     ab[0]*bc[1]-ab[1]*bc[0])
            if sum(value*value for value in cross) <= 1e-16:
                unique.pop(index)
                changed = True
                break
    return unique


def upper_face_record(mesh):
    """Oriented coordinate/material multiset, including clipped crossing faces."""
    faces = Counter()
    for polygon in mesh.polygons:
        points = clip_upper([tuple(mesh.vertices[index].co) for index in polygon.vertices])
        if len(points) < 3:
            continue
        material = mesh.materials[polygon.material_index] if polygon.material_index < len(mesh.materials) else None
        key = (_cycle(points), material.name if material else None, bool(polygon.use_smooth))
        faces[key] += 1
    rows = [{'coordinates': coordinates, 'material': material, 'smooth': smooth,
             'multiplicity': count}
            for (coordinates, material, smooth), count in sorted(faces.items(), key=lambda item: repr(item[0]))]
    return {'height': UPPER_Z, 'coordinate_rounding_digits': 5,
            'face_count': sum(faces.values()), 'sha256': record_hash(rows)}


def _capture_mesh(probe, mode, output):
    import bpy
    probe.route(output)
    actual = probe.assign({'Base Mode': mode})
    graph, evaluated = probe.evaluate()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    return actual, mesh


def _cast(tree, origin, direction, distance):
    from mathutils import Vector
    hit, normal, face, length = tree.ray_cast(Vector(origin), Vector(direction).normalized(), distance)
    return None if hit is None else {'position': list(hit), 'face': int(face), 'distance': float(length)}


def geometry_probes(mode, tree):
    """Check actual complete output, not Body alone or the display neighbours."""
    rows = []
    for slot, x in enumerate(SLOT_X):
        expected_y = (-3.3 if mode == 0 and slot == 4 else -4.5 if mode == 0 else -3.3 if mode == 1 else
                      -2.1 if slot == 4 else -3.7)
        hit = _cast(tree, (x, -5.5, 1.6), (0, 1, 0), 4.0)
        rows.append({'name': 'slot_' + str(slot) + '_front_boundary', 'expected_y': expected_y,
                     'hit': hit, 'passed': hit is not None and abs(hit['position'][1]-expected_y) <= 0.25})
    if mode == 1:
        hit = _cast(tree, (-9.6, -4.0, 1.6), (1, 0, 0), 19.2)
        rows.append({'name': 'setback_front_crossing_clear', 'hit': hit, 'passed': hit is None})
    if mode == 2:
        # Stop before the visible leaf relief at Y=-2.2125, leaving 0.0375m.
        # Slot 4 above independently requires a hit on the actual closed door.
        hit = _cast(tree, (0, -4.5, 1.6), (0, 1, 0), 2.25)
        rows.append({'name': 'deep_residential_lobby_clear_before_leaf',
                     'end_y': -2.25, 'door_relief_reference_y': -2.2125,
                     'reference_gap_m': 0.0375, 'hit': hit, 'passed': hit is None})
    return rows


def host_check(mesh, mode):
    attributes = named_attributes(mesh)
    slot_attribute = attributes.get('b3_slot', {})
    slots = slot_attribute.get('values', [])
    rows, errors = [], []
    if len(mesh.vertices) != 5 or mesh.polygons or mesh.edges:
        errors.append('Hosts must be exactly five isolated mesh points')
    if (slot_attribute.get('domain') != 'POINT' or slot_attribute.get('data_type') != 'INT'
            or len(slots) != len(mesh.vertices) or sorted(slots) != list(range(5))):
        errors.append('Hosts require unique integer POINT b3_slot values 0..4')
    else:
        for vertex, slot in zip(mesh.vertices, slots):
            expected_y = (-3.3 if mode == 0 and slot == 4 else -4.5 if mode == 0 else -3.3 if mode == 1 else
                          -2.1 if slot == 4 else -3.7)
            position = list(vertex.co)
            passed = (all(math.isfinite(float(value)) for value in position)
                      and abs(position[0]-SLOT_X[slot]) <= TOLERANCE
                      and abs(position[1]-expected_y) <= TOLERANCE
                      and abs(position[2]) <= TOLERANCE)
            rows.append({'slot': slot, 'position': position, 'expected_xy': [SLOT_X[slot], expected_y], 'passed': passed})
        if any(not row['passed'] for row in rows):
            errors.append('A host position does not match its resolved mode and slot')
    return {'passed': not errors, 'errors': errors, 'slots': rows, 'attributes': attributes}


def state_check(mesh, mode, requested=None):
    attributes = named_attributes(mesh)
    attribute = attributes.get(STATE_ATTRIBUTE, {})
    requested = mode if requested is None else requested
    requested_attribute = attributes.get('b3_requested_mode', {})
    valid_attribute = attributes.get('b3_valid', {})
    passed = (len(mesh.vertices) == 1 and not mesh.edges and not mesh.polygons
              and attribute.get('domain') == 'POINT' and attribute.get('data_type') == 'INT'
              and attribute.get('values') == [mode]
              and requested_attribute.get('domain') == 'POINT'
              and requested_attribute.get('data_type') == 'INT'
              and requested_attribute.get('values') == [requested]
              and valid_attribute.get('domain') == 'POINT'
              and valid_attribute.get('data_type') == 'BOOLEAN'
              and valid_attribute.get('values') == [True])
    return {'passed': passed, 'expected_mode': mode, 'requested_mode': requested,
            'attribute': STATE_ATTRIBUTE, 'attributes': attributes}


def column_contacts(mesh):
    """Actual component-local cap hits avoid column/beam self-occlusion."""
    from mathutils.bvhtree import BVHTree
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
    points = [vertex.co for vertex in mesh.vertices]
    trees = {}

    def tree(component):
        key = tuple(component['faces'])
        if key not in trees:
            trees[key] = BVHTree.FromPolygons(points,
                [list(mesh.polygons[index].vertices) for index in key], all_triangles=False)
        return trees[key]

    rows = []
    for x in COLUMN_X:
        bounds = [[x-.19, -5.09, 0.0], [x+.19, -4.57, 3.74]]
        columns = [component for component in components.values()
                   if all(abs(a-b) <= TOLERANCE for actual, expected in zip(component['bounds'], bounds)
                          for a, b in zip(actual, expected))]
        beams = [component for component in components.values()
                 if (abs(component['bounds'][0][2]-3.56) <= TOLERANCE
                     and abs(component['bounds'][1][2]-3.92) <= TOLERANCE
                     and component['bounds'][0][0] <= x <= component['bounds'][1][0]
                     and component['bounds'][0][1] <= -4.83 <= component['bounds'][1][1])]
        row = {'x': x, 'y': -4.83, 'column_candidates': len(columns), 'beam_candidates': len(beams), 'passed': False}
        if len(columns) == 1 and len(beams) == 1:
            top = _cast(tree(columns[0]), (x, -4.83, 4.2), (0, 0, -1), 4.7)
            bottom = _cast(tree(columns[0]), (x, -4.83, -.5), (0, 0, 1), 4.7)
            beam_bottom = _cast(tree(beams[0]), (x, -4.83, 3.0), (0, 0, 1), 1.5)
            row.update(column_top=top, column_bottom=bottom, beam_bottom=beam_bottom)
            row['passed'] = bool(top and bottom and beam_bottom
                and abs(bottom['position'][2]) <= TOLERANCE
                and abs(top['position'][2]-3.74) <= TOLERANCE
                and abs(beam_bottom['position'][2]-3.56) <= TOLERANCE
                and top['position'][2] >= beam_bottom['position'][2]-TOLERANCE)
        rows.append(row)
    return {'passed': all(row['passed'] for row in rows), 'columns': rows,
            'scope': 'Six component-centre grounded-column and cap/beam contact samples; not load capacity.'}


def inspect_mode(probe, mode):
    import bpy
    row = {'mode': mode, 'errors': [], 'solids': {}, 'upper': {}}
    objects, trees, meshes = {}, {}, []
    try:
        for output in SOLIDS:
            actual, mesh = _capture_mesh(probe, mode, output)
            meshes.append(mesh)
            obj = bpy.data.objects.new('__B3_PILOT_QA_' + output, mesh)
            objects[output] = obj
            audit, tree = mesh_audit(obj)
            trees[output] = tree
            row['solids'][output] = audit
            row['upper'][output] = upper_face_record(mesh)
            if output == 'Essential Structure':
                row['column_contacts'] = column_contacts(mesh)
                if not row['column_contacts']['passed']:
                    row['errors'].append('A required grounded column or column/beam contact failed')
            if actual.get('Base Mode') != mode or type(actual.get('Base Mode')) is not int:
                row['errors'].append('Base Mode did not replay as the requested integer')
            if not audit['passed']:
                row['errors'].append('Closed component/material audit failed: ' + output)
        body = row['solids']['Body Shell']
        if body.get('component_count') != 1 or body.get('coordinate_faces', {}).get('same_direction_groups') != 0:
            row['errors'].append('Body must be one closed component without same-direction duplicate faces')
        if trees.get('Geometry') is not None:
            row['geometry_probes'] = geometry_probes(mode, trees['Geometry'])
            if any(not item['passed'] for item in row['geometry_probes']):
                row['errors'].append('A full-output geometric probe failed')
        else:
            row['errors'].append('Complete geometry has no valid BVH')
        for output, checker in (('Hosts', host_check), ('Resolved State', state_check)):
            actual, mesh = _capture_mesh(probe, mode, output)
            meshes.append(mesh)
            row[output] = checker(mesh, mode)
            if not row[output]['passed']:
                row['errors'].append(output + ' semantic check failed')
        row['passed'] = not row['errors']
        return row
    finally:
        for obj in objects.values():
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in meshes:
            if mesh.users == 0:
                bpy.data.meshes.remove(mesh)


def inspect_interface(tree):
    inputs, outputs = interface_sockets(tree, 'INPUT'), interface_sockets(tree, 'OUTPUT')
    errors = []
    mode = inputs.get('Base Mode')
    if set(inputs) != {'Base Mode'} or mode is None or mode.socket_type != 'NodeSocketInt':
        errors.append('Pilot must expose only the integer Base Mode input')
    if tuple(outputs) != OUTPUTS or any(socket.socket_type != 'NodeSocketGeometry' for socket in outputs.values()):
        errors.append('Pilot must expose the standard eight geometry outputs in order')
    active = [node for node in tree.nodes if node.type == 'GROUP_OUTPUT' and node.is_active_output]
    if len(active) != 1 or any(len(active[0].inputs[name].links) != 1 for name in OUTPUTS):
        errors.append('Each output must have exactly one active connection')
    return {'passed': not errors, 'errors': errors, 'inventory': interface_inventory(tree)}


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--report', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Use an independent factory-startup Blender process')
    candidate = resolve_project_path(args.candidate, ROOT)
    if not candidate.is_file() or candidate.suffix.lower() != '.blend':
        raise ValueError('Candidate must be an existing .blend file')
    report_path = output_path(args.report, root=ROOT,
        allowed_root='Data/261006-PCG/reports/batch3-pilot', protected=(candidate, Path(__file__)))
    before = file_record(candidate)
    report = {'schema': 'pcg.batch3-ground-pilot-independent-qa/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'candidate': before,
        'reader': file_record(Path(__file__)), 'group': GROUP, 'cases': [], 'errors': [], 'passed': False,
        'dependencies': [file_record(SCRIPTS / path) for path in
            ('pcg/core/io.py', 'pcg/core/paths.py', 'pcg/core/mesh.py', 'pcg/core/rna.py',
             'pcg/qa/study_validate.py', 'pcg/qa/quality.py')],
        'limitations': ['Three fixed modes only; no random seeds or production registration.',
            'Finite exterior rays sample declared spaces, not every hidden contact.',
            'Upper invariance compares clipped oriented coordinate/material face multisets at Z>=3.8m.',
            'Closed components and model contacts are not engineering-load verification.',
            'The reader imports no generator and never saves the candidate.']}
    started = time.perf_counter()
    try:
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
        report['blender'] = {'version': bpy.app.version_string,
                            'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
        fixed = [collection.get('b3_prototype_id') for collection in bpy.data.collections
                 if collection.get('b3_prototype_id')]
        report['preserved_fixed_prototypes'] = sorted(fixed)
        if len(fixed) != 6 or len(set(fixed)) != 6:
            report['errors'].append('Expected six preserved fixed prototype identities')
        tree = bpy.data.node_groups.get(GROUP)
        if tree is None:
            raise ValueError('Missing pilot node group: ' + GROUP)
        report['interface'] = inspect_interface(tree)
        if not report['interface']['passed']:
            report['errors'].extend(report['interface']['errors'])
        samples = [obj for obj in bpy.data.objects if obj.get('b3_pilot') == 'BR-A']
        report['sample_objects'] = [obj.name for obj in samples]
        if not samples or any(not any(mod.type == 'NODES' and mod.node_group == tree
                                      for mod in obj.modifiers) for obj in samples):
            report['errors'].append('Pilot sample objects must use the saved target group')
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
                report['errors'].append('Geometry or material assignment above 3.8m changes between modes')
            if any(not case['passed'] for case in report['cases']):
                report['errors'].append('One or more deterministic mode checks failed')
            if any(not case['passed'] for case in report['clamp_cases']):
                report['errors'].append('A declared out-of-range clamp did not resolve correctly')
        report['passed'] = not report['errors'] and len(report['cases']) == 3
    except Exception as exc:
        report['errors'].append(type(exc).__name__ + ': ' + str(exc))
    after = file_record(candidate)
    report.update(candidate_after=after, candidate_bytes_unchanged=before == after,
                  elapsed_seconds=time.perf_counter()-started, saved_blend=False)
    report['passed'] = report['passed'] and report['candidate_bytes_unchanged']
    write_json(report_path, report)
    print('__GROUND_PILOT_QA__', {'passed': report['passed'], 'cases': len(report['cases']),
                                 'errors': report['errors']}, flush=True)
    if not report['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
