"""Crown-level native distribution and stable juvenile leader-tip foliage."""
from __future__ import annotations

import math
import bpy
from mathutils import Vector

from pcg_plants.growth_recipe import path_attributes
from pcg_plants.growth_native_wood import deform_geometry, transform_vector
from pcg_plants.reverse_native_foliage import _indexed, _scale


def _arrays(mesh):
    result = {}
    for attr in mesh.attributes:
        if attr.domain != 'POINT' or attr.name == 'position' or attr.name.startswith('.'):
            continue
        kind = attr.data_type
        field = 'vector' if kind == 'FLOAT_VECTOR' else 'color' if kind == 'FLOAT_COLOR' else 'value'
        result[attr.name] = (kind, [tuple(getattr(v, field)) if kind in ('FLOAT_VECTOR', 'FLOAT_COLOR') else getattr(v, field) for v in attr.data])
    return result


def prepare_nursery(hosts, recipe, leaf_metadata, measured_asset):
    """Add four small coherent-card sets, absent at the reference maturity.

    These are explicit temporary young-tip hosts, not copies of a full crown.
    Each original seam group remains indivisible inside each nursery slot.
    """
    mesh = hosts.data
    old_count = len(mesh.vertices)
    source_group = recipe['growth']['nursery']['group']
    ids = [item.value for item in mesh.attributes['pcr_host_id'].data]
    selected = [i for i, identity in enumerate(ids) if identity == source_group]
    if not selected:
        raise ValueError('Nursery coherent source group is missing')
    columns = _arrays(mesh)
    copies = [i for _ in range(4) for i in selected]
    new = bpy.data.meshes.new(mesh.name + '_With_Juvenile_Hosts')
    new.from_pydata([tuple(v.co) for v in mesh.vertices] + [(0., 0., 0.)] * len(copies), [], [])
    root_axis = recipe['growth']['leader_axes'][0]
    axis = next(a for a in recipe['axes'] if a['id'] == root_axis)
    path = path_attributes(recipe, root_axis, 0.)
    by_component = {row['component_index']: row for row in measured_asset['family_instances']}
    family = {row['family_index']: row for row in measured_asset['families']}
    radius = 0.
    for index in selected:
        component = int(columns['pcr_component'][1][index])
        record = by_component[component]
        from mathutils import Matrix
        matrix = Matrix(record['matrix'])
        pivot = Vector(record['group_pivot'])
        template = family[record['family_index']]
        for p, residual in zip(template['vertices'], record['vertex_offsets']):
            radius = max(radius, (matrix @ (Vector(p) + Vector(residual)) - pivot).length)
    nursery_size = float(recipe['height']) * .065 / max(radius, .001)
    columns['pg_nursery'] = ('INT', [0] * old_count)
    columns['pg_nursery_slot'] = ('INT', [-1] * old_count)
    columns['pg_nursery_size'] = ('FLOAT', [1.] * old_count)
    overrides = {}
    for name, (kind, values) in columns.items():
        values = list(values) + [values[index] for index in copies]
        for offset, original in enumerate(copies):
            index, slot = old_count + offset, offset // len(selected)
            if name == 'pg_nursery':
                value = 1
            elif name == 'pg_nursery_slot':
                value = slot
            elif name == 'pg_nursery_size':
                value = nursery_size
            elif name in ('pg_cluster', 'pg_cluster_part', 'pcr_host_id'):
                value = 100000 + slot
            elif name == 'pcr_component':
                value = 100000 + slot * 10000 + int(values[original])
            elif name in ('pg_cluster_delta', 'pg_attach_offset', 'pg_cluster_pivot'):
                value = (0., 0., 0.)
            elif name in ('pg_axis', 'pcr_axis'):
                value = root_axis
            elif name in ('pg_u', 'pg_birth'):
                value = 0.
            elif name == 'pg_prev_u':
                value = -1.
            elif name == 'pg_end':
                value = axis['growth']['end']
            elif name == 'pg_role':
                value = 0
            elif name == 'pg_part':
                value = axis['growth']['part_id']
            else:
                value = None
                for level in range(recipe['max_depth']):
                    for key in ('axis', 'u', 'root_offset', 'axis_root', 'role', 'birth', 'end', 'part'):
                        if name == 'pg_' + key + str(level):
                            value = path[level][key] if level < len(path) else (
                                -1 if key in ('axis', 'role', 'part') else (0., 0., 0.) if key in ('root_offset', 'axis_root') else 1. if key == 'end' else 0.)
            if value is not None:
                values[index] = value
        attr = new.attributes.new(name, kind, 'POINT')
        field = 'vector' if kind == 'FLOAT_VECTOR' else 'color' if kind == 'FLOAT_COLOR' else 'value'
        attr.data.foreach_set(field, [c for row in values for c in row] if kind in ('FLOAT_VECTOR', 'FLOAT_COLOR') else values)
    hosts.data = new
    representatives, seen = [], set()
    for item in new.attributes['pg_cluster_part'].data:
        representatives.append(int(item.value not in seen))
        seen.add(item.value)
    attr = new.attributes.new('pg_representative', 'INT', 'POINT')
    attr.data.foreach_set('value', representatives)
    recipe['growth']['nursery'].update(source_group=source_group, copies=4,
                                      source_components=[int(columns['pcr_component'][1][i]) for i in selected],
                                      temporary_components=len(copies), active_until=.58,
                                      mature_components=0, scale=nursery_size)
    return hosts


