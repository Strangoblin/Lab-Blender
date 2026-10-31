"""Compare immutable original/user experiment snapshots without saving a blend.

Functional node signatures exclude node position, selection and presentation.
All GN modifier parameters use pcg.core.rna.parameters (Blender 5.2 typed RNA).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[3]))
from pcg.core.rna import parameters, interface_inventory
from pcg.core.signatures import custom_properties, plain_exact, rna_properties
from pcg_plants.migrate_trunk_lab_cameras import compatible_tree_signature, mesh_hash

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf-8')).hexdigest()


def ordinary(value):
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bpy.types.ID):
        return {'name': value.name, 'type': value.bl_rna.identifier}
    return [ordinary(v) for v in value]


def node_details(tree):
    ui = ('select', 'location', 'width', 'width_hidden', 'height', 'hide',
          'show_options', 'show_preview', 'show_texture', 'use_custom_color', 'color', 'label')
    nodes = {}
    for node in tree.nodes:
        record = {
            'type': node.bl_idname, 'properties': rna_properties(node, ui),
            'custom': custom_properties(node),
            'inputs': [{'identifier': s.identifier, 'name': s.name,
                        'default': ordinary(getattr(s, 'default_value', None))}
                       for s in node.inputs],
            'outputs': [{'identifier': s.identifier, 'name': s.name,
                         'default': ordinary(getattr(s, 'default_value', None))}
                        for s in node.outputs],
            'subgroup': node.node_tree.name if node.type == 'GROUP' and node.node_tree else None,
        }
        for field in ('image', 'object', 'texture'):
            if hasattr(node, field):
                record[field] = ordinary(getattr(node, field))
        for field in ('enum_definition', 'index_switch_items', 'state_items', 'repeat_items'):
            if hasattr(node, field):
                items = getattr(node, field)
                items = getattr(items, 'enum_items', items)
                record[field] = [{'name': getattr(item, 'name', None),
                                  'identifier': getattr(item, 'identifier', None),
                                  'socket_type': getattr(item, 'socket_type', None)} for item in items]
        nodes[node.name] = record
    return {
        'custom': custom_properties(tree),
        'interface': plain_exact(interface_inventory(tree)),
        'nodes': nodes,
        'links': sorted([l.from_node.name, l.from_socket.identifier,
                         l.to_node.name, l.to_socket.identifier] for l in tree.links),
    }


def curve_record(curve):
    splines = []
    for spline in curve.splines:
        points = []
        if spline.type == 'BEZIER':
            for p in spline.bezier_points:
                points.append({'co': list(p.co), 'radius': p.radius, 'tilt': p.tilt,
                               'handle_left': list(p.handle_left), 'handle_right': list(p.handle_right),
                               'handle_left_type': p.handle_left_type, 'handle_right_type': p.handle_right_type})
        else:
            points = [{'co': list(p.co), 'radius': p.radius, 'tilt': p.tilt,
                       'weight': p.weight} for p in spline.points]
        splines.append({'type': spline.type, 'cyclic': spline.use_cyclic_u,
                        'resolution_u': spline.resolution_u, 'points': points})
    return {'dimensions': curve.dimensions, 'resolution_u': curve.resolution_u,
            'bevel_depth': curve.bevel_depth, 'bevel_resolution': curve.bevel_resolution,
            'splines': splines}


def take(path, expected):
    path = path.resolve()
    before = sha(path)
    if before != expected:
        raise ValueError('Source identity mismatch: ' + str(path))
    bpy.ops.wm.open_mainfile(filepath=str(path))
    groups = {g.name: compatible_tree_signature(g) for g in bpy.data.node_groups}
    details = {g.name: node_details(g) for g in bpy.data.node_groups}
    raw_curves = {o.data.name: curve_record(o.data) for o in bpy.data.objects if o.type == 'CURVE'}
    snapshot = {
        'node_groups': groups,
        'gn_modifiers': {o.name: {m.name: {
            'group': m.node_group.name, 'show_viewport': m.show_viewport, 'show_render': m.show_render,
            'parameters': parameters(m)} for m in o.modifiers
            if m.type == 'NODES' and m.node_group} for o in bpy.data.objects
            if any(m.type == 'NODES' and m.node_group for m in o.modifiers)},
        'curves': {name: {'sha256': digest(data), 'splines': len(data['splines']),
                           'points': sum(len(s['points']) for s in data['splines'])}
                   for name, data in raw_curves.items()},
        'meshes': {m.name: mesh_hash(m) for m in bpy.data.meshes},
        'objects': {o.name: {'type': o.type, 'data': o.data.name if o.data else None,
                            'parent': o.parent.name if o.parent else None,
                            'matrix_basis': [list(row) for row in o.matrix_basis],
                            'hide_viewport': o.hide_viewport, 'hide_render': o.hide_render,
                            'material_slots': [s.material.name if s.material else None for s in o.material_slots]}
                    for o in bpy.data.objects},
        'materials': {m.name: {
            'properties': rna_properties(m), 'custom': custom_properties(m),
            'node_signature': compatible_tree_signature(m.node_tree) if m.node_tree else None}
            for m in bpy.data.materials},
        'scenes': {s.name: {
            'objects': sorted(o.name for o in s.objects), 'camera': s.camera.name if s.camera else None,
            'frame_current': s.frame_current,
            'render': rna_properties(s.render),
            'image_settings': rna_properties(s.render.image_settings),
            'cycles': rna_properties(s.cycles), 'view_settings': rna_properties(s.view_settings),
            'display_settings': rna_properties(s.display_settings),
        } for s in bpy.data.scenes},
        'cameras': {c.name: rna_properties(c) for c in bpy.data.cameras},
        'lights': {light.name: rna_properties(light) for light in bpy.data.lights},
        'texts': {t.name: hashlib.sha256(t.as_string().encode('utf-8')).hexdigest() for t in bpy.data.texts},
    }
    after = sha(path)
    if after != before:
        raise RuntimeError('Read-only source changed')
    return {'path': str(path.relative_to(ROOT)).replace('\\', '/'), 'sha256_before': before,
            'sha256_after': after, 'source_unchanged': True, 'inventory': snapshot}, details, raw_curves


def differences(a, b, path=''):
    if isinstance(a, dict) and isinstance(b, dict):
        result = []
        for key in sorted(set(a) | set(b)):
            p = path + '/' + str(key)
            if key not in a:
                result.append({'path': p, 'original': None, 'user': b[key], 'kind': 'added'})
            elif key not in b:
                result.append({'path': p, 'original': a[key], 'user': None, 'kind': 'removed'})
            else:
                result.extend(differences(a[key], b[key], p))
        return result
    if a != b:
        return [{'path': path, 'original': a, 'user': b, 'kind': 'changed'}]
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path, default=BASE / 'recovery/PCG-Bezier-Cone-Experiment-v2.blend')
    parser.add_argument('--user', type=Path, default=BASE / 'sources/accepted-experiment-session-20261024.blend')
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--replace-own-draft', action='store_true',
                        help='Replace only this reader\'s existing same-task draft report.')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    previous_draft = None
    if args.report.exists():
        previous = json.loads(args.report.read_text(encoding='utf-8'))
        if not args.replace_own_draft or previous.get('schema') != 'pcg-plants.experimental-user-delta.v1' or previous.get('reader') != str(SCRIPT.relative_to(ROOT)).replace('\\', '/'):
            raise FileExistsError(args.report)
        previous_draft = sha(args.report)
    original, original_nodes, original_curves = take(args.original,
        '6f5c96a500b74962d2dda7506643f7a5301407be762fcc16cdf20f83fce85a75')
    user, user_nodes, user_curves = take(args.user,
        'b30797928c18cf2415296e1d2a97d221a675d33140881e02cd3b1bc2893ca1c6')
    aa, bb = original['inventory'], user['inventory']
    changed_groups = [name for name in sorted(set(aa['node_groups']) | set(bb['node_groups']))
                      if aa['node_groups'].get(name) != bb['node_groups'].get(name)]
    changed_curves = [name for name in sorted(set(aa['curves']) | set(bb['curves']))
                      if aa['curves'].get(name) != bb['curves'].get(name)]
    changes = {category: differences(aa[category], bb[category]) for category in aa}
    group_changes = {name: differences(original_nodes.get(name), user_nodes.get(name))
                     for name in changed_groups}
    presentation_changes = {name: [r for r in rows
                                  if r['path'].endswith('/properties/location_absolute')]
                            for name, rows in group_changes.items()}
    functional_changes = {name: [r for r in rows
                                if not r['path'].endswith('/properties/location_absolute')]
                          for name, rows in group_changes.items()}
    report = {
        'schema': 'pcg-plants.experimental-user-delta.v1', 'date': '2026-10-24',
        'reader': str(SCRIPT.relative_to(ROOT)).replace('\\', '/'), 'reader_sha256': sha(SCRIPT),
        'blender_version': bpy.app.version_string,
        'sources': {'original': original, 'user': user},
        'changes': changes,
        'group_detailed_changes': group_changes,
        'group_functional_changes_after_presentation_exclusion': functional_changes,
        'group_presentation_changes': presentation_changes,
        'curve_detailed_changes': {name: differences(original_curves.get(name), user_curves.get(name))
                                   for name in changed_curves},
        'summary': {'changed_field_counts': {k: len(v) for k, v in changes.items()},
                    'node_groups': len(aa['node_groups']), 'changed_node_groups': changed_groups,
                    'functional_changed_node_groups': [name for name, rows in functional_changes.items() if rows],
                    'presentation_only_node_groups': [name for name in changed_groups
                                                     if presentation_changes[name] and not functional_changes[name]],
                    'source_curves': len(aa['curves']), 'changed_source_curves': changed_curves,
                    'gn_objects': len(aa['gn_modifiers'])},
        'scope': 'Functional graph signatures exclude UI/node positions. File byte differences alone '
                 'are not classified as geometry changes. No blend is saved or modified.',
        'signature_qualification': 'The historical compatible_tree_signature excludes location but '
                                   'does not exclude Blender 5.2 location_absolute. Raw signature '
                                   'differences caused solely by that node presentation coordinate '
                                   'are explicitly classified as presentation-only after detailed comparison.',
    }
    if previous_draft:
        report['previous_same_task_draft_sha256'] = previous_draft
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with args.report.open('w' if previous_draft else 'x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print('__USER_DELTA_SUMMARY__', json.dumps(report['summary'], ensure_ascii=False), flush=True)
    print('__USER_DELTA_CHANGES__', json.dumps({k: v for k, v in changes.items() if v}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
