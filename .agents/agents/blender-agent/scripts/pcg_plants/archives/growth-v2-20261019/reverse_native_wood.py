"""Native curve reconstruction of measured reference-tree branch axes.

The input is the v5 wood report, whose coordinates are explicitly source
world-space.  Every generated point is rebuilt from a hierarchy of measured
axis contributions; the reference wood mesh is neither retained nor deformed.
This module creates datablocks and node graphs only, and never saves a file.
"""
from copy import deepcopy
import math

import bpy
from mathutils import Vector


def arc_position(points, u):
    """Return position, tangent, segment and blend at normalized arc length."""
    xyz = [Vector(p[:3]) for p in points]
    if len(xyz) < 2:
        raise ValueError('An axis requires at least two measured points')
    lengths = [(b - a).length for a, b in zip(xyz, xyz[1:])]
    total = sum(lengths)
    if total <= 1e-12:
        raise ValueError('An axis has zero measured length')
    seek = min(1.0, max(0.0, float(u))) * total
    walked = 0.0
    for index, length in enumerate(lengths):
        if length <= 1e-12:
            continue
        if walked + length >= seek or index == len(lengths) - 1:
            blend = min(1.0, max(0.0, (seek - walked) / length))
            return (xyz[index].lerp(xyz[index + 1], blend),
                    (xyz[index + 1] - xyz[index]).normalized(), index, blend)
        walked += length
    # Trailing coincident points cannot furnish a direction; use the last
    # non-degenerate segment, while preserving the measured endpoint.
    index = max(i for i, length in enumerate(lengths) if length > 1e-12)
    return xyz[-1], (xyz[index + 1] - xyz[index]).normalized(), index, 1.0


def path_parts(recipe, axis_id, point_local):
    """Decompose a generator-local point into ancestor-axis contributions.

    Returns ``(parts, path)``: lists of XYZ tuples and corresponding axis IDs,
    ordered root to current axis.  Their vector sum equals ``point_local``.
    Inferred detached branch roots keep their measured parent-relative offset.
    """
    axes = {int(axis['id']): axis for axis in recipe['axes']}

    def walk(identity, point, visiting):
        if identity in visiting:
            raise ValueError('Cycle in measured branch hierarchy')
        axis = axes[identity]
        parent = int(axis['parent'])
        if parent < 0:
            return [tuple(point)], [identity]
        if parent not in axes:
            raise ValueError('Missing parent axis: ' + str(parent))
        anchor = arc_position(axes[parent]['world_points'], axis['parent_u'])[0]
        parts, path = walk(parent, anchor, visiting | {identity})
        return parts + [tuple(Vector(point) - anchor)], path + [identity]

    return walk(int(axis_id), Vector(point_local), set())


def nearest_attachment(recipe, point_local):
    """Nearest measured axis and explicit host offset, in generator space."""
    point = Vector(point_local)
    best = None
    for axis in recipe['axes']:
        xyz = [Vector(p[:3]) for p in axis['world_points']]
        lengths = [(b - a).length for a, b in zip(xyz, xyz[1:])]
        total, walked = sum(lengths), 0.0
        for index, (a, b, length) in enumerate(zip(xyz, xyz[1:], lengths)):
            if length <= 1e-12:
                continue
            blend = min(1.0, max(0.0, (point - a).dot(b - a) / (length * length)))
            position = a.lerp(b, blend)
            distance = (point - position).length
            if best is None or distance < best['distance']:
                best = {'axis': int(axis['id']), 'axis_id': int(axis['id']),
                        'u': (walked + blend * length) / total,
                        'point': tuple(position), 'position': tuple(position),
                        'tangent': tuple((b - a).normalized()),
                        'offset': tuple(point - position), 'distance': distance,
                        'segment': index, 't': blend}
            walked += length
    if best is None:
        raise ValueError('No non-degenerate measured axis available')
    return best


def _attribute(mesh, name, values, kind):
    attribute = mesh.attributes.new(name=name, type=kind, domain='POINT')
    if kind == 'FLOAT_VECTOR':
        attribute.data.foreach_set('vector', [float(x) for row in values for x in row])
    else:
        attribute.data.foreach_set('value', values)


