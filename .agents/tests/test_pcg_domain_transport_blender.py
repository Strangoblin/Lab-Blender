"""Independent no-save controls for tagged native GN domain packets.

The candidate route is MeshLine -> Store Named Attribute(INT/POINT tag) -> Join
Geometry -> Separate Geometry(POINT) -> Remove Named Attribute -> consumer.
Controls compare raw binary mesh fingerprints and all public named attributes.
Mixed-schema and early Index-capture controls deliberately demonstrate the
limitations of this transport, rather than certifying arbitrary domain packets.
"""

from pathlib import Path
import argparse
import json
import sys
import unittest

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".agents/agents/blender-agent/scripts"))
from pcg.core import io, mesh


TAG = "pcg_stage_domain"
OBSERVATIONS = {}


def new_tree(name):
    tree = bpy.data.node_groups.new("Domain Transport " + name, "GeometryNodeTree")
    tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    output = tree.nodes.new("NodeGroupOutput")
    return tree, output


def put(tree, socket, value):
    if hasattr(value, "is_output"):
        tree.links.new(value, socket)
    else:
        socket.default_value = value


def node(tree, kind, **properties):
    result = tree.nodes.new(kind)
    for name, value in properties.items():
        setattr(result, name, value)
    return result


def math(tree, operation, a, b):
    result = node(tree, "ShaderNodeMath", operation=operation)
    put(tree, result.inputs[0], a)
    put(tree, result.inputs[1], b)
    return result.outputs[0]


def store(tree, geometry, name, data_type, value, domain="POINT"):
    result = node(tree, "GeometryNodeStoreNamedAttribute", data_type=data_type, domain=domain)
    put(tree, result.inputs["Geometry"], geometry)
    result.inputs["Name"].default_value = name
    put(tree, result.inputs["Value"], value)
    return result.outputs["Geometry"]


def remove(tree, geometry, name):
    result = node(tree, "GeometryNodeRemoveAttribute")
    put(tree, result.inputs["Geometry"], geometry)
    result.inputs["Name"].default_value = name
    return result.outputs["Geometry"]


def line(tree, count, start, offset, attrs=None):
    result = node(tree, "GeometryNodeMeshLine", mode="OFFSET")
    result.inputs["Count"].default_value = count
    result.inputs["Start Location"].default_value = start
    result.inputs["Offset"].default_value = offset
    geometry = result.outputs["Mesh"]
    for name, kind, value in attrs or ():
        geometry = store(tree, geometry, name, kind, value)
    return geometry


def source_domains(tree, mixed=False, same_schema=False):
    specifications = [
        (7, (0.10000000149011612, -2.000000238418579, -0.0),
            (.3333333432674408, .00000011920928955078125, .000000029802322387695312)),
        (5, (42.250003814697266, 11.499999046325684, 5.000000476837158),
            (-.19999998807907104, .06666667014360428, .1250000149011612)),
        (3, (-17.000001907348633, .3499999940395355, 8.000000953674316),
            (.1428571492433548, -.2777777910232544, -.009999999776482582)),
    ]
    outputs = []
    for domain, spec in enumerate(specifications):
        attrs = []
        if same_schema:
            attrs = [("pcg2_host_role", "INT", domain + 1),
                     ("pcg_legacy_scale", "FLOAT", .30000001192092896 * (domain + 1)),
                     ("pcg_host_orientation", "FLOAT_VECTOR", (.0, .1250000149011612, -.5))]
        if mixed:
            attrs.append(("pcg2_exclusive_" + str(domain), "INT", 10 + domain))
        outputs.append(line(tree, *spec, attrs=attrs))
    return outputs


def join(tree, geometries):
    result = node(tree, "GeometryNodeJoinGeometry")
    for geometry in geometries:
        put(tree, result.inputs["Geometry"], geometry)
    return result.outputs["Geometry"]


def transport(tree, domains, chosen, capture_before=False, cleanup=()):
    tagged = [store(tree, geometry, TAG, "INT", index + 101) for index, geometry in enumerate(domains)]
    packet = join(tree, tagged)
    if capture_before:
        index = node(tree, "GeometryNodeInputIndex").outputs[0]
        packet = store(tree, packet, "pcg2_consumer_id", "INT", index)
    named = node(tree, "GeometryNodeInputNamedAttribute", data_type="INT")
    named.inputs["Name"].default_value = TAG
    comparison = node(tree, "FunctionNodeCompare", data_type="INT", operation="EQUAL")
    active = [socket for socket in comparison.inputs if socket.name in ("A", "B") and socket.enabled]
    put(tree, active[0], named.outputs["Attribute"])
    put(tree, active[1], chosen + 101)
    split = node(tree, "GeometryNodeSeparateGeometry", domain="POINT")
    put(tree, split.inputs["Geometry"], packet)
    put(tree, split.inputs["Selection"], comparison.outputs[0])
    selected = remove(tree, split.outputs["Selection"], TAG)
    for attribute_name in cleanup:
        selected = remove(tree, selected, attribute_name)
    return selected


