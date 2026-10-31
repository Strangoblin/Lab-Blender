"""Direct Run Script entry points; no panel or operator registration."""
import bpy

try:
    _PCGU_IO
except NameError:
    from . import curve_io as _PCGU_IO


def _active_source(context):
    active = context.view_layer.objects.active
    if active is None:
        raise ValueError('Select a program Curve or its Surface before running this script')
    if active.type == 'CURVE':
        return active
    if active.type != 'MESH':
        raise ValueError('The active object must be a program Curve or its Surface')
    modifier, sockets = _PCGU_IO._surface_modifier(active)
    source = _PCGU_IO._get_input(modifier, sockets['Curve'])
    if source is None or source.type != 'CURVE':
        raise ValueError('The active Surface has no valid Curve source')
    return source


def _select_curve(context, source):
    # Selection is a convenience after a successful conversion, not a second
    # fallible geometry operation. Hidden collections may prevent activation.
    try:
        source.hide_set(False)
        for obj in list(context.selected_objects):
            obj.select_set(False)
        source.select_set(True)
        context.view_layer.objects.active = source
    except RuntimeError as error:
        print('PCG: conversion completed; select the source manually:', error)


def run_apply(context=None):
    """Apply exactly the current modifier result; sampling belongs to the GN."""
    context = context or bpy.context
    source = _active_source(context)
    generators = [m for m in source.modifiers if _PCGU_IO._is_program_generator(m)]
    if generators:
        result = _PCGU_IO.freeze_curve_in_place(source)
    elif source.get('pgx_editable_curve') or source.get('pgx_program_backup'):
        print('PCG: the active source is already an editable Curve; unchanged:', source.name)
        return source
    else:
        raise ValueError('No PCG generator or converted Curve to resample on the active source')
    _select_curve(context, result)
    context.view_layer.update()
    print('PCG converted:', result.name, '| native splines:', len(result.data.splines),
          '| points:', sum(len(s.points) for s in result.data.splines),
          '| current modifier sampling and Radius kept | Tab: edit | Alt+S: Radius')
    return result


def run_restore(context=None):
    """Reconnect current-scene surfaces to the frozen source's live backup."""
    context = context or bpy.context
    source = _active_source(context)
    backup = source.get('pgx_program_backup')
    if backup is None or not isinstance(backup, bpy.types.Object):
        raise ValueError('The selected Curve has no frozen program backup to restore')
    if backup.type != 'CURVE' or backup.name not in context.scene.objects:
        raise ValueError('The program backup must belong to the current scene')
    targets = []
    for host in context.scene.objects:
        if host.type != 'MESH':
            continue
        try:
            modifier, sockets = _PCGU_IO._surface_modifier(host)
        except ValueError:
            continue
        if _PCGU_IO._get_input(modifier, sockets['Curve']) == source:
            targets.append(host)
    if not targets:
        raise ValueError('No Surface in the current scene uses this frozen Curve')
    # Validate all data needed by the common setter before changing references.
    _PCGU_IO.read_manifest(backup)
    for host in targets:
        modifier, sockets = _PCGU_IO._surface_modifier(host)
        missing = set(_PCGU_IO.NOISE_INPUTS) - set(sockets)
        if missing:
            raise ValueError('Surface lacks its noise-frame inputs: ' + host.name)
    changed = []
    try:
        for host in targets:
            _PCGU_IO.set_surface_source(host, backup)
            changed.append(host)
    except Exception:
        for host in changed:
            _PCGU_IO.set_surface_source(host, source)
        raise
    _select_curve(context, backup)
    context.view_layer.update()
    print('PCG restored:', backup.name, '| surfaces:', len(targets),
          '| edited Curve retained:', source.name)
    return backup
