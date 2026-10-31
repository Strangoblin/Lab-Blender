"""Build four native growing reverse-tree recipes into a fresh candidate."""
from __future__ import annotations
import argparse
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.build import Graph, SOURCE_REL, SOURCE_SHA
from pcg_plants.build_reverse import (REFERENCE, REFERENCE_SHA, WOOD_REPORT, WOOD_INPUT,
                                      LEAF_REPORT, KEYS, VIEWS, sha, leaf_material,
                                      bark_material, display_reference, studio)
from pcg_plants.restore_reference import LEAF_COLORS
from pcg_plants.reverse_native_wood import prepare_wood
from pcg_plants.reverse_native_foliage import prepare_foliage
from pcg_plants.growth_recipe import enrich_recipe
from pcg_plants.growth_native_wood import reference_curves, build_wood
from pcg_plants.growth_native_foliage import prepare_nursery, build_foliage
from pcg_plants.trunk_forms import TRUNK_FORMS, policy_metadata

PREVIOUS = 'Data/261018-PCG-Plants/candidates/reverse-assets-v1/PCG-Reverse-v2.blend'
PREVIOUS_SHA = 'aec8af826f51f5d9bc91f32ea4129140af8adbc0a562fed07608b98bf8cb4393'
GROWTH_BASELINE = 'Data/261018-PCG-Plants/candidates/growth-v1/PCG-Growth-v2.blend'
GROWTH_BASELINE_SHA = '07f9608d89028d927d0f43428ec1a693f814ed3ae26c2f10c9ad76ba58933791'
STRUCTURE_VIEWS = ('All', 'Trunk', 'Boughs', 'Twigs', 'Foliage', 'Crown Groups')


def tree_group(key, recipe, hosts, prototypes, smooth, leaf, bark):
    g = Graph('PGR_Tree_' + key)
    g.tree.is_modifier = True
    g.tree.description = 'Measured-capacity growth, independent trunk/branch/crown seeds and stable axis/cluster identities.'
    g.input('Geometry', 'NodeSocketGeometry')
    for name, default, lo, hi in (
        ('Growth', 1., 0., 1.), ('Height Scale', 1., .3, 2.), ('Width Scale', 1., .3, 2.),
        ('Trunk Scale', 1., .25, 2.), ('Source Profile', 1., 0., 1.),
        ('Trunk Seed', 7, 0, 1000000), ('Trunk Variation', 0., 0., 1.),
        ('Branch Seed', 7, 0, 1000000), ('Branch Variation', 0., 0., 1.),
        ('Branch Density', 1., 0., 1.), ('Foliage Seed', 7, 0, 1000000),
        ('Foliage Variation', 0., 0., 1.), ('Foliage Density', 1., 0., 1.),
        ('Foliage Scale', 1., .25, 2.), ('Source Shape', 1., 0., 1.),
        ('Smooth Normal', False, None, None), ('Normal Scale', 2., .5, 4.),
        ('Show Trunk', True, None, None), ('Show Boughs', True, None, None),
        ('Show Twigs', True, None, None), ('Show Foliage', True, None, None)):
        kind = 'NodeSocketBool' if isinstance(default, bool) else 'NodeSocketInt' if isinstance(default, int) else 'NodeSocketFloat'
        desc = 'Relative development, not calibrated years; 1 is the accepted reference maturity.' if name == 'Growth' else ''
        g.input(name, kind, default, lo, hi, description=desc)
    debug_socket = g.input('Debug View', 'NodeSocketMenu')
    structure_socket = g.input('Structure View', 'NodeSocketMenu')
    form_socket = g.input('Trunk Form', 'NodeSocketMenu', description='Auto chooses a compatible trunk shape family. Variation 0 retains the measured reference.')
    g.input('Leaf Color', 'NodeSocketColor', LEAF_COLORS[key])
    for name in ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts', 'Trunk', 'Boughs', 'Twigs', 'Crown Hosts', 'Family Instances'):
        g.output(name)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')

    def menu(name, labels, kind='INT'):
        n = g.node('GeometryNodeMenuSwitch', name, data_type=kind)
        n.enum_definition.enum_items.clear()
        for label in labels:
            n.enum_definition.enum_items.new(label)
        g.put(n.inputs['Menu'], inp.outputs[name])
        if kind == 'INT':
            for index, label in enumerate(labels):
                n.inputs[label].default_value = index
        return n

    debug = menu('Debug View', VIEWS)
    view = menu('Structure View', STRUCTURE_VIEWS)
    debug_socket.default_value, structure_socket.default_value = 'Shaded', 'All'
    refs = reference_curves(g, inp.outputs['Geometry'])
    wood = build_wood(g, inp, recipe, refs, bark)
    leaves = build_foliage(g, inp, hosts, prototypes, recipe, refs, smooth, leaf,
                          debug.outputs[0], semantic=g.math('COMPARE', view.outputs[0], 5.))
    form_socket.default_value = 'Auto'
    for name in ('Skeleton Curves', 'Stems', 'Trunk', 'Boughs', 'Twigs'):
        g.put(out.inputs[name], wood[name])
    for name in ('Foliage', 'Hosts', 'Family Instances'):
        g.put(out.inputs[name], leaves[name])
    # One representative per crown cluster, retaining the group's sampled
    # attachment/frame attributes for inspection and independent QA.
    representatives = g.node('GeometryNodeDeleteGeometry', 'One persistent representative per crown', domain='POINT', mode='ALL')
    g.put(representatives.inputs['Geometry'], leaves['Hosts'])
    g.put(representatives.inputs['Selection'], g.math('LESS_THAN', g.attr('pg_representative', 'INT'), .5))
    g.put(out.inputs['Crown Hosts'], representatives.outputs['Geometry'])
    visible = {name: g.switch(inp.outputs['Show ' + name], None, wood[name]) for name in ('Trunk', 'Boughs', 'Twigs')}
    visible['Foliage'] = g.switch(inp.outputs['Show Foliage'], None, leaves['Foliage'])
    joined = g.node('GeometryNodeJoinGeometry', 'Visible semantic layers')
    for geometry in visible.values():
        g.put(joined.inputs['Geometry'], geometry)
    select = g.node('GeometryNodeIndexSwitch', 'Select semantic layer', data_type='GEOMETRY')
    while len(select.index_switch_items) < len(STRUCTURE_VIEWS):
        select.index_switch_items.new()
    g.put(select.inputs['Index'], view.outputs[0])
    for index, geometry in enumerate([joined.outputs['Geometry'], visible['Trunk'], visible['Boughs'],
                                       visible['Twigs'], visible['Foliage'], visible['Foliage']]):
        g.put(select.inputs[index + 1], geometry)
    g.put(out.inputs['Geometry'], select.outputs[0])
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.socket_type != 'NodeSocketGeometry':
            socket.force_non_field = True
    return g.tree


