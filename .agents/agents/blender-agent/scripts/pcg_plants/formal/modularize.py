"""Bounded modularization draft for the accepted PCG plant groups.

This module never saves a file, never evaluates a recipe and never modifies the
group it is given.  Every public entry point returns a **new** native
``GeometryNodeTree`` built from ``NodeTree.copy`` plus real functional
subgroups extracted with :mod:`pcg.gn.extract`.

Curve roots keep their source modifier interface and identifiers.  The inline
master computation becomes a MasterTargets stage, the per-recipe axis assembly
becomes a Hierarchy stage, and the existing shared output sampler stays a third
top-level stage.  Surface roots keep their source world matrix, native
multiplier capture, reference profile and inverse host boundary, split into
ReadCurveWorld / ResampleProfile / RadiusField / CircularSweep / OutputToHost.
"""

from __future__ import annotations

import hashlib
import json

import bpy

from pcg.gn.extract import InputCut, OutputCut, SocketRef, extract_stage

__all__ = ["modularize_curve", "modularize_surface"]

MASTER_ROLE = "master-targets"
MASTER_GROUP_BASE = "PCGP_MasterTargets"

CURVE_ROOT_RESERVED = {
    "Self Object",
    "Object Info",
    "Curve_Output_Density",
    "Self Object.001",
    "Object Info.001",
}

DETAIL_SWEEP_NODES = {
    "Set Curve Radius.002",
    "Curve Circle",
    "Curve to Mesh",
    "Radius.002",
    "Set Shade Smooth",
    "Set Material",
    "Curve to Mesh.001",
}

SURFACE_FRAME_LABELS = (
    ("ReadCurveWorld", "Source"),
    ("ResampleProfile", "Common radius profile"),
    ("RadiusField", "Bounded detail field"),
    ("OutputToHost", "Final output boundary"),
)


# ---------------------------------------------------------------------------
# helpers


def _unique_name(collection, base, separator="_"):
    if collection.get(base) is None:
        return base
    index = 1
    while collection.get(f"{base}{separator}{index:02d}") is not None:
        index += 1
    return f"{base}{separator}{index:02d}"


def _unique_node_name(tree, base):
    existing = {node.name for node in tree.nodes}
    if base not in existing:
        return base
    index = 1
    while f"{base}.{index:03d}" in existing:
        index += 1
    return f"{base}.{index:03d}"


def _ref(socket):
    return SocketRef(socket.node.name,
                     "OUTPUT" if socket.is_output else "INPUT",
                     socket.identifier)


def _interface_type(socket):
    name = socket.bl_idname
    if name.startswith("NodeSocketVector"):
        return "NodeSocketVector"
    if name.startswith("NodeSocketFloat"):
        return "NodeSocketFloat"
    if name.startswith("NodeSocketInt"):
        return "NodeSocketInt"
    if name.startswith("NodeSocketBool"):
        return "NodeSocketBool"
    return name


def _input_interface(tree, name):
    for socket in tree.interface.items_tree:
        if (socket.item_type == "SOCKET" and socket.in_out == "INPUT"
                and socket.name == name):
            return socket
    return None


def _socket_key(socket):
    return socket.node.name, socket.identifier, bool(socket.is_output)


def _source_name(root, socket, used):
    if socket.node.bl_idname in ("NodeGroupInput", "GeometryNodeGroup"):
        base = socket.name
    else:
        base = f"{socket.node.name} {socket.name}"
    base = base.strip() or f"{socket.node.name} {socket.name}"
    name, index = base, 2
    while name in used:
        name = f"{base} {index}"
        index += 1
    used.add(name)
    return name


def _ordered_external_links(root, selected):
    """Group external frontier links, keeping original multi-input order."""
    incoming, outgoing = {}, {}
    for link in root.links:
        source = link.from_socket
        target = link.to_socket
        if target.node.name in selected and source.node.name not in selected:
            record = incoming.setdefault(_socket_key(source),
                                         {"socket": source, "links": []})
            record["links"].append(link)
        if source.node.name in selected and target.node.name not in selected:
            record = outgoing.setdefault(_socket_key(source),
                                         {"socket": source, "targets": []})
            record["targets"].append(target)
    for record in incoming.values():
        record["links"].sort(key=lambda link: (
            link.to_node.name, link.to_socket.identifier,
            link.multi_input_sort_id if link.to_socket.is_multi_input else 0))
    for record in outgoing.values():
        record["targets"].sort(key=lambda socket: (
            socket.node.name, socket.identifier,
            next((link.multi_input_sort_id for link in socket.links
                  if link.from_socket == record["socket"]), 0)
            if socket.is_multi_input else 0))
    return incoming, outgoing


