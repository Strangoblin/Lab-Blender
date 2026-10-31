"""Build two native tree generators using parameter-generated leaf atlases.

Writes a fresh candidate, atlas files, recipe, build receipt and recovery.
Runtime tree evaluation needs no Python handler. Texture creation is an offline
deterministic generator; use its CLI or --texture-config to build another version.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters, parameters
from pcg.core.signatures import tree_signature
from pcg_plants.build import Graph, scaffold, deformation_group, SOURCE_REL, SOURCE_SHA
from pcg_plants.build_clusters import make_image
from pcg_plants.generator_species import make_generator_species
from pcg_plants.leaf_texture_generator import generate_leaf_atlas


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def vector_attribute(mesh, name, values):
    attr = mesh.attributes.new(name, 'FLOAT_VECTOR', 'POINT')
    attr.data.foreach_set('vector', [c for value in values for c in value])


def scalar_attribute(mesh, name, values):
    attr = mesh.attributes.new(name, 'FLOAT', 'POINT')
    attr.data.foreach_set('value', values)


def foliage_material(species, images):
    mat = bpy.data.materials.new('PCGP_' + species + '_Foliage')
    mat.use_nodes = True
    mat.surface_render_method = 'DITHERED'
    mat.use_backface_culling = False
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    output = nodes.get('Material Output')

    def node(kind, label):
        n = nodes.new(kind)
        n.label = label
        return n

    def put(socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            links.new(value, socket)
        else:
            socket.default_value = value

    def attr(name):
        n = node('ShaderNodeAttribute', name)
        n.attribute_name = name
        return n

    def math(op, a, b):
        n = node('ShaderNodeMath', op)
        n.operation = op
        put(n.inputs[0], a)
        put(n.inputs[1], b)
        return n.outputs[0]

    def vec(op, a, b=None):
        n = node('ShaderNodeVectorMath', op)
        n.operation = op
        put(n.inputs[0], a)
        if b is not None:
            put(n.inputs[1], b)
        return n.outputs[0]

    def scale(a, factor):
        n = node('ShaderNodeVectorMath', 'vector scale')
        n.operation = 'SCALE'
        put(n.inputs['Vector'], a)
        put(n.inputs['Scale'], factor)
        return n.outputs['Vector']

    def mix(a, b, factor):
        n = node('ShaderNodeMixRGB', 'constant / diagnostics')
        put(n.inputs[0], factor)
        put(n.inputs[1], a)
        put(n.inputs[2], b)
        return n.outputs[0]

    textures = {}
    for role, image in images.items():
        n = node('ShaderNodeTexImage', 'Generated ' + role)
        n.image, n.interpolation, n.extension = image, 'Linear', 'EXTEND'
        textures[role] = n
    parts = node('ShaderNodeSeparateColor', 'wood ID is RGB; opacity is A')
    links.new(textures['mask'].outputs['Color'], parts.inputs['Color'])
    leaf_color = attr('ptg_leaf_color').outputs['Color']
    base_color = mix(leaf_color, (.16, .10, .048, 1), parts.outputs['Red'])
    # Decode master-local normal, rotate each crossed card, then apply the
    # instance's inverse scale and rotation. Object-to-world alone is not enough.
    decoded = vec('SUBTRACT', scale(textures['normal'].outputs['Color'], 2.), (1, 1, 1))
    separate = node('ShaderNodeSeparateXYZ', 'Master-local XYZ')
    links.new(decoded, separate.inputs[0])
    ncard = None
    for axis in ('X', 'Y', 'Z'):
        value = scale(attr('ptg_card_' + axis.lower()).outputs['Vector'], separate.outputs[axis])
        ncard = value if ncard is None else vec('ADD', ncard, value)
    ncard = vec('DIVIDE', ncard, attr('ptg_scale').outputs['Vector'])
    separate2 = node('ShaderNodeSeparateXYZ', 'Inverse-transpose scale')
    links.new(ncard, separate2.inputs[0])
    nobject = None
    for axis in ('X', 'Y', 'Z'):
        value = scale(attr('ptg_frame_' + axis.lower()).outputs['Vector'], separate2.outputs[axis])
        nobject = value if nobject is None else vec('ADD', nobject, value)
    transform = node('ShaderNodeVectorTransform', 'Instance-rotated texture normal OBJECT to WORLD')
    transform.vector_type, transform.convert_from, transform.convert_to = 'NORMAL', 'OBJECT', 'WORLD'
    links.new(vec('NORMALIZE', nobject), transform.inputs['Vector'])
    macro = node('ShaderNodeVectorTransform', 'Personal crown normal OBJECT to WORLD')
    macro.vector_type, macro.convert_from, macro.convert_to = 'NORMAL', 'OBJECT', 'WORLD'
    links.new(attr('Normal').outputs['Vector'], macro.inputs['Vector'])
    geometry = node('ShaderNodeNewGeometry', 'Carrier geometry normal')
    normal = mix(transform.outputs['Vector'], macro.outputs['Vector'],
                 math('MULTIPLY', attr('ptg_smooth').outputs['Fac'], .88))
    normal = vec('NORMALIZE', normal)
    diffuse = node('ShaderNodeBsdfDiffuse', 'Uniform leaf albedo; lighting remains separate')
    put(diffuse.inputs['Color'], base_color)
    put(diffuse.inputs['Normal'], normal)
    debug = attr('ptg_debug').outputs['Fac']
    carrier = math('COMPARE', debug, 4)
    opacity = math('MAXIMUM', textures['mask'].outputs['Alpha'], carrier)
    debug_color = mix(base_color, (0, 0, 0, 1), math('COMPARE', debug, 2))
    encoded = vec('ADD', scale(normal, .5), (.5, .5, .5))
    debug_color = mix(debug_color, encoded, math('COMPARE', debug, 3))
    debug_color = mix(debug_color, (.42, .42, .42, 1), carrier)
    emission = node('ShaderNodeEmission', 'Independent foliage debugging')
    put(emission.inputs['Color'], debug_color)
    debug_surface = node('ShaderNodeMixShader', 'Shaded / debug')
    put(debug_surface.inputs[0], math('GREATER_THAN', debug, .5))
    links.new(diffuse.outputs[0], debug_surface.inputs[1])
    links.new(emission.outputs[0], debug_surface.inputs[2])
    transparent = node('ShaderNodeBsdfTransparent', 'Explicit atlas opacity')
    masked = node('ShaderNodeMixShader', 'Alpha cutout')
    put(masked.inputs[0], opacity)
    links.new(transparent.outputs[0], masked.inputs[1])
    links.new(debug_surface.outputs[0], masked.inputs[2])
    links.new(masked.outputs[0], output.inputs['Surface'])
    for index, n in enumerate(nodes):
        n.location = ((index % 9) * 200, -(index // 9) * 220)
    mat['normal_contract'] = 'master local -> card basis -> inverse instance scale -> instance basis -> OBJECT to WORLD'
    mat['albedo_contract'] = 'one ptg_leaf_color, separate wood ID, no per-host tint'
    return mat


def carrier(species, tile, crossed, material):
    verts, faces, uvs, bases = [], [], [], []
    # A 4-triangle bulged sheet, or two such open sheets crossed around +Y.
    for angle in ([0, math.pi / 2] if crossed else [0]):
        ca, sa = math.cos(angle), math.sin(angle)
        basis = ((ca, 0, -sa), (0, 1, 0), (sa, 0, ca))
        offset = len(verts)
        for x, y, z in [(-.5, -.05, 0), (.5, -.05, 0), (.5, .95, 0), (-.5, .95, 0), (0, .45, .10)]:
            verts.append((ca * x + sa * z, y, -sa * x + ca * z))
            bases.append(basis)
        for edge in range(4):
            faces.append((offset + edge, offset + (edge + 1) % 4, offset + 4))
        local_uv = [(0, 0), (1, 0), (1, 1), (0, 1), (.5, .5)]
        uvs.extend([((tile % 2 + u) * .5, (tile // 2 + v) * .5) for u, v in local_uv])
    name = '.PCGP_' + species + ('_Crossed_' if crossed else '_Folded_') + str(tile)
    mesh = bpy.data.meshes.new(name + '_Mesh')
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    uv = mesh.uv_layers.new(name='UVMap')
    for polygon in mesh.polygons:
        polygon.use_smooth = True
        for index, vertex in zip(polygon.loop_indices, polygon.vertices):
            uv.data[index].uv = uvs[vertex]
    for index, axis in enumerate('xyz'):
        vector_attribute(mesh, 'ptg_card_' + axis, [b[index] for b in bases])
    obj = bpy.data.objects.new(name, mesh)
    obj.use_fake_user = True
    return obj


def enhance_hosts(recipe, hosts):
    source = {a['id'] * 100 + h['slot']: h for a in recipe['axes'] for h in a['hosts']}
    records = [source[h['host_id']] for h in recipe['host_records']]
    for name in ('cluster_length', 'cluster_width', 'cluster_scale', 'cluster_roll'):
        scalar_attribute(hosts.data, 'ptg_' + name, [h[name] for h in records])
    directions = []
    tangent = hosts.data.attributes['pt_tangent']
    side_attr = hosts.data.attributes['pt_side']
    for index in range(len(records)):
        v = Vector(tangent.data[index].vector)
        side = v.cross(Vector((0, 0, 1)))
        if side.length < .001:
            side = Vector((1, 0, 0))
        side.normalize()
        weight = .24 if recipe['species_id'] == 'QROB' else .10
        uplift = .09 if recipe['species_id'] == 'QROB' else -.08
        v = (v + side * side_attr.data[index].value * weight + Vector((0, 0, uplift))).normalized()
        directions.append(tuple(v))
    hosts.data.attributes['pt_dir'].data.foreach_set('vector', [c for row in directions for c in row])
    recipe['host_semantics'] = 'New foliar short shoots attached to existing wood axes, not replacements of those axes.'


def tree_group(recipe, hosts, assets, deform, smooth, bark):
    species = recipe['species_id']
    g = Graph('PCGP_Tree_' + species)
    g.tree.is_modifier = True
    g.tree.description = 'Bounded species skeleton, live native dimensions/seeds, inherited pruning and generated foliar short-shoot cards.'
    g.input('Geometry', 'NodeSocketGeometry')
    inputs = [('Height', recipe['height'], 2., 12.), ('Crown Width', recipe['width'], 1., 8.),
              ('Trunk Radius', recipe['trunk_radius'], .035, .5), ('Structure Seed', 7, 0, 1000000),
              ('Branch Density', 1., 0., 1.), ('Cluster Seed', 7, 0, 1000000),
              ('Cluster Density', 1., 0., 1.), ('Cluster Scale', 1.25 if species == 'QROB' else 1.1, .2, 3.),
              ('Smooth Normal', True, None, None), ('Normal Scale', 2., .5, 4.), ('Show Foliage', True, None, None)]
    for name, default, lo, hi in inputs:
        kind = 'NodeSocketBool' if isinstance(default, bool) else 'NodeSocketInt' if isinstance(default, int) else 'NodeSocketFloat'
        g.input(name, kind, default, lo, hi)
    mode_socket = g.input('Foliage Mode', 'NodeSocketMenu')
    debug_socket = g.input('Debug View', 'NodeSocketMenu')
    color = (.095, .26, .045, 1) if species == 'QROB' else (.045, .17, .065, 1)
    g.input('Leaf Color', 'NodeSocketColor', color)
    for name in ('Geometry', 'Skeleton Curves', 'Stems', 'Foliage', 'Hosts', 'Foliage Instances'):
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

    mode = menu('Foliage Mode', ['Folded', 'Crossed'])
    debug = menu('Debug View', ['Shaded', 'Flat Color', 'Silhouette', 'Normals', 'Carrier'])
    mode_socket.default_value = 'Crossed'
    debug_socket.default_value = 'Shaded'

    def dimensioned(geo):
        n = g.group(deform, 'Inherited branch transforms')
        g.put(n.inputs['Geometry'], geo)
        for name in ('Height', 'Crown Width', 'Structure Seed'):
            g.put(n.inputs[name], inp.outputs[name])
        return n.outputs['Geometry']

    def prune(geo):
        keep = 1.
        for level in range(1, 4):
            identity = g.attr('pt_path' + str(level), 'INT')
            missing = g.math('LESS_THAN', identity, 0)
            threshold = g.random(identity, inp.outputs['Structure Seed'], 0., 1., 4100 + level)
            allowed = g.math('SUBTRACT', 1., g.math('GREATER_THAN', threshold, inp.outputs['Branch Density']))
            keep = g.math('MULTIPLY', keep, g.math('MAXIMUM', missing, allowed))
        delete = g.node('GeometryNodeDeleteGeometry', 'Prune whole axes and descendants consistently', domain='POINT', mode='ALL')
        g.put(delete.inputs['Geometry'], geo)
        g.put(delete.inputs['Selection'], g.math('LESS_THAN', keep, .5))
        return delete.outputs['Geometry']

    axes = prune(dimensioned(inp.outputs['Geometry']))
    points = g.node('GeometryNodeMeshToPoints', mode='VERTICES')
    g.put(points.inputs['Mesh'], axes)
    curves = g.node('GeometryNodePointsToCurves', 'Semantic branch axes')
    g.put(curves.inputs['Points'], points.outputs['Points'])
    g.put(curves.inputs['Curve Group ID'], g.attr('pt_axis', 'INT'))
    g.put(curves.inputs['Weight'], g.attr('pt_node', 'INT'))
    g.put(out.inputs['Skeleton Curves'], curves.outputs['Curves'])
    circle = g.node('GeometryNodeCurvePrimitiveCircle', mode='RADIUS')
    circle.inputs['Resolution'].default_value = 4
    circle.inputs['Radius'].default_value = 1.
    stems = g.node('GeometryNodeCurveToMesh', 'Low-poly real wood on all logical axes')
    g.put(stems.inputs['Curve'], curves.outputs['Curves'])
    g.put(stems.inputs['Profile Curve'], circle.outputs['Curve'])
    g.put(stems.inputs['Scale'], g.math('MULTIPLY', inp.outputs['Trunk Radius'], g.attr('pt_radius')))
    stems.inputs['Fill Caps'].default_value = True
    mat = g.node('GeometryNodeSetMaterial')
    mat.inputs['Material'].default_value = bark
    g.put(mat.inputs['Geometry'], stems.outputs['Mesh'])
    shade = g.node('GeometryNodeSetShadeSmooth', domain='FACE')
    g.put(shade.inputs['Geometry'], mat.outputs['Geometry'])
    wood = shade.outputs['Geometry']
    g.put(out.inputs['Stems'], wood)
    info = g.node('GeometryNodeObjectInfo', 'Embedded semantic cluster hosts', transform_space='ORIGINAL')
    info.inputs['Object'].default_value = hosts
    hgeo = prune(dimensioned(info.outputs['Geometry']))
    identity = g.attr('pt_host_id', 'INT')
    occupancy = g.random(identity, 0, 0., 1., 5101)
    delete = g.node('GeometryNodeDeleteGeometry', 'Stable cluster occupancy', domain='POINT', mode='ALL')
    g.put(delete.inputs['Geometry'], hgeo)
    g.put(delete.inputs['Selection'], g.math('GREATER_THAN', occupancy, inp.outputs['Cluster Density']))
    selected = delete.outputs['Geometry']
    align = g.node('FunctionNodeAlignRotationToVector', 'Module +Y follows supporting shoot', axis='Y')
    g.put(align.inputs['Vector'], g.attr('pt_dir', 'FLOAT_VECTOR'))
    roll = g.math('ADD', g.attr('ptg_cluster_roll'), g.random(identity, inp.outputs['Cluster Seed'], -.55, .55, 5201))
    sine, cosine = g.math('SINE', roll), g.math('COSINE', roll)
    for axis, vector in [('x', g.combine(cosine, 0, g.math('MULTIPLY', sine, -1))),
                         ('y', g.combine(0, 1, 0)), ('z', g.combine(sine, 0, cosine))]:
        rotate = g.node('FunctionNodeRotateVector', 'Actual instance frame ' + axis)
        g.put(rotate.inputs['Vector'], vector)
        g.put(rotate.inputs['Rotation'], align.outputs['Rotation'])
        selected = g.store(selected, 'ptg_frame_' + axis, rotate.outputs['Vector'], 'FLOAT_VECTOR')
    dimension_scale = g.math('SQRT', g.math('MULTIPLY', g.math('DIVIDE', inp.outputs['Height'], recipe['height']),
                                         g.math('DIVIDE', inp.outputs['Crown Width'], recipe['width'])))
    size = g.math('MULTIPLY', inp.outputs['Cluster Scale'], g.attr('ptg_cluster_scale'))
    size = g.math('MULTIPLY', size, dimension_scale)
    size = g.math('MULTIPLY', size, g.random(identity, inp.outputs['Cluster Seed'], .88, 1.12, 5202))
    width = g.math('MULTIPLY', size, g.attr('ptg_cluster_width'))
    length = g.math('MULTIPLY', size, g.attr('ptg_cluster_length'))
    scale = g.combine(width, length, width)
    selected = g.store(selected, 'ptg_scale', scale, 'FLOAT_VECTOR')
    selected = g.store(selected, 'ptg_leaf_color', inp.outputs['Leaf Color'], 'FLOAT_COLOR')
    selected = g.store(selected, 'ptg_debug', debug, 'FLOAT')
    selected = g.store(selected, 'ptg_smooth', inp.outputs['Smooth Normal'], 'FLOAT')
    g.put(out.inputs['Hosts'], selected)
    packages = []
    for family in ('Folded', 'Crossed'):
        join = g.node('GeometryNodeJoinGeometry', family + ' atlas variants')
        for obj in assets[family]:
            n = g.node('GeometryNodeObjectInfo', obj.name, transform_space='ORIGINAL')
            n.inputs['Object'].default_value = obj
            n.inputs['As Instance'].default_value = True
            g.put(join.inputs['Geometry'], n.outputs['Geometry'])
        packages.append(join.outputs['Geometry'])
    package = g.switch(mode, packages[0], packages[1])
    variation = g.node('FunctionNodeRandomValue', 'Compatible atlas selection', data_type='INT')
    variation.inputs['Min'].default_value = 0
    variation.inputs['Max'].default_value = 3
    g.put(variation.inputs['ID'], identity)
    g.put(variation.inputs['Seed'], inp.outputs['Cluster Seed'])
    instances = g.node('GeometryNodeInstanceOnPoints', 'Generated foliage modules')
    g.put(instances.inputs['Points'], selected)
    g.put(instances.inputs['Instance'], package)
    instances.inputs['Pick Instance'].default_value = True
    g.put(instances.inputs['Instance Index'], variation.outputs['Value'])
    g.put(instances.inputs['Rotation'], align.outputs['Rotation'])
    g.put(instances.inputs['Scale'], scale)
    rolled = g.node('GeometryNodeRotateInstances', 'Roll around the module growth axis')
    g.put(rolled.inputs['Instances'], instances.outputs['Instances'])
    g.put(rolled.inputs['Rotation'], g.combine(0, roll, 0))
    rolled.inputs['Local Space'].default_value = True
    g.put(out.inputs['Foliage Instances'], rolled.outputs['Instances'])
    realized = g.node('GeometryNodeRealizeInstances', 'Bounded boundary for original personal Smooth Normal')
    g.put(realized.inputs['Geometry'], rolled.outputs['Instances'])
    normal = g.node('GeometryNodeInputNormal')
    raw = g.store(realized.outputs['Geometry'], 'Normal', normal.outputs['Normal'], 'FLOAT_VECTOR')
    sn = g.group(smooth, 'Original personal Smooth Normal, unchanged')
    g.put(sn.inputs['Input'], realized.outputs['Geometry'])
    sn.inputs['Normal Name'].default_value = 'Normal'
    g.put(sn.inputs['Scale'], inp.outputs['Normal Scale'])
    foliage = g.switch(inp.outputs['Smooth Normal'], raw, sn.outputs['Output'])
    g.put(out.inputs['Foliage'], foliage)
    visible = g.switch(inp.outputs['Show Foliage'], None, foliage)
    join = g.node('GeometryNodeJoinGeometry', 'Final low-poly tree')
    g.put(join.inputs['Geometry'], wood)
    g.put(join.inputs['Geometry'], visible)
    g.put(out.inputs['Geometry'], join.outputs['Geometry'])
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.socket_type != 'NodeSocketGeometry':
            socket.force_non_field = True
    return g.tree


def studio(scene):
    world = bpy.data.worlds.new('PCGP_World')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (.43, .53, .68, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = .45
    scene.world = world
    for name, position, energy, size in [('Key', (-6, -8, 11), 1700, 7),
                                         ('Fill', (6, -4, 7), 850, 8), ('Rim', (2, 6, 9), 1300, 6)]:
        data = bpy.data.lights.new('PCGP_' + name, 'AREA')
        data.energy, data.size = energy, size
        obj = bpy.data.objects.new(data.name, data)
        scene.collection.objects.link(obj)
        obj.location = position
        obj.rotation_euler = (Vector((0, 0, 2.5)) - obj.location).to_track_quat('-Z', 'Y').to_euler()
    ground_mesh = bpy.data.meshes.new('PCGP_Ground_Mesh')
    ground_mesh.from_pydata([(-200, -200, -.025), (200, -200, -.025), (200, 200, -.025), (-200, 200, -.025)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new('PCGP_Ground', ground_mesh)
    scene.collection.objects.link(ground)
    material = bpy.data.materials.new('PCGP_Ground_Clay')
    material.use_nodes = True
    material.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.47, .52, .60, 1)
    material.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .95
    ground_mesh.materials.append(material)
    data = bpy.data.cameras.new('PCGP_Camera')
    data.type, data.ortho_scale = 'ORTHO', 13
    camera = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(camera)
    camera.location = (10, -22, 11)
    camera.rotation_euler = (Vector((0, 0, 2.8)) - camera.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = camera
    scene.render.engine = 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 32
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1200, 900, 100
    scene.view_settings.view_transform = 'AgX'


def atlas_scene(texture_data):
    scene = bpy.data.scenes.new('PCGP_Leaf_Generator')
    world = bpy.data.worlds.new('PCGP_Atlas_World')
    world.color = (.25, .25, .25)
    scene.world = world
    for index, (kind, data) in enumerate(texture_data.items()):
        mesh = bpy.data.meshes.new('PCGP_' + kind + '_Atlas_Preview')
        mesh.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
        uv = mesh.uv_layers.new(name='UVMap')
        for row, value in zip(uv.data, [(0, 0), (1, 0), (1, 1), (0, 1)]):
            row.uv = value
        material = bpy.data.materials.new('PCGP_' + kind + '_Atlas_Preview_Material')
        material.use_nodes = True
        n, l = material.node_tree.nodes, material.node_tree.links
        image = n.new('ShaderNodeTexImage')
        image.image = data['images']['mask']
        emission, transparent, mix = n.new('ShaderNodeEmission'), n.new('ShaderNodeBsdfTransparent'), n.new('ShaderNodeMixShader')
        emission.inputs['Color'].default_value = (.12, .34, .06, 1)
        l.new(image.outputs['Alpha'], mix.inputs[0])
        l.new(transparent.outputs[0], mix.inputs[1])
        l.new(emission.outputs[0], mix.inputs[2])
        l.new(mix.outputs[0], n.get('Material Output').inputs['Surface'])
        mesh.materials.append(material)
        obj = bpy.data.objects.new('PCGP_' + kind + '_Generated_Atlas', mesh)
        obj.location.x = (index - .5) * 2.3
        scene.collection.objects.link(obj)
    data = bpy.data.cameras.new('PCGP_Atlas_Camera')
    data.type, data.ortho_scale = 'ORTHO', 5
    camera = bpy.data.objects.new(data.name, data)
    camera.location = (0, 0, 6)
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1200, 600, 100
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--texture-seed', type=int, default=7)
    parser.add_argument('--texture-resolution', type=int, default=512)
    parser.add_argument('--texture-config', type=Path, help='JSON {oak:{parameter overrides},spruce:{...}}')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError('Build in a fresh background factory process only')
    output = (PROJECT_ROOT / args.output).resolve()
    boundary = (PROJECT_ROOT / 'Data/261018-PCG-Plants/candidates').resolve()
    directory = output.parent / (output.stem + '-textures')
    recovery, receipt = output.parent / 'recovery' / output.name, output.with_suffix('.build.json')
    if not output.is_relative_to(boundary) or output.suffix != '.blend' or any(p.exists() for p in (output, directory, recovery, receipt)):
        raise ValueError('Candidate/textures/recovery/receipt must be fresh paths under plant candidates')
    source = PROJECT_ROOT / SOURCE_REL
    if sha(source) != SOURCE_SHA:
        raise ValueError('Personal GeoTree source identity changed')
    config = json.loads(args.texture_config.read_text(encoding='utf-8-sig')) if args.texture_config else {}
    if not isinstance(config, dict) or set(config) - {'oak', 'spruce'}:
        raise ValueError('Texture config must be an object with only oak/spruce parameter dictionaries')
    texture_data = {}
    for kind in ('oak', 'spruce'):
        texture_data[kind] = generate_leaf_atlas(kind, args.texture_seed, args.texture_resolution, config.get(kind))
    output.parent.mkdir(parents=True, exist_ok=True)
    directory.mkdir(exist_ok=False)
    with bpy.data.libraries.load(str(source), link=False) as (src, dst):
        dst.scenes = ['Scene']
    dst.scenes[0].name = 'GeoTree_Personal_Reference'
    original = bpy.data.node_groups['Smooth Normal']
    smooth = original.copy()
    smooth.name = 'PCGP_Smooth_Normal_User'
    smooth.use_fake_user = True
    deform = deformation_group()
    deform.name = 'PCGP_Hierarchical_Positions'
    scene = bpy.data.scenes.new('PCGP_Trees')
    bpy.context.window.scene = scene
    collection = bpy.data.collections.new('PCGP_Editable_Trees')
    scene.collection.children.link(collection)
    recipes = {}
    for species, kind, xpos in [('QROB', 'oak', -2.8), ('PABI', 'spruce', 2.8)]:
        result = texture_data[kind]
        images, records = {}, []
        for role in ('mask', 'normal'):
            path = directory / (kind + '-' + role + '.png')
            image = make_image('PCGP_' + kind + '_' + role, result[role], path)
            images[role] = image
            records.append({'role': role, 'name': image.name, 'path': str(path.relative_to(PROJECT_ROOT)).replace('\\', '/'),
                            'sha256': sha(path), 'width': image.size[0], 'height': image.size[1], 'packed': True})
        result['images'] = images
        metadata_path = directory / (kind + '-metadata.json')
        with metadata_path.open('x', encoding='utf-8') as stream:
            json.dump(result['metadata'], stream, ensure_ascii=False, indent=2)
        mat = foliage_material(species, images)
        assets = {family: [carrier(species, tile, family == 'Crossed', mat) for tile in range(4)] for family in ('Folded', 'Crossed')}
        recipe = make_generator_species(species)
        model, hosts = scaffold(recipe, collection)
        model.name = 'PCGP_' + species
        recipe['object'] = model.name
        enhance_hosts(recipe, hosts)
        bark = bpy.data.materials.new('PCGP_' + species + '_Bark')
        bark.use_nodes = True
        bark.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.16, .10, .055, 1)
        bark.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = .95
        group = tree_group(recipe, hosts, assets, deform, smooth, bark)
        modifier = model.modifiers.new('PCG Tree Generator', 'NODES')
        modifier.node_group = group
        assign_parameters(modifier, {})
        model.location.x = xpos
        recipe.update({'group': group.name, 'modifier': modifier.name, 'defaults': parameters(modifier),
                       'assets': {key: [o.name for o in objs] for key, objs in assets.items()},
                       'materials': {'foliage': mat.name, 'wood': bark.name}, 'textures': records,
                       'texture_metadata': result['metadata'],
                       'texture_generator': {'kind': kind, 'seed': args.texture_seed, 'parameters': config.get(kind, {})}})
        recipes[species] = recipe
        print('__PCGP__ ' + species + ' built', flush=True)
    studio(scene)
    atlas_scene(texture_data)
    bpy.context.window.scene = scene
    model = bpy.data.objects['PCGP_QROB']
    bpy.context.view_layer.objects.active = model
    model.select_set(True)
    registry = {'schema': 'pcg-plants.generators.v1', 'recipes': recipes,
                'source': {'path': SOURCE_REL, 'sha256': SOURCE_SHA},
                'smooth_group': smooth.name, 'smooth_signature_source': tree_signature(original),
                'smooth_signature_copy': tree_signature(smooth),
                'texture_config': config, 'texture_resolution': args.texture_resolution,
                'normal_contract': 'master local -> per-card basis -> inverse instance scale -> instance frame -> OBJECT to WORLD; macro original Smooth Normal after realize',
                'limits': ['Bounded species branch capacity, fixed maximum order 3; density prunes descendants, seeds deform surviving axes.',
                           'Tree controls are native GN live; leaf textures are deterministic offline generated outputs, regenerate with CLI/config.',
                           'No age, growth, seasons, wind, automatic LOD or target engine export in this stage.',
                           'Final foliage realizes small cards for the original personal Smooth Normal; native instances available separately.',
                           'Additional foliar short shoots do not replace existing wood axes.'],
                'blender': {'version': bpy.app.version_string, 'build': bpy.app.build_hash.decode()}}
    text = bpy.data.texts.new('PCGP_Registry.json')
    text.write(json.dumps(registry, ensure_ascii=False, indent=2))
    help_text = bpy.data.texts.new('PCGP_README')
    help_text.write('PCG TREE + LEAF TEXTURE GENERATORS v1\nPCGP_Trees: select PCGP_QROB / PCGP_PABI > PCG Tree Generator.\n'
                    'Live: dimensions, Structure Seed, Branch Density, Cluster Seed/Density/Scale.\n'
                    'Foliage Mode: Folded / Crossed. Independent Debug View: Shaded / Flat Color / Silhouette / Normals / Carrier.\n'
                    'Uniform Leaf Color, original personal Smooth Normal on/off. Show Foliage reveals the actual wood skeleton.\n'
                    'PCGP_Leaf_Generator displays the generated 2x2 broadleaf and spruce atlases.\n'
                    'Leaf texture generator is offline deterministic code: pcg_plants/leaf_texture_generator.py CLI.\n'
                    'Use --texture-config and a new output path to rebuild new leaf parameters into another candidate.\n'
                    'No tree age parameters in this stage. Native Foliage Instances output remains available.\n')
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.shading.type = 'MATERIAL'
                area.spaces.active.region_3d.view_perspective = 'CAMERA'
            elif area.type == 'PROPERTIES':
                area.spaces.active.context = 'MODIFIER'
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    recovery.parent.mkdir(exist_ok=True)
    shutil.copy2(output, recovery)
    if sha(output) != sha(recovery) or sha(source) != SOURCE_SHA:
        raise RuntimeError('Source or recovery verification failed')
    with receipt.open('x', encoding='utf-8') as stream:
        json.dump({'schema': registry['schema'], 'output': str(output.relative_to(PROJECT_ROOT)), 'sha256': sha(output),
                   'recovery': str(recovery.relative_to(PROJECT_ROOT)), 'source_unchanged': True,
                   'scripts': {name: sha(Path(__file__).with_name(name)) for name in
                               ('build_generators.py', 'generator_species.py', 'leaf_texture_generator.py')},
                   'recipes': {key: {'axes': len(r['axes']), 'hosts': r['host_count']} for key, r in recipes.items()}}, stream, indent=2)
    print('__PCGP_BUILT__ ' + str(output), flush=True)


if __name__ == '__main__':
    main()
