"""Explicit, collection-scoped curve switching for wood and foliage together.

Self-contained when embedded. No registration, handlers, sampling settings,
automatic saves or repository imports are required in the delivered file.
"""
import bpy
import json

try:
    _CURVE_IO
except NameError:
    from pcg_plants.experiments.unified_curves import curve_io as _CURVE_IO


def _modifier(obj, role):
    matches = [m for m in obj.modifiers if m.type == 'NODES' and m.node_group
               and ('Foliage Seed' if role == 'foliage' else 'Surface Seed') in _CURVE_IO._input_sockets(m.node_group)]
    if len(matches) != 1:
        raise ValueError('Expected exactly one ' + role + ' modifier on ' + obj.name)
    return matches[0]


def _get(mod, name):
    return _CURVE_IO._get_input(mod, _CURVE_IO._input_sockets(mod.node_group)[name])


def _set(mod, name, value):
    _CURVE_IO._set_input(mod, _CURVE_IO._input_sockets(mod.node_group)[name], value)
    mod.id_data.update_tag(refresh={'OBJECT', 'DATA'})


def _value(value):
    return value if value is None or isinstance(value, (str, bool, int, float, bpy.types.ID)) else tuple(value)


def _remove_owned(obj):
    if obj is None:
        return
    data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    if data is not None and data.users == 0:
        if isinstance(data, bpy.types.Curve): bpy.data.curves.remove(data)
        elif isinstance(data, bpy.types.Mesh): bpy.data.meshes.remove(data)


def _tree(context):
    active = context.view_layer.objects.active
    if active is None:
        raise ValueError('Select a tree Curve, Surface or Foliage')
    candidates = [c for c in active.users_collection if c.get('pcgp_contract') == 'three-layer-plant.v1']
    if not candidates:
        for obj in context.selected_objects:
            candidates += [c for c in obj.users_collection if c.get('pcgp_contract') == 'three-layer-plant.v1']
    if not candidates:
        name = context.scene.get('pcgp_active_collection')
        candidate = bpy.data.collections.get(name) if name else None
        if candidate:
            candidates = [candidate]
    unique = {c.as_pointer(): c for c in candidates}
    if len(unique) != 1:
        raise ValueError('Select one tree collection; use its Surface alongside a new Curve')
    result = next(iter(unique.values()))
    for name in ('pcgp_surface', 'pcgp_foliage'):
        if not isinstance(result.get(name), bpy.types.Object):
            raise ValueError('Tree collection lacks a valid ' + name)
    return result


def _hosts(tree):
    surface, foliage = tree['pcgp_surface'], tree['pcgp_foliage']
    sm, fm = _modifier(surface, 'surface'), _modifier(foliage, 'foliage')
    if _get(sm, 'Curve') != _get(fm, 'Curve'):
        raise ValueError('Tree Surface and Foliage have different Curve sources')
    return sm, fm


def _activate(context, source):
    source.hide_set(False)
    for obj in list(context.selected_objects):
        obj.select_set(False)
    source.select_set(True)
    context.view_layer.objects.active = source


def set_tree_source(tree, source):
    """Validate, update both consumers, and roll back the entire input set."""
    if source is None or source.type != 'CURVE':
        raise ValueError('The new source must be a Curve')
    _CURVE_IO.read_manifest(source)
    sm, fm = _hosts(tree)
    ports = _CURVE_IO._input_sockets(fm.node_group)
    if not {'Curve', 'Bound Anchors', 'Binding Mode'}.issubset(ports):
        raise ValueError('Foliage does not implement the curve binding contract')
    before_s = {name: _value(_get(sm, name)) for name in ('Curve', *_CURVE_IO.NOISE_INPUTS)}
    before_f = {name: _value(_get(fm, name)) for name in ('Curve', 'Bound Anchors', 'Binding Mode')}
    had_program_source = 'pgx_program_source' in sm.id_data
    old_program_source = sm.id_data.get('pgx_program_source')
    old_tree_curve = tree.get('pcgp_curve')
    old_tree_program = tree.get('pcgp_program_curve')
    bound = source.get('pcgp_bound_anchor_data')
    program = any(_CURVE_IO._is_program_generator(m) for m in source.modifiers)
    original = fm.id_data.get('pcgp_original_anchors')
    if source.get('pcgp_binding_mode') == 2:
        anchor, mode = None, 2
    elif program and source.get('pcgp_tree_id') == tree.get('pcgp_tree_id') and original:
        anchor, mode = original, 0
    elif isinstance(bound, bpy.types.Object):
        anchor, mode = bound, 1
    else:
        anchor, mode = None, 2
    try:
        _CURVE_IO.set_surface_source(sm.id_data, source)
        _set(fm, 'Curve', source)
        _set(fm, 'Bound Anchors', anchor)
        _set(fm, 'Binding Mode', mode)
        tree['pcgp_curve'] = source
        if program and source.get('pcgp_tree_id') == tree.get('pcgp_tree_id'):
            tree['pcgp_program_curve'] = source
    except Exception:
        for name, value in before_s.items():
            _set(sm, name, value)
        for name, value in before_f.items():
            _set(fm, name, value)
        tree['pcgp_curve'] = old_tree_curve
        if old_tree_program is not None: tree['pcgp_program_curve'] = old_tree_program
        elif 'pcgp_program_curve' in tree: del tree['pcgp_program_curve']
        if had_program_source:
            sm.id_data['pgx_program_source'] = old_program_source
        elif 'pgx_program_source' in sm.id_data:
            del sm.id_data['pgx_program_source']
        raise
    bpy.context.view_layer.update()
    return source