def _build_cuts(root, incoming, outgoing, output_names, description):
    used = set()
    cuts_in, action_in = [], []
    for key in sorted(incoming, key=lambda item: (item[0], item[1], item[2])):
        record = incoming[key]
        source = record["socket"]
        name = _source_name(root, source, used)
        targets = tuple(_ref(link.to_socket) for link in record["links"])
        non_field = False
        if source.node.bl_idname == "NodeGroupInput":
            port = _input_interface(root, source.name)
            non_field = bool(getattr(port, "force_non_field", False)) if port else False
        cuts_in.append(InputCut(
            name=name, socket_type=_interface_type(source), source=_ref(source),
            targets=targets, non_field=non_field,
            description=f"{description} input from "
                        f"{source.node.name}.{source.name}"))
        action_in.append({
            "name": name,
            "source": (source.node.name, source.identifier),
            "targets": [(link.to_node.name, link.to_socket.identifier,
                         link.multi_input_sort_id if link.to_socket.is_multi_input else None)
                        for link in record["links"]]})
    cuts_out, action_out = [], []
    used_out = set()
    for key in sorted(outgoing, key=lambda item: (item[0], item[1], item[2])):
        record = outgoing[key]
        source = record["socket"]
        base = output_names.get((source.node.name, source.identifier))
        if base is None:
            base = f"{source.node.name} {source.name}"
        name, index = base, 2
        while name in used_out:
            name = f"{base} {index}"
            index += 1
        used_out.add(name)
        cuts_out.append(OutputCut(
            name=name, socket_type=_interface_type(source), source=_ref(source),
            description=f"{description} output {source.node.name}.{source.name}"))
        action_out.append({
            "name": name,
            "targets": [(target.node.name, target.identifier)
                        for target in record["targets"]]})
    return cuts_in, cuts_out, action_in, action_out


def _resolve_input(root, node_name, identifier):
    node = root.nodes.get(node_name)
    if node is None:
        raise ValueError("Stage input target node disappeared: " + node_name)
    for socket in node.inputs:
        if socket.identifier == identifier:
            return socket
    raise ValueError(f"Stage input target socket disappeared: {node_name}.{identifier}")


def _resolve_output(root, node_name, identifier):
    node = root.nodes.get(node_name)
    if node is None:
        raise ValueError("Stage output target node disappeared: " + node_name)
    for socket in node.outputs:
        if socket.identifier == identifier:
            return socket
    raise ValueError(f"Stage output target socket disappeared: {node_name}.{identifier}")


def _insert_stage(root, selected, stage, action_in, action_out,
                  node_label, defaults=None, role="stage"):
    """Replace ``selected`` nodes with a group node; restore every frontier."""
    for name in sorted(selected):
        node = root.nodes.get(name)
        if node is not None:
            root.nodes.remove(node)
    node = root.nodes.new("GeometryNodeGroup")
    node.name = _unique_node_name(root, node_label)
    node.label = node_label
    node.node_tree = stage
    if defaults:
        for name, value in defaults.items():
            port = node.inputs.get(name)
            if port is not None and not port.is_linked:
                port.default_value = value
    for action in action_in:
        port = node.inputs.get(action["name"])
        if port is None:
            raise ValueError("Extracted stage lacks input: " + action["name"])
        source = _resolve_output(root, action["source"][0], action["source"][1])
        root.links.new(source, port)
    for action in action_out:
        port = node.outputs.get(action["name"])
        if port is None:
            raise ValueError("Extracted stage lacks output: " + action["name"])
        for node_name, identifier in action["targets"]:
            target = _resolve_input(root, node_name, identifier)
            root.links.new(port, target)
    node["pcgp_role"] = role
    node["pcgp_stage_group"] = stage.name
    return node


