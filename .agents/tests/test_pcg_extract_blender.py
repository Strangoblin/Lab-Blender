"""No-save Blender controls for explicit native stage extraction.

Run with Blender --background --factory-startup --python this_file -- [--report ...].
Expected geometry is captured directly from the independent source tree, never
from a historical PCG generator.  The control includes mixed Join frontier order
and rejection of incomplete or contradictory declarations.
"""

from pathlib import Path
import argparse
import json
import sys
import unittest

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".agents/agents/blender-agent/scripts"))
from pcg.gn.extract import InputCut, OutputCut, SocketRef, extract_stage, resolve_socket


def ref(node, direction, socket=0):
    return SocketRef(node.name, direction, socket)


def source():
    tree = bpy.data.node_groups.new("Extract Control Source", "GeometryNodeTree")
    sock = tree.interface.new_socket(name="Width", in_out="INPUT", socket_type="NodeSocketFloat")
    sock.default_value = 2.5
    sock.force_non_field = True
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi = tree.nodes.new("NodeGroupInput")
    go = tree.nodes.new("NodeGroupOutput")
    nodes = {}
    for name in ("Cube A", "Cube B", "Cube C"):
        node = tree.nodes.new("GeometryNodeMeshCube")
        node.name = name
        node.inputs["Size"].default_value = (1., 2., 3.)
        node.inputs["Vertices X"].default_value = 3
        nodes[name] = node
    math = tree.nodes.new("ShaderNodeMath")
    math.name = "Width Scale"
    math.operation = "MULTIPLY"
    math.use_clamp = False
    math.inputs[1].default_value = 1.25
    math["independent_custom_property"] = "preserve me"
    tree.links.new(gi.outputs["Width"], math.inputs[0])
    combine = tree.nodes.new("ShaderNodeCombineXYZ")
    combine.name = "Dimensions"
    tree.links.new(math.outputs[0], combine.inputs[0])
    combine.inputs[1].default_value = 3.
    combine.inputs[2].default_value = 4.
    tree.links.new(combine.outputs[0], nodes["Cube B"].inputs["Size"])
    join = tree.nodes.new("GeometryNodeJoinGeometry")
    join.name = "Ordered Join"
    for name in ("Cube A", "Cube B", "Cube C"):
        tree.links.new(nodes[name].outputs[0], join.inputs[0])
    material = bpy.data.materials.new("Explicit Extract Material")
    material.diffuse_color = (.1, .4, .7, 1.)
    paint = tree.nodes.new("GeometryNodeSetMaterial")
    paint.name = "Explicit Paint"
    paint.inputs["Material"].default_value = material
    tree.links.new(join.outputs[0], paint.inputs["Geometry"])
    realize = tree.nodes.new("GeometryNodeRealizeInstances")
    realize.name = "Realize Boundary"
    realize.inputs["Selection"].default_value = True
    realize.inputs["Realize All"].default_value = False
    realize.inputs["Depth"].default_value = 2
    tree.links.new(paint.outputs[0], realize.inputs[0])
    tree.links.new(realize.outputs[0], go.inputs[0])
    return tree


def declarations(tree):
    selected = {"Width Scale", "Dimensions", "Cube B", "Ordered Join", "Explicit Paint", "Realize Boundary"}
    n = tree.nodes
    inputs = [InputCut("Width", "NodeSocketFloat", ref(n["Group Input"], "OUTPUT", "Width"),
                       (ref(n["Width Scale"], "INPUT", 0),), default=2.5, non_field=True),
              InputCut("Assets A", "NodeSocketGeometry", ref(n["Cube A"], "OUTPUT"),
                       (ref(n["Ordered Join"], "INPUT"),)),
              InputCut("Assets C", "NodeSocketGeometry", ref(n["Cube C"], "OUTPUT"),
                       (ref(n["Ordered Join"], "INPUT"),)),
              InputCut("Paint", "NodeSocketMaterial", None,
                       (ref(n["Explicit Paint"], "INPUT", "Material"),))]
    outputs = [OutputCut("Geometry", "NodeSocketGeometry", ref(n["Realize Boundary"], "OUTPUT"))]
    return selected, inputs, outputs


