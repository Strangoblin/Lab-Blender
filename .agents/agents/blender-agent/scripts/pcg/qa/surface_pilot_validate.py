"""Independent bounded QA for hosted third-batch Surface Seed additions.

No generator imports, blend saves, whole-history geometry review, or visual
matrix. Original definitions are signed recursively; only changed hosted
pieces receive new topology/contact checks. Full acceptance uses 54 finite
structure/surface combinations, with cheap signed-int32 boundary State probes.
"""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, verify_file, write_json
from pcg.core.mesh import Probe, mesh_record, named_attributes
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.rna import interface_sockets, parameter_inventory
from pcg.core.signatures import tree_signature
from pcg.qa.quality import audit_mesh, close
from pcg.qa.release_validate import material_inventory
from pcg.qa.seed_pilot_validate import (
    FAMILIES, OUTPUTS, STAGES, BOUNDARIES, _stage_nodes, _socket, capture,
    retained_snapshot, state_check as structure_state_check,
)
from pcg.qa.tower_pilot_validate import _object_snapshot

ROOT = project_root()
SOURCE = 'Data/261006-PCG/candidates/batch3-seeds/Structure-Seeds-v1.blend'
SOURCE_SHA = 'd5689886025e952050c93bdd628e2c668e990839fd6424cb4ac78b43012535e0'
TEXT = 'B3_Surface_Seed.json'
SCHEMA = 'pcg.batch3-surface-seed/v1'
ASSET_SCHEMA = 'pcg.batch3-surface-assets/v2'
CHANNEL = 41001
SURFACE_STATE = {'b3_surface_seed', 'b3_surface_channel', 'b3_surface_variant', 'b3_surface_legal_mask'}
ADDITION = {'b3_surface_addition', 'b3_surface_slot', 'b3_surface_variant'}
SLOTS = {'BR-H': range(3), 'EA-H': range(4), 'BR-A': range(5),
         'EA-A': range(6), 'BR-T': range(5), 'EA-T': range(5)}


def _seeds(values):
    return (isinstance(values, list) and len(values) == 3 and len(set(values)) == 3
            and all(type(value) is int and -2147483648 <= value <= 2147483647 for value in values))


def _vector(value):
    return (isinstance(value, list) and len(value) == 3
            and all(type(v) in (int, float) and math.isfinite(v) for v in value))


def independent_envelope(identity, slot, mode=None):
    """Reader-owned admissible local placement, independent of builder bounds."""
    if identity == 'BR-H':
        half, lo, hi, depth = .56, .66, 3.15, (-.24, .02)
    elif identity == 'EA-H':
        half = (.89, 2.10, .86, .82)[slot]
        lo, hi, depth = (.18 if slot == 0 else .34), 2.4, (-.24, .02)
    elif identity == 'BR-A':
        half = (1.5, 1.75, 1.75, 1.5, .78)[slot]
        lo, hi, depth = .08, 3.6, (-.25, .05)
    elif identity == 'EA-A':
        half = 1.8 if slot % 2 == 0 else .44
        lo, hi, depth = .08, 2.9, (-.25, .05)
    elif identity == 'BR-T':
        half = 1.05 if slot == 2 else (.87 if mode == 0 else 1.78)
        lo = .045 if slot == 2 else (1.08 if mode == 0 else .25)
        hi, depth = 4.6, (-.25, .05)
    elif identity == 'EA-T':
        half = 1.5 if slot == 2 else (2.3 if mode == 0 else 3.15)
        lo, hi, depth = (0 if slot == 2 else .15), 8.2, (-.35, .05)
    else:
        raise ValueError('Unknown placement family')
    return [[-half, depth[0], lo], [half, depth[1], hi]]


def _contained(inner, outer, tolerance=3e-5):
    return all(inner[0][axis] >= outer[0][axis]-tolerance and
               inner[1][axis] <= outer[1][axis]+tolerance for axis in range(3))


def validate_assets(document, identity):
    if (not isinstance(document, dict) or document.get('schema') != ASSET_SCHEMA
            or document.get('id') != identity or not isinstance(document.get('variants'), list)):
        raise ValueError('Unknown or incomplete Surface asset contract: ' + identity)
    variants = document['variants']
    if sorted(v.get('index', -1) for v in variants if isinstance(v, dict)) != [0, 1, 2]:
        raise ValueError('Asset catalogue requires exactly variants 0, 1 and 2')
    for variant in variants:
        if not isinstance(variant.get('title'), str) or not variant['title']:
            raise ValueError('Each asset variant requires an explicit title')
        hosts = variant.get('hosts')
        if variant['index'] == 0:
            if hosts != []:
                raise ValueError('Baseline variant zero must add no geometry')
            continue
        if not isinstance(hosts, list) or sorted(h.get('slot', -1) for h in hosts) != list(SLOTS[identity]):
            raise ValueError('Asset contract has missing, duplicate or wrong host addresses: ' + identity)
        for host in hosts:
            slot = host['slot']
            fits = host.get('by_mode')
            if identity.endswith('T'):
                if not isinstance(fits, dict) or set(fits) != {'0', '1', '2'}:
                    raise ValueError('Tower glazing must be explicitly fitted to every resolved base mode')
                for mode in range(3):
                    fit = fits[str(mode)]
                    if fit.get('slot') != slot or fit.get('role') != host.get('role'):
                        raise ValueError('Mode fit changed a stable host identity')
                    _validate_host_fit(fit, identity, slot, mode)
            else:
                if fits is not None:
                    raise ValueError('Unneeded mode-dependent fit outside the declared tower scope')
                _validate_host_fit(host, identity, slot, None)
    return document