# ---------------------------------------------------------------------------
# curve master analysis


def _is_axis_node(node):
    return (node.bl_idname == "GeometryNodeGroup"
            and (node.label or "").startswith(("Semantic leader axis", "Branch axis")))


def _master_frontier(root):
    sockets = []
    for node in root.nodes:
        if not _is_axis_node(node):
            continue
        wanted = (("Reference Master", "Target Master", "Global Scale", "Radius Scale")
                  if (node.label or "").startswith("Semantic leader axis")
                  else ("Global Scale", "Global Radius Scale"))
        for name in wanted:
            port = node.inputs.get(name)
            if port is not None:
                sockets.append(port)
    return sockets


def _closure(sockets):
    """Upstream closure excluding GroupInput and GroupOutput nodes."""
    selected = set()
    pending = list(sockets)
    while pending:
        socket = pending.pop()
        for link in socket.links:
            source = link.from_node
            if source.bl_idname in ("NodeGroupInput", "NodeGroupOutput"):
                continue
            if source.name in selected:
                continue
            selected.add(source.name)
            for port in source.inputs:
                if port.is_linked:
                    pending.append(port)
    return selected


def _reference_constants(root, selected):
    reference = next(node for node in root.nodes
                     if node.bl_idname == "GeometryNodeCurvePrimitiveBezierSegment"
                     and node.label == "Accepted reference fit")
    vectors = {name: tuple(float(value) for value in reference.inputs[name].default_value)
               for name in ("Start Handle", "End Handle", "End")}
    height_node = root.nodes.get("Math.015")
    valid = (height_node is not None
             and height_node.bl_idname == "ShaderNodeMath"
             and height_node.operation == "MULTIPLY"
             and not height_node.inputs[0].is_linked)
    if not valid:
        target_z = vectors["End"][2]
        height_node = next(
            (node for node in root.nodes
             if node.bl_idname == "ShaderNodeMath" and node.operation == "MULTIPLY"
             and not node.inputs[0].is_linked and node.inputs[1].is_linked
             and abs(float(node.inputs[0].default_value) - target_z) < 1e-6),
            None)
    if height_node is None:
        raise ValueError("Cannot locate the master height constant node")
    integers = sorted((node for node in root.nodes
                       if node.bl_idname == "FunctionNodeInputInt"
                       and node.name in selected),
                      key=lambda node: node.name)
    return {
        "vectors": vectors,
        "height_node": height_node,
        "height": float(height_node.inputs[0].default_value),
        "integers": [(node.name, int(node.integer)) for node in integers],
    }


def _master_external_cuts(constants):
    reference = constants["reference"]
    cuts = []
    for socket_name, port_name in (("Start Handle", "Reference Start Handle"),
                                   ("End Handle", "Reference End Handle"),
                                   ("End", "Reference End")):
        cuts.append(InputCut(
            name=port_name, socket_type="NodeSocketVector", source=None,
            targets=(_ref(reference.inputs[socket_name]),), non_field=True,
            description="Per-recipe accepted reference control point; internal "
                        "master group default, never a modifier input."))
    cuts.append(InputCut(
        name="Height", socket_type="NodeSocketFloat", source=None,
        targets=(_ref(constants["height_node"].inputs[0]),), non_field=True,
        description="Per-recipe reference height; internal master group default."))
    return cuts


def _master_output_cuts(root):
    outputs = {}
    for node in root.nodes:
        if node.bl_idname != "GeometryNodeCurvePrimitiveBezierSegment":
            continue
        name = ("Reference Master" if node.label == "Accepted reference fit"
                else "Target Master" if node.label == "Seeded semantic leader target"
                else None)
        if name is not None:
            outputs[(node.name, "Curve")] = name
    for node_name, socket_name, name in (("Math.001", "Value", "Strength"),
                                         ("Math.007", "Value", "Global Scale"),
                                         ("Math.012", "Value", "Radius Scale")):
        node = root.nodes.get(node_name)
        if node is None:
            raise ValueError("Master output node missing: " + node_name)
        outputs[(node.name, socket_name)] = name
    cuts = [OutputCut(name=name, socket_type=_interface_type(root.nodes[node_name].outputs[socket_name]),
                      source=SocketRef(node_name, "OUTPUT", socket_name),
                      description="Master target frontier consumed by Hierarchy.")
            for (node_name, socket_name), name in outputs.items()]
    order = ("Reference Master", "Target Master", "Strength", "Global Scale", "Radius Scale")
    cuts.sort(key=lambda cut: order.index(cut.name))
    return cuts


