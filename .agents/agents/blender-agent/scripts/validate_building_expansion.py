"""Read-only verification of the regional building PCG expansion.

Run in a NEW background Blender process after the expansion has been saved::

    blender --background Data/261006-PCG/261006-PCG.blend --python-exit-code 1 \
        --python .agents/agents/blender-agent/scripts/validate_building_expansion.py \
        -- --report Data/261006-PCG/reports/261006-PCG.modular.legacy-expansion.validation.json

Parameter probes and output routing only alter the loaded process. This script
never saves the blend file. The original baseline verifier remains independent.
"""

import argparse
from collections import Counter
from contextlib import contextmanager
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
from mathutils import Vector


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from validate_building_pcg import (  # noqa: E402
    audit_node_trees,
    interface_sockets,
    mesh_hash,
    modifier_uses_attribute,
    modifier_value,
    project_root,
    refresh,
    require,
    resolve_project_path,
    set_modifier_value,
)


GROUP_NAME = "PCG_Building_Architecture"
SCENE_NAME = "PCG_Architecture_Lab"
BASELINE_SCENE_NAME = "PCG_Test_Lab"
OBJECT_PROFILES = {
    "PCG_BR_Tower": (0, 0),
    "PCG_EA_Tower": (0, 1),
    "PCG_BR_Urban": (1, 0),
    "PCG_EA_Urban": (1, 1),
    "PCG_BR_Cottage": (2, 0),
    "PCG_EA_Cottage": (2, 1),
}
INPUT_TYPES = {
    "Style": "NodeSocketInt",
    "Region": "NodeSocketInt",
    "Width Bays": "NodeSocketInt",
    "Depth Bays": "NodeSocketInt",
    "Floors": "NodeSocketInt",
    "Bay Width": "NodeSocketFloat",
    "Floor Height": "NodeSocketFloat",
    "Roof Height": "NodeSocketFloat",
    "Seed": "NodeSocketInt",
    "Window Probability": "NodeSocketFloat",
    "Roof Equipment": "NodeSocketBool",
    "Roof Access": "NodeSocketBool",
    "Drainage": "NodeSocketBool",
    "Entry Detail": "NodeSocketBool",
    "Roof Trim": "NodeSocketBool",
    "Exterior Stairs": "NodeSocketBool",
    "Bay Windows": "NodeSocketBool",
    "Attic Window": "NodeSocketBool",
}
OPTIONAL_FEATURE_TYPES = {}
ATTACHMENT_TOGGLES = {"Roof Equipment", "Drainage", "Entry Detail", "Roof Trim"}


def parse_args():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="Data/261006-PCG/261006-PCG.blend")
    parser.add_argument("--report", required=True)
    parser.add_argument("--catalog", help="Optional external JSON catalog to compare with embedded catalog")
    return parser.parse_args(args)


def output_sockets(group):
    result = {}
    for item in group.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "OUTPUT":
            require(item.name not in result, f"Duplicate output socket: {item.name}")
            result[item.name] = item
    return result


class OutputRouter:
    """Reroute the first geometry output on copied node trees, only in memory."""

    def __init__(self, group):
        self.group = group
        self.trees = {"Geometry": group}
        self.sockets = {"Geometry": interface_sockets(group)}
        outputs = output_sockets(group)
        for name in ("Geometry", "Shell", "Details"):
            require(name in outputs, f"Missing geometry output {name}")
            require(outputs[name].socket_type == "NodeSocketGeometry", f"{name} must be geometry")
        first = next(item for item in group.interface.items_tree
                     if item.item_type == "SOCKET" and item.in_out == "OUTPUT")
        require(first.name == "Geometry", "Geometry must be the first output used by GN modifiers")
        for name in ("Shell", "Details"):
            tree = group.copy()
            tree.name = f"__PCG_VALIDATE_{name}"
            active = [node for node in tree.nodes if node.bl_idname == "NodeGroupOutput"
                      and node.is_active_output]
            require(len(active) == 1, f"{GROUP_NAME} needs exactly one active Group Output")
            node = active[0]
            source_links = list(node.inputs[name].links)
            require(len(source_links) == 1, f"{name} output must be connected")
            source = source_links[0].from_socket
            for link in list(node.inputs["Geometry"].links):
                tree.links.remove(link)
            tree.links.new(source, node.inputs["Geometry"])
            self.trees[name] = tree
            self.sockets[name] = interface_sockets(tree)

    @contextmanager
    def use(self, obj, modifier, output_name, parameters):
        original_group = modifier.node_group
        original_sockets = interface_sockets(original_group)
        original_values = {name: modifier_value(modifier, socket)
                           for name, socket in original_sockets.items()
                           if name in parameters}
        try:
            modifier.node_group = self.trees[output_name]
            for name, value in parameters.items():
                set_modifier_value(modifier, self.sockets[output_name][name], value)
            refresh(obj)
            yield
        finally:
            modifier.node_group = original_group
            for name, value in original_values.items():
                set_modifier_value(modifier, original_sockets[name], value)
            refresh(obj)

    def close(self):
        for name, tree in self.trees.items():
            if name != "Geometry":
                bpy.data.node_groups.remove(tree)


