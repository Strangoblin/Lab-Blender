"""Independent read-only audit of exterior architecture references.

Example (load the saved file in a NEW Blender background process)::

    blender --background Data/261006-PCG/references/261006-PCG-References.blend --python-exit-code 1 \
      --python .agents/agents/blender-agent/scripts/validate_architecture_references.py \
      -- --report Data/261006-PCG/reports/261006-PCG-References.validation.json

The script never saves or repairs any .blend or mesh.  Meshes contain original
geometry, not a requirement for surveyed dimensional fidelity.  Attachment
components may deliberately touch/embed: position-coincident attachment faces
are reported separately, while index-duplicate faces and coincident shell
surfaces are errors.
"""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import statistics
import sys
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree


ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
SCENE_NAME = "PCG_Reference_Studies"
TOWER_SCENE_NAME = "PCG_Tower_Reference_Studies"
PROTOTYPES = {
    "BR_VICTORIAN_TERRACE": {
        "collection": "Reference_BR_Terrace",
        "required_part_terms": ["shell", "bay", "sash", "roof", "chimney", "forecourt", "drain"],
        "minimum_features": 6,
    },
    "BR_COTSWOLD_COTTAGE": {
        "collection": "Reference_BR_Cottage",
        "required_part_terms": ["envelope", "eavegable", "slate", "casement", "hoodmould", "entrance", "chimney", "wing"],
        "minimum_features": 6,
    },
    "EA_KYOTO_MACHIYA": {
        "collection": "Reference_EA_Machiya",
        "required_part_terms": ["shell", "frame", "canopy", "sodekabe", "vent", "roof", "drain"],
        "minimum_features": 6,
    },
    "EA_JP_SUBURBAN": {
        "collection": "Reference_EA_Suburban",
        "required_part_terms": ["shell", "hip_roof", "genkan", "balcony", "shutter", "service", "drain"],
        "minimum_features": 6,
    },
}

TOWER_PROTOTYPES = {
    "BR_CENTRE_POINT_TOWER": {
        "collection": "Reference_BR_Tower",
        "required_part_terms": ["shell", "facade", "roof"],
        "minimum_features": 6,
    },
    "EA_SHANGHAI_WFC_TOWER": {
        "collection": "Reference_EA_Tower",
        "required_part_terms": ["shell", "facade", "portal", "roof"],
        "minimum_features": 6,
    },
}


