"""Small explicit GN construction helpers, independent of historical builders.

This module deliberately does not infer materials, assets, or recipe rules from
the current tree.  It is imported inside Blender; ordinary Python can inspect
the source without importing bpy.
"""

from __future__ import annotations


def is_socket(value):
    return hasattr(value, "node") and hasattr(value, "is_output")


class Graph:
    """Build a new native group without replacing existing data blocks."""

    def __init__(self, name, inputs, outputs, *, description):
        import bpy

        if bpy.data.node_groups.get(name) is not None:
            raise ValueError(f"Refusing to replace node group: {name}")
        self.tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
        self.tree.description = description
        self.tree["pcg_core_module_version"] = 1
        self.count = 0
        for direction, specs in (("INPUT", inputs), ("OUTPUT", outputs)):
            for spec in specs:
                label, kind = spec[:2]
                socket = self.tree.interface.new_socket(
                    name=label, in_out=direction, socket_type="NodeSocket" + kind
                )
                if len(spec) > 2 and spec[2] is not None:
                    socket.default_value = spec[2]
                if direction == "INPUT" and kind in ("Float", "Int", "Bool", "Vector"):
                    socket.force_non_field = True
                socket.description = (
                    "Building constant; no attribute mode."
                    if direction == "INPUT" and kind in ("Float", "Int", "Bool", "Vector")
                    else "Explicit native stage contract."
                )
        self.input = self.node("NodeGroupInput", "Explicit stage inputs")
        self.output = self.node("NodeGroupOutput", "Explicit stage outputs")
        self.input.location = (-600, 0)
        self.output.location = (1400, 0)

    def node(self, kind, label=None, **properties):
        node = self.tree.nodes.new(kind)
        self.count += 1
        node.name = label or f"{kind}.{self.count}"
        node.label = label or ""
        node.location = ((self.count % 6) * 230, -(self.count // 6) * 210)
        for name, value in properties.items():
            setattr(node, name, value)
        return node

    def put(self, socket, value):
        if is_socket(value):
            if not value.is_output or socket.is_output:
                raise TypeError("Links must run from output to input sockets")
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value
        return socket

    def out(self, name, value):
        self.put(self.output.inputs[name], value)

    def math(self, operation, left, right=0.0, *, label=None):
        node = self.node("ShaderNodeMath", label, operation=operation)
        self.put(node.inputs[0], left)
        self.put(node.inputs[1], right)
        return node.outputs[0]

    def integer(self, operation, left, right=0, *, label=None):
        node = self.node("FunctionNodeIntegerMath", label, operation=operation)
        self.put(node.inputs[0], left)
        self.put(node.inputs[1], right)
        return node.outputs[0]

    def compare(self, operation, left, right, *, kind="INT", label=None):
        node = self.node("FunctionNodeCompare", label, data_type=kind, operation=operation)
        active = [s for s in node.inputs if s.name in ("A", "B") and s.enabled]
        if len(active) != 2:
            # Blender exposes disabled typed alternatives in the same collection.
            socket_kind = {"INT": "NodeSocketInt", "FLOAT": "NodeSocketFloat"}[kind]
            active = [s for s in node.inputs if s.name in ("A", "B") and s.bl_idname == socket_kind]
        self.put(active[0], left)
        self.put(active[1], right)
        return node.outputs[0]

    def boolean(self, operation, left, right=False, *, label=None):
        node = self.node("FunctionNodeBooleanMath", label, operation=operation)
        self.put(node.inputs[0], left)
        if len(node.inputs) > 1:
            self.put(node.inputs[1], right)
        return node.outputs[0]

    def vector(self, x=0.0, y=0.0, z=0.0, *, label=None):
        node = self.node("ShaderNodeCombineXYZ", label)
        for socket, value in zip(node.inputs, (x, y, z)):
            self.put(socket, value)
        return node.outputs[0]

    def vector_add(self, left, right, *, label=None):
        node = self.node("ShaderNodeVectorMath", label, operation="ADD")
        self.put(node.inputs[0], left)
        self.put(node.inputs[1], right)
        return node.outputs[0]

    def switch(self, kind, condition, false=None, true=None, *, label=None):
        node = self.node("GeometryNodeSwitch", label, input_type=kind)
        self.put(node.inputs["Switch"], condition)
        if false is not None:
            self.put(node.inputs["False"], false)
        if true is not None:
            self.put(node.inputs["True"], true)
        return node.outputs["Output"]

    def join(self, *geometries, label=None):
        node = self.node("GeometryNodeJoinGeometry", label)
        for geometry in geometries:
            if geometry is not None:
                self.put(node.inputs["Geometry"], geometry)
        return node.outputs["Geometry"]

    def store(self, geometry, name, kind, value, *, domain="POINT", label=None):
        node = self.node(
            "GeometryNodeStoreNamedAttribute", label or name,
            data_type=kind, domain=domain,
        )
        self.put(node.inputs["Geometry"], geometry)
        self.put(node.inputs["Name"], name)
        self.put(node.inputs["Value"], value)
        return node.outputs["Geometry"]

    def named(self, name, kind, *, label=None):
        node = self.node("GeometryNodeInputNamedAttribute", label or name, data_type=kind)
        node.inputs["Name"].default_value = name
        return node.outputs["Attribute"], node.outputs["Exists"]

    def sample(self, geometry, value, kind, *, index=0, domain="POINT", label=None):
        node = self.node("GeometryNodeSampleIndex", label, data_type=kind, domain=domain)
        node.clamp = False
        self.put(node.inputs["Geometry"], geometry)
        self.put(node.inputs["Value"], value)
        self.put(node.inputs["Index"], index)
        return node.outputs["Value"]

    def one_point(self, position=(0.0, 0.0, 0.0), *, label=None):
        node = self.node("GeometryNodeMeshLine", label, mode="OFFSET")
        node.inputs["Count"].default_value = 1
        self.put(node.inputs["Start Location"], position)
        return node.outputs["Mesh"]

    def point_line(self, count, start, offset, *, label=None):
        line = self.node("GeometryNodeMeshLine", label, mode="OFFSET")
        self.put(line.inputs["Count"], count)
        self.put(line.inputs["Start Location"], start)
        self.put(line.inputs["Offset"], offset)
        points = self.node("GeometryNodeMeshToPoints", "Descriptor points", mode="VERTICES")
        self.put(points.inputs["Mesh"], line.outputs["Mesh"])
        vertices = self.node("GeometryNodePointsToVertices", "Loose vertices; POINT domain")
        self.put(vertices.inputs["Points"], points.outputs["Points"])
        return vertices.outputs["Mesh"]

    def group(self, tree, label, **inputs):
        node = self.node("GeometryNodeGroup", label)
        node.node_tree = tree
        for name, value in inputs.items():
            self.put(node.inputs[name], value)
        return node


def install_unit_cubes(graph, domain, *, label):
    """Explicit point attributes -> instances -> realized closed unit cubes.

    Instance attributes are published before Realize.  Their POINT-domain
    projection after Realize is intentionally verified independently.
    """
    cube = graph.node("GeometryNodeMeshCube", f"{label}: closed unit cube")
    cube.inputs["Size"].default_value = (1.0, 1.0, 1.0)
    size, _ = graph.named("pcg_core_nominal_size", "FLOAT_VECTOR")
    rotation, _ = graph.named("pcg_core_rotation", "FLOAT_VECTOR")
    euler = graph.node("FunctionNodeEulerToRotation", f"{label}: explicit radians")
    graph.put(euler.inputs["Euler"], rotation)
    instance = graph.node("GeometryNodeInstanceOnPoints", f"{label}: install on descriptors")
    graph.put(instance.inputs["Points"], domain)
    graph.put(instance.inputs["Instance"], cube.outputs["Mesh"])
    graph.put(instance.inputs["Scale"], size)
    graph.put(instance.inputs["Rotation"], euler.outputs["Rotation"])
    instance_geometry = graph.store(
        instance.outputs["Instances"], "pcg_core_probe_before_realize", "INT", 1,
        domain="INSTANCE", label=f"{label}: publish INSTANCE attribute",
    )
    realize = graph.node("GeometryNodeRealizeInstances", f"{label}: explicit Realize boundary")
    graph.put(realize.inputs["Geometry"], instance_geometry)
    realized = graph.store(
        realize.outputs["Geometry"], "pcg_core_probe_after_realize", "INT", 2,
        label=f"{label}: publish POINT attribute after Realize",
    )
    return realized, instance_geometry