def frame_trunk_lab(scene, padding=1.12):
    """Fit all evaluated trees and labels using an explicit horizontal sensor.

    Orthographic scale is a horizontal extent when sensor_fit is HORIZONTAL.
    Bounds are measured after GN evaluation, rather than inferred from the
    unvaried reference height or from a guessed aspect ratio.
    """
    from bpy_extras.object_utils import world_to_camera_view
    previous_scene = bpy.context.window.scene
    bpy.context.window.scene = scene
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    points, objects = [], []
    for obj in sorted(scene.objects, key=lambda item: item.name):
        if obj.hide_render or obj.type not in {'MESH', 'FONT'}:
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        try:
            vertices = [evaluated.matrix_world @ vertex.co for vertex in mesh.vertices]
            if not vertices:
                continue
            points.extend(vertices)
            objects.append({'object': obj.name, 'type': obj.type,
                            'evaluated_vertices': len(vertices),
                            'world_bounds': [[min(p[axis] for p in vertices) for axis in range(3)],
                                             [max(p[axis] for p in vertices) for axis in range(3)]]})
        finally:
            evaluated.to_mesh_clear()
    if not points:
        raise ValueError('No evaluated trees or labels in ' + scene.name)
    camera = scene.camera
    if camera is None:
        raise ValueError('Missing TrunkLab camera in ' + scene.name)
    direction = Vector((0., 1., -.13)).normalized()
    rotation = direction.to_track_quat('-Z', 'Y')
    right, up, back = [rotation @ Vector(basis)
                       for basis in ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.))]
    projected = [[point.dot(basis) for point in points] for basis in (right, up, back)]
    limits = [(min(values), max(values)) for values in projected]
    extent = [high - low for low, high in limits]
    target = sum((basis * ((low + high) * .5)
                  for basis, (low, high) in zip((right, up, back), limits)), Vector())
    render = scene.render
    aspect = ((render.resolution_x * render.pixel_aspect_x) /
              (render.resolution_y * render.pixel_aspect_y))
    width = max(extent[0], extent[1] * aspect, .01) * padding
    distance = max(max(extent) * 2., 10.)
    camera.data.type = 'ORTHO'
    camera.data.sensor_fit = 'HORIZONTAL'
    camera.data.ortho_scale = width
    camera.data.clip_start = .01
    camera.data.clip_end = distance + extent[2] * 3. + 10.
    camera.location = target + back * distance
    camera.rotation_euler = rotation.to_euler()
    bpy.context.view_layer.update()
    ndc = [world_to_camera_view(scene, camera, point) for point in points]
    result = {'scene': scene.name, 'objects': objects, 'padding': padding,
              'sensor_fit': 'HORIZONTAL', 'aspect': aspect,
              'projected_bounds': limits, 'ortho_scale_horizontal': width,
              'ndc_bounds': [[min(point[axis] for point in ndc) for axis in range(3)],
                             [max(point[axis] for point in ndc) for axis in range(3)]]}
    if any(result['ndc_bounds'][0][axis] < -.00001 or
           result['ndc_bounds'][1][axis] > 1.00001 for axis in (0, 1)):
        raise RuntimeError('TrunkLab framing still clips evaluated geometry: ' + scene.name)
    bpy.context.window.scene = previous_scene
    return result