def _validate_host_fit(host, identity, slot, mode):
    bounds, probes = host.get('bounds'), host.get('contact_probes')
    if (not isinstance(host.get('role'), str) or not host['role']
            or not isinstance(bounds, list) or len(bounds) != 2
            or not all(_vector(side) for side in bounds)
            or not all(bounds[0][axis] < bounds[1][axis] for axis in range(3))
            or not _contained(bounds, independent_envelope(identity, slot, mode))):
        raise ValueError('Asset host bounds/role exceeds independent placement envelope')
    if (not isinstance(probes, list) or not probes or len(probes) > 64
            or sorted(p.get('box_index', -1) for p in probes) != list(range(len(probes)))
            or host.get('faces') != len(probes)*6):
        raise ValueError('Each new closed box requires one finite contact probe')
    origins = []
    for probe in probes:
        origin, direction = probe.get('origin'), probe.get('direction')
        distance, back = probe.get('distance'), probe.get('expected_back_y')
        box = probe.get('box_bounds')
        if (not _vector(origin) or direction != [0, 1, 0]
                or not isinstance(box, list) or len(box) != 2 or not all(_vector(side) for side in box)
                or not all(box[0][a] < box[1][a] for a in range(3)) or not _contained(box, bounds)
                or type(distance) not in (int, float) or not math.isfinite(distance)
                or not 0 < distance <= 1.5 or type(back) not in (int, float)
                or not math.isfinite(back) or origin[1] >= back
                or back-origin[1] > distance+3e-5
                or not box[0][1] <= back <= box[1][1]
                or not box[0][0]-3e-5 <= origin[0] <= box[1][0]+3e-5
                or not box[0][2]-3e-5 <= origin[2] <= box[1][2]+3e-5):
            raise ValueError('Invalid finite contact-probe contract')
        origins.append(origin)
    if len({tuple(origin) for origin in origins}) != len(origins):
        raise ValueError('Contact probes must sample distinct positions')


def validate_document(document, mode='full', scope='all'):
    if not isinstance(document, dict) or document.get('schema') != SCHEMA:
        raise ValueError('Unknown saved Surface Seed schema')
    compatibility = document.get('compatibility', {})
    if (compatibility.get('version') != 2 or compatibility.get('upper_variants') != [0]
            or compatibility.get('base_modes') != [0, 1, 2]
            or compatibility.get('surface_variants') != [0, 1, 2]
            or compatibility.get('legal_pairs') != [[b, s] for b in range(3) for s in range(3)]
            or document.get('surface_channel') != CHANNEL):
        raise ValueError('Expected the complete compatibility-v2 base/surface table')
    families = document.get('families')
    if not isinstance(families, list) or not families:
        raise ValueError('Surface Seed contract requires family records')
    ids = []
    for family in families:
        required = {'id', 'source_group', 'detailed_group', 'salt', 'structure_seeds',
                    'surface_seeds', 'sample_collections', 'assets'}
        if not isinstance(family, dict) or not required <= set(family):
            raise ValueError('Incomplete saved Surface family contract')
        identity = family['id']
        if identity not in FAMILIES or identity in ids:
            raise ValueError('Unknown or duplicate Surface family identity')
        group, salt = FAMILIES[identity]
        collections = family['sample_collections']
        if (family['source_group'] != group.replace('_Study', '_Seeded')
                or family['detailed_group'] != group.replace('_Study', '_Detailed')
                or type(family['salt']) is not int or family['salt'] != salt
                or not _seeds(family['structure_seeds']) or not _seeds(family['surface_seeds'])
                or not isinstance(collections, list) or len(collections) != 3
                or len(set(collections)) != 3 or any(not isinstance(c, str) or not c for c in collections)):
            raise ValueError('Invalid Surface groups, seeds, salt or sample bindings: ' + identity)
        validate_assets(family['assets'], identity)
        ids.append(identity)
    if scope in ('all', 'six') and mode == 'full' and set(ids) != set(FAMILIES):
        raise ValueError('Full acceptance requires all six Detailed families')
    if scope not in ('all', 'six') and scope not in ids:
        raise ValueError('Requested family missing from Surface contract')
    return [family for family in families if scope in ('all', 'six') or family['id'] == scope]


