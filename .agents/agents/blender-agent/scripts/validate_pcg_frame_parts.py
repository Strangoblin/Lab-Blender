"""Read-only native-GN certification of every currently eligible frame part.

The finite catalog is exercised on one temporary holder, with compatible
structure locks. Every linked Parts.install picker is forced to each source
member by its actual InstanceOnPoints input. Unlinked/frozen balcony pickers
retain their public member 0; hidden source alternatives are not certified.
No blend is saved. Run with factory startup, background and disable-autoexec.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback

import bpy
from mathutils import Euler, Vector
from mathutils.kdtree import KDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_frame_core as frame_core
import pcg_frame_surfaces as surfaces
from integrate_modular_pcg import legacy_snapshot
from validate_building_pcg import interface_sockets, set_modifier_value
from validate_pcg_frames import (Checks, Router, face_value,
    host_surface_records, opening_rays, courtyard_passage_rays,
    roof_equipment_contracts, host_contracts)
from validate_pcg_structures import point_records, topology


def reachable_trees(root):
    found, pending = {}, [root]
    while pending:
        tree = pending.pop()
        if tree.as_pointer() in found:
            continue
        found[tree.as_pointer()] = tree
        pending.extend(n.node_tree for n in tree.nodes
                       if n.bl_idname == 'GeometryNodeGroup' and n.node_tree)
    return list(found.values())


def upstream_nodes(socket):
    """Inspect actual library sources; stop cycles, retain source identity."""
    pending = [link.from_node for link in socket.links]
    visited, nodes = set(), []
    while pending:
        node = pending.pop()
        if node.as_pointer() in visited:
            continue
        visited.add(node.as_pointer())
        nodes.append(node)
        pending.extend(link.from_node for inp in node.inputs for link in inp.links)
    return nodes


def source_library(tree, family):
    libraries = [n for n in tree.nodes
                 if n.bl_idname == 'GeometryNodeGeometryToInstance'
                 and n.label == family + ' compatible variants']
    if len(libraries) != 1:
        raise RuntimeError(f'{tree.name}: no unique source library for {family}')
    links = list(libraries[0].inputs['Geometry'].links)
    members = []
    for link in links:
        nodes = [link.from_node]
        nodes += [p for inp in link.from_node.inputs for p in upstream_nodes(inp)]
        variants = [n.inputs['Value'].default_value for n in nodes
                    if n.bl_idname == 'GeometryNodeStoreNamedAttribute'
                    and n.inputs['Name'].default_value == 'pcg_variant_id'
                    and not n.inputs['Value'].is_linked]
        objects = {n.inputs['Object'].default_value.name:
                   n.inputs['Object'].default_value for n in nodes
                   if n.bl_idname == 'GeometryNodeObjectInfo'
                   and n.inputs['Object'].default_value is not None}
        if len(set(variants)) != 1 or len(objects) != 1:
            raise RuntimeError(f'{tree.name}/{family}: ambiguous real member source')
        obj = next(iter(objects.values()))
        identity = all(abs(obj.matrix_world[i][j] - (1. if i == j else 0.)) < 1e-7
                       for i in range(4) for j in range(4))
        if obj.type != 'MESH' or not identity or len(obj.modifiers):
            raise RuntimeError('Certificate requires an unmodified normalized identity source mesh: ' + obj.name)
        dims = list(surfaces.low._asset_dimensions(obj))
        if len(dims) != 3 or not all(math.isfinite(value) and value > 0 for value in dims):
            raise RuntimeError('Missing positive nominal source dimensions: ' + obj.name)
        members.append(dict(variant=int(variants[0]), object=obj.name,
                            part_key=obj.get('pcg_part_key'),
                            dimensions=dims,
                            dimensions_basis=('pcg_part_dimensions' if 'pcg_part_dimensions' in obj
                                              else 'measured source mesh bounds'),
                            normalized_identity_mesh=True,
                            vertices=len(obj.data.vertices), faces=len(obj.data.polygons)))
    members.sort(key=lambda m: m['variant'])
    if [m['variant'] for m in members] != list(range(len(links))):
        raise RuntimeError(f'{tree.name}/{family}: source variant range not contiguous')
    return members


class ForcedPickers:
    """Mutate only new installation sockets, restoring every link/default."""
    def __init__(self, type_tree):
        self.pickers, self.families = [], {}
        self.trees = reachable_trees(type_tree)
        self.active_trees = None
        for tree in self.trees:
            for node in tree.nodes:
                suffix = ' on independent hosts'
                if node.bl_idname != 'GeometryNodeInstanceOnPoints' or not node.label.endswith(suffix):
                    continue
                if not tree.name.startswith('PCGF_'):
                    raise RuntimeError('Refusing to override mature tree ' + tree.name)
                family = node.label[:-len(suffix)]
                members = source_library(tree, family)
                index = node.inputs['Instance Index']
                constant_zero = (len(index.links) == 1
                    and index.links[0].from_node.bl_idname == 'FunctionNodeInputInt'
                    and index.links[0].from_node.integer == 0)
                if not index.is_linked:
                    raise RuntimeError('Unlinked implicit Instance Index cannot certify a frozen member in ' + tree.name)
                frozen = constant_zero
                spec = dict(family=family, family_id=surfaces.FAMILY_IDS[family],
                            members=members, eligible=[0] if frozen else list(range(len(members))),
                            frozen=frozen)
                previous = self.families.get(family)
                if previous is not None and previous != spec:
                    raise RuntimeError('Inconsistent eligible source library: ' + family)
                self.families[family] = spec
                self.pickers.append((tree, node, index, family, frozen))
        if not self.pickers:
            raise RuntimeError('No real Parts.install pickers found for ' + type_tree.name)

    def activate_candidate(self, profile_id, candidate):
        shapes = [tree for tree in self.trees
                  if tree.get('pcgf_building_type') == profile_id
                  and tree.get('pcgf_frame_candidate_id') == candidate['frame_candidate_id']
                  and tree.get('pcgf_roof') == candidate['roof']]
        if len(shapes) != 1:
            raise RuntimeError('No unique native shape graph for ' + candidate['id'])
        self.active_trees = {tree.as_pointer() for tree in reachable_trees(shapes[0])}
        if not any(tree.as_pointer() in self.active_trees for tree, *_ in self.pickers):
            raise RuntimeError('Candidate has no actual installation pickers')

    @contextmanager
    def member(self, ordinal):
        snapshots = []
        constants = {}
        try:
            for tree, node, socket, family, frozen in self.pickers:
                if self.active_trees is not None and tree.as_pointer() not in self.active_trees:
                    continue
                snapshots.append((tree, socket, socket.default_value,
                                  [(l.from_socket, l.to_socket) for l in socket.links]))
                if frozen:
                    continue
                for link in list(socket.links):
                    tree.links.remove(link)
                selected = min(ordinal, len(self.families[family]['members']) - 1)
                key = (tree.as_pointer(), selected)
                if key not in constants:
                    constant = tree.nodes.new('FunctionNodeInputInt')
                    constant.name = '__PCGF_PARTS_EXPLICIT_MEMBER_' + str(selected)
                    constant.integer = selected
                    constants[key] = (tree, constant)
                # An unlinked Instance Index socket has the implicit Index
                # field in Blender 5.2. A default value does not force a member.
                tree.links.new(constants[key][1].outputs[0], socket)
                tree.update_tag()
            yield
        finally:
            for tree, socket, default, links in snapshots:
                for link in list(socket.links):
                    tree.links.remove(link)
                socket.default_value = default
                for source, target in links:
                    tree.links.new(source, target)
                tree.update_tag()
            for tree, constant in constants.values():
                tree.nodes.remove(constant)
            for tree, socket, default, links in snapshots:
                actual = [(l.from_socket.as_pointer(), l.to_socket.as_pointer()) for l in socket.links]
                expected = [(a.as_pointer(), b.as_pointer()) for a, b in links]
                if socket.default_value != default or actual != expected:
                    raise RuntimeError('Failed restoring forced picker socket ' + tree.name)


def compatible_parameters(profile, candidate):
    pid = profile['id']
    parameters = dict(profile['preset'], **candidate['parameters'])
    parameters.update({'Variation': True, 'Details': True, 'Seed': 7,
                       'Density Mode': 3})
    if pid in (0, 7):
        parameters['Bay Mode'] = 2
    if pid in (3, 6):
        parameters['Balcony Mode'] = 2
    if pid in (4, 5, 6):
        parameters['Mechanical Mode'] = 2
    return parameters


def exact_source_geometry(mesh, faces, source, expected, tolerance=.0002):
    """Match physical source vertices and every source face at 0.2 mm tolerance.

    Co-located primitive vertices share a spatial class. Coordinate classes
    allow native RealizeInstances to reorder vertices while retaining every
    source face; signed-volume/closedness is checked independently.
    """
    indices = {i for face in faces for i in face.vertices}
    if not expected or not indices:
        return dict(passed=False, reason='empty source or assembly')
    tree = KDTree(len(expected))
    for index, point in enumerate(expected):
        tree.insert(point, index)
    tree.balance()
    classes = [min(item[1] for item in tree.find_range(point, tolerance))
               for point in expected]
    mapping, maximum, unmatched = {}, 0., []
    for index in indices:
        _, match, distance = tree.find(mesh.vertices[index].co)
        maximum = max(maximum, distance)
        if distance > tolerance:
            unmatched.append(index)
        else:
            mapping[index] = classes[match]
    expected_faces = Counter(tuple(sorted(classes[i] for i in face.vertices))
                             for face in source.data.polygons)
    actual_faces = Counter(tuple(sorted(mapping.get(i, -1) for i in face.vertices))
                           for face in faces)
    passed = (not unmatched and len(indices) == len(expected)
              and actual_faces == expected_faces)
    return dict(passed=passed, tolerance_m=tolerance,
                installed_vertices=len(indices), source_vertices=len(expected),
                maximum_vertex_error_m=round(maximum, 8), unmatched_vertices=len(unmatched),
                missing_source_faces=sum((expected_faces - actual_faces).values()),
                unexpected_installed_faces=sum((actual_faces - expected_faces).values()))


def actual_members(mesh, hosts, families, ordinal, state):
    """Use installed FACE channels, not defaults on joined body/cap faces."""
    byhost = {h['host_id']: h for h in hosts}
    byfamily = {s['family_id']: s for s in families.values()}
    installed = defaultdict(lambda: defaultdict(int))
    installed_faces = defaultdict(list)
    errors = []
    for face in mesh.polygons:
        channel = face_value(mesh, 'pcg_channel_id', face, 0)
        if not channel:
            continue
        ident = face_value(mesh, 'pcg_host_id', face, 0)
        variant = face_value(mesh, 'pcg_variant_id', face, None)
        host, spec = byhost.get(ident), byfamily.get(channel)
        if host is None or spec is None:
            errors.append(dict(face=face.index, reason='unknown installed host/channel',
                               host=ident, channel=channel))
            continue
        expected = 0 if spec['frozen'] else min(ordinal, len(spec['members']) - 1)
        if host['allowed_family'] != channel or variant != expected:
            errors.append(dict(face=face.index, reason='real installed family/member mismatch',
                               host=ident, family=channel, variant=variant, expected=expected))
        installed[ident][variant] += 1
        installed_faces[ident].append(face)
    missing = [h['host_id'] for h in hosts
               if h['allowed_family'] in byfamily and h['host_id'] not in installed]
    if missing:
        errors.append(dict(reason='real assembly absent on eligible host', hosts=missing[:24]))
    coverage = defaultdict(lambda: defaultdict(lambda: dict(hosts=0, faces=0)))
    geometry_records = []
    mirror = -1 if state.get('resolved_mirror', 0) else 1
    for ident, variants in installed.items():
        family = byhost[ident]['allowed_family']
        for variant, count in variants.items():
            coverage[family][variant]['hosts'] += 1
            coverage[family][variant]['faces'] += count
            spec = byfamily[family]
            member = next((m for m in spec['members'] if m['variant'] == variant), None)
            if member is None or count != member['faces']:
                errors.append(dict(host=ident, family=family, variant=variant,
                    reason='installed assembly does not retain complete real source faces',
                    faces=count, source_faces=None if member is None else member['faces']))
                continue
            host = byhost[ident]
            source = bpy.data.objects[member['object']]
            dims = spec['members'][0]['dimensions']
            scale_x = host['nominal_size'][0] / dims[0]
            scale_z = host['nominal_size'][2] / dims[2]
            orientation = Euler(host['orientation'], 'XYZ').to_matrix()
            origin = Vector(host['position'])
            expected = [origin + orientation @ Vector((
                mirror * v.co.x * scale_x, v.co.y, v.co.z * scale_z))
                for v in source.data.vertices]
            faces = [face for face in installed_faces[ident]
                     if face_value(mesh, 'pcg_variant_id', face) == variant]
            physical = exact_source_geometry(mesh, faces, source, expected)
            geometry_records.append(dict(host=ident, family=family, variant=variant, **physical))
            if not physical['passed']:
                errors.append(dict(host=ident, family=family, variant=variant,
                    reason='actual source geometry is not correctly installed on its host', **physical))
    return dict(coverage={str(k): {str(v): data for v, data in values.items()}
                          for k, values in coverage.items()},
                installed_hosts=len(installed), source_geometry_checks=len(geometry_records),
                source_geometry_passed=sum(r['passed'] for r in geometry_records),
                source_geometry_tolerance_m=.0002,
                maximum_source_vertex_error_m=max((r.get('maximum_vertex_error_m', 0.)
                    for r in geometry_records), default=0.),
                failures=len(errors), examples=errors[:24])


def fixed_equipment_sources(type_tree):
    """A direct HVAC source has no public variant picker or variant ID."""
    sources = {}
    for tree in reachable_trees(type_tree):
        for node in tree.nodes:
            if node.bl_idname != 'GeometryNodeInstanceOnPoints' or node.label != 'Installed roof service':
                continue
            objects = [n.inputs['Object'].default_value
                       for n in upstream_nodes(node.inputs['Instance'])
                       if n.bl_idname == 'GeometryNodeObjectInfo'
                       and n.inputs['Object'].default_value is not None]
            if len(objects) != 1 or objects[0].get('pcg_part_key') != 'Common_RoofHVAC':
                raise RuntimeError('Unrecognised fixed equipment source in ' + tree.name)
            source = objects[0]
            identity = all(abs(source.matrix_world[i][j] - (1. if i == j else 0.)) < 1e-7
                           for i in range(4) for j in range(4))
            if source.type != 'MESH' or not identity or len(source.modifiers):
                raise RuntimeError('Fixed equipment source is not an unmodified normalized identity mesh: ' + source.name)
            sources[objects[0].name] = objects[0]
    if len(sources) > 1:
        raise RuntimeError('Multiple fixed HVAC sources are not covered by this certificate')
    return next(iter(sources.values())) if sources else None


def actual_fixed_equipment(mesh, hosts, source, state):
    equipment = [h for h in hosts if h['host_role'] == 6]
    errors, records = [], []
    if equipment and source is None:
        return dict(failures=1, examples=['No actual fixed source node'], records=[])
    mirror = -1 if state.get('resolved_mirror', 0) else 1
    rotation = Euler((0., 0., state.get('requested_street_rotation', 0) * math.pi / 2), 'XYZ').to_matrix()
    for host in equipment:
        faces = [p for p in mesh.polygons
                 if face_value(mesh, 'pcg_host_id', p, 0) == host['host_id']]
        indices = {i for p in faces for i in p.vertices}
        actual = [mesh.vertices[i].co for i in indices]
        origin = Vector(host['position'])
        expected = [origin + rotation @ Vector((mirror * v.co.x, v.co.y, v.co.z))
                    for v in source.data.vertices]
        def bounds(vertices):
            return [[min(v[k] for v in vertices) for k in range(3)],
                    [max(v[k] for v in vertices) for k in range(3)]] if vertices else None
        real_bounds, source_bounds = bounds(actual), bounds(expected)
        same_bounds = (real_bounds is not None and all(
            abs(real_bounds[i][j] - source_bounds[i][j]) < .0002
            for i in (0, 1) for j in range(3)))
        physical = exact_source_geometry(mesh, faces, source, expected)
        complete = (host['allowed_family'] == 14 and len(faces) == len(source.data.polygons)
                    and len(indices) == len(source.data.vertices) and same_bounds
                    and physical['passed'])
        if not complete:
            errors.append(dict(host=host['host_id'], reason='fixed source assembly incomplete or wrongly transformed'))
        records.append(dict(host=host['host_id'], family=14, source_object=source.name,
                            part_key=source.get('pcg_part_key'),
                            public_picker_variant=None, faces=len(faces), vertices=len(indices),
                            source_faces=len(source.data.polygons), source_vertices=len(source.data.vertices),
                            actual_bounds=real_bounds, expected_source_bounds=source_bounds,
                            physical_source_geometry=physical,
                            complete=complete))
    return dict(failures=len(errors), examples=errors[:24], records=records)


def verify(profile_filter=None):
    checks = Checks()
    scene = bpy.data.scenes['PCG_Frame_Lab']
    catalog = json.loads(scene['pcgf_manifest_json'])
    checks.catalog_sha256 = hashlib.sha256(json.dumps(catalog, sort_keys=True).encode()).hexdigest()
    checks.stage = catalog['stage']
    profiles = catalog['profiles']
    if profile_filter is not None:
        profiles = [p for p in profiles if p['id'] in profile_filter]
    checks.check('catalog/nonempty_profile_selection', bool(profiles))
    if profile_filter is None:
        checks.check('scope/all_eight_profile_ids', sorted(p['id'] for p in profiles) == list(range(8)))
        checks.check('scope/full_stage_three', catalog['stage'] == 3)
    tree = bpy.data.node_groups['PCG_Building_Frames']
    saved_scene = bpy.context.window.scene
    initial_trees = {g.as_pointer() for g in bpy.data.node_groups}
    router = temporary_scene = holder_mesh = holder = None
    expected_global, actual_global = defaultdict(set), defaultdict(set)
    checks.source_libraries = []
    try:
        router = Router(tree)
        temporary_scene = bpy.data.scenes.new('__PCGF_PARTS_CERTIFICATION')
        holder_mesh = bpy.data.meshes.new('__PCGF_PARTS_HOLDER_MESH')
        holder = bpy.data.objects.new('__PCGF_PARTS_HOLDER', holder_mesh)
        temporary_scene.collection.objects.link(holder)
        modifier = holder.modifiers.new('Temporary frame parts certification', 'NODES')
        modifier.node_group = tree
        for name, socket in interface_sockets(tree).items():
            set_modifier_value(modifier, socket, socket.default_value)
        bpy.context.window.scene = temporary_scene
        for profile in profiles:
            pid = profile['id']
            expected_candidates = {(row['id'], roof)
                for row in frame_core.candidates(pid, catalog['stage'])
                for roof in frame_core.ROOFS[pid]}
            actual_candidates = [(row['frame_candidate_id'], row['roof'])
                                 for row in profile['candidates']]
            checks.check(f'{pid}/all_native_canonical_frame_roof_candidates',
                set(actual_candidates) == expected_candidates
                and len(actual_candidates) == len(expected_candidates),
                dict(expected=sorted(expected_candidates), actual=actual_candidates))
            force = ForcedPickers(bpy.data.node_groups[profile['group']])
            fixed_source = fixed_equipment_sources(bpy.data.node_groups[profile['group']])
            checks.source_libraries.append(dict(profile=pid,
                libraries=list(force.families.values()), picker_count=len(force.pickers)))
            max_members = max(len(s['eligible']) for s in force.families.values())
            def mesh(output, parameters):
                with router.use(holder, modifier, output, parameters):
                    # Router.use already updates the dependency graph. Calling
                    # read_mesh would tag the same holder and evaluate it twice.
                    graph = bpy.context.evaluated_depsgraph_get()
                    return bpy.data.meshes.new_from_object(holder.evaluated_get(graph),
                        preserve_all_data_layers=True, depsgraph=graph)
            def points(output, parameters):
                data = mesh(output, parameters)
                try:
                    return point_records(data)
                finally:
                    bpy.data.meshes.remove(data)
            for candidate in profile['candidates']:
                force.activate_candidate(pid, candidate)
                parameters = compatible_parameters(profile, candidate)
                name = f'{pid}/candidate-{candidate["id"]}'
                states = points('Resolved State', parameters)
                valid = len(states) == 1 and states[0].get('pcg_valid')
                checks.check(name + '/compatible_feature_locks_legal', valid, states)
                if not valid:
                    continue
                state = states[0]
                checks.check(name + '/exact_frame_roof_candidate',
                    state.get('frame_candidate_id') == candidate['frame_candidate_id']
                    and state.get('resolved_roof') == candidate['roof'], state)
                hosts = points('Hosts', parameters)
                families_present = {h['allowed_family'] for h in hosts}
                checks.check(name + '/actual_nonempty_unique_hosts', bool(hosts)
                    and len(hosts) == len({h['host_id'] for h in hosts}))
                if pid in (0, 7):
                    checks.check(name + '/real_projected_bay_host', any(h.get('projection', 0) > .01 for h in hosts))
                if pid in (3, 6):
                    checks.check(name + '/real_balcony_door_and_frozen_rail_hosts',
                        any(h['host_role'] == 3 for h in hosts) and any(h['host_role'] == 4 for h in hosts))
                if pid in (4, 5, 6):
                    checks.check(name + '/real_roof_equipment_host', any(h['host_role'] == 6 for h in hosts))
                expected = {spec['family_id']: set(spec['eligible'])
                            for spec in force.families.values() if spec['family_id'] in families_present}
                for family, variants in expected.items():
                    expected_global[(pid, family)].update(variants)
                candidate_coverage = defaultdict(set)
                body = essential = None
                try:
                    body = mesh('Body Shell', parameters)
                    essential = mesh('Essential Structure', parameters)
                    for output, data in (('Body Shell', body), ('Essential Structure', essential)):
                        audit = topology(data, single=output == 'Body Shell')
                        checks.check(name + '/' + output + '/closed_positive', not audit['errors'], audit['errors'])
                    segments = points('Facade Segments', parameters)
                    host_contracts(checks, name, hosts, segments, body, pid)
                    for ordinal in range(max_members):
                        case_name = name + '/member-' + str(ordinal)
                        with force.member(ordinal):
                            whole = mesh('Geometry', parameters)
                            try:
                                audit = topology(whole)
                                checks.check(case_name + '/actual_whole_closed_positive', not audit['errors'], audit['errors'])
                                host_records, errors = host_surface_records(whole, hosts)
                                checks.check(case_name + '/complete_actual_host_surface_records',
                                             not errors and len(host_records) == len(hosts),
                                             dict(hosts=len(hosts), populated=len(host_records), errors=errors))
                                members = actual_members(whole, hosts, force.families, ordinal, state)
                                checks.check(case_name + '/actual_installed_family_variant_ids',
                                             not members['failures'], members)
                                if members['failures']:
                                    print('__PCGF_PARTS_MEMBER_FAILURE__' + json.dumps(dict(
                                        case=case_name, coverage=members['coverage'],
                                        examples=members['examples'][:3])), flush=True)
                                for family, variants in members['coverage'].items():
                                    candidate_coverage[int(family)].update(int(v) for v in variants)
                                    actual_global[(pid, int(family))].update(int(v) for v in variants)
                                rays = opening_rays(whole, hosts)
                                checks.check(case_name + '/actual_entry_and_balcony_door_rays', rays['passed'], rays)
                                court = courtyard_passage_rays(whole, state)
                                checks.check(case_name + '/actual_court_tunnel_upper_bridge_rays', court['passed'], court)
                                roof_equipment_contracts(checks, case_name, whole, body, essential, hosts, state)
                                fixed = actual_fixed_equipment(whole, hosts, fixed_source, state)
                                checks.check(case_name + '/actual_complete_fixed_equipment_source',
                                             not fixed['failures'], fixed)
                                checks.cases.append(dict(name=case_name, profile=pid,
                                    candidate=candidate['id'], requested_member=ordinal,
                                    parameters=parameters, resolved=state,
                                    host_count=len(hosts), source_member_coverage=members,
                                    entrance_and_balcony_rays=rays,
                                    courtyard_tunnel_rays=court,
                                    fixed_equipment_source=fixed,
                                    vertices=len(whole.vertices), faces=len(whole.polygons)))
                                print('__PCGF_PARTS_CASE__' + case_name, flush=True)
                            finally:
                                bpy.data.meshes.remove(whole)
                    checks.check(name + '/every_eligible_real_host_member_covered',
                        all(candidate_coverage[f] == variants for f, variants in expected.items()),
                        dict(expected={str(k): sorted(v) for k, v in expected.items()},
                             actual={str(k): sorted(v) for k, v in candidate_coverage.items()}))
                finally:
                    if body is not None:
                        bpy.data.meshes.remove(body)
                    if essential is not None:
                        bpy.data.meshes.remove(essential)
            expected_families = {s['family_id'] for s in force.families.values()}
            observed_families = {family for (profile_id, family) in expected_global if profile_id == pid}
            checks.check(f'{pid}/every_current_public_part_family_has_real_hosts',
                         expected_families == observed_families,
                         dict(expected=sorted(expected_families), actual=sorted(observed_families)))
        checks.coverage = [dict(profile=pid, family=family, expected=sorted(variants),
                              actual=sorted(actual_global[(pid, family)]))
                           for (pid, family), variants in sorted(expected_global.items())]
        checks.check('coverage/every_public_source_member_installed_on_real_hosts',
                     bool(expected_global) and expected_global == actual_global, checks.coverage)
    finally:
        bpy.context.window.scene = saved_scene
        if holder is not None:
            bpy.data.objects.remove(holder, do_unlink=True)
        if holder_mesh is not None:
            bpy.data.meshes.remove(holder_mesh)
        if temporary_scene is not None:
            bpy.data.scenes.remove(temporary_scene)
        if router is not None:
            router.close()
        else:
            # Router may fail part way through cloning a malformed source.
            for group in list(bpy.data.node_groups):
                if group.as_pointer() not in initial_trees and group.name.startswith('__PCGF_VERIFY_'):
                    bpy.data.node_groups.remove(group)
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--profiles', help='Comma-separated type IDs; diagnostic subset only.')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    source = Path(bpy.data.filepath).resolve()
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    baseline_path = base.PCG_ROOT / 'manifests/baselines/261006-PCG.frame.legacy-baseline.json'
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
    old_state = legacy_snapshot(baseline['names'])
    report = dict(source=str(source), source_sha256=before, read_only=True,
                  checked_at_utc=datetime.now(timezone.utc).isoformat(),
                  diagnostic_subset=bool(args.profiles),
                  scope='Every canonical frame/roof at its declared preset envelope, levels and pose; compatible fine density, terrace bay, Japanese balcony and modern roof-equipment locks; every current public picker member on real hosts, with source vertex/face geometry matching at 0.2 mm tolerance; frozen balcony member 0 only; fixed HVAC source separately certified')
    try:
        profiles = {int(p) for p in args.profiles.split(',')} if args.profiles else None
        checks = verify(profiles)
        checks.check('legacy/mature_datablocks_preserved', legacy_snapshot(baseline['names']) == old_state)
        checks.check('legacy/accepted_baseline_exact', old_state == baseline)
        report.update(tests=checks.tests, cases=checks.cases,
                      source_libraries=checks.source_libraries, coverage=checks.coverage,
                      stage=checks.stage, catalog_content_sha256=checks.catalog_sha256,
                      passed=all(t['passed'] for t in checks.tests),
                      total_checks=len(checks.tests),
                      passed_checks=sum(t['passed'] for t in checks.tests),
                      total_cases=len(checks.cases))
    except Exception:
        report.update(passed=False, exception=traceback.format_exc())
        print(report['exception'], flush=True)
    report['file_unchanged'] = before == hashlib.sha256(source.read_bytes()).hexdigest()
    report['passed'] = report['passed'] and report['file_unchanged']
    target = (base.ROOT / args.report).resolve()
    if target == source:
        raise RuntimeError('Report must not replace source blend')
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCGF_PARTS_VERIFY__' + json.dumps({k: report.get(k) for k in
          ('source_sha256', 'passed', 'total_checks', 'passed_checks', 'total_cases', 'file_unchanged')}), flush=True)
    if not report['passed']:
        raise RuntimeError('Frame part certification failed; see ' + str(target))


if __name__ == '__main__':
    main()