def _anchor_values(foliage):
    """Read all current anchor factors before removing procedural attributes."""
    modifier = _modifier(foliage, 'foliage')
    original = modifier.node_group
    values = {}
    for name in _CURVE_IO._input_sockets(original):
        value = _get(modifier, name)
        values[name] = _value(value)
    clone = original.copy()
    try:
        out = next(n for n in clone.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output)
        if not out.inputs['Anchors'].is_linked:
            raise ValueError('Foliage has no evaluable Anchors output')
        geometry = out.inputs['Anchors'].links[0].from_socket
        separate = clone.nodes.new('GeometryNodeSeparateComponents')
        clone.links.new(geometry, separate.inputs['Geometry'])
        vertices = clone.nodes.new('GeometryNodePointsToVertices')
        clone.links.new(separate.outputs['Point Cloud'], vertices.inputs['Points'])
        join = clone.nodes.new('GeometryNodeJoinGeometry')
        clone.links.new(separate.outputs['Mesh'], join.inputs['Geometry'])
        clone.links.new(vertices.outputs['Mesh'], join.inputs['Geometry'])
        clone.links.new(join.outputs['Geometry'], out.inputs['Geometry'])
        modifier.node_group = clone
        for name, value in values.items():
            _set(modifier, name, value)
        foliage.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get(); graph.update()
        obj = foliage.evaluated_get(graph)
        mesh = obj.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
        try:
            arc_name = 'pcgp_binding_arc' if mesh is not None and 'pcgp_binding_arc' in mesh.attributes else 'pcgp_current_arc'
            names = ('pcgp_anchor_id', arc_name, 'pcgp_spline')
            if mesh is None or any(name not in mesh.attributes for name in names):
                raise ValueError('Anchors lack the explicit editable-curve binding fields')
            result = {int(mesh.attributes[names[0]].data[i].value):
                      (float(mesh.attributes[names[1]].data[i].value), int(mesh.attributes[names[2]].data[i].value))
                      for i in range(len(mesh.vertices))}
        finally:
            obj.to_mesh_clear()
        return result
    finally:
        modifier.node_group = original
        for name, value in values.items():
            _set(modifier, name, value)
        bpy.data.node_groups.remove(clone)
        foliage.update_tag(refresh={'OBJECT', 'DATA'})
        bpy.context.view_layer.update()


def _freeze_anchor_data(tree, source):
    _, fm = _hosts(tree)
    original = _get(fm, 'Bound Anchors')
    if original is None or int(_get(fm, 'Binding Mode')) == 2:
        return None
    values = _anchor_values(fm.id_data)
    data = original.data.copy()
    try:
        ids = data.attributes['pcgp_anchor_id']
        for i, item in enumerate(ids.data):
            if int(item.value) not in values:
                raise ValueError('A bound crown anchor is absent; rebind before applying the Curve')
            factor, spline = values[int(item.value)]
            data.attributes['pcgp_source_u'].data[i].value = factor
            data.attributes['pcgp_spline'].data[i].value = spline
        obj = bpy.data.objects.new(source.name + '__EditableLeafBindings', data)
        target = next((c for c in tree.children if c.name.endswith('__Data')), tree)
        target.objects.link(obj)
        obj.hide_render = True
        obj.hide_set(True)
        obj['pcgp_role'] = 'editable-arc-anchor-data'
        return obj
    except Exception:
        if data.users == 0:
            bpy.data.meshes.remove(data)
        raise


