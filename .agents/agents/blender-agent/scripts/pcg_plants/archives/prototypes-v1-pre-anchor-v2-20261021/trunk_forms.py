"""Native, recipe-constrained trunk form fields.

These are deformations of the recovered axis capacity, not new branching
topology. A form selects a coherent leader trajectory and primary-fork layout;
small branch noise belongs to the independent Branch channel. All functions
only construct Geometry Nodes and never save a Blender file.
"""
from __future__ import annotations

from math import pi


TRUNK_FORMS = ('Auto', 'Reference', 'Upright', 'Swept', 'S-Curve', 'Low Fork', 'High Fork')


def _global_id(g):
    """An explicitly linked constant, never Random Value's implicit point ID.

    In Blender the unlinked ID socket has an implicit ID field; assigning its
    visible default zero does not replace that field. Whole-tree decisions
    must be fed by a constant node, or every sample gets a different form.
    """
    value = getattr(g, '_trunk_global_identity', None)
    if value is None:
        node = g.node('FunctionNodeInputInt', 'Whole-tree semantic random identity (explicit constant)', integer=0)
        value = node.outputs['Integer']
        g._trunk_global_identity = value
    return value


def policy_metadata(recipe):
    pine = recipe.get('key') == 'Fontaine_Pine'
    return {
        'schema': 'pcg-plants.trunk-forms.v1',
        'menu': list(TRUNK_FORMS),
        'allowed_auto_forms': list(TRUNK_FORMS[2:5] if pine else TRUNK_FORMS[2:]),
        'unsupported_explicit_fallback': 'Upright' if pine else None,
        'dominance': 'single measured leader' if pine else 'measured leader and primary bough capacity',
        'reference': 'Trunk macro and micro variation disabled; Branch and Foliage remain independent.',
        'zero_variation': 'Exact mature reference layout for every form and every trunk seed.',
        'leader_phase': 'One cumulative measured leader arc; the waveform does not restart at recovered-axis seams.',
        'capacity': 'Existing recovered axes only. Low/High Fork remap primary anchors and proportions; no new fork topology.',
        'ownership': 'Trunk Seed owns leader trajectory, primary attachment u, primary bough heading/length, taper and base flare.',
        'growth_gate': 'Every child waits for the shifted parent attachment, and its local birth is delayed to that arrival.',
        'root': 'Root center fixed; first basal profile retains the reference orientation.',
    }


def _switch(g, flag, false, true, kind='FLOAT'):
    node = g.node('GeometryNodeSwitch', 'Trunk form field', input_type=kind)
    for name, value in [('Switch', flag), ('False', false), ('True', true)]:
        g.put(node.inputs[name], value)
    return node.outputs[0]


def _scale(g, vector, value):
    return g.vector('MULTIPLY', vector, g.combine(value, value, value))


def _clamp(g, value, lo=0., hi=1.):
    return g.math('MINIMUM', g.math('MAXIMUM', value, lo), hi)


def _lookup(g, index, values, label, kind='FLOAT'):
    node = g.node('GeometryNodeIndexSwitch', label, data_type=kind)
    while len(node.index_switch_items) < len(values):
        node.index_switch_items.new()
    while len(node.index_switch_items) > len(values):
        node.index_switch_items.remove(node.index_switch_items[-1])
    g.put(node.inputs['Index'], g.math('MAXIMUM', index, 0.))
    for socket, value in zip(list(node.inputs)[1:], values):
        g.put(socket, value)
    return node.outputs['Output']