def connected_components(bm):
    remaining = set(bm.verts)
    result = []
    while remaining:
        start = remaining.pop()
        stack = [start]
        vertices = {start}
        while stack:
            vertex = stack.pop()
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in remaining:
                    remaining.remove(other)
                    vertices.add(other)
                    stack.append(other)
        faces = {face for vertex in vertices for face in vertex.link_faces}
        edges = {edge for vertex in vertices for edge in vertex.link_edges}
        result.append((vertices, edges, faces))
    return sorted(result, key=lambda item: (-len(item[0]), min(v.index for v in item[0])))


def component_volume(vertices, faces):
    # A local origin prevents large tower coordinates from amplifying rounding.
    origin = sum((vertex.co for vertex in vertices), Vector()) / len(vertices)
    value = 0.0
    for face in faces:
        coordinates = [loop.vert.co - origin for loop in face.loops]
        first = coordinates[0]
        for index in range(1, len(coordinates) - 1):
            value += first.dot(coordinates[index].cross(coordinates[index + 1])) / 6.0
    return value


def selected_material_hash(mesh, tokens=("Glass", "Entrance", "Window")):
    """Hash only opening face shape/material, independent of detail ordering."""
    records = []
    for polygon in mesh.polygons:
        material = (mesh.materials[polygon.material_index]
                    if polygon.material_index < len(mesh.materials) else None)
        name = material.name if material is not None else "<unset>"
        if any(token.lower() in name.lower() for token in tokens):
            coordinates = sorted(tuple(round(float(c), 6) for c in mesh.vertices[i].co)
                                 for i in polygon.vertices)
            records.append((name, coordinates))
    digest = hashlib.sha256(json.dumps(sorted(records), separators=(",", ":")).encode("utf-8"))
    return {"sha256": digest.hexdigest(), "face_count": len(records)}