def consumer(tree, geometry, install=False, keep_id=False):
    index = node(tree, "GeometryNodeInputIndex").outputs[0]
    result = geometry if keep_id else store(tree, geometry, "pcg2_consumer_id", "INT", index)
    result = store(tree, result, "pcg2_consumer_float", "FLOAT", math(tree, "MULTIPLY_ADD", index, .1428571492433548))
    if not install:
        return result
    cube = node(tree, "GeometryNodeMeshCube")
    cube.inputs["Size"].default_value = (.1250000149011612, .25, .375)
    scale = node(tree, "ShaderNodeCombineXYZ")
    scalar = math(tree, "ADD", math(tree, "MULTIPLY", index, .03125), 1.)
    for socket in scale.inputs:
        put(tree, socket, scalar)
    instances = node(tree, "GeometryNodeInstanceOnPoints")
    put(tree, instances.inputs["Points"], result)
    put(tree, instances.inputs["Instance"], cube.outputs["Mesh"])
    put(tree, instances.inputs["Scale"], scale.outputs[0])
    realize = node(tree, "GeometryNodeRealizeInstances")
    put(tree, realize.inputs["Geometry"], instances.outputs["Instances"])
    return realize.outputs["Geometry"]


def build(chosen, *, packet=False, install=False, mixed=False, same_schema=False, capture_before=False, cleanup=()):
    tree, output = new_tree("Candidate" if packet else "Reference")
    domains = source_domains(tree, mixed=mixed, same_schema=same_schema)
    geometry = transport(tree, domains, chosen, capture_before=capture_before, cleanup=cleanup) if packet else domains[chosen]
    consumed = consumer(tree, geometry, install=install, keep_id=capture_before)
    put(tree, output.inputs["Geometry"], consumed)
    return tree


def evaluated(tree):
    holder = bpy.data.meshes.new("Domain Transport Holder")
    obj = bpy.data.objects.new("Domain Transport Holder", holder)
    bpy.context.scene.collection.objects.link(obj)
    modifier = obj.modifiers.new("Domain Transport Probe", "NODES")
    modifier.node_group = tree
    obj.update_tag()
    bpy.context.view_layer.update()
    evaluated_object = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    geometry = evaluated_object.to_mesh()
    try:
        return {"mesh": mesh.mesh_record(geometry), "attributes": mesh.named_attributes(geometry)}
    finally:
        evaluated_object.to_mesh_clear()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(holder)


