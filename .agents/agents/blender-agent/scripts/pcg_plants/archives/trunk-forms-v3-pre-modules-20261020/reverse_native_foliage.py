"""Native, component-level reconstruction of measured reference foliage.

Only UV/topology families become mesh prototypes. A component host retains its
full affine columns (including shear), measured vertex residuals and source
normals. Shared geometry/UV seam groups move and disappear together. The live
graph has no Python callbacks and never deforms a whole source crown mesh.
"""
from __future__ import annotations

import bpy
from mathutils import Matrix, Vector

from pcg_plants.reverse_native_wood import path_parts, deform_geometry, nearest_attachment


def _attribute(mesh, name, values, kind='FLOAT_VECTOR'):
    attr = mesh.attributes.new(name, kind, 'POINT')
    if kind == 'FLOAT_VECTOR':
        attr.data.foreach_set('vector', [float(v) for row in values for v in row])
    else:
        attr.data.foreach_set('value', values)
    return attr


def _object(name, vertices, faces=()):
    mesh = bpy.data.meshes.new(name + '_Mesh')
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    obj.use_fake_user = True
    return obj


def prepare_foliage(asset, wood_recipe, material, leaf_to_local=None):
    """Prepare shared families and one host per measured connected component.

    ``leaf_to_local`` maps source-object-local points to generator-local points.
    Omitting it means those two spaces already agree. Its linear part may have
    arbitrary nonzero affine scale/shear; vector normals use inverse transpose.
    The returned objects need no scene link; native Object Info owns references.
    """
    transform = Matrix(leaf_to_local) if leaf_to_local is not None else Matrix.Identity(4)
    linear = transform.to_3x3()
    if abs(linear.determinant()) < 1e-12:
        raise ValueError('leaf_to_local must be an invertible affine transform')
    normal_transform = linear.inverted().transposed()
    key = asset['key']
    families = sorted(asset['families'], key=lambda f: f['family_index'])
    if [f['family_index'] for f in families] != list(range(len(families))):
        raise ValueError('Family indices must be dense and zero based')
    prototypes = []
    for family in families:
        obj = _object('.PCR_' + key + '_Family_' + str(family['family_index']),
                      family['vertices'], family['faces'])
        if material is not None:
            obj.data.materials.append(material)
        uv = obj.data.uv_layers.new(name=asset.get('uv_layer') or 'uv_0')
        uv.active_render = True
        for polygon, uv_face in zip(obj.data.polygons, family['uvs']):
            polygon.use_smooth = True
            for loop, value in zip(polygon.loop_indices, uv_face):
                uv.data[loop].uv = value
        _attribute(obj.data, 'pcr_vertex', list(range(len(family['vertices']))), 'INT')
        _attribute(obj.data, 'pcr_canonical', family['vertices'])
        obj['role'] = 'Shared measured UV/topology family; not a whole crown'
        obj['family_index'] = family['family_index']
        prototypes.append(obj)

    instances = sorted(asset['family_instances'], key=lambda i: i['component_index'])
    maximum = max(len(f['vertices']) for f in families)
    depth = wood_recipe['max_depth']
    groups = {}
    for item in instances:
        identity = int(item['group_id'])
        if identity not in groups:
            point = transform @ Vector(item['group_pivot'])
            attachment = nearest_attachment(wood_recipe, tuple(point))
            parts, path = path_parts(wood_recipe, attachment['axis_id'], point)
            if len(path) > depth:
                raise ValueError('wood max_depth is smaller than an attachment path')
            groups[identity] = dict(id=identity, pivot=list(point), parts=parts, path=path,
                                    axis=attachment['axis_id'], u=attachment['u'],
                                    anchor=attachment['position'],
                                    offset=list(point - Vector(attachment['position'])),
                                    distance=attachment['distance'])

    columns = {name: [] for name in ['pcr_host_id', 'pcr_component', 'pcr_family', 'pcr_axis']}
    columns.update({name: [] for name in ['pcr_group_source', 'pcr_affine_x', 'pcr_affine_y',
                                        'pcr_affine_z', 'pcr_offset']})
    columns['pcr_host_u'] = []
    for level in range(depth):
        columns['pcr_vec' + str(level)] = []
        columns['pcr_path' + str(level)] = []
    for vertex in range(maximum):
        for prefix in ['pcr_residual_', 'pcr_normal_']:
            columns[prefix + str(vertex)] = []
        columns['pcr_source_' + str(vertex)] = []
    positions = []
    for item in instances:
        group = groups[int(item['group_id'])]
        pivot = Vector(group['pivot'])
        positions.append(tuple(pivot))
        affine = transform @ Matrix(item['matrix'])
        for name, value in [('pcr_host_id', group['id']), ('pcr_component', item['component_index']),
                            ('pcr_family', item['family_index']), ('pcr_axis', group['axis']),
                            ('pcr_host_u', group['u']), ('pcr_group_source', tuple(pivot)),
                            ('pcr_offset', tuple(affine.translation - pivot))]:
            columns[name].append(value)
        for index, axis in enumerate('xyz'):
            columns['pcr_affine_' + axis].append(tuple(affine.to_3x3().col[index]))
        for level in range(depth):
            columns['pcr_vec' + str(level)].append(group['parts'][level] if level < len(group['parts']) else (0., 0., 0.))
            columns['pcr_path' + str(level)].append(group['path'][level] if level < len(group['path']) else -1)
        offsets = item['vertex_offsets']
        normals = item.get('source_point_attributes', {}).get('法线')
        if normals is None or len(normals) != len(offsets):
            raise ValueError('Measured source 法线 must exist for each component vertex')
        for vertex in range(maximum):
            valid = vertex < len(offsets)
            columns['pcr_residual_' + str(vertex)].append(offsets[vertex] if valid else (0., 0., 0.))
            # Do not normalize here: the baseline should preserve source vector
            # magnitudes as well as directions. The material may normalize.
            columns['pcr_normal_' + str(vertex)].append(tuple(normal_transform @ Vector(normals[vertex])) if valid else (0., 0., 0.))
            columns['pcr_source_' + str(vertex)].append(item['source_vertex_indices'][vertex] if valid else -1)
    hosts = _object('.PCR_' + key + '_Component_Hosts', positions)
    integer = {'pcr_host_id', 'pcr_component', 'pcr_family', 'pcr_axis'}
    for name, values in columns.items():
        kind = 'INT' if name in integer or name.startswith(('pcr_path', 'pcr_source_')) else (
            'FLOAT' if name == 'pcr_host_u' else 'FLOAT_VECTOR')
        _attribute(hosts.data, name, values, kind)
    hosts['max_family_vertices'] = maximum
    hosts['role'] = 'Measured component hosts; shared seam group is the variation and density identity'
    metadata = dict(key=key, component_count=len(instances), family_count=len(families),
                    coherent_group_count=len(groups), max_family_vertices=maximum,
                    leaf_to_local=[list(row) for row in transform],
                    uv_layer=asset.get('uv_layer') or 'uv_0',
                    coordinate_space='generator_local', groups=list(groups.values()),
                    components=[dict(component=i['component_index'], family=i['family_index'],
                                     group=i['group_id'], source_vertex_indices=i['source_vertex_indices'],
                                     source_polygon_indices=i['source_polygon_indices']) for i in instances],
                    shape_contract='family canonical + per-component full affine + measured per-vertex residual',
                    instance_output='Pre-affine family-instance diagnostic; final cards realize before measured affine deformation')
    return hosts, prototypes, metadata


