"""Independent, read-only verification of saved frame-composition PCG files.

Forces the finite frame candidates, examines evaluated geometry rather than
cached object properties, and proves three independent random streams. Doors
must have real hosts AND nonzero physical rays. Empty door collections never
pass. Courtyard/passage tests include vertical and horizontal rays and the
upper bridge, rather than accepting a bounding box as evidence of access.

Run in a fresh Blender process with --factory-startup --background FILE and
--python-exit-code 1 --python THIS -- --report PATH [--stage 1|2|3].
This script changes only temporary groups and modifier values in memory. It
never saves a blend, alters its input bytes, or connects to an editor.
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

import bmesh
import bpy
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_lowrise_variation as surface
from integrate_modular_pcg import legacy_snapshot
from validate_building_pcg import (audit_node_trees, interface_sockets,
    modifier_value, refresh, set_modifier_value)
from validate_pcg_structures import point_records, read_mesh, topology
from validate_pcg_variation import _geometry_hash, _hash, _appearance

SEEDS = (0, 1, 7, 19, 41, 73, 99)
STAGE_TOPOLOGIES = {1: {0, 1}, 2: {0, 1, 2, 3, 4},
                    3: {0, 1, 2, 3, 4, 5, 6}}
HOST_FIELDS = ('host_id', 'host_role', 'unit_id', 'floor_id', 'facade_id',
    'semantic_slot', 'support_id', 'opening_id', 'roof_plane_id',
    'allowed_family', 'nominal_size', 'orientation', 'clearance', 'position',
    'schema_version', 'mass_id', 'arm_id', 'facade_segment_id',
    'level_segment_id', 'roof_patch_id')


def catalog_path(stage):
    filename = (f'261006-PCG.frames-stage{stage}.catalog.json' if stage < 3
                else '261006-PCG.frames.catalog.json')
    return base.PCG_ROOT / 'catalogs' / filename


class Checks:
    def __init__(self):
        self.tests = []
        self.cases = []

    def check(self, name, passed, evidence=None):
        self.tests.append(dict(name=name, passed=bool(passed), evidence=evidence))
        if not passed:
            print('__PCGF_FAIL__' + name, flush=True)


class Router:
    """Copy/reroute every diagnostic output without writing the source tree."""
    def __init__(self, tree):
        self.tree = tree
        self.copies = {'Geometry': tree}
        self.output_names = [s.name for s in tree.interface.items_tree
            if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT']
        for name in self.output_names:
            if name == 'Geometry':
                continue
            clone = tree.copy()
            clone.name = '__PCGF_VERIFY_' + name
            output = next(n for n in clone.nodes
                if n.bl_idname == 'NodeGroupOutput' and n.is_active_output)
            if not output.inputs[name].links:
                bpy.data.node_groups.remove(clone)
                raise RuntimeError('Unconnected diagnostic output: ' + name)
            source = output.inputs[name].links[0].from_socket
            for link in list(output.inputs['Geometry'].links):
                clone.links.remove(link)
            clone.links.new(source, output.inputs['Geometry'])
            self.copies[name] = clone

    @contextmanager
    def use(self, obj, modifier, output, parameters):
        original = modifier.node_group
        old_sockets = interface_sockets(original)
        saved = {name: modifier_value(modifier, sock)
                 for name, sock in old_sockets.items()}
        try:
            modifier.node_group = self.copies[output]
            sockets = interface_sockets(modifier.node_group)
            unknown = set(parameters) - set(sockets)
            if unknown:
                raise RuntimeError('Unknown frame parameters: ' + str(sorted(unknown)))
            for name, value in dict(saved, **parameters).items():
                set_modifier_value(modifier, sockets[name], value)
            refresh(obj)
            yield
        finally:
            modifier.node_group = original
            for name, value in saved.items():
                set_modifier_value(modifier, old_sockets[name], value)
            # The next use/read performs its own explicit refresh. Restoring
            # an unused output need not rebuild a 60-storey complete exterior.
            obj.update_tag()

    def close(self):
        for name, tree in self.copies.items():
            if name != 'Geometry':
                bpy.data.node_groups.remove(tree)


def face_value(mesh, names, face, default=None):
    if isinstance(names, str):
        names = (names,)
    for name in names:
        attribute = mesh.attributes.get(name)
        if attribute is None:
            continue
        if attribute.domain == 'FACE':
            return attribute.data[face.index].value
        if attribute.domain == 'POINT':
            return attribute.data[face.vertices[0]].value
    return default


def bvh_for(mesh):
    return BVHTree.FromPolygons([v.co for v in mesh.vertices],
        [tuple(p.vertices) for p in mesh.polygons], all_triangles=False)


def material_role(mesh, face):
    if face.material_index >= len(mesh.materials):
        return None
    material = mesh.materials[face.material_index]
    return surface._role(material) if material else None


def opening_rays(mesh, hosts):
    """Require an actual entrance and actual first hits on its own door/glass."""
    entrances = [h for h in hosts if h.get('host_role') == 2]
    access = [h for h in hosts if h.get('host_role') in (2, 3)]
    tree = bvh_for(mesh)
    records = []
    for host in access:
        rot = Euler(host['orientation'], 'XYZ').to_matrix()
        normal = rot @ Vector((0, -1, 0))
        origin = Vector(host['position'])
        size = host['nominal_size']
        reach = .30 if host['host_role'] == 3 else 2.
        # Ordinary glazed double doors have a legitimate central stile; sample
        # the leaves on either side. Timber cottage/lattice leaves keep their
        # actual wood material role, instead of renaming it to make rays pass.
        # The fanlight has a real timber radial divider at its centre. Sample
        # its clear glazed bays while retaining the strict first-hit material,
        # own-host and physical setback checks.
        xs = ((-.24, .12, .24) if host['allowed_family'] == 15 else
              (-.24, .17, .24) if host['allowed_family'] == 2 else
              (-.24, 0., .24))
        for x in xs:
            for z in (.20, .55, .85):
                sample = origin + rot @ Vector((x * size[0], 0, z * size[2]))
                hit, norm, index, distance = tree.ray_cast(
                    sample + normal * reach, -normal, reach + 1.)
                ident = role = None
                passed = False
                if index is not None:
                    face = mesh.polygons[index]
                    ident = face_value(mesh, ('pcg_host_id', 'host_id'), face, 0)
                    role = material_role(mesh, face)
                    # A host-tagged mullion or solid cap is still an obstruction:
                    # ID alone never proves that the door opening is present.
                    allowed={'door','glass'} | ({'wood'} if host['allowed_family'] in (4,8) else set())
                    passed = (ident == host['host_id'] and role in allowed
                              and distance >= reach - .30 - 1e-5)
                records.append(dict(host_id=host['host_id'],
                    host_role=host['host_role'], sample=[x, z], passed=passed,
                    first_hit_host=ident, first_hit_material_role=role,
                    distance=None if hit is None else round(distance, 6)))
    return dict(passed=bool(entrances) and bool(records)
                and all(r['passed'] for r in records),
                entrance_hosts=len(entrances), rays=len(records),
                failures=[r for r in records if not r['passed']][:36])


def host_surface_records(mesh, hosts):
    """Every published host is populated; every tagged part belongs to one."""
    byid = {h['host_id']: h for h in hosts}
    records = {}
    errors = defaultdict(list)
    for face in mesh.polygons:
        ident = face_value(mesh, ('pcg_host_id', 'host_id'), face, 0)
        role = material_role(mesh, face)
        if ident in (0, -1):
            if role in ('door', 'glass'):
                errors['untagged_opening'].append(face.index)
            continue
        if ident not in byid:
            errors['missing_host'].append(dict(face=face.index, host_id=ident))
            continue
        host = byid[ident]
        family = face_value(mesh, 'allowed_family', face)
        # The welded body joins neighbouring reveal/front vertices. POINT
        # family values on those contacts become one of the neighbours even
        # though the explicit FACE host identity remains exact. Family
        # compatibility belongs to the independent installed assemblies;
        # continue to enforce it on every Surface/Essential face and any
        # explicit FACE family declaration on the body itself.
        family_attribute = mesh.attributes.get('allowed_family')
        ambiguous_body_point = (face_value(mesh, 'pcg_role', face, 0) == 1
                                and family_attribute is not None
                                and family_attribute.domain == 'POINT')
        if family not in (None, 0, host['allowed_family']) and not ambiguous_body_point:
            errors['family_mismatch'].append(ident)
        variant = face_value(mesh, ('pcg_variant_id', 'pcgv_variant'), face)
        channel = face_value(mesh, ('pcg_channel_id', 'pcgv_channel'), face)
        item = records.setdefault(ident, dict(faces=0, variants=set(),
            channels=set(), materials=set(), role=host['host_role'],
            family=host['allowed_family']))
        item['faces'] += 1
        item['variants'].add(variant)
        item['channels'].add(channel)
        item['materials'].add(role)
    for ident, host in byid.items():
        if ident not in records:
            errors['unpopulated_host'].append(ident)
        elif host['host_role'] in (1, 2, 3, 5):
            wanted = {'door', 'glass'} if host['host_role'] in (2, 3) else {'glass'}
            if not records[ident]['materials'] & wanted:
                errors['missing_opening_material'].append(ident)
    for record in records.values():
        for name in ('variants', 'channels', 'materials'):
            record[name] = sorted(record[name], key=lambda v: (v is None, str(v)))
    return records, {key: value[:36] for key, value in errors.items()}


def _inside(tree, point, distance):
    """Outward-oriented closed shell: first upward exit implies interior."""
    hit, normal, index, travel = tree.ray_cast(Vector(point), Vector((0, 0, 1)), distance)
    return index is not None and normal.z > 1e-5


def shape_signature(mesh, resolution=12):
    """Normalised occupied composition; excludes palette, aspect and D4 poses."""
    if not mesh.vertices:
        return None
    bounds = [[min(v.co[k] for v in mesh.vertices) for k in range(3)],
              [max(v.co[k] for v in mesh.vertices) for k in range(3)]]
    size = [bounds[1][k] - bounds[0][k] for k in range(3)]
    tree = bvh_for(mesh)
    grids = []
    for z in (.10, .45, .80):
        grids.append(tuple(tuple(int(_inside(tree, (
            bounds[0][0] + size[0] * (x + .5) / resolution,
            bounds[0][1] + size[1] * (y + .5) / resolution,
            bounds[0][2] + size[2] * z), size[2] + 2.))
            for x in range(resolution)) for y in range(resolution)))
    def rotate(grid):
        return tuple(tuple(grid[resolution - 1 - x][y]
            for x in range(resolution)) for y in range(resolution))
    versions = []
    for mirrored in (False, True):
        current = [tuple(tuple(reversed(row)) if mirrored else row for row in g)
                   for g in grids]
        for rotation in range(4):
            versions.append(tuple(current))
            current = [rotate(g) for g in current]
    canonical = min(versions)
    return dict(sha256=_hash(canonical), occupied_samples=sum(
        sum(row) for grid in canonical for row in grid), resolution=resolution,
        heights=[.10, .45, .80])


def courtyard_passage_rays(mesh, state):
    """Physical court emptiness, ground street access and occupied upper ring."""
    frame = int(state['resolved_frame'])
    if frame not in (4, 5):
        return dict(required=False, passed=True, rays=0)
    width, depth = state['frame_width'], state['frame_depth']
    tx, ty = state['frame_tx'], state['frame_ty']
    fh = state['frame_fh']
    height = state['frame_floors'] * fh
    inner = (-width / 2 + tx, width / 2 - tx,
             -depth / 2 + ty, depth / 2 - ty)
    tree = bvh_for(mesh)
    records = []
    mirror = -1. if state.get('resolved_mirror', 0) else 1.
    angle = state.get('requested_street_rotation', 0) * math.pi / 2
    def point(v):
        x, y, z = v
        x *= mirror
        return Vector((x * math.cos(angle) - y * math.sin(angle),
                       x * math.sin(angle) + y * math.cos(angle), z))
    def direction(v):
        return point(v)
    # Avoid trim ledges near inner walls while probing an actual 2D court area.
    for u in (.25, .5, .75):
        for v in (.25, .5, .75):
            x = inner[0] + (inner[1] - inner[0]) * u
            y = inner[2] + (inner[3] - inner[2]) * v
            hit = tree.ray_cast(point((x, y, .08)), direction((0, 0, 1)), height + 20.)
            records.append(dict(test='courtyard_vertical', sample=[x, y],
                passed=hit[2] is None, hit=None if hit[0] is None else list(hit[0])))
    if frame == 5:
        # The passage occupies the middle of the front wing, one floor high.
        # Start on the street and end inside the court. Probe width AND height.
        for x in (-.24 * tx, 0., .24 * tx):
            for z in (.25 * fh, .50 * fh, .75 * fh):
                origin = point((x, -depth / 2 - 2., z))
                reach = ty + 2. + .35
                hit = tree.ray_cast(origin, direction((0, 1, 0)), reach)
                records.append(dict(test='ground_passage', sample=[x, z],
                    passed=hit[2] is None,
                    hit=None if hit[0] is None else list(hit[0])))
        # Deleting the whole front wing would pass the previous rays; prove the
        # bridge still joins the front ring above the passage in three places.
        for x in (-.24 * tx, 0., .24 * tx):
            origin = point((x, -depth / 2 - 1., fh * 1.35))
            hit = tree.ray_cast(origin, direction((0, 1, 0)), ty + 1.3)
            records.append(dict(test='upper_ring_bridge', sample=[x, fh * 1.35],
                passed=hit[2] is not None,
                hit=None if hit[0] is None else list(hit[0])))
        for x in (-.24 * tx, 0., .24 * tx):
            origin = point((x, -depth / 2 + ty * .5, fh * .5))
            hit = tree.ray_cast(origin, direction((0, 0, 1)), fh * .75)
            records.append(dict(test='passage_soffit', sample=[x],
                passed=hit[2] is not None and abs(hit[0].z - fh) < .12,
                hit=None if hit[0] is None else list(hit[0])))
    return dict(required=True, passed=bool(records) and all(r['passed'] for r in records),
                rays=len(records), records=records,
                failures=[r for r in records if not r['passed']])


def _frame_state(state):
    return {k: v for k, v in state.items() if k.startswith('frame_')
            or k in ('resolved_frame', 'resolved_height', 'resolved_mirror',
                     'resolved_ratio', 'schema_version')}


def _candidate_frame(row):
    if 'topology' in row:
        return int(row['topology'])
    if 'frame' in row:
        return int(row['frame'])
    return int(row['parameters']['Frame Mode']) - 1


def carrier_physical_checks(stage=3):
    """Challenge symbolic cut order at every supported arm ratio/level pattern.

    Fixed construction ordering is not evidence that deformed cells stay in
    order. Compare each face's two sides with independently evaluated interval
    occupancy; inspect signed volume and edge use on the actual XYZ mesh too.
    """
    import pcg_frame_carriers as carriers
    failures = []
    cases = faces_checked = 0
    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0])
    def triangle_height(x, y, a, b, c):
        denominator = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(denominator) < 1e-12:
            return None
        u = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / denominator
        v = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / denominator
        if min(u, v, 1. - u - v) < -1e-8:
            return None
        return u * a[2] + v * b[2] + (1. - u - v) * c[2]
    for frame in sorted(STAGE_TOPOLOGIES[stage]):
        modes = (0, 1) if frame in (1, 4) else (1,) if frame == 2 else (0,)
        for mode in modes:
            for roof in (1, 2, 3):
                for rx, ry in ((.24, .30), (.30, .24), (.34, .34)):
                    for floors in (2, 4, 12):
                        if frame == 6 and floors == 2:
                            continue
                        for mirror in (False, True):
                            identity = dict(frame=frame, height_mode=mode, roof=roof,
                                ratios=[rx, ry], floors=floors, mirror=mirror)
                            carrier = carriers.build_carrier(frame, mode, mirror, roof)
                            params = dict(width=31., depth=27., thickness_x=31. * rx,
                                thickness_y=27. * ry, floors=floors,
                                wing_floors=max(1, floors - 1),
                                podium_floors=min(3, floors - 1),
                                floor_height=3.1, roof_height=2.2)
                            physical = carriers.evaluate_carrier(carrier, **params)
                            vertices = physical['vertices']
                            cells = physical['occupancy_cells']
                            roof_triangles = []
                            for patch in physical['roof_patches']:
                                base_z = carriers.evaluate_vertex(carriers.coord(z=patch['level']), **params)[2]
                                for index in patch['face_indices']:
                                    points = [vertices[i] for i in physical['faces'][index]]
                                    for j in range(1, len(points) - 1):
                                        roof_triangles.append((base_z, points[0], points[j], points[j + 1]))
                            def inside(point):
                                if any(all(cell['min'][k] - 1e-9 <= point[k] <= cell['max'][k] + 1e-9
                                           for k in range(3)) for cell in cells):
                                    return True
                                for base_z, a, b, c in roof_triangles:
                                    if point[2] < base_z - 1e-9:
                                        continue
                                    z = triangle_height(point[0], point[1], a, b, c)
                                    if z is not None and point[2] <= z + 1e-9:
                                        return True
                                return False
                            bad_cells = [c.get('cell_id', c.get('id')) for c in cells
                                if any(c['max'][k] <= c['min'][k] for k in range(3))]
                            if bad_cells:
                                failures.append(dict(identity, reason='Nonpositive deformed cell', cells=bad_cells))
                            edges = defaultdict(list)
                            volume = 0.
                            for index, face in enumerate(physical['faces']):
                                points = [vertices[i] for i in face]
                                for a, b in zip(face, face[1:] + face[:1]):
                                    edges[tuple(sorted((a, b)))].append((a, b))
                                for j in range(1, len(points) - 1):
                                    bc = cross(points[j], points[j + 1])
                                    volume += sum(points[0][k] * bc[k] for k in range(3)) / 6.
                                a, b, c = points[:3]
                                normal = cross(tuple(b[k] - a[k] for k in range(3)),
                                               tuple(c[k] - a[k] for k in range(3)))
                                length = math.sqrt(sum(v * v for v in normal))
                                if length < 1e-7:
                                    failures.append(dict(identity, face=index, reason='Degenerate deformed face'))
                                    continue
                                normal = [v / length for v in normal]
                                center = [sum(v[k] for v in points) / len(points) for k in range(3)]
                                outside = [center[k] + normal[k] * .001 for k in range(3)]
                                inward = [center[k] - normal[k] * .001 for k in range(3)]
                                if inside(outside) or not inside(inward):
                                    failures.append(dict(identity, face=index,
                                        reason='Face is not occupied-to-empty boundary',
                                        outward_occupied=inside(outside), inward_occupied=inside(inward)))
                                faces_checked += 1
                            bad_edges = [key for key, uses in edges.items()
                                if len(uses) != 2 or uses[0] != uses[1][::-1]]
                            if bad_edges or volume <= 0:
                                failures.append(dict(identity, reason='Nonclosed/nonpositive deformed shell',
                                    bad_edges=len(bad_edges), volume=volume))
                            cases += 1
    return dict(passed=bool(cases) and not failures, cases=cases,
        face_side_tests=faces_checked, failures=len(failures), first_failures=failures[:24])


def domain_contracts(checks, name, domains, body, state):
    """Inspect geometric carrier contracts independently of generated JSON."""
    masses = domains['Frame Specification']
    segments = domains['Facade Segments']
    access = domains['Access']
    tree = bvh_for(body)
    distance = state['frame_floors'] * state['frame_fh'] + state['frame_rise'] + 10.
    expected = {'mass_id', 'arm_id', 'level_segment_id', 'bounds_min',
                'bounds_max', 'support_id', 'frame_topology', 'height_mode',
                'schema_version'}
    checks.check(name + '/frame_spec_schema', bool(masses)
        and all(expected.issubset(m) and m['schema_version'] == 2 for m in masses))
    cells = []
    for mass in masses:
        if not expected.issubset(mass):
            continue
        lo, hi = mass['bounds_min'], mass['bounds_max']
        cells.append((lo, hi))
        checks.check(name + f'/mass{mass["mass_id"]}/positive_interval',
            all(hi[k] > lo[k] for k in range(3)), [lo, hi])
        center = [(lo[k] + hi[k]) * .5 for k in range(3)]
        checks.check(name + f'/mass{mass["mass_id"]}/bounds_match_actual_center',
            all(abs(center[k] - mass['point_position'][k]) < .0001 for k in range(3)),
            dict(bounds_center=center, actual_center=mass['point_position']))
        checks.check(name + f'/mass{mass["mass_id"]}/actual_occupied_center',
            _inside(tree, mass['point_position'], distance), mass['point_position'])
    overlaps = []
    for i, (lo, hi) in enumerate(cells):
        for j, (other_lo, other_hi) in enumerate(cells[:i]):
            overlap = [min(hi[k], other_hi[k]) - max(lo[k], other_lo[k]) for k in range(3)]
            if all(v > 1e-5 for v in overlap):
                overlaps.append([i, j])
    checks.check(name + '/occupancy_cells_do_not_overlap', not overlaps, overlaps)
    segment_fields = {'facade_segment_id', 'start', 'end', 'normal', 'tangent',
                      'min_z', 'max_z', 'mass_id', 'arm_id', 'level_segment_id'}
    checks.check(name + '/facade_segment_schema', bool(segments)
        and all(segment_fields.issubset(s) for s in segments))
    segment_ids = [s.get('facade_segment_id') for s in segments]
    checks.check(name + '/facade_segment_identity_unique', bool(segment_ids)
        and len(segment_ids) == len(set(segment_ids)), segment_ids)
    levels = {mass['level_segment_id'] for mass in masses if 'level_segment_id' in mass}
    bad_levels = [dict(segment=s.get('facade_segment_id'),
                       level_segment_id=s.get('level_segment_id')) for s in segments
                  if s.get('level_segment_id') not in levels]
    checks.check(name + '/facade_level_segment_references',
        bool(segments) and not bad_levels,
        dict(frame_levels=sorted(levels), failures=bad_levels[:24]))
    for segment in segments:
        if not segment_fields.issubset(segment):
            continue
        normal, tangent = Vector(segment['normal']), Vector(segment['tangent'])
        checks.check(name + f'/facade{segment["facade_segment_id"]}/orthonormal',
            abs(normal.length - 1.) < 1e-5 and abs(tangent.length - 1.) < 1e-5
            and abs(normal.dot(tangent)) < 1e-5 and segment['max_z'] > segment['min_z'])
    junctions = domains['Junctions']
    junction_ids = [j.get('junction_id') for j in junctions]
    checks.check(name + '/junction_unique_responsibility',
        len(junction_ids) == len(set(junction_ids)) and all(i is not None for i in junction_ids), junction_ids)
    checks.check(name + '/access_real_positive_clearance', bool(access)
        and all(a.get('width', 0) > 0 and a.get('height', 0) > 0 for a in access))


def host_contracts(checks, name, hosts, segments, body, typology):
    """Check declared identities and real installation planes after reflection."""
    ids = [h.get('host_id') for h in hosts]
    checks.check(name + '/host_integer_float_safe_range', bool(ids)
        and all(isinstance(i, int) and 0 < i < 2**24 for i in ids),
        dict(count=len(ids), maximum=max(ids, default=0)))
    addresses = [(h.get('mass_id'), h.get('arm_id'), h.get('facade_segment_id'),
                  h.get('floor_id'), h.get('unit_id'), h.get('semantic_slot'),
                  h.get('host_role')) for h in hosts]
    checks.check(name + '/semantic_addresses_unique', len(addresses) == len(set(addresses)))
    tree = bvh_for(body)
    bysegment = {s['facade_segment_id']: s for s in segments}
    defects = []
    for host in hosts:
        role = host['host_role']
        if role not in (1, 2, 3, 4, 5):
            continue
        normal = Vector(host.get('normal', (0, 0, 0)))
        orientation = Euler(host['orientation'], 'XYZ').to_matrix()
        expected = orientation @ Vector((0, -1, 0))
        if (normal - expected).length > 1e-5:
            defects.append(dict(host=host['host_id'], reason='normal/orientation disagree',
                                normal=list(normal), expected=list(expected)))
            continue
        segment = bysegment.get(host['facade_segment_id'])
        if segment is None:
            defects.append(dict(host=host['host_id'], reason='unpublished facade segment',
                                segment=host['facade_segment_id']))
            continue
        if (normal - Vector(segment['normal'])).length > 1e-5:
            defects.append(dict(host=host['host_id'], reason='host/segment normal disagree'))
        if (segment.get('level_segment_id') is None
                or host.get('level_segment_id') != segment['level_segment_id']):
            defects.append(dict(host=host['host_id'], reason='host/segment level reference disagree',
                host_level=host.get('level_segment_id'), segment_level=segment.get('level_segment_id')))
        pos = Vector(host['position'])
        a, b = Vector(segment['start']), Vector(segment['end'])
        tangent = Vector(segment['tangent'])
        along = (pos - a).dot(tangent)
        span = (b - a).dot(tangent)
        projection = host.get('projection', 0.)
        outward = (pos - a).dot(normal)
        if (along < -1e-4 or along > span + 1e-4
                or abs(outward - projection) > .001
                or pos.z < segment['min_z'] - .001
                or pos.z > segment['max_z'] + .001):
            defects.append(dict(host=host['host_id'], reason='outside published facade installation domain',
                along=along, span=span, outward=outward, projection=projection,
                z=pos.z, min_z=segment['min_z'], max_z=segment['max_z']))
        # A real exterior installation must face empty space. Retain the
        # recessed seal behind the datum; do not assume an interior at -.05m.
        if role in (1, 2, 3, 5) and _inside(tree, pos + normal * .035, 500.):
            defects.append(dict(host=host['host_id'], reason='outward host side inside body'))
    checks.check(name + '/actual_host_plane_normal_segment', not defects,
                 dict(failures=len(defects), examples=defects[:24]))
    if typology in (0, 7):
        rows = [h for h in hosts if h['host_role'] in (1, 2)]
        checks.check(name + '/dwelling_slot_contract', bool(rows)
            and all('declared_slot' in h and h['unit_id'] == h['declared_slot'] // 2
                and h['semantic_slot'] == h['declared_slot'] % 2
                and h['host_id'] == h['facade_segment_id'] * 16384
                    + h['floor_id'] * 128 + h['declared_slot'] for h in rows))
        doors = [h for h in rows if h['host_role'] == 2]
        windows = {(h['arm_id'], h['facade_segment_id'], h['floor_id'], h['unit_id']): h
                   for h in rows if h['host_role'] == 1 and h['semantic_slot'] == 1}
        checks.check(name + '/each_visible_ground_dwelling_real_entry', bool(doors)
            and all(h['floor_id'] == 0 and h['semantic_slot'] == 0
                and (h['arm_id'], h['facade_segment_id'], 0, h['unit_id']) in windows for h in doors),
            dict(doors=len(doors), paired_windows=len(windows)))


def actual_access_contracts(checks, name, hosts, access, responsibilities):
    doors = {h['host_id']: h for h in hosts if h['host_role'] == 2}
    entries = [a for a in access if not a.get('passage')]
    ids = [a.get('host_id') for a in entries]
    checks.check(name + '/actual_access_exact_door_cover', bool(doors)
        and len(ids) == len(set(ids)) and set(ids) == set(doors),
        dict(doors=len(doors), accesses=len(entries), unknown=list(set(ids) - set(doors))[:20]))
    defects = []
    for entry in entries:
        if entry.get('host_id') not in doors:
            continue
        door = doors[entry['host_id']]
        position = Vector(door['position'])
        normal = Vector(door['normal'])
        if (Vector(entry['point_position']) - position).length > 1e-5:
            defects.append(dict(host=door['host_id'], reason='ghost access position'))
        if (abs(entry.get('width', 0) - door['nominal_size'][0]) > 1e-5
                or abs(entry.get('height', 0) - door['nominal_size'][2]) > 1e-5):
            defects.append(dict(host=door['host_id'], reason='access differs from actual door size'))
        if (Vector(entry['start']) - position - normal * .3).length > 1e-5 or (
                Vector(entry['end']) - position + normal * .3).length > 1e-5:
            defects.append(dict(host=door['host_id'], reason='street/access direction differs from door'))
        if entry.get('access_id', -1) < 0:
            defects.append(dict(host=door['host_id'], reason='access identity absent'))
    checks.check(name + '/actual_access_positions_sizes_normals', not defects, defects[:24])
    declared = [r for r in responsibilities if r.get('passage')]
    passages = [a for a in access if a.get('passage')]
    checks.check(name + '/actual_passage_matches_fixed_responsibility',
        {(a['access_id'], tuple(a['start']), tuple(a['end']), a['width'], a['height']) for a in passages}
        == {(a['access_id'], tuple(a['start']), tuple(a['end']), a['width'], a['height']) for a in declared})


def sealed_opening_caps(checks, name, mesh, hosts):
    byid = {h['host_id']: h for h in hosts if h['host_role'] in (1, 2, 3, 5)}
    caps = defaultdict(list)
    defects = []
    for face in mesh.polygons:
        ident = face_value(mesh, ('pcg_host_id', 'host_id'), face, 0)
        if ident not in byid or face_value(mesh, 'pcgv_material_role', face, -1) != 5:
            continue
        caps[ident].append(face.index)
        if material_role(mesh, face) != 'glass':
            defects.append(dict(host=ident, face=face.index, material_role=material_role(mesh, face)))
    checks.check(name + '/body_sealing_caps_glazing_not_opaque_backdrops',
        bool(byid) and set(caps) == set(byid) and not defects,
        dict(openings=len(byid), sealing_caps=len(caps),
             missing=list(set(byid) - set(caps))[:24], opaque=defects[:24]))


def roof_equipment_contracts(checks, name, whole, body, essential, hosts, state):
    equipment = [h for h in hosts if h['host_role'] == 6 and h['allowed_family'] == 14]
    if not equipment:
        return
    roof = bvh_for(body)
    defects = []
    level = state['frame_floors'] * state['frame_fh']
    for host in equipment:
        faces = [p for p in whole.polygons if face_value(whole, ('pcg_host_id', 'host_id'), p, 0) == host['host_id']]
        indices = {i for p in faces for i in p.vertices}
        if not indices:
            defects.append(dict(host=host['host_id'], reason='equipment missing'))
            continue
        bounds = [[min(whole.vertices[i].co[k] for i in indices) for k in range(3)],
                  [max(whole.vertices[i].co[k] for i in indices) for k in range(3)]]
        if bounds[0][2] < level - .0001:
            defects.append(dict(host=host['host_id'], reason='equipment sinks below roof', bounds=bounds))
        for x in (bounds[0][0], (bounds[0][0] + bounds[1][0]) / 2, bounds[1][0]):
            for y in (bounds[0][1], (bounds[0][1] + bounds[1][1]) / 2, bounds[1][1]):
                hit, norm, face, dist = roof.ray_cast(Vector((x, y, level + .15)), Vector((0, 0, -1)), .3)
                if face is None or abs(hit.z - level) > .001 or norm.z < .999:
                    defects.append(dict(host=host['host_id'], reason='actual equipment footprint not on exposed roof',
                        xy=[x, y], hit=None if hit is None else list(hit)))
        # Exact triangle overlap excludes a mere bounding-box claim of fit.
        gear = BVHTree.FromPolygons([v.co for v in whole.vertices],
            [tuple(p.vertices) for p in faces], all_triangles=False)
        overlap = gear.overlap(bvh_for(essential)) if essential.polygons else []
        if overlap:
            defects.append(dict(host=host['host_id'], reason='roof equipment intersects required edge/rail', pairs=len(overlap)))
    checks.check(name + '/roof_equipment_actual_footprint_and_clearance', not defects, defects[:24])


def frame_support_contracts(checks, name, masses):
    fields = {'cell_id', 'level_segment_id', 'support_kind', 'support_id',
              'support_a_id', 'support_b_id', 'bounds_min', 'bounds_max'}
    checks.check(name + '/support_schema_declared_not_iteration_default', bool(masses)
        and all(fields.issubset(m) for m in masses))
    cells = {m.get('cell_id'): m for m in masses}
    checks.check(name + '/occupied_cell_identity_unique', len(cells) == len(masses)
        and None not in cells)
    failures = []
    for mass in masses:
        if not fields.issubset(mass):
            continue
        kind = mass['support_kind']
        if mass['level_segment_id'] < 1:
            failures.append(dict(cell=mass['cell_id'], reason='invalid declared level segment'))
        if kind == 0:
            if abs(mass['bounds_min'][2]) > 1e-5 or mass['support_id'] != -1:
                failures.append(dict(cell=mass['cell_id'], reason='foundation not at ground'))
        elif kind == 1:
            below = cells.get(mass['support_id'])
            if below is None:
                failures.append(dict(cell=mass['cell_id'], reason='missing supporting cell'))
            elif abs(below['bounds_max'][2] - mass['bounds_min'][2]) > 1e-5:
                failures.append(dict(cell=mass['cell_id'], reason='support elevation differs'))
        elif kind == 2:
            supports = [cells.get(mass[k]) for k in ('support_a_id', 'support_b_id')]
            if mass['support_id'] != -2 or any(s is None for s in supports) or supports[0] == supports[1]:
                failures.append(dict(cell=mass['cell_id'], reason='bridge lacks two distinct declared grounded arms'))
        else:
            failures.append(dict(cell=mass['cell_id'], reason='unknown support kind', kind=kind))
    checks.check(name + '/real_level_and_support_references', not failures, failures[:24])


def stress_parameters(profile):
    """A bounded cover of real interactions, rather than an ornamental product."""
    pid = profile['id']
    representatives = {}
    for row in profile['candidates']:
        representatives.setdefault(row['frame_candidate_id'], row)
    cases = []
    for fid, row in representatives.items():
        baseline = dict(profile['preset'], **row['parameters'])
        for ratio, rotation in ((1, 1), (2, 2), (3, 3)):
            cases.append((f'frame-{fid}/ratio-{ratio}/rotation-{rotation}', dict(baseline,
                **{'Wing Ratio': ratio, 'Mirror Mode': 2 if ratio != 2 else 1,
                   'Street Rotation': rotation, 'Seed': 19})))
        feature = dict(baseline, **{'Seed': 73, 'Density Mode': 3})
        if pid in (0, 7):
            feature['Bay Mode'] = 2
        if pid in (3, 6):
            feature['Balcony Mode'] = 2
        if pid in (4, 5, 6):
            feature['Mechanical Mode'] = 2
        cases.append((f'frame-{fid}/compatible_structure_interactions', feature))
    # Test height and footprint limits independently; the largest width/depth
    # and the tallest tower together add no new grammar interaction and would
    # needlessly multiply millions of exterior panels.
    rectangle = representatives.get(0)
    if rectangle:
        baseline = dict(profile['preset'], **rectangle['parameters'])
        low = dict(baseline, **{'Footprint Width': 12. if pid == 0 else 4.,
            'Footprint Depth': 10. if pid == 0 else 4.,
            'Floor Height': 2.4, 'Floors': 1, 'Roof Height': .8, 'Units': 2 if pid == 0 else 1})
        cases.append(('capacity/minimum_rectangle', low))
        maximum_floors = {0: 4, 1: 3, 2: 2, 3: 3, 7: 4}.get(pid, 60)
        tall = dict(baseline, **{'Floors': maximum_floors, 'Floor Height': 6.,
            'Footprint Width': 24., 'Footprint Depth': 20., 'Units': 4})
        cases.append(('capacity/maximum_height_compact_footprint', tall))
        wide = dict(baseline, **{'Footprint Width': 180., 'Footprint Depth': 160.,
            'Floors': min(maximum_floors, 3), 'Floor Height': 2.4, 'Units': 12})
        cases.append(('capacity/maximum_envelope_few_floors', wide))
    for frame in (2, 3, 5, 6):
        row = next((r for r in representatives.values() if r['topology'] == frame), None)
        if row:
            params = dict(dict(profile['preset'], **row['parameters']), **{
                'Footprint Width': 12. if frame in (2, 3) else 40. if pid == 7 else 20.,
                'Footprint Depth': 10. if frame in (2, 3) else 34. if pid == 7 else 18.,
                'Floor Height': 2.4, 'Floors': 4 if frame == 6 else 2,
                'Roof Height': .8, 'Wing Ratio': 3, 'Mirror Mode': 2,
                'Street Rotation': 1})
            cases.append((f'capacity/minimum_composed_frame-{frame}', params))
    return cases


def invalid_parameters(profile, core):
    pid = profile['id']
    defaults = profile['preset']
    cases = [('unsupported_setback', dict(defaults, **{'Setback Mode': 2}))]
    supported = {r['topology'] for r in profile['candidates']}
    unsupported = next((t for t in range(7) if t not in supported), None)
    if unsupported is not None:
        cases.append(('unsupported_frame_lock', dict(defaults, **{'Frame Mode': unsupported + 1})))
    unsupported_roof = next((r for r in (1, 2, 3) if r not in core.ROOFS[pid]), None)
    if unsupported_roof is not None:
        cases.append(('unsupported_roof_lock', dict(defaults, **{'Roof Mode': unsupported_roof})))
    if 5 in supported:
        cases.append(('ring_needs_upper_bridge_floor', dict(defaults, **{'Frame Mode': 6, 'Floors': 1})))
        cases.append(('court_envelope_too_small', dict(defaults, **{'Frame Mode': 6,
            'Footprint Width': 15., 'Footprint Depth': 12.})))
    if 2 in supported:
        cases.append(('low_wing_roof_above_main_eave', dict(defaults, **{'Frame Mode': 3,
            'Height Mode': 2, 'Floors': 2, 'Roof Height': 6., 'Floor Height': 2.4, 'Roof Mode': 1})))
    if pid in (3, 6):
        cases.append(('balcony_needs_upper_floor', dict(defaults, **{'Frame Mode': 1,
            'Floors': 1, 'Balcony Mode': 2})))
    if pid == 0:
        cases.append(('terrace_needs_real_dwelling_entry_capacity', dict(defaults, **{
            'Frame Mode': 1, 'Footprint Width': 4., 'Footprint Depth': 4., 'Units': 1})))
    return cases


def verify_cluster(checks, router, scene, catalog):
    """Compare actual normalised occupied bodies with all middle locks shared."""
    saved_scene = bpy.context.window.scene
    bpy.context.window.scene = scene
    fixed = []
    varied = []
    constraints = []
    objects = sorted((o for o in scene.objects if o.name.startswith('PCGF_Cluster_')
        and o.type == 'MESH'), key=lambda o: o.name)
    try:
        allocation = catalog.get('cluster') or {}
        requested = allocation.get('requested')
        assignments = {row['building_id']: row for row in allocation.get('assignments', [])}
        fixed_signature = next((row.get('physical_signature') for row in assignments.values()
            if row.get('parameters', {}).get('Frame Mode') == 1), None)
        fixed_ids = [o.get('pcgf_building_id') for o in objects if '_fixed_' in o.name]
        varied_ids = [o.get('pcgf_building_id') for o in objects if '_varied_' in o.name]
        checks.check('cluster/exact_fixed_varied_counts_and_addresses', requested == 12
            and len(objects) == requested * 2
            and sorted(fixed_ids, key=lambda v: -1 if v is None else v) == list(range(requested))
            and sorted(varied_ids, key=lambda v: -1 if v is None else v) == list(range(requested)),
            dict(requested=requested, fixed=fixed_ids, varied=varied_ids, objects=len(objects)))
        for obj in objects:
            modifier = obj.modifiers['PCG Frames']
            values = {name: modifier_value(modifier, socket)
                for name, socket in interface_sockets(modifier.node_group).items()}
            constraints.append({k: values[k] for k in ('Building Type', 'Footprint Width',
                'Footprint Depth', 'Floors', 'Floor Height', 'Roof Mode', 'Bay Mode',
                'Balcony Mode', 'Mechanical Mode', 'Density Mode', 'Setback Mode',
                'Mirror Mode', 'Street Rotation', 'Structure Variation')})
            with router.use(obj, modifier, 'Body Shell', {}):
                body = read_mesh(obj)
            try:
                audit = topology(body, single=True)
                signature = shape_signature(body)['sha256']
                checks.check('cluster/' + obj.name + '/actual_closed_body', not audit['errors'], audit['errors'])
                expected_signature = (assignments.get(obj.get('pcgf_building_id'), {}).get('physical_signature')
                    if '_varied_' in obj.name else fixed_signature)
                checks.check('cluster/' + obj.name + '/physical_signature_matches_assignment',
                    expected_signature is not None and signature == expected_signature,
                    dict(actual=signature, expected=expected_signature))
                (varied if '_varied_' in obj.name else fixed).append(signature)
            finally:
                bpy.data.meshes.remove(body)
        checks.check('cluster/fixed_and_varied_same_budget_and_middle_locks',
            bool(constraints) and len({_hash(c) for c in constraints}) == 1,
            constraints[0] if constraints else None)
        checks.check('cluster/fixed_identical_normalized_composition', bool(fixed) and len(set(fixed)) == 1)
        checks.check('cluster/varied_physical_signature_matches_report', bool(varied)
            and len(set(varied)) == allocation.get('unique_assigned'),
            dict(actual=len(set(varied)), declared=allocation.get('unique_assigned'), objects=len(varied)))
        checks.check('cluster/varied_contains_nontrivial_composition', len(set(varied)) > 2
            and len(set(varied)) > len(set(fixed)),
            dict(fixed=len(set(fixed)), varied=len(set(varied))))
        checks.check('cluster/finite_allocator_reports_repeats', allocation.get('requested') == len(varied)
            and allocation.get('repeats') == max(0, len(varied) - allocation.get('available_signatures', 0)))
    finally:
        bpy.context.window.scene = saved_scene


def run_stress_cases(checks, profile, mesh, points):
    """Forced structures and deformed frames, tested after actual assembly."""
    pid = profile['id']
    for label, parameters in stress_parameters(profile):
        name = f'{pid}/stress/{label}'
        states = points('Resolved State', parameters)
        valid = len(states) == 1 and states[0].get('pcg_valid')
        checks.check(name + '/legal_completion', valid, states)
        if not valid:
            continue
        state = states[0]
        hosts = points('Hosts', parameters)
        loaded = {output: mesh(output, parameters) for output in
            ('Body Shell', 'Essential Structure', 'Surface', 'Geometry')}
        try:
            hashes = {}
            for output, data in loaded.items():
                audit = topology(data, single=output == 'Body Shell')
                checks.check(name + '/' + output + '/actual_closed_positive', not audit['errors'], audit['errors'])
                hashes[output] = _geometry_hash(data)
            _, errors = host_surface_records(loaded['Surface'], [h for h in hosts if h['host_role'] != 4])
            checks.check(name + '/surface_populates_compatible_hosts', not errors, errors)
            _, errors = host_surface_records(loaded['Geometry'], hosts)
            checks.check(name + '/whole_geometry_covers_every_host', not errors, errors)
            rays = opening_rays(loaded['Geometry'], hosts)
            checks.check(name + '/real_nonzero_entry_and_balcony_rays', rays['passed'], rays)
            court = courtyard_passage_rays(loaded['Geometry'], state)
            checks.check(name + '/real_court_passage_upper_bridge', court['passed'], court)
            segments = points('Facade Segments', parameters)
            domains = {'Frame Specification': points('Frame Specification', parameters),
                'Facade Segments': segments, 'Junctions': points('Junctions', parameters),
                'Access': points('Access', parameters),
                'Access Responsibilities': points('Access Responsibilities', parameters)}
            domain_contracts(checks, name, domains, loaded['Body Shell'], state)
            frame_support_contracts(checks, name, domains['Frame Specification'])
            host_contracts(checks, name, hosts, segments, loaded['Body Shell'], pid)
            access = domains['Access']
            responsibilities = domains['Access Responsibilities']
            actual_access_contracts(checks, name, hosts, access, responsibilities)
            sealed_opening_caps(checks, name, loaded['Body Shell'], hosts)
            roof_equipment_contracts(checks, name, loaded['Geometry'],
                loaded['Body Shell'], loaded['Essential Structure'], hosts, state)
            if 'compatible_structure_interactions' in label or label.startswith('capacity/'):
                off = dict(parameters, Details=False)
                off_hosts = points('Hosts', off)
                checks.check(name + '/DetailsFalse/optional_service_hosts_removed',
                    all(h['host_role'] != 6 for h in off_hosts))
                checks.check(name + '/DetailsFalse/required_hosts_exactly_preserved',
                    [h for h in hosts if h['host_role'] != 6] == off_hosts)
                for output in ('Body Shell', 'Essential Structure'):
                    data = mesh(output, off)
                    try:
                        checks.check(name + '/DetailsFalse/' + output + '/preserved', _geometry_hash(data) == hashes[output])
                    finally:
                        bpy.data.meshes.remove(data)
                data = mesh('Geometry', off)
                try:
                    audit = topology(data)
                    checks.check(name + '/DetailsFalse/complete_closed_exterior', not audit['errors'], audit['errors'])
                    _, coverage = host_surface_records(data, off_hosts)
                    checks.check(name + '/DetailsFalse/all_remaining_hosts_populated', not coverage, coverage)
                    rays = opening_rays(data, off_hosts)
                    checks.check(name + '/DetailsFalse/real_doors_and_balcony_access', rays['passed'], rays)
                    court = courtyard_passage_rays(data, state)
                    checks.check(name + '/DetailsFalse/court_and_passage_open', court['passed'], court)
                finally:
                    bpy.data.meshes.remove(data)
            checks.cases.append(dict(name=name, parameters=parameters, resolved=state,
                host_count=len(hosts), entrance_rays=rays['rays'], geometry_hashes=hashes,
                courtyard_rays=court['rays']))
            print('__PCGF_STRESS__' + name, flush=True)
        finally:
            for data in loaded.values():
                bpy.data.meshes.remove(data)


def verify(stage=3, profile_filter=None):
    import pcg_frame_core as core
    checks = Checks()
    carrier_audit = carrier_physical_checks(stage)
    checks.check('carrier/all_ratios_levels_mirrors_real_boundary', carrier_audit['passed'], carrier_audit)
    tree = bpy.data.node_groups['PCG_Building_Frames']
    scene = bpy.data.scenes['PCG_Frame_Lab']
    bpy.context.window.scene = scene
    sockets = interface_sockets(tree)
    for spec in core.INPUTS:
        checks.check('interface/' + spec[0], spec[0] in sockets)
    for name in core.OUTPUTS:
        checks.check('output/' + name, any(s.item_type == 'SOCKET'
            and s.in_out == 'OUTPUT' and s.name == name for s in tree.interface.items_tree))
    _, errors = audit_node_trees(tree)
    checks.check('graph/valid_links', not errors, errors)
    baseline_path = base.PCG_ROOT / 'manifests/baselines/261006-PCG.frame.legacy-baseline.json'
    baseline = json.loads(baseline_path.read_text(encoding='utf-8'))
    checks.check('legacy/exact_all_accepted_datablocks',
        legacy_snapshot(baseline['names']) == baseline,
        {key: len(value) for key, value in baseline['names'].items()})
    catalog = json.loads(scene['pcgf_manifest_json'])
    sidecar_path = catalog_path(stage)
    sidecar_bytes = sidecar_path.read_bytes() if sidecar_path.is_file() else b''
    checks.catalog_path = str(sidecar_path)
    checks.catalog_sha256 = hashlib.sha256(sidecar_bytes).hexdigest() if sidecar_bytes else None
    try:
        sidecar = json.loads(sidecar_bytes) if sidecar_bytes else None
    except (UnicodeError, json.JSONDecodeError):
        sidecar = None
    checks.check('catalog/exact_saved_candidate_matches_sidecar',
        sidecar is not None and catalog == sidecar,
        dict(path=str(sidecar_path), sha256=checks.catalog_sha256,
             readable=sidecar is not None))
    checks.check('catalog/stage_types', len(catalog['profiles']) == (8 if stage==3 else 7))
    stage_ids = list(range(8 if stage == 3 else 7))
    checks.check('catalog/exact_all_stage_profile_ids',
        sorted(profile['id'] for profile in catalog['profiles']) == stage_ids,
        [profile['id'] for profile in catalog['profiles']])
    covered_frames = set()
    router = Router(tree)
    try:
        for profile in catalog['profiles']:
            pid, label = profile['id'], profile['label']
            if profile_filter is not None and pid not in profile_filter:
                continue
            obj = scene.objects[profile.get('object', 'PCGF_' + label)]
            modifier = obj.modifiers[profile.get('modifier', 'PCG Frames')]
            defaults = profile['preset']
            rows = [row for row in profile['candidates']
                    if _candidate_frame(row) in STAGE_TOPOLOGIES[stage]]
            shapes = set()
            frame_ids = set()

            def mesh(output, parameters):
                with router.use(obj, modifier, output, parameters):
                    return read_mesh(obj)

            def points(output, parameters):
                data = mesh(output, parameters)
                try:
                    return point_records(data)
                finally:
                    bpy.data.meshes.remove(data)

            for row in rows:
                parameters = dict(defaults, **row['parameters'])
                name = f'{pid}/candidate-{row["id"]}'
                states = points('Resolved State', parameters)
                valid = len(states) == 1 and bool(states[0].get('pcg_valid'))
                checks.check(name + '/legal', valid, states)
                if not valid:
                    continue
                state = states[0]
                expected_id = row.get('frame_candidate_id', _candidate_frame(row) * 10
                    + int(row.get('height_mode', row['parameters']['Height Mode'] - 1)))
                checks.check(name + '/candidate_exact', state.get('frame_candidate_id') == expected_id, state)
                frame = int(state['resolved_frame'])
                covered_frames.add(frame)
                frame_ids.add(frame)
                hosts = points('Hosts', parameters)
                ids = [h.get('host_id') for h in hosts]
                checks.check(name + '/host_nonempty_unique', bool(ids) and len(ids) == len(set(ids)), len(ids))
                checks.check(name + '/host_schema_v2', bool(hosts)
                    and all(set(HOST_FIELDS).issubset(h) and h['schema_version'] == 2 for h in hosts))
                checks.check(name + '/host_actual_positions', bool(hosts)
                    and all(h.get('position') == h['point_position'] for h in hosts))
                checks.check(name + '/host_positive_dimensions', bool(hosts)
                    and all(all(c > 0 for c in h['nominal_size']) and h['clearance'] >= 0 for h in hosts))
                audits = {}
                hashes = {}
                surface_choices = {}
                for output in ('Body Shell', 'Essential Structure', 'Surface', 'Geometry'):
                    data = mesh(output, parameters)
                    try:
                        audit = topology(data, single=output == 'Body Shell')
                        audits[output] = {k: v for k, v in audit.items() if k != 'components'}
                        checks.check(name + '/' + output + '/closed_positive', not audit['errors'], audit['errors'])
                        hashes[output] = _geometry_hash(data)
                        if output == 'Body Shell':
                            signature = shape_signature(data)
                            shapes.add(signature['sha256'])
                            audits[output]['composition_signature'] = signature
                            sealed_opening_caps(checks, name, data, hosts)
                        if output == 'Surface':
                            surface_choices, host_errors = host_surface_records(data,
                                [h for h in hosts if h['host_role'] != 4])
                            checks.check(name + '/surface_installs_real_hosts', not host_errors, host_errors)
                        if output == 'Geometry':
                            rays = opening_rays(data, hosts)
                            checks.check(name + '/nonzero_real_entrance_rays', rays['passed'], rays)
                            court = courtyard_passage_rays(data, state)
                            checks.check(name + '/court_ground_passage_upper_bridge', court['passed'], court)
                            _, cover_errors = host_surface_records(data, hosts)
                            checks.check(name + '/whole_geometry_installs_all_declared_hosts', not cover_errors, cover_errors)
                    finally:
                        bpy.data.meshes.remove(data)
                domains = {}
                for output in ('Frame Specification', 'Facade Segments', 'Junctions', 'Access', 'Access Responsibilities'):
                    records = points(output, parameters)
                    domains[output] = records
                    # Rectangles have no junctions, but every active topology
                    # has real frame/facade/access contracts.
                    nonempty = bool(records) or (output == 'Junctions' and frame == 0)
                    checks.check(name + '/' + output + '/published', nonempty, len(records))
                data = mesh('Body Shell', parameters)
                try:
                    domain_contracts(checks, name, domains, data, state)
                    frame_support_contracts(checks, name, domains['Frame Specification'])
                    host_contracts(checks, name, hosts, domains['Facade Segments'], data, pid)
                    actual_access_contracts(checks, name, hosts, domains['Access'], domains['Access Responsibilities'])
                finally:
                    bpy.data.meshes.remove(data)
                for seed in (1, 19, 73):
                    probe = dict(parameters, Seed=seed)
                    checks.check(name + f'/surface-seed{seed}/hosts_fixed', points('Hosts', probe) == hosts)
                    checks.check(name + f'/surface-seed{seed}/frame_fixed',
                        _frame_state(points('Resolved State', probe)[0]) == _frame_state(state))
                    for output in ('Body Shell', 'Essential Structure'):
                        data = mesh(output, probe)
                        try:
                            checks.check(name + f'/surface-seed{seed}/' + output + '/fixed',
                                _geometry_hash(data) == hashes[output])
                        finally:
                            bpy.data.meshes.remove(data)
                    data = mesh('Geometry', probe)
                    try:
                        rays = opening_rays(data, hosts)
                        checks.check(name + f'/surface-seed{seed}/real_opening_installation', rays['passed'], rays)
                        _, cover_errors = host_surface_records(data, hosts)
                        checks.check(name + f'/surface-seed{seed}/all_hosts_installed', not cover_errors, cover_errors)
                    finally:
                        bpy.data.meshes.remove(data)
                checks.cases.append(dict(name=name, profile=pid, parameters=parameters,
                    resolved=state, host_count=len(hosts), outputs=audits,
                    domains=domains, surface_host_count=len(surface_choices)))
                print('__PCGF_CASE__' + name, flush=True)
            checks.check(f'{pid}/finite_candidates_nonempty', bool(rows), len(rows))
            if len(frame_ids) > 1:
                checks.check(f'{pid}/composition_changes_after_scale_pose_removed', len(shapes) > 1, len(shapes))
            # Freeze each stream separately. The frame stream must stay fixed
            # across structure seeds, even when downstream surface hosts move.
            base_params = dict(defaults, **{'Frame Variation': True})
            frame_variants = []
            frozen_frame = dict(base_params, **{'Frame Variation': False})
            for seed in SEEDS:
                frame_probe = dict(base_params, **{'Frame Seed': seed})
                resolved = points('Resolved State', frame_probe)
                checks.check(f'{pid}/frame-seed{seed}/legal', len(resolved) == 1 and resolved[0].get('pcg_valid'), resolved)
                if resolved and resolved[0].get('pcg_valid'):
                    frame_variants.append(resolved[0].get('frame_candidate_id'))
                a = points('Resolved State', dict(frozen_frame, **{'Frame Seed': seed}))
                b = points('Resolved State', dict(frozen_frame, **{'Frame Seed': 0}))
                checks.check(f'{pid}/frame-seed{seed}/switch_freezes', _frame_state(a[0]) == _frame_state(b[0]))
            if len(frame_ids) > 1:
                checks.check(f'{pid}/frame_seed_changes_candidate', len(set(frame_variants)) > 1, frame_variants)
            stable = dict(defaults, **{'Frame Variation': True, 'Frame Seed': 19,
                'Structure Variation': True})
            invariant = _frame_state(points('Resolved State', stable)[0])
            frame_domain = points('Frame Specification', stable)
            junction_domain = points('Junctions', stable)
            access_domain = points('Access Responsibilities', stable)
            structural_states = set()
            structural_geometries = set()
            for seed in SEEDS:
                probe = dict(stable, **{'Structure Seed': seed})
                actual = points('Resolved State', probe)
                checks.check(f'{pid}/structure-seed{seed}/frame_fixed', _frame_state(actual[0]) == invariant)
                checks.check(f'{pid}/structure-seed{seed}/reproducible', actual == points('Resolved State', probe))
                checks.check(f'{pid}/structure-seed{seed}/occupied_frame_fixed', points('Frame Specification', probe) == frame_domain)
                checks.check(f'{pid}/structure-seed{seed}/junctions_fixed', points('Junctions', probe) == junction_domain)
                checks.check(f'{pid}/structure-seed{seed}/access_responsibilities_fixed',
                    points('Access Responsibilities', probe) == access_domain)
                actual_hosts = points('Hosts', probe)
                actual_access_contracts(checks, f'{pid}/structure-seed{seed}', actual_hosts,
                    points('Access', probe), access_domain)
                # Examine the same declared seed corpus as the resolved-state
                # test. A narrow three-seed subset can legitimately select one
                # density for all samples, especially on pitched small houses.
                data = mesh('Geometry', probe)
                try:
                    structural_geometries.add(_geometry_hash(data))
                    rays = opening_rays(data, actual_hosts)
                    checks.check(f'{pid}/structure-seed{seed}/real_openings', rays['passed'], rays)
                finally:
                    bpy.data.meshes.remove(data)
                structural_states.add(_hash({k: v for k, v in actual[0].items()
                    if k.startswith('resolved_') and k not in ('resolved_frame', 'resolved_height', 'resolved_mirror', 'resolved_ratio')}))
            checks.check(f'{pid}/structure_seed_changes_resolved_state', len(structural_states) > 1, len(structural_states))
            checks.check(f'{pid}/structure_seed_changes_actual_geometry', len(structural_geometries) > 1, len(structural_geometries))
            frozen_structure = dict(stable, **{'Structure Variation': False})
            a = points('Resolved State', dict(frozen_structure, **{'Structure Seed': 1}))
            b = points('Resolved State', dict(frozen_structure, **{'Structure Seed': 99}))
            checks.check(f'{pid}/structure_switch_freezes_state',
                {k: v for k, v in a[0].items() if k.startswith('resolved_')}
                == {k: v for k, v in b[0].items() if k.startswith('resolved_')})
            frozen_surface = dict(defaults, Variation=False)
            with router.use(obj, modifier, 'Geometry', dict(frozen_surface, Seed=1)):
                a = _appearance(obj)
            with router.use(obj, modifier, 'Geometry', dict(frozen_surface, Seed=99)):
                b = _appearance(obj)
            checks.check(f'{pid}/surface_switch_freezes_actual_appearance', a['appearance_hash'] == b['appearance_hash'])
            varied_shapes = set()
            for seed in (1, 19, 73):
                with router.use(obj, modifier, 'Surface', dict(defaults, Seed=seed, Variation=True)):
                    varied_shapes.add(_appearance(obj)['geometry_hash'])
            checks.check(f'{pid}/surface_seed_changes_geometry', len(varied_shapes) > 1, len(varied_shapes))
            run_stress_cases(checks, profile, mesh, points)
            for label, invalid in invalid_parameters(profile, core):
                requested = points('Resolved State', invalid)
                checks.check(f'{pid}/{label}/explicit_error', len(requested) == 1
                    and not requested[0].get('pcg_valid') and requested[0].get('pcg_error', 0) > 0, requested)
                if requested:
                    locks = {name: value for name, value in invalid.items() if name.endswith('Mode')}
                    checks.check(f'{pid}/{label}/locks_preserved', all(requested[0].get(
                        'requested_' + key.lower().replace(' ', '_')) == value for key, value in locks.items()))
                data = mesh('Geometry', invalid)
                try:
                    checks.check(f'{pid}/{label}/no_building', not data.vertices)
                finally:
                    bpy.data.meshes.remove(data)
            checks.cases.append(dict(name=f'{pid}/summary', candidates=len(rows),
                actual_frame_modes=sorted(frame_ids), normalized_compositions=len(shapes),
                frame_seed_candidates=frame_variants))
        if profile_filter is None:
            checks.check('coverage/all_stage_frame_topologies', STAGE_TOPOLOGIES[stage].issubset(covered_frames), sorted(covered_frames))
            if stage == 3:
                cluster = bpy.data.scenes.get('PCG_Frame_Cluster')
                checks.check('cluster/scene_present', cluster is not None)
                if cluster is not None:
                    verify_cluster(checks, router, cluster, catalog)
    finally:
        router.close()
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--stage', type=int, choices=(1, 2, 3), default=3)
    parser.add_argument('--profiles', help='Comma-separated type IDs for a diagnostic subset.')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    source = Path(bpy.data.filepath)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    report = dict(source=str(source), source_sha256=before, read_only=True,
        stage=args.stage, checked_at_utc=datetime.now(timezone.utc).isoformat())
    try:
        profiles = {int(p) for p in args.profiles.split(',')} if args.profiles else None
        checks = verify(args.stage, profiles)
        report.update(tests=checks.tests, cases=checks.cases,
            catalog_path=checks.catalog_path, catalog_sha256=checks.catalog_sha256,
            passed=all(t['passed'] for t in checks.tests),
            total_checks=len(checks.tests), passed_checks=sum(t['passed'] for t in checks.tests))
    except Exception:
        report.update(passed=False, exception=traceback.format_exc())
        print(report['exception'], flush=True)
    report['file_unchanged'] = before == hashlib.sha256(source.read_bytes()).hexdigest()
    sidecar_path = catalog_path(args.stage)
    report['catalog_unchanged'] = (sidecar_path.is_file()
        and report.get('catalog_sha256') == hashlib.sha256(sidecar_path.read_bytes()).hexdigest())
    report['passed'] = report['passed'] and report['file_unchanged'] and report['catalog_unchanged']
    target = (base.ROOT / args.report).resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('__PCGF_VERIFY__' + json.dumps({k: v for k, v in report.items()
        if k not in ('tests', 'cases')}), flush=True)
    if not report['passed']:
        raise RuntimeError('Frame validation failed')


if __name__ == '__main__':
    main()