class DomainTransportControls(unittest.TestCase):
    def tearDown(self):
        for tree in list(bpy.data.node_groups):
            if tree.name.startswith("Domain Transport "):
                bpy.data.node_groups.remove(tree)

    def test_clean_lines_all_domains_exact_geometry_order_float_and_index(self):
        for chosen in range(3):
            with self.subTest(domain=chosen):
                before = evaluated(build(chosen))
                after = evaluated(build(chosen, packet=True))
                self.assertEqual(before, after)
                self.assertNotIn(TAG, after["attributes"])
                self.assertEqual(after["attributes"]["pcg2_consumer_id"]["values"], list(range((7, 5, 3)[chosen])))
        OBSERVATIONS["clean_lines"] = "All three MeshLine domains preserve exact mesh, named attributes, local Index and float32 coordinates."

    def test_same_schema_old_attributes_preserved_exactly(self):
        for chosen in range(3):
            with self.subTest(domain=chosen):
                before = evaluated(build(chosen, same_schema=True))
                after = evaluated(build(chosen, packet=True, same_schema=True))
                self.assertEqual(before, after)
        OBSERVATIONS["same_schema"] = "Identical legacy attribute name/type/domain schemas preserve all existing values and semantic fingerprints."

    def test_instance_on_points_realize_consumer_preserves_local_index(self):
        for chosen in range(3):
            with self.subTest(domain=chosen):
                before = evaluated(build(chosen, install=True, same_schema=True))
                after = evaluated(build(chosen, packet=True, install=True, same_schema=True))
                self.assertEqual(before, after)
        OBSERVATIONS["instance_consumers"] = "POINT domain Index-dependent scales and host attributes remain exact after instancing and Realize."

    def test_negative_mixed_schemas_leak_other_domain_attributes(self):
        for chosen in range(3):
            with self.subTest(domain=chosen):
                before = evaluated(build(chosen, mixed=True))
                after = evaluated(build(chosen, packet=True, mixed=True))
                self.assertEqual(before["mesh"]["geometry_sha256"], after["mesh"]["geometry_sha256"])
                self.assertEqual(before["mesh"]["nonmaterial_sha256"], after["mesh"]["nonmaterial_sha256"])
                self.assertNotEqual(before["mesh"]["semantic_sha256"], after["mesh"]["semantic_sha256"])
                for key, value in before["attributes"].items():
                    self.assertEqual(value, after["attributes"][key])
                leaked = set(after["attributes"]) - set(before["attributes"])
                self.assertEqual(leaked, {"pcg2_exclusive_" + str(index) for index in range(3) if index != chosen})
                self.assertTrue(all(all(value == 0 for value in after["attributes"][key]["values"]) for key in leaked))
        OBSERVATIONS["mixed_schemas"] = {"equivalent": False,
            "reason": "Join unions attribute schemas; Separate and removal of only the transport tag retain default-valued foreign attributes, changing legacy semantic fingerprints.",
            "alternative": "Transport only clean homogeneous MeshLine anchors, or remove each declared foreign attribute on every extraction branch; otherwise expose separate Geometry sockets."}

    def test_explicit_foreign_attribute_cleanup_restores_full_fingerprint(self):
        for chosen in range(3):
            with self.subTest(domain=chosen):
                cleanup = ["pcg2_exclusive_" + str(index) for index in range(3) if index != chosen]
                before = evaluated(build(chosen, mixed=True))
                after = evaluated(build(chosen, packet=True, mixed=True, cleanup=cleanup))
                self.assertEqual(before, after)
        OBSERVATIONS["declared_schema_cleanup"] = "Explicit per-domain removal of all foreign names restores exact complete signatures for this control."

    def test_negative_index_capture_before_separate_is_not_local(self):
        before = evaluated(build(1))
        after = evaluated(build(1, packet=True, capture_before=True))
        self.assertEqual(before["mesh"]["geometry_sha256"], after["mesh"]["geometry_sha256"])
        self.assertEqual(before["attributes"]["pcg2_consumer_id"]["values"], list(range(5)))
        joined_ids = after["attributes"]["pcg2_consumer_id"]["values"]
        self.assertGreater(joined_ids[0], 0)
        self.assertEqual(joined_ids, list(range(joined_ids[0], joined_ids[0] + 5)))
        self.assertNotEqual(before["mesh"]["semantic_sha256"], after["mesh"]["semantic_sha256"])
        OBSERVATIONS["index_context"] = {"reason": "Consumers must evaluate Index after Separate; capturing Index on the joined packet changes local addresses.",
                                         "local_ids": list(range(5)), "joined_ids": joined_ids}

    def test_interleaved_packet_members_keep_original_relative_order(self):
        reference, output = new_tree("Interleave Reference")
        a = line(reference, 3, (0.1, .2, .3), (.4, .5, .6))
        b = line(reference, 2, (10.1, 20.2, 30.3), (-.4, -.5, -.6))
        put(reference, output.inputs[0], consumer(reference, join(reference, [a, b])))
        candidate, output = new_tree("Interleave Candidate")
        a = line(candidate, 3, (0.1, .2, .3), (.4, .5, .6))
        b = line(candidate, 2, (10.1, 20.2, 30.3), (-.4, -.5, -.6))
        unrelated = line(candidate, 5, (100., 200., 300.), (1., 1., 1.))
        # Domain 101 is deliberately interleaved around domain 102.
        packet = join(candidate, [store(candidate, a, TAG, "INT", 101),
                                  store(candidate, unrelated, TAG, "INT", 102),
                                  store(candidate, b, TAG, "INT", 101)])
        named = node(candidate, "GeometryNodeInputNamedAttribute", data_type="INT")
        named.inputs["Name"].default_value = TAG
        compare = node(candidate, "FunctionNodeCompare", data_type="INT", operation="EQUAL")
        active = [socket for socket in compare.inputs if socket.name in ("A", "B") and socket.enabled]
        put(candidate, active[0], named.outputs["Attribute"])
        active[1].default_value = 101
        separate = node(candidate, "GeometryNodeSeparateGeometry", domain="POINT")
        put(candidate, separate.inputs["Geometry"], packet)
        put(candidate, separate.inputs["Selection"], compare.outputs[0])
        selected = remove(candidate, separate.outputs["Selection"], TAG)
        put(candidate, output.inputs[0], consumer(candidate, selected))
        self.assertEqual(evaluated(reference), evaluated(candidate))
        OBSERVATIONS["interleaved_members"] = "Separate preserves selected components' original relative geometry order across interleaved packet members."


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args(argv)
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(DomainTransportControls)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    evidence = {"schema": "pcg.domain-transport-controls/v1", "passed": result.wasSuccessful(),
                "tests": result.testsRun, "failures": [str(test) for test, _ in result.failures + result.errors],
                "saved_blend": False, "blender_version": bpy.app.version_string,
                "observations": OBSERVATIONS, "sources": [io.file_record(Path(__file__)),
                    io.file_record(ROOT / ".agents/agents/blender-agent/scripts/pcg/core/mesh.py")],
                "scope": "Native POINT tagged MeshLine transport; clean or identical schemas. Does not certify mixed schemas, arbitrary component types, or shared field singleton capture."}
    if args.report:
        io.write_json(args.report, evidence)
    print("PCG_DOMAIN_TRANSPORT " + json.dumps(evidence, ensure_ascii=False))
    if not result.wasSuccessful():
        raise RuntimeError("Domain transport controls failed")


if __name__ == "__main__":
    main()
