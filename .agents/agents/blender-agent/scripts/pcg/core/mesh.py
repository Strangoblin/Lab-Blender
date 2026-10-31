"""Exact saved-baseline fingerprints and one-holder, shallow output probes.

No legacy validator or generator imports. Fingerprints prove equivalence only;
geometry validity gates belong to separately documented QA modules.
"""
from array import array
import hashlib
import json
import math

from .io import record_hash
from .rna import assign_parameters


def attribute_values(attribute):
    from .rna import simple
    field = {'FLOAT_VECTOR': 'vector', 'FLOAT_COLOR': 'color',
             'BYTE_COLOR': 'color', 'QUATERNION': 'value',
             'FLOAT4X4': 'value'}.get(attribute.data_type, 'value')
    return [simple(getattr(datum, field)) for datum in attribute.data]


def named_attributes(mesh, *, prefixes=None):
    """Full non-internal values; an optional namespace selection is explicit."""
    return {attribute.name: {'domain': attribute.domain, 'data_type': attribute.data_type,
                             'values': attribute_values(attribute)}
            for attribute in mesh.attributes
            if not attribute.name.startswith('.') and
            (prefixes is None or attribute.name.startswith(tuple(prefixes)))}


def mesh_record(mesh, audited=False, single=False, batch=1):
    """Accepted geometry/nonmaterial/old-namespace hashes, byte-for-byte encoding.

    New pcg_core fields receive their own hash. Catalogue fields remain outside
    legacy semantics. Host/state records retain every non-dot named attribute.
    The historical topology gates are deliberately not imported or relabeled.
    """
    if audited:
        raise ValueError('mesh_record is an equivalence reader, not a topology gate')
    geometry, nonmaterial = hashlib.sha256(), hashlib.sha256()
    counts = (len(mesh.vertices), len(mesh.edges), len(mesh.polygons))
    for digest in (geometry, nonmaterial):
        digest.update(json.dumps(counts).encode('ascii'))
    for collection, field, count, kind in (
            (mesh.vertices, 'co', counts[0] * 3, 'f'),
            (mesh.edges, 'vertices', counts[1] * 2, 'i'),
            (mesh.polygons, 'loop_start', counts[2], 'i'),
            (mesh.polygons, 'loop_total', counts[2], 'i'),
            (mesh.loops, 'vertex_index', len(mesh.loops), 'i'),
            (mesh.polygons, 'use_smooth', counts[2], 'b')):
        values = array(kind, [0]) * count
        if count:
            collection.foreach_get(field, values)
        geometry.update(values.tobytes())
        nonmaterial.update(values.tobytes())
    indices = array('i', [0]) * counts[2]
    if counts[2]:
        mesh.polygons.foreach_get('material_index', indices)
    materials = [material.name if material else None for material in mesh.materials]
    geometry.update(indices.tobytes())
    geometry.update(json.dumps(materials, ensure_ascii=False).encode('utf-8'))
    legacy, catalogue, core = {}, {}, {}
    for attribute in mesh.attributes:
        if attribute.name.startswith('.') or not attribute.name.startswith('pcg'):
            continue
        values = attribute_values(attribute)
        if attribute.name.startswith('pcg_catalog_'):
            catalogue[attribute.name] = values[0] if len(values) == 1 else values
        else:
            target = core if attribute.name.startswith('pcg_core_') else legacy
            target[attribute.name] = {'domain': attribute.domain,
                                      'data_type': attribute.data_type, 'values': values}
    result = {'vertices': counts[0], 'edges': counts[1], 'faces': counts[2],
              'geometry_sha256': geometry.hexdigest(),
              'nonmaterial_sha256': nonmaterial.hexdigest(),
              'semantic_sha256': record_hash(legacy),
              'core_semantic_sha256': record_hash(core), 'catalogue': catalogue,
              'finite': all(math.isfinite(float(c)) for vertex in mesh.vertices for c in vertex.co),
              'materials_valid': all(0 <= polygon.material_index < len(mesh.materials)
                                     and mesh.materials[polygon.material_index] is not None
                                     for polygon in mesh.polygons),
              'material_slots': materials}
    if counts[0]:
        result['bounds'] = [[min(float(vertex.co[k]) for vertex in mesh.vertices) for k in range(3)],
                            [max(float(vertex.co[k]) for vertex in mesh.vertices) for k in range(3)]]
    if counts[0] == 1 and not counts[2]:
        result['state'] = {name: record['values'][0]
                           for name, record in legacy.items() if record['values']}
    return result