def bind_form_menu(g, inp, recipe=None):
    """Bind exactly one menu definition per Graph; wood and leaves share it.

    Returns a resolved integer family (Reference=1 ... High Fork=6). The
    builder only adds the Trunk Form NodeSocketMenu input and sets its default
    to Auto *after* this binding. Pine's unsupported fork forms use Upright.
    """
    cached = getattr(g, '_trunk_form_family', None)
    if cached is not None:
        return cached
    resolved = inp.outputs.get('Resolved Trunk Form')
    if resolved is not None:
        # A modular caller resolves the single external menu once. This is a
        # typed constant socket, not a named attribute read on a new domain.
        g._trunk_form_family = resolved
        return resolved
    menu = inp.outputs.get('Trunk Form')
    if menu is None:
        requested = 0
    else:
        node = g.node('GeometryNodeMenuSwitch', 'Trunk Form: one coherent leader/fork family', data_type='INT')
        node.enum_definition.enum_items.clear()
        for index, label in enumerate(TRUNK_FORMS):
            node.enum_definition.enum_items.new(label)
        g.put(node.inputs['Menu'], menu)
        for index, label in enumerate(TRUNK_FORMS):
            node.inputs[label].default_value = index
        requested = node.outputs['Output']
    g._trunk_form_requested = requested
    pine = (recipe or {}).get('key') == 'Fontaine_Pine'
    allowed = list(range(2, 5 if pine else 7))
    seed = inp.outputs.get('Trunk Seed')
    value = g.random(_global_id(g), 7 if seed is None else seed, 0., .999999, 11001)
    automatic = _lookup(g, g.math('FLOOR', g.math('MULTIPLY', value, len(allowed))),
                        allowed, 'Seed selects a legal coherent trunk family', 'INT')
    family = _switch(g, g.math('LESS_THAN', requested, .5), requested, automatic, 'INT')
    if pine:
        family = _switch(g, g.math('GREATER_THAN', family, 4.5), family, 2, 'INT')
    g._trunk_form_family = family
    return family


def context(g, inp, recipe):
    """Shared form identity, global phase and seeded proportions."""
    cached = getattr(g, '_trunk_form_context', None)
    if cached is not None:
        return cached
    family = bind_form_menu(g, inp, recipe)
    seed = inp.outputs.get('Trunk Seed')
    seed = 7 if seed is None else seed
    variation = inp.outputs.get('Trunk Variation')
    variation = 0. if variation is None else variation
    strength = g.math('MULTIPLY', variation, g.math('GREATER_THAN', family, 1.5))
    phase = g.random(_global_id(g), seed, -pi, pi, 11002)
    axes = sorted(recipe['axes'], key=lambda axis: int(axis['id']))
    leaders = recipe.get('growth', {}).get('leader_axes', [axis['id'] for axis in axes if axis['growth']['role'] == 0])
    by_id = {int(axis['id']): axis for axis in axes}
    starts, cursor = {}, 0.
    for identity in leaders:
        starts[int(identity)] = cursor
        growth = by_id[int(identity)]['growth']
        cursor += float(growth['length']) * float(growth.get('leader_until_u', 1.))
    result = dict(family=family, seed=seed, strength=strength, phase=phase,
                  height=float(recipe['height']), leader_total=max(cursor, .0001),
                  phase_starts=[starts.get(int(axis['id']), 0.) for axis in axes],
                  lengths=[float(axis['growth']['length']) for axis in axes],
                  pine=recipe.get('key') == 'Fontaine_Pine')
    from pcg_plants import trunk_prototypes
    result['prototype'] = trunk_prototypes.context(g, inp, recipe, result)
    g._trunk_form_context = result
    return result


def _form_value(g, form, values, label):
    # Entries 0/1 are unused Auto/Reference after resolution, but carry safe
    # neutral values so a menu or zero-strength field cannot introduce NaNs.
    return _lookup(g, form, [0., 0.] + list(values), label)


def axis_phase(g, identity, u, ctx):
    start = _lookup(g, identity, ctx['phase_starts'], 'Leader cumulative source arc start')
    length = _lookup(g, identity, ctx['lengths'], 'Measured axis arc length')
    begin = g.math('DIVIDE', start, ctx['leader_total'])
    phase = g.math('DIVIDE', g.math('ADD', start, g.math('MULTIPLY', u, length)), ctx['leader_total'])
    return begin, phase