def _plain(value):
    """Stable JSON values, retaining exact saved floats and ID references."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return {"float_hex": value.hex()}
    if isinstance(value, bpy.types.ID):
        return {"id_type": type(value).__name__, "name": value.name_full}
    if hasattr(value, "keys"):
        return {str(key): _plain(value[key]) for key in sorted(value.keys())}
    try:
        return [_plain(item) for item in value]
    except TypeError:
        raise TypeError("Unsupported snapshot value " + type(value).__name__)


def _custom(data):
    return {key: _plain(data[key]) for key in sorted(data.keys())}


def _rna_values(data, excluded=()):
    """Functional scalar/array RNA fields; pointers/collections need named snapshots."""
    output = {}
    for prop in data.bl_rna.properties:
        if prop.identifier in {"rna_type", *excluded} or prop.type in ("POINTER", "COLLECTION"):
            continue
        if prop.is_readonly:
            continue
        value = getattr(data, prop.identifier)
        if isinstance(value, set):
            value = sorted(value)
        output[prop.identifier] = _plain(value)
    return output


def _node_tree_snapshot(tree):
    if tree is None:
        return None
    ui_fields = ("select", "location", "width", "width_hidden", "height", "hide", "show_options",
                 "show_preview", "show_texture", "use_custom_color", "color", "label")
    nodes = []
    for node in sorted(tree.nodes, key=lambda item: item.name):
        record = {"name": node.name, "type": node.bl_idname, "properties": _rna_values(node, ui_fields),
                  "custom": _custom(node), "inputs": [], "outputs": []}
        for kind in ("inputs", "outputs"):
            for socket in getattr(node, kind):
                record[kind].append({"identifier": socket.identifier, "name": socket.name,
                    "type": socket.bl_idname, "default": _plain(socket.default_value)
                    if hasattr(socket, "default_value") else None})
        for field in ("image", "node_tree", "object", "texture"):
            if hasattr(node, field):
                record[field] = _plain(getattr(node, field))
        nodes.append(record)
    links = sorted((link.from_node.name, link.from_socket.identifier,
                    link.to_node.name, link.to_socket.identifier) for link in tree.links)
    return {"name": tree.name, "custom": _custom(tree), "nodes": nodes, "links": links}


def lowrise_signature():
    """Exact accepted model data; excludes UI and the separate new tower scene."""
    scene = bpy.data.scenes.get(SCENE_NAME)
    if scene is None:
        raise RuntimeError("Accepted low-rise scene missing")
    # Reopened inactive scenes may retain identity matrix_world caches until
    # their dependency graph is evaluated; local transforms stay authoritative.
    # Evaluation changes memory only and never writes any saved source bytes.
    scene.view_layers[0].update()
    objects = sorted((obj for obj in scene.objects if obj.get("prototype_id") in PROTOTYPES),
                     key=lambda item: item.name)
    records, materials = [], {}
    for obj in objects:
        record = {"name": obj.name, "type": obj.type, "parent": obj.parent.name if obj.parent else None,
                  "matrix_world": _plain(obj.matrix_world), "matrix_parent_inverse": _plain(obj.matrix_parent_inverse),
                  "location": _plain(obj.location), "rotation_mode": obj.rotation_mode,
                  "rotation_euler": _plain(obj.rotation_euler), "rotation_quaternion": _plain(obj.rotation_quaternion),
                  "scale": _plain(obj.scale), "custom": _custom(obj),
                  "collections": sorted(collection.name for collection in obj.users_collection),
                  "hide_render": obj.hide_render, "hide_viewport": obj.hide_viewport,
                  "modifiers": [{"name": mod.name, "type": mod.type, "properties": _rna_values(mod),
                                 "custom": _custom(mod)} for mod in obj.modifiers]}
        if obj.type == "MESH":
            mesh = obj.data
            attributes = []
            for attribute in sorted(mesh.attributes, key=lambda item: item.name):
                if attribute.name in (".select_vert", ".select_edge", ".select_poly"):
                    continue
                values = []
                for datum in attribute.data:
                    field = next((name for name in ("value", "vector", "color", "uv") if hasattr(datum, name)), None)
                    if field:
                        values.append(_plain(getattr(datum, field)))
                attributes.append({"name": attribute.name, "type": attribute.data_type,
                                   "domain": attribute.domain, "values": values})
            record["mesh"] = {"name": mesh.name, "custom": _custom(mesh),
                "vertices": [_plain(vertex.co) for vertex in mesh.vertices],
                "edges": [list(edge.vertices) for edge in mesh.edges],
                "polygons": [{"vertices": list(poly.vertices), "material": poly.material_index,
                              "smooth": poly.use_smooth} for poly in mesh.polygons],
                "materials": [mat.name if mat else None for mat in mesh.materials], "attributes": attributes}
            for mat in mesh.materials:
                if mat and mat.name not in materials:
                    materials[mat.name] = {"name": mat.name, "custom": _custom(mat),
                        "properties": _rna_values(mat), "nodes": _node_tree_snapshot(mat.node_tree)}
        records.append(record)
    collections = {}
    for expected in PROTOTYPES.values():
        collection = bpy.data.collections.get(expected["collection"])
        if collection:
            collections[collection.name] = {"custom": _custom(collection),
                "objects": sorted(obj.name for obj in collection.objects),
                "children": sorted(child.name for child in collection.children),
                "properties": _rna_values(collection)}
    cameras = [{"name": obj.name, "matrix_world": _plain(obj.matrix_world), "custom": _custom(obj),
                "data_name": obj.data.name, "data_custom": _custom(obj.data),
                "data_properties": _rna_values(obj.data),
                "collections": sorted(collection.name for collection in obj.users_collection)}
               for obj in sorted(scene.objects, key=lambda item: item.name) if obj.type == "CAMERA"]
    return {"scene": scene.name, "scene_custom": _custom(scene), "unit_settings": _rna_values(scene.unit_settings),
            "scene_collections": sorted(collection.name for collection in scene.collection.children),
            "objects": records, "materials": materials, "collections": collections, "cameras": cameras,
            "world": {"name": scene.world.name, "custom": _custom(scene.world),
                      "nodes": _node_tree_snapshot(scene.world.node_tree)} if scene.world else None}


def signature_hash(signature):
    encoded = json.dumps(signature, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class Checks:
    def __init__(self):
        self.results = []

    def add(self, name, passed, detail=None):
        result = {"name": name, "passed": bool(passed)}
        if detail is not None:
            result["detail"] = detail
        self.results.append(result)
        return bool(passed)

    @property
    def failed(self):
        return [c for c in self.results if not c["passed"]]


def _components(bm):
    unseen = set(bm.verts)
    components = []
    triangles_by_face = {}
    for triangle in bm.calc_loop_triangles():
        triangles_by_face.setdefault(triangle[0].face, []).append(triangle)
    while unseen:
        first = unseen.pop()
        vertices, queue = {first}, [first]
        while queue:
            vertex = queue.pop()
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    vertices.add(other)
                    queue.append(other)
        faces = {face for vertex in vertices for face in vertex.link_faces}
        edges = {edge for vertex in vertices for edge in vertex.link_edges}
        # Local origin reduces cancellation for small rails/panes on large roofs.
        center = sum((v.co for v in vertices), Vector()) / len(vertices)
        volume = 0.0
        for face in faces:
            for triangle in triangles_by_face.get(face, []):
                a, b, c = (loop.vert.co - center for loop in triangle)
                volume += a.dot(b.cross(c)) / 6
        components.append({"vertices": len(vertices), "faces": len(faces),
                           "closed": bool(faces) and all(e.is_manifold for e in edges),
                           "signed_volume_m3": float(volume)})
    return components


def mesh_audit(obj, checks):
    mesh = obj.data
    points = [obj.matrix_world @ vertex.co for vertex in mesh.vertices]
    finite = all(math.isfinite(float(value)) for vertex in mesh.vertices for value in vertex.co)
    index_duplicates = sum(n - 1 for n in Counter(tuple(sorted(p.vertices))
                           for p in mesh.polygons).values() if n > 1)
    coordinate_duplicates = sum(n - 1 for n in Counter(
        tuple(sorted(tuple(round(float(c), 6) for c in mesh.vertices[index].co)
                     for index in polygon.vertices)) for polygon in mesh.polygons).values() if n > 1)
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        nonmanifold = sum(not edge.is_manifold for edge in bm.edges)
        inconsistent = sum(edge.is_manifold and not edge.is_contiguous for edge in bm.edges)
        degenerate = sum(face.calc_area() <= 1e-10 for face in bm.faces)
        loose = sum(not vertex.link_faces for vertex in bm.verts)
        components = _components(bm)
    finally:
        bm.free()
    nonpositive = sum(component["signed_volume_m3"] <= 1e-11 for component in components)
    role = obj.get("geometry_role", "")
    prefix = obj.name + ": "
    checks.add(prefix + "finite nonempty geometry", finite and len(mesh.vertices) > 0 and len(mesh.polygons) > 0 and
               all(math.isfinite(float(value)) for point in points for value in point))
    checks.add(prefix + "valid vertex indices", all(len(polygon.vertices) >= 3 and
               len(set(polygon.vertices)) == len(polygon.vertices) and
               all(0 <= index < len(mesh.vertices) for index in polygon.vertices) for polygon in mesh.polygons))
    checks.add(prefix + "valid material assignments", len(mesh.materials) > 0 and
               all(material is not None for material in mesh.materials) and
               all(0 <= polygon.material_index < len(mesh.materials) for polygon in mesh.polygons))
    checks.add(prefix + "closed manifold components", nonmanifold == 0 and loose == 0 and
               bool(components) and all(component["closed"] for component in components),
               {"nonmanifold_edges": nonmanifold, "loose_vertices": loose})
    checks.add(prefix + "consistent outward winding", inconsistent == 0 and nonpositive == 0,
               {"inconsistent_edges": inconsistent, "nonpositive_components": nonpositive})
    checks.add(prefix + "no degenerate or index-duplicate faces", degenerate == 0 and index_duplicates == 0,
               {"degenerate_faces": degenerate, "duplicate_index_faces": index_duplicates})
    checks.add(prefix + "semantic role and feature tag", role in ("shell", "attachment") and
               bool(obj.get("ref_part")) and obj.get("prototype_id") in {**PROTOTYPES, **TOWER_PROTOTYPES})
    checks.add(prefix + "original mesh without live PCG integration", obj.library is None and
               mesh.library is None and not any(mod.type == "NODES" for mod in obj.modifiers))
    if role == "shell":
        checks.add(prefix + "single connected envelope", len(components) == 1)
        checks.add(prefix + "no coincident duplicate shell faces", coordinate_duplicates == 0)
    mesh.calc_loop_triangles()
    return {
        "name": obj.name, "prototype_id": obj.get("prototype_id"), "ref_part": obj.get("ref_part"),
        "geometry_role": role, "vertices": len(mesh.vertices), "faces": len(mesh.polygons),
        "triangles": len(mesh.loop_triangles), "nonmanifold_edges": nonmanifold,
        "inconsistent_edges": inconsistent, "loose_vertices": loose,
        "degenerate_faces": degenerate, "duplicate_index_faces": index_duplicates,
        "coordinate_coincident_faces": coordinate_duplicates,
        "coordinate_coincidence_policy": "Must be zero for shell; attachment-solid contact is reported without repair",
        "component_count": len(components), "closed_component_count": sum(c["closed"] for c in components),
        "nonpositive_component_count": nonpositive,
        "minimum_component_volume_m3": min((c["signed_volume_m3"] for c in components), default=None),
        "largest_components": sorted(components, key=lambda c: c["faces"], reverse=True)[:8],
        "materials": [m.name if m else None for m in mesh.materials],
        "bounds_min": [min(p[i] for p in points) for i in range(3)] if points else None,
        "bounds_max": [max(p[i] for p in points) for i in range(3)] if points else None,
        "attachment_contact_notes": {key: obj[key] for key in
                                     ("contact_policy", "attachment_contact", "surface_strategy") if key in obj},
    }


def _urls(value):
    if isinstance(value, dict):
        return [url for child in value.values() for url in _urls(child)]
    if isinstance(value, list):
        return [url for child in value for url in _urls(child)]
    return [value] if isinstance(value, str) and value.startswith(("https://", "http://")) else []


def _metadata(root):
    for key in ("reference_metadata_json", "reference_metadata"):
        raw = root.get(key)
        if raw:
            return json.loads(raw) if isinstance(raw, str) else dict(raw)
    return {}


def _children(collection):
    result = set(collection.objects)
    for child in collection.children:
        result.update(_children(child))
    return result


def validate_prototype(prototype_id, expected, scene, checks):
    prefix = prototype_id + ": "
    objects = [obj for obj in scene.objects if obj.type == "MESH" and obj.get("prototype_id") == prototype_id]
    roots = [obj for obj in scene.objects if obj.type == "EMPTY" and obj.get("prototype_id") == prototype_id and
             (obj.get("reference_metadata_json") or obj.get("reference_metadata"))]
    checks.add(prefix + "unique documented prototype root", len(roots) == 1,
               {"roots": [root.name for root in roots]})
    collection = bpy.data.collections.get(expected["collection"])
    checks.add(prefix + "dedicated reference collection", collection is not None and bool(objects) and
               all(obj in _children(collection) for obj in objects) if collection else False,
               expected["collection"])
    checks.add(prefix + "main shell exists", any(obj.get("geometry_role") == "shell" for obj in objects))
    root = roots[0] if len(roots) == 1 else None
    checks.add(prefix + "objects parented to prototype root", root is not None and all(obj.parent == root for obj in objects))
    if prototype_id in TOWER_PROTOTYPES:
        checks.add(prefix + "native tower geometry uses metres and unscaled root",
                   scene.unit_settings.system == "METRIC" and abs(scene.unit_settings.scale_length - 1) < 1e-8 and
                   root is not None and all(abs(value - 1) < 1e-8 for value in root.matrix_world.to_scale()))
    metadata = _metadata(root) if root else {}
    text = json.dumps(metadata, ensure_ascii=False).lower()
    features = metadata.get("features", metadata.get("characteristics", []))
    checks.add(prefix + "source provenance and estimated dimensions", metadata.get("prototype_id") == prototype_id and
               bool(_urls(metadata)) and any(word in text for word in ("estimated", "estimate", "inferred")))
    checks.add(prefix + "original exterior-only study scope", "original" in text and
               (metadata.get("exterior_only") is True or any(term in text for term in
                 ("no rooms", "no interiors", "exterior feature study", "exterior-only"))))
    checks.add(prefix + "documented architectural features", isinstance(features, list) and
               len(features) >= expected["minimum_features"], features)
    # Both fields carry authored feature semantics: e.g. a SlateRoof object may
    # describe its ref_part as 'street-parallel slate ridge, end gables'.
    part_text = " ".join(obj.name + " " + str(obj.get("ref_part", ""))
                         for obj in objects).lower().replace("-", "").replace(" ", "")
    synonyms = {"drain": ("drain", "gutter", "downpipe"), "roof": ("roof", "slateridge"),
                "facade": ("facade", "curtain", "precast")}
    missing = [term for term in expected["required_part_terms"]
               if not any(word.lower().replace(" ", "") in part_text
                          for word in synonyms.get(term, (term,)))]
    checks.add(prefix + "required exterior feature families", not missing, {"missing_terms": missing})
    audits = [mesh_audit(obj, checks) for obj in objects]
    physical_features = tower_geometry_checks(prototype_id, root, objects, checks) if prototype_id in TOWER_PROTOTYPES else {}
    return {"prototype_id": prototype_id, "root": root.name if root else None, "metadata": metadata,
            "mesh_objects": len(objects), "shell_objects": sum(a["geometry_role"] == "shell" for a in audits),
            "triangles": sum(a["triangles"] for a in audits), "objects": audits,
            "measured_architectural_geometry": physical_features,
            "pcg_extraction_review": {
                "status": "Feature study ready for subsequent rule/interface extraction; not integrated in PCG",
                "candidate_features": features,
                "limits": ["Dimensions and hidden composition are study estimates",
                           "Attachment contacts must be resolved or declared when producing final PCG assets",
                           "Topology checks do not substitute for visual comparison with real reference photographs"],
            }}


def _local_geometry(objects, root):
    """Mesh coordinates transformed to architectural local axes, independent of labels."""
    inverse = root.matrix_world.inverted() if root else Matrix.Identity(4)
    points, polygons = [], []
    for obj in objects:
        transform = inverse @ obj.matrix_world
        offset = len(points)
        points.extend(transform @ vertex.co for vertex in obj.data.vertices)
        polygons.extend(tuple(offset + index for index in poly.vertices) for poly in obj.data.polygons)
    return points, polygons


def _section_bounds(objects, root, z):
    points = []
    inverse = root.matrix_world.inverted()
    for obj in objects:
        transform = inverse @ obj.matrix_world
        verts = [transform @ vertex.co for vertex in obj.data.vertices]
        for edge in obj.data.edges:
            a, b = (verts[index] for index in edge.vertices)
            if min(a.z, b.z) <= z <= max(a.z, b.z):
                if abs(a.z - b.z) > 1e-8:
                    points.append(a.lerp(b, (z - a.z) / (b.z - a.z)))
                elif abs(a.z - z) < 1e-7:
                    points.extend((a, b))
    return {"z": z, "width_x": max(p.x for p in points) - min(p.x for p in points),
            "depth_y": max(p.y for p in points) - min(p.y for p in points)} if points else None


def _ray_record(tree, x, z):
    location, normal, face, distance = tree.ray_cast(Vector((x, -100, z)), Vector((0, 1, 0)), 200)
    return {"x": x, "z": z, "hit": location is not None,
            "hit_y": float(location.y) if location is not None else None}


def _component_bounds(obj, root):
    """Connected primitive geometry measurements, without authored row labels."""
    transform = root.matrix_world.inverted() @ obj.matrix_world
    vertices = [transform @ vertex.co for vertex in obj.data.vertices]
    neighbors = [[] for _ in vertices]
    for edge in obj.data.edges:
        a, b = edge.vertices
        neighbors[a].append(b)
        neighbors[b].append(a)
    unseen, records = set(range(len(vertices))), []
    while unseen:
        first = unseen.pop()
        component, queue = [first], [first]
        while queue:
            for neighbor in neighbors[queue.pop()]:
                if neighbor in unseen:
                    unseen.remove(neighbor)
                    component.append(neighbor)
                    queue.append(neighbor)
        low = [min(vertices[index][axis] for index in component) for axis in range(3)]
        high = [max(vertices[index][axis] for index in component) for axis in range(3)]
        records.append({"min": low, "max": high, "span": [high[i] - low[i] for i in range(3)],
                        "center": [(low[i] + high[i]) / 2 for i in range(3)]})
    return records


def _clusters(values, tolerance):
    groups = []
    for value in sorted(values):
        if not groups or value - groups[-1][-1] > tolerance:
            groups.append([value])
        else:
            groups[-1].append(value)
    return [statistics.mean(group) for group in groups]


def centre_point_facade_checks(objects, root, checks):
    prefix = "BR_CENTRE_POINT_TOWER: "
    # Naming selects the feature family; every conclusion below then derives
    # from actual vertices, connected solids, normals and assigned materials.
    facade = [obj for obj in objects if "precastlongfacades" in obj.name.lower()]
    checks.add(prefix + "concrete facade geometry available for independent measurement", len(facade) == 1)
    if len(facade) != 1:
        return {}
    obj = facade[0]
    components = _component_bounds(obj, root)
    verticals = [record for record in components if 3.05 <= record["span"][2] <= 3.24]
    elevations = []
    for sign, name in ((-1, "front"), (1, "rear")):
        solids = [record for record in verticals if sign * record["center"][1] > 0]
        rows = _clusters([record["center"][2] for record in solids], .02)
        columns = _clusters([record["center"][0] for record in solids], .15)
        row_pitch = [b - a for a, b in zip(rows, rows[1:])]
        column_pitch = [b - a for a, b in zip(columns, columns[1:])]
        checks.add(prefix + name + " concrete mesh has repeated 32-row 16-column rhythm",
                   len(solids) == 512 and len(rows) == 32 and len(columns) == 16 and
                   all(abs(value - 3.25) < .035 for value in row_pitch) and
                   all(2.2 < value < 2.8 for value in column_pitch),
                   {"vertical_solids": len(solids), "row_count": len(rows), "column_count": len(columns),
                    "row_pitch_range_m": [min(row_pitch), max(row_pitch)] if row_pitch else [],
                    "column_pitch_range_m": [min(column_pitch), max(column_pitch)] if column_pitch else []})
        elevations.append({"elevation": name, "vertical_solids": len(solids),
                           "row_centers_z": rows, "column_centers_x": columns})
    depths = [record["span"][1] for record in verticals]
    checks.add(prefix + "precast frame has measurable deep sculptural relief", bool(depths) and
               min(depths) > .50 and max(depths) > .85, {"relief_depth_range_m": [min(depths), max(depths)] if depths else []})
    normals = [polygon.normal for polygon in obj.data.polygons]
    oblique = sum(sum(abs(value) > .04 for value in normal) >= 2 for normal in normals)
    checks.add(prefix + "precast facade contains actual folded and sloping surfaces", len(normals) > 0 and
               oblique > len(normals) * .2, {"oblique_faces": oblique, "faces": len(normals)})
    checks.add(prefix + "sculptural precast cells use opaque wall material",
               all(polygon.material_index == 0 for polygon in obj.data.polygons) and
               bool(obj.data.materials) and obj.data.materials[0].get("reference_material_role") == "wall")
    pilotis = [obj for obj in objects if "waistedpilotis" in obj.name.lower()]
    supports = _component_bounds(pilotis[0], root) if len(pilotis) == 1 else []
    checks.add(prefix + "base has sixteen physical supports beneath facade tier", len(supports) == 16 and
               all(record["max"][2] <= 6.61 and record["span"][2] > 6 for record in supports),
               {"support_components": len(supports)})
    # A waist must be visible in geometry at mid-height, not merely named.
    support_sections = [_section_bounds(pilotis, root, z) for z in (1, 2.7, 6.55)] if pilotis else []
    checks.add(prefix + "paired supports have physical narrowing at waist",
               bool(support_sections) and all(support_sections) and
               support_sections[1]["width_x"] < support_sections[0]["width_x"] and
               support_sections[1]["width_x"] < support_sections[2]["width_x"], support_sections)
    return {"facade_mesh": obj.name, "facade_component_count": len(components),
            "measured_vertical_components": len(verticals), "elevations": elevations,
            "relief_depth_range_m": [min(depths), max(depths)] if depths else [],
            "oblique_faces": oblique, "physical_support_count": len(supports), "support_sections": support_sections}


def tower_geometry_checks(prototype_id, root, objects, checks):
    """Architectural tests operate on vertex geometry, not supplied feature labels."""
    if root is None:
        checks.add(prototype_id + ": geometric feature audit root exists", False)
        return {}
    shells = [obj for obj in objects if obj.get("geometry_role") == "shell"]
    points, polygons = _local_geometry(shells, root)
    if not points or not polygons:
        checks.add(prototype_id + ": geometric feature audit has shell", False)
        return {}
    bounds = {"min": [min(p[i] for p in points) for i in range(3)],
              "max": [max(p[i] for p in points) for i in range(3)]}
    span = [bounds["max"][i] - bounds["min"][i] for i in range(3)]
    result = {"local_shell_bounds": bounds, "shell_spans_m": span}
    if prototype_id == "EA_SHANGHAI_WFC_TOWER":
        tree = BVHTree.FromPolygons(points, polygons, all_triangles=False)
        all_points, all_polygons = _local_geometry(objects, root)
        exterior_tree = BVHTree.FromPolygons(all_points, all_polygons, all_triangles=False)
        probes = [_ray_record(tree, x, z) for x, z in ((0, 450), (0, 461), (0, 474),
                  (-35, 461), (35, 461), (0, 484), (0, 440))]
        # Probe real mullion axes throughout the interior, not only an empty
        # center stripe. Side samples stay clear of legitimate portal trim.
        exterior_probes = [_ray_record(exterior_tree, x, z) for z in (450, 461, 474)
                           for x in (-18, -9, 0, 9, 18)]
        exterior_probes.extend(_ray_record(exterior_tree, x, 474) for x in (-24, 24))
        checks.add(prototype_id + ": opening is a physical front-to-back void in shell",
                   not any(p["hit"] for p in probes[:3]) and all(p["hit"] for p in probes[3:]), probes)
        checks.add(prototype_id + ": all attachments preserve actual through-opening",
                   not any(p["hit"] for p in exterior_probes), exterior_probes)
        gap_samples = []
        for z in (450, 461, 474):
            first_hit = next((x / 2 for x in range(0, 71) if _ray_record(tree, x / 2, z)["hit"]), None)
            gap_samples.append({"z": z, "first_positive_x_frame_hit_m": first_hit})
        valid_gaps = all(sample["first_positive_x_frame_hit_m"] is not None for sample in gap_samples)
        widths = [sample["first_positive_x_frame_hit_m"] for sample in gap_samples]
        checks.add(prototype_id + ": measured portal widens upward into trapezoid",
                   valid_gaps and 20 <= widths[0] <= 28 and widths[-1] - widths[0] >= 3.5,
                   gap_samples)
        euler = sum(len(obj.data.vertices) - len(obj.data.edges) + len(obj.data.polygons) for obj in shells)
        checks.add(prototype_id + ": connected shell has through-opening topology", len(shells) == 1 and euler == 0,
                   {"shell_count": len(shells), "euler_characteristic": euler, "expected_genus": 1})
        sections = [_section_bounds(shells, root, z) for z in (10, 200, 400, 486)]
        checks.add(prototype_id + ": measured crown depth tapers from broad base",
                   all(sections) and sections[2]["depth_y"] < sections[0]["depth_y"] * .55 and
                   sections[-1]["depth_y"] < sections[0]["depth_y"] * .2 and span[2] / span[0] > 5,
                   sections)
        result.update({"portal_ray_probes": probes, "whole_building_portal_probes": exterior_probes,
                       "portal_halfwidth_samples": gap_samples, "shell_euler_characteristic": euler,
                       "cross_sections": sections})
    else:
        checks.add(prototype_id + ": measured narrow slab tower proportions",
                   span[0] / span[1] > 2.2 and span[2] / span[0] > 2.3,
                   {"length_to_depth": span[0] / span[1], "height_to_length": span[2] / span[0]})
        sections = [_section_bounds(shells, root, z) for z in (3, 20, 105)]
        checks.add(prototype_id + ": enclosed base is recessed under broad tower",
                   all(sections) and sections[0]["width_x"] < sections[1]["width_x"] * .97,
                   sections)
        result["cross_sections"] = sections
        result["concrete_facade"] = centre_point_facade_checks(objects, root, checks)
    return result


def validate_tower_comparison(checks):
    scene = bpy.data.scenes.get("PCG_Tower_Comparison")
    checks.add("readable tower comparison scene exists", scene is not None)
    if scene is None:
        return {}
    instances = [obj for obj in scene.objects if obj.instance_type == "COLLECTION" and obj.instance_collection]
    collections = {expected["collection"] for expected in TOWER_PROTOTYPES.values()}
    checks.add("comparison reuses two native tower collection instances", len(instances) == 2 and
               {obj.instance_collection.name for obj in instances} == collections)
    height = scene.get("comparison_height_m", 0)
    checks.add("comparison documents positive normalized display height", isinstance(height, (int, float)) and height > 0)
    records = []
    for instance in instances:
        native = [obj for obj in _children(instance.instance_collection) if obj.type == "MESH"]
        points = [instance.matrix_world @ (obj.matrix_world @ Vector(corner))
                  for obj in native for corner in obj.bound_box]
        measured_height = max((point.z for point in points), default=0) - min((point.z for point in points), default=0)
        checks.add(instance.name + ": native geometry scaled uniformly to documented comparison height",
                   bool(native) and min(instance.scale) > 0 and max(instance.scale) - min(instance.scale) < 1e-8 and
                   abs(measured_height - height) < .002 and abs(instance.get("display_height", 0) - height) < .002,
                   {"scale": list(instance.scale), "measured_height_m": measured_height, "documented_height_m": height})
        checks.add(instance.name + ": comparison instance does not duplicate prototype geometry",
                   instance.type == "EMPTY" and not instance.get("prototype_id") and
                   instance.get("source_prototype") in TOWER_PROTOTYPES)
        records.append({"instance": instance.name, "collection": instance.instance_collection.name,
                        "measured_display_height_m": measured_height, "scale": list(instance.scale)})
    return {"scene": scene.name, "comparison_height_m": height, "instances": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="Data/261006-PCG/references/261006-PCG-References.blend")
    parser.add_argument("--report")
    parser.add_argument("--export-baseline", help="Export accepted lowrise data signature before adding towers; refuses replacement")
    parser.add_argument("--baseline-manifest", help="Compare accepted lowrise model data against this JSON signature")
    parser.add_argument("--expect-towers", action="store_true", help="Require and validate two highrise references")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background:
        raise RuntimeError("Independent background process required; never run in the user's GUI")
    target = (ROOT / args.target).resolve()
    report_path = (ROOT / args.report).resolve() if args.report else None
    if not bpy.data.filepath or Path(bpy.data.filepath).resolve() != target:
        raise RuntimeError("Loaded file must match --target: " + str(target))
    before = hashlib.sha256(target.read_bytes()).hexdigest()
    if args.export_baseline:
        baseline_path = (ROOT / args.export_baseline).resolve()
        if baseline_path.exists():
            raise FileExistsError("Refusing to overwrite accepted lowrise baseline " + str(baseline_path))
        signature = lowrise_signature()
        after = hashlib.sha256(target.read_bytes()).hexdigest()
        if before != after:
            raise RuntimeError("Source bytes changed during baseline export")
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(json.dumps({"schema_version": 1, "source_file": str(target),
            "source_sha256": before, "read_only_blend": True,
            "signature_sha256": signature_hash(signature), "signature": signature},
            ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("__LOWRISE_BASELINE__" + json.dumps({"file": str(baseline_path),
            "signature_sha256": signature_hash(signature), "objects": len(signature["objects"]),
            "source_bytes_unchanged": True}))
        return
    if not args.report:
        raise ValueError("--report is required for validation")
    checks = Checks()
    report = {"schema_version": 2, "file": str(target), "blender_version": bpy.app.version_string,
              "timestamp_utc": datetime.now(timezone.utc).isoformat(), "read_only_blend": True,
              "source_sha256_before": before, "scene": SCENE_NAME, "prototypes": [], "checks": checks.results}
    error = None
    try:
        scene = bpy.data.scenes.get(SCENE_NAME)
        checks.add("reference scene exists", scene is not None)
        if scene:
            scene.view_layers[0].update()
            checks.add("four expected prototype IDs", {obj.get("prototype_id") for obj in scene.objects
                       if obj.type == "MESH" and obj.get("prototype_id")} == set(PROTOTYPES))
            for prototype_id, expected in PROTOTYPES.items():
                report["prototypes"].append(validate_prototype(prototype_id, expected, scene, checks))
        tower_scene = bpy.data.scenes.get(TOWER_SCENE_NAME)
        if args.expect_towers or tower_scene:
            checks.add("tower reference scene exists", tower_scene is not None)
            if tower_scene:
                tower_scene.view_layers[0].update()
                checks.add("two expected tower prototype IDs", {obj.get("prototype_id") for obj in tower_scene.objects
                           if obj.type == "MESH" and obj.get("prototype_id")} == set(TOWER_PROTOTYPES))
                for prototype_id, expected in TOWER_PROTOTYPES.items():
                    report["prototypes"].append(validate_prototype(prototype_id, expected, tower_scene, checks))
                report["tower_comparison"] = validate_tower_comparison(checks)
        if args.baseline_manifest:
            baseline_path = (ROOT / args.baseline_manifest).resolve()
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
            accepted = baseline["signature"]
            actual = lowrise_signature()
            checks.add("accepted lowrise baseline manifest valid", signature_hash(accepted) == baseline["signature_sha256"])
            checks.add("four accepted lowrise models, materials, metadata and placements unchanged",
                       signature_hash(actual) == baseline["signature_sha256"],
                       {"accepted": baseline["signature_sha256"], "actual": signature_hash(actual),
                        "top_level_differences": [key for key in actual if signature_hash(actual[key]) !=
                                                  signature_hash(accepted.get(key))]})
            report["lowrise_baseline"] = {"file": str(baseline_path), "signature_sha256": baseline["signature_sha256"],
                                          "current_signature_sha256": signature_hash(actual)}
        external_images = [{"name": image.name, "filepath": image.filepath, "source": image.source}
                           for image in bpy.data.images if image.source in ("FILE", "SEQUENCE", "MOVIE")]
        checks.add("no external image dependencies", not external_images, external_images)
        checks.add("no linked third-party data", len(bpy.data.libraries) == 0)
        checks.add("no geometry-node PCG recipe integration", not any(tree.bl_idname == "GeometryNodeTree"
                   for tree in bpy.data.node_groups))
        report["external_images"] = external_images
    except Exception:
        error = traceback.format_exc()
        checks.add("validator completed", False, error)
    after = hashlib.sha256(target.read_bytes()).hexdigest()
    checks.add("saved reference file bytes unchanged", before == after)
    report["source_sha256_after"] = after
    report["passed"] = not checks.failed
    report["summary"] = {"checks": len(checks.results), "passed_checks": len(checks.results) - len(checks.failed),
                         "failed_checks": len(checks.failed), "prototype_count": len(report["prototypes"]),
                         "mesh_objects": sum(p["mesh_objects"] for p in report["prototypes"]),
                         "triangles": sum(p["triangles"] for p in report["prototypes"])}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("__REFERENCE_VALIDATION__" + json.dumps({"passed": report["passed"], **report["summary"],
                                                "report": str(report_path)}))
    if checks.failed:
        for failed in checks.failed:
            print("FAILED: " + failed["name"] + " " + str(failed.get("detail", "")))
        raise RuntimeError("Architecture reference validation failed")


if __name__ == "__main__":
    main()
