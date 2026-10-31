"""Restore existing RARA tree assets for observation before developing generators.

Append the supplied author file read-only. New review scenes keep exact source
meshes, UVs, transforms, packed images and native shaders. A leaf-only diagnostic
menu can reveal flat colour, opacity silhouette, proxy normals and raw carriers.
No leaf texture generation, scattering, remeshing or species claim is involved.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters
from pcg.core.signatures import tree_signature
from pcg_plants.build import Graph

SOURCE_SHA = '9913811ccea08cb641630564d8d8443bce4057963fb29db89ef10cf26ff6680a'
SOURCE_AUDIT = 'Data/261018-PCG-Plants/reports/foliage-cluster-research-20261018/rara-tree-audit.json'
ASSETS = [('Mondstadt', '蒙德树01', '蒙德树01.001'),
          ('Fontaine_Pine', '枫丹松树01.001', '枫丹松树01'),
          ('Ginkgo', '归离原A银杏树叶', '归离原A银杏树干'),
          ('Chenyu_B', '沉玉谷B树叶', '沉玉谷B树干')]
VIEWS = ['Asset', 'Original Shader', 'Flat Color', 'Silhouette', 'Normals', 'Carrier']
LEAF_COLORS = {'Mondstadt': (.0622, .2489, .0918, 1.),
               'Fontaine_Pine': (.04, .16, .075, 1.),
               'Ginkgo': (.785, .641, 0., 1.), 'Chenyu_B': (.20, .42, .065, 1.)}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def packed_record(image):
    packed = image.packed_file
    return {'name': image.name, 'width': image.size[0], 'height': image.size[1],
            'packed': packed is not None,
            'sha256': hashlib.sha256(bytes(packed.data)).hexdigest() if packed else None}


def debug_material(source, label):
    """Clone native material, wrap Surface; Reference path keeps original shader."""
    material = source.copy()
    material.name = 'PCGR_' + label + '_Foliage'
    nodes, links = material.node_tree.nodes, material.node_tree.links
    output = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    original_surface = output.inputs['Surface'].links[0].from_socket
    native_group = next(n for n in nodes if n.type == 'GROUP' and n.inputs.get('贴图'))
    image_input = native_group.inputs['贴图']
    if len(image_input.links) != 1:
        raise ValueError('Expected exactly one native atlas link')
    texture_color = image_input.links[0].from_socket
    texture_node = image_input.links[0].from_node
    if texture_node.type != 'TEX_IMAGE':
        raise ValueError('Expected direct existing atlas Image Texture')
    leaf_color = LEAF_COLORS[label]
    start_x = max(n.location.x for n in nodes) + 500
    counter = 0

    def node(kind, label=''):
        nonlocal counter
        n = nodes.new(kind)
        n.label = 'PCGR ' + label
        n.location = (start_x + (counter % 5) * 190, -(counter // 5) * 230)
        counter += 1
        return n

    def put(socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
        else:
            socket.default_value = value

    def math(op, a, b):
        n = node('ShaderNodeMath', op)
        n.operation = op
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def mix(a, b, factor):
        n = node('ShaderNodeMixRGB', 'debug colour')
        put(n.inputs[0], factor)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def attr(name):
        n = node('ShaderNodeAttribute', name)
        n.attribute_name = name
        return n

    debug = attr('pcgr_debug').outputs['Fac']
    separate = node('ShaderNodeSeparateColor', 'native B opacity, not Image Alpha')
    links.new(texture_color, separate.inputs['Color'])
    # Keep the reference image colour space and native wind/UV chain unchanged.
    opacity = separate.outputs['Blue']
    geometry = node('ShaderNodeNewGeometry', 'geometric normal')
    normal_attr = attr('法线')
    # Static supplied assets use identity orientation; source attribute retains
    # its original convention. This diagnostic does not claim export normals.
    transform = node('ShaderNodeVectorTransform', 'source proxy OBJECT to WORLD')
    transform.vector_type, transform.convert_from, transform.convert_to = 'NORMAL', 'OBJECT', 'WORLD'
    links.new(normal_attr.outputs['Vector'], transform.inputs['Vector'])
    normal = mix(geometry.outputs['Normal'], transform.outputs['Vector'],
                 attr('pcgr_proxy').outputs['Fac'])
    encoded = node('ShaderNodeVectorMath', 'world/reference normal visualization')
    encoded.operation = 'MULTIPLY_ADD'
    put(encoded.inputs[0], normal)
    put(encoded.inputs[1], (.5, .5, .5))
    put(encoded.inputs[2], (.5, .5, .5))
    carrier = math('COMPARE', debug, 5)
    color = attr('pcgr_leaf_color').outputs['Color']
    color = mix(color, (0, 0, 0, 1), math('COMPARE', debug, 3))
    color = mix(color, encoded.outputs['Vector'], math('COMPARE', debug, 4))
    color = mix(color, (.42, .42, .42, 1), carrier)
    emission = node('ShaderNodeEmission', 'unlit leaf diagnostic')
    put(emission.inputs['Color'], color)
    transparent = node('ShaderNodeBsdfTransparent', 'native opacity cutout')
    mask = node('ShaderNodeMixShader', 'masked debug surface')
    put(mask.inputs[0], math('MAXIMUM', opacity, carrier))
    links.new(transparent.outputs[0], mask.inputs[1])
    links.new(emission.outputs[0], mask.inputs[2])
    diffuse = node('ShaderNodeBsdfDiffuse', 'compatible uniform albedo, existing proxy normal')
    put(diffuse.inputs['Color'], attr('pcgr_leaf_color').outputs['Color'])
    put(diffuse.inputs['Normal'], normal)
    asset = node('ShaderNodeMixShader', 'explicit reference B-channel opacity')
    put(asset.inputs[0], opacity)
    links.new(transparent.outputs[0], asset.inputs[1])
    links.new(diffuse.outputs[0], asset.inputs[2])
    native_or_asset = node('ShaderNodeMixShader', 'Original Shader preserves the native Surface')
    put(native_or_asset.inputs[0], math('COMPARE', debug, 1))
    links.new(asset.outputs[0], native_or_asset.inputs[1])
    links.new(original_surface, native_or_asset.inputs[2])
    surface = node('ShaderNodeMixShader', 'separate observation views')
    put(surface.inputs[0], math('GREATER_THAN', debug, 1.5))
    links.new(native_or_asset.outputs[0], surface.inputs[1])
    links.new(mask.outputs[0], surface.inputs[2])
    links.new(surface.outputs[0], output.inputs['Surface'])
    material.surface_render_method = 'DITHERED'
    return material, leaf_color, texture_node.image


def debug_group(label, color, has_proxy):
    g = Graph('PCGR_Foliage_Debug_' + label)
    g.tree.is_modifier = True
    g.tree.description = 'Observe supplied asset first. No new carrier generation or scattering.'
    g.input('Geometry', 'NodeSocketGeometry')
    socket = g.input('Foliage Debug', 'NodeSocketMenu', description='Asset compatible display / Original Shader comparison / unlit uniform colour / leaf silhouette / normals / unmasked carrier')
    g.input('Leaf Color', 'NodeSocketColor', color, description='Uniform leaf albedo for Asset and Flat Color. Original Shader preserves author values.')
    g.input('Proxy Normal', 'NodeSocketBool', has_proxy, description='Asset and Normals views use existing source proxy normals. Original Shader parameters remain unchanged.')
    g.input('Show Foliage', 'NodeSocketBool', True)
    g.output('Geometry')
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')
    menu = g.node('GeometryNodeMenuSwitch', 'Independent foliage observation', data_type='INT')
    menu.enum_definition.enum_items.clear()
    for index, name in enumerate(VIEWS):
        menu.enum_definition.enum_items.new(name)
    g.put(menu.inputs['Menu'], inp.outputs['Foliage Debug'])
    for index, name in enumerate(VIEWS):
        menu.inputs[name].default_value = index
    socket.default_value = 'Asset'
    geometry = g.store(inp.outputs['Geometry'], 'pcgr_debug', menu.outputs[0], 'FLOAT')
    geometry = g.store(geometry, 'pcgr_leaf_color', inp.outputs['Leaf Color'], 'FLOAT_COLOR')
    geometry = g.store(geometry, 'pcgr_proxy', inp.outputs['Proxy Normal'] if has_proxy else 0, 'FLOAT')
    g.put(out.inputs['Geometry'], g.switch(inp.outputs['Show Foliage'], None, geometry))
    for s in g.tree.interface.items_tree:
        if s.item_type == 'SOCKET' and s.in_out == 'INPUT' and s.socket_type != 'NodeSocketGeometry':
            s.force_non_field = True
    return g.tree


def studio(scene, objects, source_scene):
    # Author shaders use source lighting/scene inputs. Link existing lights,
    # keep the same frame and colour management before making a new camera.
    scene.world = source_scene.world
    scene.frame_set(source_scene.frame_current)
    for key in ('view_transform', 'look', 'exposure', 'gamma'):
        setattr(scene.view_settings, key, getattr(source_scene.view_settings, key))
    for obj in source_scene.objects:
        if obj.type == 'LIGHT' and not obj.hide_render:
            scene.collection.objects.link(obj)
    corners = [obj.matrix_world @ Vector(p) for obj in objects for p in obj.bound_box]
    low = Vector(tuple(min(p[a] for p in corners) for a in range(3)))
    high = Vector(tuple(max(p[a] for p in corners) for a in range(3)))
    center = (low + high) * .5
    radius = (high - low).length
    cameras = []
    for label, direction in [('Front', (1, -2, .4)), ('Back', (-1, 2, .4)),
                             ('Side', (2, 1, .4)), ('Top', (.2, -.4, 2))]:
        data = bpy.data.cameras.new(scene.name + '_' + label)
        data.type, data.ortho_scale = 'ORTHO', radius * 1.12
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = center + Vector(direction).normalized() * radius * 3
        obj.rotation_euler = (center - obj.location).to_track_quat('-Z', 'Y').to_euler()
        cameras.append(obj)
        if label == 'Front':
            scene.camera = obj
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 32
    scene.render.resolution_x, scene.render.resolution_y = 640, 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = False
    scene.render.use_compositing = False
    scene.render.use_sequencer = False
    return {'bounds': [list(low), list(high)], 'cameras': [c.name for c in cameras],
            'source_frame': source_scene.frame_current, 'source_world': scene.world.name if scene.world else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError('Only a fresh factory background process may build this candidate')
    output = (PROJECT_ROOT / args.output).resolve()
    boundary = PROJECT_ROOT / 'Data/261018-PCG-Plants/candidates'
    recovery = output.parent / 'recovery' / output.name
    receipt = output.with_suffix('.build.json')
    if not output.is_relative_to(boundary) or output.suffix != '.blend' or any(p.exists() for p in (output, recovery, receipt)):
        raise ValueError('Output/recovery/receipt must be new paths under plant candidates')
    source = Path(json.loads((PROJECT_ROOT / SOURCE_AUDIT).read_text(encoding='utf-8'))['source'])
    if sha(source) != SOURCE_SHA:
        raise ValueError('Supplied reference file identity changed')
    with bpy.data.libraries.load(str(source), link=False) as (src, dst):
        dst.scenes = list(src.scenes)
    source_scene = next(scene for scene in dst.scenes if scene.frame_current == 480)
    source_scene.name = 'PCGR_Source_Original'
    records = []
    for key, foliage_name, wood_name in ASSETS:
        source_leaf, source_wood = bpy.data.objects[foliage_name], bpy.data.objects[wood_name]
        scene = bpy.data.scenes.new('PCGR_' + key)
        clones = []
        for tag, src_obj in [('Foliage', source_leaf), ('Wood', source_wood)]:
            obj = src_obj.copy()
            obj.name = 'PCGR_' + key + '_' + tag
            scene.collection.objects.link(obj)
            obj.hide_render, obj.hide_viewport = False, False
            clones.append(obj)
        leaf, wood = clones
        source_mat = source_leaf.active_material
        native_signature = tree_signature(source_mat.node_tree)
        mat, color, image = debug_material(source_mat, key)
        # Object-linked slots preserve the exact original shared mesh datablock.
        leaf.material_slots[0].link = 'OBJECT'
        leaf.material_slots[0].material = mat
        modifier = leaf.modifiers.new('Reference Foliage Debug', 'NODES')
        modifier.node_group = debug_group(key, color, '法线' in leaf.data.attributes)
        assign_parameters(modifier, {})
        bpy.context.window.scene = scene
        studio_record = studio(scene, clones, source_scene)
        bpy.context.view_layer.objects.active = leaf
        leaf.select_set(True)
        leaf.data.calc_loop_triangles()
        wood.data.calc_loop_triangles()
        records.append({'key': key, 'scene': scene.name, 'foliage': leaf.name, 'wood': wood.name,
                        'source_foliage': foliage_name, 'source_wood': wood_name,
                        'source_material': source_mat.name, 'source_material_signature': native_signature,
                        'review_material': mat.name, 'atlas': packed_record(image),
                        'foliage_triangles': len(leaf.data.loop_triangles), 'wood_triangles': len(wood.data.loop_triangles),
                        'shared_exact_source_meshes': True, 'normal_attribute': '法线' if '法线' in leaf.data.attributes else None,
                        'studio': studio_record})
        if tree_signature(source_mat.node_tree) != native_signature:
            raise RuntimeError('Native reference material unexpectedly changed')
    bpy.context.window.scene = bpy.data.scenes[records[0]['scene']]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.shading.type = 'MATERIAL'
                area.spaces.active.shading.use_scene_world = True
                area.spaces.active.shading.use_scene_lights = True
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
            elif area.type == 'PROPERTIES':
                area.spaces.active.context = 'MODIFIER'
    registry = {'schema': 'pcg-plants.reference-restoration.v1', 'source': str(source),
                'source_sha256': SOURCE_SHA, 'source_scene': source_scene.name, 'assets': records,
                'debug_views': VIEWS, 'default': 'Asset',
                'purpose': 'Restore and observe supplied assets before deeper PCG/atlas/cluster generator work.',
                'notes': ['Native geometry, UV, transforms, packed textures and source materials are retained.',
                          'Diagnostic views affect foliage only; wood remains the native asset.',
                          'Asset adapts only display: constant leaf albedo, source B opacity, source proxy normal and diffuse lighting.',
                          'Original Shader preserves the native shader for comparison; 5.2 migration visibly differs from the supplied 4.1 screenshots.',
                          'Flat Color is unlit uniform albedo for structure inspection.',
                          'Asset is a structural restoration with a compatible display, not pixel-equivalent original 4.1 shading.',
                          'These author samples are local research references, not newly authored species or redistribution grants.',
                          'Trees-v2 and personal GeoTree Smooth Normal are separate preserved sources and are not modified.']}
    text = bpy.data.texts.new('PCGR_Registry.json')
    text.write(json.dumps(registry, ensure_ascii=False, indent=2))
    readme = bpy.data.texts.new('PCGR_README')
    readme.write('REFERENCE RESTORATION FIRST\nFour PCGR_* scenes: Mondstadt, Fontaine_Pine, Ginkgo, Chenyu_B.\n'
                 'Select PCGR_<asset>_Foliage > Reference Foliage Debug modifier.\n'
                 'Foliage Debug: Asset / Original Shader / Flat Color / Silhouette / Normals / Carrier.\n'
                 'Asset: compatible uniform leaf colour + native B opacity + source crown normals.\n'
                 'Original Shader: unchanged native shader for migration comparison. Debug affects leaves only.\n'
                 'Use Material Preview with scene lighting, or Rendered mode. Solid mode does not evaluate opacity.\n'
                 'Front/Back/Side/Top cameras saved in each review scene.\n'
                 'No new geometry, leaf atlas, scattering or cluster backend was generated here.\n'
                 'Please inspect real silhouette, branch/foliage joins, normals and alpha before deeper PCG work.\n')
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    recovery.parent.mkdir(exist_ok=True)
    shutil.copy2(output, recovery)
    if sha(source) != SOURCE_SHA or sha(output) != sha(recovery):
        raise RuntimeError('Source changed or recovery differs')
    with receipt.open('x', encoding='utf-8') as stream:
        json.dump({'schema': registry['schema'], 'output': str(output.relative_to(PROJECT_ROOT)),
                   'sha256': sha(output), 'recovery': str(recovery.relative_to(PROJECT_ROOT)),
                   'source_sha256': SOURCE_SHA, 'source_unchanged': True, 'builder_sha256': sha(__file__),
                   'assets': records}, stream, ensure_ascii=False, indent=2)
    print('__PCGR_RESTORED__ ' + str(output), flush=True)


if __name__ == '__main__':
    main()