def apply_active(context=None):
    context = context or bpy.context
    tree = _tree(context); sm, fm = _hosts(tree)
    source = _get(sm, 'Curve')
    if not any(_CURVE_IO._is_program_generator(m) for m in source.modifiers):
        print('PCGP: already editable; no resampling:', source.name)
        return source
    if any(obj.library or obj.override_library for obj in (source, sm.id_data, fm.id_data)):
        raise ValueError('Make the tree local before applying its Curve')
    before_f = {name: _value(_get(fm, name)) for name in ('Bound Anchors', 'Binding Mode')}
    old_data = source.data
    old_tree_program = tree.get('pcgp_program_curve')
    keys = ('pgx_program_backup', 'pgx_editable_curve', 'pgx_density_state', 'pcgp_bound_anchor_data', 'pcgp_binding_mode')
    old_properties = {key: source[key] for key in keys if key in source}
    frozen = _freeze_anchor_data(tree, source)
    committed = False
    try:
        _CURVE_IO.freeze_curve_in_place(source)
        committed = True
        tree['pcgp_program_curve'] = source['pgx_program_backup']
        if frozen:
            source['pcgp_bound_anchor_data'] = frozen
            source['pcgp_binding_mode'] = 1
            _set(fm, 'Bound Anchors', frozen)
            _set(fm, 'Binding Mode', 1)
    except Exception:
        if committed:
            backup = source.get('pgx_program_backup')
            new_data = source.data
            source.data = old_data
            _CURVE_IO._restore_modifier_stack(source, backup)
            for key in keys:
                if key in old_properties: source[key] = old_properties[key]
                elif key in source: del source[key]
            for name, value in before_f.items(): _set(fm, name, value)
            if old_tree_program is not None: tree['pcgp_program_curve'] = old_tree_program
            elif 'pcgp_program_curve' in tree: del tree['pcgp_program_curve']
            _remove_owned(backup)
            if new_data.users == 0: bpy.data.curves.remove(new_data)
        _remove_owned(frozen)
        raise
    _activate(context, source)
    context.view_layer.update()
    print('PCGP applied current Curve; Surface/Foliage references and Radius kept:', source.name)
    return source


def restore_active(context=None):
    context = context or bpy.context
    tree = _tree(context); sm, _ = _hosts(tree)
    source = _get(sm, 'Curve')
    backup = source.get('pgx_program_backup')
    if not isinstance(backup, bpy.types.Object):
        backup = tree.get('pcgp_program_curve')
    if not isinstance(backup, bpy.types.Object):
        backup = sm.id_data.get('pgx_program_source')
        if isinstance(backup, bpy.types.Object) and isinstance(backup.get('pgx_program_backup'), bpy.types.Object):
            backup = backup['pgx_program_backup']
    if not isinstance(backup, bpy.types.Object) or backup == source:
        raise ValueError('The tree has no separate procedural source to restore')
    set_tree_source(tree, backup)
    _activate(context, backup)
    print('PCGP restored both layers; author edits retained:', backup.name)
    return backup


def use_active(context=None):
    context = context or bpy.context
    source = context.view_layer.objects.active
    if source is None or source.type != 'CURVE':
        raise ValueError('Select the new Curve as active and the target tree Surface alongside it')
    tree = _tree(context)
    set_tree_source(tree, source)
    print('PCGP using Curve for both Surface and Foliage:', source.name)
    return source


def export_active(context=None):
    context = context or bpy.context
    tree = _tree(context); sm, _ = _hosts(tree)
    source = _get(sm, 'Curve')
    frozen, result = None, None
    try:
        frozen = _freeze_anchor_data(tree, source)
        result = _CURVE_IO.export_editable(source, collection=tree)
        result['pcgp_role'], result['pcgp_tree_id'] = 'curve', tree['pcgp_tree_id']
        if frozen:
            result['pcgp_bound_anchor_data'] = frozen
            result['pcgp_binding_mode'] = 1
        set_tree_source(tree, result)
    except Exception:
        frame = result.parent if result is not None else None
        _remove_owned(result)
        if frame is not None and frame.get('pgx_snapshot_frame') and not frame.children:
            _remove_owned(frame)
        _remove_owned(frozen)
        raise
    _activate(context, result)
    return result


def rebind_active(context=None):
    """Explicitly switch edited topology to the generic, all-spline distributor."""
    context = context or bpy.context
    tree = _tree(context); _, fm = _hosts(tree)
    _get(fm, 'Curve')['pcgp_binding_mode'] = 2
    _set(fm, 'Binding Mode', 2)
    _set(fm, 'Bound Anchors', None)
    print('PCGP: topology rebind uses generic curve distribution; reference layout retained in original anchor data')
    context.view_layer.update()
    return _get(fm, 'Curve')