def audit_mesh(obj, role):
    graph = refresh(obj)
    evaluated = obj.evaluated_get(graph)
    mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=graph)
    require(mesh is not None, f"{obj.name}: {role} evaluated output is not a mesh")
    bm = None
    try:
        errors = []
        result = {
            "vertices": len(mesh.vertices),
            "edges": len(mesh.edges),
            "faces": len(mesh.polygons),
            "sha256": mesh_hash(mesh),
            "opening_faces": selected_material_hash(mesh),
            "errors": errors,
        }
        if not mesh.vertices:
            result["connected_components"] = 0
            result["components"] = []
            if role != "Details":
                errors.append(f"{role} output is empty")
            return result
        material_names = []
        for polygon in mesh.polygons:
            material = (mesh.materials[polygon.material_index]
                        if polygon.material_index < len(mesh.materials) else None)
            material_names.append(material.name if material is not None else "<unset>")
        result["material_name_face_counts"] = dict(Counter(material_names))
        result["entrance_faces"] = []
        for polygon, name in zip(mesh.polygons, material_names):
            if name != "PCGA_Entrance":
                continue
            coordinates = [mesh.vertices[index].co for index in polygon.vertices]
            result["entrance_faces"].append({
                "face": polygon.index,
                "center": list(polygon.center),
                "normal": list(polygon.normal),
                "bounds_min": [min(float(co[axis]) for co in coordinates) for axis in range(3)],
                "bounds_max": [max(float(co[axis]) for co in coordinates) for axis in range(3)],
            })
        if "<unset>" in material_names:
            errors.append("Faces have missing material slots")
        role_attribute = mesh.attributes.get("pcg_role")
        if role_attribute is None or role_attribute.domain != "FACE" or role_attribute.data_type != "INT":
            errors.append("Missing integer FACE attribute pcg_role")
        else:
            role_counts = Counter(int(value.value) for value in role_attribute.data)
            result["role_face_counts"] = {str(key): value for key, value in role_counts.items()}
            expected_roles = {"Shell": {1}, "Details": {2}, "Geometry": {1, 2}}[role]
            if not set(role_counts).issubset(expected_roles):
                errors.append(f"Unexpected pcg_role values for {role}: {dict(role_counts)}")
        if any(not math.isfinite(float(c)) for vertex in mesh.vertices for c in vertex.co):
            errors.append("Mesh has nonfinite coordinates")
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.faces.ensure_lookup_table()
        components = connected_components(bm)
        result["connected_components"] = len(components)
        result["components"] = []
        if role == "Shell" and len(components) != 1:
            errors.append(f"Expected one connected shell; found {len(components)}")
        for index, (vertices, edges, faces) in enumerate(components):
            volume = component_volume(vertices, faces)
            component = {
                "id": index,
                "vertices": len(vertices),
                "edges": len(edges),
                "faces": len(faces),
                "signed_volume": volume,
                "bounds_min": [min(float(v.co[axis]) for v in vertices) for axis in range(3)],
                "bounds_max": [max(float(v.co[axis]) for v in vertices) for axis in range(3)],
                "euler_characteristic": len(vertices) - len(edges) + len(faces),
                "nonmanifold_edges": sum(not edge.is_manifold for edge in edges),
                "noncontiguous_edges": sum(not edge.is_contiguous for edge in edges),
                "nonmanifold_vertices": sum(not vertex.is_manifold for vertex in vertices),
            }
            result["components"].append(component)
            if not math.isfinite(volume) or volume <= 1e-9:
                errors.append(f"Component {index} must have finite positive volume; found {volume}")
            if component["nonmanifold_edges"] or component["nonmanifold_vertices"]:
                errors.append(f"Component {index} is not a closed manifold")
            if component["noncontiguous_edges"]:
                errors.append(f"Component {index} has inconsistent winding")
        result["bounds_min"] = [min(float(v.co[axis]) for v in bm.verts) for axis in range(3)]
        result["bounds_max"] = [max(float(v.co[axis]) for v in bm.verts) for axis in range(3)]
        result["signed_volume"] = sum(item["signed_volume"] for item in result["components"])
        edge_lengths = [edge.calc_length() for edge in bm.edges]
        face_areas = [face.calc_area() for face in bm.faces]
        result["degenerate_edges"] = sum(not math.isfinite(v) or v <= 1e-7 for v in edge_lengths)
        result["degenerate_faces"] = sum(not math.isfinite(v) or v <= 1e-9 for v in face_areas)
        result["minimum_edge_length"] = min(edge_lengths) if edge_lengths else None
        result["minimum_face_area"] = min(face_areas) if face_areas else None
        duplicate_sets = Counter(tuple(sorted(face.vertices)) for face in mesh.polygons)
        result["duplicate_faces"] = sum(count - 1 for count in duplicate_sets.values() if count > 1)
        if result["degenerate_edges"] or result["degenerate_faces"]:
            errors.append("Mesh has zero-length edges or zero-area faces")
        if result["duplicate_faces"]:
            errors.append("Mesh has duplicate faces with the same vertex indices")
        result["attribute_schema"] = [{"name": item.name, "domain": item.domain,
                                       "data_type": item.data_type} for item in mesh.attributes]
        return result
    finally:
        if bm is not None:
            bm.free()
        evaluated.to_mesh_clear()


def node_warnings(modifier):
    messages = []
    for name in ("error", "execution_error"):
        value = getattr(modifier, name, None)
        if isinstance(value, str) and value.strip():
            messages.append(f"{name}: {value}")
    for warning in getattr(modifier, "node_warnings", []):
        message = getattr(warning, "message", "")
        if message:
            messages.append(message)
    return messages