def clamp(g, value):
    return g.math('MINIMUM', 1., g.math('MAXIMUM', 0., value))


def smooth(g, value):
    t = clamp(g, value)
    return g.math('MULTIPLY', g.math('MULTIPLY', t, t), g.math('SUBTRACT', 3., g.math('MULTIPLY', 2., t)))


def choose(g, flag, false, true, kind='FLOAT'):
    node = g.node('GeometryNodeSwitch', input_type=kind)
    g.put(node.inputs['Switch'], flag)
    g.put(node.inputs['False'], false)
    g.put(node.inputs['True'], true)
    return node.outputs[0]


def build_foliage(g, inp, hosts, prototypes, recipe, ref_curves, smooth_normal, material, debug, semantic=0.):
    info = g.node('GeometryNodeObjectInfo', 'Component hosts with semantic crown ownership', transform_space='ORIGINAL')
    info.inputs['Object'].default_value = hosts
    geometry = distribute_foliage(g, inp, info.outputs['Geometry'], recipe, ref_curves, debug, semantic)
    families = family_instances(g, prototypes)
    return surface_foliage(g, inp, geometry, families, int(hosts['max_family_vertices']), smooth_normal, material)


def family_instances(g, prototypes):
    """Read-only, order-preserving source family stream."""
    join = g.node('GeometryNodeJoinGeometry', 'Shared measured small leaf families')
    for obj in reversed(prototypes):
        node = g.node('GeometryNodeObjectInfo', obj.name, transform_space='ORIGINAL')
        node.inputs['Object'].default_value = obj
        node.inputs['As Instance'].default_value = True
        g.put(join.inputs['Geometry'], node.outputs['Geometry'])
    return join.outputs['Geometry']