def surface_retained_snapshot(expected=None):
    """Extend accepted retention with all six Seeded dependency closures."""
    import bpy
    original = retained_snapshot(None if expected is None else expected['deterministic'])
    definitions, samples, materials = {}, {}, set()
    for identity, (group, _) in FAMILIES.items():
        tree = bpy.data.node_groups.get(group.replace('_Study', '_Seeded'))
        if tree is None:
            raise ValueError('Missing retained Seeded master: ' + identity)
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
                            materials.update(m.name for m in value.data.materials if m is not None)
                    elif isinstance(value, bpy.types.Material):
                        materials.add(value.name)
        definitions[identity] = {'trees': trees, 'assets': assets}
        objects = [obj for obj in bpy.data.objects if obj.get('b3_seed_pilot') == identity]
        if len(objects) != 3:
            raise ValueError('Expected three preserved Seeded samples: ' + identity)
        samples[identity] = {obj.name: record_hash(_object_snapshot(obj)) for obj in objects}
    text = bpy.data.texts.get('B3_Structure_Seed.json')
    if text is None:
        raise ValueError('Missing preserved Structure Seed manifest')
    return {'deterministic': original, 'seeded': definitions, 'seeded_samples': samples,
            'seed_contract_sha256': record_hash(json.loads(text.as_string())),
            'materials_sha256': record_hash(material_inventory(materials))}


def state_check(record, structure_seed, surface_seed, structure_mode=None, surface_variant=None):
    old = json.loads(json.dumps(record))
    attributes = old.setdefault('attributes', {})
    compatibility = attributes.get('b3_compatibility_version', {})
    if compatibility.get('values') == [2]:
        compatibility['values'] = [1]
    result = structure_state_check(old, structure_seed, structure_mode)
    errors = list(result['errors'])
    attrs = record.get('attributes', {})
    values = attrs.get('b3_surface_variant', {}).get('values', [])
    variant = values[0] if len(values) == 1 else None
    if type(variant) is not int or variant not in (0, 1, 2) or (
            surface_variant is not None and variant != surface_variant):
        errors.append('Surface selection is outside the complete legal variant catalogue')
    expected = {'b3_surface_seed': surface_seed, 'b3_surface_channel': CHANNEL,
        'b3_surface_variant': variant, 'b3_surface_legal_mask': 7, 'b3_compatibility_version': 2}
    for name, value in expected.items():
        attribute = attrs.get(name, {})
        if (attribute.get('domain') != 'POINT' or attribute.get('data_type') != 'INT'
                or attribute.get('values') != [value]):
            errors.append('Missing or inconsistent Surface State field: ' + name)
    return {'passed': not errors, 'structure_seed': structure_seed, 'surface_seed': surface_seed,
            'mode': result['mode'], 'variant': variant, 'errors': errors,
            'attributes_sha256': record_hash(attrs)}


def _old_state_equal(original, candidate):
    reduced = {name: value for name, value in candidate.items() if name not in SURFACE_STATE}
    reduced = json.loads(json.dumps(reduced))
    if reduced.get('b3_compatibility_version', {}).get('values') == [2]:
        reduced['b3_compatibility_version']['values'] = [1]
    return original == reduced