def audit_door_roles(shell, parameters):
    """Verify the published primary-entry and circulation-door contract."""
    errors = []
    doors = shell.get("entrance_faces", [])
    primary = [face for face in doors if face["normal"][1] < -.99]
    exits = [face for face in doors if face["normal"][0] > .99]
    unexpected = [face for face in doors if face not in primary and face not in exits]
    floors = int(parameters["Floors"])
    height = float(parameters["Floor Height"])
    bay = float(parameters["Bay Width"])
    depth = int(parameters["Depth Bays"]) * bay
    # Physical capacity is a published recipe constraint, not an assumption
    # that toggling Exterior Stairs can force an assembly onto a tiny facade.
    half_flight_run = math.ceil(height / .36) * .28
    has_stairs = (int(parameters["Style"]) == 1 and bool(parameters.get("Exterior Stairs", False))
                  and floors >= 2 and depth > half_flight_run + bay + 2.0)
    expected_exits = floors - 1 if has_stairs else 0
    if len(primary) != 1:
        errors.append(f"Expected one front primary-entry panel; found {len(primary)}")
    if len(exits) != expected_exits:
        errors.append(f"Expected {expected_exits} matching stair-exit panels; found {len(exits)}")
    if unexpected:
        errors.append(f"Entrance material appears on {len(unexpected)} undeclared side/rear door panels")
    if primary and not 0 <= primary[0]["center"][2] < height:
        errors.append("Primary entry is not on the ground storey")
    if primary:
        segments = int(parameters["Width Bays"]) * (2 if int(parameters["Style"]) == 2 else 1)
        tile = bay * (.5 if int(parameters["Style"]) == 2 else 1.0)
        expected_x = 0.0 if segments % 2 else tile * .5
        if not math.isclose(primary[0]["center"][0], expected_x, abs_tol=1e-5):
            errors.append("Primary-entry panel is not centered on the declared entry-detail anchor")
    levels = sorted(int(math.floor(face["center"][2] / height + 1e-6)) for face in exits)
    if has_stairs and levels != list(range(1, floors)):
        errors.append(f"Stair-exit floors {levels} do not match all elevated landings")
    for face in exits:
        if not math.isclose(face["center"][1], depth * .5 - bay * .5, abs_tol=1e-5):
            errors.append("A stair-exit panel is outside the reserved rear service bay")
    return {"primary_entry_panels": len(primary), "stair_exit_panels": len(exits),
            "expected_stair_exit_panels": expected_exits, "stair_exit_floor_ids": levels,
            "stairs_capacity_satisfied": has_stairs, "errors": errors}


def audit_stair_treads(details, doors, parameters):
    """Measure actual tread elevations, including the short and tall probes."""
    errors = []
    treads = []
    for component in details.get("components", []):
        lower, upper = component["bounds_min"], component["bounds_max"]
        dimensions = [upper[axis] - lower[axis] for axis in range(3)]
        if all(math.isclose(actual, expected, abs_tol=2e-5)
               for actual, expected in zip(dimensions, (1.05, .295, .13))):
            treads.append(component)
    has_stairs = doors["stairs_capacity_satisfied"]
    height = float(parameters["Floor Height"])
    flights = max(0, int(parameters["Floors"]) - 1)
    expected_count = 2 * math.ceil(height / .36) * flights if has_stairs else 0
    if len(treads) != expected_count:
        errors.append(f"Expected {expected_count} physical stair treads; found {len(treads)}")
    elevations = sorted(component["bounds_max"][2] for component in treads)
    risers = [b - a for a, b in zip(elevations, elevations[1:])]
    if risers and (min(risers) <= 1e-5 or max(risers) > .18002):
        errors.append(f"Stair risers must be positive and <=0.18m; measured {min(risers)}–{max(risers)}")
    if elevations and not math.isclose(elevations[-1], flights * height + height * .04, abs_tol=2e-5):
        errors.append("Highest stair tread does not meet the top landing threshold")
    return {"tread_components": len(treads), "expected_tread_components": expected_count,
            "minimum_measured_riser": min(risers) if risers else None,
            "maximum_measured_riser": max(risers) if risers else None, "errors": errors}


