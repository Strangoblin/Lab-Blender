"""Native growth and three-channel variation of measured tree recipes.

All random values use persistent axis IDs and a channel seed. Growth changes
sampling fronts and thickness, never random identity. This module only builds
node graphs; it neither reads nor writes a .blend file.
"""
from __future__ import annotations

from pcg_plants import trunk_forms


def _input(inp, name, default):
    socket = inp.outputs.get(name)
    return default if socket is None else socket


def _scale(g, vector, factor):
    return g.vector('MULTIPLY', vector, g.combine(factor, factor, factor))


def _switch(g, flag, false, true, kind='FLOAT'):
    node = g.node('GeometryNodeSwitch', 'Measured tree field selection', input_type=kind)
    for name, value in [('Switch', flag), ('False', false), ('True', true)]:
        g.put(node.inputs[name], value)
    return node.outputs[0]


def _clamp(g, value, lower=0., upper=1.):
    return g.math('MINIMUM', g.math('MAXIMUM', value, lower), upper)


def _rotate(g, vector, euler):
    node = g.node('ShaderNodeVectorRotate', 'Persistent axis three-dimensional frame',
                  rotation_type='EULER_XYZ')
    g.put(node.inputs['Vector'], vector)
    g.put(node.inputs['Rotation'], euler)
    return node.outputs['Vector']


def transform_vector(g, vector, frame):
    """Apply three explicit frame columns; safe for a shared native leaf graph."""
    separate = g.node('ShaderNodeSeparateXYZ', 'Frame vector components')
    g.put(separate.inputs['Vector'], vector)
    result = None
    for column, socket in zip(frame, separate.outputs):
        term = _scale(g, column, socket)
        result = term if result is None else g.vector('ADD', result, term)
    return result


def _tangent_frame(g, source, target, weight=1.):
    """Shortest proper rotation taking a measured tangent to its warped one.

    A rigid frame transports section offsets and foliage normals. It does not
    stretch them, and does not apply the macro centerline bend a second time.
    """
    unit = []
    for value in (source, target):
        node = g.node('ShaderNodeVectorMath', 'Unit source or warped leader tangent', operation='NORMALIZE')
        g.put(node.inputs[0], value)
        unit.append(node.outputs['Vector'])
    cross = g.node('ShaderNodeVectorMath', 'Leader tangent rotation axis', operation='CROSS_PRODUCT')
    g.put(cross.inputs[0], unit[0])
    g.put(cross.inputs[1], unit[1])
    dot = g.node('ShaderNodeVectorMath', 'Leader tangent rotation cosine', operation='DOT_PRODUCT')
    g.put(dot.inputs[0], unit[0])
    g.put(dot.inputs[1], unit[1])
    angle = g.math('MULTIPLY', g.math('ARCCOSINE', _clamp(g, dot.outputs['Value'], -1., 1.)), weight)
    result = []
    for basis in ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)):
        rotate = g.node('ShaderNodeVectorRotate', 'Proper leader profile and foliage frame', rotation_type='AXIS_ANGLE')
        g.put(rotate.inputs['Vector'], basis)
        g.put(rotate.inputs['Axis'], cross.outputs['Vector'])
        g.put(rotate.inputs['Angle'], angle)
        result.append(rotate.outputs['Vector'])
    return result


def reference_curves(g, geometry):
    """Build the read-only measured curves in persistent, ascending axis order."""
    points = g.node('GeometryNodeMeshToPoints', 'Unmodified measured source-axis scaffold', mode='VERTICES')
    g.put(points.inputs['Mesh'], geometry)
    curves = g.node('GeometryNodePointsToCurves', 'Reference axes ordered by persistent axis ID')
    g.put(curves.inputs['Points'], points.outputs['Points'])
    g.put(curves.inputs['Curve Group ID'], g.attr('pcr_axis', 'INT'))
    g.put(curves.inputs['Weight'], g.attr('pcr_node', 'INT'))
    return curves.outputs['Curves']


