"""C1/C2: bake one existing oak terminal shoot and build a native GN debug lab.

Only writes new plant candidate paths. Trees-v2 and personal GeoTree stay read-only.
The interactive menus need no addon, Python handler, or camera-facing dependency.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters
from pcg.core.signatures import tree_signature
from pcg_plants.build import Graph
from pcg_plants.cluster_atlas import bake_carriers

BASELINE = 'Data/261018-PCG-Plants/candidates/tree-pilot-v1/Trees-v2.blend'
BASELINE_SHA = '779724da715ae8abacb28f7b52c643250a6168b55812c2be5ce21c673612cb47'
MODES = [('detailed', 'Detailed', '.PCGC_Source_Detailed'),
         ('cross2', 'Cross 2', '.PCGC_Cross2'), ('cross3', 'Cross 3', '.PCGC_Cross3'),
         ('octa', 'Octahedron', '.PCGC_Octa'), ('box', 'Box', '.PCGC_Box')]
DEBUG = ['Shaded', 'Silhouette', 'Normals', 'Carrier']
LEAF_COLOR = (.095, .22, .025, 1.)
WOOD_COLOR = (.16, .125, .085, 1.)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def route(tree, output, axis_id=None):
    out = next(n for n in tree.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output)
    upstream = out.inputs[output].links[0].from_socket
    for link in list(out.inputs[0].links):
        tree.links.remove(link)
    if output == 'Skeleton Curves':
        convert = tree.nodes.new('GeometryNodeCurveToMesh')
        tree.links.new(upstream, convert.inputs['Curve'])
        upstream = convert.outputs['Mesh']
    if axis_id is not None:
        attr = tree.nodes.new('GeometryNodeInputNamedAttribute')
        attr.data_type = 'INT'
        attr.inputs['Name'].default_value = 'pt_axis'
        compare = tree.nodes.new('FunctionNodeCompare')
        compare.data_type, compare.operation = 'INT', 'EQUAL'
        tree.links.new(attr.outputs['Attribute'], compare.inputs['A'])
        compare.inputs['B'].default_value = axis_id
        separate = tree.nodes.new('GeometryNodeSeparateGeometry')
        separate.domain = 'POINT'
        tree.links.new(upstream, separate.inputs['Geometry'])
        tree.links.new(compare.outputs['Result'], separate.inputs['Selection'])
        upstream = separate.outputs['Selection']
    tree.links.new(upstream, out.inputs[0])


def evaluated_part(obj, output, axis_id):
    mod = obj.modifiers['PCG Tree']
    original = mod.node_group
    clone = original.copy()
    try:
        route(clone, output, axis_id)
        mod.node_group = clone
        assign_parameters(mod, {'Foliage Density': 1., 'Smooth Normal': True})
        obj.update_tag()
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        mesh = obj.evaluated_get(graph).to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        try:
            return mesh.copy()
        finally:
            obj.evaluated_get(graph).to_mesh_clear()
    finally:
        mod.node_group = original
        assign_parameters(mod, {})
        bpy.data.node_groups.remove(clone)


def extract_source(scene, axis_id):
    bpy.context.window.scene = scene
    obj = scene.objects['PCGT_QROB']
    registry = json.loads(bpy.data.texts['PCGT_Registry.json'].as_string())
    recipe = registry['recipes']['QROB']
    axis = next(a for a in recipe['axes'] if a['id'] == axis_id)
    if axis['order'] != 3:
        raise ValueError('Only order-3 terminal oak shoots are supported')
    skeleton = evaluated_part(obj, 'Skeleton Curves', axis_id)
    if len(skeleton.vertices) != 9:
        raise ValueError('Expected nine evaluated skeleton points for the source axis')
    world_points = [obj.matrix_world @ v.co for v in skeleton.vertices]
    root = world_points[0]
    z = (world_points[1] - root).normalized()
    x = z.cross(Vector((0, 0, 1)))
    if x.length < .001:
        x = Vector((1, 0, 0))
    x.normalize()
    y = z.cross(x).normalized()
    rotation = Matrix((x, y, z))
    canonical = rotation.to_4x4()
    canonical.translation = -(rotation @ root)
    transform = canonical @ obj.matrix_world
    ntransform = transform.to_3x3().inverted().transposed()
    verts, faces, raw, smooth, wood, ids = [], [], [], [], [], []
    for output, is_wood in [('Stems', True), ('Organs', False)]:
        mesh = evaluated_part(obj, output, axis_id)
        normal_attr = mesh.attributes.get('Normal')
        host_attr = mesh.attributes.get('pt_host_id')
        if not is_wood and host_attr:
            ids = sorted(set(int(v.value) for v in host_attr.data))
        start = len(verts)
        for v in mesh.vertices:
            verts.append(tuple(transform @ v.co))
            raw.append(tuple((ntransform @ v.normal).normalized()))
            value = normal_attr.data[v.index].vector if normal_attr else v.normal
            smooth.append(tuple((ntransform @ value).normalized()))
        for p in mesh.polygons:
            faces.append(tuple(start + j for j in p.vertices))
            wood.append(int(is_wood))
        bpy.data.meshes.remove(mesh)
    expected_ids = sorted(h['host_id'] for h in recipe['host_records'] if h['axis_id'] == axis_id)
    if ids != expected_ids:
        raise ValueError('Evaluated source coverage differs from registry hosts')
    mesh = bpy.data.meshes.new('PCGC_Detailed_Mesh')
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    attr = mesh.attributes.new('Normal', 'FLOAT_VECTOR', 'POINT')
    attr.data.foreach_set('vector', [n for row in smooth for n in row])
    detail = bpy.data.objects.new(MODES[0][2], mesh)
    detail.use_fake_user = True
    mesh.calc_loop_triangles()
    triangles = [tuple(t.vertices) for t in mesh.loop_triangles]
    tri_wood = [wood[t.polygon_index] for t in mesh.loop_triangles]
    source_record = {
        'path': BASELINE, 'sha256': BASELINE_SHA, 'species': 'Quercus robur',
        'axis_id': axis_id, 'parent_axis_id': axis['parent'], 'parent_u': axis['parent_u'],
        'host_ids': ids, 'covered_axes': [axis_id], 'covered_hosts': ids,
        'root_world': list(root), 'canonical_matrix': [list(row) for row in canonical],
        'canonical_matrix_direction': 'WORLD_TO_CANONICAL',
        'source_object_matrix': [list(row) for row in obj.matrix_world],
        'source_parameters': {'Height': recipe['height'], 'Crown Width': recipe['width'],
                              'Structure Seed': 7, 'Organ Seed': 7, 'Foliage Density': 1.,
                              'Organ Scale': recipe['organ_scale'], 'Smooth Normal': True},
        'frame': 'origin=evaluated twig root; +Z=first evaluated segment; right-handed orthonormal',
        'vertices': len(verts), 'triangles': len(triangles),
        'source_geometry_object': detail.name,
        'coverage_owner': 'one selected representation owns the twig and every covered leaf',
    }
    bpy.data.meshes.remove(skeleton)
    return detail, source_record, (verts, triangles, tri_wood, raw, smooth), wood


def shader_material(name, *, images=None, wood=False):
    """Constant leaf albedo; independent alpha, wood ID, and object-space normals."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = WOOD_COLOR if wood else LEAF_COLOR
    mat.surface_render_method = 'DITHERED'
    mat.use_backface_culling = False
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    output = nodes.get('Material Output')
    bsdf = nodes.get('Principled BSDF')
    bsdf.inputs['Roughness'].default_value = .9
    bsdf.inputs['Specular IOR Level'].default_value = .1

    def node(kind, label=None):
        n = nodes.new(kind)
        if label:
            n.label = label
        return n

    def put(socket, val):
        if isinstance(val, bpy.types.NodeSocket):
            links.new(val, socket)
        else:
            socket.default_value = val

    def math(op, a, b):
        n = node('ShaderNodeMath')
        n.operation = op
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def mix(a, b, fac):
        n = node('ShaderNodeMixRGB')
        put(n.inputs[0], fac)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    def attribute(name):
        n = node('ShaderNodeAttribute', name)
        n.attribute_name = name
        return n

    color = attribute('ptc_leaf_color').outputs['Color']
    debug = attribute('ptc_debug').outputs['Fac']
    smooth = attribute('ptc_smooth').outputs['Fac']
    is_silhouette = math('COMPARE', debug, 1)
    is_normal = math('COMPARE', debug, 2)
    is_carrier = math('COMPARE', debug, 3)
    if images:
        textures = {}
        for role, image in images.items():
            texture = node('ShaderNodeTexImage', role)
            texture.image = image
            texture.interpolation = 'Linear'
            texture.extension = 'EXTEND'
            textures[role] = texture
        separate = node('ShaderNodeSeparateColor')
        links.new(textures['mask'].outputs['Color'], separate.inputs['Color'])
        wood_id = separate.outputs['Red']
        opacity = textures['mask'].outputs['Alpha']
        normals = []
        for role in ('normal_raw', 'normal_smooth'):
            normal_map = node('ShaderNodeNormalMap', role + ' object-space')
            normal_map.space = 'OBJECT'
            links.new(textures[role].outputs['Color'], normal_map.inputs['Color'])
            normals.append(normal_map.outputs['Normal'])
        normal = mix(normals[0], normals[1], smooth)
    else:
        wood_id, opacity = int(wood), 1.
        geo = node('ShaderNodeNewGeometry')
        transform = node('ShaderNodeVectorTransform', 'Preserved source proxy normals')
        transform.vector_type, transform.convert_from, transform.convert_to = 'NORMAL', 'OBJECT', 'WORLD'
        links.new(attribute('Normal').outputs['Vector'], transform.inputs['Vector'])
        normal = mix(geo.outputs['Normal'], transform.outputs['Vector'], smooth)
    base_color = mix(color, WOOD_COLOR, wood_id)
    put(bsdf.inputs['Base Color'], base_color)
    put(bsdf.inputs['Normal'], normal)
    put(bsdf.inputs['Alpha'], math('MAXIMUM', opacity, is_carrier))
    emission = node('ShaderNodeEmission', 'Debug lighting independent')
    # Normal debug uses world-space vectors, encoded visibly into RGB.
    encoded = node('ShaderNodeVectorMath')
    encoded.operation = 'MULTIPLY_ADD'
    put(encoded.inputs[0], normal)
    put(encoded.inputs[1], (.5, .5, .5))
    put(encoded.inputs[2], (.5, .5, .5))
    debug_color = mix((0, 0, 0, 1), encoded.outputs['Vector'], is_normal)
    debug_color = mix(debug_color, (.42, .42, .42, 1), is_carrier)
    put(emission.inputs['Color'], debug_color)
    transparent = node('ShaderNodeBsdfTransparent')
    masked_emission = node('ShaderNodeMixShader')
    put(masked_emission.inputs[0], math('MAXIMUM', opacity, is_carrier))
    links.new(transparent.outputs[0], masked_emission.inputs[1])
    links.new(emission.outputs[0], masked_emission.inputs[2])
    debug_mix = node('ShaderNodeMixShader')
    put(debug_mix.inputs[0], math('GREATER_THAN', debug, .5))
    links.new(bsdf.outputs['BSDF'], debug_mix.inputs[1])
    links.new(masked_emission.outputs[0], debug_mix.inputs[2])
    links.new(debug_mix.outputs[0], output.inputs['Surface'])
    for j, n in enumerate(nodes):
        n.location = ((j % 7) * 200, -(j // 7) * 220)
    mat['pcgc_leaf_color_contract'] = 'ptc_leaf_color is the only leaf albedo; wood ID is a separate mask'
    mat['pcgc_normal_space'] = 'OBJECT atlas decoded to WORLD at shading; source Normal transformed OBJECT to WORLD'
    return mat


def make_image(name, data, path):
    height, width, _ = data.shape
    image = bpy.data.images.new(name, width=width, height=height, alpha=True, float_buffer=False)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'STRAIGHT'
    image.pixels.foreach_set(np.asarray(data, dtype=np.float32).ravel())
    image.filepath_raw = str(path)
    image.file_format = 'PNG'
    image.save()
    # Use exactly the quantized bytes that will also be packed into the file.
    image.reload()
    image.pack()
    return image


def module_group(prototypes):
    g = Graph('PCGC_Module_Debug')
    g.tree.is_modifier = True
    g.tree.description = 'Single oak twig carrier comparison. Separate persistent representation and debug menus.'
    g.input('Geometry', 'NodeSocketGeometry')
    mode_socket = g.input('Foliage Mode', 'NodeSocketMenu', description='Detailed source / two or three crossed cards / octahedral shell / box shell')
    debug_socket = g.input('Debug View', 'NodeSocketMenu', description='Shaded, black silhouette, world normal, or unmasked grey carrier. Does not change representation.')
    g.input('Leaf Color', 'NodeSocketColor', LEAF_COLOR, description='One uniform leaf base color; source and every carrier share this value.')
    g.input('Smooth Normal', 'NodeSocketBool', True, description='Detailed: preserved personal proxy attribute. Carriers: its offline object-space normal atlas. Off: source geometric normals.')
    g.input('Show Foliage', 'NodeSocketBool', True, description='Single module includes baked twig and leaves; toggles the complete module.')
    for name in ('Geometry', 'Selected Geometry', 'Source Geometry', 'Carrier Geometry'):
        g.output(name)
    inp, out = g.node('NodeGroupInput'), g.node('NodeGroupOutput')

    def menu(name, labels):
        n = g.node('GeometryNodeMenuSwitch', name, data_type='INT')
        n.enum_definition.enum_items.clear()
        for label in labels:
            n.enum_definition.enum_items.new(label)
        g.put(n.inputs['Menu'], inp.outputs[name])
        for index, label in enumerate(labels):
            n.inputs[label].default_value = index
        return n.outputs[0]

    mode = menu('Foliage Mode', [row[1] for row in MODES])
    debug = menu('Debug View', DEBUG)
    mode_socket.default_value, debug_socket.default_value = 'Cross 2', 'Shaded'

    def object_geo(obj):
        n = g.node('GeometryNodeObjectInfo', obj.name, transform_space='ORIGINAL')
        n.inputs['Object'].default_value = obj
        n.inputs['As Instance'].default_value = False
        return n.outputs['Geometry']

    geometries = [object_geo(obj) for obj in prototypes]
    selected, carriers = geometries[0], geometries[1]
    for index, geometry in enumerate(geometries[1:], 1):
        flag = g.math('COMPARE', mode, index)
        selected = g.switch(flag, selected, geometry)
        carriers = g.switch(flag, carriers, geometry)

    def style(geometry):
        geometry = g.store(geometry, 'ptc_leaf_color', inp.outputs['Leaf Color'], 'FLOAT_COLOR')
        geometry = g.store(geometry, 'ptc_debug', debug, 'FLOAT')
        return g.store(geometry, 'ptc_smooth', inp.outputs['Smooth Normal'], 'FLOAT')

    g.put(out.inputs['Selected Geometry'], style(selected))
    g.put(out.inputs['Source Geometry'], style(geometries[0]))
    g.put(out.inputs['Carrier Geometry'], style(carriers))
    g.put(out.inputs['Geometry'], g.switch(inp.outputs['Show Foliage'], None, style(selected)))
    for s in g.tree.interface.items_tree:
        if s.item_type == 'SOCKET' and s.in_out == 'INPUT' and s.socket_type != 'NodeSocketGeometry':
            s.force_non_field = True
    return g.tree


def studio(scene, model, prototypes):
    scene.unit_settings.system = 'METRIC'
    world = bpy.data.worlds.new('PCGC_World')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.28, .32, .38, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .6
    scene.world = world
    coords = [v.co for v in prototypes[0].data.vertices]
    lo = Vector(tuple(min(v[a] for v in coords) for a in range(3)))
    hi = Vector(tuple(max(v[a] for v in coords) for a in range(3)))
    center, extent = (lo + hi) / 2, (hi - lo).length
    for label, direction in [('Front', (0, -1, .15)), ('Side', (1, 0, .15)),
                             ('Back', (0, 1, .15)), ('Top', (.05, -.1, 1))]:
        camera_data = bpy.data.cameras.new('PCGC_Camera_' + label)
        camera_data.type, camera_data.ortho_scale = 'ORTHO', extent * 1.35
        camera = bpy.data.objects.new(camera_data.name, camera_data)
        scene.collection.objects.link(camera)
        camera.location = center + Vector(direction).normalized() * extent * 4
        camera.rotation_euler = (center - camera.location).to_track_quat('-Z', 'Y').to_euler()
        if label == 'Front':
            scene.camera = camera
    for name, direction, energy, color in [('Key', (-1, -2, 3), 160, (1., .93, .82)),
                                           ('Fill', (2, -1, 1), 80, (.8, .9, 1.)),
                                           ('Rim', (1, 2, 2), 150, (1., 1., 1.))]:
        data = bpy.data.lights.new('PCGC_' + name, 'AREA')
        data.energy, data.size, data.color = energy * extent ** 2, extent * 2, color
        light = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(light)
        light.location = center + Vector(direction) * extent
        light.rotation_euler = (center - light.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y = 800, 800
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = 'AgX'
    bpy.context.view_layer.objects.active = model
    model.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                space = area.spaces.active
                space.shading.type = 'MATERIAL'
                space.region_3d.view_perspective = 'CAMERA'
            elif area.type == 'PROPERTIES':
                area.spaces.active.context = 'MODIFIER'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--axis', type=int, default=1020303)
    parser.add_argument('--tile-size', type=int, default=256)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError('Build only in a fresh factory-startup background process')
    output = (PROJECT_ROOT / args.output).resolve()
    boundary = (PROJECT_ROOT / 'Data/261018-PCG-Plants/candidates').resolve()
    assets = output.parent / (output.stem + '-atlases')
    recovery, receipt = output.parent / 'recovery' / output.name, output.with_suffix('.build.json')
    if not output.is_relative_to(boundary) or output.suffix != '.blend':
        raise ValueError('Only new .blend paths under plant candidates are permitted')
    if any(p.exists() for p in (output, assets, recovery, receipt)):
        raise FileExistsError('Candidate, atlases, recovery and receipt must all be new')
    baseline = PROJECT_ROOT / BASELINE
    if sha(baseline) != BASELINE_SHA:
        raise ValueError('Accepted source baseline changed; do not ignore potential user changes')
    output.parent.mkdir(parents=True, exist_ok=True)
    assets.mkdir(exist_ok=False)
    with bpy.data.libraries.load(str(baseline), link=False) as (src, dst):
        dst.scenes = ['PCGT_Trees', 'GeoTree_Personal_Reference']
        dst.texts = ['PCGT_Registry.json', 'PCGT_README']
    detail, source_record, bake_input, face_wood = extract_source(dst.scenes[0], args.axis)
    smooth_group = bpy.data.node_groups['PCGT_Smooth_Normal_User']
    smooth_signature = tree_signature(smooth_group)
    leaf = shader_material('PCGC_Source_Leaf')
    wood = shader_material('PCGC_Source_Wood', wood=True)
    detail.data.materials.append(leaf)
    detail.data.materials.append(wood)
    for p, is_wood in zip(detail.data.polygons, face_wood):
        p.material_index, p.use_smooth = is_wood, True
    print('__PCGC__ source extracted', flush=True)
    baked = bake_carriers(*bake_input, tile_size=args.tile_size)
    prototypes, image_records, modes = [detail], [], []
    for key, label, name in MODES[1:]:
        row = baked['carriers'][key] if 'carriers' in baked else baked[key]
        images = {}
        for role, data in row['images'].items():
            path = assets / (key + '-' + role + '.png')
            image = make_image('PCGC_' + key + '_' + role, data, path)
            images[role] = image
            image_records.append({'name': image.name, 'mode': key, 'role': role,
                                  'sha256': sha(path), 'width': image.size[0], 'height': image.size[1],
                                  'path': str(path.relative_to(PROJECT_ROOT)).replace('\\', '/'),
                                  'colorspace': 'Non-Color', 'packed': True})
        mesh = bpy.data.meshes.new('PCGC_' + key + '_Mesh')
        mesh.from_pydata(row['verts'], [], row['faces'])
        uv = mesh.uv_layers.new(name='UVMap')
        for polygon, values in zip(mesh.polygons, row['uvs']):
            for index, value in zip(polygon.loop_indices, values):
                uv.data[index].uv = value
        mesh.materials.append(shader_material('PCGC_' + key + '_Material', images=images))
        obj = bpy.data.objects.new(name, mesh)
        obj.use_fake_user = True
        prototypes.append(obj)
    scene = bpy.data.scenes.new('PCGC_Cluster_Lab')
    bpy.context.window.scene = scene
    model = bpy.data.objects.new('PCGC_QROB_Module', bpy.data.meshes.new('PCGC_Empty_Input'))
    scene.collection.objects.link(model)
    modifier = model.modifiers.new('PCG Leaf Cluster', 'NODES')
    modifier.node_group = module_group(prototypes)
    assign_parameters(modifier, {})
    for index, ((key, label, _), obj) in enumerate(zip(MODES, prototypes)):
        obj.data.calc_loop_triangles()
        modes.append({'index': index, 'label': label, 'key': key, 'object': obj.name,
                      'vertices': len(obj.data.vertices), 'triangles': len(obj.data.loop_triangles),
                      'covered_axes': source_record['covered_axes'], 'covered_hosts': source_record['covered_hosts'],
                      'atlas_meta': (baked['carriers'][key] if 'carriers' in baked else baked[key])['meta'] if index else None})
    studio(scene, model, prototypes)
    registry = {'schema': 'pcg-plants.cluster-lab.v1', 'scope': 'C1/C2 one terminal oak twig; manual carrier selection pending',
                'source': source_record, 'scene': scene.name, 'object': model.name,
                'modifier': modifier.name, 'group': modifier.node_group.name,
                'modes': modes, 'debug_views': [{'index': index, 'label': label} for index, label in enumerate(DEBUG)],
                'default_mode': 'Cross 2', 'default_mode_status': 'comparison baseline only, not an accepted art choice',
                'atlas': {'images': image_records, 'channels': {'mask.RGB': 'wood ID: 0 leaf, 1 wood', 'mask.A': 'opacity',
                           'normal_raw.RGB': 'object-space source geometric normal encoded 0..1',
                           'normal_smooth.RGB': 'object-space preserved personal proxy normal encoded 0..1'},
                          'lighting_baked': False, 'leaf_albedo_baked': False},
                'smooth_group': smooth_group.name, 'smooth_signature_source': smooth_signature,
                'smooth_nodes': len(smooth_group.nodes), 'smooth_links': len(smooth_group.links),
                'blender': {'version': bpy.app.version_string, 'build': bpy.app.build_hash.decode()},
                'limitations': ['No parent-branch or whole-tree cluster replacement yet.',
                               'No distance LOD, wind, game export, mip validation or GPU performance claim.',
                               'Cross cards share their front orthographic tile with the back side.',
                               'Shell projections are view-dependent approximations; inspect seams and empty silhouettes.',
                               'Source smooth normals are frozen from the accepted whole-tree proxy at the recorded parameters.',
                               'Show Foliage hides the entire combined twig-and-leaf module.']}
    text = bpy.data.texts.new('PCGC_Registry.json')
    text.write(json.dumps(registry, ensure_ascii=False, indent=2))
    help_text = bpy.data.texts.new('PCGC_README')
    help_text.write('OAK LEAF CLUSTER LAB C1/C2\nSelect PCGC_QROB_Module > modifier PCG Leaf Cluster.\n'
                    'Foliage Mode: Detailed / Cross 2 / Cross 3 / Octahedron / Box.\n'
                    'Debug View: Shaded / Silhouette / Normals / Carrier (unmasked grey).\n'
                    'Leaf Color: uniform base color for all representations.\n'
                    'Smooth Normal: original personal proxy normals baked offline; off = geometric source normals.\n'
                    'Front/Side/Back/Top cameras are saved in this scene. Orbit freely in Material Preview or Rendered mode.\n'
                    'Solid viewport does not evaluate texture opacity; use Carrier debug deliberately to see geometry.\n'
                    'One terminal oak twig only. Compare silhouettes in multiple directions before selecting a carrier.\n'
                    'PCGT_Trees and GeoTree_Personal_Reference preserve the appended baselines.\n')
    scene['pcgc_registry'] = text.name
    scene['pcgc_manual_review'] = 'Pending user observation of silhouette, backlight, seams and chosen structure'
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    recovery.parent.mkdir(exist_ok=True)
    shutil.copy2(output, recovery)
    if sha(recovery) != sha(output) or sha(baseline) != BASELINE_SHA:
        raise RuntimeError('Recovery mismatch or source changed')
    with receipt.open('x', encoding='utf-8') as stream:
        json.dump({'schema': 'pcg-plants.cluster-build.v1', 'output': str(output.relative_to(PROJECT_ROOT)),
                   'sha256': sha(output), 'recovery': str(recovery.relative_to(PROJECT_ROOT)),
                   'source_unchanged': True, 'source_sha256': BASELINE_SHA,
                   'builder_sha256': sha(__file__), 'baker_sha256': sha(Path(__file__).with_name('cluster_atlas.py')),
                   'modes': [{k: row[k] for k in ('index', 'key', 'triangles')} for row in modes]}, stream, indent=2)
    print('__PCGC_BUILT__ ' + str(output), flush=True)


if __name__ == '__main__':
    main()