def feature_capacity_records(parameters):
    """Explain optional omissions from the published recipe constraints.

    These are derived contract records, not a census of emitted mesh parts.
    Geometry and circulation above are measured independently.
    """
    style = int(parameters["Style"])
    region = int(parameters["Region"])
    floors = int(parameters["Floors"])
    bay = float(parameters["Bay Width"])
    width = int(parameters["Width Bays"]) * bay
    depth = int(parameters["Depth Bays"]) * bay
    height = float(parameters["Floor Height"])
    rise = max(0.0, float(parameters["Roof Height"]))
    roof_room = style != 2 and width > 8.6 and depth > 7.5
    records = []

    def record(part, toggle, conditions):
        reason, detail = ("disabled_by_parameter", toggle) if not bool(parameters[toggle]) else (None, None)
        if reason is None:
            for satisfied, code, description in conditions:
                if not satisfied:
                    reason, detail = code, description
                    break
        records.append({"part": part, "toggle": toggle,
                        "status": "eligible" if reason is None else "omitted",
                        "reason": reason, "detail": detail})

    roof_conditions = [
        (style != 2, "missing_host", "requires the flat technical-roof archetype"),
        (width > 8.6 and depth > 7.5, "no_space", "roof needs width >8.6m and depth >7.5m"),
    ]
    record("roof_plants", "Roof Equipment", roof_conditions)
    record("communication_mast", "Roof Equipment", roof_conditions + [
        (width > 10.6 and depth > 10.9, "no_space", "mast clearance needs width >10.6m and depth >10.9m"),
    ])
    record("equipment_screen", "Roof Equipment", roof_conditions + [
        (width > 11.0 and depth > 8.4, "no_space", "equipment screen needs width >11m and depth >8.4m"),
    ])
    record("roof_access_hut", "Roof Access", roof_conditions)
    record("fallback_roof_hatch", "Roof Equipment", roof_conditions + [
        (not bool(parameters["Roof Access"]), "alternate_access_selected", "roof access hut supplies the maintenance origin"),
    ])
    record("british_chimney", "Roof Equipment", [
        (style == 2 and region == 0, "incompatible_profile", "BR-EN cottage recipe only"),
        (width > 4.0, "no_space", "chimney roof needs width >4m"),
        (rise / (width * .5) < 1.5, "roof_pitch_capacity", "chimney slope must be <1.5"),
    ])
    record("east_asian_wall_condenser", "Roof Equipment", [
        (region == 1, "incompatible_profile", "EA-JP service recipe only"),
        (width > 4.0, "no_space", "rear service band needs width >4m"),
    ])
    record("exterior_stair_assembly", "Exterior Stairs", [
        (style == 1, "incompatible_profile", "urban circulation recipe only"),
        (floors >= 2, "insufficient_floors", "needs at least two storeys"),
        (depth > math.ceil(height / .36) * .28 + bay + 2.0,
         "no_space", "depth must exceed half-flight run + bay width +2m"),
    ])
    record("bay_window_column", "Bay Windows", [
        (region == 0 and style in (1, 2), "incompatible_profile", "BR-EN urban/cottage recipe only"),
        (style == 2 or int(parameters["Width Bays"]) > 1 or floors > 1,
         "no_space", "single ground-storey urban cell is reserved for the primary entrance"),
    ])
    record("gable_attic_windows", "Attic Window", [
        (style == 2, "missing_host", "requires cottage gable surfaces"),
        (int(parameters["Width Bays"]) >= 3 and width > 4.5,
         "no_space", "needs at least six gable columns and width >4.5m"),
        (rise > 1.79, "no_space", "attic patch needs roof rise >=1.8m"),
    ])
    for part, toggle in (("roof_edge_system", "Roof Trim"),
                         ("drainage_system", "Drainage")):
        record(part, toggle, [])
    entry_tile = bay * (.5 if style == 2 else 1.0)
    record("entry_canopy_porch_threshold", "Entry Detail", [
        (width > max(2.1, .72 * entry_tile) + .1,
         "no_space", "entrance width must accommodate canopy and supported posts"),
    ])
    return {"mode": "derived_from_published_recipe", "width_m": width, "depth_m": depth,
            "roof_room_satisfied": roof_room, "parts": records,
            "omitted_parts": [item for item in records if item["status"] == "omitted"]}


