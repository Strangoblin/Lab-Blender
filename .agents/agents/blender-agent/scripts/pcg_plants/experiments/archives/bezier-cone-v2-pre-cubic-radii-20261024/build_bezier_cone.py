"""Build a fresh deterministic three-control Bezier and circular sweep study.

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
from mathutils import Vector

SCRIPT = Path(__file__).resolve()
ROOT = next(p for p in SCRIPT.parents if (p / 'AGENTS.md').is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPT.parents[2]))
from pcg_plants.build import Graph
from pcg.core.rna import assign_parameters

BASE = ROOT / 'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE = BASE / 'sources/session-copy.blend'
SOURCE_SHA = '1c0d9d8b9766c1bcf8a11b4e2195589bf808455c610db50a8158b62a37122a70'
CURVE_MODES = ('Measured Polyline', 'Bezier 3 Controls', 'Straight')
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
    for name in ('Start', 'Middle', 'End'):
        g.input(name, 'NodeSocketVector', description='Middle is a quadratic Bezier control, not a point the curve must pass through.')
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
    quadratic = g.node('GeometryNodeCurveQuadraticBezier', 'Exactly three controls: quadratic Bezier')
    g.put(quadratic.inputs['Resolution'], g.math('SUBTRACT', i.outputs['Longitudinal Samples'], 1))
    for name in ('Start', 'Middle', 'End'):
        g.put(quadratic.inputs[name], i.outputs[name])
    line = g.node('GeometryNodeCurvePrimitiveLine', 'Zero curvature baseline', mode='POINTS')
    for name in ('Start', 'End'):
        g.put(line.inputs[name], i.outputs[name])
    curve = typed_switch(g, g.math('COMPARE', i.outputs['Curve Mode'], 0), quadratic.outputs['Curve'], source.outputs['Geometry'], 'GEOMETRY')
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
    for j, name in enumerate(('Start', 'Middle', 'End')):
        p = g.node('GeometryNodePoints', 'Editable ' + name + ' control')
        p.inputs['Count'].default_value = 1
        g.put(p.inputs['Position'], i.outputs[name]); p.inputs['Radius'].default_value = .035
        geometry = g.store(p.outputs['Points'], 'pgx_axis', i.outputs['Axis ID'], 'INT')
        geometry = g.store(geometry, 'pgx_control_index', j, 'INT'); points.append(geometry)
    for a, b in (('Start', 'Middle'), ('Middle', 'End')):
        edge = g.node('GeometryNodeCurvePrimitiveLine', a + ' to ' + b + ' control edge', mode='POINTS')
        g.put(edge.inputs['Start'], i.outputs[a]); g.put(edge.inputs['End'], i.outputs[b]); edges.append(edge.outputs['Curve'])
    for name, geometries in (('Control Points', points), ('Control Polygon', edges)):
        join = g.node('GeometryNodeJoinGeometry', name)
        for geometry in geometries: g.put(join.inputs['Geometry'], geometry)
        g.put(o.inputs[name], join.outputs['Geometry'])
    return group_finish(g, 'Fixed source polyline / exactly three-control native Bezier / line. No random or per-point fitting.')


def attach_group(transport):
    g = Graph('PCE_AttachAxis')
    for name in ('Local Curve', 'Control Points', 'Control Polygon', 'Parent Curve'):
        g.input(name, 'NodeSocketGeometry')
    g.input('Has Parent', 'NodeSocketBool', False)
    g.input('Parent U', 'NodeSocketFloat', 0., 0., 1.)
    g.input('Source Parent Tangent', 'NodeSocketVector', (0., 0., 1.))
    g.input('Root Origin', 'NodeSocketVector')
    for name in ('Curve', 'Control Points', 'Control Polygon'):
        g.output(name)
    i, o = input_output(g)
    parent = sample(g, i.outputs['Parent Curve'], i.outputs['Parent U'])
    origin = typed_switch(g, i.outputs['Has Parent'], i.outputs['Root Origin'], parent.outputs['Position'], 'VECTOR')
    pos = g.node('GeometryNodeInputPosition')
    rotate = g.group(transport, 'Transport the full child axis with the parent tangent')
    for name, value in (('Vector', pos.outputs['Position']), ('Source Tangent', i.outputs['Source Parent Tangent']),
                        ('Target Tangent', parent.outputs['Tangent'])):
        g.put(rotate.inputs[name], value)
    new_position = typed_switch(g, i.outputs['Has Parent'], pos.outputs['Position'], rotate.outputs['Vector'], 'VECTOR')
    new_position = g.vector('ADD', new_position, origin)
    for source, target in (('Local Curve', 'Curve'), ('Control Points', 'Control Points'), ('Control Polygon', 'Control Polygon')):
        move = g.node('GeometryNodeSetPosition', 'Rigid axis attachment, not profile restoration')
        g.put(move.inputs['Geometry'], i.outputs[source]); g.put(move.inputs['Position'], new_position)
        g.put(o.inputs[target], move.outputs['Geometry'])
    return group_finish(g, 'Child root exactly samples its rebuilt parent. Rigid proper tangent transport preserves local smoothness.')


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


def source_curve(key, identity, points, collection):
    curve = bpy.data.curves.new('PCE_Source_'+key+'_'+str(identity), 'CURVE')
    curve.dimensions = '3D'; curve.resolution_u = 1
    spline = curve.splines.new('POLY'); spline.points.add(len(points)-1)
    for p, row in zip(spline.points, points):
        p.co = (*row[:3], 1.); p.radius = max(float(row[3]), .0001)
    obj = bpy.data.objects.new(curve.name, curve); collection.objects.link(obj)
    obj.hide_render = True; obj.hide_set(True)
    return obj


def tree_group(key, recipe, sources, modules):
    g = Graph('PCE_'+key+'_Tree')
    g.input('Curve Mode', 'NodeSocketMenu')
    g.input('Radius Mode', 'NodeSocketMenu')
    g.input('Longitudinal Samples', 'NodeSocketInt', 65, 3, 257)
    g.input('Radial Segments', 'NodeSocketInt', 32, 8, 128)
    g.input('Wood Subdivision', 'NodeSocketInt', 0, 0, 2)
    for name in ('Root Start Offset', 'Middle Control Offset', 'Root End Offset'):
        g.input(name, 'NodeSocketVector', (0., 0., 0.), description='Applied to the root axis only; children follow the resulting parent curves.')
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
    for name in ('Root Start Offset', 'Middle Control Offset', 'Root End Offset'):
        hierarchy.input(name, 'NodeSocketVector')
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
        cs = controls(points); root_radius = float(points[0][3]); tip_radius = max(float(points[-1][3]), root_radius*.015, .0001)
        node = hierarchy.group(modules['axis'], 'Axis '+str(identity)+' / '+axis['growth']['role_name'])
        node.name = 'Axis_'+str(identity)
        node.inputs['Source Curve'].default_value = sources[identity]
        for name, point, offset in zip(('Start','Middle','End'),cs,('Root Start Offset','Middle Control Offset','Root End Offset')):
            value = hierarchy.vector('ADD', point, hi.outputs[offset]) if parent < 0 else point
            hierarchy.put(node.inputs[name], value)
        for name in ('Curve Mode','Radius Mode','Longitudinal Samples','Radius Scale'):
            hierarchy.put(node.inputs[name], hi.outputs[name])
        node.inputs['Axis ID'].default_value = identity
        node.inputs['Root Radius'].default_value = root_radius; node.inputs['Tip Radius'].default_value = tip_radius
        attach = hierarchy.group(modules['attach'], 'Attach axis '+str(identity)+' to '+str(parent))
        attach.name = 'Attach_'+str(identity)
        for a,b in (('Local Curve','Curve'),('Control Points','Control Points'),('Control Polygon','Control Polygon')):
            hierarchy.put(attach.inputs[a], node.outputs[b])
        attach.inputs['Has Parent'].default_value = parent >= 0
        attach.inputs['Parent U'].default_value = float(axis['parent_u'])
        attach.inputs['Root Origin'].default_value = tuple(xyz[0])
        if parent >= 0:
            hierarchy.put(attach.inputs['Parent Curve'], built[parent].outputs['Curve'])
            attach.inputs['Source Parent Tangent'].default_value = arc(axes[parent]['world_points'], float(axis['parent_u']))[1]
        built[identity] = attach
        depth = len(axis['growth']['path'])-1
        if depth not in frames:
            frame = hierarchy.node('NodeFrame', 'Hierarchy depth '+str(depth)); frame.label = 'Depth '+str(depth)+' — fixed source axes'; frames[depth]=frame
        node.parent = frames[depth]; attach.parent = frames[depth]
        node.location = (identity%6*480, -(identity//6)*260); attach.location=(node.location.x+230,node.location.y)
        records.append({'id':identity,'parent':parent,'parent_u':float(axis['parent_u']),
                        'source_object':sources[identity].name,'local_points':points,'source_origin':list(xyz[0]),
                        'controls':cs,'root_radius':root_radius,'tip_radius':tip_radius,
                        'axis_node':node.name,'attach_node':attach.name,'role':axis['growth']['role_name']})
    for output, socket in (('Curves','Curve'),('Control Points','Control Points'),('Control Polygon','Control Polygon')):
        join=hierarchy.node('GeometryNodeJoinGeometry',output)
        for attach in built.values(): hierarchy.put(join.inputs['Geometry'],attach.outputs[socket])
        hierarchy.put(ho.inputs[output],join.outputs['Geometry'])
    htree=group_finish(hierarchy,'Fixed source hierarchy with shared three-control curves and parent-following attachments.')
    hnode=g.group(htree,'Hierarchy: one shared curve and attachment call per axis')
    g.put(hnode.inputs['Curve Mode'],cm);g.put(hnode.inputs['Radius Mode'],rm)
    for name in ('Longitudinal Samples','Root Start Offset','Middle Control Offset','Root End Offset','Radius Scale'):
        g.put(hnode.inputs[name],i.outputs[name])
    surface=g.group(modules['surface'],'Circular sweep only')
    g.put(surface.inputs['Curves'],hnode.outputs['Curves'])
    for name in ('Radial Segments','Wood Subdivision','Bark Material'):g.put(surface.inputs[name],i.outputs[name])
    # Debug curves use a fixed thin circular sweep, not inherited profile noise.
    debug_circle=g.node('GeometryNodeCurvePrimitiveCircle','Control polygon thickness',mode='RADIUS')
    debug_circle.inputs['Radius'].default_value=.008;debug_circle.inputs['Resolution'].default_value=8
    debug_sweep=g.node('GeometryNodeCurveToMesh','Visible control polygon')
    g.put(debug_sweep.inputs['Curve'],hnode.outputs['Control Polygon']);g.put(debug_sweep.inputs['Profile Curve'],debug_circle.outputs['Curve'])
    sphere=g.node('GeometryNodeMeshIcoSphere','Visible three controls per axis');sphere.inputs['Radius'].default_value=.035;sphere.inputs['Subdivisions'].default_value=1
    inst=g.node('GeometryNodeInstanceOnPoints','Controls are editable in hierarchy node calls')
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
            socket.default_value={'Curve Mode':'Bezier 3 Controls','Radius Mode':'Linear Taper','Debug View':'Surface'}[socket.name]
    return group_finish(g,'Experimental wood only. No seeds, age or foliage. Three-control curve and circular taper are independently switchable.'),records,htree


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
    for name,value in (('Start',(0,0,0)),('Middle',(.45,0,1.5)),('End',(0,0,3))):g.input(name,'NodeSocketVector',value)
    for name,value in (('Root Radius',.2),('Tip Radius',.01)):g.input(name,'NodeSocketFloat',value,.0001,100.)
    g.input('Straight','NodeSocketBool',False)
    g.input('Longitudinal Samples','NodeSocketInt',65,3,257);g.input('Radial Segments','NodeSocketInt',32,8,128)
    g.input('Wood Subdivision','NodeSocketInt',0,0,2);g.input('Bark Material','NodeSocketMaterial')
    g.output('Geometry');g.output('Skeleton Curves')
    i,o=input_output(g);curve=g.group(axis,'Same shared axis builder as the trees')
    for name in ('Start','Middle','End','Root Radius','Tip Radius','Longitudinal Samples'):g.put(curve.inputs[name],i.outputs[name])
    curve.inputs['Radius Mode'].default_value=1
    g.put(curve.inputs['Curve Mode'],g.math('ADD',1,i.outputs['Straight']))
    sweep=g.group(surface,'Same shared circular sweep as the trees')
    g.put(sweep.inputs['Curves'],curve.outputs['Curve'])
    for name in ('Radial Segments','Wood Subdivision','Bark Material'):g.put(sweep.inputs[name],i.outputs[name])
    g.put(o.inputs['Geometry'],sweep.outputs['Mesh']);g.put(o.inputs['Skeleton Curves'],curve.outputs['Curve'])
    return group_finish(g,'r(t)=0.2+(0.01-0.2)t by default. No random, measured profile, parent or asset dependency.')


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',default='PCG-Bezier-Cone-Experiment-v1.blend')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]if '--'in sys.argv else [])
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Factory background --disable-autoexec required')
    output=BASE/args.output;recovery=BASE/'recovery'/output.name;receipt=BASE/'reports'/('build-'+output.stem+'.json')
    if output.parent!=BASE or any(p.exists()for p in (output,recovery,receipt)):raise FileExistsError('Fresh experiment outputs required')
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Session source identity mismatch')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False)
    registry=json.loads(bpy.data.texts['PGR_Registry.json'].as_string());recipes=registry['recipes']
    smooth=bpy.data.node_groups[registry['smooth_group']]
    smooth_source=BASE/'sources/Smooth-Normal-Reference.blend'
    if not smooth_source.exists():
        bpy.data.libraries.write(str(smooth_source),{smooth},fake_user=True)
    snapshots={}
    for key,recipe in recipes.items():
        scene=bpy.data.scenes[recipe['scene']];bpy.context.window.scene=scene
        obj=bpy.data.objects[recipe['object']];mod=obj.modifiers[recipe['modifier']]
        assign_parameters(mod,{'Growth':1.,'Trunk Variation':0.,'Branch Variation':0.,'Foliage Variation':0.,'Show Foliage':False},defaults=False)
        obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
        dep=bpy.context.evaluated_depsgraph_get();dep.update();ev=obj.evaluated_get(dep);mesh=ev.to_mesh()
        try:snapshots[key]={'vertices':[list(v.co)for v in mesh.vertices],'faces':[list(p.vertices)for p in mesh.polygons]}
        finally:ev.to_mesh_clear()
        print('__SNAPSHOT__',key,len(snapshots[key]['vertices']),flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(smooth_source),link=False)as(src,dst):dst.node_groups=[registry['smooth_group']]
    bpy.data.node_groups[registry['smooth_group']].use_fake_user=True
    source_scene=bpy.context.scene;source_scene.name='PCE_Sources';source_scene.use_fake_user=True
    source_collection=bpy.data.collections.new('PCE_ReadOnly_Source_Curves');source_scene.collection.children.link(source_collection)
    # Sources are linked to a separate scene: Object Info reads them without showing them in the specimen view.
    bark=material('PCE_Uniform_Diagnostic_Bark',(.34,.20,.105))
    transport=rotation_group();axis=axis_group();attach=attach_group(transport);surface=surface_group()
    modules={'axis':axis,'attach':attach,'surface':surface,'transport':transport}
    manifest={'schema':'pcg-plants.bezier-cone-experiment.v1','source':str(SOURCE.relative_to(ROOT)).replace('\\','/'),'source_sha256':SOURCE_SHA,
              'scope':'deterministic wood experiment; no foliage, age, seeds, fork fusion or production-runtime replacement',
              'modules':{k:v.name for k,v in modules.items()},'curve_modes':list(CURVE_MODES),'radius_modes':list(RADIUS_MODES),'recipes':{},
              'smooth_normal_reference':{'group':registry['smooth_group'],'library':str(smooth_source.relative_to(ROOT)).replace('\\','/'),'sha256':sha(smooth_source),'runtime_used':False}}
    columns=(('Old source-profile wood',None,None),('Polyline + linear circular sweep','Measured Polyline','Linear Taper'),
             ('Bezier + measured radius','Bezier 3 Controls','Measured'),('Bezier + linear circular sweep','Bezier 3 Controls','Linear Taper'))
    for key,recipe in recipes.items():
        sources={}
        for a in recipe['axes']:
            origin=Vector(a['world_points'][0][:3]);points=[[*(Vector(p[:3])-origin),p[3]]for p in a['world_points']]
            sources[int(a['id'])]=source_curve(key,int(a['id']),points,source_collection)
        tree,axes,hierarchy=tree_group(key,recipe,sources,modules)
        live_scene=setup_scene(bpy.data.scenes.new('PCE_'+key+'_Live'))
        live=live_object('PCE_'+key+'_Editable',tree,live_scene.collection,bark,{'Curve Mode':'Bezier 3 Controls','Radius Mode':'Linear Taper','Debug View':'Surface'})
        frame=frame_scene(live_scene,[live])
        compare=setup_scene(bpy.data.scenes.new('PCE_'+key+'_Compare'));compare.render.resolution_x=2048;compare.render.resolution_y=700
        span=max(recipe['studio']['bounds'][1][0]-recipe['studio']['bounds'][0][0],recipe['height']*.65)*1.5
        objects=[];records=[]
        for index,(label,cm,rm)in enumerate(columns):
            if cm is None:
                snap=snapshots[key];obj=mesh_object('PCE_'+key+'_OldStaticWood',snap['vertices'],snap['faces'],compare.collection,bark)
            else:obj=live_object('PCE_'+key+'_Comparison_'+str(index),tree,compare.collection,bark,{'Curve Mode':cm,'Radius Mode':rm,'Debug View':'Surface'})
            obj.location.x=(index-1.5)*span;objects.append(obj)
            text(compare,label,(obj.location.x,-.1,-recipe['height']*.08),recipe['height']*.025)
            records.append({'column':index,'label':label,'object':obj.name,'curve_mode':cm,'radius_mode':rm,'kind':'static-source-wood'if cm is None else'native-experiment'})
        compare_frame=frame_scene(compare,objects)
        manifest['recipes'][key]={'root_group':tree.name,'hierarchy_group':hierarchy.name,'live_object':live.name,'modifier':'Experimental Wood','scene':live_scene.name,
                                   'axes':axes,'live_framing':frame,'comparison_scene':compare.name,'comparison':records,'comparison_framing':compare_frame}
        print('__EXPERIMENT_TREE__',key,len(axes),'axes',flush=True)
    bench=bench_group(axis,surface);bench_scene=setup_scene(bpy.data.scenes.new('PCE_SingleAxisBench'));bench_scene.render.resolution_x=1600;bench_scene.render.resolution_y=900
    benches=[]
    for j,(straight,sub)in enumerate(((True,0),(True,1),(False,0),(False,1))):
        obj=live_object('PCE_Bench_'+('Straight'if straight else'Bezier')+'_Sub'+str(sub),bench,bench_scene.collection,bark,{'Straight':straight,'Wood Subdivision':sub})
        obj.location.x=(j-1.5)*1.4;benches.append(obj);text(bench_scene,('Straight'if straight else'Bezier')+' / Subdivision '+str(sub),(obj.location.x,-.15,-.25),.13)
    manifest['bench']={'scene':bench_scene.name,'group':bench.name,'objects':[o.name for o in benches],'framing':frame_scene(bench_scene,benches),
                       'controls':{'Start':[0,0,0],'Middle':[.45,0,1.5],'End':[0,0,3],'Root Radius':.2,'Tip Radius':.01}}
    # Selected default: editable bare-wood smooth curve/taper, no seed inputs.
    default=bpy.data.scenes[manifest['recipes']['Mondstadt']['scene']];bpy.context.window.scene=default
    live=bpy.data.objects[manifest['recipes']['Mondstadt']['live_object']];bpy.context.view_layer.objects.active=live;live.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.shading.type='MATERIAL'
    txt=bpy.data.texts.new('PCE_Experiment.json');txt.write(json.dumps(manifest,ensure_ascii=False,indent=2))
    helptext=bpy.data.texts.new('PCE_README.txt');helptext.write('EXPERIMENTAL WOOD ONLY\nDefault: Bezier 3 Controls + Linear Taper.\nModifier: Curve Mode / Radius Mode / Longitudinal Samples / Radial Segments / Wood Subdivision.\nRoot Start Offset, Middle Control Offset and Root End Offset edit the main axis; children follow.\nIn the PCE_<asset>_Hierarchy node group, each Axis_N call exposes exact Start/Middle/End control inputs.\nMiddle is a control point, not an interpolation target. Debug View=Controls exposes control spheres and polygons.\nPCE_<asset>_Compare: same camera, four columns. PCE_SingleAxisBench: straight/Bezier and subdivision 0/1.\nSurface uses a unit circle and Input Radius -> Curve to Mesh Scale once. Tip radius is nonzero: truncated cones.\nBranches are separate capped tubes; intersections are not fused. Smooth Normal user group is retained as an unused reference.\n')
    output.parent.mkdir(parents=True,exist_ok=True);recovery.parent.mkdir(parents=True,exist_ok=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output));shutil.copy2(output,recovery)
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Read-only source changed')
    write_json(receipt,{'schema':'pcg-plants.bezier-cone-build.v1','output':str(output.relative_to(ROOT)).replace('\\','/'),'sha256':sha(output),
                        'recovery':str(recovery.relative_to(ROOT)).replace('\\','/'),'recovery_sha256':sha(recovery),
                        'source_sha256':SOURCE_SHA,'script_sha256':sha(SCRIPT),'groups':{g.name:len(g.nodes)for g in bpy.data.node_groups},'manifest':manifest})
    print('__SAVED_EXPERIMENT__',str(output),sha(output),flush=True)


if __name__=='__main__':main()
