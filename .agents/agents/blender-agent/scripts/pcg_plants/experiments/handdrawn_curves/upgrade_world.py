"""Migrate the accepted template-slot tree into three editable WORLD layers.

This one-shot background builder never writes the accepted asset.  It records
the old evaluated skeleton, makes three multi-spline raw Curve objects, then
uses the separately implemented native WORLD node module.  Runtime editing is
entirely native Geometry Nodes; this script is not embedded as a handler.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[3]))

from pcg.core.rna import assign_parameters, interface_inventory, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.experiments.diagnostics.inspect_user_delta import curve_record
from pcg_plants.experiments.validate_bezier_cone import (
    ExperimentProbe, axis_points, point_attrs,
)

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/handdrawn-curves-v1'
SOURCE = BASE / 'sources/accepted-handdrawn-before-world-levels.blend'
SOURCE_SHA = '708838afe107c10b7b704ed09a1d8aee5da63ed8bfc05c0d2d766561ea248066'
FORMAL = BASE / 'PCG-Handdrawn-Curves.blend'
REPORTS = BASE / 'reports/world-levels-v1'
WORKING = BASE / 'working'
LAYER_DEFS = (
    (0, 'Trunk', 'PCH_Trunk_World', .18),
    (1, 'Scaffold', 'PCH_Scaffold_World', .065),
    (2, 'Branch', 'PCH_Branch_World', .028),
)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def relative(path):
    return str(Path(path).relative_to(ROOT)).replace('\\', '/')


def matrix_record(obj):
    return [[float(v) for v in row] for row in obj.matrix_world]


def curve_snapshot(obj):
    return {'curve': curve_record(obj.data), 'matrix_world': matrix_record(obj),
            'parent': obj.parent.name if obj.parent else None,
            'data_name': obj.data.name, 'modifiers': [m.name for m in obj.modifiers]}


def text_write(name, content):
    text = bpy.data.texts.get(name) or bpy.data.texts.new(name)
    text.clear()
    text.write(content)
    return text


def all_layer_collections(layer_collection):
    yield layer_collection
    for child in layer_collection.children:
        yield from all_layer_collections(child)


def old_skeleton(host, modifier_name, manifest):
    """A disposable probe restores its root reference before returning."""
    modifier = host.modifiers[modifier_name]
    original = modifier.node_group
    old_values = parameters(modifier)
    group_names = set(bpy.data.node_groups.keys())
    probe = ExperimentProbe(host, modifier_name)
    record = probe.take('accepted-before-world-levels', 'Skeleton Curves')
    if modifier.node_group is not original or parameters(modifier) != old_values:
        raise RuntimeError('Skeleton probe did not restore accepted host state')
    if set(bpy.data.node_groups.keys()) != group_names:
        raise RuntimeError('Skeleton probe left a temporary node group')
    observed = axis_points(record)
    radii, uu = point_attrs(record, 'pgx_radius', 'pgx_u')
    configured = {int(row['axisID']): row for row in manifest['axes']}
    parents = {}
    for identity in observed:
        if identity not in configured:
            raise RuntimeError('Observed axis lacks accepted manifest entry: %d' % identity)
        parents[identity] = (-1 if identity == 0 else
                             int(old_values[configured[identity]['inputs']['parent']]))

    def depth(identity, ancestry=()):
        if identity in ancestry:
            raise RuntimeError('Cycle in accepted parent graph')
        parent = parents[identity]
        if parent < 0:
            return 0
        if parent not in observed:
            raise RuntimeError('Observed axis has missing parent: %d' % identity)
        return depth(parent, (*ancestry, identity)) + 1

    rows = []
    for identity, row in sorted(observed.items()):
        layer = depth(identity)
        if layer > 2:
            raise RuntimeError('Accepted axis %d has depth %d; cannot silently discard a fourth layer'
                               % (identity, layer))
        index = row['index']
        points = [host.matrix_world @ Vector(co) for co in row['co']]
        if len(points) < 2 or not np.isfinite(np.asarray(points)).all():
            raise RuntimeError('Invalid accepted evaluated axis: %d' % identity)
        requested_radii = [float(value) for value in radii[index]]
        if min(requested_radii) <= 0.:
            raise RuntimeError('Accepted axis has non-positive physical radius')
        rows.append({'old_axis': identity, 'old_parent': parents[identity], 'layer': layer,
                     'points': points, 'radii': requested_radii,
                     'old_u': [float(value) for value in uu[index]]})
    return rows, old_values, record['public'], original


def make_world_source(name, rows, collection, root_radius):
    if name in bpy.data.objects or name in bpy.data.curves:
        raise ValueError('Fresh WORLD object required: ' + name)
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 32
    data.bevel_depth = 0.
    for row in rows:
        points = row['points']
        cumulative = np.r_[0., np.cumsum([float((b-a).length)
                                        for a, b in zip(points, points[1:])])]
        if cumulative[-1] <= 1e-7:
            raise RuntimeError('Cannot migrate zero-length axis %d' % row['old_axis'])
        uu = cumulative / cumulative[-1]
        spline = data.splines.new('POLY')
        spline.points.add(len(points) - 1)
        spline.use_cyclic_u = False
        for point, co, radius, u in zip(spline.points, points, row['radii'], uu):
            point.co = (*co, 1.)
            point.radius = radius / (root_radius * (1. - float(u) + float(u) * .08))
            point.tilt = 0.
        row['world_arc_u'] = uu.tolist()
        row['native_radius_multipliers'] = [float(p.radius) for p in spline.points]
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.matrix_world = Matrix.Identity(4)
    obj.display_type = 'WIRE'
    obj.show_in_front = True
    obj.hide_render = True
    obj['PCH_Edit'] = ('WORLD-authored multi-spline layer. Add any open Bezier/POLY spline in '
                       'Edit Mode. Migrated samples retain the accepted evaluated pose.')
    data.update_tag()
    return obj


def migration_alignment(obj, rows):
    details = []
    for index, (spline, row) in enumerate(zip(obj.data.splines, rows)):
        actual = [obj.matrix_world @ Vector(p.co[:3]) for p in spline.points]
        distances = [float((a - b).length) for a, b in zip(actual, row['points'])]
        maximum = max(distances, default=0.)
        details.append({'old_axis': row['old_axis'], 'source_spline': index,
                        'point_count': len(actual), 'maximum_world_error': maximum,
                        'exact_float32_world_points': maximum == 0.,
                        'physical_radii_sha256': digest(row['radii']),
                        'old_u_sha256': digest(row['old_u']),
                        'native_radius_multipliers_sha256': digest(row['native_radius_multipliers'])})
    return {'object': obj.name, 'spline_count': len(obj.data.splines),
            'rows': details, 'passed': len(rows) == len(obj.data.splines)
                and all(row['exact_float32_world_points'] for row in details)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', default='PCG-Handdrawn-World-Working.blend')
    parser.add_argument('--report', default='migration.json')
    cli = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    args = parser.parse_args(cli)
    output = (WORKING / args.output).resolve()
    report_path = (REPORTS / args.report).resolve()
    if (not output.is_relative_to(WORKING.resolve()) or output.suffix != '.blend'
            or not report_path.is_relative_to(REPORTS.resolve())):
        raise ValueError('Output/report must remain inside assigned working/report directories')
    if output.exists() or report_path.exists():
        raise FileExistsError('Fresh migration output and report required')
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('A fresh background process with --disable-autoexec is required')
    before_sha = sha(SOURCE)
    formal_before = sha(FORMAL)
    if before_sha != SOURCE_SHA or formal_before != SOURCE_SHA:
        raise ValueError('Accepted handdrawn source or formal identity changed before migration')

    bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
    legacy_manifest_text = bpy.data.texts['PCH_Manifest.json'].as_string()
    legacy_manifest = json.loads(legacy_manifest_text)
    scene = bpy.data.scenes[legacy_manifest['scene']]
    if bpy.context.window:
        bpy.context.window.scene = scene
    host = bpy.data.objects[legacy_manifest['object']]
    old_sources = [obj for obj in scene.objects if obj.type == 'CURVE']
    old_curve_snapshots = {obj.name: curve_snapshot(obj) for obj in old_sources}
    old_group_signatures = {g.name: tree_signature(g) for g in bpy.data.node_groups}
    smooth_name = legacy_manifest['smoothNormalGroup']
    smooth_signature = tree_signature(bpy.data.node_groups[smooth_name])
    rows, old_values, evaluated_public, legacy_tree = old_skeleton(
        host, legacy_manifest['modifier'], legacy_manifest)
    if not rows:
        raise RuntimeError('Accepted skeleton was empty')
    layer_rows = {layer: [r for r in rows if r['layer'] == layer] for layer in range(3)}

    source_collection = bpy.data.collections.get('Sources')
    if source_collection is None:
        source_collection = bpy.data.collections.new('Sources')
        scene.collection.children.link(source_collection)
    if 'World Curve Sources' in bpy.data.collections or 'Legacy Template Sources' in bpy.data.collections:
        raise RuntimeError('Fresh source collections required')
    world_sources = bpy.data.collections.new('World Curve Sources')
    source_collection.children.link(world_sources)
    legacy_sources = bpy.data.collections.new('Legacy Template Sources')
    source_collection.children.link(legacy_sources)
    for obj in old_sources:
        legacy_sources.objects.link(obj)
        for collection in list(obj.users_collection):
            if collection is not legacy_sources:
                collection.objects.unlink(obj)
    legacy_sources.hide_render = True
    legacy_sources.hide_viewport = True
    for view_layer in scene.view_layers:
        for layer_collection in all_layer_collections(view_layer.layer_collection):
            if layer_collection.collection is legacy_sources:
                layer_collection.hide_viewport = True

    new_sources = {}
    alignments = []
    manifest_rows = []
    offset = 0
    for layer, label, name, root_radius in LAYER_DEFS:
        obj = make_world_source(name, layer_rows[layer], world_sources, root_radius)
        new_sources[label.lower()] = obj
        alignment = migration_alignment(obj, layer_rows[layer])
        if not alignment['passed']:
            raise RuntimeError('WORLD source migration changed evaluated points: ' + name)
        alignments.append(alignment)
        manifest_rows.append({'layerID': layer, 'label': label,
                              'sourceDefaultName': name, 'axisOffset': offset,
                              'baselineSplineCount': len(obj.data.splines),
                              'inputs': {'source': label + ' Curve', 'radius': label + ' Radius',
                                         'tip_ratio': label + ' Tip Ratio'}})
        for index, row in enumerate(layer_rows[layer]):
            row['new_axis'] = offset + index
            row['source_object'] = name
            row['source_spline'] = index
        offset += len(obj.data.splines)

    bpy.context.view_layer.update()
    surface = bpy.data.node_groups[legacy_manifest['modules']['surface']]
    bark = bpy.data.materials[old_values['Bark Material']['datablock']]
    from pcg_plants.experiments.handdrawn_curves.world_nodes import (
        source_group, parent_group, tree_group,
    )
    source_tree = source_group()
    radius_tree = parent_group()
    new_sources['bark'] = bark
    tree = tree_group(source_tree, radius_tree, surface, new_sources)
    modifier = host.modifiers[legacy_manifest['modifier']]
    if modifier.node_group is not legacy_tree:
        raise RuntimeError('Legacy modifier root was not restored before upgrade')
    for name in old_group_signatures:
        bpy.data.node_groups[name].use_fake_user = True
    modifier.node_group = tree
    expected = {'Trunk Curve': new_sources['trunk'],
                'Scaffold Curve': new_sources['scaffold'],
                'Branch Curve': new_sources['branch'],
                'Trunk Radius': .18, 'Scaffold Radius': .065, 'Branch Radius': .028,
                'Trunk Tip Ratio': .08, 'Scaffold Tip Ratio': .08, 'Branch Tip Ratio': .08,
                'Use Curve Radius': True, 'Radius Scale': 1., 'Longitudinal Samples': 65,
                'Radial Segments': 32, 'Wood Subdivision': 0,
                'Branch Radius Limit': .8, 'Parent Search Distance': .15,
                'Bark Material': bark, 'Debug View': 'Surface'}
    saved_values = assign_parameters(modifier, expected, defaults=True)

    manifest = {'schema': 'world-three-layers.v1', 'scene': scene.name, 'object': host.name,
                'group': tree.name, 'modifier': modifier.name, 'layers': manifest_rows,
                'modules': {'source': source_tree.name, 'parent': radius_tree.name,
                            'tree': tree.name, 'surface': surface.name,
                            'smoothNormal': smooth_name},
                'smoothNormalGroup': smooth_name,
                'coordinateSpace': 'WORLD; inverse host matrix only at final output boundary',
                'sourceSplinePolicy': 'Any number of open splines per layer; cyclic/degenerate excluded',
                'migration': {'source': relative(SOURCE), 'source_sha256': before_sha,
                              'method': 'Evaluated 65-point WORLD POLY splines; no fitted approximation',
                              'axisMap': [{'oldAxis': r['old_axis'], 'newAxis': r['new_axis'],
                                           'layerID': r['layer'], 'sourceObject': r['source_object'],
                                           'sourceSpline': r['source_spline']} for r in rows]}}
    text_write('PCH_Legacy_Manifest.json', legacy_manifest_text)
    old_readme = bpy.data.texts.get('PCH_README.txt')
    if old_readme:
        text_write('PCH_Legacy_README.txt', old_readme.as_string())
    text_write('PCH_Manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    text_write('PCH_README.txt',
        'PCH — 三层世界空间手绘树\n'
        '1. 只设三个源端口：Trunk Curve 树干、Scaffold Curve 树杈、Branch Curve 树枝。\n'
        '2. 每个原生 Curve 物体内部可自由新增任意数量的开放样条。Tab 编辑，可混用 Bezier、POLY，NURBS 由原生重采样处理；闭合或零长度样条会被排除。\n'
        '3. 曲线按实际 WORLD 位置、完整物体/父级矩阵计算，生成网格保留你绘制的位置；源物体移位、旋转、缩放会真实反映，不再使用模板、挂点 U、展开角或吸附移动。\n'
        '4. PCH_Trunk_World / PCH_Scaffold_World / PCH_Branch_World 位于 Sources > World Curve Sources。当前演示由旧成品65点评估中心线精确迁移为 POLY，不是重新拟合的 Bezier。可自行替换或新增手绘样条。\n'
        '5. 默认 Use Curve Radius 开启；Alt+S 编辑原生 Radius，作为层级 Root Radius × Tip Ratio 渐细的倍率。迁移点已存倍率以保留旧半径轮廓。\n'
        '6. 树杈仅在树干、树枝仅在树杈中查找最近中心线段。Parent Search Distance 默认0.15米；识别成功仅限制整枝半径，不改变任何曲线位置。空父层或超距分枝仍保留、保持原位和请求半径。\n'
        '7. 三层半径控制独立。父级半径限制读取父层最终半径，全局 Radius Scale 仅应用一次。Wood Subdivision 只细分网格；Debug View 切换 Surface / Skeleton / Roots。\n'
        '8. 旧模板源位于隐藏的 Legacy Template Sources，旧节点组及 PCH_Legacy_Manifest.json / PCH_Legacy_README.txt 保留；不要用旧模板槽位说明操作三层版。\n'
        '9. 个人 Smooth Normal 参考组保留。接枝仍是独立封口管，没有融合叉口；无叶片或树龄。全部实时操作为原生 Geometry Nodes，无Python刷新/handler。\n')

    if any(n != bpy.data.node_groups[n].name or tree_signature(bpy.data.node_groups[n]) != sig
           for n, sig in old_group_signatures.items()):
        raise RuntimeError('Accepted node group content changed during migration')
    preserved_curves = {obj.name: curve_snapshot(obj) for obj in old_sources}
    if preserved_curves != old_curve_snapshots:
        raise RuntimeError('Accepted source curve data or object transform changed')
    if tree_signature(bpy.data.node_groups[smooth_name]) != smooth_signature:
        raise RuntimeError('Personal Smooth Normal content changed')
    if not all(name in bpy.data.node_groups for name in old_group_signatures):
        raise RuntimeError('Accepted node group missing')
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    host.select_set(True)
    bpy.context.view_layer.objects.active = host
    host.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    output.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    after_sha, formal_after = sha(SOURCE), sha(FORMAL)
    if before_sha != after_sha or formal_before != formal_after:
        raise RuntimeError('Protected accepted/formal file changed during migration')
    report = {
        'schema': 'pcg-plants.handdrawn-world-migration.v1',
        'source': {'path': relative(SOURCE), 'sha256_before': before_sha,
                   'sha256_after': after_sha, 'unchanged': before_sha == after_sha},
        'formal': {'path': relative(FORMAL), 'sha256_before': formal_before,
                   'sha256_after': formal_after, 'unchanged': formal_before == formal_after},
        'output': {'path': relative(output), 'sha256': sha(output)},
        'code': {relative(path): sha(path) for path in
                 (SCRIPT, SCRIPT.with_name('world_nodes.py'), SCRIPT.with_name('world_assembly.py'))
                 if path.is_file()},
        'implementation_provenance': {'world_nodes.py': 'OpenCode core + Codex API corrections/integration',
                                      'world_assembly.py': 'Codex native group assembly integration',
                                      'upgrade_world.py': 'Codex migration implementation'},
        'blender': {'version': bpy.app.version_string, 'build': bpy.app.build_hash.decode()},
        'legacy_skeleton': evaluated_public, 'legacy_modifier_parameters': old_values,
        'source_counts': {label: len(layer_rows[layer]) for layer, label, _, _ in LAYER_DEFS},
        'alignment': alignments, 'manifest': manifest,
        'saved_parameters': saved_values, 'ports': interface_inventory(tree),
        'protected_legacy': {'curve_records_before': {n: digest(v) for n, v in old_curve_snapshots.items()},
                             'curve_records_after': {n: digest(v) for n, v in preserved_curves.items()},
                             'curve_data_and_transforms_unchanged': old_curve_snapshots == preserved_curves,
                             'group_signatures_before': old_group_signatures,
                             'group_signatures_after': {n: tree_signature(bpy.data.node_groups[n])
                                                        for n in old_group_signatures},
                             'smooth_normal_group': smooth_name,
                             'smooth_normal_signature': smooth_signature,
                             'probe_groups_saved': False},
        'limitations': ['Migrated authored splines are sampled POLY, not fitted Bezier',
                        'Independent capped tubes; branch junction meshes are not fused'],
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('__HANDDRAWN_WORLD_MIGRATED__', str(output), sha(output), flush=True)


if __name__ == '__main__':
    main()