def distribute_foliage(g, inp, source_hosts, recipe, ref_curves, debug, semantic=0., deformer=None):
    """POINT-domain crown placement; finish all random choices before realize.

    A modular caller provides the same shared deformer used by the wood.
    Only its Extra U socket is a field; scalar controls remain constants.
    """
    inputs = inp.outputs
    nursery = g.attr('pg_nursery', 'INT')
    cluster = g.attr('pg_cluster_part', 'INT')
    variation, seed = inputs['Foliage Variation'], inputs['Foliage Seed']
    shift = g.math('MULTIPLY', g.random(cluster, seed, -.12, .12, 11101), variation)
    shift = choose(g, nursery, shift, 0.)
    staged = g.store(source_hosts, 'pg_tip_follow', 1., 'FLOAT')
    geometry = (deform_geometry(g, staged, inp, recipe, ref_curves, extra_u=shift)
                if deformer is None else deformer(staged, shift))
    # Main hosts wait until the branch reaches the actual shifted anchor. The
    # nursery follows its growing leader tip and has its own bounded envelope.
    age = inputs['Growth']
    born = g.attr('pg_host_birth')
    fade = smooth(g, g.math('DIVIDE', g.math('SUBTRACT', age, born),
                           g.math('MAXIMUM', .00001, g.math('MINIMUM', .10, g.math('SUBTRACT', 1., born)))))
    young_in = smooth(g, g.math('DIVIDE', g.math('SUBTRACT', age, .02), .12))
    young_out = g.math('SUBTRACT', 1., smooth(g, g.math('DIVIDE', g.math('SUBTRACT', age, .36), .22)))
    nursery_fade = g.math('MULTIPLY', young_in, young_out)
    visibility = choose(g, nursery, fade, nursery_fade)
    occupancy = g.random(cluster, seed, .000001, .999999, 11102)
    keep = g.math('MULTIPLY', g.attr('pg_alive'), g.math('LESS_THAN', occupancy, inputs['Foliage Density']))
    keep = g.math('MULTIPLY', keep, g.math('GREATER_THAN', visibility, .00001))
    delete = g.node('GeometryNodeDeleteGeometry', 'Stable crown occupancy and continuous birth', domain='POINT', mode='ALL')
    g.put(delete.inputs['Geometry'], geometry)
    g.put(delete.inputs['Selection'], g.math('LESS_THAN', keep, .5))
    geometry = delete.outputs['Geometry']
    roll = g.math('MULTIPLY', g.random(cluster, seed, -.55, .55, 11103), variation)
    slot_angle = g.math('MULTIPLY', g.attr('pg_nursery_slot', 'INT'), math.pi * .5)
    roll = choose(g, nursery, roll, slot_angle)
    group_roll = g.math('MULTIPLY', g.random(g.attr('pcr_host_id', 'INT'), seed, -.10, .10, 11104), variation)
    angle = g.math('ADD', roll, group_roll)
    size = g.math('ADD', 1., g.math('MULTIPLY', g.random(cluster, seed, -.18, .18, 11105), variation))
    size = g.math('MULTIPLY', size, inputs['Foliage Scale'])
    size = g.math('MULTIPLY', size, visibility)
    size = g.math('MULTIPLY', size, g.attr('pg_nursery_size'))
    geometry = g.store(geometry, 'pg_leaf_size', size)
    geometry = g.store(geometry, 'pg_leaf_roll', angle)
    geometry = g.store(geometry, 'pg_leaf_visible', visibility)
    geometry = g.store(geometry, 'pgr_pivot', g.node('GeometryNodeInputPosition').outputs['Position'], 'FLOAT_VECTOR')
    palette = g.node('FunctionNodeCombineColor', 'Stable crown ownership colors', mode='HSV')
    g.put(palette.inputs[0], g.random(cluster, 19, 0., 1., 11110))
    palette.inputs[1].default_value = .72
    palette.inputs[2].default_value = .85
    leaf_color = choose(g, semantic, inputs['Leaf Color'], palette.outputs[0], 'RGBA')
    geometry = g.store(geometry, 'pcr_leaf_color', leaf_color, 'FLOAT_COLOR')
    geometry = g.store(geometry, 'pcr_debug', choose(g, semantic, debug, 1.))
    return geometry