def _weld_points(vertices, tolerance=1e-5):
    """Same deterministic seam-collapse order as reverse_wood._weld."""
    lookup, welded = {}, []
    for vertex in vertices:
        key = tuple(round(float(v) / tolerance) for v in vertex)
        if key not in lookup:
            lookup[key] = len(welded)
            welded.append(tuple(float(v) for v in vertex))
    return welded


def _sample_section(offsets, x, y, count, radius):
    """Sample a measured star-shaped section by angular polygon intersection.

    Each sampled offset retains the source section's longitudinal component.
    This does not copy source faces and is not a general fork-surface solver.
    """
    angular = {}
    for offset in offsets:
        a, b = offset.dot(x), offset.dot(y)
        if a * a + b * b <= 1e-20:
            continue
        angle = math.atan2(b, a) % math.tau
        key = round(angle, 8)
        # At a non-star-shaped fork, a ray can have several source vertices.
        # The outer radial sample preserves the external silhouette explicitly.
        old = angular.get(key)
        if old is None or a * a + b * b > old[1]:
            angular[key] = (angle, a * a + b * b, offset)
    ordered = sorted(angular.values(), key=lambda item: item[0])
    result = []
    if len(ordered) < 3:
        # Point tips collapse to zero. A rare two-point section is a measured
        # collapsed strip, for which a closed ring is not authoritative.
        return [tuple((x * math.cos(math.tau * j / count) +
                       y * math.sin(math.tau * j / count)) * radius)
                for j in range(count)], len(ordered) < 3 and radius > 1e-8
    for index in range(count):
        angle = math.tau * index / count
        for j, current in enumerate(ordered):
            following = ordered[(j + 1) % len(ordered)]
            low, high = current[0], following[0]
            if j == len(ordered) - 1:
                high += math.tau
            target = angle if angle >= low else angle + math.tau
            if low <= target <= high:
                a, b = current[2], following[2]
                direction = x * math.cos(angle) + y * math.sin(angle)
                # Intersect the projected source polygon edge with this ray;
                # interpolation of full XYZ keeps non-planar measured detail.
                da = direction.dot(x) * a.dot(y) - direction.dot(y) * a.dot(x)
                edge = b - a
                de = direction.dot(x) * edge.dot(y) - direction.dot(y) * edge.dot(x)
                blend = -da / de if abs(de) > 1e-12 else (target - low) / max(high - low, 1e-12)
                result.append(tuple(a.lerp(b, min(1., max(0., blend)))))
                break
        else:
            raise ValueError('Measured profile angular interval was not found')
    return result, False


