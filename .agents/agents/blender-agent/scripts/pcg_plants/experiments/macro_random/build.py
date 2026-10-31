"""Stage macro-leader GN in a fresh file; never overwrite the accepted source.

Run with Blender --background --factory-startup --disable-autoexec.  The native
node builders own evaluation.  This script owns migration, preserved-identity
evidence, editable seed labs, and the exclusive working-file build receipt.
"""
from __future__ import annotations

from array import array
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[3]))
from pcg.core.rna import (assign_parameters, interface_sockets, parameters,
                          parameter_inventory, set_modifier_attribute)
from pcg_plants.experiments.macro_random.helpers import compile_reference, file_sha, json_encode

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE = BASE / 'sources/accepted-experiment-macro-20261024.blend'
SOURCE_SHA = 'e65b99c995c8ff7717d503b05bbfd0703276ac002a9a290968381a1a46003bff'
OUTPUT = BASE / 'working/PCG-Macro-Random-Working.blend'
REPORT = BASE / 'reports/macro-handdrawn-v1/build-working.json'
SEEDS = (7, 19, 53)
OUTPUTS = {'master_curve': 'Master Curve', 'master_controls': 'Master Control Points'}
ATTRIBUTES = {
    'axis': 'pgx_axis', 'final_u': 'pgx_u', 'radius': 'pgx_radius',
    'source_u': 'pgx_source_u', 'source_parent_u': 'pgx_source_parent_u',
    'effective_parent_u': 'pgx_parent_u', 'effective_axis_cut_u': 'pgx_macro_cut_u',
    'master_u': 'pgx_master_u', 'fork_requested': 'pgx_macro_fork_requested',
    'fork_effective': 'pgx_macro_fork_effective', 'fork_clamped': 'pgx_macro_fork_clamped',
}


def decode_ids(value):
    """Undo pcg.core.rna.simple() for actual modifier datablock assignment."""
    if isinstance(value, dict) and set(value) == {'datablock', 'type'}:
        collections = {'Material': 'materials', 'Object': 'objects', 'Collection': 'collections',
                       'Image': 'images', 'Texture': 'textures', 'NodeTree': 'node_groups',
                       'GeometryNodeTree': 'node_groups', 'ShaderNodeTree': 'node_groups'}
        collection = collections.get(value['type'])
        if collection is None:
            raise ValueError('Unsupported serialized Blender ID: ' + json.dumps(value))
        found = getattr(bpy.data, collection).get(value['datablock'])
        if found is None:
            raise ValueError('Serialized Blender ID not loaded: ' + json.dumps(value))
        return found
    if isinstance(value, dict):
        return {key: decode_ids(item) for key, item in value.items()}
    if isinstance(value, list):
        return [decode_ids(item) for item in value]
    return value


def restore_parameters(modifier, values, inventory):
    assign_parameters(modifier, decode_ids(values), defaults=False)
    sockets = interface_sockets(modifier.node_group)
    for name, row in inventory.items():
        if row['uses_attribute']:
            set_modifier_attribute(modifier, sockets[name], row['attribute_name'])


def mesh_identity(obj, scene):
    bpy.context.window.scene = scene
    obj.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    dep = bpy.context.evaluated_depsgraph_get()
    dep.update()
    evaluated = obj.evaluated_get(dep)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=dep)
    try:
        digest = hashlib.sha256()
        for collection, prop, count, kind in (
            (mesh.vertices, 'co', len(mesh.vertices) * 3, 'f'),
            (mesh.loops, 'vertex_index', len(mesh.loops), 'i'),
            (mesh.polygons, 'loop_start', len(mesh.polygons), 'i'),
            (mesh.polygons, 'loop_total', len(mesh.polygons), 'i'),
        ):
            data = array(kind, [0]) * count
            collection.foreach_get(prop, data)
            digest.update(data.tobytes())
        return {'vertices': len(mesh.vertices), 'polygons': len(mesh.polygons),
                'geometry_sha256': digest.hexdigest(), 'scene': scene.name,
                'matrix_world': [list(row) for row in obj.matrix_world]}
    finally:
        evaluated.to_mesh_clear()


def mesh_scene_map():
    result = {}
    for obj in bpy.data.objects:
        if obj.type != 'MESH':
            continue
        scenes = sorted(scene.name for scene in obj.users_scene)
        if not scenes:
            raise ValueError('Cannot independently evaluate unlinked original mesh: ' + obj.name)
        result[obj.name] = scenes[0]
    return result