def sample_curve(g, curves, identity, factor, value=None, data_type='FLOAT'):
    node = g.node('GeometryNodeSampleCurve', 'Sample measured axis at its current growth front',
                  mode='FACTOR', use_all_curves=False, data_type=data_type)
    g.put(node.inputs['Curves'], curves)
    g.put(node.inputs['Curve Index'], g.math('MAXIMUM', identity, 0))
    g.put(node.inputs['Factor'], factor)
    if value is not None:
        g.put(node.inputs['Value'], value)
    return node


def deform_geometry(g, geo, inp, recipe, ref_curves, extra_u=0.):
    """Shared native hierarchy for wood centers and attached foliage groups.

    Required recipe attributes are pg_axis/u/root_offset/axis_root/role/birth/
    end followed by a zero-based path level. Padded axes are -1. A source axis
    contribution is sampled at min(source_u, front), relative to its root, and
    added to its measured parent-relative root offset. Thus branches actually
    grow along the recovered curve and retain their source detached-root gap.

    Output pg_frame_x/y/z contains accumulated proper rotation (no global
    dimensions), pg_radius_scale contains age and own-axis thickness variation,
    pg_growth is the current axis front. pg_alive includes every ancestor's
    density/birth/attachment gate and a host's requested-u arrival gate.
    pg_effective_u is the requested host u; pg_sample_u is the clipped sample.
    The optional extra_u shifts only the current axis host.
    """
    depth = int(recipe['max_depth'])
    age = _input(inp, 'Growth', 1.)
    trunk_seed = _input(inp, 'Trunk Seed', 7)
    branch_seed = _input(inp, 'Branch Seed', 7)
    trunk_variation = _input(inp, 'Trunk Variation', 0.)
    branch_variation = _input(inp, 'Branch Variation', 0.)
    density = _input(inp, 'Branch Density', 1.)
    form = trunk_forms.context(g, inp, recipe)
    form['reference_curves'] = ref_curves
    frame = [(1., 0., 0.), (0., 1., 0.), (0., 0., 1.)]
    total, alive = (0., 0., 0.), 1.
    own_front, own_u, own_effective, own_radius = 1., 0., 0., 1.
    own_length, own_birth, own_end = 1., 0., 1.
    own_macro, own_taper, own_phase = 1., 1., 0.
    parent_role, ancestor_arrival = -1., 0.
    path_diagnostics = []
    for level in range(depth):
        suffix = str(level)
        identity = g.attr('pg_axis' + suffix, 'INT')
        exists = g.math('GREATER_THAN', identity, -.5)
        role = g.attr('pg_role' + suffix, 'INT')
        is_branch = g.math('GREATER_THAN', role, .5)
        source_u = g.attr('pg_u' + suffix)
        # A host has exactly one last valid axis, irrespective of path depth.
        next_identity = g.attr('pg_axis' + str(level + 1), 'INT') if level + 1 < depth else -1.
        last = g.math('MULTIPLY', exists, g.math('LESS_THAN', next_identity, -.5))
        source_u = _clamp(g, g.math('ADD', source_u, g.math('MULTIPLY', last, extra_u)))
        if level + 1 < depth:
            next_role = g.attr('pg_role' + str(level + 1), 'INT')
            next_exists = g.math('GREATER_THAN', next_identity, -.5)
            next_branch = g.math('GREATER_THAN', next_role, .5)
            shift = g.random(next_identity, branch_seed, -.025, .025, 9311)
            shift = g.math('MULTIPLY', shift, g.math('MULTIPLY', branch_variation,
                           g.math('MULTIPLY', next_exists, next_branch)))
            # Parent anchor and all descendants share this exact offset.
            source_u = _clamp(g, g.math('ADD', source_u, shift))
            source_u = trunk_forms.anchor_u(g, source_u, identity, role,
                                             next_identity, next_role, form)
        birth, end = g.attr('pg_birth' + suffix), g.attr('pg_end' + suffix)
        # A high-fork macro can move a child past its source-time attachment.
        # Delay that child's longitudinal clock, not only its visibility gate.
        birth = g.math('MAXIMUM', birth, ancestor_arrival)
        end = g.math('MINIMUM', 1., g.math('MAXIMUM', end, g.math('ADD', birth, .06)))
        front = _clamp(g, g.math('DIVIDE', g.math('SUBTRACT', age, birth),
                                g.math('MAXIMUM', g.math('SUBTRACT', end, birth), .0001)))
        nursery = g.math('MULTIPLY', last, g.attr('pg_nursery'))
        source_u = _switch(g, nursery, source_u, front)
        path_diagnostics.append((level, source_u, front))
        effective = g.math('MINIMUM', source_u, front)
        sample = sample_curve(g, ref_curves, identity, effective)
        root_offset = g.attr('pg_root_offset' + suffix, 'FLOAT_VECTOR')
        source_delta = g.vector('SUBTRACT', sample.outputs['Position'],
                                g.attr('pg_axis_root' + suffix, 'FLOAT_VECTOR'))
        contribution = g.vector('ADD', source_delta, root_offset)
        macro = trunk_forms.primary_parameters(g, identity, role, parent_role, effective, form)
        angles = []
        for channel, bound in enumerate((.20, .20, .34)):
            branch_angle = g.math('MULTIPLY', g.random(identity, branch_seed, -bound, bound, 9400 + channel), branch_variation)
            angle = _switch(g, is_branch, 0., branch_angle)
            angles.append(g.math('MULTIPLY', angle, exists))
        euler = g.vector('ADD', g.combine(*angles), macro['euler'])
        branch_frame = [transform_vector(g, _rotate(g, unit, euler), frame)
                      for unit in [(1., 0., 0.), (0., 1., 0.), (0., 0., 1.)]]
        length = g.math('ADD', 1., g.math('MULTIPLY',
                    g.random(identity, branch_seed, -.22, .22, 9601),
                    g.math('MULTIPLY', is_branch, branch_variation)))
        length = g.math('MULTIPLY', length, macro['length'])
        warped = trunk_forms.warp_trunk(g, source_delta, identity, effective, form)
        warped_tangent = trunk_forms.warp_tangent(g, sample.outputs['Tangent'], identity, effective, form)
        # All leader axes share one common source frame and one cumulative
        # macro phase. A continuation therefore does not rotate its parent's
        # already bent contribution for a second time.
        basal = _clamp(g, g.math('MULTIPLY', macro['phase'], 20.))
        trunk_frame = _tangent_frame(g, sample.outputs['Tangent'],
                                     warped_tangent, basal)
        # Exact zero variation uses identity, preventing numerical tangent
        # roundoff from changing the accepted mature section reconstruction.
        trunk_frame = [_switch(g, g.math('GREATER_THAN', form['strength'], .000001),
                               unit, vector, 'VECTOR')
                       for unit, vector in zip(((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)), trunk_frame)]
        next_frame = [_switch(g, is_branch, trunk_column, branch_column, 'VECTOR')
                      for trunk_column, branch_column in zip(trunk_frame, branch_frame)]
        next_frame = [_switch(g, exists, previous, current, 'VECTOR')
                      for previous, current in zip(frame, next_frame)]
        # Source detached-root gaps remain measured residuals of the moved
        # parent anchor. No original absolute fork position is added back.
        warped = g.vector('ADD', warped, transform_vector(g, root_offset, frame))
        branch_delta = transform_vector(g, contribution, branch_frame)
        delta = _switch(g, is_branch, warped, branch_delta, 'VECTOR')
        total = g.vector('ADD', total, _scale(g, delta, g.math('MULTIPLY', exists, length)))
        frame = next_frame
        keep = g.math('LESS_THAN', g.random(identity, branch_seed, 0., .999999, 9701), density)
        keep = _switch(g, is_branch, 1., keep)
        grown = g.math('GREATER_THAN', front, .000001)
        # Every ancestor must have reached the next child's shifted anchor.
        if level + 1 < depth:
            attached = g.math('GREATER_THAN', g.math('ADD', front, .000001), source_u)
            grown = g.math('MULTIPLY', grown, _switch(g,
                      g.math('GREATER_THAN', next_identity, -.5), 1., attached))
        keep = _switch(g, exists, 1., g.math('MULTIPLY', keep, grown))
        alive = g.math('MULTIPLY', alive, keep)
        thickness_seed = branch_seed
        thickness_strength = g.math('MULTIPLY', is_branch, branch_variation)
        thickness = g.math('ADD', 1., g.math('MULTIPLY',
                     g.random(identity, thickness_seed, -.18, .18, 9801), thickness_strength))
        thickness = g.math('MULTIPLY', thickness, macro['thickness'])
        # Width development is separate from longitudinal clipping. At age=1
        # all factors are exactly one and recover the accepted mature baseline.
        radial_age = g.math('MULTIPLY', g.math('SQRT', _clamp(g, age)),
                            g.math('ADD', .28, g.math('MULTIPLY', .72, front)))
        own_front = _switch(g, last, own_front, front)
        own_u = _switch(g, last, own_u, source_u)
        own_effective = _switch(g, last, own_effective, effective)
        own_radius = _switch(g, last, own_radius, g.math('MULTIPLY', radial_age, thickness))
        own_length = _switch(g, last, own_length, length)
        own_birth = _switch(g, last, own_birth, birth)
        own_end = _switch(g, last, own_end, end)
        own_macro = _switch(g, last, own_macro, macro['length'])
        own_taper = _switch(g, last, own_taper, macro['thickness'])
        own_phase = _switch(g, last, own_phase, macro['phase'])
        ancestor_arrival = g.math('ADD', birth,
                            g.math('MULTIPLY', g.math('SUBTRACT', end, birth), source_u))
        parent_role = role
    dimensions = g.combine(_input(inp, 'Width Scale', 1.), _input(inp, 'Width Scale', 1.),
                           _input(inp, 'Height Scale', 1.))
    attach = g.node('GeometryNodeInputNamedAttribute', 'Measured foliage offset from axis center', data_type='FLOAT_VECTOR')
    attach.inputs['Name'].default_value = 'pg_attach_offset'
    extent = g.math('ADD', .3, g.math('MULTIPLY', .7, g.math('SQRT', _clamp(g, age))))
    offset = transform_vector(g, _scale(g, attach.outputs['Attribute'], extent), frame)
    center = g.vector('MULTIPLY', g.vector('ADD', total, offset), dimensions)
    # Optional finite-capacity crown staging: a source group starts when its
    # axis has reached 30% of the mature attachment u. It remains attached to
    # the existing sampled tip, then progressively migrates along the growing
    # axis to its mature source attachment. This is a stylized growth stage,
    # not a botanical age calibration; the mature reference is unchanged.
    arrival_u = g.math('MULTIPLY', own_u, _switch(g,
                        g.attr('pg_tip_follow'), 1., .30))
    host_arrived = g.math('GREATER_THAN', g.math('ADD', own_front, .000001), arrival_u)
    alive = g.math('MULTIPLY', alive, _switch(g, attach.outputs['Exists'], 1., host_arrived))
    host_birth = g.math('ADD', own_birth,
                       g.math('MULTIPLY', g.math('SUBTRACT', own_end, own_birth), arrival_u))
    set_position = g.node('GeometryNodeSetPosition', 'Shared growing axis and foliage-host centers')
    g.put(set_position.inputs['Geometry'], geo)
    g.put(set_position.inputs['Position'], center)
    geometry = set_position.outputs['Geometry']
    for name, value, kind in [('pg_center', center, 'FLOAT_VECTOR'),
                              ('pgr_pivot', center, 'FLOAT_VECTOR'),
                              ('pg_growth', own_front, 'FLOAT'),
                              ('pg_source_u', own_u, 'FLOAT'),
                              ('pg_effective_u', own_u, 'FLOAT'),
                              ('pg_sample_u', own_effective, 'FLOAT'),
                              ('pg_arrival_u', arrival_u, 'FLOAT'),
                              ('pg_axis_birth', own_birth, 'FLOAT'),
                              ('pg_axis_end', own_end, 'FLOAT'),
                              ('pg_host_birth', host_birth, 'FLOAT'),
                              ('pg_radius_scale', own_radius, 'FLOAT'),
                              ('pg_length_scale', own_length, 'FLOAT'),
                              ('pg_trunk_form_family', form['family'], 'INT'),
                              ('pg_trunk_strength', form['strength'], 'FLOAT'),
                              ('pg_trunk_anchor_u', own_u, 'FLOAT'),
                              ('pg_trunk_macro_scale', own_macro, 'FLOAT'),
                              ('pg_trunk_taper', own_taper, 'FLOAT'),
                              ('pg_trunk_phase', own_phase, 'FLOAT'),
                              ('pg_alive', alive, 'FLOAT')]:
        geometry = g.store(geometry, name, value, kind)
    for name, vector in zip(('pg_frame_x', 'pg_frame_y', 'pg_frame_z'), frame):
        geometry = g.store(geometry, name, vector, 'FLOAT_VECTOR')
    if form.get('prototype') is not None:
        prototype = form['prototype']
        chosen = _switch(g, prototype['enabled'], 0,
                         g.math('ADD', prototype['index'], 1.), 'INT')
        for name,value,kind in [('pg_trunk_prototype',chosen,'INT'),
                                 ('pg_trunk_prototype_mix',prototype['mix'],'FLOAT')]:
            geometry = g.store(geometry,name,value,kind)
        for name,value in prototype['latent'].items():
            geometry = g.store(geometry,'pg_trunk_'+name,value)
    for level, anchor, front in path_diagnostics:
        geometry = g.store(geometry,'pg_path_anchor_u'+str(level),anchor)
        geometry = g.store(geometry,'pg_path_front'+str(level),front)
    return geometry