def validate_object(obj, modifier, router, expected_style, expected_region):
    sockets = interface_sockets(router.group)
    originals = {name: modifier_value(modifier, socket)
                 for name, socket in sockets.items() if name in INPUT_TYPES or name in OPTIONAL_FEATURE_TYPES}
    require(int(originals["Style"]) == expected_style, f"{obj.name}: wrong Style")
    require(int(originals["Region"]) == expected_region, f"{obj.name}: wrong Region")
    for name, socket in sockets.items():
        if name in originals:
            require(not modifier_uses_attribute(modifier, socket), f"{obj.name}: {name} uses an attribute")
    result = {"object": obj.name, "defaults": originals, "cases": [], "errors": []}

    def run_case(name, overrides, outputs=("Geometry", "Shell", "Details")):
        parameters = {**originals, **overrides}
        case = {"name": name, "overrides": overrides, "outputs": {}, "errors": [],
                "optional_feature_capacity": feature_capacity_records(parameters)}
        for output in outputs:
            with router.use(obj, modifier, output, parameters):
                metrics = audit_mesh(obj, output)
                warnings = node_warnings(modifier)
                metrics["node_warnings"] = warnings
                metrics["errors"].extend(f"GN warning: {message}" for message in warnings)
            case["outputs"][output] = metrics
            case["errors"].extend(f"{output}: {message}" for message in metrics["errors"])
        if "Shell" in case["outputs"]:
            case["doors"] = audit_door_roles(case["outputs"]["Shell"], parameters)
            case["errors"].extend(f"Door roles: {message}" for message in case["doors"]["errors"])
            if "Details" in case["outputs"]:
                case["stairs"] = audit_stair_treads(case["outputs"]["Details"], case["doors"], parameters)
                case["errors"].extend(f"Stair geometry: {message}" for message in case["stairs"]["errors"])
        result["cases"].append(case)
        result["errors"].extend(f"{name}: {message}" for message in case["errors"])
        return case

    def check(condition, message):
        if not condition:
            result["errors"].append(message)

    try:
        baseline = run_case("defaults", {})
        for field in ("vertices", "faces"):
            check(baseline["outputs"]["Geometry"][field] ==
                  baseline["outputs"]["Shell"][field] + baseline["outputs"]["Details"][field],
                  f"Combined Geometry {field} differs from separate Shell + Details")
        all_off = {name: False for name in originals
                   if sockets[name].socket_type == "NodeSocketBool"}
        bare = run_case("all_optional_features_disabled", all_off)
        check(bare["outputs"]["Details"]["vertices"] == 0,
              "All feature toggles disabled must produce empty Details")
        check(bare["outputs"]["Geometry"]["sha256"] == bare["outputs"]["Shell"]["sha256"],
              "All feature toggles disabled must output the Shell alone")
        minimum = {"Width Bays": 1, "Depth Bays": 1, "Floors": 1, "Window Probability": 0.0}
        if expected_style == 2:
            minimum["Roof Height"] = 0.0
        run_case("minimum_grid_flat_roof_no_windows", minimum)
        varied = {"Width Bays": 3, "Depth Bays": 2, "Floors": 3, "Window Probability": 1.0}
        if expected_style == 2:
            varied["Roof Height"] = max(2.4, float(originals["Roof Height"]))
        run_case("changed_odd_width_three_floors_all_windows", varied)
        for floor_height, label in ((2.0, "minimum"), (6.0, "maximum")):
            run_case(f"{label}_physical_floor_height", {
                "Width Bays": 3, "Depth Bays": 8, "Floors": 3,
                "Floor Height": floor_height,
                "Exterior Stairs": expected_style == 1,
            })
        for feature in sorted(set(originals) & (set(INPUT_TYPES) | set(OPTIONAL_FEATURE_TYPES))):
            if sockets[feature].socket_type != "NodeSocketBool":
                continue
            toggled = run_case(f"disabled_{feature.lower().replace(' ', '_')}", {feature: False})
            if feature in ATTACHMENT_TOGGLES:
                check(toggled["outputs"]["Shell"]["sha256"] == baseline["outputs"]["Shell"]["sha256"],
                      f"Disabling {feature} changed the Shell output")
                check(toggled["outputs"]["Shell"]["opening_faces"] ==
                      baseline["outputs"]["Shell"]["opening_faces"],
                      f"Disabling {feature} shuffled facade opening faces")
        seed_overrides = {"Seed": int(originals["Seed"]) + 17}
        seeded = run_case("alternate_seed", seed_overrides)
        repeated = run_case("alternate_seed_repeated", seed_overrides)
        restored = run_case("original_parameters_restored", {})
        result["determinism"] = {}
        for output in ("Geometry", "Shell", "Details"):
            seed_repeatable = seeded["outputs"][output]["sha256"] == repeated["outputs"][output]["sha256"]
            restoration_repeatable = baseline["outputs"][output]["sha256"] == restored["outputs"][output]["sha256"]
            result["determinism"][output] = {
                "alternate_seed_repeatable": seed_repeatable,
                "original_parameters_repeatable": restoration_repeatable,
                "alternate_seed_changes_output": seeded["outputs"][output]["sha256"] != baseline["outputs"][output]["sha256"],
            }
            check(seed_repeatable, f"{output}: repeated seed changed geometry/material output")
            check(restoration_repeatable, f"{output}: restoring parameters failed to reproduce output")
        return result
    finally:
        modifier.node_group = router.group
        for name, value in originals.items():
            set_modifier_value(modifier, sockets[name], value)
        refresh(obj)