def anchor_u(g, source_u, identity, role, next_identity, next_role, ctx):
    """Remap a trunk-owned primary anchor; leave deeper twigs to Branch."""
    trunk = g.math('LESS_THAN', role, .5)
    child = g.math('MULTIPLY', g.math('GREATER_THAN', next_identity, -.5),
                   g.math('LESS_THAN', next_role, 1.5))
    enabled = g.math('MULTIPLY', ctx['strength'], g.math('MULTIPLY', trunk, child))
    jitter = g.random(next_identity, ctx['seed'], -.19, .19, 11010)
    ordinary = g.math('ADD', source_u, g.math('MULTIPLY', jitter,
                         g.math('MULTIPLY', source_u, g.math('SUBTRACT', 1., source_u))))
    low = g.math('ADD', .06, g.math('MULTIPLY', source_u, .54))
    high = g.math('ADD', .43, g.math('MULTIPLY', source_u, .55))
    target = _switch(g, g.math('COMPARE', ctx['family'], 5.), ordinary, low)
    target = _switch(g, g.math('COMPARE', ctx['family'], 6.), target, high)
    # Keep attachment fronts away from a clipped terminal tip, while variation
    # zero is exactly source_u (including a measured endpoint attachment).
    target = _clamp(g, g.math('ADD', target,
                        g.math('MULTIPLY', jitter, .12)), .035, .97)
    legacy = _clamp(g, g.math('ADD', source_u,
                   g.math('MULTIPLY', enabled, g.math('SUBTRACT', target, source_u))))
    if ctx.get('prototype') is None:
        return legacy
    from pcg_plants import trunk_prototypes
    return _switch(g, ctx['prototype']['enabled'], legacy,
                   trunk_prototypes.anchor(g, source_u, identity, role, next_identity, next_role, ctx))


def _displacement(g, phase, ctx, derivative=False):
    family, seed = ctx['family'], ctx['seed']
    # A single waveform for the entire interpreted leader; recovered tube
    # boundaries do not restart its bend or choose a fresh direction.
    if derivative:
        upright = .045
        swept = g.math('MULTIPLY', g.math('POWER', g.math('MAXIMUM', phase, 0.), .7), .34 * 1.7)
        serpentine = g.math('ADD', g.math('MULTIPLY', g.math('COSINE',
                        g.math('MULTIPLY', phase, pi * 1.8)), .19 * pi * 1.8), .10)
        low = g.math('ADD', g.math('MULTIPLY', g.math('COSINE', g.math('MULTIPLY', phase, pi)), .065 * pi), .075)
        high = g.math('MULTIPLY', phase, .11)
    else:
        upright = g.math('MULTIPLY', phase, .045)
        swept = g.math('MULTIPLY', g.math('POWER', g.math('MAXIMUM', phase, 0.), 1.7), .34)
        serpentine = g.math('ADD', g.math('MULTIPLY', g.math('SINE',
                        g.math('MULTIPLY', phase, pi * 1.8)), .19), g.math('MULTIPLY', phase, .10))
        low = g.math('ADD', g.math('MULTIPLY', g.math('SINE', g.math('MULTIPLY', phase, pi)), .065),
                     g.math('MULTIPLY', phase, .075))
        high = g.math('MULTIPLY', g.math('MULTIPLY', phase, phase), .055)
    sweep = _lookup(g, family, [0., 0., upright, swept, serpentine, low, high], 'Whole-leader form waveform')
    sweep = g.math('MULTIPLY', sweep, g.random(_global_id(g), seed, .75, 1.25, 11011))
    sweep = g.math('MULTIPLY', sweep, ctx['height'])
    # A perpendicular, slower component prevents all specimens in one family
    # becoming the same planar curve viewed at another azimuth.
    cross = g.math('MULTIPLY', g.math('COSINE' if derivative else 'SINE', g.math('MULTIPLY', phase, pi * .9)),
                   g.math('MULTIPLY', ctx['height'] * (pi * .9 if derivative else 1.),
                          g.random(_global_id(g), seed, -.055, .055, 11012)))
    c, s = g.math('COSINE', ctx['phase']), g.math('SINE', ctx['phase'])
    return g.combine(g.math('SUBTRACT', g.math('MULTIPLY', c, sweep), g.math('MULTIPLY', s, cross)),
                     g.math('ADD', g.math('MULTIPLY', s, sweep), g.math('MULTIPLY', c, cross)), 0.)