class Probe:
    """One temporary scene/object; shallow tree copies reroute named outputs.

    Source trees/subgroups, sample objects and their modifier values are never
    edited. The caller owns one Blender thread and never saves this scratch.
    A context manager guarantees cleanup and restoration of the previous scene.
    """
    def __init__(self, tree):
        import bpy
        self.bpy, self.tree = bpy, tree
        self.previous_scene = bpy.context.window.scene
        self.previous_scene_pointer = self.previous_scene.as_pointer()
        self.scene = self.mesh = self.obj = self.mod = None
        self.copies, self.closed = {}, False
        try:
            self.scene = bpy.data.scenes.new('__PCG_CORE_PROBE_SCENE')
            bpy.context.window.scene = self.scene
            self.mesh = bpy.data.meshes.new('__PCG_CORE_PROBE_EMPTY')
            self.obj = bpy.data.objects.new('__PCG_CORE_PROBE_HOLDER', self.mesh)
            self.scene.collection.objects.link(self.obj)
            self.mod = self.obj.modifiers.new('__PCG_CORE_PROBE', 'NODES')
            self.mod.node_group = tree
        except BaseException:
            self.close()
            raise

    def __enter__(self):
        if self.closed:
            raise RuntimeError('Probe is closed')
        return self

    def __exit__(self, kind, value, traceback):
        self.close()

    def _active(self):
        if self.closed:
            raise RuntimeError('Probe is closed')
        self.bpy.context.window.scene = self.scene

    def route(self, output):
        self._active()
        if output == 'Geometry':
            self.mod.node_group = self.tree
            return
        if output not in self.copies:
            outputs = [node for node in self.tree.nodes
                       if node.type == 'GROUP_OUTPUT' and node.is_active_output]
            if len(outputs) != 1:
                raise ValueError('Expected one active group output')
            if output not in outputs[0].inputs or 'Geometry' not in outputs[0].inputs:
                raise ValueError('No routable geometry output named ' + output)
            if len(outputs[0].inputs[output].links) != 1:
                raise ValueError('Output is not connected exactly once: ' + output)
            copied = self.tree.copy()
            copied.name = '__PCG_CORE_PROBE_' + output
            try:
                node = next(node for node in copied.nodes
                            if node.type == 'GROUP_OUTPUT' and node.is_active_output)
                source = node.inputs[output].links[0].from_socket
                for link in list(node.inputs['Geometry'].links):
                    copied.links.remove(link)
                copied.links.new(source, node.inputs['Geometry'])
            except BaseException:
                self.bpy.data.node_groups.remove(copied)
                raise
            self.copies[output] = copied
        self.mod.node_group = self.copies[output]

    def assign(self, values):
        self._active()
        actual = assign_parameters(self.mod, values)
        self.obj.update_tag(refresh={'OBJECT', 'DATA'})
        return actual

    def evaluate(self, invalidate=False):
        self._active()
        if invalidate:
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
        self.bpy.context.view_layer.update()
        graph = self.bpy.context.evaluated_depsgraph_get()
        graph.update()
        return graph, self.obj.evaluated_get(graph)

    def capture(self, values, output='Geometry', batch=1, audited=False):
        self.route(output)
        actual = self.assign(values)
        graph, evaluated = self.evaluate()
        mesh = self.bpy.data.meshes.new_from_object(
            evaluated, preserve_all_data_layers=True, depsgraph=graph)
        try:
            result = mesh_record(mesh, audited=audited, single=output == 'Body Shell', batch=batch)
            if output in ('Hosts', 'Resolved State'):
                result['attributes'] = named_attributes(mesh)
                result['positions'] = [list(vertex.co) for vertex in mesh.vertices]
            return actual, result
        finally:
            self.bpy.data.meshes.remove(mesh)

    def close(self):
        if self.closed:
            return
        bpy = self.bpy
        if self.obj is not None:
            bpy.data.objects.remove(self.obj, do_unlink=True)
        if self.mesh is not None and not self.mesh.users:
            bpy.data.meshes.remove(self.mesh)
        for tree in self.copies.values():
            if not tree.users:
                bpy.data.node_groups.remove(tree)
        if self.scene is not None:
            if bpy.context.window.scene == self.scene:
                alternatives = [scene for scene in bpy.data.scenes if scene != self.scene]
                previous = next((scene for scene in alternatives
                                 if scene.as_pointer() == self.previous_scene_pointer), None)
                if previous is not None:
                    bpy.context.window.scene = previous
                elif alternatives:
                    bpy.context.window.scene = alternatives[0]
            bpy.data.scenes.remove(self.scene)
        self.closed = True