def inspect_flow(family):
    import bpy
    source = bpy.data.node_groups.get(family['source_group'])
    detailed = bpy.data.node_groups.get(family['detailed_group'])
    if source is None or detailed is None:
        raise ValueError('Missing source or Detailed master: ' + family['id'])
    errors, shares = [], {}
    inputs, outputs = interface_sockets(detailed), interface_sockets(detailed, 'OUTPUT')
    if (set(inputs) != {'Structure Seed', 'Surface Seed'} or list(outputs) != list(OUTPUTS)
            or any(socket.socket_type != 'NodeSocketGeometry' for socket in outputs.values())
            or not detailed.is_modifier):
        errors.append('Detailed modifier must expose two seed inputs and eight standard outputs')
    for name in ('Structure Seed', 'Surface Seed'):
        socket = inputs.get(name)
        if (socket is None or socket.socket_type != 'NodeSocketInt' or not socket.force_non_field
                or socket.min_value != -2147483648 or socket.max_value != 2147483647):
            errors.append('Expected constant signed-int32 input: ' + name)
    originals, stages = _stage_nodes(source), _stage_nodes(detailed)
    for stage in STAGES:
        same = originals[stage].node_tree == stages[stage].node_tree
        shares[stage] = {'source': originals[stage].node_tree.name,
                        'candidate': stages[stage].node_tree.name, 'same_datablock': same}
        if same == (stage in ('Resolve', 'Surface')):
            errors.append('Only Resolve and Surface may be copied: ' + stage)
    resolve = stages['Resolve'].node_tree
    randoms = [node for node in resolve.nodes if node.bl_idname == 'FunctionNodeRandomValue']
    draws = []
    for node in randoms:
        if node.data_type != 'INT':
            errors.append('Resolve draw must be integer')
            continue
        minimum, maximum, channel, seed = (_socket(node, name) for name in ('Min', 'Max', 'ID', 'Seed'))
        seed_link = seed.links[0] if len(seed.links) == 1 else None
        id_link = channel.links[0] if len(channel.links) == 1 else None
        value = id_link.from_node.integer if id_link and id_link.from_node.bl_idname == 'FunctionNodeInputInt' else None
        source_input = seed_link.from_socket.name if seed_link and seed_link.from_node.type == 'GROUP_INPUT' else None
        expected_channel = {'Structure Seed': 31001, 'Surface Seed': CHANNEL}.get(source_input)
        passed = (minimum.default_value == 0 and maximum.default_value == 2
                  and not minimum.is_linked and not maximum.is_linked and expected_channel is not None
                  and value == family['salt']+expected_channel)
        draws.append({'input': source_input, 'id': value, 'passed': passed})
    if (len(draws) != 2 or {row['input'] for row in draws} != {'Structure Seed', 'Surface Seed'}
            or any(not row['passed'] for row in draws)):
        errors.append('Resolve must retain the base draw and add one independent explicit-ID Surface draw')
    for name in ('Structure Seed', 'Surface Seed'):
        socket = stages['Resolve'].inputs.get(name)
        link = socket.links[0] if socket and len(socket.links) == 1 else None
        if link is None or link.from_node.type != 'GROUP_INPUT' or link.from_socket.name != name:
            errors.append('Raw master seed must enter Resolve directly: ' + name)
    surface_input = stages['Surface'].inputs.get('Surface Variant')
    link = surface_input.links[0] if surface_input and len(surface_input.links) == 1 else None
    if link is None or link.from_node != stages['Resolve'] or link.from_socket.name != 'Surface Variant':
        errors.append('Resolve Surface Variant must directly drive the Surface stage')
    base_input = stages['Surface'].inputs.get('Resolved Base Mode')
    link = base_input.links[0] if base_input and len(base_input.links) == 1 else None
    if link is None or link.from_node != stages['Resolve'] or link.from_socket.name != 'Mode':
        errors.append('Surface fits must use the already resolved complete base mode')
    invalid = sum(not link.is_valid for tree in (detailed, resolve, stages['Surface'].node_tree) for link in tree.links)
    if invalid:
        errors.append('Detailed wrapper contains invalid saved links')
    return {'passed': not errors, 'errors': errors, 'stages': shares,
            'random_draws': draws, 'invalid_links': invalid}, source, detailed


def _mesh(probe, values, output):
    import bpy
    probe.route(output)
    actual = probe.assign(values)
    graph, evaluated = probe.evaluate()
    return actual, bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)


def _face_signature(mesh, indices=None, face_names=None):
    """Preserve face winding, exact coordinates, materials and old FACE fields."""
    attrs = named_attributes(mesh)
    names = sorted(name for name, value in attrs.items() if value['domain'] == 'FACE' and name not in ADDITION)
    if face_names is not None:
        names = list(face_names)
    rows = []
    for index in range(len(mesh.polygons)) if indices is None else indices:
        polygon = mesh.polygons[index]
        coords = [tuple(float(c) for c in mesh.vertices[v].co) for v in polygon.vertices]
        cycle = min(tuple(coords[i:]+coords[:i]) for i in range(len(coords)))
        material = mesh.materials[polygon.material_index] if polygon.material_index < len(mesh.materials) else None
        fields = {name: attrs[name]['values'][index] for name in names if name in attrs}
        rows.append([cycle, material.name if material else None, fields])
    return record_hash(sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))), names


def _host_positions(record):
    attrs = record.get('attributes', {})
    slots = attrs.get('b3_slot', {})
    positions = record.get('positions', [])
    valid = attrs.get('b3_host_valid', {})
    if (slots.get('domain') != 'POINT' or slots.get('data_type') != 'INT'
            or len(slots.get('values', [])) != len(positions)
            or valid.get('values') != [True]*len(positions)
            or len(set(slots.get('values', []))) != len(positions)):
        raise ValueError('Hosts require unique typed slots and valid point anchors')
    return dict(zip(slots['values'], positions))