def warp_trunk(g, contribution, identity, u, ctx):
    """Root-fixed contribution in the original common source coordinate frame.

    The caller supplies sample-position minus this axis root, excluding the
    measured detached-root residual. Continuations use the same global arc
    phase as the first tube. They are not rotated by a second copy of their
    parent's macro bend.
    """
    begin, phase = axis_phase(g, identity, u, ctx)
    delta = g.vector('SUBTRACT', _displacement(g, phase, ctx), _displacement(g, begin, ctx))
    family, strength = ctx['family'], ctx['strength']
    straighten = _form_value(g, family, (.88, .30, .62, .20, .72), 'Suppress measured lateral curvature by form')
    xy = g.math('SUBTRACT', 1., g.math('MULTIPLY', strength, straighten))
    zbase = _form_value(g, family, (.20, -.14, -.07, -.21, .24), 'Family leader height proportion')
    zbase = g.math('ADD', zbase, g.random(_global_id(g), ctx['seed'], -.13, .13, 11013))
    zscale = g.math('ADD', 1., g.math('MULTIPLY', strength, zbase))
    # Differential vertical extension keeps the root stretch, fork stretch and
    # tip stretch from becoming a single uniform object scale.
    end_shape = g.math('SUBTRACT', g.math('MULTIPLY', phase, phase), phase)
    start_shape = g.math('SUBTRACT', g.math('MULTIPLY', begin, begin), begin)
    vertical = g.math('MULTIPLY', g.math('SUBTRACT', end_shape, start_shape),
                     g.math('MULTIPLY', ctx['height'], g.random(_global_id(g), ctx['seed'], -.14, .14, 11014)))
    delta = g.vector('ADD', delta, g.combine(0., 0., vertical))
    shaped = g.vector('MULTIPLY', contribution, g.combine(xy, xy, zscale))
    legacy = g.vector('ADD', shaped, _scale(g, delta, strength))
    if ctx.get('prototype') is None:
        return legacy
    from pcg_plants import trunk_prototypes
    return _switch(g, ctx['prototype']['enabled'], legacy,
                   trunk_prototypes.warp(g, contribution, identity, u, ctx), 'VECTOR')


def warp_tangent(g, source_tangent, identity, u, ctx):
    """Analytic derivative of warp_trunk in the common measured source frame."""
    _, phase = axis_phase(g, identity, u, ctx)
    family, strength = ctx['family'], ctx['strength']
    straighten = _form_value(g, family, (.88, .30, .62, .20, .72), 'Leader tangent lateral scale')
    xy = g.math('SUBTRACT', 1., g.math('MULTIPLY', strength, straighten))
    zbase = _form_value(g, family, (.20, -.14, -.07, -.21, .24), 'Leader tangent height scale')
    zbase = g.math('ADD', zbase, g.random(_global_id(g), ctx['seed'], -.13, .13, 11013))
    zscale = g.math('ADD', 1., g.math('MULTIPLY', strength, zbase))
    tangent = g.vector('MULTIPLY', source_tangent, g.combine(xy, xy, zscale))
    derivative = _displacement(g, phase, ctx, derivative=True)
    vertical = g.math('MULTIPLY', g.math('SUBTRACT', g.math('MULTIPLY', phase, 2.), 1.),
                       g.math('MULTIPLY', ctx['height'], g.random(_global_id(g), ctx['seed'], -.14, .14, 11014)))
    derivative = g.vector('ADD', derivative, g.combine(0., 0., vertical))
    legacy = g.vector('ADD', tangent, _scale(g, derivative,
                         g.math('DIVIDE', strength, ctx['leader_total'])))
    if ctx.get('prototype') is None:
        return legacy
    from pcg_plants import trunk_prototypes
    return _switch(g, ctx['prototype']['enabled'], legacy,
                   trunk_prototypes.warp(g, source_tangent, identity, u, ctx, derivative=True), 'VECTOR')