def wrapper(original, extracted):
    tree = bpy.data.node_groups.new("Independent Extract Caller", "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    node = tree.nodes.new("GeometryNodeGroup")
    node.node_tree = extracted
    for name in ("Cube A", "Cube C"):
        primitive = tree.nodes.new("GeometryNodeMeshCube")
        old = original.nodes[name]
        for target, source_socket in zip(primitive.inputs, old.inputs):
            if hasattr(target, "default_value"):
                target.default_value = source_socket.default_value
        tree.links.new(primitive.outputs[0], node.inputs["Assets " + name[-1]])
    go = tree.nodes.new("NodeGroupOutput")
    tree.links.new(node.outputs[0], go.inputs[0])
    return tree


def evaluated(tree):
    mesh = bpy.data.meshes.new("Extract Probe Holder")
    obj = bpy.data.objects.new("Extract Probe", mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new("Extract Probe", "NODES")
    mod.node_group = tree
    obj.update_tag()
    bpy.context.view_layer.update()
    result = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    output = result.to_mesh()
    try:
        return {"positions": [tuple(vertex.co) for vertex in output.vertices],
                "edges": [tuple(edge.vertices) for edge in output.edges],
                "faces": [tuple(face.vertices) for face in output.polygons],
                "materials": [material.name if material else None for material in output.materials],
                "face_materials": [face.material_index for face in output.polygons]}
    finally:
        result.to_mesh_clear()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


class ExtractionControls(unittest.TestCase):
    def setUp(self):
        self.source = source()
        self.selected, self.inputs, self.outputs = declarations(self.source)
        self.old_names = set(bpy.data.node_groups.keys())

    def tearDown(self):
        for group in list(bpy.data.node_groups):
            if group.name.startswith(("Extract Control Source", "Extracted Control", "Independent Extract Caller", "Extract Field")):
                bpy.data.node_groups.remove(group)
        for material in list(bpy.data.materials):
            if material.name.startswith("Explicit Extract Material"):
                bpy.data.materials.remove(material)

    def extract(self, **changes):
        args = {"source_tree": self.source, "name": "Extracted Control", "selected_nodes": self.selected,
                "inputs": self.inputs, "outputs": self.outputs}
        args.update(changes)
        return extract_stage(**args)

    def test_native_geometry_exact_equivalence_and_original_untouched(self):
        before = evaluated(self.source)
        signature = [(node.name, node.bl_idname) for node in self.source.nodes]
        links = [(link.from_node.name, link.to_node.name, link.multi_input_sort_id) for link in self.source.links]
        result = self.extract()
        self.assertEqual(evaluated(wrapper(self.source, result.tree)), before)
        self.assertEqual([(node.name, node.bl_idname) for node in self.source.nodes], signature)
        self.assertEqual([(link.from_node.name, link.to_node.name, link.multi_input_sort_id) for link in self.source.links], links)
        self.assertEqual(set(result.nodes), self.selected)
        self.assertEqual(len(result.tree.nodes), len(self.selected) + 2)

    def test_dynamic_rna_custom_properties_defaults_and_material_pointer(self):
        result = self.extract()
        math = result.nodes["Width Scale"]
        self.assertEqual(math.operation, "MULTIPLY")
        self.assertFalse(math.use_clamp)
        self.assertEqual(math.inputs[1].default_value, 1.25)
        self.assertEqual(math["independent_custom_property"], "preserve me")
        realize = result.nodes["Realize Boundary"]
        self.assertTrue(realize.inputs["Selection"].default_value)
        self.assertFalse(realize.inputs["Realize All"].default_value)
        self.assertEqual(realize.inputs["Depth"].default_value, 2)
        interfaces = {item.name: item for item in result.tree.interface.items_tree}
        self.assertTrue(interfaces["Width"].force_non_field)
        self.assertEqual(interfaces["Width"].default_value, 2.5)
        self.assertEqual(interfaces["Paint"].default_value, self.source.nodes["Explicit Paint"].inputs["Material"].default_value)
        caller = wrapper(self.source, result.tree)
        instance = next(node for node in caller.nodes if node.type == "GROUP")
        self.assertEqual(instance.inputs["Paint"].default_value, interfaces["Paint"].default_value)

    def test_interleaved_multi_input_order_preserved(self):
        result = self.extract()
        before = sorted(self.source.nodes["Ordered Join"].inputs[0].links, key=lambda link: link.multi_input_sort_id)
        after = sorted(result.nodes["Ordered Join"].inputs[0].links, key=lambda link: link.multi_input_sort_id)
        actual = [link.from_socket.name if link.from_node.type == "GROUP_INPUT" else link.from_node.name for link in after]
        expected = [{"Cube A": "Assets A", "Cube C": "Assets C"}.get(link.from_node.name, link.from_node.name) for link in before]
        self.assertEqual(actual, expected)
        self.assertEqual(len(result.boundaries["multi_input_orders"]), 1)

    def test_missing_frontier_rejected_before_copy(self):
        with self.assertRaisesRegex(ValueError, "Undeclared incoming"):
            self.extract(inputs=self.inputs[:-2])
        self.assertEqual(set(bpy.data.node_groups.keys()), self.old_names)
        with self.assertRaisesRegex(ValueError, "Undeclared outgoing"):
            self.extract(outputs=[OutputCut("Wrong", "NodeSocketGeometry", ref(self.source.nodes["Cube B"], "OUTPUT"))])
        self.assertEqual(set(bpy.data.node_groups.keys()), self.old_names)

    def test_duplicate_interface_edge_invalid_target_and_name_rejected(self):
        with self.assertRaisesRegex(ValueError, "declared twice"):
            self.extract(inputs=self.inputs + [InputCut("Dup", "NodeSocketFloat", self.inputs[0].source, self.inputs[0].targets)])
        with self.assertRaisesRegex(ValueError, "unique"):
            self.extract(inputs=self.inputs + [self.inputs[0]])
        with self.assertRaisesRegex(ValueError, "cannot overwrite"):
            self.extract(inputs=self.inputs + [InputCut("Override", "NodeSocketFloat", None, self.inputs[0].targets)])
        self.assertEqual(set(bpy.data.node_groups.keys()), self.old_names)

    def test_post_copy_failure_removes_only_new_tree(self):
        invalid = [self.inputs[0], self.inputs[1], self.inputs[2],
                   InputCut("Paint", "NodeSocketUnknown", None, self.inputs[3].targets)]
        with self.assertRaises((TypeError, ValueError, RuntimeError)):
            self.extract(inputs=invalid)
        self.assertEqual(set(bpy.data.node_groups.keys()), self.old_names)
        self.assertGreater(len(evaluated(self.source)["faces"]), 0)

    def test_existing_name_refused_and_ambiguous_name_rejected(self):
        with self.assertRaisesRegex(ValueError, "replace"):
            self.extract(name=self.source.name)
        math = self.source.nodes["Width Scale"]
        math.inputs[0].name = "Shared label"
        math.inputs[1].name = "Shared label"
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            resolve_socket(self.source, ref(math, "INPUT", "Shared label"))
        self.assertEqual(resolve_socket(self.source, ref(math, "INPUT", 1)), math.inputs[1])

    def test_dict_api_field_capability_and_inherited_nonfield_default(self):
        raw = {"name": "Width", "socket_type": "NodeSocketFloat",
               "source": {"node": "Group Input", "direction": "OUTPUT", "socket": "Width"},
               "targets": [{"node": "Width Scale", "direction": "INPUT", "socket": 0}],
               "non_field": False}
        result = self.extract(inputs=[raw, *self.inputs[1:]])
        width = next(item for item in result.tree.interface.items_tree if item.name == "Width")
        self.assertFalse(width.force_non_field)
        self.assertEqual(width.default_value, 2.5)

    def test_bool_switch_and_compare_enum_state_survive_dynamic_socket_copy(self):
        compare = self.source.nodes.new("FunctionNodeCompare")
        compare.name = "Typed Comparison"
        compare.data_type = "INT"
        compare.operation = "GREATER_THAN"
        active = [socket for socket in compare.inputs if socket.name in ("A", "B") and socket.enabled]
        active[0].default_value = 3
        active[1].default_value = 1
        switch = self.source.nodes.new("GeometryNodeSwitch")
        switch.name = "Boolean Switch"
        switch.input_type = "BOOLEAN"
        switch.inputs["True"].default_value = True
        switch.inputs["False"].default_value = False
        self.source.links.new(compare.outputs[0], switch.inputs["Switch"])
        result = self.extract(selected_nodes=self.selected | {compare.name, switch.name},
                              outputs=self.outputs + [OutputCut("Flag", "NodeSocketBool", ref(switch, "OUTPUT"))])
        copied = result.nodes[compare.name]
        self.assertEqual(copied.data_type, "INT")
        self.assertEqual(copied.operation, "GREATER_THAN")
        self.assertEqual([socket.identifier for socket in copied.inputs], [socket.identifier for socket in compare.inputs])
        self.assertEqual([socket.default_value for socket in copied.inputs if socket.enabled], [socket.default_value for socket in compare.inputs if socket.enabled])
        self.assertEqual(result.nodes[switch.name].input_type, "BOOLEAN")
        self.assertTrue(result.nodes[switch.name].inputs["True"].default_value)

    def test_unlinked_material_defaults_cannot_be_silently_collapsed(self):
        second = self.source.nodes.new("GeometryNodeSetMaterial")
        second.name = "Second Material"
        second.inputs["Material"].default_value = None
        cut = InputCut("Paint", "NodeSocketMaterial", None,
                       self.inputs[-1].targets + (ref(second, "INPUT", "Material"),))
        with self.assertRaisesRegex(ValueError, "different defaults"):
            self.extract(selected_nodes=self.selected | {second.name}, inputs=self.inputs[:-1] + [cut])
        self.assertEqual(set(bpy.data.node_groups.keys()), self.old_names)

    def test_field_boundary_keeps_consumer_geometry_context(self):
        source_tree = bpy.data.node_groups.new("Extract Field Source", "GeometryNodeTree")
        source_tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        field_socket = source_tree.interface.new_socket(name="Offset", in_out="INPUT", socket_type="NodeSocketFloat")
        field_socket.default_value = .125
        field_socket.force_non_field = False
        source_tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        gi = source_tree.nodes.new("NodeGroupInput")
        go = source_tree.nodes.new("NodeGroupOutput")
        combine = source_tree.nodes.new("ShaderNodeCombineXYZ")
        position = source_tree.nodes.new("GeometryNodeSetPosition")
        source_tree.links.new(gi.outputs["Offset"], combine.inputs[0])
        source_tree.links.new(gi.outputs["Geometry"], position.inputs["Geometry"])
        source_tree.links.new(combine.outputs[0], position.inputs["Offset"])
        source_tree.links.new(position.outputs[0], go.inputs[0])
        stage = extract_stage(source_tree, "Extract Field Stage", [combine.name, position.name],
                              [InputCut("Geometry", "NodeSocketGeometry", ref(gi, "OUTPUT", "Geometry"),
                                        (ref(position, "INPUT", "Geometry"),)),
                               InputCut("Offset", "NodeSocketFloat", ref(gi, "OUTPUT", "Offset"),
                                        (ref(combine, "INPUT", 0),), non_field=False)],
                              [OutputCut("Geometry", "NodeSocketGeometry", ref(position, "OUTPUT"))])

        def caller(group):
            tree = bpy.data.node_groups.new("Extract Field Caller", "GeometryNodeTree")
            tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
            cube = tree.nodes.new("GeometryNodeMeshCube")
            cube.inputs["Size"].default_value = (1., 1., 1.)
            index = tree.nodes.new("GeometryNodeInputIndex")
            group_node = tree.nodes.new("GeometryNodeGroup")
            group_node.node_tree = group
            output = tree.nodes.new("NodeGroupOutput")
            tree.links.new(cube.outputs[0], group_node.inputs["Geometry"])
            tree.links.new(index.outputs[0], group_node.inputs["Offset"])
            tree.links.new(group_node.outputs[0], output.inputs[0])
            return tree

        expected = evaluated(caller(source_tree))
        self.assertEqual(evaluated(caller(stage.tree)), expected)
        positions = expected["positions"]
        self.assertGreater(max(point[0] for point in positions) - min(point[0] for point in positions), 5.)


def main():
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(arguments)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ExtractionControls)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    record = {"schema": "pcg.native-extraction-controls/v1", "passed": result.wasSuccessful(),
              "total": result.testsRun, "failures": [str(test) for test, _ in result.failures + result.errors],
              "saved_blend": False, "blender_version": bpy.app.version_string}
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        if args.report.exists():
            raise FileExistsError(args.report)
        args.report.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("PCG_EXTRACT_CONTROLS " + json.dumps(record))
    if not result.wasSuccessful():
        raise RuntimeError("Native extraction controls failed")


if __name__ == "__main__":
    main()