def _subset(mesh, faces):
    import bpy
    indices = sorted({int(vertex) for index in faces for vertex in mesh.polygons[index].vertices})
    mapping = {vertex: offset for offset, vertex in enumerate(indices)}
    result = bpy.data.meshes.new('__PCG_SURFACE_READER_ADDITION')
    result.from_pydata([mesh.vertices[index].co[:] for index in indices], [],
                       [[mapping[int(vertex)] for vertex in mesh.polygons[index].vertices] for index in faces])
    result.update()
    return result


def additions_check(mesh, family, variant, mode, anchors, baseline):
    import bpy
    from mathutils import Vector
    attrs, errors, hosts = named_attributes(mesh), [], []
    attr = attrs.get('b3_surface_addition', {})
    if (attr.get('domain') != 'FACE' or attr.get('data_type') not in ('INT', 'BOOLEAN')
            or len(attr.get('values', [])) != len(mesh.polygons)):
        return {'passed': False, 'errors': ['Missing typed FACE addition selection'], 'hosts': []}
    extra = [index for index, value in enumerate(attr['values']) if value == 1]
    old = [index for index, value in enumerate(attr['values']) if value == 0]
    if len(extra)+len(old) != len(mesh.polygons) or not extra:
        errors.append('Addition selection must preserve old faces and select nonempty new pieces')
    slots, variants = (attrs.get(name, {}) for name in ('b3_surface_slot', 'b3_surface_variant'))
    if any(value.get('domain') != 'FACE' or value.get('data_type') != 'INT'
           or len(value.get('values', [])) != len(mesh.polygons) for value in (slots, variants)):
        return {'passed': False, 'errors': errors+['Missing typed FACE slot/variant addresses'], 'hosts': []}
    old_hash, _ = _face_signature(mesh, old, baseline['face_names'])
    if old_hash != baseline['face_sha256']:
        errors.append('An original accepted Surface face, material or old FACE field changed')
    if any(variants['values'][index] != variant for index in extra):
        errors.append('New face variant differs from resolved State')
    contract = next(row for row in family['assets']['variants'] if row['index'] == variant)
    expected_slots = {host['slot'] for host in contract['hosts']}
    if {slots['values'][index] for index in extra} != expected_slots:
        errors.append('Actual new-face host slots differ from contract')
    for declared in contract['hosts']:
        host = declared.get('by_mode', {}).get(str(mode), declared)
        slot, local_errors = host['slot'], []
        selected = [index for index in extra if slots['values'][index] == slot]
        anchor = anchors.get(slot)
        if not selected or anchor is None:
            hosts.append({'slot': slot, 'passed': False, 'errors': ['Missing addition or actual host']})
            continue
        part = _subset(mesh, selected)
        try:
            geometry = audit_mesh(part)
            bounds = [[min(float(v.co[axis])-anchor[axis] for v in part.vertices) for axis in range(3)],
                      [max(float(v.co[axis])-anchor[axis] for v in part.vertices) for axis in range(3)]]
            if not close(bounds, host['bounds']):
                local_errors.append('Actual local bounds do not match declared host geometry')
            if not _contained(bounds, independent_envelope(family['id'], slot, mode)):
                local_errors.append('Actual geometry leaves independently bounded placement envelope')
            if not geometry['finite'] or not geometry['closed_outward']:
                local_errors.append('New hosted solid is nonfinite, open, inward or degenerate')
            expected_faces = host.get('faces', host.get('face_count'))
            if expected_faces is not None and len(selected) != expected_faces:
                local_errors.append('Actual added face count differs from asset contract')
            contacts = []
            if geometry['component_count'] != len(host['contact_probes']):
                local_errors.append('Every closed addition box must have one contact witness')
            for probe in host['contact_probes']:
                actual_box = [[anchor[a]+side[a] for a in range(3)] for side in probe['box_bounds']]
                if not any(close(component['bounds'], actual_box) for component in geometry['components']):
                    local_errors.append('Contact witness box does not match an actual new closed component')
                origin = [anchor[axis]+probe['origin'][axis] for axis in range(3)]
                hit, normal, face, distance = baseline['bvh'].ray_cast(
                    Vector(origin), Vector(probe['direction']), probe['distance'])
                expected_y = anchor[1]+probe['expected_back_y']
                passed = (hit is not None and abs(float(hit[1])-expected_y) <= 3e-4
                          and actual_box[0][1]-3e-5 <= float(hit[1]) <= actual_box[1][1]+3e-5)
                contacts.append({'passed': passed, 'expected_y': expected_y,
                                 'hit_y': None if hit is None else float(hit[1])})
                if not passed:
                    local_errors.append('Finite contact ray missed accepted backing surface')
            hosts.append({'slot': slot, 'role': host['role'], 'faces': len(selected),
                          'components': geometry['component_count'], 'local_bounds': bounds,
                          'closed_outward': geometry['closed_outward'], 'contacts': contacts,
                          'passed': not local_errors, 'errors': local_errors})
        finally:
            bpy.data.meshes.remove(part)
    return {'passed': not errors and all(row['passed'] for row in hosts), 'errors': errors,
            'original_surface_faces_equal': old_hash == baseline['face_sha256'],
            'added_faces': len(extra), 'hosts': hosts,
            'scope': 'Only newly tagged hosted solids; finite representative contact rays, not exhaustive contact proof.'}