def primary_parameters(g, identity, role, parent_role, u, ctx):
    """Seeded primary fork heading, length, and trunk radial profile."""
    strength, family = ctx['strength'], ctx['family']
    primary = g.math('MULTIPLY', g.math('COMPARE', role, 1.),
                      g.math('COMPARE', parent_role, 0.))
    macro = g.math('MULTIPLY', primary, strength)
    # The broadleaf families deliberately change the balance between the
    # dominant continuation and the existing primary lateral boughs.
    bough_family = _form_value(g, family, (-.08, -.03, .05, .28, -.18), 'Family primary-bough length balance')
    bough_jitter = g.random(identity, ctx['seed'], -.30, .34, 11020)
    length = g.math('ADD', 1., g.math('MULTIPLY', macro, g.math('ADD', bough_family, bough_jitter)))
    continuation = g.math('MULTIPLY', g.math('COMPARE', role, 0.),
                           g.math('COMPARE', parent_role, 0.))
    continuation_base = _form_value(g, family, (.08, -.06, -.04, -.20, .14), 'Family leader continuation balance')
    length = g.math('ADD', length, g.math('MULTIPLY', g.math('MULTIPLY', continuation, strength),
                        g.math('ADD', continuation_base, g.random(identity, ctx['seed'], -.12, .12, 11021))))
    # Pine retains its single measured leader. Its existing whorled lateral
    # branches may change length/azimuth, but receive a gentler opening range.
    opening = .20 if ctx['pine'] else .40
    angles = [g.math('MULTIPLY', macro, g.random(identity, ctx['seed'], -bound, bound, 11030 + channel))
              for channel, bound in enumerate((opening, opening, .85 if not ctx['pine'] else .38))]
    bough_thickness = g.math('ADD', 1., g.math('MULTIPLY', macro,
                       g.random(identity, ctx['seed'], -.24, .28, 11040)))
    trunk = g.math('LESS_THAN', role, .5)
    root = g.math('LESS_THAN', parent_role, -.5)
    flare = g.math('MULTIPLY', g.math('MULTIPLY', root,
                    g.math('POWER', g.math('SUBTRACT', 1., _clamp(g, u)), 4.)),
                    g.random(_global_id(g), ctx['seed'], .25, .85, 11041))
    taper = g.math('MULTIPLY', _clamp(g, u), g.random(identity, ctx['seed'], -.30, -.10, 11042))
    body = g.random(identity, ctx['seed'], -.16, .20, 11043)
    trunk_thickness = g.math('ADD', 1., g.math('MULTIPLY', strength,
                              g.math('ADD', g.math('ADD', flare, taper), body)))
    thickness = _switch(g, trunk, bough_thickness, trunk_thickness)
    legacy = dict(primary=primary, length=length, euler=g.combine(*angles), thickness=thickness,
                  phase=axis_phase(g, identity, u, ctx)[1])
    if ctx.get('prototype') is None:
        return legacy
    from pcg_plants import trunk_prototypes
    new = trunk_prototypes.parameters(g, identity, role, parent_role, u, ctx)
    return {name:_switch(g, ctx['prototype']['enabled'], legacy[name], value,
                         'VECTOR' if name == 'euler' else 'FLOAT') for name,value in new.items()}

