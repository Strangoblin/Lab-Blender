"""Build a NEW tree study file in background Blender, never overwrite a source.

Native GN evaluates an explicitly bounded, species-specific curve scaffold.
Its topology is fixed in v1; dimensions, hierarchical shape variation, organ
density and organ variation evaluate live, without Python handlers.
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

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import assign_parameters
from pcg_plants.species import make_species

SOURCE_SHA = '25249c600bb51e179ec1b6c549dff87c170e25a360bd2e9de87d8be8276a4395'
SOURCE_REL = 'Data/261018-PCG-Plants/sources/geotree-user-0.71/GeoTree_0.71.blend'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Graph:
    """Small GN helper, fields allowed by default; all links are explicit."""
    def __init__(self, name):
        if bpy.data.node_groups.get(name):
            raise ValueError('Existing group: ' + name)
        self.tree = bpy.data.node_groups.new(name, 'GeometryNodeTree')
        self.tree.description = 'Species tree pilot v1. Fixed topology, native GN variation.'
        self.index = 0

    def node(self, kind, label=None, **props):
        n = self.tree.nodes.new(kind)
        n.label = label or kind
        n.location = ((self.index % 9) * 220, -(self.index // 9) * 230)
        self.index += 1
        for key, value in props.items():
            setattr(n, key, value)
        return n

    def input(self, name, kind, default=None, minimum=None, maximum=None, description=''):
        s = self.tree.interface.new_socket(name=name, in_out='INPUT', socket_type=kind)
        s.description = description
        if default is not None:
            s.default_value = default
        if minimum is not None:
            s.min_value = minimum
        if maximum is not None:
            s.max_value = maximum
        return s

    def output(self, name, kind='NodeSocketGeometry'):
        return self.tree.interface.new_socket(name=name, in_out='OUTPUT', socket_type=kind)

    def put(self, target, value):
        if value is None:
            return
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, target)
        else:
            target.default_value = value

    def math(self, op, a, b=0):
        n = self.node('ShaderNodeMath', op, operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def vector(self, op, a, b):
        n = self.node('ShaderNodeVectorMath', op, operation=op)
        self.put(n.inputs[0], a)
        self.put(n.inputs[1], b)
        return n.outputs[0]

    def combine(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for s, v in zip(n.inputs, (x, y, z)):
            self.put(s, v)
        return n.outputs[0]

    def attr(self, name, kind='FLOAT'):
        n = self.node('GeometryNodeInputNamedAttribute', name, data_type=kind)
        n.inputs['Name'].default_value = name
        return n.outputs['Attribute']

    def store(self, geo, name, value, kind='FLOAT'):
        n = self.node('GeometryNodeStoreNamedAttribute', name, data_type=kind, domain='POINT')
        self.put(n.inputs['Geometry'], geo)
        n.inputs['Name'].default_value = name
        self.put(n.inputs['Value'], value)
        return n.outputs['Geometry']

    def random(self, identity, seed, lo, hi, salt):
        n = self.node('FunctionNodeRandomValue', 'Semantic random ' + str(salt), data_type='FLOAT')
        self.put(next(s for s in n.inputs if s.name == 'Min' and s.type == 'VALUE'), lo)
        self.put(next(s for s in n.inputs if s.name == 'Max' and s.type == 'VALUE'), hi)
        self.put(n.inputs['ID'], identity)
        self.put(n.inputs['Seed'], self.math('ADD', seed, salt))
        return next(s for s in n.outputs if s.type == 'VALUE')

    def rotate(self, vec, angle):
        n = self.node('ShaderNodeVectorRotate', 'Axis variation', rotation_type='AXIS_ANGLE')
        n.inputs['Axis'].default_value = (0, 0, 1)
        self.put(n.inputs['Vector'], vec)
        self.put(n.inputs['Angle'], angle)
        return n.outputs['Vector']

    def group(self, tree, label=None):
        return self.node('GeometryNodeGroup', label, node_tree=tree)

    def switch(self, flag, false, true):
        n = self.node('GeometryNodeSwitch', input_type='GEOMETRY')
        self.put(n.inputs['Switch'], flag)
        self.put(n.inputs['False'], false)
        self.put(n.inputs['True'], true)
        return n.outputs[0]


def deformation_group():
    g = Graph('PCGT_Hierarchical_Curve_Positions')
    g.input('Geometry', 'NodeSocketGeometry')
    for name, val in [('Height', 7.), ('Crown Width', 4.), ('Structure Seed', 7)]:
        g.input(name, 'NodeSocketInt' if isinstance(val, int) else 'NodeSocketFloat', val)
    g.output('Geometry')
    i = g.node('NodeGroupInput')
    o = g.node('NodeGroupOutput')
    scale = g.combine(i.outputs['Crown Width'], i.outputs['Crown Width'], i.outputs['Height'])
    total = None
    for level in range(4):
        vec = g.attr('pt_vec' + str(level), 'FLOAT_VECTOR')
        identity = g.attr('pt_path' + str(level), 'INT')
        angle = g.random(identity, i.outputs['Structure Seed'], -.24 if level else -.12,
                         .24 if level else .12, 101 + level)
        # Each ancestor contribution is transformed with its own identity. The
        # same contribution is present on parent and child, preserving the join.
        stretch = g.random(identity, i.outputs['Structure Seed'], .88 if level else 1.,
                           1.12 if level else 1., 121 + level)
        rotated = g.rotate(vec, angle)
        varying = g.vector('MULTIPLY', rotated, g.combine(stretch, stretch, stretch))
        total = varying if total is None else g.vector('ADD', total, varying)
    p = g.node('GeometryNodeSetPosition', 'Dimensioned hierarchical positions')
    g.put(p.inputs['Geometry'], i.outputs['Geometry'])
    g.put(p.inputs['Position'], g.vector('MULTIPLY', total, scale))
    # Direction transforms with the same current-axis rotation. Ancestors are
    # translations within a child axis; organ direction is independent of seed.
    own_id = g.attr('pt_axis', 'INT')
    order = g.attr('pt_order', 'INT')
    # The random channel is keyed by depth, matching the loop above.
    salt = g.math('ADD', order, 101)
    random_dir = g.node('FunctionNodeRandomValue', 'Current axis angle', data_type='FLOAT')
    for n, v in [('Min', -.24), ('Max', .24)]:
        g.put(next(s for s in random_dir.inputs if s.name == n and s.type == 'VALUE'), v)
    g.put(random_dir.inputs['ID'], own_id)
    g.put(random_dir.inputs['Seed'], g.math('ADD', i.outputs['Structure Seed'], salt))
    angle = next(s for s in random_dir.outputs if s.type == 'VALUE')
    geo = p.outputs['Geometry']
    for name in ('pt_dir', 'pt_tangent'):
        v = g.vector('MULTIPLY', g.rotate(g.attr(name, 'FLOAT_VECTOR'), angle), scale)
        n = g.node('ShaderNodeVectorMath', 'Unit ' + name, operation='NORMALIZE')
        g.put(n.inputs[0], v)
        geo = g.store(geo, name, n.outputs['Vector'], 'FLOAT_VECTOR')
    g.put(o.inputs['Geometry'], geo)
    return g.tree


def arc_sample(points, u):
    """Arc-length interpolation, not point-index interpolation."""
    xyz = [Vector(p[:3]) for p in points]
    lens = [(b-a).length for a, b in zip(xyz, xyz[1:])]
    total = sum(lens)
    if total <= 1e-10:
        raise ValueError('Zero length axis')
    seek = max(0., min(1., u)) * total
    acc = 0.
    for index, length in enumerate(lens):
        if acc + length >= seek or index == len(lens)-1:
            t = (seek-acc)/length if length else 0.
            return xyz[index].lerp(xyz[index+1], t), (xyz[index+1]-xyz[index]).normalized(), index, t
        acc += length
    raise AssertionError('arc_sample unreachable')


def add_attributes(mesh, columns):
    for name, vals in columns.items():
        kind = 'FLOAT_VECTOR' if name.startswith('pt_vec') or name in ('pt_dir', 'pt_tangent') else (
            'FLOAT' if name in ('pt_radius', 'pt_u', 'pt_bark_tone') else 'INT')
        attr = mesh.attributes.new(name, kind, 'POINT')
        if kind == 'FLOAT_VECTOR':
            attr.data.foreach_set('vector', [v for row in vals for v in row])
        else:
            attr.data.foreach_set('value', vals)


def scaffold(recipe, collection):
    axes = {a['id']: a for a in recipe['axes']}
    ancestry = {}

    def parts(a, local):
        if a['parent'] == -1:
            return [(a['id'], tuple(local))]
        parent = axes[a['parent']]
        attach = arc_sample(parent['points'], a['parent_u'])[0]
        return parts(parent, attach) + [(a['id'], tuple(local))]

    def record(a, local, radius, node, u, host=None):
        steps = parts(a, local)
        if len(steps) > 4:
            raise ValueError('v1 supports four axis levels')
        row = {'pt_axis': a['id'], 'pt_parent': a['parent'], 'pt_order': a['order'],
               'pt_whorl': a['whorl_id'], 'pt_node': node, 'pt_radius': radius,
               'pt_u': u, 'pt_bark_tone': min(1., sum(v[2] for _, v in steps))}
        for j in range(4):
            row['pt_path'+str(j)] = steps[j][0] if j < len(steps) else -1
            row['pt_vec'+str(j)] = steps[j][1] if j < len(steps) else (0., 0., 0.)
        pos = sum((Vector(v) for _, v in steps), Vector())
        row.update({'pt_dir': (0., 1., 0.), 'pt_tangent': (0., 0., 1.)})
        if host:
            row.update(host)
        return tuple(pos), row

    xyz, rows, hxyz, hrows, host_records = [], [], [], [], []
    for a in recipe['axes']:
        n = len(a['points'])
        segment_lengths = [(Vector(q[:3])-Vector(p[:3])).length
                           for p, q in zip(a['points'], a['points'][1:])]
        axis_length = sum(segment_lengths)
        walked = 0.
        for j, p in enumerate(a['points']):
            pos, row = record(a, p[:3], p[3], j, walked/axis_length)
            xyz.append(pos)
            rows.append(row)
            if j < n-1:
                walked += segment_lengths[j]
        for host in a.get('hosts', []):
            v, tangent, index, t = arc_sample(a['points'], host['u'])
            # Alternate side of the actual shoot; slight upward cant, never a
            # random canopy cloud. The organ origin remains on the stem.
            side = tangent.cross(Vector((0, 0, 1)))
            if side.length < .01:
                side = Vector((1, 0, 0))
            side.normalize()
            direction = (side * host['side'] * .75 + tangent * .4 + Vector((0, 0, .32))).normalized()
            identity = a['id'] * 100 + host['slot']
            radius = a['points'][index][3]*(1-t) + a['points'][index+1][3]*t
            pos, row = record(a, v, radius, host['slot'], host['u'], {
                'pt_host_id': identity, 'pt_slot': host['slot'], 'pt_side': host['side'],
                'pt_dir': tuple(direction), 'pt_tangent': tuple(tangent)})
            hxyz.append(pos)
            hrows.append(row)
            host_records.append({'host_id': identity, 'axis_id': a['id'], 'slot': host['slot'],
                                 'u': host['u'], 'side': host['side']})

    def make_mesh(name, verts, records):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], [])
        add_attributes(mesh, {k: [r[k] for r in records] for k in records[0]})
        return mesh

    model = bpy.data.objects.new('PCGT_' + recipe['species_id'], make_mesh('PCGT_Axis_Points_' + recipe['species_id'], xyz, rows))
    collection.objects.link(model)
    hosts = bpy.data.objects.new('.PCGT_' + recipe['species_id'] + '_Hosts', make_mesh('PCGT_Host_Points_' + recipe['species_id'], hxyz, hrows))
    # Keep object dependency off the scene, but embedded in the .blend. Object
    # Info ORIGINAL reads this datablock; independent reopen checks it exists.
    hosts.use_fake_user = True
    recipe.update({'object': model.name, 'host_object': hosts.name,
                   'host_records': host_records, 'host_count': len(hrows),
                   'scaffold_point_count': len(rows)})
    return model, hosts


def leaf_mesh(species, material):
    verts, faces = [], []
    if species == 'QROB':
        # Five rounded lobe pairs, short petiole, slightly folded midrib.
        for j in range(25):
            u = j/24
            width = .070 * math.sin(math.pi*u)**.65 * (.73 + .27*math.cos(10*math.pi*u))
            width += .008*math.exp(-((u-.075)/.045)**2)
            for x, z in [(-width, -.014*math.sin(math.pi*u)), (0, .010*math.sin(math.pi*u)), (width, -.014*math.sin(math.pi*u))]:
                verts.append((x, .026 + u*.26, z + .016*u*u))
        for j in range(24):
            for side in range(2):
                a = j*3+side
                faces.append((a, a+1, a+4, a+3))
        base = len(verts)
        verts.extend([(-.003, 0, 0), (.003, 0, 0), (.003, .035, 0), (-.003, .035, 0)])
        faces.append(tuple(range(base, base+4)))
    else:
        # Stylized short shoot with six fascicles, each exactly TWO needles.
        # Needle counts/spacing below are design values, not measured botany.
        # The shared green shoot connects all pair origins to the host; the
        # fascicles must not float along an otherwise empty centre line.
        for y, r in [(0., .0035), (.11, .0014)]:
            for k in range(5):
                a = k*math.tau/5
                verts.append((math.cos(a)*r, y, math.sin(a)*r))
        for k in range(5):
            faces.append((k, (k+1)%5, (k+1)%5+5, k+5))
        faces.extend([(4,3,2,1,0), (5,6,7,8,9)])
        for pair in range(6):
            angle = pair*2.39996
            base = Vector((0, pair*.018, 0))
            for twin in (-1, 1):
                phi = angle + twin*.11
                direction = Vector((math.cos(phi)*.72, .68, math.sin(phi)*.40)).normalized()
                length = .16 + .022*math.sin(pair*1.3)
                wing = direction.cross(Vector((0, 0, 1))).normalized()*.0048
                offset = len(verts)
                for j in range(4):
                    u = j/3
                    center = base + direction*(length*u) + Vector((0, 0, .025*u*u))
                    w = wing*(1-u*.96)
                    verts.extend([tuple(center-w), tuple(center+w)])
                for j in range(3):
                    faces.append((offset+j*2, offset+j*2+1, offset+j*2+3, offset+j*2+2))
    mesh = bpy.data.meshes.new('PCGT_' + species + '_Organ_Mesh')
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(material)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    obj = bpy.data.objects.new('.PCGT_' + species + '_Organ', mesh)
    obj.use_fake_user = True
    return obj


def palette_material(name, colors, attribute, template=None):
    if template:
        mat = template.copy()
        mat.name = name
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    else:
        mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    for socket in ('Base Color', 'Alpha', 'Roughness', 'Metallic'):
        for link in list(bsdf.inputs[socket].links):
            links.remove(link)
    bsdf.inputs['Alpha'].default_value = 1
    if 'Weight' in bsdf.inputs:
        # Only set an exposed Weight socket. Blender 5.2 can retain a disabled
        # legacy socket with that name in iteration; it is not shader state.
        bsdf.inputs['Weight'].default_value = 1
    bsdf.inputs['Metallic'].default_value = 0
    bsdf.inputs['Roughness'].default_value = .82
    bsdf.inputs['Specular IOR Level'].default_value = .18
    a = nodes.new('ShaderNodeAttribute')
    a.attribute_name = attribute
    a.location = (-300, 100)
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-80, 100)
    ramp.color_ramp.elements[0].position = .05
    ramp.color_ramp.elements[0].color = (*colors[0], 1)
    ramp.color_ramp.elements[1].position = .95
    ramp.color_ramp.elements[1].color = (*colors[2], 1)
    ramp.color_ramp.elements.new(.52).color = (*colors[1], 1)
    links.new(a.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    if template:
        # The original personal Attribute('Normal')->Principled.Normal path
        # remains untouched; only clone base color/alpha have been replaced.
        assert any(l.from_node.type == 'ATTRIBUTE' and l.from_node.attribute_name == 'Normal'
                   for l in bsdf.inputs['Normal'].links)
    mat.diffuse_color = (*colors[1], 1)
    return mat


def tree_group(recipe, hosts, organ, deform, smooth, bark):
    g = Graph('PCGT_Tree_' + recipe['species_id'])
    g.tree.is_modifier = True
    g.input('Geometry', 'NodeSocketGeometry', description='Embedded fixed-topology species scaffold. Do not remove semantic point attributes.')
    inputs = [('Height', recipe['height'], 3., 15.), ('Crown Width', recipe['width'], 1.5, 12.),
              ('Trunk Radius', recipe['trunk_radius'], .04, .8),
              ('Structure Seed', 7, 0, 1000000), ('Organ Seed', 7, 0, 1000000),
              ('Foliage Density', .92, 0., 1.), ('Organ Scale', recipe['organ_scale'], .3, 2.),
              ('Show Foliage', True, None, None), ('Smooth Normal', True, None, None),
              ('Normal Scale', 2., .5, 4.)]
    for name, default, lo, hi in inputs:
        kind = 'NodeSocketBool' if isinstance(default, bool) else ('NodeSocketInt' if isinstance(default, int) else 'NodeSocketFloat')
        s = g.input(name, kind, default, lo, hi)
        if hasattr(s, 'force_non_field'):
            s.force_non_field = True
    for name in ('Geometry', 'Skeleton Curves', 'Stems', 'Organs', 'Hosts', 'State', 'Organ Instances'):
        g.output(name)
    i, o = g.node('NodeGroupInput'), g.node('NodeGroupOutput')

    def deform_node(geo):
        n = g.group(deform, 'Inherited axis transforms')
        g.put(n.inputs['Geometry'], geo)
        for name in ('Height', 'Crown Width', 'Structure Seed'):
            g.put(n.inputs[name], i.outputs[name])
        return n.outputs['Geometry']

    axis_points = deform_node(i.outputs['Geometry'])
    pointcloud = g.node('GeometryNodeMeshToPoints', 'Scaffold vertices to native points', mode='VERTICES')
    g.put(pointcloud.inputs['Mesh'], axis_points)
    curves = g.node('GeometryNodePointsToCurves', 'Stable axis grouping')
    g.put(curves.inputs['Points'], pointcloud.outputs['Points'])
    g.put(curves.inputs['Curve Group ID'], g.attr('pt_axis', 'INT'))
    g.put(curves.inputs['Weight'], g.attr('pt_node', 'INT'))
    radius = g.node('GeometryNodeSetCurveRadius')
    g.put(radius.inputs['Curve'], curves.outputs['Curves'])
    g.put(radius.inputs['Radius'], g.math('MULTIPLY', g.attr('pt_radius'), i.outputs['Trunk Radius']))
    g.put(o.inputs['Skeleton Curves'], radius.outputs['Curve'])
    profile = g.node('GeometryNodeCurvePrimitiveCircle', mode='RADIUS')
    profile.inputs['Resolution'].default_value = 7
    profile.inputs['Radius'].default_value = 1
    mesh = g.node('GeometryNodeCurveToMesh', 'Local branch meshes, overlapping joins intentional')
    g.put(mesh.inputs['Curve'], radius.outputs['Curve'])
    g.put(mesh.inputs['Profile Curve'], profile.outputs['Curve'])
    # Blender 5.2's explicit Scale field overrides the old implicit curve
    # radius behaviour. Connect the physical radius here as well as recording
    # it on the research curve; default Scale=1 creates metre-wide branches.
    g.put(mesh.inputs['Scale'], g.math('MULTIPLY', g.attr('pt_radius'), i.outputs['Trunk Radius']))
    mesh.inputs['Fill Caps'].default_value = True
    material = g.node('GeometryNodeSetMaterial')
    g.put(material.inputs['Geometry'], mesh.outputs['Mesh'])
    material.inputs['Material'].default_value = bark
    shade = g.node('GeometryNodeSetShadeSmooth', domain='FACE')
    g.put(shade.inputs['Geometry'], material.outputs['Geometry'])
    stems = shade.outputs['Geometry']
    g.put(o.inputs['Stems'], stems)

    info = g.node('GeometryNodeObjectInfo', 'Embedded logical organ hosts', transform_space='ORIGINAL')
    info.inputs['Object'].default_value = hosts
    info.inputs['As Instance'].default_value = False
    hgeo = deform_node(info.outputs['Geometry'])
    identity = g.attr('pt_host_id', 'INT')
    threshold = g.random(identity, 0, 0., 1., 2101)
    delete = g.node('GeometryNodeDeleteGeometry', domain='POINT', mode='ALL')
    g.put(delete.inputs['Geometry'], hgeo)
    g.put(delete.inputs['Selection'], g.math('GREATER_THAN', threshold, i.outputs['Foliage Density']))
    selected = delete.outputs['Geometry']
    selected = g.store(selected, 'pt_tone', g.random(identity, i.outputs['Organ Seed'], .05, .95, 2301))
    g.put(o.inputs['Hosts'], selected)
    align = g.node('FunctionNodeAlignRotationToVector', 'Organ +Y grows from the actual host', axis='Y')
    g.put(align.inputs['Vector'], g.attr('pt_dir', 'FLOAT_VECTOR'))
    asset = g.node('GeometryNodeObjectInfo', 'Original organ, origin at attachment', transform_space='ORIGINAL')
    asset.inputs['Object'].default_value = organ
    asset.inputs['As Instance'].default_value = True
    instance = g.node('GeometryNodeInstanceOnPoints')
    g.put(instance.inputs['Points'], selected)
    g.put(instance.inputs['Instance'], asset.outputs['Geometry'])
    g.put(instance.inputs['Rotation'], align.outputs['Rotation'])
    size = g.math('MULTIPLY', i.outputs['Organ Scale'], g.random(identity, i.outputs['Organ Seed'], .78, 1.25, 2201))
    g.put(instance.inputs['Scale'], g.combine(size, size, size))
    roll = g.node('GeometryNodeRotateInstances', 'Independent organ roll, persistent host identity')
    g.put(roll.inputs['Instances'], instance.outputs['Instances'])
    g.put(roll.inputs['Rotation'], g.combine(0, g.random(identity, i.outputs['Organ Seed'], -.5, .5, 2202), 0))
    roll.inputs['Local Space'].default_value = True
    instances = roll.outputs['Instances']
    g.put(o.inputs['Organ Instances'], instances)
    realized = g.node('GeometryNodeRealizeInstances', 'Explicit boundary required by personal normal proxy')
    g.put(realized.inputs['Geometry'], instances)
    normal = g.node('GeometryNodeInputNormal')
    raw = g.store(realized.outputs['Geometry'], 'Normal', normal.outputs['Normal'], 'FLOAT_VECTOR')
    sn = g.group(smooth, 'Personal Smooth Normal, unchanged internal graph')
    g.put(sn.inputs['Input'], realized.outputs['Geometry'])
    sn.inputs['Normal Name'].default_value = 'Normal'
    g.put(sn.inputs['Scale'], i.outputs['Normal Scale'])
    organs = g.switch(i.outputs['Smooth Normal'], raw, sn.outputs['Output'])
    g.put(o.inputs['Organs'], organs)
    visible_organs = g.switch(i.outputs['Show Foliage'], None, organs)
    join = g.node('GeometryNodeJoinGeometry')
    g.put(join.inputs['Geometry'], stems)
    g.put(join.inputs['Geometry'], visible_organs)
    g.put(o.inputs['Geometry'], join.outputs['Geometry'])
    state = g.node('GeometryNodeMeshLine', mode='OFFSET')
    state.inputs['Count'].default_value = 1
    geo = state.outputs['Mesh']
    for name, val in [('pt_species', 1 if recipe['species_id'] == 'PSYL' else 2),
                      ('pt_structure_seed', i.outputs['Structure Seed']), ('pt_organ_seed', i.outputs['Organ Seed'])]:
        geo = g.store(geo, name, val, 'INT')
    g.put(o.inputs['State'], geo)
    recipe['group'] = g.tree.name
    g.tree['pt_species_id'] = recipe['species_id']
    g.tree['pt_topology'] = 'fixed-species-scaffold-v1'
    return g.tree


def create_studio(scene):
    """Persist a useful opening view; preview worker may build its own studio."""
    collection = bpy.data.collections.new('PCGT_Studio')
    scene.collection.children.link(collection)
    world = bpy.data.worlds.new('PCGT_Studio_World')
    world.use_nodes = True
    world.node_tree.nodes['Background'].inputs[0].default_value = (.63, .69, .76, 1)
    world.node_tree.nodes['Background'].inputs[1].default_value = .65
    scene.world = world
    mesh = bpy.data.meshes.new('PCGT_Ground')
    mesh.from_pydata([(-200,-200,-.035),(200,-200,-.035),(200,200,-.035),(-200,200,-.035)], [], [(0,1,2,3)])
    ground = bpy.data.objects.new('PCGT_Ground', mesh)
    collection.objects.link(ground)
    mat = bpy.data.materials.new('PCGT_Ground_Clay')
    mat.diffuse_color = (.28,.26,.21,1)
    mesh.materials.append(mat)
    for name, loc, power, size in [('Key',(-4,-6,13),2000,8),('Rim',(7,3,11),1800,6),('Fill',(-10,4,7),900,7)]:
        lamp = bpy.data.lights.new('PCGT_'+name, 'AREA')
        lamp.energy, lamp.shape, lamp.size = power, 'DISK', size
        obj = bpy.data.objects.new(lamp.name, lamp)
        obj.location = loc
        obj.rotation_euler = (Vector((0,0,3))-obj.location).to_track_quat('-Z','Y').to_euler()
        collection.objects.link(obj)
    camera = bpy.data.cameras.new('PCGT_Camera')
    camera.type, camera.ortho_scale = 'ORTHO', 18
    obj = bpy.data.objects.new(camera.name, camera)
    obj.location = (15,-26,15)
    obj.rotation_euler = (Vector((0,0,3.3))-obj.location).to_track_quat('-Z','Y').to_euler()
    collection.objects.link(obj)
    scene.camera = obj
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1280, 900, 100
    scene.view_settings.view_transform = 'AgX'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                area.spaces.active.region_3d.view_perspective = 'CAMERA'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    parser.add_argument('--scope', choices=['PSYL','QROB','both'], default='both')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError('Only a new background process may build this pilot')
    output = (PROJECT_ROOT / args.output).resolve()
    boundary = (PROJECT_ROOT/'Data/261018-PCG-Plants/candidates').resolve()
    recovery = output.parent/'recovery'/output.name
    receipt = output.with_suffix('.build.json')
    if not output.is_relative_to(boundary) or any(p.exists() for p in (output, recovery, receipt)):
        raise ValueError('Output must be an unused path under plant candidates/')
    source = PROJECT_ROOT / SOURCE_REL
    if sha(source) != SOURCE_SHA:
        raise ValueError('Personal source changed; re-establish its baseline')
    output.parent.mkdir(parents=True, exist_ok=True)
    # No user file is being modified. Append the original scene as a preserved
    # functional reference and keep the original Smooth Normal graph untouched.
    with bpy.data.libraries.load(str(source), link=False) as (src, dst):
        dst.scenes = ['Scene']
    reference = dst.scenes[0]
    reference.name = 'GeoTree_Personal_Reference'
    reference['pt_source_sha256'] = SOURCE_SHA
    smooth = bpy.data.node_groups['Smooth Normal'].copy()
    smooth.name = 'PCGT_Smooth_Normal_User'
    smooth.use_fake_user = True
    deform = deformation_group()
    scene = bpy.data.scenes.new('PCGT_Trees')
    scene.unit_settings.system, scene.unit_settings.scale_length = 'METRIC', 1
    if bpy.context.window:
        bpy.context.window.scene = scene
    collection = bpy.data.collections.new('PCGT_Editable_Trees')
    scene.collection.children.link(collection)
    recipes = {}
    for species in (['PSYL','QROB'] if args.scope == 'both' else [args.scope]):
        r = make_species(species)
        r['organ_scale'] = 1.25 if species == 'PSYL' else 1.5
        model, hosts = scaffold(r, collection)
        colors = ([(.015,.045,.025),(.055,.135,.055),(.15,.26,.085)] if species == 'PSYL' else
                  [(.025,.075,.012),(.095,.22,.025),(.25,.38,.055)])
        leaf = palette_material('PCGT_Pine_Needles' if species=='PSYL' else 'PCGT_Oak_Leaves',
                                colors, 'pt_tone', bpy.data.materials['Leaf01_a'])
        bark_colors = ([(.09,.046,.025),(.22,.105,.046),(.42,.22,.10)] if species=='PSYL' else
                       [(.075,.055,.037),(.16,.125,.085),(.28,.23,.15)])
        bark = palette_material('PCGT_'+species+'_Bark', bark_colors, 'pt_bark_tone')
        organ = leaf_mesh(species, leaf)
        group = tree_group(r, hosts, organ, deform, smooth, bark)
        mod = model.modifiers.new('PCG Tree', 'NODES')
        mod.node_group = group
        assign_parameters(mod, {})
        model.location.x = -4.5 if species == 'PSYL' and args.scope=='both' else (4.5 if args.scope=='both' else 0)
        model['pt_species'] = r['latin_name']
        model['pt_status'] = 'Study v1: fixed topology; native GN shape and organ variation.'
        recipes[species] = r
    create_studio(scene)
    registry = {'schema':'pcg-plants.tree-pilot.v1', 'source': {'sha256':SOURCE_SHA,'path':SOURCE_REL},
                'blender':{'version':bpy.app.version_string,'build':bpy.app.build_hash.decode()},
                'recipes':recipes, 'limits':['Fixed topology, maximum branch order 3.',
                    'Design parameters; not calibrated biological growth or arbitrary user curve editing.',
                    'Organs are realized at the explicit personal Smooth Normal boundary.',
                    'Branches overlap at joints; no whole-tree manifold union claimed.']}
    text = bpy.data.texts.new('PCGT_Registry.json')
    text.write(json.dumps(registry, ensure_ascii=False, indent=2))
    help_text = bpy.data.texts.new('PCGT_README')
    help_text.write('TREE PILOT v1\nPCGT_Trees: select PCGT_PSYL / PCGT_QROB; edit PCG Tree modifier.\n'
                    'Geometry / Skeleton Curves / Stems / Organs / Hosts / State / Organ Instances outputs.\n'
                    'GeoTree_Personal_Reference preserves the personal source graph.\n'
                    'Structure Seed changes curve shape with fixed topology. Organ Seed never changes stems.\n'
                    'Foliage Density uses stable candidate hosts. Smooth Normal is the unchanged personal group.\n'
                    'This is a species study, not a complete growth simulation or final vegetation library.\n')
    scene['pt_registry'] = 'PCGT_Registry.json'
    active = bpy.data.objects[recipes[next(iter(recipes))]['object']]
    bpy.context.view_layer.objects.active = active
    active.select_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True)
    recovery.parent.mkdir(exist_ok=True)
    shutil.copy2(output, recovery)
    output_sha = sha(output)
    if output_sha != sha(recovery):
        raise RuntimeError('Recovery identity mismatch')
    with receipt.open('x',encoding='utf-8') as f:
        json.dump({'schema':'pcg-plants.tree-build.v1','output':str(output.relative_to(PROJECT_ROOT)),
                   'output_sha256':output_sha,'recovery':str(recovery.relative_to(PROJECT_ROOT)),
                   'source_sha256':SOURCE_SHA, 'source_unchanged':sha(source)==SOURCE_SHA,
                   'blender':registry['blender'], 'scope':args.scope,
                   'recipes':{k:{'axes':len(r['axes']),'hosts':r['host_count']} for k,r in recipes.items()}}, f, indent=2)
    print('__TREE_BUILT__', output, flush=True)


if __name__ == '__main__':
    main()