def _profiles(asset, recipe, source_vertices, count):
    """Recover new fixed-resolution ring profiles from measured sections."""
    welded = _weld_points(source_vertices) if source_vertices is not None else None
    sections = asset['sections']
    diagnostics = {'resolution': count, 'source_available': welded is not None,
                   'sections': 0, 'collapsed_section_fallbacks': 0,
                   'shared_fork_radius_adjustments': 0, 'max_axial_span_over_radius': 0.,
                   'method': '12 angular samples of measured section polygon; new ring loft topology',
                   'limits': ['Angular resampling approximates original section corners.',
                              'Non-planar section offsets are retained; connected fork surfaces are independent overlapping lofts.',
                              'A radial outer envelope cannot preserve non-star-shaped section interiors.',
                              'One two-point section uses its measured mean-radius circle; point tips collapse to zero.',
                              'Shared connected-fork roots scale their common section to the recovered child-root radius.']}
    for axis, source_axis in zip(recipe['axes'], asset['axes']):
        source_points = source_axis['world_points']
        xyz = [Vector(p[:3]) for p in axis['world_points']]
        measured_profiles, circular_profiles = [], []
        previous_x = None
        for node, (point, section_id) in enumerate(zip(xyz, source_axis['source_section_nodes'])):
            section = sections[section_id]
            raw = [Vector([welded[i][k] - float(source_points[node][k]) for k in range(3)])
                   for i in section['vertices']] if welded is not None else []
            if welded is not None:
                center = [sum(welded[i][k] for i in section['vertices']) / len(section['vertices'])
                          for k in range(3)]
                if max(abs(center[k] - section['center'][k]) for k in range(3)) > 2e-5:
                    raise ValueError('Source vertices do not match measured welded sections')
            if node == 0:
                tangent = xyz[1] - point
            elif node == len(xyz) - 1:
                tangent = point - xyz[node - 1]
            else:
                tangent = xyz[node + 1] - xyz[node - 1]
            if tangent.length <= 1e-10:
                tangent = Vector((0., 0., 1.))
            tangent.normalize()
            if previous_x is None:
                candidates = [v - tangent * v.dot(tangent) for v in raw]
                direction = max(candidates, key=lambda v: v.length_squared) if candidates else Vector((1., 0., 0.))
            else:
                direction = previous_x - tangent * previous_x.dot(tangent)
            if direction.length <= 1e-7:
                reference = Vector((1., 0., 0.)) if abs(tangent.x) < .8 else Vector((0., 1., 0.))
                direction = reference - tangent * reference.dot(tangent)
            x = direction.normalized()
            y = tangent.cross(x).normalized()
            previous_x = x
            physical_radius = float(source_points[node][3])
            circular = [tuple((x * math.cos(math.tau * j / count) +
                               y * math.sin(math.tau * j / count)) * physical_radius)
                        for j in range(count)]
            if raw:
                section_radius = float(section['radius'])
                if node == 0 and source_axis['attachment_method'] == 'measured_connected_fork' and section_radius > 1e-10:
                    raw = [v * (physical_radius / section_radius) for v in raw]
                    diagnostics['shared_fork_radius_adjustments'] += 1
                measured, fallback = _sample_section(raw, x, y, count, physical_radius)
                diagnostics['collapsed_section_fallbacks'] += int(fallback)
                axial = [v.dot(tangent) for v in raw]
                if physical_radius > 1e-8:
                    diagnostics['max_axial_span_over_radius'] = max(
                        diagnostics['max_axial_span_over_radius'],
                        (max(axial) - min(axial)) / physical_radius)
            else:
                measured = circular
            diagnostics['sections'] += 1
            measured_profiles.append(measured)
            circular_profiles.append(circular)
        axis['profile_offsets'] = measured_profiles
        axis['circular_profile_offsets'] = circular_profiles
    return diagnostics