def _scale(g, vector, factor):
    node = g.node('ShaderNodeVectorMath', 'Scale vector', operation='SCALE')
    g.put(node.inputs[0], vector)
    g.put(node.inputs['Scale'], factor)
    return node.outputs['Vector']


def _indexed(g, prefix, count, kind='VECTOR'):
    node = g.node('GeometryNodeIndexSwitch', 'Measured per-vertex ' + prefix, data_type=kind)
    while len(node.index_switch_items) < count:
        node.index_switch_items.new()
    while len(node.index_switch_items) > count:
        node.index_switch_items.remove(node.index_switch_items[-1])
    g.put(node.inputs['Index'], g.attr('pcr_vertex', 'INT'))
    for index in range(count):
        g.put(node.inputs[index + 1], g.attr(prefix + str(index), 'INT' if kind == 'INT' else 'FLOAT_VECTOR'))
    return node.outputs['Output']


def build_foliage(g, inp, hosts, prototypes, wood_recipe, smooth, material, debug=None):
    """Append live family assembly, hierarchical attachment and leaf variation."""
    inputs = inp.outputs if hasattr(inp, 'outputs') else inp
    info = g.node('GeometryNodeObjectInfo', 'Measured component hosts', transform_space='ORIGINAL')
    info.inputs['Object'].default_value = hosts
    geometry = deform_geometry(g, info.outputs['Geometry'], inp, wood_recipe['max_depth'])
    position = g.node('GeometryNodeInputPosition', 'Moved coherent-group pivot')
    geometry = g.store(geometry, 'pcr_pivot', position.outputs['Position'], 'FLOAT_VECTOR')
    identity = g.attr('pcr_host_id', 'INT')
    occupancy = g.random(identity, inputs['Foliage Seed'], 0., 1., 7101)
    delete = g.node('GeometryNodeDeleteGeometry', 'Coherent seam-group occupancy', domain='POINT', mode='ALL')
    g.put(delete.inputs['Geometry'], geometry)
    g.put(delete.inputs['Selection'], g.math('GREATER_THAN', occupancy, inputs['Foliage Density']))
    geometry = delete.outputs['Geometry']
    roll = g.math('MULTIPLY', g.random(identity, inputs['Foliage Seed'], -.8, .8, 7102), inputs['Foliage Variation'])
    size = g.math('ADD', 1., g.math('MULTIPLY', g.random(identity, inputs['Foliage Seed'], -.15, .15, 7103), inputs['Foliage Variation']))
    geometry = g.store(geometry, 'pcr_roll', roll)
    geometry = g.store(geometry, 'pcr_foliage_size', g.math('MULTIPLY', size, inputs['Foliage Scale']))
    geometry = g.store(geometry, 'pcr_leaf_color', inputs['Leaf Color'], 'FLOAT_COLOR')
    geometry = g.store(geometry, 'pcr_debug', 0 if debug is None else debug)
    # This diagnostic intentionally exposes shared templates before the
    # per-component affine/residual operation, rather than claiming final
    # exact cards remain undeformed native instances.
    join = g.node('GeometryNodeJoinGeometry', 'Shared UV/topology family templates')
    # Join Geometry's multi-input links enumerate newly added instances in
    # reverse order in Blender 5.2. Reverse insertion keeps Instance Index
    # equal to the explicitly dense measured family index.
    for obj in reversed(prototypes):
        node = g.node('GeometryNodeObjectInfo', obj.name, transform_space='ORIGINAL')
        node.inputs['Object'].default_value = obj
        node.inputs['As Instance'].default_value = True
        g.put(join.inputs['Geometry'], node.outputs['Geometry'])
    instance = g.node('GeometryNodeInstanceOnPoints', 'Family selection per measured component')
    g.put(instance.inputs['Points'], geometry)
    g.put(instance.inputs['Instance'], join.outputs['Geometry'])
    instance.inputs['Pick Instance'].default_value = True
    g.put(instance.inputs['Instance Index'], g.attr('pcr_family', 'INT'))
    realize = g.node('GeometryNodeRealizeInstances', 'Explicit boundary for measured card deformation')
    g.put(realize.inputs['Geometry'], instance.outputs['Instances'])
    maximum = int(hosts['max_family_vertices'])
    residual = _scale(g, _indexed(g, 'pcr_residual_', maximum), inputs['Source Shape'])
    canonical = g.vector('ADD', g.attr('pcr_canonical', 'FLOAT_VECTOR'), residual)
    separate = g.node('ShaderNodeSeparateXYZ', 'Family canonical vertex plus measured residual')
    g.put(separate.inputs['Vector'], canonical)
    affine = None
    for axis in 'XYZ':
        column = _scale(g, g.attr('pcr_affine_' + axis.lower(), 'FLOAT_VECTOR'), separate.outputs[axis])
        affine = column if affine is None else g.vector('ADD', affine, column)
    delta = g.vector('ADD', affine, g.attr('pcr_offset', 'FLOAT_VECTOR'))
    delta = _scale(g, delta, g.attr('pcr_foliage_size'))
    angle = g.math('ADD', g.attr('pcr_angle'), g.attr('pcr_roll'))
    dimensions = g.combine(inputs['Width Scale'], inputs['Width Scale'], inputs['Height Scale'])
    delta = g.vector('MULTIPLY', g.rotate(delta, angle), dimensions)
    setpos = g.node('GeometryNodeSetPosition', 'Exact measured affine/residual reconstruction')
    g.put(setpos.inputs['Geometry'], realize.outputs['Geometry'])
    g.put(setpos.inputs['Position'], g.vector('ADD', g.attr('pcr_pivot', 'FLOAT_VECTOR'), delta))
    final = setpos.outputs['Geometry']
    normal = g.vector('DIVIDE', g.rotate(_indexed(g, 'pcr_normal_', maximum), angle), dimensions)
    final = g.store(final, 'Normal', normal, 'FLOAT_VECTOR')
    final = g.store(final, '法线', normal, 'FLOAT_VECTOR')
    final = g.store(final, 'pcr_source_vertex', _indexed(g, 'pcr_source_', maximum, 'INT'), 'INT')
    if smooth is not None:
        node = g.group(smooth, 'Original personal Smooth Normal, unchanged')
        g.put(node.inputs['Input'], final)
        node.inputs['Normal Name'].default_value = 'Normal'
        g.put(node.inputs['Scale'], inputs['Normal Scale'])
        final = g.switch(inputs['Smooth Normal'], final, node.outputs['Output'])
    if material is not None:
        node = g.node('GeometryNodeSetMaterial', 'Reference atlas, uniform leaf colour')
        g.put(node.inputs['Geometry'], final)
        node.inputs['Material'].default_value = material
        final = node.outputs['Geometry']
    return {'Foliage': final, 'Hosts': geometry, 'Family Instances': instance.outputs['Instances']}