def _samples(family, detailed):
    import bpy
    rows, errors = [], []
    for variant, collection_name in enumerate(family['sample_collections']):
        collection = bpy.data.collections.get(collection_name)
        objects = [] if collection is None else [obj for obj in collection.all_objects
            if any(mod.type == 'NODES' and mod.node_group == detailed for mod in obj.modifiers)]
        passed = len(objects) == 1
        saved = {}
        if passed:
            mod = next(mod for mod in objects[0].modifiers if mod.type == 'NODES' and mod.node_group == detailed)
            inventory = parameter_inventory(mod)
            saved = {name: inventory.get(name, {}) for name in ('Structure Seed', 'Surface Seed')}
            expected = {'Structure Seed': family['structure_seeds'][1], 'Surface Seed': family['surface_seeds'][variant]}
            passed = all(saved[name].get('value') == value and saved[name].get('uses_attribute') is False
                         for name, value in expected.items())
        rows.append({'collection': collection_name, 'variant': variant, 'saved_inputs': saved, 'passed': passed})
        if not passed:
            errors.append('Detailed sample collection/binding differs: ' + collection_name)
    return rows, errors


def inspect_family(family, smoke=False):
    import bpy
    from mathutils.bvhtree import BVHTree
    row = {'id': family['id'], 'errors': [], 'combinations': [], 'state_boundaries': [], 'repeats': []}
    row['flow'], source, detailed = inspect_flow(family)
    row['errors'].extend(row['flow']['errors'])
    row['samples'], errors = _samples(family, detailed)
    row['errors'].extend(errors)
    control = None
    if row['errors']:
        row['passed'] = False
        return row, control
    with Probe(source) as original, Probe(detailed) as candidate:
        structures = list(enumerate(family['structure_seeds']))
        if smoke:
            structures = structures[1:2]
        for mode, structure_seed in structures:
            baseline = {}
            for output in OUTPUTS:
                if output == 'Surface':
                    actual, mesh = _mesh(original, {'Structure Seed': structure_seed}, output)
                    try:
                        signature, names = _face_signature(mesh)
                        baseline[output] = (mesh_record(mesh), named_attributes(mesh))
                        surface_baseline = {'face_sha256': signature, 'face_names': names,
                            'bvh': BVHTree.FromPolygons([v.co[:] for v in mesh.vertices],
                                [list(p.vertices) for p in mesh.polygons], all_triangles=False)}
                    finally:
                        bpy.data.meshes.remove(mesh)
                else:
                    actual, record, attrs = capture(original, {'Structure Seed': structure_seed}, output)
                    baseline[output] = (record, attrs)
            _, source_host_record = original.capture({'Structure Seed': structure_seed}, 'Hosts')
            anchors = _host_positions(source_host_record)
            hashes = []
            for variant, surface_seed in enumerate(family['surface_seeds']):
                values = {'Structure Seed': structure_seed, 'Surface Seed': surface_seed}
                case = {'mode': mode, 'variant': variant, 'structure_seed': structure_seed,
                        'surface_seed': surface_seed, 'outputs': [], 'passed': True}
                state_record = None
                outputs = OUTPUTS if variant == 0 else ('Body Shell', 'Essential Structure', 'Hosts', 'Resolved State', 'Surface')
                for output in outputs:
                    if output == 'Surface':
                        actual, mesh = _mesh(candidate, values, output)
                        try:
                            record, attrs = mesh_record(mesh), named_attributes(mesh)
                            if variant:
                                case['additions'] = additions_check(mesh, family, variant, mode, anchors, surface_baseline)
                        finally:
                            bpy.data.meshes.remove(mesh)
                    else:
                        actual, record, attrs = capture(candidate, values, output)
                    old_record, old_attrs = baseline[output]
                    if output == 'Resolved State':
                        state_record = {**record, 'attributes': attrs}
                        state = state_check(state_record, structure_seed, surface_seed, mode, variant)
                        equal = old_record == record and _old_state_equal(old_attrs, attrs) and state['passed']
                        case['state'] = state
                    elif output == 'Surface' and variant:
                        equal = (record['finite'] and record['materials_valid'] and case['additions']['passed'])
                    else:
                        equal = old_record == record and old_attrs == attrs
                    roundtrip = all(actual.get(name) == value for name, value in values.items())
                    passed = bool(equal and roundtrip)
                    case['outputs'].append({'output': output, 'passed': passed,
                        'mesh_sha256': record_hash(record), 'attributes_sha256': record_hash(attrs),
                        'vertices': record['vertices'], 'faces': record['faces']})
                    case['passed'] = case['passed'] and passed
                    if output == 'Surface':
                        hashes.append(record['geometry_sha256'])
                        surface_hash = record_hash({'mesh': record, 'attributes': attrs})
                if variant and not smoke:
                    _, repeated, repeated_attrs = capture(candidate, values, 'Surface')
                    _, repeat_state = candidate.capture(values, 'Resolved State')
                    repeat_passed = (record_hash({'mesh': repeated, 'attributes': repeated_attrs}) == surface_hash
                                     and repeat_state == {**state_record, 'positions': repeat_state.get('positions')})
                    # capture() and Probe.capture() intentionally differ only by positions.
                    row['repeats'].append({'mode': mode, 'variant': variant, 'passed': repeat_passed})
                    case['passed'] = case['passed'] and repeat_passed
                if control is None:
                    control = (state_record, structure_seed, surface_seed)
                row['combinations'].append(case)
            if len(set(hashes)) != 3:
                row['errors'].append('Surface variants do not produce three distinct actual geometries: mode '+str(mode))
        if not smoke:
            fixed_structure, fixed_surface = family['structure_seeds'][1], family['surface_seeds'][1]
            boundary_values = [({'Structure Seed': seed, 'Surface Seed': fixed_surface}, 'structure') for seed in BOUNDARIES]
            boundary_values += [({'Structure Seed': fixed_structure, 'Surface Seed': seed}, 'surface') for seed in BOUNDARIES]
            _, fixed = candidate.capture({'Structure Seed': fixed_structure, 'Surface Seed': fixed_surface}, 'Resolved State')
            fixed_variant = state_check(fixed, fixed_structure, fixed_surface)
            for values, channel in boundary_values:
                actual, record = candidate.capture(values, 'Resolved State')
                result = state_check(record, values['Structure Seed'], values['Surface Seed'])
                isolated = (result['variant'] == fixed_variant['variant'] if channel == 'structure'
                            else result['mode'] == fixed_variant['mode'])
                passed = result['passed'] and isolated and actual == values
                row['state_boundaries'].append({**result, 'channel': channel, 'other_channel_isolated': isolated, 'passed': passed})
    if any(not case['passed'] for case in row['combinations']):
        row['errors'].append('A finite structure/surface combination failed independent equivalence or assembly checks')
    if any(not case['passed'] for case in row['state_boundaries']):
        row['errors'].append('A signed-int32 boundary or seed-channel isolation check failed')
    row['passed'] = not row['errors'] and len(row['combinations']) == (3 if smoke else 9)
    return row, control


