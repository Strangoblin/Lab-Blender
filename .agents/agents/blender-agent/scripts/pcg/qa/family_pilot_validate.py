"""Independent, saved-file reader for four remaining batch-3 base studies.

Reads the saved declarative research contract, not a generator module. Smoke
checks one mode per present family; full checks the four families' three modes,
clamps, occupied boundaries, semantic hosts, upper invariance and actual support
contacts. Existing accepted studies use static dependency identity only.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, record_hash, write_json
from pcg.core.mesh import Probe, mesh_record, named_attributes
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import parameter_inventory
from pcg.core.signatures import custom_properties, tree_signature
from pcg.qa.ground_pilot_validate import clip_upper, inspect_interface, state_check
from pcg.qa.release_validate import material_inventory
from pcg.qa.study_validate import mesh_audit
from pcg.qa.tower_pilot_validate import _capture_mesh, _cast, _components, _object_snapshot

ROOT = project_root()
SOURCE = 'Data/261006-PCG/candidates/batch3-tower/Classic-Tower-v3.blend'
SOURCE_SHA = 'f8cd5642eae16fdc60342a695890ec1dcf33c47c6fa627364c0b73cd62958b17'
TEXT = 'B3_Remaining_Families.json'
IDENTITIES = {'EA-A', 'EA-T', 'BR-H', 'EA-H'}
SOLIDS = ('Geometry', 'Body Shell', 'Essential Structure', 'Surface')
STAGES = ('Resolve', 'Layout', 'Boundary', 'Essential', 'Hosts', 'Surface', 'Material', 'Assembly')
EPS = 3e-5


def retained_snapshot():
    """All fixed prototypes and both accepted pilots, without evaluating them."""
    import bpy
    prototypes, materials = {}, set()
    for identity in ('B3-BR-H', 'B3-EA-H', 'B3-BR-A', 'B3-EA-A', 'B3-BR-T', 'B3-EA-T'):
        found = [c for c in bpy.data.collections if c.get('b3_prototype_id') == identity]
        if len(found) != 1:
            raise ValueError('Expected one preserved fixed reference: ' + identity)
        collection = found[0]
        objects = sorted(collection.all_objects, key=lambda obj: obj.name)
        prototypes[identity] = record_hash({'name': collection.name, 'metadata': custom_properties(collection),
                                           'objects': [_object_snapshot(obj) for obj in objects]})
        materials.update(m.name for obj in objects if obj.type == 'MESH'
                         for m in obj.data.materials if m is not None)
    pilots = {}
    for identity, group, prefix in (('BR-A', 'PCG_B3_BR_Apartment_Study', 'B3_BR_A_'),
                                     ('BR-T', 'PCG_B3_BR_Tower_Study', 'B3_BR_T_')):
        if group not in bpy.data.node_groups:
            raise ValueError('Missing retained pilot group: ' + group)
        trees, assets, pending = {}, {}, [bpy.data.node_groups[group]]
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
                            materials.update(m.name for m in value.data.materials if m is not None)
                    elif isinstance(value, bpy.types.Material):
                        materials.add(value.name)
        samples = [obj for obj in bpy.data.objects if obj.get('b3_pilot') == identity]
        if len(samples) != 3:
            raise ValueError('Expected three retained samples: ' + identity)
        pilots[identity] = {'trees': trees, 'assets': assets,
            'samples': {obj.name: record_hash(_object_snapshot(obj)) for obj in bpy.data.objects
                        if obj.get('b3_pilot') == identity or obj.name.startswith(prefix)},
            'scenes': {scene.name: sorted(obj.name for obj in scene.objects) for scene in bpy.data.scenes
                       if scene.name.startswith(prefix)}}
    return {'prototypes': prototypes, 'pilots': pilots,
            'materials_sha256': record_hash(material_inventory(materials)), 'material_names': sorted(materials)}


def _vector(value):
    return (isinstance(value, (list, tuple)) and len(value) == 3
            and all(type(v) in (int, float) and math.isfinite(v) for v in value))


def validate_probe(probe):
    required = {'name', 'origin', 'direction', 'distance', 'expect', 'output'}
    optional = {'expected_position', 'expected_hit_z'}
    if not isinstance(probe, dict) or not required <= set(probe) or set(probe)-required-optional:
        raise ValueError('Probe fields must match the declared ray schema')
    if (not isinstance(probe['name'], str) or not probe['name'] or not _vector(probe['origin'])
            or not _vector(probe['direction']) or sum(v*v for v in probe['direction']) <= 1e-15
            or type(probe['distance']) not in (int, float) or not math.isfinite(probe['distance'])
            or probe['distance'] <= 0 or probe['expect'] not in ('clear', 'hit')
            or probe['output'] not in SOLIDS):
        raise ValueError('Invalid named ray geometry, expectation or solid output')
    if 'expected_position' in probe and not _vector(probe['expected_position']):
        raise ValueError('Expected ray hit must be three finite coordinates')
    if 'expected_hit_z' in probe and (type(probe['expected_hit_z']) not in (int, float)
                                    or not math.isfinite(probe['expected_hit_z'])):
        raise ValueError('Expected ray Z must be finite')
    if probe['expect'] == 'clear' and (set(probe) & optional):
        raise ValueError('A clear probe cannot require a hit coordinate')


def read_contract(mode):
    import bpy
    if TEXT not in bpy.data.texts:
        raise ValueError('Missing saved research contract: ' + TEXT)
    document = json.loads(bpy.data.texts[TEXT].as_string())
    if document.get('schema') != 'pcg.batch3-remaining-families/v1':
        raise ValueError('Unknown saved remaining-family contract')
    families = document.get('families', [])
    ids = [f.get('config', {}).get('id') for f in families]
    if not ids or len(ids) != len(set(ids)) or not set(ids) <= IDENTITIES:
        raise ValueError('Contract requires unique supported family identities')
    if mode == 'full' and set(ids) != IDENTITIES:
        raise ValueError('Full acceptance requires all four remaining families')
    for family in families:
        config, plans, specs = family['config'], family['plans'], family['asset_specs']
        identity = config['id']
        expected_group = {'EA-A': 'PCG_B3_EA_Apartment_Study', 'EA-T': 'PCG_B3_EA_Tower_Study',
                          'BR-H': 'PCG_B3_BR_House_Study', 'EA-H': 'PCG_B3_EA_House_Study'}[identity]
        expected_upper = {'EA-A': 3.6, 'EA-T': 9.0, 'BR-H': 3.75, 'EA-H': 2.65}[identity]
        if (family['group'] != config['group'] or not isinstance(config['prefix'], str)
                or config['group'] != expected_group or config['prefix'] != 'B3.'+identity.replace('-', '.')+'.'
                or type(config['upper_z']) not in (int, float) or not math.isfinite(config['upper_z'])
                or abs(config['upper_z']-expected_upper) > EPS
                or len(config['bounds']) != 2 or not all(_vector(v) for v in config['bounds'])
                or any(a >= b for a, b in zip(*config['bounds']))):
            raise ValueError('Invalid family group, bounds or upper interface: ' + identity)
        if len(plans) != 3 or [p.get('mode') for p in plans] != [0, 1, 2]:
            raise ValueError('Expected three ordered deterministic plans: ' + identity)
        box_keys, slots = None, None
        for plan in plans:
            boxes, hosts, probes = plan['body_boxes'], plan['opening_hosts'], plan['probes']
            keys, current_slots = [b['key'] for b in boxes], [h['slot'] for h in hosts]
            if (not keys or len(keys) != len(set(keys)) or not current_slots
                    or any(type(s) is not int for s in current_slots)
                    or sorted(current_slots) != list(range(len(current_slots)))):
                raise ValueError('Invalid stable boxes or host slots: ' + identity)
            if box_keys is None:
                box_keys, slots = set(keys), set(current_slots)
            if set(keys) != box_keys or set(current_slots) != slots:
                raise ValueError('Box keys and host slots must remain stable across states')
            for box in boxes:
                if (not _vector(box['center']) or not _vector(box['size']) or min(box['size']) <= 0
                        or not isinstance(box.get('material'), str)
                        or type(box.get('active', True)) is not bool):
                    raise ValueError('Invalid occupied box record')
            if any(not _vector(h['position']) or not isinstance(h.get('kind'), str) for h in hosts):
                raise ValueError('Invalid host position or semantic kind')
            if not probes or len({p['name'] for p in probes}) != len(probes):
                raise ValueError('Expected unique spatial probes')
            for probe in probes:
                validate_probe(probe)
            kinds = [h['kind'] for h in hosts]
            expected = {'EA-A': (6, 'residential-entry', 3), 'EA-T': (5, 'office-entry', 1),
                        'BR-H': (3, 'terrace-entry', 3), 'EA-H': (4, 'sliding-entry', 1)}[identity]
            if len(hosts) != expected[0] or kinds.count(expected[1]) != expected[2]:
                raise ValueError('Required independent entrances are missing: ' + identity)
            if identity == 'EA-H' and sum('koshi' in k for k in kinds) != 3:
                raise ValueError('Kyoto family requires three lattice-window hosts')
            if identity == 'EA-T':
                lanes = [p for p in probes if p['expect'] == 'clear' and p['output'] == 'Geometry'
                         and p['direction'] == [1, 0, 0] and p['distance'] >= 34]
                if len({p['origin'][1] for p in lanes}) < 5 or len({p['origin'][2] for p in lanes}) < 2:
                    raise ValueError('Galleria requires multi-lane and multi-height through-passage rays')
        if not specs or len(family['asset_objects']) != len(specs) or len(set(family['asset_objects'])) != len(specs):
            raise ValueError('Every declared asset needs one saved object')
        for spec in specs.values():
            if (spec['stream'] not in ('Body', 'Essential', 'Surface') or spec['domain'] not in ('fixed', 'host')
                    or not spec['modes'] or not set(spec['modes']) <= {0, 1, 2}
                    or (spec['domain'] == 'host' and spec['slot'] not in slots)
                    or (spec['stream'] == 'Body' and spec['domain'] != 'fixed')):
                raise ValueError('Invalid local component assembly specification')
    return document


def host_check(mesh, plan, kind_table=None):
    attrs, errors, rows = named_attributes(mesh), [], []
    slots, valid = attrs.get('b3_slot', {}), attrs.get('b3_host_valid', {})
    expected = {h['slot']: h for h in plan['opening_hosts']}
    values = slots.get('values', [])
    if (len(mesh.vertices) != len(expected) or mesh.edges or mesh.polygons
            or slots.get('domain') != 'POINT' or slots.get('data_type') != 'INT'
            or len(values) != len(mesh.vertices) or sorted(values) != sorted(expected)):
        errors.append('Hosts require exactly the declared isolated points and unique integer slots')
    else:
        for vertex, slot in zip(mesh.vertices, values):
            position = [float(v) for v in vertex.co]
            passed = all(math.isfinite(v) and abs(v-e) <= EPS for v, e in zip(position, expected[slot]['position']))
            rows.append({'slot': slot, 'position': position, 'expected': expected[slot], 'passed': passed})
        if not all(r['passed'] for r in rows):
            errors.append('Host positions differ from the resolved lower boundary')
    if (valid.get('domain') != 'POINT' or valid.get('data_type') != 'BOOLEAN'
            or valid.get('values') != [True]*len(expected)):
        errors.append('All declared hosts must be valid')
    kinds = attrs.get('b3_host_kind', {})
    if (kinds.get('domain') != 'POINT' or kinds.get('data_type') != 'INT'
            or len(kinds.get('values', [])) != len(mesh.vertices)):
        errors.append('Every host requires an integer semantic kind')
    elif kind_table is not None and not errors:
        expected_kinds = [kind_table.index(expected[slot]['kind']) for slot in values]
        if kinds['values'] != expected_kinds:
            errors.append('Resolved host kind differs from its declared opening')
    return {'passed': not errors, 'errors': errors, 'slots': rows, 'attributes': attrs}


def upper_record(mesh, height):
    faces = Counter()
    for polygon in mesh.polygons:
        points = clip_upper([tuple(mesh.vertices[i].co) for i in polygon.vertices], height=height)
        if len(points) < 3:
            continue
        cycle = min(tuple(points[i:]+points[:i]) for i in range(len(points)))
        material = mesh.materials[polygon.material_index] if polygon.material_index < len(mesh.materials) else None
        faces[(cycle, material.name if material else None, bool(polygon.use_smooth))] += 1
    rows = [{'coordinates': c, 'material': m, 'smooth': s, 'multiplicity': n}
            for (c, m, s), n in sorted(faces.items(), key=lambda item: repr(item[0]))]
    return {'height': height, 'coordinate_rounding_digits': 5,
            'face_count': sum(faces.values()), 'sha256': record_hash(rows)}


def probe_check(declaration, tree):
    validate_probe(declaration)
    if tree is None:
        return {'name': declaration['name'], 'passed': False, 'error': 'Missing solid BVH'}
    hit = _cast(tree, declaration['origin'], declaration['direction'], declaration['distance'])
    passed = hit is None if declaration['expect'] == 'clear' else hit is not None
    if hit is not None and 'expected_position' in declaration:
        passed = passed and all(abs(v-e) <= EPS for v, e in zip(hit['position'], declaration['expected_position']))
    if hit is not None and 'expected_hit_z' in declaration:
        passed = passed and abs(hit['position'][2]-declaration['expected_hit_z']) <= EPS
    return {'name': declaration['name'], 'declaration': declaration, 'hit': hit, 'passed': bool(passed)}


def support_check(mesh, declarations):
    """AABB chooses components; independent local cap rays prove actual contact."""
    from mathutils.bvhtree import BVHTree
    components, trees = _components(mesh), {}
    points = [v.co for v in mesh.vertices]

    def tree(part):
        key = tuple(part['faces'])
        if key not in trees:
            trees[key] = BVHTree.FromPolygons(points, [list(mesh.polygons[i].vertices) for i in key], all_triangles=False)
        return trees[key]

    def covers(part, x, y):
        lo, hi = part['bounds']
        return lo[0]+EPS < x < hi[0]-EPS and lo[1]+EPS < y < hi[1]-EPS

    rows = []
    for declaration in declarations:
        x, y = declaration['xy']
        bottom, top, slab_z = (declaration[k] for k in ('bottom_z', 'top_z', 'slab_z'))
        segments = declaration.get('segments', [[bottom, top]])
        row = {'declaration': declaration, 'segments': [], 'passed': False}
        ordered = sorted(segments)
        chain_end = bottom
        valid = bool(ordered) and abs(ordered[0][0]-bottom) <= EPS
        for low, high in ordered:
            valid = valid and low <= chain_end+EPS and high > low
            chain_end = max(chain_end, high)
        valid = valid and abs(chain_end-top) <= EPS and top >= slab_z-EPS
        row['valid_declared_chain'] = valid
        for low, high in segments:
            selected = [c for c in components if covers(c, x, y)
                        and all(c['bounds'][1][k]-c['bounds'][0][k] < 2.5 for k in (0, 1))
                        and abs(c['bounds'][0][2]-low) <= EPS and abs(c['bounds'][1][2]-high) <= EPS]
            result = {'expected_z': [low, high], 'candidates': len(selected), 'passed': False}
            if len(selected) == 1:
                low_hit = _cast(tree(selected[0]), (x, y, low-.15), (0, 0, 1), high-low+.30)
                high_hit = _cast(tree(selected[0]), (x, y, high+.15), (0, 0, -1), high-low+.30)
                result.update(bottom_hit=low_hit, top_hit=high_hit)
                result['passed'] = bool(low_hit and high_hit and abs(low_hit['position'][2]-low) <= EPS
                                        and abs(high_hit['position'][2]-high) <= EPS)
            row['segments'].append(result)
        slabs = [c for c in components if covers(c, x, y)
                 and abs(c['bounds'][0][2]-slab_z) <= EPS
                 and any(c['bounds'][1][k]-c['bounds'][0][k] >= 2.5 for k in (0, 1))]
        contacts = [_cast(tree(c), (x, y, slab_z-.15), (0, 0, 1), .30) for c in slabs]
        row['slab_hits'] = contacts
        row['passed'] = bool(valid and all(s['passed'] for s in row['segments'])
                             and any(hit and abs(hit['position'][2]-slab_z) <= EPS for hit in contacts))
        rows.append(row)
    return {'passed': all(r['passed'] for r in rows), 'supports': rows,
            'scope': 'Declared component-centre support chains and local slab underside rays; not load capacity.'}


def reader_controls(geometry, essential, hosts, state, plan, config):
    """One bounded set of mutated memory copies; never save or evaluate again."""
    import bpy
    copies, rows = [], []
    try:
        for name, source, attribute, checker in (
                ('missing_host_slot_rejected', hosts, 'b3_slot', lambda m: host_check(m, plan)),
                ('missing_state_mode_rejected', state, 'b3_base_mode', lambda m: state_check(m, plan['mode']))):
            altered = source.copy(); copies.append(altered)
            if attribute in altered.attributes:
                altered.attributes.remove(altered.attributes[attribute])
            rows.append({'name': name, 'passed': not checker(altered)['passed']})
        altered = geometry.copy(); copies.append(altered)
        vertex = next((v for v in altered.vertices if v.co.z > config['upper_z']+.5), None)
        if vertex is not None:
            vertex.co.x += .1
            altered.update()
        rows.append({'name': 'changed_upper_vertex_detected', 'mutation_applied': vertex is not None,
                     'passed': vertex is not None and upper_record(altered, config['upper_z']+.0001)
                     != upper_record(geometry, config['upper_z']+.0001)})
        if config.get('supports'):
            altered = essential.copy(); copies.append(altered)
            support = config['supports'][0]
            x, y = support['xy']
            low, high = max(support.get('segments', [[support['bottom_z'], support['top_z']]]), key=lambda v: v[1]-v[0])
            chosen = [c for c in _components(altered) if abs(c['bounds'][0][2]-low) <= EPS
                      and abs(c['bounds'][1][2]-high) <= EPS
                      and c['bounds'][0][0] < x < c['bounds'][1][0]
                      and c['bounds'][0][1] < y < c['bounds'][1][1]
                      and all(c['bounds'][1][k]-c['bounds'][0][k] < 2.5 for k in (0, 1))]
            if len(chosen) == 1:
                for i in chosen[0]['vertices']:
                    if abs(altered.vertices[i].co.z-high) <= EPS:
                        altered.vertices[i].co.z -= .20
                altered.update()
            rows.append({'name': 'shortened_support_rejected', 'mutation_applied': len(chosen) == 1,
                         'passed': len(chosen) == 1 and not support_check(altered, config['supports'])['passed']})
        return {'passed': all(r['passed'] for r in rows), 'controls': rows,
                'scope': 'In-memory mesh copies from one family/mode; no additional GN evaluation.'}
    finally:
        for mesh in copies:
            bpy.data.meshes.remove(mesh)


def inspect_mode(probe, family, mode, smoke=False, controls=False):
    import bpy
    config, plan = family['config'], family['plans'][mode]
    row = {'mode': mode, 'mode_name': plan['mode_name'], 'errors': [], 'solids': {}, 'upper': {}}
    meshes, objects, trees = {}, {}, {}
    try:
        outputs = ('Geometry',) if smoke else SOLIDS
        for output in outputs:
            actual, mesh = _capture_mesh(probe, mode, output)
            meshes[output] = mesh
            obj = bpy.data.objects.new('__B3_FAMILY_READER_' + output, mesh); objects[output] = obj
            audit, trees[output] = mesh_audit(obj)
            row['solids'][output] = audit
            row['upper'][output] = upper_record(mesh, config['upper_z']+.0001)
            if output == 'Body Shell':
                row['body_geometry_sha256'] = mesh_record(mesh)['nonmaterial_sha256']
                expected_material = {'EA-A': 'B3.plaster', 'EA-T': 'B3.glass',
                                     'BR-H': 'B3.brick', 'EA-H': 'B3.plaster'}[config['id']]
                upper_materials = {mesh.materials[p.material_index].name
                    if p.material_index < len(mesh.materials) and mesh.materials[p.material_index] else None
                    for p in mesh.polygons if len(clip_upper([tuple(mesh.vertices[i].co)
                        for i in p.vertices], height=config['upper_z']+.0001)) >= 3}
                row['upper_body_materials'] = {'expected': expected_material,
                    'actual': sorted(upper_materials, key=str), 'passed': upper_materials == {expected_material}}
                if not row['upper_body_materials']['passed']:
                    row['errors'].append('Upper Body material role differs from its architectural family')
            if not audit['passed']:
                row['errors'].append('Closed component/material audit failed: ' + output)
            if type(actual.get('Base Mode')) is not int or actual['Base Mode'] != mode:
                row['errors'].append('Research mode did not replay as the requested integer')
        bounds = row['solids']['Geometry'].get('bounds')
        row['inside_declared_bounds'] = bool(bounds and all(
            lo-EPS <= value <= hi+EPS for side in bounds
            for value, lo, hi in zip(side, config['bounds'][0], config['bounds'][1])))
        if not row['inside_declared_bounds']:
            row['errors'].append('Geometry exceeds the declared research bounds')
        if not smoke:
            if row['solids']['Body Shell'].get('component_count') != 1:
                row['errors'].append('Occupied Body must be one closed connected component')
            row['probes'] = [probe_check(p, trees.get(p['output'])) for p in plan['probes']]
            if any(not p['passed'] for p in row['probes']):
                row['errors'].append('A declared exterior-space or enclosure ray failed')
            row['support_checks'] = support_check(meshes['Essential Structure'], config.get('supports', []))
            if not row['support_checks']['passed']:
                row['errors'].append('A declared grounded support/slab contact failed')
        for output in ('Hosts', 'Resolved State'):
            actual, mesh = _capture_mesh(probe, mode, output); meshes[output] = mesh
            kind_table = sorted({h['kind'] for p in family['plans'] for h in p['opening_hosts']})
            result = host_check(mesh, plan, kind_table) if output == 'Hosts' else state_check(mesh, mode)
            row[output] = result
            if not result['passed']:
                row['errors'].append(output + ' semantic schema or values failed')
        if controls and not row['errors']:
            row['reader_controls'] = reader_controls(meshes['Geometry'], meshes['Essential Structure'],
                meshes['Hosts'], meshes['Resolved State'], plan, config)
            if not row['reader_controls']['passed']:
                row['errors'].append('Focused reader mutation controls failed')
        row['passed'] = not row['errors']
        return row
    finally:
        for obj in objects.values():
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in meshes.values():
            if not mesh.users:
                bpy.data.meshes.remove(mesh)


def inspect_family(family, smoke, controls):
    import bpy
    config = family['config']; identity = config['id']
    row = {'id': identity, 'group': config['group'], 'errors': [], 'cases': [], 'assets': {}}
    tree = bpy.data.node_groups.get(config['group'])
    if tree is None:
        raise ValueError('Missing saved study group: ' + config['group'])
    row['interface'] = inspect_interface(tree)
    if not row['interface']['passed']:
        row['errors'].extend(row['interface']['errors'])
    stages = sorted(n.node_tree.name for n in tree.nodes if n.type == 'GROUP' and n.node_tree)
    row['native_stages'] = stages
    if stages != sorted(config['prefix']+s for s in STAGES):
        row['errors'].append('Expected eight explicit native stage groups')
    samples = sorted([o for o in bpy.data.objects if o.get('b3_pilot') == identity], key=lambda o: o.name)
    row['samples'] = [{'name': o.name, 'mode': o.get('b3_base_mode')} for o in samples]
    if len(samples) != 3 or sorted(o.get('b3_base_mode', -1) for o in samples) != [0, 1, 2]:
        row['errors'].append('Expected exactly three tagged deterministic samples')
    for obj in samples:
        mode = obj.get('b3_base_mode')
        mods = [m for m in obj.modifiers if m.type == 'NODES' and m.node_group == tree]
        expected_name = 'B3_'+identity.replace('-', '_')+'_Mode'+str(mode)+'.PCG'
        saved_mode = parameter_inventory(mods[0]).get('Base Mode', {}) if len(mods) == 1 else {}
        if (obj.name != expected_name or len(mods) != 1 or saved_mode.get('value') != mode
                or saved_mode.get('uses_attribute') is not False):
            row['errors'].append('Saved sample name, group binding or modifier mode differs')
    for name in family['asset_objects']:
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != 'MESH':
            row['errors'].append('Missing explicit saved mesh asset: ' + name)
            continue
        audit, unused_tree = mesh_audit(obj)
        row['assets'][name] = audit
        if not audit['passed']:
            row['errors'].append('Saved local asset component/material audit failed: ' + name)
    if not row['errors']:
        with Probe(tree) as probe:
            row['cases'] = [inspect_mode(probe, family, m, smoke=smoke,
                controls=controls and m == 0) for m in ([1] if smoke else range(3))]
            if not smoke:
                row['clamp_cases'] = []
                for requested, expected in ((-1, 0), (3, 2)):
                    actual, mesh = _capture_mesh(probe, requested, 'Resolved State')
                    try:
                        clamp = state_check(mesh, expected, requested)
                        clamp['actual_input'] = actual
                        row['clamp_cases'].append(clamp)
                    finally:
                        bpy.data.meshes.remove(mesh)
                row['upper_invariant'] = all(case['upper'] == row['cases'][0]['upper'] for case in row['cases'][1:])
                if not row['upper_invariant']:
                    row['errors'].append('Upper oriented coordinate/material faces change between base states')
                row['three_distinct_lower_bodies'] = len({c.get('body_geometry_sha256') for c in row['cases']}) == 3
                if not row['three_distinct_lower_bodies']:
                    row['errors'].append('All three declared states must change the occupied lower Body')
                if any(not c['passed'] for c in row['clamp_cases']):
                    row['errors'].append('Out-of-range state clamp failed')
        if any(not case['passed'] for case in row['cases']):
            row['errors'].append('A deterministic mode failed geometry or semantic checks')
    row['passed'] = not row['errors'] and len(row['cases']) == (1 if smoke else 3)
    return row


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--source', default=SOURCE)
    parser.add_argument('--report', required=True)
    parser.add_argument('--mode', choices=('smoke', 'full'), default='full')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Use an independent factory-startup Blender process')
    candidate, source = resolve_project_path(args.candidate, ROOT), resolve_project_path(args.source, ROOT)
    if candidate == source or candidate.suffix.lower() != '.blend' or not candidate.is_file():
        raise ValueError('Candidate must be an existing separate .blend file')
    source_before, before = file_record(source), file_record(candidate)
    if source_before['sha256'] != SOURCE_SHA:
        raise ValueError('Source must be the accepted classic tower v3 bytes')
    report_path = output_path(args.report, root=ROOT, allowed_root='Data/261006-PCG/reports/batch3-families',
                              protected=(candidate, source, Path(__file__)))
    report = {'schema': 'pcg.batch3-remaining-families-independent-qa/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'candidate': before, 'source': source_before,
        'reader': file_record(Path(__file__)), 'mode': args.mode, 'families': [], 'errors': [], 'passed': False,
        'dependencies': [file_record(SCRIPTS/path) for path in (
            'pcg/core/io.py', 'pcg/core/paths.py', 'pcg/core/mesh.py', 'pcg/core/rna.py',
            'pcg/core/signatures.py', 'pcg/qa/study_validate.py', 'pcg/qa/quality.py',
            'pcg/qa/ground_pilot_validate.py', 'pcg/qa/tower_pilot_validate.py',
            'pcg/qa/release_validate.py', 'pcg/registry/runtime_v2.py')],
        'limitations': ['Fixed-size deterministic studies; no seeds or production classification certified.',
            'Smoke is one mode per present family and excludes probe/support/upper-invariance acceptance.',
            'Finite rays and component support contacts prove declared modelling relationships, not engineering loads.',
            'Upper invariance uses clipped oriented coordinate/material multisets at each upper interface plus 0.0001m.',
            'Six fixed references and both accepted British pilots use static dependency identity without historical re-evaluation.',
            'The reader imports no generator and never saves a blend.']}
    started = time.perf_counter()
    try:
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
        retained_before = retained_snapshot()
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
        retained_after = retained_snapshot()
        report['retained'] = {'passed': retained_before == retained_after,
                              'source': retained_before, 'candidate': retained_after}
        if not report['retained']['passed']:
            report['errors'].append('A preserved reference or accepted pilot dependency changed')
        report['blender'] = {'version': bpy.app.version_string,
                             'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
        document = read_contract(args.mode)
        report['contract_sha256'] = record_hash(document)
        controls_pending = args.mode == 'full'
        for family in document['families']:
            # Use the apartment's compact supports for the one bounded control
            # set; do not repeat identical reader mutation controls per family.
            controls = controls_pending and family['config']['id'] == 'EA-A'
            row = inspect_family(family, args.mode == 'smoke', controls)
            report['families'].append(row)
            if controls:
                controls_pending = False
            print('__FAMILY_READER__', {'id': row['id'], 'passed': row['passed'], 'errors': row['errors']}, flush=True)
        if any(not f['passed'] for f in report['families']):
            report['errors'].append('One or more remaining-family studies failed')
        report['passed'] = not report['errors'] and bool(report['families'])
    except Exception as exc:
        report['errors'].append(type(exc).__name__ + ': ' + str(exc))
    after, source_after = file_record(candidate), file_record(source)
    report.update(candidate_after=after, source_after=source_after,
        candidate_bytes_unchanged=before == after, source_bytes_unchanged=source_before == source_after,
        elapsed_seconds=time.perf_counter()-started, saved_blend=False)
    report['passed'] = report['passed'] and report['candidate_bytes_unchanged'] and report['source_bytes_unchanged']
    write_json(report_path, report)
    print('__FAMILY_PILOT_QA__', {'passed': report['passed'], 'families': len(report['families']),
                                'errors': report['errors']}, flush=True)
    if not report['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
