"""Build the bounded hand-drawn source-curve tree experiment in background Blender.

Python only computes bind-time parent tangents from the authored curves. The
saved file contains native Geometry Nodes references and no runtime handlers.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Matrix, Vector
from mathutils.geometry import interpolate_bezier

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
SCRIPTS = SCRIPT.parents[3]
if SCRIPTS.name != 'scripts':
    raise RuntimeError('Unexpected script location: ' + str(SCRIPTS))
sys.path.insert(0, str(SCRIPTS))

from pcg.core.rna import assign_parameters, parameters
from pcg_plants.experiments.handdrawn_curves.nodes import source_group, tree_group

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/handdrawn-curves-v1'
SOURCE = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1/sources/accepted-experiment-macro-20261024.blend'
SOURCE_SHA = 'e65b99c995c8ff7717d503b05bbfd0703276ac002a9a290968381a1a46003bff'
REFERENCE = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1/sources/Smooth-Normal-Reference.blend'
OUTPUT = BASE / 'PCG-Handdrawn-Curves.blend'
RECOVERY = BASE / 'recovery/PCG-Handdrawn-Curves.blend'
REPORT = BASE / 'reports/build.json'
NODES = SCRIPT.parent / 'nodes.py'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def curve_object(name, points, kind, collection, location=(0., 0., 0.)):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 32
    data.bevel_depth = 0.
    if kind == 'BEZIER':
        spline = data.splines.new('BEZIER')
        spline.bezier_points.add(len(points) - 1)
        for point, co in zip(spline.bezier_points, points):
            point.co = co
            point.radius = 1.
        for point in spline.bezier_points:
            point.handle_left_type = 'AUTO'
            point.handle_right_type = 'AUTO'
    else:
        spline = data.splines.new('POLY')
        spline.points.add(len(points) - 1)
        for point, co in zip(spline.points, points):
            point.co = (*co, 1.)
            point.radius = 1.
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = location
    obj.display_type = 'WIRE'
    obj.show_in_front = True
    obj.hide_render = True
    return obj


def local_points(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    data = evaluated.data if evaluated.type == 'CURVE' else obj.data
    spline = data.splines[0]
    if spline.type == 'BEZIER':
        points = []
        for first, second in zip(spline.bezier_points, spline.bezier_points[1:]):
            segment = interpolate_bezier(first.co, first.handle_right,
                                         second.handle_left, second.co, 17)
            points.extend(segment if not points else segment[1:])
        return points
    return [Vector(point.co[:3]) for point in spline.points]


def host_points(obj, host):
    transform = host.matrix_world.inverted() @ obj.matrix_world
    return [transform @ point for point in local_points(obj)]


def sample_points(points, u):
    lengths = [(b - a).length for a, b in zip(points, points[1:])]
    total = sum(lengths)
    if total <= 1e-10:
        raise ValueError('Zero-length parent curve')
    seek = min(max(float(u), 0.), 1.) * total
    walked = 0.
    for index, length in enumerate(lengths):
        if walked + length >= seek or index == len(lengths) - 1:
            t = (seek - walked) / length if length else 0.
            return points[index].lerp(points[index + 1], t), (points[index + 1] - points[index]).normalized()
        walked += length
    raise AssertionError('sample_points unreachable')


def bind_curves(host, trunk, template, slots):
    """Recursive authored binding pose; child roots pivot around the parent tangent."""
    final = {0: host_points(trunk, host)}
    tangents = {}
    for index, slot in enumerate(slots, 1):
        source = slot.get('curve') or template
        parent = final[int(slot['parent'])]
        position, tangent = sample_points(parent, slot['u'])
        points = host_points(source, host)
        rotation = Matrix.Rotation(math.radians(float(slot['angle'])), 4, tangent)
        pivot = points[0]
        final[index] = [rotation @ (point - pivot) + position for point in points]
        tangents[index] = tangent.copy()
    return final, tangents


def axis_rows(slots, trunk):
    rows = [{'axisID': 0, 'sourceDefaultName': trunk.name, 'parentDefault': -1, 'UDefault': 0.,
             'inputs': {'source': 'Trunk Curve', 'radius': 'Trunk Radius', 'tip_ratio': 'Trunk Tip Ratio'}}]
    for index, slot in enumerate(slots, 1):
        rows.append({'axisID': index,
                     'sourceDefaultName': slot['curve'].name if slot['curve'] else None,
                     'parentDefault': int(slot['parent']), 'UDefault': float(slot['u']),
                     'inputs': {'source': 'Branch %d Curve' % index,
                                'radius': 'Branch %d Radius' % index,
                                'tip_ratio': 'Branch %d Tip Ratio' % index,
                                'parent': 'Branch %d Parent' % index,
                                'u': 'Branch %d U' % index,
                                'angle': 'Branch %d Angle' % index}})
    return rows


def setup_scene(scene, collections):
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = scene.render.resolution_y = 768
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.color_depth = '8'
    scene.render.film_transparent = False
    scene.view_settings.view_transform = 'AgX'
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.
    world = bpy.data.worlds.new('PCH_Neutral_World')
    world.use_nodes = True
    background = world.node_tree.nodes['Background']
    background.inputs[0].default_value = (.45, .45, .45, 1.)
    background.inputs[1].default_value = .6
    scene.world = world
    return collections


def main():
    if not bpy.app.background:
        raise RuntimeError('Only a new background process may build this experiment')
    if any(path.exists() for path in (OUTPUT, RECOVERY)):
        raise FileExistsError('Fresh hand-drawn output required')
    source_before = sha(SOURCE)
    if source_before != SOURCE_SHA:
        raise ValueError('Protected source identity changed')
    reference_before = sha(REFERENCE) if REFERENCE.is_file() else None

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.data.scenes.new('PCH_Handdrawn_Edit')
    if bpy.context.window:
        bpy.context.window.scene = scene
    for old in list(bpy.data.scenes):
        if old is not scene:
            bpy.data.scenes.remove(old)
    collections = {}
    for name in ('Sources', 'Output', 'Presentation'):
        collection = bpy.data.collections.new(name)
        scene.collection.children.link(collection)
        collections[name] = collection
    setup_scene(scene, collections)

    with bpy.data.libraries.load(str(SOURCE), link=False) as (src, dst):
        available = list(src.node_groups)
        required = ('PCE_AttachAxis', 'PCE_CircularSweepSurface')
        missing = [name for name in required if name not in available]
        if missing:
            raise ValueError('Protected source missing: ' + ', '.join(missing))
        smooth_name = next((name for name in available if 'Smooth_Normal' in name), None)
        if smooth_name is None:
            raise ValueError('Personal Smooth Normal group not found')
        dst.node_groups = list(required) + [smooth_name]
    attach = bpy.data.node_groups['PCE_AttachAxis']
    surface = bpy.data.node_groups['PCE_CircularSweepSurface']
    smooth = bpy.data.node_groups[smooth_name]
    smooth.use_fake_user = True

    sources = collections['Sources']
    trunk = curve_object('PCH_Trunk_Source',
                         [(0., 0., 0.), (.10, .04, 1.35), (-.09, -.05, 2.95), (.06, .03, 4.5)],
                         'BEZIER', sources, (.25, -.1, .15))
    template = curve_object('PCH_Branch_Template',
                            [(0., 0., 0.), (.65, 0., .25), (1.25, .1, .7), (1.6, .12, 1.15)],
                            'BEZIER', sources)
    secondary_a = curve_object('PCH_Secondary_A',
                               [(0., 0., 0.), (.45, .02, .2), (.86, .09, .55), (1.08, .12, .85)],
                               'BEZIER', sources)
    secondary_b = curve_object('PCH_Secondary_B',
                               [(0., 0., 0.), (.48, -.04, .22), (.94, -.11, .58), (1.22, -.14, .93)],
                               'BEZIER', sources)
    spare = curve_object('PCH_Spare_POLY',
                         [(0., 0., 0.), (.35, .16, .28), (.85, -.12, .82), (1.25, .18, 1.35)],
                         'POLY', sources)
    source_objects = (trunk, template, secondary_a, secondary_b, spare)
    for obj in source_objects:
        obj.data.update_tag()
    bpy.context.view_layer.update()

    host = bpy.data.objects.new('PCH_Tree', bpy.data.meshes.new('PCH_Tree'))
    collections['Output'].objects.link(host)

    slots = [
        {'curve': None, 'parent': 0, 'u': .28, 'radius': .065, 'tip_ratio': .08, 'angle': 10.},
        {'curve': None, 'parent': 0, 'u': .43, 'radius': .059, 'tip_ratio': .08, 'angle': 135.},
        {'curve': None, 'parent': 0, 'u': .59, 'radius': .05, 'tip_ratio': .08, 'angle': -95.},
        {'curve': None, 'parent': 0, 'u': .74, 'radius': .04, 'tip_ratio': .08, 'angle': 60.},
        {'curve': secondary_a, 'parent': 1, 'u': .6, 'radius': .028, 'tip_ratio': .08, 'angle': 50.},
        {'curve': secondary_b, 'parent': 2, 'u': .65, 'radius': .025, 'tip_ratio': .08, 'angle': -65.},
        {'curve': None, 'parent': 0, 'u': .7, 'radius': .03, 'tip_ratio': .08, 'angle': -20.},
        {'curve': None, 'parent': 0, 'u': .8, 'radius': .03, 'tip_ratio': .08, 'angle': 160.},
    ]
    final, tangents = bind_curves(host, trunk, template, slots)
    for index, slot in enumerate(slots, 1):
        slot['rest_tangent'] = list(tangents[index])

    bark = bpy.data.materials.new('PCH_Bark')
    bark.use_nodes = True
    bark.diffuse_color = (.36, .20, .10, 1.)
    shader = bark.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (.36, .20, .10, 1.)
    shader.inputs['Roughness'].default_value = .82
    shader.inputs['Metallic'].default_value = 0.

    binding = {'trunk': trunk, 'template': template, 'bark': bark, 'slots': slots}
    source_tree = source_group()
    tree = tree_group(source_tree, attach, surface, binding)
    modifier = host.modifiers.new('Handdrawn Tree', 'NODES')
    modifier.node_group = tree
    assign_parameters(modifier, {}, defaults=True)
    saved = parameters(modifier)
    expected = {'Branch Count': 6, 'Longitudinal Samples': 65, 'Radial Segments': 32,
                'Wood Subdivision': 0, 'Radius Scale': 1., 'Use Curve Radius': False,
                'Follow Tangent': True, 'Debug View': 'Surface'}
    for name, value in expected.items():
        if isinstance(value, float):
            if abs(float(saved[name]) - value) > 1e-6:
                raise ValueError('Modifier default mismatch: ' + name)
        elif saved[name] != value:
            raise ValueError('Modifier default mismatch: ' + name)
    names = lambda value: value['datablock'] if isinstance(value, dict) else (
        value.name if value is not None else None)
    if names(saved['Trunk Curve']) != trunk.name or names(saved['Branch Curve']) != template.name:
        raise ValueError('Source object defaults do not match the authored curves')

    manifest = {
        'schema': 'pcg-plants.handdrawn-curves.v1',
        'scene': scene.name, 'object': host.name, 'group': tree.name,
        'modifier': modifier.name, 'axes': axis_rows(slots, trunk),
        'templateSourceName': template.name, 'BranchCount': 6,
        'swapSourceName': spare.name,
        'modules': {'source': source_tree.name, 'tree': tree.name, 'attach': attach.name,
                    'surface': surface.name, 'smoothNormal': smooth.name},
        'restParentTangents': {str(index): [float(v) for v in tangent]
                               for index, tangent in tangents.items()},
        'sourceCurveTypes': {obj.name: obj.data.splines[0].type for obj in source_objects},
        'smoothNormalGroup': smooth.name,
    }
    bpy.data.texts.new('PCH_Manifest.json').write(
        json.dumps(manifest, ensure_ascii=False, indent=2))
    bpy.data.texts.new('PCH_README.txt').write(
        'PCH_README.txt\n'
        '手绘源曲线树木实验\n'
        '1. 在 Sources 集合选择 PCH_Trunk_Source / PCH_Branch_Template / PCH_Secondary_A/B / PCH_Spare_POLY，按 Tab 进入编辑模式修改点、Bezier 手柄或 POLY 顶点；无需运行任何刷新脚本。\n'
        '2. 在 PCH_Tree 的 Handdrawn Tree 修改器中替换 Object 端口即可换源；Branch Curve 是共用模板，Branch 1..8 Curve 为空时使用模板，非空时覆盖该槽。\n'
        '3. Branch Count 只启用前 0-8 个槽；槽 7/8 默认关闭。每槽 Parent 只能指向树干或更早的槽位。\n'
        '4. U 为父曲线按长度归一化的挂点；Angle 为绕父切线的展开角。Follow Tangent 默认开启，绑定姿态下不会改变手绘开叉角。\n'
        '5. Use Curve Radius 默认关闭；需要时先选中源曲线点并按 Alt+S 调整原生 Radius，再勾选启用。\n'
        '6. Debug View 可切换 Surface / Skeleton / Attachments。树枝是独立封口管，节点处尚未融合。\n'
        '7. 个人 Smooth Normal 组仅保留为参考，不参与木质表面。源曲线在渲染中隐藏，视口以线框前置显示。\n')

    points = [point for rows in final.values() for point in rows]
    low = Vector((min(p.x for p in points), min(p.y for p in points), min(p.z for p in points)))
    high = Vector((max(p.x for p in points), max(p.y for p in points), max(p.z for p in points)))
    center = (low + high) * .5
    span = max(high.x - low.x, high.y - low.y, high.z - low.z)
    camera = bpy.data.cameras.new('PCH_Camera')
    camera.type = 'ORTHO'
    camera.ortho_scale = max(span * 1.4, 1.)
    view = bpy.data.objects.new('PCH_Camera', camera)
    collections['Presentation'].objects.link(view)
    view.location = center + Vector((.5, -1., .2)).normalized() * max(span * 2.5, 10.)
    view.rotation_euler = (center - view.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = view
    for name, offset, energy, size in (('Key', (-3., -5., 6.), 900., 5.),
                                       ('Fill', (5., -2., 3.), 450., 4.),
                                       ('Rim', (1., 5., 4.), 600., 3.)):
        light = bpy.data.lights.new('PCH_' + name, 'AREA')
        light.energy, light.size = energy, size
        obj = bpy.data.objects.new(light.name, light)
        collections['Presentation'].objects.link(obj)
        obj.location = center + Vector(offset)
        obj.rotation_euler = (center - obj.location).to_track_quat('-Z', 'Y').to_euler()

    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.shading.type = 'MATERIAL'
                space.region_3d.view_perspective = 'CAMERA'
    for obj in bpy.context.selected_objects:
        obj.select_set(False)
    host.select_set(True)
    bpy.context.view_layer.objects.active = host

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    RECOVERY.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT), compress=True)
    shutil.copy2(OUTPUT, RECOVERY)
    output_sha, recovery_sha = sha(OUTPUT), sha(RECOVERY)
    if output_sha != recovery_sha:
        raise RuntimeError('Recovery copy is not byte-identical')
    source_after = sha(SOURCE)
    reference_after = sha(REFERENCE) if REFERENCE.is_file() else None
    if source_after != source_before or reference_after != reference_before:
        raise RuntimeError('Protected source or reference changed during build')
    report = {
        'schema': 'pcg-plants.handdrawn-build.v1',
        'source': {'path': str(SOURCE.relative_to(ROOT)).replace('\\', '/'),
                   'sha256_before': source_before, 'sha256_after': source_after,
                   'unchanged': source_after == source_before},
        'reference': {'path': str(REFERENCE.relative_to(ROOT)).replace('\\', '/'),
                      'sha256_before': reference_before, 'sha256_after': reference_after,
                      'unchanged': reference_after == reference_before},
        'output': {'path': str(OUTPUT.relative_to(ROOT)).replace('\\', '/'),
                   'sha256': output_sha},
        'recovery': {'path': str(RECOVERY.relative_to(ROOT)).replace('\\', '/'),
                     'sha256': recovery_sha},
        'code': {'nodes.py': sha(NODES), 'build.py': sha(SCRIPT)},
        'blender': {'version': bpy.app.version_string,
                    'build': bpy.app.build_hash.decode()},
        'manifest': manifest, 'saved_parameters': saved,
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('__HANDDRAWN_BUILT__', str(OUTPUT), output_sha, flush=True)


if __name__ == '__main__':
    main()
