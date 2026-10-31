"""Read-only audit of observed parent/child radii in saved wood experiments.

Run in background Blender 5.2 with --disable-autoexec.  Only disposable root
group copies are rerouted to wire meshes.  No blend is saved, no builder or
generator evaluator is imported, and an existing report is never overwritten.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector


SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
BASE = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
DEFAULTS = {
    'Curve Mode': 'Bezier 3 Controls', 'Radius Mode': 'Linear Taper',
    'Longitudinal Samples': 65, 'Radial Segments': 32, 'Wood Subdivision': 0,
    'Root Start Offset': [0., 0., 0.], 'Middle Control Offset': [0., 0., 0.],
    'Root End Offset': [0., 0., 0.], 'Radius Scale': 1., 'Debug View': 'Surface',
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def simple(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bpy.types.ID):
        return {'name': value.name, 'type': value.bl_rna.identifier}
    return list(value)


def sockets(tree):
    return {s.name: s for s in tree.interface.items_tree
            if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}


def input_value(modifier, socket):
    return getattr(modifier.properties.inputs, socket.identifier).value


def wire_route(tree):
    output = next(n for n in tree.nodes
                  if n.bl_idname == 'NodeGroupOutput' and n.is_active_output)
    source = output.inputs['Skeleton Curves']
    if len(source.links) != 1:
        raise ValueError('Skeleton Curves must have exactly one source')
    upstream = source.links[0].from_socket
    wire = tree.nodes.new('GeometryNodeCurveToMesh')
    tree.links.new(upstream, wire.inputs['Curve'])
    for link in list(output.inputs['Geometry'].links):
        tree.links.remove(link)
    tree.links.new(wire.outputs['Mesh'], output.inputs['Geometry'])


def observed_axes(obj, modifier):
    original = modifier.node_group
    original_values = {name: input_value(modifier, sock)
                       for name, sock in sockets(original).items()}
    # RNA vectors are views; snapshot their numeric values before rerouting.
    original_values = {k: list(v) if isinstance(v, Vector) else v
                       for k, v in original_values.items()}
    copied = original.copy()
    try:
        wire_route(copied)
        modifier.node_group = copied
        inputs = sockets(copied)
        for name, value in original_values.items():
            getattr(modifier.properties.inputs, inputs[name].identifier).value = value
        for name, value in DEFAULTS.items():
            getattr(modifier.properties.inputs, inputs[name].identifier).value = value
        obj.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        graph.update()
        evaluated = obj.evaluated_get(graph)
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        try:
            attrs = [mesh.attributes.get(n) for n in ('pgx_axis', 'pgx_u', 'pgx_radius')]
            if any(a is None or a.domain != 'POINT' or len(a.data) != len(mesh.vertices)
                   for a in attrs):
                raise ValueError('Missing or misaligned observed point-domain attributes')
            result = defaultdict(list)
            for j, vertex in enumerate(mesh.vertices):
                identity, u, radius = (a.data[j].value for a in attrs)
                result[int(identity)].append({'co': list(vertex.co), 'u': float(u),
                                               'radius': float(radius)})
            for points in result.values():
                points.sort(key=lambda p: p['u'])
            return dict(result), {k: simple(v) for k, v in original_values.items()}
        finally:
            evaluated.to_mesh_clear()
    finally:
        modifier.node_group = original
        for name, socket in sockets(original).items():
            getattr(modifier.properties.inputs, socket.identifier).value = original_values[name]
        bpy.data.node_groups.remove(copied)


def arc_sample(points, fraction):
    """Interpolate observed radii by the observed polygon's physical arc length."""
    coords = [Vector(row['co']) for row in points]
    lengths = [(b - a).length for a, b in zip(coords, coords[1:])]
    target = min(1., max(0., float(fraction))) * sum(lengths)
    walked = 0.
    for j, length in enumerate(lengths):
        if walked + length >= target or j == len(lengths) - 1:
            factor = min(1., max(0., (target - walked) / max(length, 1e-20)))
            radius = points[j]['radius'] * (1. - factor) + points[j + 1]['radius'] * factor
            position = coords[j].lerp(coords[j + 1], factor)
            return radius, list(position), j, factor
        walked += length
    raise ValueError('Axis has no segments')