def prepare_wood(v5_asset, source_vertices=None):
    """Create an editable point scaffold and a JSON-serializable local recipe.

    Both ``points`` and ``world_points`` in returned axes use generator-local
    XYZ with measured radius as element four.  ``root_origin_world`` is the
    only translation required to return these points to source world space.
    """
    # Subtract source offsets in Python double precision before handing local
    # points to Blender's float32 vectors.  A source tree can sit tens of metres
    # from the origin while its individual leaf/branch details are millimetres.
    root = tuple(float(value) for value in v5_asset['root_origin_world'])
    recipe = {'key': v5_asset['key'], 'schema': 'pcg-plants.reverse-native-wood.v1',
              'coordinate_space': 'generator-local; source world minus root_origin_world',
              'root_origin_world': list(root), 'axes': [],
              'source_object': deepcopy(v5_asset.get('source_object', {})),
              'limits': deepcopy(v5_asset.get('limits', [])),
              'source_fit': deepcopy(v5_asset.get('fit', {}))}
    for source_axis in v5_asset['axes']:
        axis = deepcopy(source_axis)
        local = [[float(point[i]) - root[i] for i in range(3)] + [float(point[3])]
                 for point in source_axis['world_points']]
        axis['points'] = deepcopy(local)
        axis['world_points'] = local
        axis['root_local'] = local[0][:3]
        axis['parent_anchor_local'] = [float(source_axis['parent_anchor_world'][i]) - root[i]
                                       for i in range(3)]
        # These descriptive source values remain explicitly absolute, while
        # generation uses only the local points and normalized parent arc.
        axis['source_root_world'] = axis.pop('root_world', None)
        axis['source_parent_anchor_world'] = axis.pop('parent_anchor_world', None)
        axis.pop('section_points_world', None)
        recipe['axes'].append(axis)

    profile_count = 12
    recipe['profiles'] = _profiles(v5_asset, recipe, source_vertices, profile_count)
    rows, positions = [], []
    for axis in recipe['axes']:
        for node, point in enumerate(axis['world_points']):
            parts, path = path_parts(recipe, axis['id'], point[:3])
            rows.append({'axis': axis['id'], 'parent': axis['parent'],
                         'node': node, 'radius': point[3], 'parts': parts, 'path': path,
                         'profile': axis['profile_offsets'][node],
                         'circle': axis['circular_profile_offsets'][node]})
            positions.append(tuple(point[:3]))
    depth = max(len(row['path']) for row in rows)
    recipe['max_depth'] = depth
    recipe['height'] = max(p[2] for p in positions) - min(p[2] for p in positions)
    recipe['axis_count'] = len(recipe['axes'])
    recipe['scaffold_points'] = len(positions)
    mesh = bpy.data.meshes.new('PCR_' + recipe['key'] + '_MeasuredAxes')
    mesh.from_pydata(positions, [], [])
    mesh.update()
    for name, key in [('pcr_axis', 'axis'), ('pcr_parent', 'parent'), ('pcr_node', 'node')]:
        _attribute(mesh, name, [row[key] for row in rows], 'INT')
    _attribute(mesh, 'pcr_radius', [row['radius'] for row in rows], 'FLOAT')
    for sample in range(profile_count):
        _attribute(mesh, 'pcr_profile_' + str(sample),
                   [row['profile'][sample] for row in rows], 'FLOAT_VECTOR')
        _attribute(mesh, 'pcr_circle_' + str(sample),
                   [row['circle'][sample] for row in rows], 'FLOAT_VECTOR')
    for level in range(depth):
        _attribute(mesh, 'pcr_vec' + str(level),
                   [row['parts'][level] if level < len(row['parts']) else (0., 0., 0.)
                    for row in rows], 'FLOAT_VECTOR')
        _attribute(mesh, 'pcr_path' + str(level),
                   [row['path'][level] if level < len(row['path']) else -1
                    for row in rows], 'INT')
    mesh['pcr_coordinate_space'] = recipe['coordinate_space']
    return mesh, recipe


def deform_geometry(g, geo, inp, depth):
    """Live hierarchical Z variation and global dimensions, identity at zero.

    The cumulative angle is stored as ``pcr_angle`` for foliage's relative
    frame.  Missing padded ancestors contribute neither translation nor angle.
    """
    angle = 0.0
    position = None
    for level in range(int(depth)):
        identity = g.attr('pcr_path' + str(level), 'INT')
        exists = g.math('GREATER_THAN', identity, -0.5)
        bound = 0.12 if level == 0 else 0.28
        jitter = g.random(identity, inp.outputs['Structure Seed'], -bound, bound, 7101 + level)
        own_angle = g.math('MULTIPLY', jitter,
                           g.math('MULTIPLY', exists, inp.outputs['Structure Variation']))
        angle = g.math('ADD', angle, own_angle)
        contribution = g.rotate(g.attr('pcr_vec' + str(level), 'FLOAT_VECTOR'), angle)
        position = contribution if position is None else g.vector('ADD', position, contribution)
    if position is None:
        raise ValueError('The reverse scaffold requires at least one hierarchy level')
    scale = g.combine(inp.outputs['Width Scale'], inp.outputs['Width Scale'], inp.outputs['Height Scale'])
    set_position = g.node('GeometryNodeSetPosition', 'Measured hierarchy and controlled variation')
    g.put(set_position.inputs['Geometry'], geo)
    g.put(set_position.inputs['Position'], g.vector('MULTIPLY', position, scale))
    return g.store(set_position.outputs['Geometry'], 'pcr_angle', angle, 'FLOAT')


