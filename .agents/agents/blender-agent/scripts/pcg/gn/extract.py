"""Extract a declared native GN stage without rebuilding node RNA by hand.

``NodeTree.copy`` preserves dynamic sockets, enum/zone state, custom properties,
datablock references and defaults.  This compiler then removes all nodes outside
the declared stage and replaces only explicitly described frontier links.  It
never saves a file, evaluates a business recipe, or modifies the source tree.

Socket references accept an identifier, an unambiguous socket name, or an index.
All interface names and frontier edges must be explicit; there is no inference
from labels or business node names.  Multi-input order is preserved using the
original ``multi_input_sort_id`` ordering, including interleaved internal links.
"""

from __future__ import annotations

from dataclasses import dataclass, field


_INHERIT = object()


@dataclass(frozen=True)
class SocketRef:
    node: str
    direction: str
    socket: str | int


@dataclass(frozen=True)
class InputCut:
    name: str
    socket_type: str
    source: SocketRef | None
    targets: tuple[SocketRef, ...]
    default: object = field(default=_INHERIT, repr=False)
    non_field: bool = False
    description: str = ""


@dataclass(frozen=True)
class OutputCut:
    name: str
    socket_type: str
    source: SocketRef
    description: str = ""


@dataclass
class ExtractionResult:
    tree: object
    nodes: dict
    boundaries: dict


def _ref(value):
    if isinstance(value, SocketRef):
        return value
    if isinstance(value, dict):
        return SocketRef(**value)
    raise TypeError("A socket descriptor must be SocketRef or an explicit dict")


def _cut(value, kind):
    if isinstance(value, kind):
        return value
    if not isinstance(value, dict):
        raise TypeError("A boundary must be a cut dataclass or dict")
    values = dict(value)
    values["source"] = _ref(values["source"]) if values.get("source") is not None else None
    if kind is InputCut:
        values["targets"] = tuple(_ref(target) for target in values["targets"])
    return kind(**values)


def resolve_socket(tree, reference):
    """Resolve a descriptor, rejecting ambiguous names and stale identifiers."""
    ref = _ref(reference)
    if ref.direction not in ("INPUT", "OUTPUT"):
        raise ValueError("Socket direction must be INPUT or OUTPUT")
    node = tree.nodes.get(ref.node)
    if node is None:
        raise ValueError("Unknown boundary node: " + ref.node)
    sockets = node.inputs if ref.direction == "INPUT" else node.outputs
    if isinstance(ref.socket, int) and not isinstance(ref.socket, bool):
        if ref.socket < 0 or ref.socket >= len(sockets):
            raise ValueError("Socket index out of range: " + repr(ref))
        return sockets[ref.socket]
    if not isinstance(ref.socket, str):
        raise TypeError("Socket must be an index or text identifier/name")
    matches = [socket for socket in sockets if socket.identifier == ref.socket]
    if not matches:
        matches = [socket for socket in sockets if socket.name == ref.socket]
    if len(matches) != 1:
        raise ValueError("Unknown or ambiguous socket: " + repr(ref))
    return matches[0]


def describe_socket(socket):
    sockets = socket.node.outputs if socket.is_output else socket.node.inputs
    return {"node": socket.node.name,
            "direction": "OUTPUT" if socket.is_output else "INPUT",
            "socket": socket.identifier,
            "index": next(index for index, item in enumerate(sockets) if item == socket),
            "name": socket.name, "socket_type": socket.bl_idname,
            "multi_input": bool(socket.is_multi_input)}


def _key(socket):
    return socket.node.name, bool(socket.is_output), socket.identifier


def _edge(link):
    return _key(link.from_socket), _key(link.to_socket)


def _ordered_links(socket):
    links = list(socket.links)
    return sorted(links, key=lambda item: item.multi_input_sort_id) if socket.is_multi_input else links


def _set_multi_order(socket, expected):
    """Restore ordering explicitly; creation order is not a Blender API promise."""
    if not socket.is_multi_input or len(expected) < 2:
        return
    for index, wanted in enumerate(expected):
        current = _ordered_links(socket)
        if current[index] != wanted:
            wanted.swap_multi_input_sort_id(current[index])
    if _ordered_links(socket) != expected:
        raise ValueError("Could not preserve multi-input link order: " + socket.node.name)


def _clone_socket(tree, socket):
    return resolve_socket(tree, SocketRef(socket.node.name,
                          "OUTPUT" if socket.is_output else "INPUT", socket.identifier))