def build_wood(g, inp, recipe, ref_curves, bark=None):
    """Generate clipped centerline curves and new 12-sample wood lofts."""
    geometry = deform_geometry(g, inp.outputs['Geometry'], inp, recipe, ref_curves)
    return build_wood_surface(g, geometry, inp, recipe, ref_curves, bark)


def build_wood_surface(g, geometry, inp, recipe, ref_curves, bark=None):
    """Surface-only stage; consumes the captured deformed-scaffold attributes.

    Geometry is the POINT scaffold returned by deform_geometry. No seed,
    hierarchy or growth position is resolved again after this boundary.
    """
    # Keep the first sample beyond the front to obtain an exact moving tip,
    # remove later samples, and retain source endpoint profiles at maturity.
    keep_front = g.math('LESS_THAN', g.attr('pg_prev_u'), g.attr('pg_growth'))
    keep = g.math('MULTIPLY', g.attr('pg_alive'), keep_front)
    delete = g.node('GeometryNodeDeleteGeometry', 'Remove unborn and density-pruned axes, with descendants', domain='POINT')
    g.put(delete.inputs['Geometry'], geometry)
    g.put(delete.inputs['Selection'], g.math('LESS_THAN', keep, .5))
    geometry = delete.outputs['Geometry']
    own_axis = g.attr('pg_axis', 'INT')
    # All source profile attributes must be sampled at the new moving tip.
    effective = g.attr('pg_sample_u')
    count = int(recipe.get('profiles', {}).get('resolution', 12))
    radius_sample = sample_curve(g, ref_curves, own_axis, effective, g.attr('pcr_radius'))
    source_radius = radius_sample.outputs['Value']
    unfinished = g.math('LESS_THAN', g.attr('pg_growth'), .999999)
    at_tip = g.math('GREATER_THAN', g.math('ADD', effective, .000001), g.attr('pg_growth'))
    clipped = g.math('MULTIPLY', unfinished, at_tip)
    tip_factor = _switch(g, clipped, 1., 0.)
    radius_scale = g.math('MULTIPLY', g.attr('pg_radius_scale'), _input(inp, 'Trunk Scale', 1.))
    radius_scale = g.math('MULTIPLY', radius_scale, tip_factor)
    geometry = g.store(geometry, 'pg_radius_factor', radius_scale)
    geometry = g.store(geometry, 'pg_physical_radius', g.math('MULTIPLY', source_radius, radius_scale))
    for prefix in ('pcr_profile_', 'pcr_circle_'):
        for index in range(count):
            name = prefix + str(index)
            sample = sample_curve(g, ref_curves, own_axis, effective,
                                   g.attr(name, 'FLOAT_VECTOR'), 'FLOAT_VECTOR')
            geometry = g.store(geometry, 'pg_sample_' + name, sample.outputs['Value'], 'FLOAT_VECTOR')
    points = g.node('GeometryNodeMeshToPoints', 'Visible growing branch scaffold', mode='VERTICES')
    g.put(points.inputs['Mesh'], geometry)
    curves = g.node('GeometryNodePointsToCurves', 'Growing measured axes in original point order')
    g.put(curves.inputs['Points'], points.outputs['Points'])
    g.put(curves.inputs['Curve Group ID'], g.attr('pg_axis', 'INT'))
    g.put(curves.inputs['Weight'], g.attr('pcr_node', 'INT'))
    radii = g.node('GeometryNodeSetCurveRadius', 'Growth-dependent measured radii')
    g.put(radii.inputs['Curve'], curves.outputs['Curves'])
    g.put(radii.inputs['Radius'], g.attr('pg_physical_radius'))
    circle = g.node('GeometryNodeCurvePrimitiveCircle', 'New twelve-sided loft profile', mode='RADIUS')
    circle.inputs['Resolution'].default_value = count
    circle.inputs['Radius'].default_value = 1.
    index = g.node('GeometryNodeInputIndex', 'Persistent loft ring sample')
    profile = g.store(circle.outputs['Curve'], 'pcr_profile_index', index.outputs['Index'], 'INT')
    loft = g.node('GeometryNodeCurveToMesh', 'New wood topology from growing curves')
    g.put(loft.inputs['Curve'], radii.outputs['Curve'])
    g.put(loft.inputs['Profile Curve'], profile)
    g.put(loft.inputs['Scale'], g.attr('pg_physical_radius'))
    loft.inputs['Fill Caps'].default_value = True

    def selected(prefix):
        switch = g.node('GeometryNodeIndexSwitch', 'Current moving section ' + prefix, data_type='VECTOR')
        while len(switch.index_switch_items) < count:
            switch.index_switch_items.new()
        while len(switch.index_switch_items) > count:
            switch.index_switch_items.remove(switch.index_switch_items[-1])
        g.put(switch.inputs['Index'], g.attr('pcr_profile_index', 'INT'))
        for sample in range(count):
            g.put(switch.inputs[sample + 1], g.attr('pg_sample_' + prefix + str(sample), 'FLOAT_VECTOR'))
        return switch.outputs['Output']

    source, circular = selected('pcr_profile_'), selected('pcr_circle_')
    offset = g.vector('ADD', circular, _scale(g, g.vector('SUBTRACT', source, circular),
                                           _input(inp, 'Source Profile', 1.)))
    frame = [g.attr(name, 'FLOAT_VECTOR') for name in ('pg_frame_x', 'pg_frame_y', 'pg_frame_z')]
    offset = transform_vector(g, offset, frame)
    offset = _scale(g, offset, g.attr('pg_radius_factor'))
    offset = g.vector('MULTIPLY', offset, g.combine(_input(inp, 'Width Scale', 1.),
                      _input(inp, 'Width Scale', 1.), _input(inp, 'Height Scale', 1.)))
    reconstructed = g.node('GeometryNodeSetPosition', 'Measured section samples around growing centerlines')
    g.put(reconstructed.inputs['Geometry'], loft.outputs['Mesh'])
    g.put(reconstructed.inputs['Position'], g.vector('ADD', g.attr('pg_center', 'FLOAT_VECTOR'), offset))
    wood = reconstructed.outputs['Geometry']
    if bark is not None:
        material = g.node('GeometryNodeSetMaterial', 'Bark on generated growing wood')
        g.put(material.inputs['Geometry'], wood)
        g.put(material.inputs['Material'], bark)
        wood = material.outputs['Geometry']
    shade = g.node('GeometryNodeSetShadeSmooth', 'Smooth generated wood', domain='FACE')
    g.put(shade.inputs['Geometry'], wood)
    wood = shade.outputs['Geometry']
    result = {'Skeleton Curves': radii.outputs['Curve'], 'Stems': wood}
    for role, name in enumerate(('Trunk', 'Boughs', 'Twigs')):
        separate = g.node('GeometryNodeSeparateGeometry', 'Semantic ' + name, domain='FACE')
        g.put(separate.inputs['Geometry'], wood)
        g.put(separate.inputs['Selection'], g.math('COMPARE', g.attr('pg_role', 'INT'), role))
        result[name] = separate.outputs['Selection']
    return result