def reader_controls(document, record, structure_seed, surface_seed):
    rows = [{'name': 'normal_state_accepted', 'passed': state_check(record, structure_seed, surface_seed)['passed']}]
    for name, field, value in (('missing_surface_seed_rejected', 'b3_surface_seed', None),
            ('illegal_surface_variant_rejected', 'b3_surface_variant', 3),
            ('wrong_surface_legal_mask_rejected', 'b3_surface_legal_mask', 3)):
        changed = json.loads(json.dumps(record))
        if value is None:
            changed['attributes'].pop(field, None)
        else:
            changed['attributes'][field]['values'] = [value]
        rows.append({'name': name, 'passed': not state_check(changed, structure_seed, surface_seed)['passed']})
    for name in ('wrong_host_rejected', 'unknown_schema_rejected'):
        changed = json.loads(json.dumps(document))
        if name == 'wrong_host_rejected':
            changed['families'][0]['assets']['variants'][1]['hosts'][0]['slot'] = 999
        else:
            changed['schema'] += '-unknown'
        rejected = False
        try:
            validate_document(changed, 'smoke', 'all')
        except (ValueError, IndexError, KeyError, TypeError):
            rejected = True
        rows.append({'name': name, 'passed': rejected})
    return {'passed': all(row['passed'] for row in rows), 'controls': rows,
            'scope': 'One in-memory positive/negative State and contract control set; no additional GN evaluation.'}