def json_value(value):
    if isinstance(value, str):
        return json.loads(value)
    if hasattr(value, "to_dict"):
        return value.to_dict()
    return value


def read_metadata(scene, group):
    result = {}
    for owner, owner_name in ((scene, "scene"), (group, "group")):
        for key in ("pcg_expansion_manifest", "pcg_catalog", "pcg_manifest"):
            if key in owner:
                result[f"{owner_name}.{key}"] = json_value(owner[key])
        for key in ("pcg_catalog_text", "pcg_manifest_text"):
            if key in owner:
                text = bpy.data.texts.get(str(owner[key]))
                require(text is not None, f"Missing metadata text {owner[key]}")
                result[f"{owner_name}.{key}"] = json.loads(text.as_string())
    for name in ("PCG_Architecture_Catalog.json", "PCG_Building_Catalog.json",
                 "PCG_Architecture_Manifest.json"):
        text = bpy.data.texts.get(name)
        if text is not None:
            result[f"text.{name}"] = json.loads(text.as_string())
    return result


def audit_catalog(metadata):
    errors = []
    catalogs = []
    for key, value in metadata.items():
        if isinstance(value, dict):
            entries = value.get("catalog", value.get("entries", value.get("modules")))
            if isinstance(entries, dict):
                entries = list(entries.values())
            if isinstance(entries, list) and entries:
                catalogs.append((key, entries))
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            catalogs.append((key, value))
    if not catalogs:
        errors.append("Missing embedded catalog metadata")
        return {"errors": errors, "entries": 0}
    # A catalog can include planned modules. Only implemented entries need
    # placement contracts; every entry still needs an ID and a stated status.
    key, entries = max(catalogs, key=lambda item: len(item[1]))
    ids = []
    implemented = []
    for entry in entries:
        identity = entry.get("id")
        if not identity:
            errors.append("Catalog entry has no stable id")
            continue
        ids.append(identity)
        status = entry.get("status", "implemented")
        if status in ("implemented", "active", "ready"):
            implemented.append(identity)
            aliases = {
                "source_refs": ("source_refs", "sources", "source_url"),
                "host": ("host_tags", "host", "hosts"),
                "operation": ("operation",),
                "footprint": ("footprint", "bounds"),
                "clearance": ("clearance",),
                "support": ("support_contacts", "support", "contact"),
                "seed_channel": ("seed_channel",),
                "materials": ("material_roles", "materials"),
            }
            for field, names in aliases.items():
                if not any(name in entry for name in names):
                    errors.append(f"Catalog {identity}: missing {field}")
    if len(ids) != len(set(ids)):
        errors.append("Catalog has duplicate stable ids")
    return {"source": key, "entries": len(entries), "ids": ids,
            "implemented_ids": implemented, "errors": errors}