def mesh_identities(scene_map):
    return {name: mesh_identity(bpy.data.objects[name], bpy.data.scenes[scene])
            for name, scene in scene_map.items()}


def source_curve_identities(manifest):
    result = {}
    for recipe in manifest['recipes'].values():
        for axis in recipe['axes']:
            obj = bpy.data.objects[axis['source_object']]
            digest = hashlib.sha256()
            for spline in obj.data.splines:
                for point in spline.points:
                    digest.update(array('f', [*point.co, point.radius]).tobytes())
            result[obj.name] = {'coordinates_radii_sha256': digest.hexdigest(),
                                'matrix_world': [list(row) for row in obj.matrix_world]}
    return result


def inventory():
    return {
        'objects': sorted(obj.name for obj in bpy.data.objects),
        'scenes': sorted(scene.name for scene in bpy.data.scenes),
        'materials': sorted(material.name for material in bpy.data.materials),
        'node_groups': sorted(group.name for group in bpy.data.node_groups),
        'texts': sorted(text.name for text in bpy.data.texts),
        'object_transforms': {obj.name: [list(row) for row in obj.matrix_world] for obj in bpy.data.objects},
        'modifiers': {obj.name: {mod.name: {'node_group': mod.node_group.name,
                                          'values': parameters(mod), 'inventory': parameter_inventory(mod)}
                               for mod in obj.modifiers if mod.type == 'NODES' and mod.node_group is not None}
                      for obj in bpy.data.objects if any(mod.type == 'NODES' and mod.node_group is not None for mod in obj.modifiers)},
    }