def _master_defaults(constants):
    defaults = {
        "Reference Start Handle": constants["vectors"]["Start Handle"],
        "Reference End Handle": constants["vectors"]["End Handle"],
        "Reference End": constants["vectors"]["End"],
        "Height": constants["height"],
    }
    for index, (_, value) in enumerate(constants["integers"], 1):
        defaults[f"Tree ID {index:02d}"] = value
    return defaults


def _externalize_integers(stage, integer_names, defaults):
    group_in = stage.nodes["Stage Inputs"]
    for index, node_name in enumerate(integer_names, 1):
        node = stage.nodes.get(node_name)
        if node is None:
            raise ValueError("Master integer node missing: " + node_name)
        port_name = f"Tree ID {index:02d}"
        port = stage.interface.new_socket(name=port_name, in_out="INPUT",
                                          socket_type="NodeSocketInt")
        port.description = ("Per-recipe persistent whole-tree random identity; "
                            "internal master group default, not a modifier input.")
        if hasattr(port, "force_non_field"):
            port.force_non_field = True
        targets = [link.to_socket for link in list(node.outputs[0].links)]
        source = group_in.outputs.get(port_name)
        if source is None:
            raise ValueError("Master integer input missing on Group Input: " + port_name)
        for target in targets:
            stage.links.new(source, target)
        stage.nodes.remove(node)
        defaults.setdefault(port_name, 0)


