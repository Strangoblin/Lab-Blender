"""Read-only independent saved-candidate probes for growth and three seed layers.

No builder, recipe extractor or growth evaluator is imported.  The reader
changes cloned node groups in a disposable background process and never saves
the blend.  Numeric evidence is finite behavioral evidence, not art approval.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import bpy
import numpy as np

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parent.parent))
from pcg.core.rna import assign_parameters, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.validate_reverse import (Probe as ReverseProbe, same, affine_residual,
    runtime_objects, seam_pairs, seam_error, sha, route, record_mesh)
from pcg_plants.compare_reverse import material_image_evidence

KEYS = {'Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B'}
INPUTS = ('Growth', 'Height Scale', 'Width Scale', 'Trunk Scale', 'Trunk Seed',
          'Branch Seed', 'Foliage Seed', 'Trunk Variation', 'Branch Variation',
          'Foliage Variation', 'Branch Density', 'Foliage Density', 'Foliage Scale',
          'Source Profile', 'Source Shape', 'Smooth Normal', 'Normal Scale',
          'Leaf Color', 'Show Trunk', 'Show Boughs', 'Show Twigs', 'Show Foliage', 'Debug View', 'Structure View')
OUTPUTS = ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts',
           'Trunk', 'Boughs', 'Twigs', 'Crown Hosts')
BASELINE_V2 = 'Data/261018-PCG-Plants/candidates/reverse-assets-v1/PCG-Reverse-v2.blend'
BASELINE_SHA = 'aec8af826f51f5d9bc91f32ea4129140af8adbc0a562fed07608b98bf8cb4393'
SOURCE_SHA = '3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb'
PERSONAL_SHA = '25249c600bb51e179ec1b6c549dff87c170e25a360bd2e9de87d8be8276a4395'


class Probe(ReverseProbe):
    def __init__(self, obj, modifier='Growth Tree'):
        self.obj = obj
        self.modifier = obj.modifiers[modifier]
        self.original = self.modifier.node_group
        self.defaults = parameters(self.modifier)
        self.records = []

    def take(self, label, output, changes=None):
        tree = self.original.copy()
        started = time.perf_counter()
        try:
            route(tree, output)
            self.modifier.node_group = tree
            assign_parameters(self.modifier, self.defaults, defaults=False)
            if changes:
                assign_parameters(self.modifier, changes, defaults=False)
            actual = parameters(self.modifier)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            graph.update()
            evaluated = self.obj.evaluated_get(graph)
            mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
            try:
                record = record_mesh(mesh)
                uv_layer = mesh.uv_layers.get('uv_0')
                if uv_layer:
                    uv = record['uv']['uv_0']
                    loop_vertex = np.empty(len(mesh.loops), dtype=np.int32)
                    mesh.loops.foreach_get('vertex_index', loop_vertex)
                    record['corners'] = (record['co'][loop_vertex].copy(), uv.copy())
                if output == 'Foliage' and label in ('baseline', 'accepted-v2'):
                    record['public']['material_images'] = material_image_evidence(mesh.materials)
                    record['public']['explicit_material_uv_maps'] = sorted({n.uv_map
                        for m in mesh.materials if m and m.node_tree for n in m.node_tree.nodes
                        if n.bl_idname == 'ShaderNodeUVMap'})
            finally:
                evaluated.to_mesh_clear()
            record['public'].update(label=label, output=output, parameters=actual,
                                    seconds=time.perf_counter() - started)
            self.records.append(record['public'])
            return record
        finally:
            self.modifier.node_group = self.original
            assign_parameters(self.modifier, self.defaults, defaults=False)
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
            bpy.data.node_groups.remove(tree)


def attr(record, *names):
    for name in names:
        if name in record['attrs']:
            return record['attrs'][name]
    return None


def ids(record, *names):
    values = attr(record, *names)
    nursery = attr(record, 'pg_nursery')
    if values is not None and nursery is not None and len(nursery) == len(values):
        values = values[np.asarray(nursery) == 0]
    return set(map(int, values)) if values is not None else None


def position_map(record, identities=('pcr_axis', 'pcr_node')):
    arrays = [record['attrs'].get(name) for name in identities]
    if any(a is None for a in arrays):
        return None
    return {tuple(map(int, values)): point.astype(float)
            for values, point in zip(zip(*arrays), record['co'])}


def point_set_distance(a, b):
    """Bidirectional vertex distances, independent of output join order."""
    from mathutils.kdtree import KDTree
    from mathutils import Vector
    aa, bb = a['co'], b['co']
    if not len(aa) or not len(bb):
        return {'comparable': False, 'reason': 'Empty record'}
    distances = []
    for source, target in ((aa, bb), (bb, aa)):
        tree = KDTree(len(target))
        for index, point in enumerate(target):
            tree.insert(Vector(point), index)
        tree.balance()
        distances.extend(tree.find(Vector(point))[2] for point in source)
    return {'comparable': True, 'maximum': max(distances),
            'mean': float(np.mean(distances)), 'count_a': len(aa), 'count_b': len(bb),
            'triangles_a': len(a['triangles']), 'triangles_b': len(b['triangles']),
            'scope': 'Finite bidirectional vertex nearest-neighbor distances; not Hausdorff'}


def uv_corner_comparison(a, b):
    """Compare associated UV-position corners without assuming face/join order."""
    if 'corners' not in a or 'corners' not in b:
        return {'comparable': False, 'reason': 'Explicit uv_0 corner data unavailable'}
    def buckets(record):
        points, uv = record['corners']
        result = {}
        for point, coord in zip(points, uv):
            result.setdefault(tuple(np.round(coord, 6)), []).append(point)
        return result
    aa, bb = buckets(a), buckets(b)
    if set(aa) != set(bb):
        return {'comparable': False, 'reason': 'UV corner values differ',
                'unique_uv_a': len(aa), 'unique_uv_b': len(bb)}
    maximum, wrong = 0., []
    for uv in aa:
        if len(aa[uv]) != len(bb[uv]):
            wrong.append({'uv': list(map(float, uv)), 'a': len(aa[uv]), 'b': len(bb[uv])})
            continue
        x, y = np.asarray(aa[uv], dtype=float), np.asarray(bb[uv], dtype=float)
        d = np.linalg.norm(x[:, None, :] - y[None, :, :], axis=2)
        maximum = max(maximum, float(d.min(axis=0).max()), float(d.min(axis=1).max()))
    return {'comparable': not wrong, 'maximum_position_error': maximum,
            'mismatched_uv_multiplicities': wrong[:10], 'unique_uv_values': len(aa),
            'scope': 'Per-uv_0 coordinate multiplicity and associated corner positions, independent of output order'}


def common_point_motion(a, b, names=('pcr_axis', 'pcr_node')):
    am, bm = position_map(a, names), position_map(b, names)
    if am is None or bm is None:
        return {'comparable': False, 'reason': 'Persistent identities unavailable'}
    common = sorted(set(am).intersection(bm))
    distances = [float(np.linalg.norm(am[key] - bm[key])) for key in common]
    return {'comparable': bool(common), 'common_points': len(common),
            'maximum': max(distances, default=0.),
            'mean': float(np.mean(distances)) if distances else 0.}


def topology_parent_evidence(skeleton, recipe):
    axis_values = attr(skeleton, 'pg_axis', 'pcr_axis', 'pgr_axis')
    if axis_values is None:
        return {'comparable': False, 'reason': 'Missing persistent axis identities'}
    present = set(map(int, axis_values))
    axes = {int(a['id']): a for a in recipe['axes']}
    missing = [(child, int(axes[child]['parent'])) for child in present
               if child in axes and int(axes[child].get('parent', -1)) >= 0
               and int(axes[child]['parent']) not in present]
    fronts = attr(skeleton, 'pg_growth')
    sampled = attr(skeleton, 'pg_sample_u')
    sampled_ahead, roots_not_reached = [], []
    if fronts is not None and sampled is not None:
        sampled_ahead = np.flatnonzero(sampled - fronts > 2e-5).tolist()
        # Branch anchor randomization is bounded to 0.025 * variation.  The
        # reader uses that public bound instead of reproducing its hash.
        for child in present:
            row = axes[child]
            parent = int(row.get('parent', -1))
            if parent < 0 or parent not in present:
                continue
            front = float(np.max(fronts[axis_values == parent]))
            if front + .025 + 2e-5 < float(row['parent_u']):
                roots_not_reached.append({'child': child, 'parent': parent,
                                          'parent_front': front, 'source_anchor_u': row['parent_u']})
    return {'comparable': True, 'present_axes': sorted(present), 'missing_parents': missing,
            'front_attributes_available': fronts is not None and sampled is not None,
            'samples_ahead_of_growth_front': sampled_ahead[:10],
            'child_anchors_ahead_of_parent_front': roots_not_reached,
            'scope': 'Visible child requires visible parent; source inferred ancestry remains provisional'}


def uniform_color(record):
    color = attr(record, 'pcr_leaf_color', 'pgr_leaf_color')
    return {'available': color is not None,
            'maximum_channel_spread': float(np.ptp(color, axis=0).max()) if color is not None and len(color) else 0.}


def v2_baselines(keys):
    """Append saved v2 scenes into memory, evaluate, then return detached arrays."""
    path = ROOT / BASELINE_V2
    if sha(path) != BASELINE_SHA:
        raise RuntimeError('Accepted v2 baseline identity changed')
    with bpy.data.libraries.load(str(path), link=False) as (_, loaded):
        loaded.scenes = ['PCR_' + key for key in keys]
    records = {}
    for key, scene in zip(keys, loaded.scenes):
        if scene is None:
            raise RuntimeError('Missing v2 reference scene for ' + key)
        bpy.context.window.scene = scene
        obj = next(o for o in scene.objects if o.modifiers.get('Reverse Tree'))
        probe = Probe(obj, 'Reverse Tree')
        records[key] = {name: probe.take('accepted-v2', name) for name in ('Stems', 'Foliage', 'Skeleton Curves')}
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--asset', action='append')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    report = (ROOT / args.report).resolve()
    if not report.is_relative_to(ROOT / 'Data/261018-PCG-Plants/reports') or report.exists():
        raise ValueError('Use a fresh plant report path')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Use a fresh background candidate with --disable-autoexec')
    candidate = Path(bpy.data.filepath)
    candidate_sha = sha(candidate)
    registry = json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    recipes = registry['recipes']
    if isinstance(recipes, list):
        recipes = {r['key']: r for r in recipes}
    selected = sorted(set(recipes).intersection(args.asset or recipes))
    old = v2_baselines(selected)
    checks, snapshots = [], {}
    def check(name, condition, evidence=None):
        checks.append({'name': name, 'passed': bool(condition), 'evidence': evidence})
    check('registry_schema', registry.get('schema') == 'pcg-plants.growth.v1')
    check('four_accepted_recipes', set(recipes) == KEYS)
    check('accepted_v2_identity', sha(ROOT / BASELINE_V2) == BASELINE_SHA)
    check('registry_previous_candidate_identity',
          Path(registry.get('previous_candidate', '')).resolve() == (ROOT / BASELINE_V2).resolve()
          and registry.get('previous_candidate_sha256') == BASELINE_SHA)
    source = (ROOT / registry['source']).resolve()
    source_sha = sha(source)
    check('source_accepted_identity', source_sha == registry['source_sha256'] == SOURCE_SHA)
    personal = ROOT / registry['personal_source']['path']
    personal_sha = sha(personal)
    check('personal_source_identity', personal_sha == registry['personal_source']['sha256'] == PERSONAL_SHA)
    with bpy.data.libraries.load(str(personal), link=False) as (_, loaded):
        loaded.node_groups = ['Smooth Normal']
    source_smooth = loaded.node_groups[0]
    check('personal_smooth_graph_preserved', tree_signature(source_smooth) == tree_signature(bpy.data.node_groups[registry['smooth_group']]))
    measured_foliage = {}
    for path, expected in registry.get('measurements', {}).items():
        measurement = ROOT / path
        check('measurement_identity.' + path, sha(measurement) == expected)
        content = json.loads(measurement.read_text(encoding='utf-8'))
        for asset in content.get('assets', []):
            if 'families' in asset and 'family_instances' in asset:
                measured_foliage[asset['key']] = asset
    for key in selected:
        recipe = recipes[key]
        bpy.context.window.scene = bpy.data.scenes[recipe.get('scene', 'PG_' + key)]
        obj = bpy.data.objects[recipe.get('object', 'PG_' + key)]
        probe = Probe(obj)
        tree = probe.original
        inputs = {s.name for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}
        outputs = {s.name for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT'}
        check(key + '.input_contract', set(INPUTS).issubset(inputs), sorted(inputs))
        check(key + '.output_contract', set(OUTPUTS).issubset(outputs), sorted(outputs))
        check(key + '.no_runtime_driver', obj.animation_data is None or not obj.animation_data.drivers)
        refs = runtime_objects(tree)
        source_names = {recipe['source_record'][kind] for kind in ('wood', 'foliage')}
        check(key + '.no_whole_source_mesh_input', not refs.intersection(source_names), sorted(refs))
        check(key + '.point_scaffold_input', obj.type == 'MESH' and not obj.data.polygons)
        if key in measured_foliage:
            maximum_family_faces = max(len(f['faces']) for f in measured_foliage[key]['families'])
            runtime_meshes = {name: len(bpy.data.objects[name].data.polygons) for name in refs
                              if bpy.data.objects[name].type == 'MESH'}
            check(key + '.runtime_meshes_are_scaffolds_or_small_family_templates',
                  all(count <= maximum_family_faces for count in runtime_meshes.values()), runtime_meshes)
        baseline = {'Growth': 1., 'Height Scale': 1., 'Width Scale': 1., 'Trunk Scale': 1.,
                    'Trunk Seed': 7, 'Branch Seed': 7, 'Foliage Seed': 7,
                    'Trunk Variation': 0., 'Branch Variation': 0., 'Foliage Variation': 0.,
                    'Branch Density': 1., 'Foliage Density': 1., 'Foliage Scale': 1.,
                    'Source Profile': 1., 'Source Shape': 1., 'Smooth Normal': False,
                    'Show Trunk': True, 'Show Boughs': True, 'Show Twigs': True,
                    'Show Foliage': True, 'Debug View': 'Shaded', 'Structure View': 'All'}
        base = {output: probe.take('baseline', output, baseline) for output in OUTPUTS}
        diagonal = max(float(np.linalg.norm(np.ptp(base['Stems']['co'], axis=0))), 1.)
        tolerance = diagonal * 3e-5
        for output, record in base.items():
            check(key + '.baseline_finite_' + output,
                  record['public']['coordinates_finite'] and all(a['finite'] for a in record['public']['attributes'].values()))
        for output in ('Geometry', 'Stems', 'Foliage', 'Skeleton Curves', 'Trunk', 'Crown Hosts'):
            check(key + '.baseline_nonempty_' + output, base[output]['public']['vertices'] > 0)
        check(key + '.semantic_layers_partition_wood_vertex_count',
              sum(base[name]['public']['vertices'] for name in ('Trunk', 'Boughs', 'Twigs')) == base['Stems']['public']['vertices'])
        for role, name in enumerate(('Trunk', 'Boughs', 'Twigs')):
            values = attr(base[name], 'pg_role')
            check(key + '.semantic_role_' + name,
                  base[name]['public']['vertices'] == 0 or values is not None and bool(np.all(values == role)))
        for output in old[key]:
            comparison = point_set_distance(base[output], old[key][output])
            check(key + '.mature_baseline_matches_v2_' + output,
                  comparison.get('comparable') and comparison['maximum'] <= tolerance
                  and comparison['count_a'] == comparison['count_b']
                  and comparison['triangles_a'] == comparison['triangles_b'], comparison)
        corner_match = uv_corner_comparison(base['Foliage'], old[key]['Foliage'])
        check(key + '.mature_uv0_position_corner_association_matches_v2', corner_match.get('comparable')
              and corner_match.get('maximum_position_error', float('inf')) <= tolerance, corner_match)
        image_identity = lambda r: {(tuple(i['size']), i['B_pixels_sha256'])
                                    for i in r['public'].get('material_images', [])}
        check(key + '.packed_reference_B_opacity_pixels_preserved', bool(image_identity(base['Foliage']))
              and image_identity(base['Foliage']) == image_identity(old[key]['Foliage']),
              base['Foliage']['public'].get('material_images'))
        check(key + '.shader_explicitly_reads_uv_0',
              'uv_0' in base['Foliage']['public'].get('explicit_material_uv_maps', []))
        nursery = attr(base['Foliage'], 'pg_nursery')
        check(key + '.mature_no_nursery_geometry', nursery is not None and not np.any(nursery))
        check(key + '.baseline_repeat', same(base['Geometry'], probe.take('baseline-repeat', 'Geometry', baseline)))
        unborn = probe.take('growth-zero', 'Geometry', dict(baseline, **{'Growth': 0.}))
        check(key + '.growth_zero_unborn_empty', unborn['public']['vertices'] == 0
              and unborn['public']['coordinates_finite'])
        zeros = dict(baseline, **{'Trunk Seed': 11, 'Branch Seed': 13, 'Foliage Seed': 17})
        check(key + '.zero_variation_all_seed_invariant', same(base['Geometry'], probe.take('zero-variation-seeds', 'Geometry', zeros)))
        for layer, seed in [('Trunk', 19), ('Branch', 23), ('Foliage', 29)]:
            changes = dict(baseline, **{layer + ' Variation': .5, layer + ' Seed': seed})
            target = 'Foliage' if layer == 'Foliage' else ('Trunk' if layer == 'Trunk' else 'Skeleton Curves')
            changed = probe.take(layer.lower() + '-variation', target, changes)
            check(key + '.' + layer + '_variation_live', not same(base[target], changed))
            repeat = probe.take(layer.lower() + '-repeat', target, changes)
            check(key + '.' + layer + '_deterministic', same(changed, repeat))
            other = probe.take(layer.lower() + '-other-seed', target, dict(changes, **{layer + ' Seed': seed + 2}))
            check(key + '.' + layer + '_seed_live', not same(changed, other))
            relative = affine_residual(base[target], changed)
            check(key + '.' + layer + '_more_than_global_affine', relative.get('comparable')
                  and relative.get('rms_over_reference_diagonal', 0.) > 1e-5, relative)
            if layer == 'Branch':
                unaffected = probe.take('branch-seed-trunk', 'Trunk', changes)
                check(key + '.branch_seed_preserves_semantic_trunk', same(base['Trunk'], unaffected))
                downstream = probe.take('branch-seed-foliage', 'Foliage', changes)
                check(key + '.branch_seed_moves_downstream_foliage', not same(base['Foliage'], downstream))
                check(key + '.branch_seed_preserves_downstream_component_choices',
                      ids(base['Foliage'], 'pcr_component') == ids(downstream, 'pcr_component'))
            if layer == 'Foliage':
                unaffected = probe.take('foliage-seed-wood', 'Stems', changes)
                check(key + '.foliage_seed_preserves_all_wood', same(base['Stems'], unaffected))
                crowns = probe.take('foliage-seed-crowns', 'Crown Hosts', changes)
                check(key + '.foliage_randomizes_crown_distribution', not same(base['Crown Hosts'], crowns))
            if layer == 'Trunk':
                downstream = probe.take('trunk-seed-foliage', 'Foliage', changes)
                check(key + '.trunk_seed_moves_downstream_foliage', not same(base['Foliage'], downstream))
                check(key + '.trunk_seed_preserves_downstream_component_choices',
                      ids(base['Foliage'], 'pcr_component') == ids(downstream, 'pcr_component'))
        combined = dict(baseline, **{'Trunk Variation': .35, 'Branch Variation': .5, 'Foliage Variation': .45,
                                     'Trunk Seed': 19, 'Branch Seed': 23, 'Foliage Seed': 29})
        varied_leaf = probe.take('all-layers', 'Foliage', combined)
        stages = {}
        for growth in (.2, .45, .7, 1.):
            state = dict(combined, **{'Growth': growth})
            rows = {output: probe.take('growth-' + str(growth), output, state)
                    for output in ('Skeleton Curves', 'Stems', 'Foliage', 'Hosts', 'Crown Hosts')}
            stages[growth] = rows
            for output, record in rows.items():
                check(key + '.growth_' + str(growth) + '_finite_' + output, record['public']['coordinates_finite'])
            visibility = attr(rows['Foliage'], 'pg_leaf_visible')
            check(key + '.growth_' + str(growth) + '_leaf_envelope_bounded', visibility is not None
                  and bool(np.all((visibility >= -1e-6) & (visibility <= 1. + 1e-6))))
            parent = topology_parent_evidence(rows['Skeleton Curves'], recipe)
            check(key + '.growth_' + str(growth) + '_parents_visible', parent.get('comparable') and not parent['missing_parents'], parent)
            check(key + '.growth_' + str(growth) + '_front_gates', parent.get('front_attributes_available')
                  and not parent['samples_ahead_of_growth_front']
                  and not parent['child_anchors_ahead_of_parent_front'], parent)
            host_front, host_sample = attr(rows['Hosts'], 'pg_growth'), attr(rows['Hosts'], 'pg_sample_u')
            host_axes = ids(rows['Hosts'], 'pg_axis', 'pcr_axis')
            wood_axes = ids(rows['Skeleton Curves'], 'pg_axis', 'pcr_axis')
            check(key + '.growth_' + str(growth) + '_host_branch_exists', host_axes is not None
                  and wood_axes is not None and host_axes <= wood_axes,
                  {'host_axes': sorted(host_axes or []), 'wood_axes': sorted(wood_axes or [])})
            check(key + '.growth_' + str(growth) + '_hosts_at_actual_front',
                  host_front is not None and host_sample is not None
                  and bool(np.all(host_sample <= host_front + 2e-5)))
            repeat = probe.take('growth-repeat-' + str(growth), 'Skeleton Curves', state)
            check(key + '.growth_' + str(growth) + '_repeat', same(rows['Skeleton Curves'], repeat))
        for left, right in zip((.2, .45, .7), (.45, .7, 1.)):
            lo, hi = stages[left], stages[right]
            axis_lo = ids(lo['Skeleton Curves'], 'pg_axis', 'pcr_axis', 'pgr_axis')
            axis_hi = ids(hi['Skeleton Curves'], 'pg_axis', 'pcr_axis', 'pgr_axis')
            check(key + '.growth_axis_identity_monotonic_' + str(left), axis_lo is not None and axis_hi is not None and axis_lo <= axis_hi,
                  {'earlier': sorted(axis_lo or []), 'later': sorted(axis_hi or [])})
            host_lo = ids(lo['Hosts'], 'pcr_component', 'pgr_component', 'pcr_host_id')
            host_hi = ids(hi['Hosts'], 'pcr_component', 'pgr_component', 'pcr_host_id')
            check(key + '.growth_host_identity_monotonic_' + str(left), host_lo is not None and host_hi is not None and host_lo <= host_hi,
                  {'earlier': len(host_lo or []), 'later': len(host_hi or [])})
            check(key + '.growth_changes_structure_' + str(left), not same(lo['Stems'], hi['Stems']))
        early_axes = ids(stages[.2]['Skeleton Curves'], 'pg_axis', 'pcr_axis', 'pgr_axis')
        final_axes = ids(stages[1.]['Skeleton Curves'], 'pg_axis', 'pcr_axis', 'pgr_axis')
        early_hosts = ids(stages[.2]['Hosts'], 'pcr_component', 'pgr_component', 'pcr_host_id')
        final_hosts = ids(stages[1.]['Hosts'], 'pcr_component', 'pgr_component', 'pcr_host_id')
        check(key + '.growth_enables_branch_capacity', early_axes is not None and final_axes is not None and early_axes < final_axes,
              {'early_axes': len(early_axes or []), 'mature_axes': len(final_axes or [])})
        check(key + '.growth_enables_foliage_capacity', early_hosts is not None and final_hosts is not None and early_hosts < final_hosts,
              {'early_hosts': len(early_hosts or []), 'mature_hosts': len(final_hosts or [])})
        young_leaf = stages[.2]['Foliage']
        young_nursery = attr(young_leaf, 'pg_nursery')
        check(key + '.young_has_green_foliage', young_leaf['public']['vertices'] > 0)
        check(key + '.young_has_nursery_marker', young_nursery is not None and bool(np.any(young_nursery)))
        near_a = probe.take('growth-continuity-0.449', 'Foliage', dict(combined, **{'Growth': .449}))
        near_b = probe.take('growth-continuity-0.451', 'Foliage', dict(combined, **{'Growth': .451}))
        continuity = common_point_motion(near_a, near_b, ('pcr_component', 'pcr_vertex'))
        check(key + '.growth_finite_local_continuity_probe', continuity.get('comparable')
              and continuity.get('maximum', float('inf')) <= diagonal * .05, continuity)
        for output in ('Trunk', 'Boughs', 'Twigs'):
            hidden = probe.take('hide-' + output, 'Geometry', dict(baseline, **{'Show ' + output: False, 'Show Foliage': False}))
            check(key + '.independent_visibility_' + output,
                  base[output]['public']['vertices'] == 0 or hidden['public']['vertices'] < base['Stems']['public']['vertices'])
        no_foliage = probe.take('hide-foliage', 'Geometry', dict(baseline, **{'Show Foliage': False}))
        hidden_match = point_set_distance(no_foliage, base['Stems'])
        check(key + '.hide_foliage_returns_wood', hidden_match.get('comparable')
              and hidden_match['maximum'] <= tolerance and hidden_match['count_a'] == hidden_match['count_b']
              and hidden_match['triangles_a'] == hidden_match['triangles_b'], hidden_match)
        half_branch = dict(combined, **{'Branch Density': .5})
        half = probe.take('branch-half-density', 'Skeleton Curves', half_branch)
        present = ids(half, 'pg_axis', 'pcr_axis', 'pgr_axis')
        full = ids(stages[1.]['Skeleton Curves'], 'pg_axis', 'pcr_axis', 'pgr_axis')
        check(key + '.branch_density_subset', present is not None and full is not None and present < full)
        evidence = topology_parent_evidence(half, recipe)
        check(key + '.branch_density_no_orphans', evidence.get('comparable') and not evidence['missing_parents'], evidence)
        empty = probe.take('foliage-density-zero', 'Foliage', dict(combined, **{'Foliage Density': 0.}))
        check(key + '.foliage_density_zero_empty', empty['public']['vertices'] == 0)
        half_leaf = probe.take('foliage-half-density', 'Foliage', dict(combined, **{'Foliage Density': .5}))
        if key in measured_foliage:
            pairs = seam_pairs(measured_foliage[key])
            nursery_components = set(recipe.get('growth', {}).get('nursery', {}).get('source_components', []))
            nursery_pairs = []
            for left, right in pairs:
                if left[0] in nursery_components and right[0] in nursery_components:
                    for slot in range(4):
                        offset = 100000 + slot * 10000
                        nursery_pairs.append(((offset + left[0], left[1]), (offset + right[0], right[1])))
            pairs += nursery_pairs
            for label, record in [('mature', base['Foliage']), ('varied', varied_leaf), ('half-density', half_leaf)] + [
                    ('growth-' + str(g), stages[g]['Foliage']) for g in stages]:
                evidence = seam_error(record, pairs)
                check(key + '.uv_seam_coherence_' + label,
                      evidence.get('comparable') and evidence['partially_deleted_pairs'] == 0
                      and evidence['maximum_gap'] <= tolerance, evidence)
        else:
            check(key + '.foliage_measurement_available', False)
        color = uniform_color(varied_leaf)
        check(key + '.seed_keeps_uniform_leaf_base_color', color['available'] and color['maximum_channel_spread'] <= 1e-6, color)
        for mode in ('Shaded', 'Flat Color', 'Silhouette', 'Normals', 'Carrier'):
            debug = probe.take('debug-' + mode, 'Foliage', dict(baseline, **{'Debug View': mode}))
            check(key + '.debug_preserves_geometry_' + mode, same(base['Foliage'], debug))
        for view in ('Trunk', 'Boughs', 'Twigs', 'Foliage'):
            isolated = probe.take('structure-view-' + view, 'Geometry', dict(baseline, **{'Structure View': view}))
            check(key + '.structure_view_isolates_' + view, same(base[view], isolated))
        smooth = probe.take('smooth-normal', 'Foliage', dict(baseline, **{'Smooth Normal': True}))
        check(key + '.smooth_normal_preserves_geometry', same(base['Foliage'], smooth))
        snapshots[key] = {'defaults': probe.defaults, 'snapshots': probe.records}
        print('__PGR_VALIDATED__ ' + key, flush=True)
    check('candidate_unchanged', sha(candidate) == candidate_sha)
    check('source_unchanged', sha(source) == source_sha)
    check('personal_source_unchanged', sha(personal) == personal_sha)
    check('baseline_v2_unchanged', sha(ROOT / BASELINE_V2) == BASELINE_SHA)
    result = {'schema': 'pcg-plants.growth-validation.v1', 'candidate': str(candidate),
              'candidate_sha256': candidate_sha, 'reader_sha256': sha(__file__),
              'blender': bpy.app.version_string, 'saved_blend': False,
              'passed': all(c['passed'] for c in checks), 'checks': checks, 'snapshots': snapshots,
              'scope': 'Finite saved GN seed, semantic visibility, identity and growth-capacity probes; source ancestry is provisional; no real-year calibration.',
              'art_approval': 'not established by numeric validation'}
    report.parent.mkdir(parents=True, exist_ok=True)
    with report.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print('__PGR_QA__ %d/%d' % (sum(c['passed'] for c in checks), len(checks)), flush=True)
    if not result['passed']:
        raise RuntimeError('Growth validation failed; inspect ' + str(report))


if __name__ == '__main__':
    main()