def audit_source(path):
    path = path.resolve()
    identity = sha(path)
    bpy.ops.wm.open_mainfile(filepath=str(path))
    manifest = json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    result = {'path': str(path.relative_to(ROOT)).replace('\\', '/'),
              'sha256_before': identity, 'recipes': {}}
    for key, recipe in manifest['recipes'].items():
        bpy.context.window.scene = bpy.data.scenes[recipe['scene']]
        obj = bpy.data.objects[recipe['live_object']]
        modifier = obj.modifiers[recipe['modifier']]
        axes, saved = observed_axes(obj, modifier)
        records = []
        for axis in recipe['axes']:
            parent, own = int(axis['parent']), int(axis['id'])
            if parent < 0:
                continue
            root = axes[own][0]
            radius, co, segment, factor = arc_sample(axes[parent], axis['parent_u'])
            ratio = root['radius'] / radius
            tolerance = max(1e-9, radius * 1e-6)
            records.append({'axis': own, 'parent': parent, 'role': axis['role'],
                            'parent_u': axis['parent_u'], 'child_root_u': root['u'],
                            'child_root_radius': root['radius'], 'parent_attachment_radius': radius,
                            'ratio': ratio, 'strictly_smaller': root['radius'] < radius,
                            'difference': root['radius'] - radius,
                            'greater_beyond_float_tolerance': root['radius'] > radius + tolerance,
                            'near_equal': abs(root['radius'] - radius) <= tolerance,
                            'child_root_position': root['co'], 'parent_attachment_position': co,
                            'attachment_gap': (Vector(root['co']) - Vector(co)).length,
                            'parent_observed_segment': segment, 'segment_factor': factor})
        result['recipes'][key] = {
            'saved_parameters': saved, 'evaluated_parameters': DEFAULTS,
            'axis_count': len(axes), 'child_count': len(records),
            'strict_violation_count': sum(not r['strictly_smaller'] for r in records),
            'greater_beyond_float_tolerance_count': sum(r['greater_beyond_float_tolerance'] for r in records),
            'near_equal_count': sum(r['near_equal'] for r in records),
            'maximum_child_parent_radius_ratio': max(r['ratio'] for r in records),
            'observed_sample_counts': sorted(set(len(p) for p in axes.values())),
            'rows': records,
        }
        print('__RADIUS_AUDIT__', key, result['recipes'][key]['strict_violation_count'],
              '/', len(records), 'max ratio', result['recipes'][key]['maximum_child_parent_radius_ratio'], flush=True)
    result['sha256_after'] = sha(path)
    result['source_unchanged'] = result['sha256_after'] == identity
    if not result['source_unchanged']:
        raise RuntimeError('Source changed during read-only audit')
    result['totals'] = {name: sum(r[name] for r in result['recipes'].values()) for name in (
        'axis_count', 'child_count', 'strict_violation_count',
        'greater_beyond_float_tolerance_count', 'near_equal_count')}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', action='append', type=Path)
    parser.add_argument('--report', required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    if args.report.exists():
        raise FileExistsError(args.report)
    sources = args.source or [BASE / 'PCG-Bezier-Cone-Experiment-v2.blend',
                              BASE / 'recovery/PCG-Bezier-Cone-Experiment-v2.blend']
    report = {'schema': 'pcg-plants.experimental-parent-radius-audit.v1',
              'date': '2026-10-24', 'blender_version': bpy.app.version_string,
              'reader': str(SCRIPT.relative_to(ROOT)).replace('\\', '/'), 'reader_sha256': sha(SCRIPT),
              'method': 'Observed Skeleton Curves converted to wire mesh in a disposable root-group copy; '
                        'pgx_axis/u/radius read from point attributes; parent radius interpolated by '
                        'physical arc length on its observed polyline. All parent >= 0 axes included.',
              'limits': ['Default Bezier 3 Controls + Linear Taper only.',
                         'No claim about fused fork topology or surface intersections.',
                         'Subsample interpolation of the observed parent polygon, not an analytic curve.'],
              'snapshots': [audit_source(path) for path in sources]}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('__RADIUS_AUDIT_REPORT__', args.report, flush=True)


if __name__ == '__main__':
    main()
