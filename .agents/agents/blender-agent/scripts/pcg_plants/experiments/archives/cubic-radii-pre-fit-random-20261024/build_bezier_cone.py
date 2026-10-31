"""Build a fresh deterministic cubic Bezier and parent-radius sweep study.

The accepted tree is read only to recover fixed axis data and static old wood.
No production generator is changed. Native GN owns all experimental evaluation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
from mathutils import Matrix, Vector

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[2]))
from pcg_plants.build import Graph
from pcg.core.rna import assign_parameters, parameters

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE = BASE / 'sources/accepted-experiment-session-20261024.blend'
SOURCE_SHA = 'b30797928c18cf2415296e1d2a97d221a675d33140881e02cd3b1bc2893ca1c6'
CURVE_MODES = ('Measured Polyline', 'Bezier 4 Controls', 'Straight')
RADIUS_MODES = ('Measured', 'Linear Taper')
DEBUG_MODES = ('Surface', 'Skeleton', 'Controls')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def input_output(g):
    return g.node('NodeGroupInput'), g.node('NodeGroupOutput')


def group_finish(g, description):
    g.tree.description = description
    g.tree['pce_experimental'] = True
    g.tree.use_fake_user = True
    for socket in g.tree.interface.items_tree:
        if socket.item_type == 'SOCKET' and socket.in_out == 'INPUT' and socket.socket_type != 'NodeSocketGeometry':
            socket.force_non_field = True
    for node in g.tree.nodes:
        node.width = 190
        if node.type in {'MATH', 'VECT_MATH', 'COMBXYZ', 'SEPXYZ'}:
            node.hide = True
    return g.tree


def scale(g, v, factor):
    return g.vector('MULTIPLY', v, g.combine(factor, factor, factor))


def typed_switch(g, flag, a, b, kind='FLOAT'):
    n = g.node('GeometryNodeSwitch', 'Explicit deterministic selection', input_type=kind)
    for name, value in (('Switch', flag), ('False', a), ('True', b)):
        g.put(n.inputs[name], value)
    return n.outputs[0]


def menu(g, inp, name, labels):
    n = g.node('GeometryNodeMenuSwitch', name, data_type='INT')
    n.enum_definition.enum_items.clear()
    for i, label in enumerate(labels):
        n.enum_definition.enum_items.new(label)
        n.inputs[label].default_value = i
    g.put(n.inputs['Menu'], inp.outputs[name])
    return n.outputs[0]


def sample(g, curves, u, data_type='FLOAT', value=None):
    n = g.node('GeometryNodeSampleCurve', 'Parent attachment at normalized arc length',
               mode='FACTOR', use_all_curves=True, data_type=data_type)
    g.put(n.inputs['Curves'], curves)
    g.put(n.inputs['Factor'], u)
    if value is not None:
        g.put(n.inputs['Value'], value)
    return n


def rotation_group():
    g = Graph('PCE_TransportVector')
    for name in ('Vector', 'Source Tangent', 'Target Tangent'):
        g.input(name, 'NodeSocketVector')
    g.output('Vector', 'NodeSocketVector')
    i, o = input_output(g)
    units = []
    for name in ('Source Tangent', 'Target Tangent'):
        n = g.node('ShaderNodeVectorMath', 'Unit ' + name, operation='NORMALIZE')
        g.put(n.inputs[0], i.outputs[name]); units.append(n.outputs['Vector'])
    cross = g.vector('CROSS_PRODUCT', *units)
    dot = g.node('ShaderNodeVectorMath', 'Cosine', operation='DOT_PRODUCT')
    g.put(dot.inputs[0], units[0]); g.put(dot.inputs[1], units[1])
    length = g.node('ShaderNodeVectorMath', 'Cross product magnitude', operation='LENGTH')
    g.put(length.inputs[0], cross)
    # Deterministic antiparallel fallback; normal cases keep shortest rotation.
    fallback = g.vector('CROSS_PRODUCT', units[0], (1., 0., 0.))
    fl = g.node('ShaderNodeVectorMath', 'Fallback magnitude', operation='LENGTH')
    g.put(fl.inputs[0], fallback)
    fallback = typed_switch(g, g.math('LESS_THAN', fl.outputs['Value'], .001), fallback,
                            g.vector('CROSS_PRODUCT', units[0], (0., 1., 0.)), 'VECTOR')
    axis = typed_switch(g, g.math('LESS_THAN', length.outputs['Value'], .00001), cross, fallback, 'VECTOR')
    rotate = g.node('ShaderNodeVectorRotate', 'Proper tangent transport', rotation_type='AXIS_ANGLE')
    g.put(rotate.inputs['Vector'], i.outputs['Vector'])
    g.put(rotate.inputs['Axis'], axis)
    cosine = g.math('MINIMUM', g.math('MAXIMUM', dot.outputs['Value'], -1.), 1.)
    g.put(rotate.inputs['Angle'], g.math('ARCCOSINE', cosine))
    g.put(o.inputs['Vector'], rotate.outputs['Vector'])
    return group_finish(g, 'One deterministic shortest proper rotation; no random channels.')


def axis_group():
    g = Graph('PCE_AxisCurve')
    g.input('Source Curve', 'NodeSocketObject')
    for name in ('Start', 'Control 1', 'Control 2', 'End'):
        g.input(name, 'NodeSocketVector', description='Absolute cubic Bezier control position; intermediate controls are not interpolation targets.')
    g.input('S Direction', 'NodeSocketVector', (1., 0., 0.), description='Fixed source bend-plane direction; never randomized.')
    g.input('S Bend', 'NodeSocketFloat', .08, 0., .2)
    for name, value in (('Curve Mode', 1), ('Radius Mode', 1), ('Longitudinal Samples', 65), ('Axis ID', 0)):
        g.input(name, 'NodeSocketInt', value)
    g.input('Root Radius', 'NodeSocketFloat', .2, .0001, 100.)
    g.input('Tip Radius', 'NodeSocketFloat', .01, .0001, 100.)
    g.input('Radius Scale', 'NodeSocketFloat', 1., .1, 4.)
    for name in ('Curve', 'Control Points', 'Control Polygon'):
        g.output(name)
    i, o = input_output(g)
    source = g.node('GeometryNodeObjectInfo', 'Fixed source axis, no inherited runtime', transform_space='ORIGINAL')
    g.put(source.inputs['Object'], i.outputs['Source Curve'])
    cubic = g.node('GeometryNodeCurvePrimitiveBezierSegment', 'Exactly four controls: cubic Bezier', mode='POSITION')
    g.put(cubic.inputs['Resolution'], g.math('MAXIMUM', 64., g.math('MULTIPLY', i.outputs['Longitudinal Samples'], 4.)))
    length = g.node('ShaderNodeVectorMath', 'Current endpoint chord length', operation='DISTANCE')
    g.put(length.inputs[0], i.outputs['Start']); g.put(length.inputs[1], i.outputs['End'])
    s_amount = g.math('MULTIPLY', g.math('MINIMUM', g.math('MAXIMUM', i.outputs['S Bend'], 0.), .2), length.outputs['Value'])
    s_vector = scale(g, i.outputs['S Direction'], s_amount)
    control_values = {'Start': i.outputs['Start'], 'Control 1': g.vector('ADD', i.outputs['Control 1'], s_vector),
                      'Control 2': g.vector('SUBTRACT', i.outputs['Control 2'], s_vector), 'End': i.outputs['End']}
    for target, source_name in (('Start','Start'), ('Start Handle','Control 1'), ('End Handle','Control 2'), ('End','End')):
        g.put(cubic.inputs[target], control_values[source_name])
    line = g.node('GeometryNodeCurvePrimitiveLine', 'Zero curvature baseline', mode='POINTS')
    for name in ('Start', 'End'):
        g.put(line.inputs[name], i.outputs[name])
    curve = typed_switch(g, g.math('COMPARE', i.outputs['Curve Mode'], 0), cubic.outputs['Curve'], source.outputs['Geometry'], 'GEOMETRY')
    curve = typed_switch(g, g.math('COMPARE', i.outputs['Curve Mode'], 2), curve, line.outputs['Curve'], 'GEOMETRY')
    resample = g.node('GeometryNodeResampleCurve', 'Uniform arc-length sweep rings')
    resample.inputs['Mode'].default_value = 'Count'
    g.put(resample.inputs['Curve'], curve)
    g.put(resample.inputs['Count'], i.outputs['Longitudinal Samples'])
    parameter = g.node('GeometryNodeSplineParameter', 'Normalized sweep coordinate')
    source_radius = g.node('GeometryNodeInputRadius', 'Measured source point radius')
    measured = sample(g, source.outputs['Geometry'], parameter.outputs['Factor'], value=source_radius.outputs['Radius']).outputs['Value']
    linear = g.math('ADD', i.outputs['Root Radius'], g.math('MULTIPLY', parameter.outputs['Factor'],
                        g.math('SUBTRACT', i.outputs['Tip Radius'], i.outputs['Root Radius'])))
    radius = typed_switch(g, g.math('COMPARE', i.outputs['Radius Mode'], 1), measured, linear)
    radius = g.math('MULTIPLY', g.math('MAXIMUM', radius, .0001), i.outputs['Radius Scale'])
    set_radius = g.node('GeometryNodeSetCurveRadius', 'Radius stored once on the resampled curve')
    g.put(set_radius.inputs['Curve'], resample.outputs['Curve']); g.put(set_radius.inputs['Radius'], radius)
    curve = set_radius.outputs['Curve']
    curve = g.store(curve, 'pgx_axis', i.outputs['Axis ID'], 'INT')
    curve = g.store(curve, 'pgx_u', parameter.outputs['Factor'])
    curve = g.store(curve, 'pgx_radius', radius)
    g.put(o.inputs['Curve'], curve)
    points, edges = [], []
    for j, name in enumerate(('Start', 'Control 1', 'Control 2', 'End')):
        p = g.node('GeometryNodePoints', 'Editable ' + name + ' control')
        p.inputs['Count'].default_value = 1
        g.put(p.inputs['Position'], control_values[name]); p.inputs['Radius'].default_value = .035
        geometry = g.store(p.outputs['Points'], 'pgx_axis', i.outputs['Axis ID'], 'INT')
        geometry = g.store(geometry, 'pgx_control_index', j, 'INT'); points.append(geometry)
    for a, b in (('Start', 'Control 1'), ('Control 1', 'Control 2'), ('Control 2', 'End')):
        edge = g.node('GeometryNodeCurvePrimitiveLine', a + ' to ' + b + ' control edge', mode='POINTS')
        g.put(edge.inputs['Start'], control_values[a]); g.put(edge.inputs['End'], control_values[b]); edges.append(edge.outputs['Curve'])
    for name, geometries in (('Control Points', points), ('Control Polygon', edges)):
        join = g.node('GeometryNodeJoinGeometry', name)
        for geometry in geometries: g.put(join.inputs['Geometry'], geometry)
        g.put(o.inputs[name], join.outputs['Geometry'])
    return group_finish(g, 'Fixed source polyline / four-control native cubic Bezier / line. Fixed bend-plane S variation; no random or per-point fitting.')


def attach_group(transport):
    g = Graph('PCE_AttachAxis')
    for name in ('Local Curve', 'Control Points', 'Control Polygon', 'Parent Curve'):
        g.input(name, 'NodeSocketGeometry')
    g.input('Has Parent', 'NodeSocketBool', False)
    g.input('Parent Axis', 'NodeSocketInt', -1)
    g.input('Parent U', 'NodeSocketFloat', 0., 0., 1.)
    g.input('Branch Radius Limit', 'NodeSocketFloat', .8, .05, .95)
    g.input('Source Parent Tangent', 'NodeSocketVector', (0., 0., 1.))
    g.input('Root Origin', 'NodeSocketVector')
    for name in ('Curve', 'Control Points', 'Control Polygon'):
        g.output(name)
    i, o = input_output(g)
    input_radius = g.node('GeometryNodeInputRadius', 'Read actual already-scaled radius from explicit curves')
    parent = sample(g, i.outputs['Parent Curve'], i.outputs['Parent U'], value=input_radius.outputs['Radius'])
    own_sample = sample(g, i.outputs['Local Curve'], 0., value=input_radius.outputs['Radius'])
    own_root = own_sample.outputs['Value']
    limit = g.math('MINIMUM', g.math('MAXIMUM', i.outputs['Branch Radius Limit'], .05), .95)
    requested_factor = g.math('MINIMUM', 1., g.math('DIVIDE', g.math('MULTIPLY', parent.outputs['Value'], limit), own_root))
    factor = typed_switch(g, i.outputs['Has Parent'], 1., requested_factor)
    parent_radius = typed_switch(g, i.outputs['Has Parent'], 0., parent.outputs['Value'])
    # Preserve the full requested profile before setting the final radius. No
    # positive floor or repeated global Radius Scale is applied after limiting.
    curve = g.store(i.outputs['Local Curve'], 'pgx_requested_radius', g.attr('pgx_radius'))
    final_radius = g.math('MULTIPLY', g.attr('pgx_requested_radius'), factor)
    set_radius = g.node('GeometryNodeSetCurveRadius', 'Uniform parent-safe scale of the entire child profile')
    g.put(set_radius.inputs['Curve'], curve); g.put(set_radius.inputs['Radius'], final_radius)
    curve = g.store(set_radius.outputs['Curve'], 'pgx_radius', final_radius)
    for name, value, kind in (('pgx_parent_axis', i.outputs['Parent Axis'], 'INT'),
                              ('pgx_parent_u', i.outputs['Parent U'], 'FLOAT'),
                              ('pgx_parent_radius', parent_radius, 'FLOAT'),
                              ('pgx_requested_root_radius', own_root, 'FLOAT'),
                              ('pgx_effective_root_radius', g.math('MULTIPLY', own_root, factor), 'FLOAT'),
                              ('pgx_parent_limit_scale', factor, 'FLOAT')):
        curve = g.store(curve, name, value, kind)
    origin = typed_switch(g, i.outputs['Has Parent'], i.outputs['Root Origin'], parent.outputs['Position'], 'VECTOR')
    pos = g.node('GeometryNodeInputPosition')
    centered = typed_switch(g, i.outputs['Has Parent'], pos.outputs['Position'],
                            g.vector('SUBTRACT', pos.outputs['Position'], own_sample.outputs['Position']), 'VECTOR')
    rotate = g.group(transport, 'Transport the full child axis with the parent tangent')
    for name, value in (('Vector', centered), ('Source Tangent', i.outputs['Source Parent Tangent']),
                        ('Target Tangent', parent.outputs['Tangent'])):
        g.put(rotate.inputs[name], value)
    new_position = typed_switch(g, i.outputs['Has Parent'], pos.outputs['Position'], rotate.outputs['Vector'], 'VECTOR')
    new_position = g.vector('ADD', new_position, origin)
    for source, target in (('Local Curve', 'Curve'), ('Control Points', 'Control Points'), ('Control Polygon', 'Control Polygon')):
        move = g.node('GeometryNodeSetPosition', 'Rigid axis attachment, not profile restoration')
        g.put(move.inputs['Geometry'], curve if source == 'Local Curve' else i.outputs[source]); g.put(move.inputs['Position'], new_position)
        g.put(o.inputs[target], move.outputs['Geometry'])
    return group_finish(g, 'Parent-following attachment plus uniform whole-axis radius constraint against the final parent radius at the actual attachment.')


def surface_group():
    g = Graph('PCE_CircularSweepSurface')
    g.input('Curves', 'NodeSocketGeometry')
    g.input('Radial Segments', 'NodeSocketInt', 32, 8, 128)
    g.input('Wood Subdivision', 'NodeSocketInt', 0, 0, 2)
    g.input('Bark Material', 'NodeSocketMaterial')
    g.output('Mesh')
    i, o = input_output(g)
    circle = g.node('GeometryNodeCurvePrimitiveCircle', 'Unit circle; only Curve to Mesh scales its radius', mode='RADIUS')
    circle.inputs['Radius'].default_value = 1.
    g.put(circle.inputs['Resolution'], i.outputs['Radial Segments'])
    sweep = g.node('GeometryNodeCurveToMesh', 'PCGFlower-style sweep, explicit radius exactly once')
    g.put(sweep.inputs['Curve'], i.outputs['Curves']); g.put(sweep.inputs['Profile Curve'], circle.outputs['Curve'])
    radius = g.node('GeometryNodeInputRadius', 'Read the stored curve radius once')
    g.put(sweep.inputs['Scale'], radius.outputs['Radius']); sweep.inputs['Fill Caps'].default_value = True
    sub = g.node('GeometryNodeSubdivisionSurface', 'Optional mesh subdivision after the circular sweep')
    g.put(sub.inputs['Mesh'], sweep.outputs['Mesh']); g.put(sub.inputs['Level'], i.outputs['Wood Subdivision'])
    smooth = g.node('GeometryNodeSetShadeSmooth', 'Uniform smooth shading')
    g.put(smooth.inputs['Mesh'], sub.outputs['Mesh']); smooth.inputs['Shade Smooth'].default_value = True
    mat = g.node('GeometryNodeSetMaterial', 'Uniform diagnostic bark')
    g.put(mat.inputs['Geometry'], smooth.outputs['Mesh']); g.put(mat.inputs['Material'], i.outputs['Bark Material'])
    g.put(o.inputs['Mesh'], mat.outputs['Geometry'])
    return group_finish(g, 'Unit circle + explicit Input Radius to Scale. No measured section relocation, noise, weld or fork fusion.')


def arc(points, u):
    coords = [Vector(p[:3]) for p in points]
    lengths = [(b-a).length for a,b in zip(coords, coords[1:])]
    seek = max(0., min(1., u)) * sum(lengths)
    walked = 0.
    for j, length in enumerate(lengths):
        if walked + length >= seek or j == len(lengths)-1:
            t = min(1., max(0., (seek-walked)/max(length, 1e-12)))
            return coords[j].lerp(coords[j+1], t), (coords[j+1]-coords[j]).normalized()
        walked += length
    raise ValueError('Empty source axis')


def controls(points):
    start, end = Vector((0., 0., 0.)), Vector(points[-1][:3])
    chord = end.length
    if chord < .0001: raise ValueError('Degenerate endpoint span')
    middle = arc(points, .5)[0]
    offset = middle - .5 * end
    direction = end.normalized()
    transverse = offset - direction*offset.dot(direction)
    if transverse.length > chord*.2: transverse *= chord*.2/transverse.length
    # Only broad bend remains; no source point has to be interpolated.
    control = .5*end + transverse*1.5
    return [list(start), list(control), list(end)]


def elevate_controls(quadratic):
    start, middle, end = [Vector(point) for point in quadratic]
    first = start + (middle-start)*(2./3.)
    second = end + (middle-end)*(2./3.)
    chord = end-start
    if chord.length <= 1e-8: raise ValueError('Degenerate source control chord')
    direction = chord.normalized()
    bend = middle-(start+end)*.5
    bend -= direction*bend.dot(direction)
    if bend.length <= chord.length*1e-6:
        basis = Vector((1.,0.,0.)) if abs(direction.x)<.9 else Vector((0.,1.,0.))
        bend = basis-direction*basis.dot(direction)
    return [list(p)for p in (start,first,second,end)], list(bend.normalized())


def source_curve(key, identity, points, collection):
    curve = bpy.data.curves.new('PCE_Source_'+key+'_'+str(identity), 'CURVE')
    curve.dimensions = '3D'; curve.resolution_u = 1
    spline = curve.splines.new('POLY'); spline.points.add(len(points)-1)
    for p, row in zip(spline.points, points):
        p.co = (*row[:3], 1.); p.radius = max(float(row[3]), .0001)
    obj = bpy.data.objects.new(curve.name, curve); collection.objects.link(obj)
    obj.hide_render = True
    return obj


def tree_group(key, recipe, sources, modules):
    g = Graph('PCE_'+key+'_Tree')
    g.input('Curve Mode', 'NodeSocketMenu')
    g.input('Radius Mode', 'NodeSocketMenu')
    g.input('Longitudinal Samples', 'NodeSocketInt', 65, 3, 257)
    g.input('Radial Segments', 'NodeSocketInt', 32, 8, 128)
    g.input('Wood Subdivision', 'NodeSocketInt', 0, 0, 2)
    for name in ('Root Start Offset', 'Control 1 Offset', 'Control 2 Offset', 'Root End Offset'):
        g.input(name, 'NodeSocketVector', (0., 0., 0.), description='Applied to the root axis only; children follow the resulting parent curves.')
    g.input('S Bend', 'NodeSocketFloat', .08, 0., .2)
    g.input('Branch Radius Limit', 'NodeSocketFloat', .8, .05, .95)
    g.input('Radius Scale', 'NodeSocketFloat', 1., .1, 4.)
    g.input('Bark Material', 'NodeSocketMaterial')
    g.input('Debug View', 'NodeSocketMenu')
    for name in ('Geometry', 'Skeleton Curves', 'Control Points', 'Control Polygon'):
        g.output(name)
    i, o = input_output(g)
    cm = menu(g, i, 'Curve Mode', CURVE_MODES); rm = menu(g, i, 'Radius Mode', RADIUS_MODES)
    dm = menu(g, i, 'Debug View', DEBUG_MODES)
    hierarchy = Graph('PCE_'+key+'_Hierarchy')
    for name in ('Curve Mode', 'Radius Mode', 'Longitudinal Samples'):
        hierarchy.input(name, 'NodeSocketInt', 1 if name != 'Longitudinal Samples' else 65)
    for name in ('Root Start Offset', 'Control 1 Offset', 'Control 2 Offset', 'Root End Offset'):
        hierarchy.input(name, 'NodeSocketVector')
    hierarchy.input('S Bend', 'NodeSocketFloat', .08, 0., .2)
    hierarchy.input('Branch Radius Limit', 'NodeSocketFloat', .8, .05, .95)
    hierarchy.input('Radius Scale', 'NodeSocketFloat', 1.)
    for name in ('Curves', 'Control Points', 'Control Polygon'): hierarchy.output(name)
    hi, ho = input_output(hierarchy)
    axes = {int(a['id']): a for a in recipe['axes']}
    built, records = {}, []
    frames = {}
    for identity in sorted(axes, key=lambda z: (len(axes[z]['growth']['path']), z)):
        axis = axes[identity]; parent = int(axis['parent'])
        xyz = [Vector(p[:3]) for p in axis['world_points']]
        points = [[*(p-xyz[0]), float(row[3])] for p,row in zip(xyz, axis['world_points'])]
        quadratic = axis.get('experimental_controls', controls(points))
        cs, s_direction = elevate_controls(quadratic)
        root_radius = float(axis.get('experimental_root_radius', points[0][3]))
        tip_radius = float(axis.get('experimental_tip_radius', max(float(points[-1][3]), root_radius*.015, .0001)))
        node = hierarchy.group(modules['axis'], 'Axis '+str(identity)+' / '+axis['growth']['role_name'])
        node.name = 'Axis_'+str(identity)
        node.inputs['Source Curve'].default_value = sources[identity]
        for name, point, offset in zip(('Start','Control 1','Control 2','End'),cs,('Root Start Offset','Control 1 Offset','Control 2 Offset','Root End Offset')):
            value = hierarchy.vector('ADD', point, hi.outputs[offset]) if parent < 0 else point
            hierarchy.put(node.inputs[name], value)
        node.inputs['S Direction'].default_value = s_direction
        for name in ('Curve Mode','Radius Mode','Longitudinal Samples','Radius Scale','S Bend'):
            hierarchy.put(node.inputs[name], hi.outputs[name])
        node.inputs['Axis ID'].default_value = identity
        node.inputs['Root Radius'].default_value = root_radius; node.inputs['Tip Radius'].default_value = tip_radius
        attach = hierarchy.group(modules['attach'], 'Attach axis '+str(identity)+' to '+str(parent))
        attach.name = 'Attach_'+str(identity)
        for a,b in (('Local Curve','Curve'),('Control Points','Control Points'),('Control Polygon','Control Polygon')):
            hierarchy.put(attach.inputs[a], node.outputs[b])
        attach.inputs['Has Parent'].default_value = parent >= 0
        attach.inputs['Parent Axis'].default_value = parent
        hierarchy.put(attach.inputs['Branch Radius Limit'], hi.outputs['Branch Radius Limit'])
        attach.inputs['Parent U'].default_value = float(axis['parent_u'])
        attach.inputs['Root Origin'].default_value = tuple(xyz[0])
        if parent >= 0:
            hierarchy.put(attach.inputs['Parent Curve'], built[parent].outputs['Curve'])
            attach.inputs['Source Parent Tangent'].default_value = axis.get('experimental_parent_tangent', arc(axes[parent]['world_points'], float(axis['parent_u']))[1])
        built[identity] = attach
        depth = len(axis['growth']['path'])-1
        if depth not in frames:
            frame = hierarchy.node('NodeFrame', 'Hierarchy depth '+str(depth)); frame.label = 'Depth '+str(depth)+' — fixed source axes'; frames[depth]=frame
            if str(depth)in recipe.get('source_frame_locations',{}):frame.location=recipe['source_frame_locations'][str(depth)]
        node.parent = frames[depth]; attach.parent = frames[depth]
        node.location = (identity%6*480, -(identity//6)*260); attach.location=(node.location.x+230,node.location.y)
        records.append({'id':identity,'parent':parent,'parent_u':float(axis['parent_u']),
                        'source_object':sources[identity].name,'local_points':points,'source_origin':list(xyz[0]),
                        'controls':cs,'quadratic_controls':quadratic,'s_direction':s_direction,
                        'root_radius':root_radius,'tip_radius':tip_radius,
                        'axis_node':node.name,'attach_node':attach.name,'role':axis['growth']['role_name']})
    for output, socket in (('Curves','Curve'),('Control Points','Control Points'),('Control Polygon','Control Polygon')):
        join=hierarchy.node('GeometryNodeJoinGeometry',output)
        for attach in built.values(): hierarchy.put(join.inputs['Geometry'],attach.outputs[socket])
        hierarchy.put(ho.inputs[output],join.outputs['Geometry'])
    htree=group_finish(hierarchy,'Fixed source hierarchy with shared four-control cubic curves, parent-following attachment and strict recursive radius limits.')
    hnode=g.group(htree,'Hierarchy: one shared curve and radius-safe attachment call per axis')
    g.put(hnode.inputs['Curve Mode'],cm);g.put(hnode.inputs['Radius Mode'],rm)
    for name in ('Longitudinal Samples','Root Start Offset','Control 1 Offset','Control 2 Offset','Root End Offset','Radius Scale','S Bend','Branch Radius Limit'):
        g.put(hnode.inputs[name],i.outputs[name])
    surface=g.group(modules['surface'],'Circular sweep only')
    g.put(surface.inputs['Curves'],hnode.outputs['Curves'])
    for name in ('Radial Segments','Wood Subdivision','Bark Material'):g.put(surface.inputs[name],i.outputs[name])
    # Debug curves use a fixed thin circular sweep, not inherited profile noise.
    debug_circle=g.node('GeometryNodeCurvePrimitiveCircle','Control polygon thickness',mode='RADIUS')
    debug_circle.inputs['Radius'].default_value=.008;debug_circle.inputs['Resolution'].default_value=8
    debug_sweep=g.node('GeometryNodeCurveToMesh','Visible control polygon')
    g.put(debug_sweep.inputs['Curve'],hnode.outputs['Control Polygon']);g.put(debug_sweep.inputs['Profile Curve'],debug_circle.outputs['Curve'])
    sphere=g.node('GeometryNodeMeshIcoSphere','Visible four controls per axis');sphere.inputs['Radius'].default_value=.035;sphere.inputs['Subdivisions'].default_value=1
    inst=g.node('GeometryNodeInstanceOnPoints','Four controls are editable in hierarchy node calls')
    g.put(inst.inputs['Points'],hnode.outputs['Control Points']);g.put(inst.inputs['Instance'],sphere.outputs['Mesh'])
    realize=g.node('GeometryNodeRealizeInstances');g.put(realize.inputs['Geometry'],inst.outputs['Instances'])
    debug_join=g.node('GeometryNodeJoinGeometry','Controls + control edges')
    for geo in (realize.outputs['Geometry'],debug_sweep.outputs['Mesh']):g.put(debug_join.inputs['Geometry'],geo)
    result=typed_switch(g,g.math('COMPARE',dm,1),surface.outputs['Mesh'],hnode.outputs['Curves'],'GEOMETRY')
    result=typed_switch(g,g.math('COMPARE',dm,2),result,debug_join.outputs['Geometry'],'GEOMETRY')
    for target,value in (('Geometry',result),('Skeleton Curves',hnode.outputs['Curves']),('Control Points',hnode.outputs['Control Points']),('Control Polygon',hnode.outputs['Control Polygon'])):
        g.put(o.inputs[target],value)
    for socket in g.tree.interface.items_tree:
        if socket.item_type=='SOCKET' and socket.in_out=='INPUT' and socket.socket_type=='NodeSocketMenu':
            socket.default_value={'Curve Mode':'Bezier 4 Controls','Radius Mode':'Linear Taper','Debug View':'Surface'}[socket.name]
    return group_finish(g,'Experimental wood only. No seeds, age or foliage. Cubic curve, fixed S bend and strict child radius limits.'),records,htree


def material(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1.);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*color,1.);p.inputs['Roughness'].default_value=.65
    return m


def mesh_object(name,vertices,faces,collection,mat):
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(vertices,[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);collection.objects.link(obj);mesh.materials.append(mat)
    for p in mesh.polygons:p.use_smooth=True
    return obj


def live_object(name,tree,collection,mat,values):
    obj=mesh_object(name,[],[],collection,mat)
    mod=obj.modifiers.new('Experimental Wood','NODES');mod.node_group=tree
    assign_parameters(mod,dict({'Bark Material':mat},**values),defaults=False)
    return obj


def setup_scene(scene):
    scene.use_fake_user=True;scene.render.engine='BLENDER_EEVEE'
    scene.render.resolution_x=1600;scene.render.resolution_y=800;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.film_transparent=False
    scene.world=bpy.data.worlds.new(scene.name+'_World');scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.12,.12,1.);scene.world.node_tree.nodes['Background'].inputs[1].default_value=.6
    scene.view_settings.view_transform='AgX'
    for name,loc,energy,size in (('Key',(4,-6,10),1300,7),('Fill',(-5,-2,5),750,6),('Rim',(0,5,9),1400,5)):
        data=bpy.data.lights.new(scene.name+'_'+name,'AREA');data.energy=energy;data.shape='DISK';data.size=size
        obj=bpy.data.objects.new(data.name,data);scene.collection.objects.link(obj);obj.location=loc;obj.rotation_euler=(Vector((0,0,2))-obj.location).to_track_quat('-Z','Y').to_euler()
    data=bpy.data.cameras.new(scene.name+'_Camera');obj=bpy.data.objects.new(data.name,data);scene.collection.objects.link(obj);scene.camera=obj
    return scene


def text(scene,body,location,size=.15):
    data=bpy.data.curves.new('PCE_Label','FONT');data.body=body;data.align_x='CENTER';data.size=size
    obj=bpy.data.objects.new('PCE_Label',data);scene.collection.objects.link(obj);obj.location=location;obj.rotation_euler.x=math.pi/2
    return obj


def frame_scene(scene,subjects):
    old=bpy.context.window.scene;bpy.context.window.scene=scene;bpy.context.view_layer.update()
    dep=bpy.context.evaluated_depsgraph_get();dep.update();pts=[]
    for obj in subjects:
        ev=obj.evaluated_get(dep);mesh=ev.to_mesh()
        try:pts.extend(ev.matrix_world@v.co for v in mesh.vertices)
        finally:ev.to_mesh_clear()
    if not pts:raise ValueError('Empty experiment')
    low=Vector([min(p[k]for p in pts)for k in range(3)]);high=Vector([max(p[k]for p in pts)for k in range(3)])
    target=(low+high)*.5;camera=scene.camera;camera.data.type='ORTHO';camera.data.sensor_fit='HORIZONTAL'
    aspect=scene.render.resolution_x/scene.render.resolution_y
    camera.data.ortho_scale=max(high.x-low.x,(high.z-low.z+.6)*aspect)*1.15
    camera.location=target+Vector((0,-max((high-low).length*2,20),.2));camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.clip_end=500
    bpy.context.view_layer.update()
    bpy.context.window.scene=old
    return {'low':list(low),'high':list(high),'camera':camera.name,'matrix_world':[list(row)for row in camera.matrix_world],'ortho_scale':camera.data.ortho_scale}


def bench_group(axis,surface):
    g=Graph('PCE_SingleAxisBench')
    for name,value in (('Start',(0,0,0)),('Control 1',(0,0,1)),('Control 2',(0,0,2)),('End',(0,0,3))):g.input(name,'NodeSocketVector',value)
    g.input('S Bend','NodeSocketFloat',.08,0.,.2)
    for name,value in (('Root Radius',.2),('Tip Radius',.01)):g.input(name,'NodeSocketFloat',value,.0001,100.)
    g.input('Straight','NodeSocketBool',False)
    g.input('Longitudinal Samples','NodeSocketInt',65,3,257);g.input('Radial Segments','NodeSocketInt',32,8,128)
    g.input('Wood Subdivision','NodeSocketInt',0,0,2);g.input('Bark Material','NodeSocketMaterial')
    g.output('Geometry');g.output('Skeleton Curves');g.output('Control Points')
    i,o=input_output(g);curve=g.group(axis,'Same shared axis builder as the trees')
    for name in ('Start','Control 1','Control 2','End','Root Radius','Tip Radius','Longitudinal Samples','S Bend'):g.put(curve.inputs[name],i.outputs[name])
    curve.inputs['S Direction'].default_value=(1.,0.,0.)
    curve.inputs['Radius Mode'].default_value=1
    g.put(curve.inputs['Curve Mode'],g.math('ADD',1,i.outputs['Straight']))
    sweep=g.group(surface,'Same shared circular sweep as the trees')
    g.put(sweep.inputs['Curves'],curve.outputs['Curve'])
    for name in ('Radial Segments','Wood Subdivision','Bark Material'):g.put(sweep.inputs[name],i.outputs[name])
    g.put(o.inputs['Geometry'],sweep.outputs['Mesh']);g.put(o.inputs['Skeleton Curves'],curve.outputs['Curve'])
    g.put(o.inputs['Control Points'],curve.outputs['Control Points'])
    return group_finish(g,'Pure cubic S baseline: degree-elevated line plus opposite control offsets. r(t)=0.2+(0.01-0.2)t, no random or parent.')


def constant_input(socket, group_values):
    """Read only the known constant controls of the accepted experiment graph."""
    if not socket.is_linked:
        value=socket.default_value
        return list(value)if hasattr(value,'__len__')and not isinstance(value,str)else value
    source=socket.links[0].from_socket;node=source.node
    if node.type=='GROUP_INPUT':return group_values.get(source.name,[0.,0.,0.])
    if node.bl_idname=='ShaderNodeVectorMath'and node.operation=='ADD':
        return list(Vector(constant_input(node.inputs[0],group_values))+Vector(constant_input(node.inputs[1],group_values)))
    raise ValueError('Unsupported edited constant-control link: '+node.name+' / '+node.bl_idname)


def capture_accepted():
    """Read actual user controls and saved samples, rather than stale metadata."""
    prior=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    recipes,snapshots={},{}
    for key,record in prior['recipes'].items():
        scene=bpy.data.scenes[record['scene']];bpy.context.window.scene=scene
        obj=bpy.data.objects[record['live_object']];mod=obj.modifiers[record.get('modifier','Experimental Wood')]
        original=parameters(mod);values={k:v for k,v in original.items()if k!='Bark Material'}
        start=Vector(values.pop('Root Start Offset'));middle=Vector(values.pop('Middle Control Offset'));end=Vector(values.pop('Root End Offset'))
        values.update({'Root Start Offset':list(start),'Control 1 Offset':list((start+2*middle)/3),
                       'Control 2 Offset':list((end+2*middle)/3),'Root End Offset':list(end),
                       'S Bend':.08,'Branch Radius Limit':.8})
        if values['Curve Mode']=='Bezier 3 Controls':values['Curve Mode']='Bezier 4 Controls'
        hierarchy=bpy.data.node_groups[record['hierarchy_group']];axes=[];frame_locations={}
        for old in record['axes']:
            node=hierarchy.nodes[old['axis_node']];attach=hierarchy.nodes[old['attach_node']]
            source=node.inputs['Source Curve'].default_value
            if node.parent is not None:
                depth=int(node.parent.label.split(' — ')[0].replace('Depth ',''))
                frame_locations[str(depth)]=list(node.parent.location)
            if source.type!='CURVE'or len(source.data.splines)!=1:raise ValueError('Source axis must remain one curve')
            points=[[float(v)for v in p.co[:3]]+[float(p.radius)]for p in source.data.splines[0].points]
            origin=list(attach.inputs['Root Origin'].default_value)
            parent=int(old['parent'])
            axis={'id':int(old['id']),'parent':parent,'parent_u':float(attach.inputs['Parent U'].default_value),
                  'world_points':[[*(Vector(p[:3])+Vector(origin)),p[3]]for p in points],
                  'experimental_controls':[constant_input(node.inputs[name],{})for name in('Start','Middle','End')],
                  'experimental_root_radius':float(node.inputs['Root Radius'].default_value),
                  'experimental_tip_radius':float(node.inputs['Tip Radius'].default_value),
                  'experimental_parent_tangent':list(attach.inputs['Source Parent Tangent'].default_value),
                  'growth':{'role_name':old['role']}}
            axes.append(axis)
        byid={a['id']:a for a in axes}
        def path(identity):
            axis=byid[identity]
            return ([identity]if axis['parent']<0 else path(axis['parent'])+[identity])
        for a in axes:a['growth']['path']=path(a['id'])
        coords=[p for a in axes for p in a['world_points']]
        low=[min(p[k]for p in coords)for k in range(3)];high=[max(p[k]for p in coords)for k in range(3)]
        recipes[key]={'axes':axes,'height':high[2]-low[2],'studio':{'bounds':[low,high]},
                      'source_modifier_values':original,'upgraded_modifier_values':values,
                      'source_frame_locations':frame_locations,
                      'source_object_matrix_world':[list(row)for row in obj.matrix_world]}
        # Only the temporary baseline render switches away from a saved debug view.
        assign_parameters(mod,{'Debug View':'Surface','Longitudinal Samples':65,'Radial Segments':32},defaults=False)
        obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
        dep=bpy.context.evaluated_depsgraph_get();dep.update();ev=obj.evaluated_get(dep);mesh=ev.to_mesh()
        try:snapshots[key]={'vertices':[list(v.co)for v in mesh.vertices],'faces':[list(p.vertices)for p in mesh.polygons]}
        finally:ev.to_mesh_clear()
        print('__ACCEPTED_SNAPSHOT__',key,len(snapshots[key]['vertices']),'saved samples/radial',values['Longitudinal Samples'],values['Radial Segments'],flush=True)
    return prior,recipes,snapshots


def constraint_summary(obj,scene):
    bpy.context.window.scene=scene;obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
    dep=bpy.context.evaluated_depsgraph_get();dep.update();ev=obj.evaluated_get(dep);mesh=ev.to_mesh()
    try:
        names=('pgx_axis','pgx_parent_axis','pgx_parent_radius','pgx_requested_root_radius','pgx_effective_root_radius','pgx_parent_limit_scale')
        columns={name:[item.value for item in mesh.attributes[name].data]for name in names}
        seen=set();rows=[]
        for j,identity in enumerate(columns['pgx_axis']):
            if identity in seen:continue
            seen.add(identity)
            row={name:columns[name][j]for name in names}
            if row['pgx_parent_axis']>=0:rows.append(row)
        return {'nonroot_axes':len(rows),'adjusted_axes':sum(row['pgx_parent_limit_scale']<1.-1e-6 for row in rows),
                'strict_parent_violations':sum(row['pgx_effective_root_radius']>=row['pgx_parent_radius']for row in rows),
                'maximum_child_parent_ratio':max((row['pgx_effective_root_radius']/row['pgx_parent_radius']for row in rows),default=0.),'rows':rows}
    finally:ev.to_mesh_clear()


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',default='working/PCG-Bezier-Cone-Cubic-Radii-Working.blend')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]if '--'in sys.argv else [])
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Factory background --disable-autoexec required')
    output=(BASE/args.output).resolve();receipt=BASE/'reports/cubic-radii-v3/build-working.json'
    if not output.is_relative_to(BASE/'working') or any(p.exists()for p in (output,receipt)):raise FileExistsError('Fresh bounded working outputs required')
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Session source identity mismatch')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False)
    prior,recipes,snapshots=capture_accepted()
    smooth_record=prior['smooth_normal_reference'];smooth_source=ROOT/smooth_record['library']
    if sha(smooth_source)!=smooth_record['sha256']:raise RuntimeError('Smooth Normal reference changed')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(smooth_source),link=False)as(src,dst):dst.node_groups=[smooth_record['group']]
    bpy.data.node_groups[smooth_record['group']].use_fake_user=True
    source_scene=bpy.context.scene;source_scene.name='PCE_Sources';source_scene.use_fake_user=True
    source_collection=bpy.data.collections.new('PCE_ReadOnly_Source_Curves');source_scene.collection.children.link(source_collection)
    # Sources are linked to a separate scene: Object Info reads them without showing them in the specimen view.
    bark=material('PCE_Uniform_Diagnostic_Bark',(.34,.20,.105))
    transport=rotation_group();axis=axis_group();attach=attach_group(transport);surface=surface_group()
    modules={'axis':axis,'attach':attach,'surface':surface,'transport':transport}
    manifest={'schema':'pcg-plants.bezier-cone-experiment.v2','revision':'cubic-radii-v3','source':str(SOURCE.relative_to(ROOT)).replace('\\','/'),'source_sha256':SOURCE_SHA,
              'scope':'deterministic wood experiment; no foliage, age, seeds, fork fusion or production-runtime replacement',
              'modules':{k:v.name for k,v in modules.items()},'curve_modes':list(CURVE_MODES),'radius_modes':list(RADIUS_MODES),'recipes':{},
              'smooth_normal_reference':smooth_record,
              'radius_policy':{'default_limit':.8,'internal_limit_min':.05,'internal_limit_max':.95,'all_nonroots':True,'profile_scale':'min(1,parent_final_radius_at_parent_u*limit/requested_actual_root_radius)','global_scale_applied_once_before_constraint':True},
              'user_parameter_migration':'Saved samples/radial/subdivision/radius and other controls preserved; root offsets degree-elevated; S Bend=.08, Branch Radius Limit=.8 added.'}
    columns=(('Accepted user v2 / quadratic',None,None,None),('Cubic S=0 / linear + parent limit','Bezier 4 Controls','Linear Taper',0.),
             ('Cubic S=.08 / measured + parent limit','Bezier 4 Controls','Measured',.08),('Cubic S=.08 / linear + parent limit','Bezier 4 Controls','Linear Taper',.08))
    for key,recipe in recipes.items():
        sources={}
        for a in recipe['axes']:
            origin=Vector(a['world_points'][0][:3]);points=[[*(Vector(p[:3])-origin),p[3]]for p in a['world_points']]
            sources[int(a['id'])]=source_curve(key,int(a['id']),points,source_collection)
        tree,axes,hierarchy=tree_group(key,recipe,sources,modules)
        live_scene=setup_scene(bpy.data.scenes.new('PCE_'+key+'_Live'))
        values=recipe['upgraded_modifier_values']
        live=live_object('PCE_'+key+'_Editable',tree,live_scene.collection,bark,values)
        live.matrix_world=Matrix(recipe['source_object_matrix_world'])
        frame=frame_scene(live_scene,[live])
        compare=setup_scene(bpy.data.scenes.new('PCE_'+key+'_Compare'));compare.render.resolution_x=2048;compare.render.resolution_y=700
        span=max(recipe['studio']['bounds'][1][0]-recipe['studio']['bounds'][0][0],recipe['height']*.65)*1.5
        objects=[];records=[]
        for index,(label,cm,rm,s_bend)in enumerate(columns):
            if cm is None:
                snap=snapshots[key];obj=mesh_object('PCE_'+key+'_OldStaticWood',snap['vertices'],snap['faces'],compare.collection,bark)
            else:
                compare_values=dict(values);compare_values.update({'Curve Mode':cm,'Radius Mode':rm,'Debug View':'Surface','S Bend':s_bend,
                                                                  'Longitudinal Samples':65,'Radial Segments':32})
                obj=live_object('PCE_'+key+'_Comparison_'+str(index),tree,compare.collection,bark,compare_values)
            obj.location.x=(index-1.5)*span;objects.append(obj)
            text(compare,label,(obj.location.x,-.1,-recipe['height']*.08),recipe['height']*.025)
            records.append({'column':index,'label':label,'object':obj.name,'curve_mode':cm,'radius_mode':rm,'s_bend':s_bend,
                            'longitudinal_samples':65,'radial_segments':32,
                            'kind':'static-accepted-v2-wood'if cm is None else'native-experiment'})
        compare_frame=frame_scene(compare,objects)
        manifest['recipes'][key]={'root_group':tree.name,'hierarchy_group':hierarchy.name,'live_object':live.name,'modifier':'Experimental Wood','scene':live_scene.name,
                                   'axes':axes,'live_framing':frame,'comparison_scene':compare.name,'comparison':records,'comparison_framing':compare_frame,
                                   'source_modifier_values':recipe['source_modifier_values'],'upgraded_modifier_values':values,
                                   'source_frame_locations':recipe['source_frame_locations'],
                                   'source_object_matrix_world':recipe['source_object_matrix_world']}
        manifest['recipes'][key]['constraint_summary']=constraint_summary(live,live_scene)
        print('__EXPERIMENT_TREE__',key,len(axes),'axes',flush=True)
    bench=bench_group(axis,surface);bench_scene=setup_scene(bpy.data.scenes.new('PCE_SingleAxisBench'));bench_scene.render.resolution_x=1600;bench_scene.render.resolution_y=900
    benches=[]
    bench_specimens=[]
    for j,(s_bend,sub)in enumerate(((0.,0),(.08,0),(0.,1),(.08,1))):
        name='PCE_Bench_S'+('000'if s_bend==0 else'008')+'_Sub'+str(sub)
        obj=live_object(name,bench,bench_scene.collection,bark,{'Straight':False,'S Bend':s_bend,'Wood Subdivision':sub})
        obj.location.x=(j-1.5)*1.4;benches.append(obj);text(bench_scene,'Cubic S='+str(s_bend)+' / Sub '+str(sub),(obj.location.x,-.15,-.25),.13)
        bench_specimens.append({'object':name,'s_bend':s_bend,'subdivision':sub})
    manifest['bench']={'scene':bench_scene.name,'group':bench.name,'objects':[o.name for o in benches],'framing':frame_scene(bench_scene,benches),
                       'specimens':bench_specimens,'s_direction':[1,0,0],
                       'controls':{'Start':[0,0,0],'Control 1':[0,0,1],'Control 2':[0,0,2],'End':[0,0,3],'Root Radius':.2,'Tip Radius':.01,'S Bend':.08}}
    # Selected default: editable bare-wood smooth curve/taper, no seed inputs.
    default=bpy.data.scenes[manifest['recipes']['Mondstadt']['scene']];bpy.context.window.scene=default
    live=bpy.data.objects[manifest['recipes']['Mondstadt']['live_object']];bpy.context.view_layer.objects.active=live;live.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.shading.type='MATERIAL'
    txt=bpy.data.texts.new('PCE_Experiment.json');txt.write(json.dumps(manifest,ensure_ascii=False,indent=2))
    helptext=bpy.data.texts.new('PCE_README.txt');helptext.write('EXPERIMENTAL WOOD ONLY — CUBIC/RADII EXTENSION\nBezier 4 Controls + deterministic S Bend; no random, foliage or age.\nSaved user samples/radial/subdivision/radius settings are retained; Mondstadt Live remains 6 rings x 8 radial segments.\nRoot Start Offset / Control 1 Offset / Control 2 Offset / Root End Offset are independent.\nEach PCE_<asset>_Hierarchy Axis_N call exposes Start / Control 1 / Control 2 / End. Debug View=Controls shows four controls.\nBranch Radius Limit=.8, internally clamped .05.. .95. Every non-root axis uniformly scales its requested profile so its root remains strictly smaller than the final parent attachment radius; global Radius Scale is applied once.\nSource curves are resampled to the user ring count after higher internal cubic evaluation resolution.\nPCE_<asset>_Compare: accepted user v2 vs cubic S0 linear / S.08 measured / S.08 linear. All comparison columns use fixed 65x32 sampling for fairness; Live preserves user settings.\nPCE_SingleAxisBench: pure S0/.08 with subdivision 0/1, fixed 65x32 sampling.\nUnit circle -> Curve to Mesh explicit radius scale once. Nonzero tips; separate capped tubes, no fork fusion. Smooth Normal user group retained as reference.\n')
    output.parent.mkdir(parents=True,exist_ok=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Read-only source changed')
    write_json(receipt,{'schema':'pcg-plants.bezier-cone-build.v2','revision':'cubic-radii-v3','staged_output':str(output.relative_to(ROOT)).replace('\\','/'),'sha256':sha(output),
                        'source_sha256':SOURCE_SHA,'script_sha256':sha(SCRIPT),'groups':{g.name:len(g.nodes)for g in bpy.data.node_groups},'manifest':manifest})
    print('__SAVED_EXPERIMENT__',str(output),sha(output),flush=True)


if __name__=='__main__':main()
