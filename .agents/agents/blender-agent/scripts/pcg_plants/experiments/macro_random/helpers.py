"""Read-only compilation of the semantic leader used by macro-trunk nodes.

All coordinates retain the accepted source-asset coordinate system and units.
The phase contract deliberately excludes any measured/inferred gap between
successive source axes: intervals are weighted by the original axis arc times
its semantic cut.  The single reference fit includes those short transitions;
their lengths are reported rather than silently relabelled as measured stem.
This module never edits a bpy datablock or writes a blend file.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys


LEADERS = {
    'Mondstadt': ((0, 3), (.6114128232, 1.)),
    'Fontaine_Pine': ((0,), (1.,)),
    'Ginkgo': ((0, 3), (.9483191371, 1.)),
    'Chenyu_B': ((0, 21), (.9084885120, 1.)),
}
GROUP_TOLERANCE = 1e-6
MINIMUM_REMAP_SLOPE = .25


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def json_encode(value):
    """Stable JSON for embedded metadata, rejecting nonfinite numeric values."""
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)


def _distance(a, b):
    return math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))


def _arc_data(points):
    lengths = [_distance(a, b) for a, b in zip(points, points[1:])]
    cumulative = [0.]
    for value in lengths:
        cumulative.append(cumulative[-1] + value)
    if not math.isfinite(cumulative[-1]) or cumulative[-1] <= 1e-12:
        raise ValueError('SourceCurve must have a finite positive arc length')
    return cumulative, cumulative[-1]


def _prefix(points, cumulative, total, cut):
    """Retain samples before cut, then insert the exact polyline arc sample."""
    target = total * float(cut)
    if cut >= 1.:
        return [list(p) for p in points]
    result = [list(points[0])]
    for j in range(1, len(points)):
        if cumulative[j] < target:
            if _distance(result[-1], points[j]) > 1e-12:
                result.append(list(points[j]))
            continue
        length = cumulative[j] - cumulative[j - 1]
        if length <= 1e-12:
            continue
        weight = min(1., max(0., (target - cumulative[j - 1]) / length))
        endpoint = [(1. - weight) * a + weight * b for a, b in zip(points[j - 1], points[j])]
        if _distance(result[-1], endpoint) > 1e-12:
            result.append(endpoint)
        return result
    raise ValueError('Could not resolve semantic cut within source arc')


def _source_points(axis, bpy):
    name = axis['source_object']
    source = bpy.data.objects.get(name)
    if source is None or source.type != 'CURVE' or len(source.data.splines) != 1:
        raise ValueError('Expected one loaded SourceCurve spline: ' + name)
    spline = source.data.splines[0]
    # Accepted source curves are ordered POLY samples.  Do not accidentally
    # treat Bezier handles or NURBS control points as an evaluated centerline.
    if spline.type != 'POLY' or spline.use_cyclic_u:
        raise ValueError('Expected a noncyclic POLY SourceCurve: ' + name)
    local = [[float(v) for v in point.co[:3]] for point in spline.points]
    origin = [float(v) for v in axis['source_origin']]
    if len(local) < 2 or len(origin) != 3 or not all(math.isfinite(v) for p in local + [origin] for v in p):
        raise ValueError('Invalid source samples/origin: ' + name)
    return [[p[k] + origin[k] for k in range(3)] for p in local], origin


def compile_reference(key, recipe):
    """Compile a JSON-compatible leader, fit, and fixed-topology fork capacity.

    ``recipe`` is one current PCE_Experiment.json recipe record.  Each axis must
    identify its actual loaded SourceCurve and original source_origin.  Leader
    connectivity/roles are checked against the explicit semantic specification.
    ``source_lengths`` stores complete source arcs; ``source_prefix_lengths``
    stores semantic length*cut; ``phase_intervals`` normalizes their sum.
    ``first_branch_capacity`` is global master arc phase, while the companion
    ``first_branch_capacity_source_u`` is the root-axis source-u interval.
    """
    import bpy
    experiments = Path(__file__).resolve().parents[1]
    if str(experiments) not in sys.path:
        sys.path.insert(0, str(experiments))
    from fit_bezier_trunk_data import fit_curve

    if key not in LEADERS:
        raise ValueError('No explicit semantic leader for recipe: ' + str(key))
    leader_ids, cuts = LEADERS[key]
    axes = {int(axis['id']): axis for axis in recipe['axes']}
    if len(axes) != len(recipe['axes']):
        raise ValueError('Duplicate source axis IDs in ' + key)
    for j, identity in enumerate(leader_ids):
        axis = axes[identity]
        if axis['role'] != 'trunk':
            raise ValueError('Semantic leader axis is not role trunk: ' + str(identity))
        expected_parent = -1 if j == 0 else leader_ids[j - 1]
        if int(axis['parent']) != expected_parent:
            raise ValueError('Semantic leader parent mismatch: ' + str(identity))
        if j and abs(float(axis['parent_u']) - cuts[j - 1]) > GROUP_TOLERANCE:
            raise ValueError('Semantic leader cut/continuation parent_u mismatch: ' + str(identity))

    source_lengths, prefix_lengths, origins, prefixes = {}, {}, {}, {}
    for identity, cut in zip(leader_ids, cuts):
        points, origin = _source_points(axes[identity], bpy)
        cumulative, length = _arc_data(points)
        sid = str(identity)
        source_lengths[sid] = length
        prefix_lengths[sid] = length * cut
        prefixes[sid] = _prefix(points, cumulative, length, cut)
        origins[sid] = origin
    semantic_length = sum(prefix_lengths.values())
    phase_intervals, position = {}, 0.
    reference_points, transitions = [], []
    for identity in leader_ids:
        sid = str(identity)
        start = position
        position += prefix_lengths[sid] / semantic_length
        phase_intervals[sid] = [start, position]
        prefix = prefixes[sid]
        if reference_points:
            gap = _distance(reference_points[-1], prefix[0])
            transitions.append({'previous_axis': leader_ids[len(transitions)], 'next_axis': identity,
                                'gap_length': gap, 'previous_end': list(reference_points[-1]),
                                'next_start': list(prefix[0]),
                                'policy': 'Include source-origin transition in reference fit; exclude transition gap from semantic source-arc phase.'})
        for point in prefix:
            if not reference_points or _distance(reference_points[-1], point) > 1e-12:
                reference_points.append(list(point))
    phase_intervals[str(leader_ids[-1])][-1] = 1.
    root_origin = origins[str(leader_ids[0])]
    reference_height = reference_points[-1][2] - root_origin[2]
    if reference_height <= 0.:
        raise ValueError('Semantic leader must end above its root source origin: ' + key)
    fitted = fit_curve(reference_points)

    root_id, root_cut = leader_ids[0], cuts[0]
    primary = sorted((axis for axis in axes.values()
                      if int(axis['parent']) == root_id and axis['role'] == 'scaffold'
                      and 0. <= float(axis['parent_u']) <= root_cut + GROUP_TOLERANCE),
                     key=lambda axis: (float(axis['parent_u']), int(axis['id'])))
    groups = []
    for axis in primary:
        value = float(axis['parent_u'])
        if not groups or abs(value - groups[-1]['source_u']) > GROUP_TOLERANCE:
            groups.append({'source_u': value, 'axis_ids': []})
        groups[-1]['axis_ids'].append(int(axis['id']))
    if not groups:
        raise ValueError('No primary scaffold group in semantic root prefix: ' + key)
    first_u = groups[0]['source_u']
    source_capacity = [first_u * MINIMUM_REMAP_SLOPE,
                       root_cut - (root_cut - first_u) * MINIMUM_REMAP_SLOPE]
    root_end_phase = phase_intervals[str(root_id)][1]
    global_capacity = [value / root_cut * root_end_phase for value in source_capacity]
    deltas = [b['source_u'] - a['source_u'] for a, b in zip(groups, groups[1:])]
    minimum_source_spacing = MINIMUM_REMAP_SLOPE * min(deltas) if deltas else 0.
    return {
        'schema': 'pcg-plants.macro-reference.v1', 'recipe_key': key,
        'leader_ids': list(leader_ids),
        'source_cuts': {str(identity): cut for identity, cut in zip(leader_ids, cuts)},
        'source_lengths': source_lengths, 'source_prefix_lengths': prefix_lengths,
        'source_prefix_total_length': semantic_length, 'phase_intervals': phase_intervals,
        'reference_points': reference_points, 'reference_fit': fitted,
        'root_origin': root_origin, 'reference_height': reference_height,
        'source_origin_transitions': transitions,
        'reference_fit_transition_policy': 'One endpoint-fixed cubic fits the ordered global prefix samples including original source-origin gaps. Semantic phase intervals exclude those gaps and exclude every side tail after its cut.',
        'primary_branch_ids': [int(axis['id']) for axis in primary],
        'primary_u_groups': groups, 'first_source_u': first_u,
        'first_branch_capacity': global_capacity,
        'first_branch_capacity_source_u': source_capacity,
        'minimum_source_group_spacing': minimum_source_spacing,
        'minimum_remap_slope': MINIMUM_REMAP_SLOPE,
        'group_source_u_tolerance': GROUP_TOLERANCE,
        'topology_policy': 'Only existing root-prefix primary scaffold groups may move; preserve order, equal-u groups, original parents, and leader intervals.',
    }