def _world_mesh_points(obj, scene):
    bpy.context.window.scene = scene
    obj.update_tag(refresh={'OBJECT', 'DATA'})
    bpy.context.view_layer.update()
    dep = bpy.context.evaluated_depsgraph_get()
    dep.update()
    evaluated = obj.evaluated_get(dep)
    mesh = evaluated.to_mesh()
    try:
        return [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
    finally:
        evaluated.to_mesh_clear()


def _bounds(points):
    if not points:
        raise ValueError('Empty macro specimen cannot be framed')
    return Vector([min(point[k] for point in points) for k in range(3)]), Vector([max(point[k] for point in points) for k in range(3)])


def make_lab(key, recipe, defaults):
    source_scene = bpy.data.scenes[recipe['scene']]
    source = bpy.data.objects[recipe['live_object']]
    scene = bpy.data.scenes.new('PCGM_' + key + '_MacroLab')
    scene.use_fake_user = True
    scene.world = source_scene.world
    scene.render.engine = source_scene.render.engine
    scene.render.resolution_x = 2400
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = source_scene.view_settings.view_transform
    for obj in source_scene.objects:
        if obj.type not in {'LIGHT', 'CAMERA'}:
            continue
        copied = obj.copy()
        copied.data = obj.data.copy()
        scene.collection.objects.link(copied)
        if obj == source_scene.camera:
            scene.camera = copied
    if scene.camera is None:
        data = bpy.data.cameras.new(scene.name + '_Camera')
        scene.camera = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(scene.camera)
    specimens, labels, all_points = [], [], []
    cursor = 0.
    for seed in SEEDS:
        obj = source.copy()
        obj.name = 'PCGM_' + key + '_Seed' + str(seed)
        scene.collection.objects.link(obj)
        values = dict(defaults, **{'Macro Seed': seed, 'Macro Variation': .8, 'Macro Family': 'Auto',
                                  'Curve Mode': 'Fitted Bezier', 'Trunk Prototype': 'Asset Fit',
                                  'Control Variation': 0., 'Surface Variation': 0.,
                                  'Longitudinal Samples': 65, 'Radial Segments': 32, 'Debug View': 'Surface'})
        assign_parameters(obj.modifiers[recipe['modifier']], values, defaults=False)
        low, high = _bounds(_world_mesh_points(obj, scene))
        height = max(high.z - low.z, .01)
        width = max(high.x - low.x, height * .5)
        center = cursor + width * .5
        obj.location.x += center - (low.x + high.x) * .5
        cursor += width + height * .35
        points = _world_mesh_points(obj, scene)
        low, high = _bounds(points)
        all_points.extend(points)
        font = bpy.data.curves.new(obj.name + '_Label', 'FONT')
        font.body = 'Seed ' + str(seed) + ' / Macro 0.8'
        font.align_x = 'CENTER'
        font.size = height * .04
        label = bpy.data.objects.new(font.name, font)
        scene.collection.objects.link(label)
        label.location = (center, low.y - .05, low.z - height * .1)
        label.rotation_euler.x = math.pi * .5
        labels.append(label)
        specimens.append({'object': obj.name, 'seed': seed, 'macro_variation': .8,
                          'label': label.name, 'values': parameters(obj.modifiers[recipe['modifier']]),
                          'bounds_world': [list(low), list(high)]})
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()
    for label in labels:
        all_points.extend(label.matrix_world @ Vector(point) for point in label.bound_box)
    low, high = _bounds(all_points)
    target = (low + high) * .5
    camera = scene.camera
    camera.data.type = 'ORTHO'
    camera.data.sensor_fit = 'HORIZONTAL'
    aspect = scene.render.resolution_x / scene.render.resolution_y
    camera.data.ortho_scale = max(high.x - low.x, (high.z - low.z) * aspect) * 1.12
    camera.location = target + Vector((0., -max(20., (high - low).length * 2.), 0.))
    camera.rotation_euler = (target - camera.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    return {'scene': scene.name, 'fake_user': bool(scene.use_fake_user), 'specimens': specimens,
            'camera': camera.name, 'camera_matrix_world': [list(row) for row in camera.matrix_world],
            'camera_ortho_scale': camera.data.ortho_scale, 'bounds_world': [list(low), list(high)],
            'camera_policy': 'One front orthographic camera frames actual final specimen meshes and text bounds, including all three seeds.',
            'purpose': 'Editable whole-leader macro examples at fixed 65/32 sampling; original Live values and sampling remain unchanged.'}


def code_identities():
    paths = {SCRIPT, SCRIPT.with_name('__init__.py'), SCRIPT.with_name('README.md'), SCRIPT.with_name('nodes.py'), SCRIPT.with_name('helpers.py')}
    scripts_root = SCRIPT.parents[3]
    for module in list(sys.modules.values()):
        filename = getattr(module, '__file__', None)
        if not filename:
            continue
        path = Path(filename).resolve()
        if path.suffix == '.py' and path.is_relative_to(scripts_root):
            paths.add(path)
    return {path.relative_to(ROOT).as_posix(): file_sha(path) for path in sorted(paths) if path.is_file()}


def main():
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Factory background --disable-autoexec required')
    if file_sha(SOURCE) != SOURCE_SHA:
        raise RuntimeError('Accepted source SHA mismatch')
    if OUTPUT.exists() or REPORT.exists():
        raise RuntimeError('Fresh working output and receipt paths required; existing files are protected')
    from pcg_plants.experiments.macro_random.nodes import (
        NEW_CONTROLS, master_group, leader_segment_group, source_u_resolver_group,
        clone_attach, augment_hierarchy, augment_root)
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE), use_scripts=False)
    original_text = bpy.data.texts['PCE_Experiment.json'].as_string()
    manifest = json.loads(original_text)
    if manifest.get('revision') != 'fit-random-v1':
        raise RuntimeError('Expected accepted fit-random-v1 metadata')
    default_scene = bpy.context.window.scene.name
    scenes = mesh_scene_map()
    if len(scenes) != 60:
        raise RuntimeError('Expected all 60 original meshes, found ' + str(len(scenes)))
    before = mesh_identities(scenes)
    # Reading freshly loaded matrix_world before any depsgraph update can
    # report stale matrices. Capture identities after evaluating every source
    # mesh scene, still strictly before any graph migration.
    old_inventory = inventory()
    old_curves = source_curve_identities(manifest)
    print('__MACRO_SOURCE__', len(before), 'original mesh identities captured', flush=True)
    defaults = {row[0]: row[2] for row in NEW_CONTROLS}
    surface_random = bpy.data.node_groups[manifest['modules']['surface_radius_random']]
    transport = bpy.data.node_groups[manifest['modules']['transport']]
    segment = leader_segment_group(surface_random, transport)
    resolver = source_u_resolver_group()
    attach = clone_attach(bpy.data.node_groups[manifest['modules']['attach']])
    recipe_maps, group_remaps = {}, {}
    for key, recipe in manifest['recipes'].items():
        reference = compile_reference(key, recipe)
        original_root = bpy.data.node_groups[recipe['root_group']]
        original_hierarchy = bpy.data.node_groups[recipe['hierarchy_group']]
        master = master_group(key, reference)
        hierarchy = augment_hierarchy(original_hierarchy, recipe, reference, master, segment, resolver, attach)
        root = augment_root(original_root, hierarchy, master)
        callers = [(obj, mod, parameters(mod), parameter_inventory(mod))
                   for obj in bpy.data.objects for mod in obj.modifiers
                   if mod.type == 'NODES' and mod.node_group == original_root]
        if not callers:
            raise RuntimeError('No original root callers for ' + key)
        for obj, mod, values, input_inventory in callers:
            mod.node_group = root
            restore_parameters(mod, values, input_inventory)
            assign_parameters(mod, defaults, defaults=False)
            actual = parameters(mod)
            if {name: actual[name] for name in values} != values:
                raise RuntimeError('Original modifier values changed for ' + obj.name)
            obj.update_tag(refresh={'OBJECT', 'DATA'})
        # Historical cloned trees must survive even after their direct callers
        # migrate; old graph content is not rewritten or globally remapped.
        original_root.use_fake_user = True
        original_hierarchy.use_fake_user = True
        source_groups = {'root': original_root.name, 'hierarchy': original_hierarchy.name,
                         'axis': manifest['modules']['axis'], 'attach': manifest['modules']['attach']}
        target_groups = {'root': root.name, 'hierarchy': hierarchy.name, 'master': master.name,
                         'leader_segment': segment.name, 'source_u_resolver': resolver.name, 'attach': attach.name}
        recipe_maps[key] = dict(reference, source_groups=source_groups, target_groups=target_groups,
                                source_phase_intervals=deepcopy(reference['phase_intervals']),
                                effective_phase_intervals=deepcopy(reference['phase_intervals']),
                                source_parent_u={str(axis['id']): float(axis['parent_u']) for axis in recipe['axes']},
                                outputs=deepcopy(OUTPUTS), attributes=deepcopy(ATTRIBUTES),
                                effective_phase_policy='Master prefix segments use physical master-arc phase. Read pgx_macro_cut_u and pgx_parent_u for actual final per-axis arc coordinates after retained tails and fork remapping.')
        group_remaps[original_root.name] = root.name
        recipe['root_group'] = root.name
        recipe['hierarchy_group'] = hierarchy.name
        print('__MACRO_RECIPE__', key, len(reference['leader_ids']), 'leader axes /', len(callers), 'preserved callers', flush=True)
    after = mesh_identities(scenes)
    if before != after:
        changed = {name: {'before': before[name], 'after': after.get(name)} for name in before if before[name] != after.get(name)}
        raise RuntimeError('Macro0 must preserve every original mesh exactly: ' + json.dumps(changed))
    if source_curve_identities(manifest) != old_curves:
        raise RuntimeError('Original SourceCurve coordinates/radii/transforms changed')
    for obj_name, transform in old_inventory['object_transforms'].items():
        if [list(row) for row in bpy.data.objects[obj_name].matrix_world] != transform:
            raise RuntimeError('Original object transform changed: ' + obj_name)
    for obj_name, modifiers in old_inventory['modifiers'].items():
        for mod_name, row in modifiers.items():
            mod = bpy.data.objects[obj_name].modifiers[mod_name]
            actual = parameters(mod)
            if {name: actual[name] for name in row['values']} != row['values']:
                raise RuntimeError('Original modifier parameters changed: ' + obj_name + '/' + mod_name)
            if mod.node_group.name != group_remaps.get(row['node_group'], row['node_group']):
                raise RuntimeError('Unexpected original modifier group replacement: ' + obj_name + '/' + mod_name)
    labs = {}
    for key, recipe in manifest['recipes'].items():
        labs[key] = make_lab(key, recipe, defaults)
        recipe['macro_random_lab'] = labs[key]
    current_inventory = inventory()
    for kind in ('objects', 'scenes', 'materials', 'node_groups', 'texts'):
        if not set(old_inventory[kind]).issubset(current_inventory[kind]):
            raise RuntimeError('Original datablock inventory lost entries: ' + kind)
    control_records = [{'name': name, 'type': typ, 'default': value, 'minimum': low, 'maximum': high}
                       for name, typ, value, low, high in NEW_CONTROLS]
    manifest['macro_random'] = {
        'revision': 'macro-handdrawn-v1', 'controls': control_records, 'recipe_maps': recipe_maps,
        'outputs': OUTPUTS, 'attributes': ATTRIBUTES,
        'source': {'path': SOURCE.relative_to(ROOT).as_posix(), 'sha256': SOURCE_SHA},
        'shared_groups': {'leader_segment': segment.name, 'source_u_resolver': resolver.name, 'attach': attach.name},
        'zero_strength_bridge': {'objects': len(before), 'identical': True, 'before': before, 'after': after},
        'labs': labs,
        'policy': {
            'zero': 'Macro Variation=0 bypasses the entire macro path exactly; original local and surface seed behavior remains intact.',
            'reference_transition': 'Positive Macro Variation uses one fitted reference cubic for the complete semantic leader. Simplifying the original piecewise leader can cause a finite small-positive-strength transition; zero is an explicit original-geometry bypass.',
            'leader_random': 'One stable recipe-level master draw; no independent per-leader-axis control random while macro is active.',
            'branches': 'Nonleader branch local control random remains independent and follows the final parent curve.',
            'tails': 'Retain original side tails after semantic cuts and transport them from the source cut frame; never fold tails back onto the master.',
            'first_branch': 'Existing root-prefix scaffold u groups only, endpoint-fixed monotone mapping with minimum slope .25; equal-u whorls remain grouped. Requests clamp to the reported root-prefix capacity.',
            'radius': 'Source radius lookup uses source_u; surface random uses final_u before existing recursive parent radius cap and circle sweep. No post-cap positive floor.',
            'height': 'Trunk Height Scale changes the interpreted main-leader height; it does not promise exact crown or whole-tree height.',
            'distribution': 'Macro ranges are artistic controls, not fitted species-population statistics.',
        },
    }
    historical = bpy.data.texts.new('PCE_PreMacro_Experiment_Historical.json')
    historical.write(original_text)
    current_readme = bpy.data.texts.get('PCE_README.txt')
    if current_readme is not None:
        current_readme.name = 'PCE_PreMacro_README_Historical.txt'
    readme = bpy.data.texts.new('PCE_README.txt')
    readme.write(SCRIPT.with_name('README.md').read_text(encoding='utf-8'))
    metadata_text = bpy.data.texts['PCE_Experiment.json']
    metadata_text.clear()
    metadata_text.write(json_encode(manifest))
    bpy.context.window.scene = bpy.data.scenes[default_scene]
    bpy.context.preferences.filepaths.save_version = 0
    if file_sha(SOURCE) != SOURCE_SHA:
        raise RuntimeError('Read-only source identity changed before save')
    code = code_identities()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
    if file_sha(SOURCE) != SOURCE_SHA:
        raise RuntimeError('Read-only source identity changed after save')
    receipt = {
        'schema': 'pcg-plants.macro-random-build.v1',
        'source': SOURCE.relative_to(ROOT).as_posix(), 'source_sha256': SOURCE_SHA,
        'output': OUTPUT.relative_to(ROOT).as_posix(), 'output_sha256': file_sha(OUTPUT),
        'code_sha256': code, 'original_inventory': old_inventory,
        'original_source_curves': old_curves, 'original_mesh_count': len(before),
        'macro_zero_bridge': manifest['macro_random']['zero_strength_bridge'],
        'sample_parameters': {key: parameters(bpy.data.objects[recipe['live_object']].modifiers[recipe['modifier']])
                              for key, recipe in manifest['recipes'].items()},
        'lab_membership_cameras': labs, 'manifest': manifest,
        'validation_status': 'Build-time exact Macro0 and source-inventory checks passed; independent saved-file QA and actual visual review are separate.',
    }
    with REPORT.open('x', encoding='utf-8') as handle:
        handle.write(json_encode(receipt) + '\n')
    print('__MACRO_BUILD__', json.dumps({'output': str(OUTPUT), 'sha256': receipt['output_sha256'],
                                       'preserved_meshes': len(before), 'report': str(REPORT)}), flush=True)


if __name__ == '__main__':
    main()
