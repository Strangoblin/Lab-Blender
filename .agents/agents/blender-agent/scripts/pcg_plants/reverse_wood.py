"""Recover editable tubular branch centerlines from read-only reference meshes.

This module is deliberately independent of bpy except for its export CLI.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys


def _weld(vertices, faces, tolerance=1e-5):
    """Collapse imported UV-seam duplicates, never weld nearby branch surfaces."""
    table, points, mapping = {}, [], []
    for vertex in vertices:
        key = tuple(round(float(v) / tolerance) for v in vertex)
        if key not in table:
            table[key] = len(points)
            points.append(vertex)
        mapping.append(table[key])
    polygons = [[mapping[v] for v in face] for face in faces]
    return points, [p for p in polygons if len(set(p)) == len(p)], mapping


def _rings(vertices, faces, max_size=10):
    """Detect near-circular planar induced mesh-edge cycles, not triangle pairs."""
    import numpy as np
    xyz = np.asarray(vertices, dtype=float)
    edges = set(tuple(sorted((a, b))) for f in faces for a, b in zip(f, f[1:] + f[:1]))
    _, adj_list = _components(len(vertices), edges)
    adj = [set(items) for items in adj_list]
    found = []
    for start in range(len(vertices)):
        def visit(path):
            current = path[-1]
            for other in sorted(adj[current]):
                if other <= start or other in path:
                    continue
                touches = adj[other].intersection(path[:-1])
                if start in touches:
                    if touches == {start} and len(path) >= 3 and path[1] < other:
                        cycle = path + [other]
                        coords = xyz[cycle]
                        center = coords.mean(axis=0)
                        centered = coords - center
                        _, singular, directions = np.linalg.svd(centered, full_matrices=False)
                        radius = float(np.linalg.norm(centered, axis=1).mean())
                        if radius <= 1e-8 or singular[2] / singular[0] > .08 or singular[1] / singular[0] < .55:
                            continue
                        radial = np.linalg.norm(centered, axis=1)
                        if radial.min() / radial.max() < .60:
                            continue
                        normal = directions[2]
                        longitudinal = []
                        for vertex in cycle:
                            for external in adj[vertex].difference(cycle):
                                delta = xyz[external] - xyz[vertex]
                                longitudinal.append(abs(float(delta @ normal)) / max(1e-12, float(np.linalg.norm(delta))))
                        score = float(np.mean(longitudinal)) if longitudinal else 0.
                        if score < .35:
                            continue
                        found.append({'vertices': cycle, 'center': center.tolist(), 'radius': radius,
                                      'normal': normal.tolist(), 'score': score,
                                      'planarity': float(singular[2] / singular[0])})
                    continue
                if touches or len(path) >= max_size - 1:
                    continue
                visit(path + [other])
        visit([start])
    # Genuine ring cross sections are disjoint. Imported triangulation near a
    # junction may also produce larger spurious loops; compact rings win ties.
    selected, occupied = [], set()
    for ring in sorted(found, key=lambda r: (-r['score'], r['radius'], len(r['vertices']))):
        if occupied.isdisjoint(ring['vertices']):
            selected.append(ring)
            occupied.update(ring['vertices'])
    return selected, adj_list, {'raw_candidates': len(found), 'selected': len(selected),
                               'covered_vertices': len(occupied)}


def _level_skeleton(vertices, faces):
    """Surface-edge BFS from each open root section yields a discrete Reeb graph.

    Triangulated strip diagonals still advance exactly one ring per BFS level.
    Unlike a geometric vertical slice this follows bent or descending branches.
    Junctions split into separate same-level connected sets when surfaces split.
    """
    import numpy as np
    xyz = np.asarray(vertices, dtype=float)
    edges = Counter(tuple(sorted((a, b))) for f in faces for a, b in zip(f, f[1:] + f[:1]))
    components, adjacency = _components(len(vertices), edges)
    components.sort(key=lambda c: min(vertices[i][2] for i in c))
    sections, links, records, owner = [], set(), [], {}
    for ci, component in enumerate(components):
        selected = set(component)
        boundary_edges = [e for e, count in edges.items() if count == 1 and e[0] in selected]
        boundary_vertices = {i for e in boundary_edges for i in e}
        badj = defaultdict(list)
        for a, b in boundary_edges:
            badj[a].append(b)
            badj[b].append(a)
        loops, seen = [], set()
        for start in sorted(boundary_vertices):
            if start in seen:
                continue
            seen.add(start)
            stack, loop = [start], []
            while stack:
                v = stack.pop()
                loop.append(v)
                for other in badj[v]:
                    if other not in seen:
                        seen.add(other)
                        stack.append(other)
            if len(loop) >= 3:
                loops.append(loop)
        if loops:
            def root_score(loop):
                points = xyz[loop]
                return float(np.linalg.norm(points - points.mean(axis=0), axis=1).mean())
            root_vertices = max(loops, key=root_score)
            method = 'open_boundary_section'
        else:
            # Closed or damaged source tube: measured thickest induced section.
            local_faces = [f for f in faces if f[0] in selected]
            rings, _, _ = _rings(vertices, local_faces, max_size=8)
            rings = [r for r in rings if r['vertices'][0] in selected]
            if rings:
                root_vertices = max(rings, key=lambda r: r['radius'])['vertices']
                method = 'largest_measured_ring_fallback'
            else:
                records.append({'component': ci, 'vertices': len(component), 'skipped': 'no root section'})
                continue
        distances = {v: 0 for v in root_vertices}
        queue = list(root_vertices)
        for v in queue:
            for other in adjacency[v]:
                if other not in distances:
                    distances[other] = distances[v] + 1
                    queue.append(other)
        groups = defaultdict(set)
        for v in component:
            groups[distances[v]].add(v)
        component_nodes = []
        for level, candidates in sorted(groups.items()):
            while candidates:
                start = min(candidates)
                candidates.remove(start)
                stack, ring = [start], []
                while stack:
                    v = stack.pop()
                    ring.append(v)
                    for other in adjacency[v]:
                        if other in candidates:
                            candidates.remove(other)
                            stack.append(other)
                coords = xyz[ring]
                center = coords.mean(axis=0)
                radius = float(np.linalg.norm(coords - center, axis=1).mean())
                index = len(sections)
                sections.append({'center': center.tolist(), 'radius': radius,
                                 'vertices': sorted(ring), 'component': ci,
                                 'level': level, 'root': level == 0})
                component_nodes.append(index)
                for v in ring:
                    owner[v] = index
        records.append({'component': ci, 'vertices': len(component), 'root_method': method,
                        'root_vertices': sorted(root_vertices), 'section_nodes': component_nodes})
    for a, b in edges:
        if a in owner and b in owner and owner[a] != owner[b]:
            links.add(tuple(sorted((owner[a], owner[b]))))
    return sections, sorted(links), records, owner


def nearest_axis(axes, point, *, minimum_radius=0.0):
    """Return the measured closest point and normalized arc position on axes.

    ``world_points`` is authoritative; ``points`` is a root-relative convenience
    for the existing curve scaffold contract. No bpy or spatial cache is used.
    """
    import numpy as np
    target = np.asarray(point, dtype=float)
    best, best_score = None, float('inf')
    for axis in axes:
        points = np.asarray(axis['world_points'], dtype=float)
        lengths = np.linalg.norm(points[1:, :3] - points[:-1, :3], axis=1)
        total = float(lengths.sum())
        prefix = 0.
        for i, (a, b, length) in enumerate(zip(points, points[1:], lengths)):
            if length <= 1e-12:
                continue
            t = float(np.clip(((target - a[:3]) @ (b[:3] - a[:3])) / length ** 2, 0, 1))
            position = a[:3] + t * (b[:3] - a[:3])
            radius = float(a[3] + t * (b[3] - a[3]))
            distance = float(np.linalg.norm(target - position))
            if radius >= minimum_radius:
                score = distance
                if score < best_score:
                    best_score = score
                    best = {'axis_id': axis['id'], 'segment': i, 't': t,
                            'u': (prefix + t * float(length)) / max(1e-12, total),
                            'position': position.tolist(), 'radius': radius,
                            'distance': distance}
            prefix += float(length)
    return best


def recover_wood(vertices, faces, *, weld_tolerance=1e-5):
    """Recover real root sections, branch curves and radii from triangulated wood.

    Works with the supplied disconnected tube assets. This is a section graph,
    not a vertex deformation of the supplied mesh. Detached source components
    require a documented parent inference; existing connected forks do not.
    """
    import numpy as np
    welded, polygons, mapping = _weld(vertices, faces, weld_tolerance)
    nodes, links, components, vertex_owner = _level_skeleton(welded, polygons)
    adjacency = [[] for _ in nodes]
    for a, b in links:
        adjacency[a].append(b)
        adjacency[b].append(a)
    valid = [c for c in components if 'section_nodes' in c]
    if not valid:
        raise ValueError('No measurable open or induced root section found')
    main = min(valid, key=lambda c: min(nodes[n]['center'][2] for n in c['section_nodes']))
    for comp in valid:
        comp['root_node'] = next(n for n in comp['section_nodes'] if nodes[n]['root'])
    valid = [main] + sorted([c for c in valid if c is not main],
                            key=lambda c: -nodes[c['root_node']]['radius'])
    axes, node_axis, attachments = [], {}, []
    for component in valid:
        root = component['root_node']
        # The surface quotient should already be a tree. Build an explicit
        # rooted spanning tree while reporting any unexpected extra edges.
        parent, children = {root: -1}, defaultdict(list)
        queue = [root]
        for current in queue:
            for other in sorted(adjacency[current]):
                if other not in parent:
                    parent[other] = current
                    children[current].append(other)
                    queue.append(other)
        component['graph_extra_edges'] = sum(len(adjacency[i]) for i in queue) // 2 - max(0, len(queue) - 1)
        if component['graph_extra_edges']:
            raise ValueError('Section graph contains a cycle; refusing an ambiguous branch fit')
        if len(queue) < 2:
            component['skipped'] = 'root section has no tubular length'
            continue
        attach = None
        if axes:
            child_radius = nodes[root]['radius']
            attach = nearest_axis(axes, nodes[root]['center'], minimum_radius=child_radius * .65)
            if attach is None:
                attach = nearest_axis(axes, nodes[root]['center'])
            attach['source_component'] = component['component']
            attach['source_root'] = nodes[root]['center']
            attach['source_root_radius'] = child_radius
            attach['inference'] = 'closest existing centerline with radius >= 0.65 child root radius; fallback closest'
            attachments.append(attach)
        pending = [(root, attach['axis_id'] if attach else -1,
                    attach['u'] if attach else 0., attach)]
        while pending:
            start, parent_axis, parent_u, inferred = pending.pop(0)
            path, current = [start], start
            side_roots = []
            while children[current]:
                continuation = max(children[current], key=lambda n: (nodes[n]['radius'], nodes[n]['center'][2]))
                side_roots.extend((current, n) for n in children[current] if n != continuation)
                path.append(continuation)
                current = continuation
            points = [list(nodes[n]['center']) + [nodes[n]['radius']] for n in path]
            section_ids = list(path)
            if inferred and inferred.get('connection_kind') == 'connected_fork':
                root_point = inferred['position'] + [nodes[start]['radius']]
                if np.linalg.norm(np.asarray(root_point[:3]) - points[0][:3]) > weld_tolerance:
                    points.insert(0, root_point)
                    section_ids.insert(0, inferred['section_node'])
            elif parent_axis != -1:
                # Existing connected fork has one shared exact section center.
                pass
            if len(points) < 2:
                # A one-point source tip is already included by its parent.
                continue
            axis_id = len(axes)
            origin = points[0][:3]
            parent_anchor = inferred['position'] if inferred else origin
            length = float(np.linalg.norm(np.diff(np.asarray(points)[:, :3], axis=0), axis=1).sum())
            axis = {'id': axis_id, 'parent': parent_axis, 'parent_u': parent_u,
                    'order': 0 if parent_axis == -1 else axes[parent_axis]['order'] + 1,
                    'points': [[p[i] - origin[i] for i in range(3)] + [p[3]] for p in points],
                    'root_world': origin, 'world_points': points, 'length': length,
                    'parent_anchor_world': parent_anchor,
                    'root_offset': [origin[i] - parent_anchor[i] for i in range(3)],
                    'source_component': component['component'], 'source_section_nodes': section_ids,
                    'attachment_method': 'measured_root' if parent_axis == -1 else
                    ('inferred_between_disconnected_tubes' if inferred and 'inference' in inferred else 'measured_connected_fork'),
                    'profile_vertex_counts': [len(nodes[n]['vertices']) for n in section_ids],
                    'section_points_world': [nodes[n]['center'] for n in section_ids],
                    'hosts': [], 'whorl_id': -1}
            axes.append(axis)
            for node in path:
                node_axis[node] = axis_id
            xyz = np.asarray(points)[:, :3]
            arc = np.concatenate(([0.], np.cumsum(np.linalg.norm(np.diff(xyz, axis=0), axis=1))))
            for fork, child in side_roots:
                index = path.index(fork) + (1 if len(points) > len(path) else 0)
                child_attach = float(arc[index] / max(1e-12, arc[-1]))
                # Include the fork section on the child's curve: the branch
                # begins at the shared parent point and follows its own tube.
                pending.append((child, axis_id, child_attach,
                                {'position': nodes[fork]['center'], 'connection_kind': 'connected_fork',
                                 'section_node': fork}))
    # The first radius on a connected side branch should measure its own next
    # cross section, rather than inherit the wider parent junction section.
    errors = []
    segment_a, segment_delta, segment_r0, segment_dr = [], [], [], []
    for axis in axes:
        p = np.asarray(axis['world_points'], dtype=float)
        for a, b in zip(p, p[1:]):
            if np.linalg.norm(b[:3] - a[:3]) > 1e-12:
                segment_a.append(a[:3]); segment_delta.append(b[:3] - a[:3])
                segment_r0.append(a[3]); segment_dr.append(b[3] - a[3])
    starts, delta = np.asarray(segment_a), np.asarray(segment_delta)
    r0, dr = np.asarray(segment_r0), np.asarray(segment_dr)
    lengths2 = (delta * delta).sum(axis=1)
    for vertex in np.asarray(welded):
        t = np.clip(((vertex - starts) * delta).sum(axis=1) / lengths2, 0, 1)
        distances = np.linalg.norm(vertex - (starts + t[:, None] * delta), axis=1)
        index = int(np.argmin(distances))
        errors.append(abs(float(distances[index] - (r0[index] + t[index] * dr[index]))))
    height = max(v[2] for v in welded) - min(v[2] for v in welded)
    section_spread = []
    for node in nodes:
        if len(node['vertices']) >= 3:
            radial = np.linalg.norm(np.asarray(welded)[node['vertices']] - node['center'], axis=1)
            section_spread.extend(abs(float(r) - node['radius']) for r in radial)
    return {'schema': 'pcg-plants.reverse-wood.v1', 'axes': axes,
            'root_origin_world': nodes[main['root_node']]['center'],
            'root_origin_method': 'mean of open root boundary vertices of the lowest recovered component',
            'method': 'weld exact seams; open-root surface-edge BFS level-set Reeb sections; mean section centers and measured mean radii',
            'point_space': 'points: root-relative source world metres; world_points: absolute source world metres; radius: metres',
            'topology': {'source': topology(vertices, faces), 'welded': topology(welded, polygons),
                         'sections': len(nodes), 'section_edges': len(links), 'axes': len(axes)},
            'fit': {'metric': 'absolute radial residual to closest recovered piecewise-linear tapered tube; not exact mesh Hausdorff',
                    'samples': len(errors), 'mean': float(np.mean(errors)),
                    'p95': float(np.percentile(errors, 95)), 'maximum': max(errors),
                    'p95_height_ratio': float(np.percentile(errors, 95) / height),
                    'section_radius_spread_mean': float(np.mean(section_spread))},
            'components': components, 'inferred_attachments': attachments,
            'sections': nodes, 'section_edges': links,
            'nearest_axis_hints': {'source_vertex_axis': [node_axis.get(vertex_owner.get(i), -1) for i in mapping]},
            'limits': ['Disconnected source tubes have no authoritative parent relation; nearest thicker centerline is an explicit inference.',
                       'Disconnected component roots retain their measured offset from inferred parents; no connector is invented.',
                       'Circular curve profiles approximate irregular, buttressed or elliptical source sections.',
                       'A shared connected fork uses the child first measured radius at its common junction point.',
                       'Section means preserve bends; changing vertex/ring spacing or non-tubular topology may require another extractor.',
                       'Source mesh is never deformed or returned as generated branch geometry.']}


def _components(n, edges):
    adjacency = [[] for _ in range(n)]
    for a, b in edges:
        adjacency[a].append(b)
        adjacency[b].append(a)
    seen, result = set(), []
    for start in range(n):
        if start in seen:
            continue
        stack, comp = [start], []
        seen.add(start)
        while stack:
            v = stack.pop()
            comp.append(v)
            for other in adjacency[v]:
                if other not in seen:
                    seen.add(other)
                    stack.append(other)
        result.append(comp)
    return result, adjacency


def topology(vertices, faces):
    edges = Counter(tuple(sorted((a, b))) for f in faces for a, b in zip(f, f[1:] + f[:1]))
    comps, adjacency = _components(len(vertices), edges)
    return {'vertices': len(vertices), 'faces': len(faces),
            'face_sizes': dict(Counter(map(len, faces))),
            'components': sorted(map(len, comps), reverse=True),
            'boundary_edges': sum(n == 1 for n in edges.values()),
            'nonmanifold_edges': sum(n > 2 for n in edges.values()),
            'valence': dict(Counter(map(len, adjacency)))}


def _export_blender(source, output):
    import bpy
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    registry = json.loads(bpy.data.texts['PCGR_Registry.json'].as_string())
    records = []
    for asset in registry['assets']:
        obj = bpy.data.objects[asset['wood']]
        scene = bpy.data.scenes[asset['scene']]
        cached_matrix_world = [list(row) for row in obj.matrix_world]
        bpy.context.window.scene = scene
        bpy.context.view_layer.update()
        vertices = [list(obj.matrix_world @ v.co) for v in obj.data.vertices]
        faces = [list(f.vertices) for f in obj.data.polygons]
        records.append({'key': asset['key'], 'object': obj.name,
                        'source_object': asset['source_wood'],
                        'vertex_space': 'absolute source world coordinates (matrix_world applied)',
                        'matrix_world': [list(row) for row in obj.matrix_world],
                        'cached_matrix_world_before_scene_update': cached_matrix_world,
                        'matrix_basis': [list(row) for row in obj.matrix_basis],
                        'location': list(obj.location),
                        'evaluated_matrix_world': [list(row) for row in obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world],
                        'unit_system': scene.unit_settings.system,
                        'unit_scale_length': scene.unit_settings.scale_length,
                        'vertices': vertices, 'faces': faces,
                        'topology': topology(vertices, faces)})
        print(asset['key'], json.dumps(records[-1]['topology']), flush=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    if hashlib.sha256(source.read_bytes()).hexdigest() != before:
        raise RuntimeError('Read-only source identity changed')
    with output.open('x', encoding='utf-8') as stream:
        json.dump({'source': str(source), 'source_sha256': before,
                   'reader': bpy.app.version_string, 'source_unchanged': True,
                   'assets': records}, stream, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export-source')
    parser.add_argument('--input')
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    if args.export_source:
        _export_blender(Path(args.export_source), Path(args.output))
    elif args.input:
        source = json.loads(Path(args.input).read_text(encoding='utf-8'))
        results = []
        for asset in source['assets']:
            record = recover_wood(asset['vertices'], asset['faces'])
            record['key'] = asset['key']
            record['source_object'] = {key: asset[key] for key in
                                      ('object', 'source_object', 'vertex_space', 'matrix_world',
                                       'matrix_basis', 'location', 'evaluated_matrix_world',
                                       'cached_matrix_world_before_scene_update',
                                       'unit_system', 'unit_scale_length') if key in asset}
            results.append(record)
            print(asset['key'], len(record['axes']), record['fit'], flush=True)
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open('x', encoding='utf-8') as stream:
            json.dump({'source': source['source'], 'source_sha256': source.get('source_sha256'),
                       'input_sha256': hashlib.sha256(Path(args.input).read_bytes()).hexdigest(),
                       'extractor_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                       'assets': results}, stream, ensure_ascii=False)


if __name__ == '__main__':
    main()