def _stage_signature(root, selected):
    payload = {
        "nodes": sorted((node.name, node.bl_idname) for node in root.nodes
                        if node.name in selected),
        "links": sorted((link.from_node.name, link.from_socket.identifier,
                         link.to_node.name, link.to_socket.identifier)
                        for link in root.links
                        if link.from_node.name in selected and link.to_node.name in selected),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _shared_master(signature, expected_inputs):
    for group in bpy.data.node_groups:
        if (group.get("pcgp_role") == MASTER_ROLE
                and group.get("pcgp_master_signature") == signature):
            names = [socket.name for socket in group.interface.items_tree
                     if socket.item_type == "SOCKET" and socket.in_out == "INPUT"]
            if names == expected_inputs:
                return group
    return None


def _curve_hierarchy_nodes(root, master_node):
    return {
        node.name for node in root.nodes
        if node.bl_idname not in ("NodeGroupInput", "NodeGroupOutput", "NodeFrame")
        and node.name != master_node.name
        and node.name not in CURVE_ROOT_RESERVED
    }


# ---------------------------------------------------------------------------
# public curve API


def modularize_curve(source_tree, key):
    """Return a new native curve root with MasterTargets and Hierarchy stages."""
    if source_tree.bl_idname != "GeometryNodeTree":
        raise TypeError("A native GeometryNodeTree is required")
    root = source_tree.copy()
    root.name = _unique_name(bpy.data.node_groups, f"PCGP_{key}_CurveEngine")
    root.use_fake_user = True
    root["pcgp_role"] = "curve-root"
    root["pcgp_recipe"] = key

    frontier = _master_frontier(root)
    if not frontier:
        raise ValueError("No axis master frontier found in " + source_tree.name)
    master_selected = _closure(frontier)
    if not master_selected:
        raise ValueError("Empty master closure in " + source_tree.name)
    constants = _reference_constants(root, master_selected)
    constants["reference"] = next(
        node for node in root.nodes
        if node.bl_idname == "GeometryNodeCurvePrimitiveBezierSegment"
        and node.label == "Accepted reference fit")
    external_cuts = _master_external_cuts(constants)
    output_cuts = _master_output_cuts(root)

    incoming, outgoing = _ordered_external_links(root, master_selected)
    auto_in, auto_out, action_in, action_out = _build_cuts(
        root, incoming, outgoing,
        {(cut.source.node, cut.source.socket): cut.name for cut in output_cuts},
        "MasterTargets")
    if [cut.name for cut in auto_out] != [cut.name for cut in output_cuts]:
        raise ValueError("Undeclared master outputs: " +
                         repr([cut.name for cut in auto_out]))
    delivery_in = auto_in + external_cuts
    integer_names = [item[0] for item in constants["integers"]]
    expected_inputs = ([cut.name for cut in delivery_in]
                       + [f"Tree ID {index:02d}" for index in range(1, len(integer_names) + 1)])
    signature = _stage_signature(root, master_selected)
    shared = _shared_master(signature, expected_inputs)
    defaults = _master_defaults(constants)
    if shared is None:
        name = _unique_name(bpy.data.node_groups, MASTER_GROUP_BASE)
        result = extract_stage(root, name, master_selected, delivery_in, output_cuts)
        shared = result.tree
        shared.is_modifier = False
        shared.use_fake_user = True
        _externalize_integers(shared, integer_names, defaults)
        shared["pcgp_role"] = MASTER_ROLE
        shared["pcgp_recipe"] = key
        shared["pcgp_master_signature"] = signature
        shared.description = (
            "MasterTargets: accepted reference fit plus seeded leader target and "
            "global/radius scale. Reference control points, height and tree ID are "
            "internal group defaults; they are never exposed on the modifier panel.")
    root_master = _insert_stage(
        root, master_selected, shared, action_in, action_out,
        "Master Targets", defaults=defaults, role="master")
    root["pcgp_master_stage"] = shared.name

    hierarchy_selected = _curve_hierarchy_nodes(root, root_master)
    if not hierarchy_selected:
        raise ValueError("Empty hierarchy selection in " + source_tree.name)
    incoming, outgoing = _ordered_external_links(root, hierarchy_selected)
    cuts_in, cuts_out, action_in, action_out = _build_cuts(
        root, incoming, outgoing, {}, "Hierarchy")
    if len(cuts_out) != 1:
        raise ValueError("Hierarchy must expose exactly one curve output")
    hierarchy_name = _unique_name(bpy.data.node_groups, f"PCGP_{key}_Hierarchy")
    result = extract_stage(root, hierarchy_name, hierarchy_selected, cuts_in, cuts_out)
    hierarchy = result.tree
    hierarchy.is_modifier = False
    hierarchy.use_fake_user = True
    hierarchy["pcgp_role"] = "hierarchy"
    hierarchy["pcgp_recipe"] = key
    hierarchy.description = (
        "Hierarchy: per-recipe axis assembly and recursive physical radius "
        "ordering. Consumes MasterTargets outputs and original branch/trunk "
        "controls; emits the unchanged joined Reference Curves geometry.")
    _insert_stage(root, hierarchy_selected, hierarchy, action_in, action_out,
                  "Hierarchy", role="hierarchy")
    root["pcgp_hierarchy_stage"] = hierarchy.name

    sampler = root.nodes.get("Curve_Output_Density")
    if sampler is not None:
        sampler.label = "OutputSampling: existing shared output sampler"
        sampler["pcgp_role"] = "output-sampler"
    root.description = (
        "Modular curve root: IO -> MasterTargets -> Hierarchy -> OutputSampling. "
        "Source interface, identifiers, internal sampling and parent cap preserved.")
    return root


# ---------------------------------------------------------------------------
# surface stages


def _surface_frames(tree):
    frames = {}
    for node in tree.nodes:
        if node.bl_idname != "NodeFrame":
            continue
        label = node.label or ""
        for stage, prefix in SURFACE_FRAME_LABELS:
            if label.startswith(prefix):
                frames[stage] = node.name
                break
    return frames


def _surface_stage_sets(tree):
    frames = _surface_frames(tree)
    missing = [stage for stage, _ in SURFACE_FRAME_LABELS if stage not in frames]
    if missing:
        raise ValueError("Surface source frames missing: " + repr(missing))
    children = {}
    for node in tree.nodes:
        if node.parent is not None:
            children.setdefault(node.parent.name, []).append(node.name)
    detail = children.get(frames["RadiusField"], [])
    sets = (
        ("ReadCurveWorld", children.get(frames["ReadCurveWorld"], []),
         "ReadCurveWorld: realize the source, capture native Radius multiplier, "
         "source-local to WORLD, reject invalid splines. Typed boundary outputs "
         "are geometry plus source inverse matrix and validity."),
        ("ResampleProfile", children.get(frames["ResampleProfile"], []),
         "ResampleProfile: world-length longitudinal sample count and the "
         "reference radius profile. Boundary outputs are base curves, position "
         "and radial resolution."),
        ("RadiusField", [name for name in detail if name not in DETAIL_SWEEP_NODES],
         "RadiusField: bounded source-frame noise and derived final WORLD radius "
         "attributes. Boundary outputs are curve geometry plus the radius field."),
        ("CircularSweep", [name for name in detail if name in DETAIL_SWEEP_NODES],
         "CircularSweep: unit circular profile, radius consumed exactly once by "
         "explicit scale, material and diagnostic centerline mesh. Boundary "
         "outputs are the three world-space geometries."),
        ("OutputToHost", children.get(frames["OutputToHost"], []),
         "OutputToHost: inverse host matrix, invalid-matrix guard and the four "
         "diagnostic geometry outputs in host space."),
    )
    return sets


def _surface_output_map(stage):
    return {
        "ReadCurveWorld": {
            ("Store Named Attribute.002", "Geometry"): "Geometry",
            ("Index", "Index"): "Index",
            ("Invert Matrix", "Matrix"): "Source Inverse Matrix",
            ("Invert Matrix", "Invertible"): "Source Invertible",
        },
        "ResampleProfile": {
            ("Set Curve Radius.001", "Curve"): "Base Curves",
            ("Position", "Position"): "Position",
            ("Math.004", "Value"): "Radial Resolution",
        },
        "RadiusField": {
            ("Store Named Attribute.011", "Geometry"): "Curves",
            ("Named Attribute.010", "Attribute"): "Radius",
        },
        "CircularSweep": {
            ("Set Material", "Geometry"): "Geometry",
            ("Set Curve Radius.002", "Curve"): "Surface Curves",
            ("Curve to Mesh.001", "Mesh"): "Debug Lines",
        },
        "OutputToHost": {
            ("Switch.001", "Output"): "Geometry",
            ("Switch.002", "Output"): "Base Curves",
            ("Switch.003", "Output"): "Surface Curves",
            ("Switch.004", "Output"): "Debug Lines",
        },
    }[stage]


def modularize_surface(source_tree):
    """Return a new native surface root split into five functional stages."""
    if source_tree.bl_idname != "GeometryNodeTree":
        raise TypeError("A native GeometryNodeTree is required")
    root = source_tree.copy()
    root.name = _unique_name(bpy.data.node_groups, "PCGP_Surface_Modular")
    root.use_fake_user = True
    root["pcgp_role"] = "surface-root"
    root["pcgp_stages"] = ("ReadCurveWorld,ResampleProfile,RadiusField,"
                           "CircularSweep,OutputToHost")

    for stage, nodes, description in _surface_stage_sets(root):
        selected = {name for name in nodes if root.nodes.get(name) is not None}
        if not selected:
            raise ValueError("Empty surface stage: " + stage)
        incoming, outgoing = _ordered_external_links(root, selected)
        cuts_in, cuts_out, action_in, action_out = _build_cuts(
            root, incoming, outgoing, _surface_output_map(stage), stage)
        group_name = _unique_name(bpy.data.node_groups, f"PCGP_Surface_{stage}")
        result = extract_stage(root, group_name, selected, cuts_in, cuts_out)
        group = result.tree
        group.is_modifier = False
        group.use_fake_user = True
        group.description = description
        group["pcgp_role"] = stage
        group["pcgp_stage"] = stage
        group["pcgp_recipe"] = "surface"
        _insert_stage(root, selected, group, action_in, action_out,
                      stage, role=stage)
    root.description = (
        "Modular surface root: ReadCurveWorld -> ResampleProfile -> RadiusField "
        "-> CircularSweep -> OutputToHost. Source-world matrix, native multiplier "
        "capture, reference profile and inverse host boundary preserved.")
    return root