def _value(socket):
    if not hasattr(socket, "default_value"):
        return _INHERIT
    value = socket.default_value
    if isinstance(value, (str, int, float, bool)) or value is None or hasattr(value, "bl_rna"):
        return value
    try:
        return tuple(value)
    except TypeError:
        return value


def extract_stage(source_tree, name, selected_nodes, inputs, outputs):
    """Return a native stage with every external link declared in its interface.

    ``InputCut.source`` is the outside output whose links are being cut.
    ``targets`` lists the precise retained input sockets.  ``source=None`` exposes
    a formerly unlinked constant/material input; its default is inherited unless
    explicitly supplied.  Such a target cannot already have links.

    ``OutputCut.source`` is a retained output socket.  One declared output covers
    all original outside consumers of that source.  Additional diagnostic output
    sockets may be declared even when the source had no outside consumers.

    Mixed internal/external multi-input links retain their original ordering.
    Field inputs remain field-capable unless ``non_field=True`` is requested.
    A new name is required.  Paired zone nodes must be selected together.
    """
    import bpy

    if source_tree.bl_idname != "GeometryNodeTree":
        raise TypeError("Only native GeometryNodeTree extraction is supported")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("A nonempty new tree name is required")
    if bpy.data.node_groups.get(name) is not None:
        raise ValueError("Refusing to replace node group: " + name)
    selected = set(selected_nodes)
    if not selected:
        raise ValueError("A stage must retain at least one functional node")
    missing = selected - set(source_tree.nodes.keys())
    if missing:
        raise ValueError("Unknown selected nodes: " + ", ".join(sorted(missing)))
    if not any(source_tree.nodes[node_name].bl_idname != "NodeFrame" for node_name in selected):
        raise ValueError("A stage must retain at least one functional node")
    for node_name in selected:
        node = source_tree.nodes[node_name]
        if node.bl_idname in ("NodeGroupInput", "NodeGroupOutput"):
            raise ValueError("Source group IO is replaced by the declared interface")
        paired = getattr(node, "paired_output", None)
        if paired is not None and paired.name not in selected:
            raise ValueError("A paired zone must be retained in full")
    for node in source_tree.nodes:
        paired = getattr(node, "paired_output", None)
        if paired is not None and paired.name in selected and node.name not in selected:
            raise ValueError("A paired zone must be retained in full")
    cuts_in = [_cut(value, InputCut) for value in inputs]
    cuts_out = [_cut(value, OutputCut) for value in outputs]
    for direction, cuts in (("INPUT", cuts_in), ("OUTPUT", cuts_out)):
        names = [cut.name for cut in cuts]
        if any(not isinstance(item, str) or not item for item in names) or len(names) != len(set(names)):
            raise ValueError("Interface names must be nonempty and unique: " + direction)
    if not cuts_out:
        raise ValueError("A stage must expose at least one output")

    incoming = {_edge(link): link for link in source_tree.links
                if link.to_node.name in selected and link.from_node.name not in selected}
    outgoing = {_key(link.from_socket) for link in source_tree.links
                if link.from_node.name in selected and link.to_node.name not in selected}
    declared_in, target_records, unlinked_targets = {}, {}, []
    boundary_in = []
    for index, cut in enumerate(cuts_in):
        if not cut.targets:
            raise ValueError("Every input boundary must have explicit targets")
        source = resolve_socket(source_tree, cut.source) if cut.source is not None else None
        if source is not None and (not source.is_output or source.node.name in selected):
            raise ValueError("An input cut source must be an outside output socket")
        targets = [resolve_socket(source_tree, ref) for ref in cut.targets]
        if source is None and cut.default is _INHERIT:
            values = [_value(target) for target in targets]
            if any(value != values[0] for value in values[1:]):
                raise ValueError("Unlinked input targets have different defaults; declare separate inputs")
        for target in targets:
            if target.is_output or target.node.name not in selected:
                raise ValueError("An input cut target must be a retained input socket")
            target_records[_key(target)] = target
            if source is None:
                if target.is_linked or any(_key(previous) == _key(target) for previous, _ in unlinked_targets):
                    raise ValueError("An unlinked input cut cannot overwrite existing links or cuts")
                unlinked_targets.append((target, index))
            else:
                key = _key(source), _key(target)
                if key not in incoming:
                    raise ValueError("Input cut does not correspond to an original frontier link")
                if key in declared_in:
                    raise ValueError("A frontier link cannot be declared twice")
                declared_in[key] = index
        boundary_in.append({"name": cut.name, "socket_type": cut.socket_type,
                            "non_field": cut.non_field,
                            "source": describe_socket(source) if source is not None else None,
                            "targets": [describe_socket(target) for target in targets]})
    undeclared = set(incoming) - set(declared_in)
    if undeclared:
        raise ValueError("Undeclared incoming frontier links: " + repr(sorted(undeclared)))
    boundary_out, output_sources = [], set()
    for cut in cuts_out:
        source = resolve_socket(source_tree, cut.source)
        if not source.is_output or source.node.name not in selected:
            raise ValueError("Output cut source must be a retained output socket")
        output_sources.add(_key(source))
        boundary_out.append({"name": cut.name, "socket_type": cut.socket_type,
                             "source": describe_socket(source)})
    if outgoing - output_sources:
        raise ValueError("Undeclared outgoing frontier sockets: " + repr(sorted(outgoing - output_sources)))

    # Snapshot full affected input order before deleting any original node.
    link_orders = {key: _ordered_links(target) for key, target in target_records.items() if target.is_linked}
    result_tree = source_tree.copy()
    result_tree.name = name
    try:
        for node in list(result_tree.nodes):
            if node.name not in selected:
                result_tree.nodes.remove(node)
        result_tree.interface.clear()
        for direction, cuts in (("INPUT", cuts_in), ("OUTPUT", cuts_out)):
            for cut in cuts:
                interface = result_tree.interface.new_socket(
                    name=cut.name, in_out=direction, socket_type=cut.socket_type)
                interface.description = cut.description
                if direction == "INPUT":
                    if hasattr(interface, "force_non_field"):
                        interface.force_non_field = cut.non_field
                    elif cut.non_field:
                        raise ValueError("This interface socket cannot declare non-field input")
                    default = cut.default
                    if default is _INHERIT:
                        source = resolve_socket(source_tree, cut.source) if cut.source is not None else None
                        default = _value(source) if source is not None else _value(resolve_socket(source_tree, cut.targets[0]))
                    if default is not _INHERIT:
                        if not hasattr(interface, "default_value"):
                            if default is not None:
                                raise ValueError("A default was supplied to a socket without default_value")
                        else:
                            interface.default_value = default
        group_in = result_tree.nodes.new("NodeGroupInput")
        group_in.name = "Stage Inputs"
        group_out = result_tree.nodes.new("NodeGroupOutput")
        group_out.name = "Stage Outputs"
        group_out.is_active_output = True
        for key, original_links in link_orders.items():
            target = _clone_socket(result_tree, target_records[key])
            for link in list(target.links):
                result_tree.links.remove(link)
            restored = []
            for link in original_links:
                edge = _edge(link)
                source = group_in.outputs[declared_in[edge]] if edge in declared_in else _clone_socket(result_tree, link.from_socket)
                restored.append(result_tree.links.new(source, target))
            _set_multi_order(target, restored)
        for target, index in unlinked_targets:
            result_tree.links.new(group_in.outputs[index], _clone_socket(result_tree, target))
        for index, cut in enumerate(cuts_out):
            result_tree.links.new(_clone_socket(result_tree, resolve_socket(source_tree, cut.source)), group_out.inputs[index])
        functional_nodes = [node for node in result_tree.nodes if node.name in selected and node.bl_idname != "NodeFrame"]
        group_in.location = (min(node.location.x for node in functional_nodes) - 300, 0)
        group_out.location = (max(node.location.x for node in functional_nodes) + 350, 0)
        result_tree.description = "Native stage extracted from " + source_tree.name + "; explicit frontier interface."
        result_tree["pcg_core_extraction_version"] = 1
        result_tree["pcg_core_extraction_source"] = source_tree.name
        nodes = {node_name: result_tree.nodes[node_name] for node_name in sorted(selected)}
        return ExtractionResult(result_tree, nodes, {"inputs": boundary_in, "outputs": boundary_out,
                                "selected_nodes": sorted(selected),
                                "internal_links": sum(link.from_node.name in selected and link.to_node.name in selected
                                                      for link in result_tree.links),
                                "multi_input_orders": [
                                    {"target": describe_socket(_clone_socket(result_tree, target_records[key])),
                                     "original": [describe_socket(link.from_socket) for link in links],
                                     "extracted": [describe_socket(link.from_socket) for link in _ordered_links(_clone_socket(result_tree, target_records[key]))]}
                                    for key, links in link_orders.items() if target_records[key].is_multi_input]})
    except Exception:
        bpy.data.node_groups.remove(result_tree)
        raise
