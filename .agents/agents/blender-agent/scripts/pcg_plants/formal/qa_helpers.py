"""Independent formal-plant readers; no production builder imports or saves."""
from __future__ import annotations

import builtins
from contextlib import contextmanager, redirect_stdout
import io
import json
from pathlib import Path
import sys
import traceback

import bpy
import numpy as np

HERE = Path(__file__).resolve()
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
sys.path.insert(0, str(HERE.parents[2]))
from pcg_plants.experiments.unified_curves.qa_helpers import (
    Probe as _Probe, arc, attr, axes, maximum_delta, parameters, pose,
    raw_curve, record_mesh as _record_mesh, set_parameters, sha, sockets,
    transform, update,
)


def record_mesh(mesh, matrix):
    value = _record_mesh(mesh, matrix)
    indices = np.empty(len(mesh.polygons), dtype=np.int32)
    mesh.polygons.foreach_get('material_index', indices)
    value['material_indices'] = indices
    value['material_slots'] = len(mesh.materials)
    value['uv'] = {}
    for layer in mesh.uv_layers:
        uv = np.empty(len(layer.data) * 2, dtype=np.float64)
        layer.data.foreach_get('uv', uv)
        value['uv'][layer.name] = uv.reshape((-1, 2))
    return value


class Probe(_Probe):
    """The accepted native reader, adding polygon/material/UV observations."""
    def take(self, label, output='Geometry', changes=None):
        from pcg_plants.experiments.unified_curves.qa_helpers import route
        clone = self.original.copy()
        defaults = parameters(self.modifier)
        try:
            route(clone, output)
            self.modifier.node_group = clone
            set_parameters(self.modifier, defaults)
            if changes:
                set_parameters(self.modifier, changes)
            update(self.obj)
            graph = bpy.context.evaluated_depsgraph_get()
            evaluated = self.obj.evaluated_get(graph)
            mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
            try:
                result = record_mesh(mesh, self.obj.matrix_world) if mesh is not None else empty_record()
            finally:
                evaluated.to_mesh_clear()
            self.records.append({'label': label, 'output': output, 'vertices': len(result['co']),
                                 'polygons': result['polygons'], 'digest': result.get('digest')})
            return result
        finally:
            self.modifier.node_group = self.original
            set_parameters(self.modifier, defaults)
            bpy.data.node_groups.remove(clone)


def empty_record():
    return {'co': np.empty((0, 3)), 'edges': np.empty((0, 2)), 'attrs': {}, 'domains': {},
            'polygons': 0, 'finite': True, 'material_indices': np.empty(0), 'material_slots': 0, 'uv': {}}


def actual_mesh(obj):
    update(obj)
    graph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    try:
        return record_mesh(mesh, obj.matrix_world) if mesh is not None else empty_record()
    finally:
        evaluated.to_mesh_clear()


def compare(before, after, *, radius=False, attributes=True):
    """Compare observed topology and values, without accepting cached radii alone."""
    position = maximum_delta(before, after)
    names = [name for name in before['attrs'] if name in after['attrs']]
    attribute_delta = max((maximum_delta(before, after, (name,)) for name in names), default=0.) if attributes else 0.
    native = maximum_delta(before, after, ('qa_native_radius',)) if radius else 0.
    uv_delta = max((float(np.max(np.abs(before['uv'][name] - after['uv'][name])))
                    if before['uv'][name].shape == after['uv'][name].shape and before['uv'][name].size
                    else (0. if before['uv'][name].shape == after['uv'][name].shape else float('inf'))
                    for name in before['uv'] if name in after['uv']), default=0.)
    topology = before['polygons'] == after['polygons'] and np.array_equal(before['edges'], after['edges'])
    materials = (before['material_slots'] == after['material_slots'] and
                 np.array_equal(before['material_indices'], after['material_indices']))
    scale = max(float(np.ptp(before['co'], axis=0).max()), 1.) if len(before['co']) else 1.
    tolerance = 1e-5 * scale
    passed = (topology and materials and set(before['uv']) == set(after['uv']) and position <= tolerance and native <= 2e-6
              and attribute_delta <= max(tolerance, 2e-6) and uv_delta <= 2e-6
              and before['finite'] and after['finite'])
    return {'passed': passed, 'maximum_world_position_error': position,
            'maximum_native_multiplier_error': native, 'maximum_common_attribute_error': attribute_delta,
            'maximum_uv_error': uv_delta, 'topology_equal': topology, 'material_assignments_equal': materials,
            'before_vertices': len(before['co']), 'after_vertices': len(after['co']),
            'before_faces': before['polygons'], 'after_faces': after['polygons'], 'position_tolerance': tolerance}


def activate(obj):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for current in list(bpy.context.selected_objects):
        current.select_set(False)
    if obj is not None:
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    update(obj)


def execute_text(name, namespace=None):
    """Execute the exact in-file tool with repository runtime imports blocked."""
    original = builtins.__import__
    stream = io.StringIO()
    scope = namespace if namespace is not None else {'__name__': '__main__'}
    error = None

    def restricted(name, *args, **kwargs):
        if name == 'pcg' or name.startswith('pcg.') or name == 'pcg_plants' or name.startswith('pcg_plants.'):
            raise ImportError('QA blocks repository runtime imports: ' + name)
        return original(name, *args, **kwargs)

    try:
        builtins.__import__ = restricted
        with redirect_stdout(stream):
            exec(compile(bpy.data.texts[name].as_string(), name, 'exec'), scope)
    except Exception:
        error = traceback.format_exc()
    finally:
        builtins.__import__ = original
    return {'error': error, 'stdout': stream.getvalue(), 'namespace': scope}


def curve_input(obj):
    matches = [(modifier, parameters(modifier)['Curve']) for modifier in obj.modifiers
               if modifier.type == 'NODES' and modifier.node_group
               and 'Curve' in sockets(modifier.node_group)
               and sockets(modifier.node_group)['Curve'].socket_type == 'NodeSocketObject']
    if len(matches) != 1:
        raise ValueError('Expected one Curve source input on ' + obj.name)
    return matches[0]


def object_state(obj):
    return {'pointer': obj.as_pointer(), 'data': obj.data.as_pointer() if obj.data else None,
            'curve': raw_curve(obj) if obj.type == 'CURVE' else None,
            'matrix': [list(row) for row in obj.matrix_world],
            'modifiers': [(m.name, m.type, m.show_viewport, m.show_render,
                           m.node_group.name if m.type == 'NODES' and m.node_group else None)
                          for m in obj.modifiers]}


def plain(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, bpy.types.ID):
        return {'datablock': value.name, 'type': value.bl_rna.identifier}
    raise TypeError(type(value).__name__)
