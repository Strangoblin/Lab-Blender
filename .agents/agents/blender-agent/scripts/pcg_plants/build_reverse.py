"""Native reverse recipes from the four accepted restored reference trees.

Read-only source import; writes a fresh candidate and independent recovery.
The measured layout is the default. Variation is explicitly opt-in.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.build import Graph, SOURCE_REL, SOURCE_SHA
from pcg_plants.restore_reference import LEAF_COLORS
from pcg_plants.reverse_native_wood import prepare_wood, build_wood
from pcg_plants.reverse_native_foliage import prepare_foliage, build_foliage

REFERENCE = 'Data/261018-PCG-Plants/candidates/reference-restoration-v1/RARA-Reference-v2.blend'
REFERENCE_SHA = '3101e993c4d2e0d1c025373d2a6cd14b46f6d392f53cba6b78f91936562facbb'
WOOD_REPORT = 'Data/261018-PCG-Plants/reports/reverse-assets-v1/wood-recovery-v5.json'
WOOD_INPUT = 'Data/261018-PCG-Plants/reports/reverse-assets-v1/wood-input-v3.json'
LEAF_REPORT = 'Data/261018-PCG-Plants/reports/reverse-foliage-v1/components-v5.json'
KEYS = ('Mondstadt', 'Fontaine_Pine', 'Ginkgo', 'Chenyu_B')
VIEWS = ('Shaded', 'Flat Color', 'Silhouette', 'Normals', 'Carrier')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def leaf_material(key, image):
    """Same uniform albedo/opacity contract as the accepted Asset display."""
    mat = bpy.data.materials.new('PCR_' + key + '_Foliage')
    mat.use_nodes = True
    mat.surface_render_method = 'DITHERED'
    mat.use_backface_culling = False
    n, l = mat.node_tree.nodes, mat.node_tree.links
    count = 0

    def node(kind, label):
        nonlocal count
        obj = n.new(kind)
        obj.label = label
        obj.location = ((count % 6) * 210, -(count // 6) * 220)
        count += 1
        return obj

    def put(socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            l.new(value, socket)
        else:
            socket.default_value = value

    def attr(name, output='Fac'):
        obj = node('ShaderNodeAttribute', name)
        obj.attribute_name = name
        return obj.outputs[output]

    def math(operation, a, b):
        obj = node('ShaderNodeMath', operation)
        obj.operation = operation
        put(obj.inputs[0], a)
        put(obj.inputs[1], b)
        return obj.outputs[0]

    def mix(a, b, factor):
        obj = node('ShaderNodeMixRGB', 'Leaf observation color')
        put(obj.inputs[0], factor)
        put(obj.inputs[1], a)
        put(obj.inputs[2], b)
        return obj.outputs[0]

    uv = node('ShaderNodeUVMap', 'Explicit render UV: uv_0 (Ginkgo editor layer is empty)')
    uv.uv_map = 'uv_0'
    tex = node('ShaderNodeTexImage', 'Accepted packed reference atlas; B is opacity')
    tex.image = image
    tex.interpolation = 'Linear'
    l.new(uv.outputs['UV'], tex.inputs['Vector'])
    split = node('ShaderNodeSeparateColor', 'Reference RGB mask contract')
    l.new(tex.outputs['Color'], split.inputs['Color'])
    normal = node('ShaderNodeVectorTransform', 'Measured/transformed proxy normal OBJECT to WORLD')
    normal.vector_type, normal.convert_from, normal.convert_to = 'NORMAL', 'OBJECT', 'WORLD'
    put(normal.inputs['Vector'], attr('Normal', 'Vector'))
    encoded = node('ShaderNodeVectorMath', 'Normal observation')
    encoded.operation = 'MULTIPLY_ADD'
    put(encoded.inputs[0], normal.outputs['Vector'])
    put(encoded.inputs[1], (.5, .5, .5))
    put(encoded.inputs[2], (.5, .5, .5))
    color, debug = attr('pcr_leaf_color', 'Color'), attr('pcr_debug')
    carrier = math('COMPARE', debug, 4.)
    observation = mix(color, (0, 0, 0, 1), math('COMPARE', debug, 2.))
    observation = mix(observation, encoded.outputs['Vector'], math('COMPARE', debug, 3.))
    observation = mix(observation, (.42, .42, .42, 1), carrier)
    diffuse = node('ShaderNodeBsdfDiffuse', 'One constant leaf albedo, separate lighting')
    put(diffuse.inputs['Color'], color)
    put(diffuse.inputs['Normal'], normal.outputs['Vector'])
    emission = node('ShaderNodeEmission', 'Independent foliage diagnostic')
    put(emission.inputs['Color'], observation)
    display = node('ShaderNodeMixShader', 'Shaded or observation')
    put(display.inputs[0], math('GREATER_THAN', debug, .5))
    l.new(diffuse.outputs[0], display.inputs[1])
    l.new(emission.outputs[0], display.inputs[2])
    transparent = node('ShaderNodeBsdfTransparent', 'Reference B opacity')
    mask = node('ShaderNodeMixShader', 'Masked leaf surface')
    put(mask.inputs[0], math('MAXIMUM', split.outputs['Blue'], carrier))
    l.new(transparent.outputs[0], mask.inputs[1])
    l.new(display.outputs[0], mask.inputs[2])
    l.new(mask.outputs[0], n.get('Material Output').inputs['Surface'])
    mat['albedo_contract'] = 'Uniform pcr_leaf_color; no seed tint'
    mat['opacity_contract'] = 'Packed accepted atlas B, explicit uv_0; Image Alpha is not the mask'
    return mat


def bark_material(key):
    mat = bpy.data.materials.new('PCR_' + key + '_Bark_Clay')
    mat.use_nodes = True
    node = mat.node_tree.nodes['Principled BSDF']
    node.inputs['Base Color'].default_value = (.18, .105, .055, 1)
    node.inputs['Roughness'].default_value = .95
    return mat


def tree_group(key, recipe, hosts, prototypes, smooth, leaf, bark):
    g = Graph('PCR_Tree_' + key)
    g.tree.is_modifier = True
    g.tree.description = 'Measured branch hierarchy and leaf-family assembly. Opt-in variations; no Python evaluation handler.'
    g.input('Geometry', 'NodeSocketGeometry')
    for name, default, lo, hi in (
        ('Height Scale', 1., .3, 2.), ('Width Scale', 1., .3, 2.),
        ('Trunk Scale', 1., .25, 2.), ('Source Profile', 1., 0., 1.),
        ('Structure Variation', 0., 0., 1.),
        ('Structure Seed', 7, 0, 1000000), ('Foliage Variation', 0., 0., 1.),
        ('Foliage Seed', 7, 0, 1000000), ('Foliage Density', 1., 0., 1.),
        ('Foliage Scale', 1., .25, 2.), ('Source Shape', 1., 0., 1.),
        ('Smooth Normal', False, None, None), ('Normal Scale', 2., .5, 4.),
        ('Show Foliage', True, None, None)):
        kind = 'NodeSocketBool' if isinstance(default, bool) else 'NodeSocketInt' if isinstance(default, int) else 'NodeSocketFloat'
        g.input(name, kind, default, lo, hi)
    debug_socket = g.input('Debug View', 'NodeSocketMenu', description='Independent foliage observation. Geometry is unchanged.')
    g.input('Leaf Color', 'NodeSocketColor', LEAF_COLORS[key])
    for name in ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts', 'Family Instances'):
        g.output(name)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    menu = g.node('GeometryNodeMenuSwitch', 'Independent foliage debug port', data_type='INT')
    menu.enum_definition.enum_items.clear()
    for index, name in enumerate(VIEWS):
        menu.enum_definition.enum_items.new(name)
    g.put(menu.inputs['Menu'], inp.outputs['Debug View'])
    for index, name in enumerate(VIEWS):
        menu.inputs[name].default_value = index
    debug_socket.default_value = 'Shaded'
    curves, wood = build_wood(g, inp, recipe, bark)
    leaves = build_foliage(g, inp, hosts, prototypes, recipe, smooth, leaf, debug=menu.outputs[0])
    g.put(out.inputs['Skeleton Curves'], curves)
    g.put(out.inputs['Stems'], wood)
    for name in ('Foliage', 'Hosts', 'Family Instances'):
        g.put(out.inputs[name], leaves[name])
    join = g.node('GeometryNodeJoinGeometry', 'Generated wood and assembled leaf families')
    g.put(join.inputs['Geometry'], wood)
    g.put(join.inputs['Geometry'], g.switch(inp.outputs['Show Foliage'], None, leaves['Foliage']))
    g.put(out.inputs['Geometry'], join.outputs['Geometry'])
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.socket_type != 'NodeSocketGeometry':
            socket.force_non_field = True
    return g.tree


def display_reference(source, scene, to_local, material, key, foliage=False):
    obj = bpy.data.objects.new('PCR_REF_' + key + ('_Foliage' if foliage else '_Wood'), source.data)
    obj.matrix_world = to_local @ source.matrix_world
    scene.collection.objects.link(obj)
    obj.material_slots[0].link = 'OBJECT'
    obj.material_slots[0].material = material
    if foliage:
        g = Graph('PCR_Reference_Display_' + key)
        g.tree.is_modifier = True
        g.input('Geometry', 'NodeSocketGeometry')
        g.output('Geometry')
        inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
        geo = g.store(inp.outputs['Geometry'], 'Normal', g.attr('法线', 'FLOAT_VECTOR'), 'FLOAT_VECTOR')
        geo = g.store(geo, 'pcr_leaf_color', LEAF_COLORS[key], 'FLOAT_COLOR')
        geo = g.store(geo, 'pcr_debug', 0.)
        g.put(out.inputs['Geometry'], geo)
        obj.modifiers.new('Reference Display Only', 'NODES').node_group = g.tree
    return obj


def studio(scene, low, high):
    world = bpy.data.worlds.get('PCR_Studio_World') or bpy.data.worlds.new('PCR_Studio_World')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.32, .40, .52, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .5
    scene.world = world
    low, high = Vector(low), Vector(high)
    center = (low + high) * .5
    span = max(high.z - low.z, high.x - low.x, high.y - low.y)
    for name, direction, energy in [('Key', (-1, -2, 2), 1500), ('Fill', (2, -1, 1), 850), ('Rim', (0, 2, 2), 1000)]:
        data = bpy.data.lights.new(scene.name + '_' + name, 'AREA')
        data.energy, data.size = energy * (span / 7) ** 2, span
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = center + Vector(direction) * span
        obj.rotation_euler = (center - obj.location).to_track_quat('-Z', 'Y').to_euler()
    cameras = []
    for label, direction in [('Front', (1, -2, .36)), ('Back', (-1, 2, .36)), ('Side', (2, 1, .36)), ('Top', (.01, -.01, 2))]:
        data = bpy.data.cameras.new(scene.name + '_' + label)
        data.type, data.ortho_scale = 'ORTHO', span * 1.2
        obj = bpy.data.objects.new(data.name, data)
        obj.location = center + Vector(direction).normalized() * span * 3
        obj.rotation_euler = (center - obj.location).to_track_quat('-Z', 'Y').to_euler()
        scene.collection.objects.link(obj)
        cameras.append(obj.name)
        if label == 'Front':
            scene.camera = obj
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 16
    scene.render.resolution_x = scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    scene.render.image_settings.file_format = 'PNG'
    scene.view_settings.view_transform = 'AgX'
    return {'bounds': [list(low), list(high)], 'cameras': cameras}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError('Fresh factory background process only')
    output = (PROJECT_ROOT / args.output).resolve()
    boundary = (PROJECT_ROOT / 'Data/261018-PCG-Plants/candidates').resolve()
    recovery, receipt = output.parent / 'recovery' / output.name, output.with_suffix('.build.json')
    if not output.is_relative_to(boundary) or output.suffix != '.blend' or any(p.exists() for p in (output, recovery, receipt)):
        raise ValueError('Use fresh candidate, recovery and receipt paths')
    source, personal = PROJECT_ROOT / REFERENCE, PROJECT_ROOT / SOURCE_REL
    if sha(source) != REFERENCE_SHA or sha(personal) != SOURCE_SHA:
        raise ValueError('Protected source identity changed')
    wood_data = json.loads((PROJECT_ROOT / WOOD_REPORT).read_text(encoding='utf-8'))
    wood_input = json.loads((PROJECT_ROOT / WOOD_INPUT).read_text(encoding='utf-8'))
    leaf_data = json.loads((PROJECT_ROOT / LEAF_REPORT).read_text(encoding='utf-8'))
    woods = {r['key']: r for r in wood_data['assets']}
    wood_inputs = {r['key']: r for r in wood_input['assets']}
    leaves = {r['key']: r for r in leaf_data['assets']}
    with bpy.data.libraries.load(str(source), link=False) as (available, loaded):
        loaded.scenes = ['PCGR_' + key for key in KEYS]
        loaded.texts = ['PCGR_Registry.json']
    accepted = json.loads(bpy.data.texts['PCGR_Registry.json'].as_string())
    rows = {r['key']: r for r in accepted['assets']}
    with bpy.data.libraries.load(str(personal), link=False) as (available, loaded):
        loaded.node_groups = ['Smooth Normal']
    original = loaded.node_groups[0]
    smooth = original.copy()
    smooth.name = 'PCR_Smooth_Normal_User'
    smooth.use_fake_user = True
    if tree_signature(original) != tree_signature(smooth):
        raise RuntimeError('Personal Smooth Normal clone changed')
    recipes = {}
    for key in KEYS:
        row = rows[key]
        source_scene = bpy.data.scenes[row['scene']]
        bpy.context.window.scene = source_scene
        bpy.context.view_layer.update()
        source_leaf, source_wood = bpy.data.objects[row['foliage']], bpy.data.objects[row['wood']]
        # Activate each scene before reading matrix_world: inactive-scene caches
        # in the accepted file are not valid transform measurements.
        leaf_matrix, wood_matrix = source_leaf.matrix_world.copy(), source_wood.matrix_world.copy()
        if (leaf_matrix.translation - source_leaf.matrix_basis.translation).length > 1e-5:
            raise RuntimeError('Unresolved source transform')
        mesh, recipe = prepare_wood(woods[key], source_vertices=wood_inputs[key]['vertices'])
        origin = Vector(recipe['root_origin_world'])
        to_local = Matrix.Translation(-origin)
        image_nodes = [n for n in source_leaf.active_material.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]
        image = next(n.image for n in image_nodes if n.image.name.split('.')[0] == row['atlas']['name'].split('.')[0])
        leaf, bark = leaf_material(key, image), bark_material(key)
        hosts, prototypes, leaf_metadata = prepare_foliage(leaves[key], recipe, leaf, leaf_to_local=to_local @ leaf_matrix)
        scene = bpy.data.scenes.new('PCR_' + key)
        obj = bpy.data.objects.new('PCR_' + key, mesh)
        scene.collection.objects.link(obj)
        group = tree_group(key, recipe, hosts, prototypes, smooth, leaf, bark)
        modifier = obj.modifiers.new('Reverse Tree', 'NODES')
        modifier.node_group = group
        assign_parameters(modifier, {})
        reference_scene = bpy.data.scenes.new('PCR_' + key + '_Reference')
        ref_leaf = display_reference(source_leaf, reference_scene, to_local, leaf, key, True)
        ref_wood = display_reference(source_wood, reference_scene, to_local, bark, key)
        vertices = [to_local @ matrix @ v.co for src, matrix in [(source_leaf, leaf_matrix), (source_wood, wood_matrix)] for v in src.data.vertices]
        low = [min(v[a] for v in vertices) for a in range(3)]
        high = [max(v[a] for v in vertices) for a in range(3)]
        recipe.update({'key': key, 'object': obj.name, 'scene': scene.name, 'group': group.name,
                       'modifier': modifier.name, 'source_record': row,
                       'source_to_local': [list(r) for r in to_local],
                       'source_leaf_to_local': [list(r) for r in to_local @ leaf_matrix],
                       'source_wood_to_local': [list(r) for r in to_local @ wood_matrix],
                       'defaults': parameters(modifier), 'foliage': leaf_metadata,
                       'hosts_object': hosts.name, 'family_objects': [o.name for o in prototypes],
                       'reference_scene': reference_scene.name,
                       'reference_objects': [ref_wood.name, ref_leaf.name],
                       'studio': studio(scene, low, high)})
        studio(reference_scene, low, high)
        source_scene.name = 'PCR_Source_' + key
        bpy.context.window.scene = scene
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.context.view_layer.update()
        evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
        result = evaluated.to_mesh()
        recipe['build_evaluated_vertices'] = len(result.vertices)
        recipe['build_evaluated_polygons'] = len(result.polygons)
        evaluated.to_mesh_clear()
        if recipe['build_evaluated_vertices'] == 0:
            raise RuntimeError('Empty generated tree: ' + key)
        recipes[key] = recipe
        print('__PCR_TREE__ ' + key + ' axes=' + str(len(recipe['axes'])) + ' vertices=' + str(recipe['build_evaluated_vertices']), flush=True)
    registry = {'schema': 'pcg-plants.reverse-assets.v1', 'source': str(source),
                'source_sha256': REFERENCE_SHA, 'recipes': recipes,
                'measurements': {path: sha(PROJECT_ROOT / path) for path in (WOOD_INPUT, WOOD_REPORT, LEAF_REPORT)},
                'smooth_group': smooth.name, 'smooth_signature_source': tree_signature(original),
                'smooth_signature_copy': tree_signature(smooth),
                'personal_source': {'path': SOURCE_REL, 'sha256': SOURCE_SHA},
                'debug_views': list(VIEWS), 'blender': bpy.app.version_string,
                'limits': ['Fixed measured topology and finite leaf component capacity. Seeds vary hierarchical branch frames and shared foliage groups.',
                           'Measured source leaf shapes and packed reference atlases are reused as reverse-study data; no new atlas is generated here.',
                           'Wood uses measured curves and sampled source section profiles with newly generated ring topology; source junction topology and wood UV are approximate.',
                           'Disconnected source branch roots retain measured offsets; inferred parent links do not prove botanical ancestry.',
                           'Family Instances output precedes per-component affine/residual deformation. Final foliage realizes bounded leaf cards.',
                           'No tree age, wind, LOD, engine export or performance approval in this stage.']}
    bpy.data.texts.new('PCR_Registry.json').write(json.dumps(registry, ensure_ascii=False, indent=2))
    bpy.data.texts.new('PCR_README').write(
        'REVERSE TREE RECIPES\nPCR_<key>: generated trees. PCR_<key>_Reference: normalized accepted source, matching cameras/lighting.\n'
        'Select PCR_<key> > Reverse Tree modifier. Default is measured structure. Both Variation controls default to zero.\n'
        'Use Structure Variation before changing Structure Seed; use Foliage Variation before Foliage Seed.\n'
        'Show Foliage reveals generated wood. Debug View affects foliage only: Shaded / Flat Color / Silhouette / Normals / Carrier.\n'
        'Source Shape blends shared leaf family to measured per-card shape; default 1. Reference atlases retain B-opacity and uv_0.\n'
        'Source Profile blends circular wood sections to measured section samples; default 1. Wood ring topology is newly generated.\n'
        'Smooth Normal is the unchanged personal GeoTree group, opt-in; default source proxy normals.\n'
        'Source scenes retained for inspection only. No complete source tree mesh is used as a generator prototype.\n'
        'Wood centerline/radius reconstruction is approximate. Tree age and procedural atlas refinement remain subsequent work.\n')
    bpy.context.window.scene = bpy.data.scenes['PCR_Mondstadt']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.shading.type = 'MATERIAL'
                area.spaces.active.shading.use_scene_world = True
                area.spaces.active.shading.use_scene_lights = True
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
            elif area.type == 'PROPERTIES':
                area.spaces.active.context = 'MODIFIER'
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    recovery.parent.mkdir(exist_ok=True)
    shutil.copy2(output, recovery)
    if sha(output) != sha(recovery) or sha(source) != REFERENCE_SHA or sha(personal) != SOURCE_SHA:
        raise RuntimeError('Recovery or protected source identity failed')
    receipt.write_text(json.dumps({'schema': registry['schema'], 'candidate': str(output), 'sha256': sha(output),
                                   'recovery': str(recovery), 'sources_unchanged': True,
                                   'scripts': {p.name: sha(p) for p in [Path(__file__), Path(__file__).with_name('reverse_native_wood.py'), Path(__file__).with_name('reverse_native_foliage.py')]}}, indent=2), encoding='utf-8')
    print('__PCR_BUILT__ ' + str(output), flush=True)


if __name__ == '__main__':
    main()