def build_wood(g, inp, recipe, bark):
    """Return native skeleton and a new loft with optional measured sections."""
    geometry = deform_geometry(g, inp.outputs['Geometry'], inp, recipe['max_depth'])
    position = g.node('GeometryNodeInputPosition', 'Deformed axis centers')
    geometry = g.store(geometry, 'pcr_center', position.outputs['Position'], 'FLOAT_VECTOR')
    points = g.node('GeometryNodeMeshToPoints', 'Measured branch scaffold', mode='VERTICES')
    g.put(points.inputs['Mesh'], geometry)
    curves = g.node('GeometryNodePointsToCurves', 'Measured axes, original point order')
    g.put(curves.inputs['Points'], points.outputs['Points'])
    g.put(curves.inputs['Curve Group ID'], g.attr('pcr_axis', 'INT'))
    g.put(curves.inputs['Weight'], g.attr('pcr_node', 'INT'))
    physical_radius = g.math('MULTIPLY', g.attr('pcr_radius'), inp.outputs['Trunk Scale'])
    radius = g.node('GeometryNodeSetCurveRadius', 'Measured section radii')
    g.put(radius.inputs['Curve'], curves.outputs['Curves'])
    g.put(radius.inputs['Radius'], physical_radius)
    count = recipe.get('profiles', {}).get('resolution', 12)
    circle = g.node('GeometryNodeCurvePrimitiveCircle', 'New fixed-resolution ring topology', mode='RADIUS')
    circle.inputs['Resolution'].default_value = count
    circle.inputs['Radius'].default_value = 1.0
    index = g.node('GeometryNodeInputIndex', 'Ring sample identity')
    profile_geometry = g.store(circle.outputs['Curve'], 'pcr_profile_index', index.outputs['Index'], 'INT')
    stems = g.node('GeometryNodeCurveToMesh', 'New wood from measured curves; no source mesh')
    g.put(stems.inputs['Curve'], radius.outputs['Curve'])
    g.put(stems.inputs['Profile Curve'], profile_geometry)
    # Blender 5.2 has an explicit profile Scale field, independent of stored
    # curve radius.  Connect measured radius here to obtain physical thickness.
    g.put(stems.inputs['Scale'], physical_radius)
    stems.inputs['Fill Caps'].default_value = True

    def selected(prefix):
        switch = g.node('GeometryNodeIndexSwitch', 'Section ' + prefix, data_type='VECTOR')
        while len(switch.index_switch_items) < count:
            switch.index_switch_items.new()
        while len(switch.index_switch_items) > count:
            switch.index_switch_items.remove(switch.index_switch_items[-1])
        g.put(switch.inputs['Index'], g.attr('pcr_profile_index', 'INT'))
        for sample in range(count):
            g.put(switch.inputs[sample + 1], g.attr(prefix + str(sample), 'FLOAT_VECTOR'))
        return switch.outputs['Output']

    source = selected('pcr_profile_')
    circular = selected('pcr_circle_')
    blend = inp.outputs.get('Source Profile')
    if blend is None:
        blend = 1.0
    difference = g.vector('SUBTRACT', source, circular)
    offset = g.vector('ADD', circular,
                      g.vector('MULTIPLY', difference, g.combine(blend, blend, blend)))
    scale = g.combine(inp.outputs['Width Scale'], inp.outputs['Width Scale'], inp.outputs['Height Scale'])
    offset = g.vector('MULTIPLY', g.rotate(offset, g.attr('pcr_angle')), scale)
    trunk = inp.outputs['Trunk Scale']
    offset = g.vector('MULTIPLY', offset, g.combine(trunk, trunk, trunk))
    reconstructed = g.node('GeometryNodeSetPosition', 'Measured section offsets on newly generated rings')
    g.put(reconstructed.inputs['Geometry'], stems.outputs['Mesh'])
    g.put(reconstructed.inputs['Position'], g.vector('ADD', g.attr('pcr_center', 'FLOAT_VECTOR'), offset))
    material = g.node('GeometryNodeSetMaterial', 'Reference-compatible bark')
    g.put(material.inputs['Geometry'], reconstructed.outputs['Geometry'])
    material.inputs['Material'].default_value = bark
    shade = g.node('GeometryNodeSetShadeSmooth', 'Smooth generated wood', domain='FACE')
    g.put(shade.inputs['Geometry'], material.outputs['Geometry'])
    return radius.outputs['Curve'], shade.outputs['Geometry']