def surface_foliage(g, inp, geometry, families, maximum, smooth_normal, material):
    """Host/family assembly, measured affine card reconstruction and shading.

    Inputs retain captured host identity, frame, occupancy and appearance.
    This stage does not generate seeds or change crown placement.
    """
    inputs = inp.outputs
    age = inputs['Growth']
    instances = g.node('GeometryNodeInstanceOnPoints', 'Family selection on crown component hosts')
    g.put(instances.inputs['Points'], geometry)
    g.put(instances.inputs['Instance'], families)
    instances.inputs['Pick Instance'].default_value = True
    g.put(instances.inputs['Instance Index'], g.attr('pcr_family', 'INT'))
    realize = g.node('GeometryNodeRealizeInstances', 'Bounded measured-card assembly boundary')
    g.put(realize.inputs['Geometry'], instances.outputs['Instances'])
    canonical = g.vector('ADD', g.attr('pcr_canonical', 'FLOAT_VECTOR'),
                         _scale(g, _indexed(g, 'pcr_residual_', maximum), inputs['Source Shape']))
    split = g.node('ShaderNodeSeparateXYZ', 'Canonical vertex and measured residual')
    g.put(split.inputs['Vector'], canonical)
    affine = (0., 0., 0.)
    for axis in 'XYZ':
        affine = g.vector('ADD', affine, _scale(g, g.attr('pcr_affine_' + axis.lower(), 'FLOAT_VECTOR'), split.outputs[axis]))
    spread = g.math('ADD', .3, g.math('MULTIPLY', .7, g.math('SQRT', age)))
    delta = _scale(g, g.attr('pg_cluster_delta', 'FLOAT_VECTOR'), spread)
    # Leaf size is largely independent of whole-tree longitudinal growth.
    organ = g.math('ADD', .65, g.math('MULTIPLY', .35, g.math('SQRT', age)))
    # A source coherent card may consist of disconnected UV-seam components.
    # Their component translation and affine shape must share one scale so
    # coincident edge vertices keep cancelling to the same position.
    delta = g.vector('ADD', delta, _scale(g, g.vector('ADD',
                         g.attr('pcr_offset', 'FLOAT_VECTOR'), affine), organ))
    delta = _scale(g, delta, g.attr('pg_leaf_size'))
    delta = g.rotate(delta, g.attr('pg_leaf_roll'))
    frame = [g.attr('pg_frame_' + a, 'FLOAT_VECTOR') for a in 'xyz']
    delta = transform_vector(g, delta, frame)
    dimensions = g.combine(inputs['Width Scale'], inputs['Width Scale'], inputs['Height Scale'])
    delta = g.vector('MULTIPLY', delta, dimensions)
    pos = g.node('GeometryNodeSetPosition', 'Crown offsets and exact measured component shape')
    g.put(pos.inputs['Geometry'], realize.outputs['Geometry'])
    g.put(pos.inputs['Position'], g.vector('ADD', g.attr('pgr_pivot', 'FLOAT_VECTOR'), delta))
    result = pos.outputs['Geometry']
    normal = transform_vector(g, g.rotate(_indexed(g, 'pcr_normal_', maximum), g.attr('pg_leaf_roll')), frame)
    normal = g.vector('DIVIDE', normal, dimensions)
    result = g.store(result, 'Normal', normal, 'FLOAT_VECTOR')
    result = g.store(result, '法线', normal, 'FLOAT_VECTOR')
    result = g.store(result, 'pcr_source_vertex', _indexed(g, 'pcr_source_', maximum, 'INT'), 'INT')
    sn = g.group(smooth_normal, 'Unchanged personal Smooth Normal')
    g.put(sn.inputs['Input'], result)
    sn.inputs['Normal Name'].default_value = 'Normal'
    g.put(sn.inputs['Scale'], inputs['Normal Scale'])
    result = g.switch(inputs['Smooth Normal'], result, sn.outputs['Output'])
    mat = g.node('GeometryNodeSetMaterial', 'Packed reference atlas and uniform leaf albedo')
    g.put(mat.inputs['Geometry'], result)
    g.put(mat.inputs['Material'], material)
    return {'Foliage': mat.outputs['Geometry'], 'Hosts': geometry, 'Family Instances': instances.outputs['Instances']}