def baseline_evidence():
    import bpy
    folder = ROOT/'Data/261006-PCG/reports/batch3-seeds'
    evidence_path, quality_path = folder/'evidence-v1.json', folder/'validation-v1.json'
    evidence, quality = read_json(evidence_path), read_json(quality_path)
    binding = next((row for row in evidence.get('records', evidence.get('reports', []))
                    if row['path'] == quality_path.relative_to(ROOT).as_posix()), None)
    blender = {'version': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
    if (not evidence.get('passed') or binding is None or not verify_file(binding)
            or not quality.get('passed') or quality.get('candidate', {}).get('sha256') != SOURCE_SHA
            or quality.get('blender') != blender or not quality.get('retained', {}).get('passed')
            or not quality.get('baseline_reuse', {}).get('passed')):
        raise ValueError('Locked Structure Seed source lacks intact matching-build accepted QA evidence')
    return {'passed': True, 'quality_report': binding, 'evidence': file_record(evidence_path),
            'scope': 'Accepted seeded source and its retained deterministic/visual chain; originals are signed and unchanged outputs compared here. New additions alone receive topology and contact checks.'}


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', required=True)
    parser.add_argument('--source', default=SOURCE)
    parser.add_argument('--report', required=True)
    parser.add_argument('--scope', choices=('all', 'six', *FAMILIES), default='all')
    parser.add_argument('--mode', choices=('smoke', 'full'), default='full')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if bpy.data.filepath:
        raise ValueError('Use an independent factory-startup Blender process')
    source, candidate = (resolve_project_path(value, ROOT) for value in (args.source, args.candidate))
    if source == candidate or not candidate.is_file() or candidate.suffix.lower() != '.blend':
        raise ValueError('Candidate must be a separate existing blend')
    before_source, before_candidate = file_record(source), file_record(candidate)
    if before_source['sha256'] != SOURCE_SHA:
        raise ValueError('Source must match the locked accepted Structure Seed bytes')
    report_path = output_path(args.report, root=ROOT,
        allowed_root='Data/261006-PCG/reports/batch3-surfaces', protected=(source, candidate, Path(__file__)))
    report = {'schema': 'pcg.batch3-surface-seed-independent-qa/v1',
        'created_utc': datetime.now(timezone.utc).isoformat(), 'mode': args.mode, 'scope': args.scope,
        'candidate': before_candidate, 'source': before_source, 'reader': file_record(Path(__file__)),
        'families': [], 'errors': [], 'passed': False,
        'limitations': ['Fixed accepted dimensions and upper structure; exactly three base and three Surface states per family.',
            'Finite contact rays check declared backing positions; they are sampled evidence rather than exhaustive mesh contact proof.',
            'New pieces remain within reader-owned narrow host envelopes; original body, essential structure and hosts remain exact.',
            'Signed-int32 boundaries receive typed State/channel-isolation checks only; not all int32 seeds are evaluated.',
            'Smoke checks three Surface states at one base state; full checks all 54 finite combinations.',
            'No roof randomization, arbitrary dimensions, production registration or new visual acceptance certified by this reader.',
            'No generator is imported and this process never saves a blend.']}
    started = time.perf_counter()
    try:
        report['baseline_reuse'] = baseline_evidence()
        bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False)
        retained_before = surface_retained_snapshot()
        bpy.ops.wm.open_mainfile(filepath=str(candidate), load_ui=False)
        retained_after = surface_retained_snapshot(retained_before)
        report['retained'] = {'passed': retained_before == retained_after,
            'source_sha256': record_hash(retained_before), 'candidate_sha256': record_hash(retained_after),
            'source': retained_before}
        if not report['retained']['passed']:
            report['errors'].append('An accepted reference, definition, asset, material, sample or original scene membership changed')
        report['blender'] = {'version': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode('ascii', errors='replace')}
        text = bpy.data.texts.get(TEXT)
        if text is None:
            raise ValueError('Missing saved Surface Seed manifest')
        document = json.loads(text.as_string())
        families = validate_document(document, args.mode, args.scope)
        report['contract_sha256'] = record_hash(document)
        controls_pending = args.mode == 'full'
        for family in families:
            row, control = inspect_family(family, smoke=args.mode == 'smoke')
            report['families'].append(row)
            if controls_pending and control:
                report['reader_controls'] = reader_controls(document, *control)
                controls_pending = False
                if not report['reader_controls']['passed']:
                    report['errors'].append('Focused independent reader controls failed')
            print('__SURFACE_FAMILY_READER__', {'id': row['id'], 'passed': row['passed'], 'errors': row['errors']}, flush=True)
        if any(not family['passed'] for family in report['families']):
            report['errors'].append('One or more Surface families failed')
        report['passed'] = not report['errors'] and bool(report['families'])
    except Exception as exc:
        report['errors'].append(type(exc).__name__+': '+str(exc))
    after_source, after_candidate = file_record(source), file_record(candidate)
    report.update(candidate_after=after_candidate, source_after=after_source,
        source_bytes_unchanged=before_source == after_source, candidate_bytes_unchanged=before_candidate == after_candidate,
        elapsed_seconds=time.perf_counter()-started, saved_blend=False)
    report['passed'] = report['passed'] and report['source_bytes_unchanged'] and report['candidate_bytes_unchanged']
    write_json(report_path, report)
    print('__SURFACE_PILOT_QA__', {'passed': report['passed'], 'families': len(report['families']), 'errors': report['errors']}, flush=True)
    if not report['passed']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