def validate(report, target, external_catalog=None):
    loaded = Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
    report["loaded_file"] = str(loaded) if loaded else None
    report["expected_file"] = str(target)
    require(loaded == target, f"Wrong loaded file: {loaded}; expected {target}")
    require(target.is_file(), f"Missing target: {target}")
    report["file_size_bytes"] = target.stat().st_size
    require(BASELINE_SCENE_NAME in bpy.data.scenes, "Original baseline scene was not preserved")
    require("PCG_Building" in bpy.data.node_groups, "Original baseline node group was not preserved")
    scene = bpy.data.scenes.get(SCENE_NAME)
    require(scene is not None, f"Missing scene {SCENE_NAME}")
    if bpy.context.window is not None:
        bpy.context.window.scene = scene
    require(bpy.context.scene == scene, f"Cannot activate {SCENE_NAME}")
    group = bpy.data.node_groups.get(GROUP_NAME)
    require(group is not None and group.bl_idname == "GeometryNodeTree", f"Missing {GROUP_NAME}")
    sockets = interface_sockets(group)
    report["interface"] = [{"name": item.name, "identifier": item.identifier,
                            "in_out": item.in_out, "socket_type": item.socket_type}
                           for item in group.interface.items_tree if item.item_type == "SOCKET"]
    for name, socket_type in INPUT_TYPES.items():
        require(name in sockets, f"Missing input {name}")
        require(sockets[name].socket_type == socket_type, f"Wrong socket type for {name}")
    for name, socket_type in OPTIONAL_FEATURE_TYPES.items():
        if name in sockets:
            require(sockets[name].socket_type == socket_type, f"Wrong socket type for {name}")
    report["available_optional_features"] = sorted(set(sockets) & set(OPTIONAL_FEATURE_TYPES))
    report["node_graph"], graph_errors = audit_node_trees(group)
    report["errors"].extend(graph_errors)
    report["metadata"] = read_metadata(scene, group)
    report["catalog"] = audit_catalog(report["metadata"])
    report["errors"].extend(report["catalog"]["errors"])
    if external_catalog is not None:
        require(external_catalog.is_file(), f"Missing external catalog {external_catalog}")
        report["external_catalog"] = json.loads(external_catalog.read_text(encoding="utf-8"))
    report["render_controls"] = {
        "camera": scene.camera.name if scene.camera is not None else None,
        "engine": scene.render.engine,
        "resolution_x": scene.render.resolution_x,
        "resolution_y": scene.render.resolution_y,
        "resolution_percentage": scene.render.resolution_percentage,
        "view_transform": scene.view_settings.view_transform,
    }
    require(scene.camera is not None and scene.camera.type == "CAMERA", "Missing expansion preview camera")
    require(scene.render.resolution_x > 0 and scene.render.resolution_y > 0, "Invalid render dimensions")
    router = OutputRouter(group)
    try:
        report["objects"] = []
        for name, (style, region) in OBJECT_PROFILES.items():
            obj = bpy.data.objects.get(name)
            require(obj is not None and obj.type == "MESH", f"Missing mesh object {name}")
            require(obj.name in bpy.context.view_layer.objects, f"{name} is not in the expansion view layer")
            modifiers = [modifier for modifier in obj.modifiers if modifier.type == "NODES"
                         and modifier.node_group == group]
            require(len(modifiers) == 1, f"{name}: needs exactly one {GROUP_NAME} modifier")
            modifier = modifiers[0]
            require(modifier.show_viewport and modifier.show_render, f"{name}: GN modifier disabled")
            result = validate_object(obj, modifier, router, style, region)
            report["objects"].append(result)
            report["errors"].extend(f"{name}: {error}" for error in result["errors"])
    finally:
        router.close()


def main():
    args = parse_args()
    report_path = resolve_project_path(args.report)
    target = resolve_project_path(args.target)
    external_catalog = resolve_project_path(args.catalog) if args.catalog else None
    require(report_path != target, "The JSON report must not overwrite the blend file")
    report = {
        "passed": False,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "blender_version": bpy.app.version_string,
        "read_only_blend_file": True,
        "errors": [],
    }
    failure = None
    try:
        validate(report, target, external_catalog)
    except Exception as exc:
        failure = exc
        report["errors"].append(f"{type(exc).__name__}: {exc}")
        report["traceback"] = traceback.format_exc()
    report["passed"] = not report["errors"]
    report["test_cases"] = sum(len(obj.get("cases", [])) for obj in report.get("objects", []))
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": report["passed"], "test_cases": report["test_cases"],
                      "report": str(report_path), "errors": report["errors"]}, ensure_ascii=False))
    if failure is not None:
        raise RuntimeError(f"Building expansion verification failed; see {report_path}") from failure
    require(report["passed"], f"Building expansion verification failed; see {report_path}")


if __name__ == "__main__":
    main()
