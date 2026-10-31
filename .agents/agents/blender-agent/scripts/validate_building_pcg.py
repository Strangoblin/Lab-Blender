"""Read-only background verification of the independent building PCG test file.

Run in a NEW Blender process after the builder has saved the target, for example:
    blender --background Data/261006-PCG/261006-PCG.blend --python-exit-code 1 \
        --python .agents/agents/blender-agent/scripts/validate_building_pcg.py \
        -- --report Data/261006-PCG/reports/261006-PCG.modular.legacy-base.validation.json

Parameter probes change the loaded copy only and restore modifier values. This
script never saves the blend file and never connects to an interactive instance.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import struct
import sys
import traceback

import bmesh
import bpy


GROUP_NAME = "PCG_Building"
MODIFIER_NAME = "PCG Building"
OBJECT_STYLES = {
    "PCG_Skyscraper": 0,
    "PCG_Urban": 1,
    "PCG_Cabin": 2,
}
INPUT_TYPES = {
    "Style": "NodeSocketInt",
    "Width Bays": "NodeSocketInt",
    "Depth Bays": "NodeSocketInt",
    "Floors": "NodeSocketInt",
    "Bay Width": "NodeSocketFloat",
    "Floor Height": "NodeSocketFloat",
    "Roof Height": "NodeSocketFloat",
    "Seed": "NodeSocketInt",
    "Window Probability": "NodeSocketFloat",
}


def project_root():
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "AGENTS.md").is_file() and (candidate / ".agents").is_dir():
            return candidate
    raise RuntimeError("Cannot locate the Lab-B project root from this script")


def parse_args():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="Data/261006-PCG/261006-PCG.blend")
    parser.add_argument("--report", required=True, help="Path for the JSON verification report")
    return parser.parse_args(args)


def resolve_project_path(value):
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = project_root() / path
    return path.resolve()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def audit_node_trees(root):
    visited = set()
    summaries = []
    invalid = []
    undefined = []
    missing_groups = []
    merge_count = 0
    pending = [root]
    while pending:
        tree = pending.pop()
        key = tree.as_pointer()
        if key in visited:
            continue
        visited.add(key)
        summaries.append({"name": tree.name, "nodes": len(tree.nodes), "links": len(tree.links)})
        for link in tree.links:
            if not link.is_valid:
                invalid.append({
                    "tree": tree.name,
                    "from": f"{link.from_node.name}.{link.from_socket.name}",
                    "to": f"{link.to_node.name}.{link.to_socket.name}",
                })
        for node in tree.nodes:
            if node.bl_idname == "GeometryNodeMergeByDistance":
                merge_count += 1
            if node.bl_idname == "NodeUndefined" or node.type == "UNDEFINED":
                undefined.append({"tree": tree.name, "node": node.name})
            if node.type == "GROUP":
                if node.node_tree is None:
                    missing_groups.append({"tree": tree.name, "node": node.name})
                else:
                    pending.append(node.node_tree)
    result = {
        "trees": summaries,
        "invalid_links": invalid,
        "undefined_nodes": undefined,
        "missing_node_groups": missing_groups,
        "merge_by_distance_nodes": merge_count,
    }
    errors = []
    if invalid:
        errors.append("Node graph has invalid links")
    if undefined:
        errors.append("Node graph has undefined nodes")
    if missing_groups:
        errors.append("Node graph has missing nested node groups")
    if merge_count == 0:
        errors.append("Node graph has no Merge by Distance finishing node")
    return result, errors


def interface_sockets(group):
    result = {}
    for item in group.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT":
            require(item.name not in result, f"Duplicate input socket: {item.name}")
            result[item.name] = item
    return result


def typed_modifier_input(modifier, socket):
    """Blender 5.2 moved modifier socket values from ID properties to RNA."""
    if hasattr(modifier, "properties") and hasattr(modifier.properties, "inputs"):
        return getattr(modifier.properties.inputs, socket.identifier)
    return None


def modifier_value(modifier, socket):
    typed = typed_modifier_input(modifier, socket)
    return typed.value if typed is not None else modifier.get(socket.identifier, socket.default_value)


def set_modifier_value(modifier, socket, value):
    typed = typed_modifier_input(modifier, socket)
    if typed is not None:
        typed.value = value
    else:
        modifier[socket.identifier] = value


def modifier_uses_attribute(modifier, socket):
    typed = typed_modifier_input(modifier, socket)
    if typed is not None:
        return typed.type == "ATTRIBUTE"
    return bool(modifier.get(f"{socket.identifier}_use_attribute", False))


def refresh(obj):
    obj.update_tag(refresh={"OBJECT", "DATA"})
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    graph.update()
    return graph


def mesh_hash(mesh):
    digest = hashlib.sha256()
    digest.update(struct.pack("<QQ", len(mesh.vertices), len(mesh.polygons)))
    for vertex in mesh.vertices:
        digest.update(struct.pack("<3d", *vertex.co))
    for polygon in mesh.polygons:
        digest.update(struct.pack("<II", len(polygon.vertices), polygon.material_index))
        for index in polygon.vertices:
            digest.update(struct.pack("<I", index))
    return digest.hexdigest()


def component_sizes(bm):
    remaining = set(bm.verts)
    sizes = []
    while remaining:
        start = remaining.pop()
        stack = [start]
        count = 0
        while stack:
            vertex = stack.pop()
            count += 1
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in remaining:
                    remaining.remove(other)
                    stack.append(other)
        sizes.append(count)
    return sorted(sizes, reverse=True)


def audit_mesh(obj):
    graph = refresh(obj)
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    require(mesh is not None, f"{obj.name}: evaluated output is not a mesh")
    bm = None
    try:
        errors = []
        vertices = len(mesh.vertices)
        edges = len(mesh.edges)
        faces = len(mesh.polygons)
        result = {
            "vertices": vertices,
            "edges": edges,
            "faces": faces,
            "sha256": mesh_hash(mesh),
            "material_face_counts": dict(Counter(str(p.material_index) for p in mesh.polygons)),
        }
        material_names = []
        for polygon in mesh.polygons:
            material = (mesh.materials[polygon.material_index]
                        if polygon.material_index < len(mesh.materials) else None)
            material_names.append(material.name if material is not None else "<unset>")
        result["material_name_face_counts"] = dict(Counter(material_names))
        if "<unset>" in material_names:
            errors.append("Mesh has faces without a valid material slot")
        if vertices == 0 or edges == 0 or faces == 0:
            result["errors"] = ["Evaluated mesh is empty"]
            return result
        if any(not math.isfinite(float(c)) for v in mesh.vertices for c in v.co):
            errors.append("Mesh has nonfinite vertex coordinates")
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        components = component_sizes(bm)
        face_use = Counter(len(edge.link_faces) for edge in bm.edges)
        nonmanifold_edges = [edge.index for edge in bm.edges if not edge.is_manifold]
        noncontiguous_edges = [edge.index for edge in bm.edges if not edge.is_contiguous]
        nonmanifold_vertices = [vertex.index for vertex in bm.verts if not vertex.is_manifold]
        edge_lengths = [edge.calc_length() for edge in bm.edges]
        face_areas = [face.calc_area() for face in bm.faces]
        degenerate_edges = [edge.index for edge, length in zip(bm.edges, edge_lengths)
                            if not math.isfinite(length) or length <= 1e-7]
        degenerate_faces = [face.index for face, area in zip(bm.faces, face_areas)
                            if not math.isfinite(area) or area <= 1e-9]
        vertex_sets = Counter(tuple(sorted(p.vertices)) for p in mesh.polygons)
        duplicate_face_count = sum(count - 1 for count in vertex_sets.values() if count > 1)
        volume = bm.calc_volume(signed=True)
        mins = [min(float(vertex.co[i]) for vertex in mesh.vertices) for i in range(3)]
        maxs = [max(float(vertex.co[i]) for vertex in mesh.vertices) for i in range(3)]
        result.update({
            "connected_components": len(components),
            "component_sizes": components,
            "edge_face_use_histogram": {str(k): v for k, v in sorted(face_use.items())},
            "nonmanifold_edges": len(nonmanifold_edges),
            "nonmanifold_edge_examples": nonmanifold_edges[:12],
            "noncontiguous_edges": len(noncontiguous_edges),
            "noncontiguous_edge_examples": noncontiguous_edges[:12],
            "nonmanifold_vertices": len(nonmanifold_vertices),
            "nonmanifold_vertex_examples": nonmanifold_vertices[:12],
            "degenerate_edges": len(degenerate_edges),
            "degenerate_faces": len(degenerate_faces),
            "duplicate_faces": duplicate_face_count,
            "minimum_edge_length": min(edge_lengths),
            "minimum_face_area": min(face_areas),
            "signed_volume": volume,
            "bounds_min": mins,
            "bounds_max": maxs,
            "euler_characteristic": vertices - edges + faces,
        })
        if len(components) != 1:
            errors.append(f"Expected one connected shell; found {len(components)} components")
        if set(face_use) != {2}:
            errors.append(f"Every edge must have exactly two faces: {dict(face_use)}")
        if nonmanifold_edges or nonmanifold_vertices:
            errors.append("Shell is not manifold")
        if noncontiguous_edges:
            errors.append("Adjacent faces have inconsistent winding")
        if degenerate_edges or degenerate_faces:
            errors.append("Mesh has zero length edges or zero area faces")
        if duplicate_face_count:
            errors.append("Mesh has faces with identical vertex sets")
        if not math.isfinite(volume) or volume <= 1e-9:
            errors.append("Shell volume must be finite and positive")
        result["errors"] = errors
        return result
    finally:
        if bm is not None:
            bm.free()
        evaluated.to_mesh_clear()


def validate_object(obj, modifier, sockets, expected_style):
    originals = {name: modifier_value(modifier, socket) for name, socket in sockets.items()
                 if name in INPUT_TYPES}
    original_presence = {
        socket.identifier: None if typed_modifier_input(modifier, socket) is not None
        else socket.identifier in modifier
        for name, socket in sockets.items() if name in INPUT_TYPES
    }
    require(int(originals["Style"]) == expected_style,
            f"{obj.name}: expected Style {expected_style}, found {originals['Style']}")
    cases = []
    result = {"object": obj.name, "defaults": originals, "cases": cases, "errors": []}

    def set_parameters(overrides):
        for name, value in {**originals, **overrides}.items():
            socket = sockets[name]
            set_modifier_value(modifier, socket, value)
            require(not modifier_uses_attribute(modifier, socket),
                    f"{obj.name}: {name} must use a constant modifier input")

    def run_case(name, overrides):
        set_parameters(overrides)
        metrics = audit_mesh(obj)
        parameters = {**originals, **overrides}
        counts = metrics.get("material_name_face_counts", {})
        entrance_faces = counts.get("PCG_Entrance", 0)
        glass_faces = counts.get("PCG_Glass_Sealed", 0)
        if entrance_faces != 1:
            metrics["errors"].append(f"Expected exactly one entrance face; found {entrance_faces}")
        probability = float(parameters["Window Probability"])
        if probability <= 0.0 and glass_faces != 0:
            metrics["errors"].append(f"Window Probability 0 must produce no glass faces; found {glass_faces}")
        if probability >= 1.0:
            x_segments = int(parameters["Width Bays"]) * (2 if expected_style == 2 else 1)
            wall_tiles = 2 * (x_segments + int(parameters["Depth Bays"])) * int(parameters["Floors"])
            expected_glass_faces = wall_tiles - 1
            if glass_faces != expected_glass_faces:
                metrics["errors"].append(
                    f"Window Probability 1 must produce {expected_glass_faces} glass faces "
                    f"after entrance selection; found {glass_faces}")
        ridge_cases = {
            "odd_width_cabin_ridge",
            "tiny_roof_rise_flattened",
            "minimum_effective_roof_rise_max_width",
        }
        if expected_style == 2 and name in ridge_cases:
            requested_rise = float(parameters["Roof Height"])
            effective_rise = requested_rise if requested_rise > 0.01 else 0.0
            expected_z = int(parameters["Floors"]) * float(parameters["Floor Height"]) \
                + effective_rise
            actual_z = metrics.get("bounds_max", [None, None, None])[2]
            if actual_z is None or not math.isclose(actual_z, expected_z, rel_tol=1e-6, abs_tol=1e-6):
                metrics["errors"].append(f"Expected cabin ridge z {expected_z}; found {actual_z}")
            metrics["expected_ridge_z"] = expected_z
            metrics["effective_roof_rise"] = effective_rise
        cases.append({"name": name, "overrides": overrides, **metrics})
        result["errors"].extend(f"{name}: {error}" for error in metrics["errors"])
        return metrics

    try:
        baseline = run_case("defaults", {})
        small = {"Width Bays": 1, "Depth Bays": 1, "Floors": 1, "Window Probability": 0.0}
        if expected_style == 2:
            small["Roof Height"] = 0.0
        run_case("minimum_grid_no_windows" + ("_flat_roof" if expected_style == 2 else ""), small)
        varied = {"Width Bays": 2, "Depth Bays": 1, "Floors": 3, "Window Probability": 1.0}
        if expected_style == 2:
            varied["Roof Height"] = max(float(originals["Roof Height"]) * 2,
                                         float(originals["Bay Width"]))
        run_case("three_floors_all_windows" + ("_high_roof" if expected_style == 2 else ""), varied)
        if expected_style == 2:
            run_case("odd_width_cabin_ridge", {
                "Width Bays": 3,
                "Depth Bays": 2,
                "Floors": 1,
                "Roof Height": max(float(originals["Roof Height"]), float(originals["Bay Width"])),
            })
            run_case("tiny_roof_rise_flattened", {
                "Width Bays": 3,
                "Depth Bays": 2,
                "Floors": 1,
                "Roof Height": 0.00009,
            })
            run_case("minimum_effective_roof_rise_max_width", {
                "Width Bays": 24,
                "Depth Bays": 1,
                "Floors": 1,
                "Bay Width": 6.0,
                "Floor Height": 6.0,
                "Roof Height": 0.0101,
            })
        seed_overrides = {"Seed": int(originals["Seed"]) + 17}
        seeded = run_case("alternate_seed", seed_overrides)
        repeated = run_case("alternate_seed_repeated", seed_overrides)
        seed_repeatable = seeded["sha256"] == repeated["sha256"]
        restored = run_case("original_parameters_restored", {})
        restore_repeatable = baseline["sha256"] == restored["sha256"]
        result["determinism"] = {
            "alternate_seed_repeatable": seed_repeatable,
            "original_parameters_repeatable": restore_repeatable,
            "alternate_seed_changes_mesh_or_materials": seeded["sha256"] != baseline["sha256"],
        }
        if not seed_repeatable:
            result["errors"].append("Repeated alternate seed changed coordinates, faces or material indices")
        if not restore_repeatable:
            result["errors"].append("Restoring original parameters failed to reproduce the original mesh")
        # Some Blender versions expose a string error on the modifier. Mesh and
        # link validation above remains authoritative when this API is absent.
        for property_name in ("error", "execution_error"):
            message = getattr(modifier, property_name, None)
            if isinstance(message, str) and message.strip():
                result["errors"].append(f"Modifier {property_name}: {message}")
        result["node_warnings"] = []
        for warning in getattr(modifier, "node_warnings", []):
            message = getattr(warning, "message", "")
            if message:
                result["node_warnings"].append(message)
                result["errors"].append(f"Modifier node warning: {message}")
        return result
    finally:
        for name, value in originals.items():
            key = sockets[name].identifier
            if original_presence[key] is None or original_presence[key]:
                set_modifier_value(modifier, sockets[name], value)
            elif key in modifier:
                del modifier[key]
        refresh(obj)


def validate(report, target):
    loaded = Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
    report["loaded_file"] = str(loaded) if loaded else None
    report["expected_file"] = str(target)
    require(loaded == target, f"Wrong loaded file: {loaded}; expected {target}")
    require(target.is_file(), f"Target file does not exist: {target}")
    report["file_size_bytes"] = target.stat().st_size
    group = bpy.data.node_groups.get(GROUP_NAME)
    require(group is not None, f"Missing geometry node group {GROUP_NAME}")
    require(group.bl_idname == "GeometryNodeTree", f"{GROUP_NAME} must be a GeometryNodeTree")
    sockets = interface_sockets(group)
    report["interface"] = [{
        "name": item.name,
        "identifier": item.identifier,
        "in_out": item.in_out,
        "socket_type": item.socket_type,
    } for item in group.interface.items_tree if item.item_type == "SOCKET"]
    for name, socket_type in INPUT_TYPES.items():
        require(name in sockets, f"Missing input {name}")
        require(sockets[name].socket_type == socket_type,
                f"Wrong socket type for {name}: {sockets[name].socket_type}")
    require(any(item.item_type == "SOCKET" and item.in_out == "OUTPUT"
                and item.socket_type == "NodeSocketGeometry"
                for item in group.interface.items_tree), "Missing geometry output")
    report["node_graph"], graph_errors = audit_node_trees(group)
    report["errors"].extend(graph_errors)
    report["objects"] = []
    for name, style in OBJECT_STYLES.items():
        obj = bpy.data.objects.get(name)
        require(obj is not None and obj.type == "MESH", f"Missing mesh object {name}")
        require(obj.name in bpy.context.view_layer.objects, f"{name} is not in the active view layer")
        modifier = obj.modifiers.get(MODIFIER_NAME)
        require(modifier is not None and modifier.type == "NODES", f"{name}: missing GN modifier")
        require(modifier.node_group == group, f"{name}: modifier does not use the shared {GROUP_NAME}")
        require(modifier.show_viewport and modifier.show_render, f"{name}: GN modifier is disabled")
        result = validate_object(obj, modifier, sockets, style)
        report["objects"].append(result)
        report["errors"].extend(f"{name}: {error}" for error in result["errors"])


def main():
    args = parse_args()
    report_path = resolve_project_path(args.report)
    target = resolve_project_path(args.target)
    require(report_path != target, "The report path must not overwrite the blend file")
    report = {
        "passed": False,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "blender_version": bpy.app.version_string,
        "read_only_blend_file": True,
        "errors": [],
    }
    failure = None
    try:
        validate(report, target)
    except Exception as exc:
        failure = exc
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()
    report["passed"] = not report["errors"]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "report": str(report_path),
                      "errors": report["errors"]}, ensure_ascii=False))
    if failure is not None:
        raise RuntimeError(f"Building PCG verification failed; see {report_path}") from failure
    require(report["passed"], f"Building PCG verification failed; see {report_path}")


if __name__ == "__main__":
    main()
