"""Independent incremental QA for the three-layer formal plant delivery.

Reads protected source and candidate in fresh background state; all temporary
changes live only in RAM. No production builder imports and no blend saves.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parent))
sys.dont_write_bytecode = True
from qa_helpers import (Probe, activate, actual_mesh, attr, compare, curve_input,
                        execute_text, maximum_delta, object_state, parameters,
                        plain, pose, raw_curve, set_parameters, sha, sockets,
                        transform, update)

BASE = ROOT / 'Data/261018-PCG-Plants'
KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')
CURVE_DENSITY = 'Curve Segments per Unit'
WOOD_OUTPUTS = (('curve', 'Curves'), ('curve', 'Reference Curves'),
                ('surface', 'Geometry'), ('surface', 'Base Curves'),
                ('surface', 'Surface Curves'), ('surface', 'Debug Lines'))


def manifest():
    for name in ('PCGP_Manifest.json', 'PCGU_Manifest.json'):
        if name in bpy.data.texts:
            return json.loads(bpy.data.texts[name].as_string())
    raise ValueError('No supported saved plant manifest')


def objects(row):
    return {role: bpy.data.objects[row[role + '_object']] for role in ('curve', 'surface', 'foliage')
            if row.get(role + '_object')}


def scene_for(row):
    bpy.context.window.scene = bpy.data.scenes[row['scene']]
    bpy.context.view_layer.update()


def wood_interfaces(saved):
    result = {}
    for key in KEYS:
        row = saved['recipes'][key]
        for role in ('curve', 'surface'):
            modifier = bpy.data.objects[row[role + '_object']].modifiers[row[role + '_modifier']]
            rows = []
            for socket in modifier.node_group.interface.items_tree:
                if socket.item_type != 'SOCKET':
                    continue
                item = {'name': socket.name, 'direction': socket.in_out, 'type': socket.socket_type}
                for field in ('default_value', 'min_value', 'max_value', 'hide_in_modifier', 'force_non_field'):
                    if not hasattr(socket, field):
                        continue
                    value = getattr(socket, field)
                    if isinstance(value, bpy.types.ID):
                        # Actual object/material identities are checked on the
                        # modifier and observed result, not by renamed ID name.
                        value = value.bl_rna.identifier
                    elif value is not None and not isinstance(value, (str, int, float, bool)):
                        value = tuple(value)
                    item[field] = value
                rows.append(item)
            result[key + '.' + role] = rows
    return result


@contextmanager
def case_state(row, name):
    source, host = bpy.data.objects[row['curve_object']], bpy.data.objects[row['surface_object']]
    cm, sm = source.modifiers[row['curve_modifier']], host.modifiers[row['surface_modifier']]
    cv, sv = parameters(cm), parameters(sm)
    parent = None
    with pose(source), pose(host):
        try:
            if name == 'random':
                set_parameters(cm, {'Trunk Seed': 19, 'Trunk Strength': .65,
                                    'Branch Seed': 53, 'Branch Strength': .35})
                set_parameters(sm, {'Surface Seed': 19, 'Surface Strength': .5})
            elif name == 'curve-density-zero':
                set_parameters(cm, {CURVE_DENSITY: 0})
            elif name == 'affine':
                parent = bpy.data.objects.new('QA_Formal_WorldParent', None)
                bpy.context.scene.collection.objects.link(parent)
                parent.location, parent.rotation_euler, parent.scale = (1.1, -.7, .3), (.2, -.3, .4), (1.7, .6, 1.4)
                source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
                source.location, source.rotation_euler, source.scale = (.4, -.2, .3), (.15, .23, -.18), (-1.2, .8, 1.1)
                host.location, host.rotation_euler, host.scale = (-1., .5, .2), (.1, .2, -.3), (.8, -1.3, 1.2)
                update(parent, source, host)
            yield
        finally:
            set_parameters(cm, cv)
            set_parameters(sm, sv)
    if parent is not None:
        bpy.data.objects.remove(parent, do_unlink=True)


def collect_wood(label, checks=None):
    data, probes, rows = {}, [], manifest()['recipes']
    for key in KEYS:
        row = rows[key]
        scene_for(row)
        source, host = bpy.data.objects[row['curve_object']], bpy.data.objects[row['surface_object']]
        readers = {'curve': Probe(source, row['curve_modifier']), 'surface': Probe(host, row['surface_modifier'])}
        cases = ('default', 'random', 'curve-density-zero', 'affine') if key == 'Mondstadt' else ('default', 'random')
        for case in cases:
            with case_state(row, case):
                for role, output in WOOD_OUTPUTS:
                    identity = '.'.join((key, case, role, output))
                    record = readers[role].take(label + '.' + identity, output)
                    data[identity] = record
                    if checks:
                        checks(label + '.' + identity + '.nonempty_finite', record['finite'] and len(record['co']) > 0)
            print('WOOD', label, key, case, flush=True)
        probes.extend(record for reader in readers.values() for record in reader.records)
    return data, probes


def structure_checks(saved, check):
    recipes = saved['recipes']
    check('manifest.four_named_recipes', set(KEYS).issubset(recipes))
    check('scenes.no_historical_test_labs', not any(any(token in scene.name for token in ('SeedLab', 'Compare', 'MacroLab', 'TrunkLab')) for scene in bpy.data.scenes))
    for key in KEYS:
        row = recipes[key]
        scene_for(row)
        trio = objects(row)
        check(key + '.three_main_objects', set(trio) == {'curve', 'surface', 'foliage'}
              and trio['curve'].type == 'CURVE' and trio['surface'].type == trio['foliage'].type == 'MESH')
        collection = bpy.data.collections.get(row['collection'])
        check(key + '.single_tree_collection_contains_trio', collection is not None and all(obj.name in collection.all_objects for obj in trio.values()))
        check(key + '.same_curve_source_for_both_hosts', curve_input(trio['surface'])[1] == curve_input(trio['foliage'])[1] == trio['curve'])
        cv = parameters(trio['curve'].modifiers[row['curve_modifier']])
        check(key + '.five_curve_inputs_preserved', set(cv) == {'Trunk Seed', 'Trunk Strength', 'Branch Seed', 'Branch Strength', CURVE_DENSITY})
        sm = trio['surface'].modifiers[row['surface_modifier']]
        ports, values = sockets(sm.node_group), parameters(sm)
        check(key + '.user_surface_int_interface_preserved', ports['Curve Segments'].socket_type == 'NodeSocketInt' and ports['Curve Segments'].default_value == 0)
        check(key + '.saved_surface_segments4_radial8', values['Curve Segments'] == 4 and values['Radial Segments'] == 8)
        fm = trio['foliage'].modifiers[row['foliage_modifier']]
        check(key + '.foliage_seed_strength_curve_and_debug_inputs', {'Curve', 'Foliage Seed', 'Foliage Strength', 'Debug View'}.issubset(sockets(fm.node_group)))
        for role in ('curve', 'surface', 'foliage'):
            modifier = trio[role].modifiers[row[role + '_modifier']]
            stage_nodes = [node for node in modifier.node_group.nodes if node.type == 'GROUP']
            check(key + '.' + role + '.actual_group_stages', len(stage_nodes) >= (2 if role == 'curve' else 3),
                  {'stage_nodes': [node.node_tree.name for node in stage_nodes if node.node_tree]})
    for image in bpy.data.images:
        if image.type == 'IMAGE' and image.source == 'FILE' and image.users:
            check('image.' + image.name + '.packed', bool(image.packed_file))
    smooth = [group for group in bpy.data.node_groups if 'Smooth_Normal_User' in group.name]
    check('personal_smooth_normal_preserved', bool(smooth))
    reachable = set()

    def walk(tree):
        if tree.as_pointer() in reachable:
            return
        reachable.add(tree.as_pointer())
        for node in tree.nodes:
            if node.type == 'GROUP' and node.node_tree:
                walk(node.node_tree)

    for key in KEYS:
        row = recipes[key]
        walk(bpy.data.objects[row['foliage_object']].modifiers[row['foliage_modifier']].node_group)
    check('personal_smooth_normal_reachable_from_foliage', any(group.as_pointer() in reachable for group in smooth))


def first_output(tree, names):
    available = sockets(tree, 'OUTPUT')
    return next((name for name in names if name in available), None)


def identity_evidence(before, after):
    names = ('pcgp_anchor_id', 'pcgp_cluster_id', 'pcgp_random', 'pcgp_random_offset', 'pcgp_random_scale',
             'pgp_anchor_id', 'pgp_cluster_id', 'pgp_random', 'pcr_host_id', 'pg_cluster')
    observed = [name for name in names if name in before['attrs'] and name in after['attrs']]
    identities = [name for name in observed if name.endswith('_id') or name in ('pcr_host_id', 'pg_cluster')]
    exact = bool(identities) and all(np.array_equal(before['attrs'][name], after['attrs'][name]) for name in observed)
    return {'passed': exact, 'observed_attributes': observed, 'identity_attributes': identities,
            'before_vertices': len(before['co']), 'after_vertices': len(after['co'])}


def _socket_reaches(start, target):
    """Follow saved links only; an unconnected decorative normal node fails."""
    pending, visited = [start], set()
    while pending:
        socket = pending.pop()
        pointer = socket.as_pointer()
        if pointer in visited:
            continue
        visited.add(pointer)
        for link in socket.links:
            if link.to_socket == target:
                return True
            pending.extend(link.to_node.outputs)
    return False


def leaf_material_normal_path(material):
    """Check the consumed Attribute -> normal transform -> shared shader path."""
    if material is None or not material.use_nodes or material.node_tree is None:
        return {'passed': False, 'material': material.name if material else None}
    tree = material.node_tree
    outputs = [n for n in tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output]
    attrs = [n for n in tree.nodes if n.bl_idname == 'ShaderNodeAttribute'
             and n.attribute_name == 'pcgp_leaf_normal']
    transforms = [n for n in tree.nodes if n.bl_idname == 'ShaderNodeVectorTransform'
                  and n.vector_type == 'NORMAL' and n.convert_from == 'OBJECT'
                  and n.convert_to == 'WORLD']
    paths = []
    for attr_node in attrs:
        for normal_transform in transforms:
            if not _socket_reaches(attr_node.outputs['Vector'], normal_transform.inputs['Vector']):
                continue
            for group in [n for n in tree.nodes if n.type == 'GROUP' and n.node_tree
                          and n.node_tree.name.startswith('PCGP_LeafShader') and 'Normal' in n.inputs]:
                if not _socket_reaches(normal_transform.outputs['Vector'], group.inputs['Normal']):
                    continue
                inner_inputs = [n for n in group.node_tree.nodes if n.type == 'GROUP_INPUT']
                inner_outputs = [n for n in group.node_tree.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output]
                inner_consumed = any('Normal' in inp.outputs and 'Shader' in out.inputs
                                     and _socket_reaches(inp.outputs['Normal'], out.inputs['Shader'])
                                     for inp in inner_inputs for out in inner_outputs)
                emitted = any(any(_socket_reaches(port, out.inputs['Surface']) for port in group.outputs)
                              for out in outputs)
                if inner_consumed and emitted:
                    paths.append((attr_node.name, normal_transform.name, group.name))
    return {'passed': bool(paths), 'material': material.name, 'consumed_paths': paths}


def _unit_rows(value):
    value = np.asarray(value, dtype=float)
    length = np.linalg.norm(value, axis=1)
    if not np.isfinite(value).all() or np.any(length <= 1e-12):
        raise ValueError('Finite nonzero observed normal vectors required')
    return value / length[:, None]


def _world_leaf_normals(record, host_matrix):
    # Row-vector equivalent of inverse-transpose(M_host) * N_host.
    return _unit_rows(attr(record, 'pcgp_leaf_normal') @ np.linalg.inv(np.asarray(host_matrix, dtype=float)[:3, :3]))


def leaf_normal_and_affine_checks(key, source, leaf, cm, fm, reader, check):
    values = parameters(fm)
    source_values, original_group = parameters(cm), cm.node_group
    clone, parent = None, None
    try:
        set_parameters(fm, {'Debug View': 0, 'Smooth Normal': False, 'Normal Scale': 1.})
        off = reader.take(key + '.foliage-native-normal')
        set_parameters(fm, {'Smooth Normal': True})
        on = reader.take(key + '.foliage-personal-smooth-normal')
        present = all(record['domains'].get('pcgp_leaf_normal') == 'POINT'
                      and len(record['attrs'].get('pcgp_leaf_normal', [])) == len(record['co'])
                      and len(record['co']) > 0 for record in (off, on))
        check(key + '.foliage.normal_attribute_on_actual_output', present)
        if not present:
            return
        normal_delta = maximum_delta(off, on, ('pcgp_leaf_normal',))
        normal_lengths = [np.linalg.norm(attr(record, 'pcgp_leaf_normal'), axis=1) for record in (off, on)]
        check(key + '.foliage.smooth_switch_changes_consumed_normal_without_moving_geometry',
              normal_delta > 1e-5 and maximum_delta(off, on) <= 5e-5,
              {'maximum_normal_change': normal_delta, 'maximum_world_position_error': maximum_delta(off, on)})
        check(key + '.foliage.output_normals_finite_unit',
              all(np.isfinite(length).all() and np.max(np.abs(length - 1.)) <= 5e-5 for length in normal_lengths))
        material_path = leaf_material_normal_path(values.get('Material'))
        check(key + '.foliage.normal_attribute_reaches_material_surface', material_path['passed'], material_path)

        # Freeze only the output sampling boundary in RAM. World-length density
        # intentionally changes point counts under scale; it must not obscure
        # the separate source/host matrix transport contract tested here.
        clone = original_group.copy()
        out = next(n for n in clone.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output)
        reference = out.inputs['Reference Curves']
        if len(reference.links) != 1:
            raise ValueError('One saved Reference Curves link required for affine isolation')
        upstream = reference.links[0].from_socket
        for link in list(out.inputs['Curves'].links):
            clone.links.remove(link)
        clone.links.new(upstream, out.inputs['Curves'])
        cm.node_group = clone
        set_parameters(cm, source_values)
        before, before_source, before_host = {}, source.matrix_world.copy(), leaf.matrix_world.copy()
        for enabled in (False, True):
            set_parameters(fm, {'Smooth Normal': enabled})
            before[enabled] = reader.take(key + '.foliage-affine-before-' + str(enabled))
        with pose(source), pose(leaf):
            parent = bpy.data.objects.new('QA_Leaf_AffineParent', None)
            bpy.context.scene.collection.objects.link(parent)
            parent.location, parent.rotation_euler, parent.scale = (1.1, -.7, .3), (.2, -.3, .4), (1.7, .6, 1.4)
            source.parent, source.matrix_parent_inverse = parent, Matrix.Identity(4)
            source.location, source.rotation_euler, source.scale = (.4, -.2, .3), (.15, .23, -.18), (-1.2, .8, 1.1)
            leaf.location, leaf.rotation_euler, leaf.scale = (2., -.7, 1.), (.3, -.2, .5), (-1.2, .6, 1.4)
            update(parent, source, leaf)
            affine = source.matrix_world @ before_source.inverted()
            full = np.asarray(affine, dtype=float)[:3, :3]
            gram = full.T @ full
            shear = float(np.max(np.abs(gram - np.diag(np.diag(gram)))))
            check(key + '.foliage.affine_probe_has_reflection_and_parent_shear',
                  np.linalg.det(full) < 0. and shear > 1e-3,
                  {'determinant': float(np.linalg.det(full)), 'off_diagonal_gram': shear})
            for enabled in (False, True):
                set_parameters(fm, {'Smooth Normal': enabled})
                after = reader.take(key + '.foliage-source-parent-affine-' + str(enabled))
                expected = transform(before[enabled]['co'], affine)
                position_error = (float(np.linalg.norm(after['co'] - expected, axis=1).max())
                                  if after['co'].shape == expected.shape else float('inf'))
                expected_normals = _unit_rows(_world_leaf_normals(before[enabled], before_host) @ np.linalg.inv(full))
                actual_normals = _world_leaf_normals(after, leaf.matrix_world)
                normal_error = (float(np.linalg.norm(actual_normals - expected_normals, axis=1).max())
                                if actual_normals.shape == expected_normals.shape else float('inf'))
                check(key + '.foliage.source_parent_affine_position_once.smooth-' + str(enabled),
                      position_error <= 5e-5, {'maximum_world_error': position_error})
                check(key + '.foliage.source_parent_affine_inverse_transpose_normal.smooth-' + str(enabled),
                      normal_error <= 5e-5, {'maximum_world_normal_error': normal_error})
    finally:
        cm.node_group = original_group
        set_parameters(cm, source_values)
        set_parameters(fm, values)
        if clone is not None:
            bpy.data.node_groups.remove(clone)
        if parent is not None:
            bpy.data.objects.remove(parent, do_unlink=True)
        update(source, leaf)


def foliage_checks(saved, check, probes):
    defaults = {}
    for key in KEYS:
        row = saved['recipes'][key]
        scene_for(row)
        source, host, leaf = (bpy.data.objects[row[name]] for name in ('curve_object', 'surface_object', 'foliage_object'))
        fm, sm, cm = leaf.modifiers[row['foliage_modifier']], host.modifiers[row['surface_modifier']], source.modifiers[row['curve_modifier']]
        original_f, original_s, original_c = parameters(fm), parameters(sm), parameters(cm)
        lp, sp, cp = Probe(leaf, fm.name), Probe(host, sm.name), Probe(source, cm.name)
        try:
            base = lp.take(key + '.foliage-default', 'Geometry')
            defaults[key] = base
            check(key + '.foliage.nonempty_finite_geometry', len(base['co']) > 0 and base['polygons'] > 0 and base['finite'])
            set_parameters(fm, {'Foliage Strength': 0., 'Foliage Seed': 7, 'Density': 1.})
            zero_a = lp.take(key + '.foliage-zero7', 'Geometry')
            set_parameters(fm, {'Foliage Seed': 53})
            zero_b = lp.take(key + '.foliage-zero53', 'Geometry')
            check(key + '.foliage.zero_strength_seed_invariant', maximum_delta(zero_a, zero_b) == 0.)
            density_anchor_output = first_output(fm.node_group, ('Anchors', 'Crown Anchors', 'Hosts'))
            dense_anchors = (lp.take(key + '.foliage-density1-all-bound-slots', density_anchor_output)
                             if density_anchor_output else None)
            set_parameters(fm, {'Density': .45, 'Foliage Seed': 7})
            sparse_a = lp.take(key + '.foliage-zero7-density045', 'Geometry')
            set_parameters(fm, {'Foliage Seed': 53})
            sparse_b = lp.take(key + '.foliage-zero53-density045', 'Geometry')
            check(key + '.foliage.zero_strength_seed_invariant_at_partial_density',
                  len(sparse_a['co']) > 0 and maximum_delta(sparse_a, sparse_b) == 0.,
                  {'before_vertices': len(sparse_a['co']), 'after_vertices': len(sparse_b['co'])})
            check(key + '.foliage.partial_density_reduces_actual_leaf_vertices',
                  0 < len(sparse_a['co']) < len(zero_a['co'])
                  and 0 < len(sparse_b['co']) < len(zero_b['co']),
                  {'density1_vertices': len(zero_a['co']), 'density045_vertices': len(sparse_a['co'])})
            if dense_anchors is None:
                check(key + '.foliage.partial_density_keeps_all_bound_slots', False,
                      {'reason': 'No independently observable Anchors output'})
            else:
                sparse_anchors = lp.take(key + '.foliage-density045-all-bound-slots', density_anchor_output)
                expected_slots = int(row['slots'])
                dense_ids = dense_anchors['attrs'].get('pcgp_anchor_id', np.empty(0))
                sparse_ids = sparse_anchors['attrs'].get('pcgp_anchor_id', np.empty(0))
                evidence = identity_evidence(dense_anchors, sparse_anchors)
                check(key + '.foliage.partial_density_keeps_all_bound_slots',
                      len(dense_anchors['co']) == len(sparse_anchors['co']) == expected_slots
                      and len(np.unique(dense_ids)) == len(np.unique(sparse_ids)) == expected_slots
                      and evidence['passed'] and maximum_delta(dense_anchors, sparse_anchors) == 0.,
                      {'expected_slots': expected_slots, 'density1_anchors': len(dense_anchors['co']),
                       'density045_anchors': len(sparse_anchors['co']), 'identity_evidence': evidence})
            set_parameters(fm, {'Density': original_f['Density']})
            set_parameters(fm, {'Foliage Strength': .7, 'Foliage Seed': 7})
            random_a = lp.take(key + '.foliage-active7', 'Geometry')
            wood_a = sp.take(key + '.wood-before-leaf-seed', 'Geometry')
            curve_a = cp.take(key + '.curve-before-leaf-seed', 'Curves')
            set_parameters(fm, {'Foliage Seed': 53})
            random_b = lp.take(key + '.foliage-active53', 'Geometry')
            wood_b = sp.take(key + '.wood-after-leaf-seed', 'Geometry')
            curve_b = cp.take(key + '.curve-after-leaf-seed', 'Curves')
            check(key + '.foliage.active_seed_changes_geometry', maximum_delta(random_a, random_b) > 1e-5)
            check(key + '.foliage.seed_keeps_wood_and_curve', maximum_delta(wood_a, wood_b) == 0. and maximum_delta(curve_a, curve_b) == 0.)
            set_parameters(sm, {'Surface Seed': 53, 'Surface Strength': 1., 'Curve Segments': 0, 'Radial Segments': 3})
            surface_changed = lp.take(key + '.foliage-after-all-surface-controls', 'Geometry')
            check(key + '.foliage.surface_controls_do_not_change_geometry', maximum_delta(random_b, surface_changed) == 0.)
            set_parameters(sm, original_s)
            anchor_output = first_output(fm.node_group, ('Anchors', 'Crown Anchors', 'Hosts'))
            observed_output = anchor_output or 'Geometry'
            set_parameters(cm, {CURVE_DENSITY: 1})
            coarse = lp.take(key + '.foliage-density1-identity', observed_output)
            set_parameters(cm, {CURVE_DENSITY: 8})
            fine = lp.take(key + '.foliage-density8-identity', observed_output)
            evidence = identity_evidence(coarse, fine)
            check(key + '.foliage.curve_density_does_not_redraw_identity', evidence['passed'], evidence)
            set_parameters(cm, original_c)
            if 'Debug View' in sockets(fm.node_group):
                anchors_before = lp.take(key + '.foliage-debug-reference', observed_output)
                for debug in (1, 2, 3, 4, 5):
                    set_parameters(fm, {'Debug View': debug})
                    diagnostic = lp.take(key + '.foliage-debug-' + str(debug), 'Geometry')
                    anchors_after = lp.take(key + '.foliage-debug-' + str(debug) + '-anchors', observed_output)
                    check(key + '.foliage.debug%s_nonempty_finite' % debug,
                          diagnostic['finite'] and len(diagnostic['co']) > 0)
                    check(key + '.foliage.debug%s_keeps_anchor_distribution' % debug,
                          maximum_delta(anchors_before, anchors_after) == 0.
                          and identity_evidence(anchors_before, anchors_after)['passed'])
                set_parameters(fm, {'Debug View': original_f['Debug View']})
            # Host transforms must cancel at the WORLD -> host boundary.
            before = lp.take(key + '.foliage-host-before', 'Geometry')
            with pose(leaf):
                leaf.location, leaf.rotation_euler, leaf.scale = (2., -.7, 1.), (.3, -.2, .5), (-1.2, .6, 1.4)
                update(leaf)
                after = lp.take(key + '.foliage-host-affine', 'Geometry')
                error = maximum_delta(before, after)
                check(key + '.foliage.host_transform_does_not_move_world_result', error <= 5e-5,
                      {'maximum_world_error': error})
            leaf_normal_and_affine_checks(key, source, leaf, cm, fm, lp, check)
        finally:
            set_parameters(fm, original_f)
            set_parameters(sm, original_s)
            set_parameters(cm, original_c)
            probes.extend(record for reader in (lp, sp, cp) for record in reader.records)
    return defaults


def tools_checks(saved, check, probes):
    row = saved['recipes']['Mondstadt']
    scene_for(row)
    source, host, leaf = (bpy.data.objects[row[name]] for name in ('curve_object', 'surface_object', 'foliage_object'))
    labels = saved.get('tools', {})
    apply_name = labels.get('apply', 'Apply_Editable_Curve.py')
    restore_name = labels.get('restore', 'Restore_Program_Curve.py')
    use_name = labels.get('use', 'Use_Active_Curve.py')
    export_name = labels.get('export', 'Export_Editable_Curve.py')
    rebind_name = labels.get('rebind', 'Rebind_Foliage.py')
    other_refs = {key: tuple(curve_input(bpy.data.objects[other[role + '_object']])[1]
                            for role in ('surface', 'foliage'))
                  for key, other in saved['recipes'].items() if key != 'Mondstadt'}
    cp, sp, lp = Probe(source, row['curve_modifier']), Probe(host, row['surface_modifier']), Probe(leaf, row['foliage_modifier'])
    before_c = cp.take('actual-apply-curve-before', 'Curves')
    before_s, before_l = sp.take('actual-apply-surface-before'), lp.take('actual-apply-leaf-before')
    old = object_state(source)
    activate(leaf)
    execution = execute_text(apply_name)
    update(source, host, leaf)
    co, radius = [], []
    for spline in source.data.splines:
        check('tool.apply.native_poly_spline', spline.type == 'POLY')
        co.extend(point.co[:3] for point in spline.points)
        radius.extend(point.radius for point in spline.points)
    co, radius = transform(co, source.matrix_world), np.asarray(radius)
    position_error = float(np.linalg.norm(co - before_c['co'], axis=1).max()) if co.shape == before_c['co'].shape else float('inf')
    multiplier_error = float(np.abs(radius - attr(before_c, 'qa_native_radius')).max()) if radius.shape == attr(before_c, 'qa_native_radius').shape else float('inf')
    check('tool.apply.from_foliage_freezes_current_points_radius', execution['error'] is None and position_error <= 2e-6 and multiplier_error <= 2e-6,
          {'error': execution['error'], 'position_error': position_error, 'multiplier_error': multiplier_error})
    check('tool.apply.same_object_and_two_host_references', source.as_pointer() == old['pointer'] and curve_input(host)[1] == curve_input(leaf)[1] == source)
    after_s, after_l = sp.take('actual-apply-surface-after'), lp.take('actual-apply-leaf-after')
    check('tool.apply.surface_unchanged', maximum_delta(before_s, after_s) <= 5e-5)
    check('tool.apply.foliage_unchanged', maximum_delta(before_l, after_l) <= 5e-5)
    backup = source.get('pgx_program_backup')
    check('tool.apply.live_program_backup_retained', isinstance(backup, bpy.types.Object) and bool(backup.modifiers))
    frozen = object_state(source)
    execution = execute_text(apply_name)
    check('tool.apply.repeat_is_noop', execution['error'] is None and object_state(source) == frozen and source.get('pgx_program_backup') == backup)
    source.data.splines[0].points[0].radius *= 1.3
    update(source)
    author = raw_curve(source)
    activate(host)
    restore = execute_text(restore_name)
    update(host, leaf)
    check('tool.restore.switches_both_hosts_to_live_backup', restore['error'] is None and curve_input(host)[1] == curve_input(leaf)[1] == backup,
          {'error': restore['error']})
    check('tool.restore.keeps_author_edits', raw_curve(source) == author)
    check('tool.restore.does_not_change_other_tree_sources', all(
        tuple(curve_input(bpy.data.objects[saved['recipes'][key][role + '_object']])[1]
              for role in ('surface', 'foliage')) == before for key, before in other_refs.items()))
    if export_name in bpy.data.texts:
        prior_s, prior_l = sp.take('actual-export-surface-before'), lp.take('actual-export-foliage-before')
        activate(leaf)
        exported = execute_text(export_name)
        update(host, leaf)
        exported_source = curve_input(host)[1]
        check('tool.export.independent_curve_and_two_host_source', exported['error'] is None
              and exported_source not in (source, backup) and exported_source.type == 'CURVE'
              and curve_input(leaf)[1] == exported_source, {'error': exported['error']})
        check('tool.export.keeps_surface_result', maximum_delta(prior_s, sp.take('actual-export-surface-after')) <= 5e-5)
        check('tool.export.keeps_foliage_result', maximum_delta(prior_l, lp.take('actual-export-foliage-after')) <= 5e-5)
        check('tool.export.keeps_previous_author_edits', raw_curve(source) == author)
        activate(leaf)
        restore_exported = execute_text(restore_name)
        update(host, leaf)
        check('tool.restore.after_apply_restore_export_returns_live_program', restore_exported['error'] is None
              and curve_input(host)[1] == curve_input(leaf)[1] == backup
              and any(modifier.type == 'NODES' for modifier in backup.modifiers),
              {'error': restore_exported['error']})
    else:
        check('tool.export.real_entrypoint_present', False)
    activate(source)
    if use_name in bpy.data.texts:
        use = execute_text(use_name)
        update(host, leaf)
        check('tool.use_author_curve.switches_both_hosts', use['error'] is None and curve_input(host)[1] == curve_input(leaf)[1] == source,
              {'error': use['error']})
        refs = (curve_input(host)[1], curve_input(leaf)[1])
        settings = (parameters(curve_input(host)[0]), parameters(curve_input(leaf)[0]))
        activate(None)
        invalid = execute_text(use_name)
        check('tool.use_invalid_selection_has_no_partial_mutation', invalid['error'] is not None
              and (curve_input(host)[1], curve_input(leaf)[1]) == refs
              and (parameters(curve_input(host)[0]), parameters(curve_input(leaf)[0])) == settings,
              {'rejected': invalid['error'] is not None})
        runtime = use['namespace'].get('_binding', {})
        if runtime and 'set_tree_source' in runtime and '_CURVE_IO' in runtime:
            tree = bpy.data.collections[row['collection']]
            sm, fm = curve_input(host)[0], curve_input(leaf)[0]
            prior = (parameters(sm), parameters(fm), tree.get('pcgp_curve'), host.get('pgx_program_source'))
            target = source.copy()
            target.data = source.data.copy()
            target.name = 'QA_Binding_Rollback_Target'
            tree.objects.link(target)
            metadata = json.loads(source.get('pgx_curve_manifest', '{}'))
            metadata['noise_transform'] = [2., 0., 0., 1.5, 0., 3., 0., -.7, 0., 0., 4., .2, 0., 0., 0., 1.]
            target['pgx_curve_manifest'] = json.dumps(metadata)
            io = runtime['_CURVE_IO']
            original_setter = io._set_input
            injection = {'raised': False}

            def fail_after_surface(modifier, socket, value):
                if modifier == fm and socket.name == 'Bound Anchors' and not injection['raised']:
                    injection['raised'] = True
                    raise RuntimeError('Independent QA injected failure after partial target updates')
                return original_setter(modifier, socket, value)

            error = None
            try:
                io._set_input = fail_after_surface
                try:
                    runtime['set_tree_source'](tree, target)
                except Exception:
                    error = traceback.format_exc()
                current = (parameters(sm), parameters(fm), tree.get('pcgp_curve'), host.get('pgx_program_source'))
                check('tool.binding.failure_rolls_back_both_hosts_noise_frame_and_source',
                      injection['raised'] and error is not None and current == prior,
                      {'injection_reached': injection['raised'], 'error': error})
            finally:
                io._set_input = original_setter
                data = target.data
                bpy.data.objects.remove(target, do_unlink=True)
                if data.users == 0:
                    bpy.data.curves.remove(data)
        else:
            check('tool.binding.public_embedded_transaction_available', False)
        activate(source)
        if rebind_name in bpy.data.texts:
            rebound = execute_text(rebind_name)
            fm = curve_input(leaf)[0]
            check('tool.rebind.explicit_generic_distribution', rebound['error'] is None
                  and parameters(fm)['Binding Mode'] == 2 and parameters(fm)['Bound Anchors'] is None,
                  {'error': rebound['error']})
            reused = execute_text(use_name)
            check('tool.rebind.generic_choice_persists_when_author_curve_reused', reused['error'] is None
                  and parameters(fm)['Binding Mode'] == 2 and parameters(fm)['Bound Anchors'] is None)
        else:
            check('tool.rebind.real_entrypoint_present', False)
    else:
        check('tool.use_author_curve.real_entrypoint_present', False, {'expected_text': use_name})
    probes.extend(record for reader in (cp, sp, lp) for record in reader.records)


def handdrawn_checks(saved, check):
    row = saved.get('handdrawn')
    check('handdrawn.example_record_present', isinstance(row, dict))
    if not isinstance(row, dict):
        return
    scene_for(row)
    trio = objects(row)
    check('handdrawn.one_source_for_both_hosts', curve_input(trio['surface'])[1] == curve_input(trio['foliage'])[1] == trio['curve'])
    source, original = trio['curve'], trio['curve'].data
    data = bpy.data.curves.new('QA_Formal_ManualMixedSplines', 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 24
    try:
        source.data = data
        poly = data.splines.new('POLY')
        poly.points.add(2)
        for point, co, radius in zip(poly.points, ((0., 0., 0.), (.3, 0., 1.), (.1, 0., 2.)), (1., .8, .5)):
            point.co, point.radius = (*co, 1.), radius
        bezier = data.splines.new('BEZIER')
        bezier.bezier_points.add(1)
        for point, co, radius in zip(bezier.bezier_points, ((.1, 0., 1.3), (1., .3, 2.1)), (.7, .3)):
            point.co, point.radius = co, radius
            point.handle_left_type = point.handle_right_type = 'AUTO'
        update(source, trio['surface'], trio['foliage'])
        surface_a, leaf_a = actual_mesh(trio['surface']), actual_mesh(trio['foliage'])
        check('handdrawn.mixed_poly_bezier_nonempty', surface_a['finite'] and leaf_a['finite']
              and surface_a['polygons'] > 0 and leaf_a['polygons'] > 0)
        bezier.bezier_points[-1].co = (1.4, .5, 2.3)
        update(source, trio['surface'], trio['foliage'])
        surface_b, leaf_b = actual_mesh(trio['surface']), actual_mesh(trio['foliage'])
        check('handdrawn.control_point_edit_moves_surface_and_leaves', maximum_delta(surface_a, surface_b) > 1e-5
              and maximum_delta(leaf_a, leaf_b) > 1e-5)
        for point in poly.points:
            point.radius *= 1.5
        update(source, trio['surface'], trio['foliage'])
        surface_c = actual_mesh(trio['surface'])
        check('handdrawn.native_radius_changes_wood', maximum_delta(surface_b, surface_c) > 1e-5)
        added = data.splines.new('POLY')
        added.points.add(1)
        added.points[0].co, added.points[1].co = (-.1, 0., 1., 1.), (-1., -.2, 2., 1.)
        added.points[0].radius, added.points[1].radius = .6, .3
        update(source, trio['surface'], trio['foliage'])
        surface_d, leaf_d = actual_mesh(trio['surface']), actual_mesh(trio['foliage'])
        check('handdrawn.arbitrary_extra_spline_surface_and_leaf_update', surface_d['finite'] and leaf_d['finite']
              and len(surface_d['co']) > len(surface_c['co']) and maximum_delta(leaf_b, leaf_d) > 1e-5)
    finally:
        source.data = original
        update(source, trio['surface'], trio['foliage'])
        bpy.data.curves.remove(data)


def collection_instance_check(collection, trio, check, key):
    instance = bpy.data.objects.new('QA_Formal_CollectionInstance', None)
    instance.instance_type, instance.instance_collection = 'COLLECTION', collection
    instance.location, instance.rotation_euler, instance.scale = (5., -2., 1.), (.2, -.4, .3), (-1.2, .7, 1.3)
    bpy.context.scene.collection.objects.link(instance)
    update(instance)
    graph = bpy.context.evaluated_depsgraph_get()
    for role in ('surface', 'foliage'):
        source = trio[role]
        expected = transform(actual_mesh(source)['co'], instance.matrix_world)
        found = []
        for entry in graph.object_instances:
            if entry.is_instance and entry.object.original == source:
                evaluated = entry.object
                mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
                try:
                    if mesh is not None:
                        found.append(__import__('qa_helpers').record_mesh(mesh, entry.matrix_world)['co'])
                finally:
                    evaluated.to_mesh_clear()
        error = min((float(np.linalg.norm(actual - expected, axis=1).max())
                     if actual.shape == expected.shape else float('inf') for actual in found), default=float('inf'))
        scale = max(float(np.ptp(expected, axis=0).max()), 1.) if len(expected) else 1.
        check(key + '.instance.' + role + '.whole_tree_transform_once', error <= 1e-5 * scale,
              {'matching_instances': len(found), 'maximum_world_error': error})


def append_checks(candidate, saved, original_leaf, original_wood, check):
    # A real Append into an empty, unsaved factory file proves the dependency
    # closure. No original IDs or scene objects remain available as fallback.
    rows = json.loads(json.dumps(saved['recipes']))
    expected = {key: {'surface': original_wood[key + '.default.surface.Geometry'],
                      'foliage': original_leaf[key]} for key in KEYS}
    # Capture the restored native author example before the first factory reset.
    # Its shared prototype collection must survive a standalone Append as a
    # dependency, even though the example has no program-basis data collection.
    handdrawn = saved.get('handdrawn')
    if isinstance(handdrawn, dict):
        rows['Handdrawn'] = json.loads(json.dumps(handdrawn))
        scene_for(handdrawn)
        trio = objects(handdrawn)
        expected['Handdrawn'] = {role: actual_mesh(trio[role]) for role in ('surface', 'foliage')}
    else:
        check('Handdrawn.append.example_record_present', False)
    for key in (*KEYS, *(['Handdrawn'] if 'Handdrawn' in rows else [])):
        row = rows[key]
        bpy.ops.wm.read_factory_settings(use_empty=True)
        with bpy.data.libraries.load(str(candidate), link=False) as (available, selected):
            if row['collection'] not in available.collections:
                check(key + '.append.collection_available', False)
                continue
            selected.collections = [row['collection']]
        collection = selected.collections[0]
        bpy.context.scene.collection.children.link(collection)
        bpy.context.view_layer.update()
        trio = objects(row)
        check(key + '.append.same_local_curve_reference', curve_input(trio['surface'])[1] == curve_input(trio['foliage'])[1] == trio['curve'])
        surface, leaf = actual_mesh(trio['surface']), actual_mesh(trio['foliage'])
        check(key + '.append.surface_same_as_full_file', compare(expected[key]['surface'], surface, attributes=False)['passed'])
        check(key + '.append.foliage_same_as_full_file', compare(expected[key]['foliage'], leaf, attributes=False)['passed'])
        check(key + '.append.nonempty_finite', surface['finite'] and leaf['finite'] and surface['polygons'] > 0 and leaf['polygons'] > 0)
        collection_instance_check(collection, trio, check, key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', default=str(BASE / 'sources/formal-integration-20261025/accepted-curves.blend'))
    parser.add_argument('--candidate', default=None)
    parser.add_argument('--report', required=True)
    parser.add_argument('--wood-only', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    source = Path(args.source).resolve()
    candidate = Path(args.candidate or bpy.data.filepath).resolve()
    report = Path(args.report).resolve()
    if not bpy.app.background or not source.is_file() or not candidate.is_file():
        raise RuntimeError('Protected source and saved candidate in background required')
    if report.exists() or not report.is_relative_to(BASE / 'reports'):
        raise RuntimeError('Fresh report inside Plants reports required')
    identities = {str(path): sha(path) for path in (source, candidate)}
    checks, probes = [], []

    def check(name, passed, evidence=None):
        checks.append({'name': name, 'passed': bool(passed), 'evidence': evidence})
        if not passed:
            print('FAILED', name, json.dumps(evidence, default=plain), flush=True)

    try:
        bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False)
        source_interfaces = wood_interfaces(manifest())
        source_data, source_probes = collect_wood('source')
        probes.extend(source_probes)
        bpy.ops.wm.open_mainfile(filepath=str(candidate), use_scripts=False)
        saved = manifest()
        candidate_interfaces = wood_interfaces(saved)
        for identity, expected in source_interfaces.items():
            check('wood_interface.' + identity + '.preserves_user_state', candidate_interfaces[identity] == expected,
                  {'source': expected, 'candidate': candidate_interfaces[identity]})
        candidate_data, candidate_probes = collect_wood('candidate', check)
        probes.extend(candidate_probes)
        for identity, before in source_data.items():
            detail = compare(before, candidate_data[identity], radius=('.curve.' in identity))
            check('wood_equivalence.' + identity, detail['passed'], detail)
        if not args.wood_only:
            structure_checks(saved, check)
            leaf_defaults = foliage_checks(saved, check, probes)
            handdrawn_checks(saved, check)
            tools_checks(saved, check, probes)
            append_checks(candidate, saved, leaf_defaults, candidate_data, check)
    except Exception:
        check('formal_validation_completed', False, traceback.format_exc())
    for path, identity in identities.items():
        check('disk_unchanged.' + Path(path).name, sha(Path(path)) == identity)
    result = {'schema': 'pcgp-formal-independent-qa.v1', 'source': str(source), 'source_sha256': identities[str(source)],
              'candidate': str(candidate), 'candidate_sha256': identities[str(candidate)], 'reader_sha256': sha(HERE),
              'helper_sha256': sha(HERE.parent / 'qa_helpers.py'), 'checks': checks,
              'passed': sum(row['passed'] for row in checks), 'total': len(checks),
              'failed': [row for row in checks if not row['passed']], 'probes': probes,
              'scope': 'Current-state wood equivalence and three-layer behavior; no historical full replay, no blend save'}
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=plain), encoding='utf-8')
    print(json.dumps({'report': str(report), 'passed': result['passed'], 'total': result['total']}), flush=True)
    if result['failed']:
        raise RuntimeError('Independent formal plant checks failed')


if __name__ == '__main__':
    main()