def trunk_lab(key, source, recipe):
    """Six editable native seed variants, with unchanged lower-layer seeds."""
    scene = bpy.data.scenes.new('PG_' + key + '_TrunkLab')
    height = recipe['height']
    bounds = recipe['studio']['bounds']
    spacing = max(bounds[1][0] - bounds[0][0], bounds[1][1] - bounds[0][1], height * .6) * 1.45
    records = []
    for index, seed in enumerate((7, 19, 37, 53, 71, 101)):
        obj = source.copy()
        obj.name = 'PG_' + key + '_TrunkSeed_' + str(seed)
        obj.location.x = (index - 2.5) * spacing
        scene.collection.objects.link(obj)
        assign_parameters(obj.modifiers['Growth Tree'], {'Trunk Form': 'Auto', 'Trunk Seed': seed, 'Trunk Variation': .8}, defaults=False)
        data = bpy.data.curves.new(obj.name + '_Label', 'FONT')
        data.body, data.align_x, data.size = 'Seed ' + str(seed), 'CENTER', height * .065
        label = bpy.data.objects.new(data.name, data)
        label.location = (obj.location.x, -.15, -height * .13)
        label.rotation_euler.x = math.pi * .5
        scene.collection.objects.link(label)
        records.append({'object': obj.name, 'seed': seed, 'variation': .8})
    low, high = (-spacing * 3.1, -height * .6, -height * .25), (spacing * 3.1, height * .6, height * 1.4)
    studio(scene, low, high)
    scene.render.resolution_x, scene.render.resolution_y = 2880, 600
    frame_trunk_lab(scene)
    return {'scene': scene.name, 'variants': records, 'lower_layer_seeds': {'Branch Seed': 7, 'Foliage Seed': 7}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError('Fresh factory background only')
    output = (PROJECT_ROOT / args.output).resolve()
    recovery, receipt = output.parent / 'recovery' / output.name, output.with_suffix('.build.json')
    if (not output.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/candidates')
            or output.suffix != '.blend' or any(p.exists() for p in (output, recovery, receipt))):
        raise ValueError('Use fresh plant candidate/recovery/receipt paths')
    source, personal, previous = PROJECT_ROOT / REFERENCE, PROJECT_ROOT / SOURCE_REL, PROJECT_ROOT / PREVIOUS
    growth_baseline = PROJECT_ROOT / GROWTH_BASELINE
    for path, expected in [(source, REFERENCE_SHA), (personal, SOURCE_SHA), (previous, PREVIOUS_SHA), (growth_baseline, GROWTH_BASELINE_SHA)]:
        if sha(path) != expected:
            raise RuntimeError('Protected source changed: ' + str(path))
    reports = {path: json.loads((PROJECT_ROOT / path).read_text(encoding='utf-8')) for path in (WOOD_REPORT, WOOD_INPUT, LEAF_REPORT)}
    if any(row['source_sha256'] != REFERENCE_SHA for row in reports.values()):
        raise RuntimeError('Measurement reference identity mismatch')
    wood_records, wood_inputs, leaf_records = [{row['key']: row for row in reports[path]['assets']} for path in (WOOD_REPORT, WOOD_INPUT, LEAF_REPORT)]
    with bpy.data.libraries.load(str(source), link=False) as (available, loaded):
        loaded.scenes = ['PCGR_' + key for key in KEYS]
        loaded.texts = ['PCGR_Registry.json']
    accepted = json.loads(bpy.data.texts['PCGR_Registry.json'].as_string())
    rows = {r['key']: r for r in accepted['assets']}
    with bpy.data.libraries.load(str(personal), link=False) as (available, loaded):
        loaded.node_groups = ['Smooth Normal']
    original = loaded.node_groups[0]
    smooth = original.copy()
    smooth.name, smooth.use_fake_user = 'PGR_Smooth_Normal_User', True
    recipes = {}
    for key in KEYS:
        row = rows[key]
        source_scene = bpy.data.scenes[row['scene']]
        bpy.context.window.scene = source_scene
        bpy.context.view_layer.update()
        source_leaf, source_wood = bpy.data.objects[row['foliage']], bpy.data.objects[row['wood']]
        leaf_matrix, wood_matrix = source_leaf.matrix_world.copy(), source_wood.matrix_world.copy()
        mesh, recipe = prepare_wood(wood_records[key], source_vertices=wood_inputs[key]['vertices'])
        to_local = Matrix.Translation(-Vector(recipe['root_origin_world']))
        images = [n.image for n in source_leaf.active_material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
        image = next(im for im in images if im.name.split('.')[0] == row['atlas']['name'].split('.')[0])
        leaf, bark = leaf_material(key, image), bark_material(key)
        hosts, prototypes, leaf_metadata = prepare_foliage(leaf_records[key], recipe, leaf, leaf_to_local=to_local @ leaf_matrix)
        semantic = enrich_recipe(recipe, mesh, hosts, leaf_metadata)
        recipe['trunk_forms'] = policy_metadata(recipe)
        prepare_nursery(hosts, recipe, leaf_metadata, leaf_records[key])
        scene = bpy.data.scenes.new('PG_' + key)
        obj = bpy.data.objects.new('PG_' + key, mesh)
        scene.collection.objects.link(obj)
        modifier = obj.modifiers.new('Growth Tree', 'NODES')
        modifier.node_group = tree_group(key, recipe, hosts, prototypes, smooth, leaf, bark)
        assign_parameters(modifier, {})
        reference_scene = bpy.data.scenes.new('PG_' + key + '_Reference')
        ref_leaf = display_reference(source_leaf, reference_scene, to_local, leaf, key, True)
        ref_wood = display_reference(source_wood, reference_scene, to_local, bark, key)
        vertices = [to_local @ matrix @ vertex.co for src, matrix in [(source_leaf, leaf_matrix), (source_wood, wood_matrix)] for vertex in src.data.vertices]
        low = [min(p[a] for p in vertices) for a in range(3)]
        high = [max(p[a] for p in vertices) for a in range(3)]
        recipe.update(key=key, object=obj.name, scene=scene.name, group=modifier.node_group.name,
                      modifier=modifier.name, source_record=row,
                      source_to_local=[list(r) for r in to_local],
                      source_leaf_to_local=[list(r) for r in to_local @ leaf_matrix],
                      defaults=parameters(modifier), foliage=leaf_metadata,
                      hosts_object=hosts.name, family_objects=[o.name for o in prototypes],
                      reference_scene=reference_scene.name,
                      reference_objects=[ref_wood.name, ref_leaf.name], studio=studio(scene, low, high))
        studio(reference_scene, low, high)
        source_scene.name = 'PG_Source_' + key
        bpy.context.window.scene = scene
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.context.view_layer.update()
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        result = evaluated.to_mesh()
        recipe['build_evaluated_vertices'], recipe['build_evaluated_polygons'] = len(result.vertices), len(result.polygons)
        evaluated.to_mesh_clear()
        if not recipe['build_evaluated_vertices']:
            raise RuntimeError('Empty generated tree ' + key)
        recipes[key] = recipe
        recipe['trunk_lab'] = trunk_lab(key, obj, recipe)
        print('__PGR_TREE__ ' + key + ' clusters=' + str(semantic['crown_cluster_count']) + ' verts=' + str(recipe['build_evaluated_vertices']), flush=True)
    registry = {'schema': 'pcg-plants.growth.v1', 'source': str(source), 'source_sha256': REFERENCE_SHA,
                'previous_candidate': str(previous), 'previous_candidate_sha256': PREVIOUS_SHA,
                'growth_baseline': str(growth_baseline), 'growth_baseline_sha256': GROWTH_BASELINE_SHA,
                'personal_source': {'path': SOURCE_REL, 'sha256': SOURCE_SHA},
                'measurements': {path: sha(PROJECT_ROOT / path) for path in reports},
                'recipes': recipes, 'smooth_group': smooth.name,
                'smooth_signature_source': tree_signature(original), 'smooth_signature_copy': tree_signature(smooth),
                'structure_views': list(STRUCTURE_VIEWS), 'debug_views': list(VIEWS),
                'trunk_forms': list(TRUNK_FORMS),
                'blender': bpy.app.version_string,
                'limits': ['Growth is relative development within measured capacity, not calibrated years or a simulation of old-age decline.',
                           'Axes retain source topology capacity; density/age enables or prunes existing branches. No new branch topology is inserted.',
                           'Semantic leader paths and same-axis crown clusters are inferred asset recipes, not botanical measurements.',
                           'Temporary juvenile-tip foliage uses four small coherent card sets and vanishes before reference maturity.',
                           'Leaf hosts form progressively on existing growing shoots and migrate to their measured mature attachments.',
                           'UV seam groups stay indivisible; source atlas B opacity and uniform leaf albedo are retained.']}
    bpy.data.texts.new('PGR_Registry.json').write(json.dumps(registry, ensure_ascii=False, indent=2))
    bpy.data.texts.new('PGR_README').write(
        'THREE-LAYER RANDOM + RELATIVE GROWTH\nPG_<key> scenes, select same-name object > Growth Tree modifier.\n'
        'Growth: 0..1 development, 1 accepted reference maturity. No calibrated years.\n'
        'Trunk / Branch / Foliage Seed each have Variation strength. Default strength 0 restores the measured reference.\n'
        'Trunk Form: Auto / Reference / Upright / Swept / S-Curve / Low Fork / High Fork. Shape families also change primary-fork placement and trunk proportions.\n'
        'PG_<key>_TrunkLab: six editable Auto trunk seeds at strength .8, lower-layer seeds fixed.\n'
        'Trunk bends and tapers; Branch changes 3D angles/length/anchor/thickness; Foliage distributes semantic crown groups.\n'
        'Branch Density prunes descendants consistently. Foliage Density selects whole crown groups.\n'
        'Structure View: All / Trunk / Boughs / Twigs / Foliage / Crown Groups. Independent Debug View keeps original leaf diagnostics.\n'
        'Personal Smooth Normal unchanged and optional. Uniform leaf albedo and packed reference B opacity.\n'
        'Young leader-tip leaves are explicit temporary small card sets; none survive at Growth 1.\n'
        'Fixed measured branch capacity; no age decline, wind, LOD or engine-performance claim.\n')
    bpy.context.window.scene = bpy.data.scenes['PG_Mondstadt']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.shading.type = 'MATERIAL'
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
            elif area.type == 'PROPERTIES':
                area.spaces.active.context = 'MODIFIER'
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    recovery.parent.mkdir(exist_ok=True)
    shutil.copy2(output, recovery)
    if sha(recovery) != sha(output):
        raise RuntimeError('Recovery identity mismatch')
    for path, expected in [(source, REFERENCE_SHA), (personal, SOURCE_SHA), (previous, PREVIOUS_SHA), (growth_baseline, GROWTH_BASELINE_SHA)]:
        if sha(path) != expected:
            raise RuntimeError('Protected source changed')
    modules = ('build_growth.py', 'growth_recipe.py', 'growth_native_wood.py', 'growth_native_foliage.py',
               'reverse_native_wood.py', 'reverse_native_foliage.py', 'build_reverse.py', 'trunk_forms.py')
    receipt.write_text(json.dumps({'candidate': str(output), 'sha256': sha(output), 'recovery': str(recovery),
                                   'protected_unchanged': True,
                                   'scripts': {name: sha(Path(__file__).with_name(name)) for name in modules}}, indent=2), encoding='utf-8')
    print('__PGR_BUILT__ ' + str(output), flush=True)


if __name__ == '__main__':
    main()
