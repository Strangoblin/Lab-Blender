"""Native module definitions for a standalone GN contract laboratory.

Only a new candidate is supported.  This is not a production building recipe,
does not replace any of the twelve stable recipes, and does not certify their
field/attribute compatibility.  Original salts/source mapping remain frozen in
their old engines; the laboratory modulo resolver has its own stated scope.

Example (root coordinates safety, recovery, and independent validation):
  blender --background --factory-startup --python <this-file> -- \
    --root <Lab-B> --output <Lab-B>/Data/261006-PCG/candidates/refactor-step2/PCG-Contracts-v1.blend --save
"""

from __future__ import annotations

import json
from pathlib import Path
import sys


ROOT_GROUP = "PCG_Contract_Lab_v1"
SCENE = "PCG_Contract_Lab"
PUBLIC_OUTPUTS = (
    "Geometry", "Shell", "Details", "Body Shell", "Essential Structure",
    "Surface", "Hosts", "Resolved State",
)


def _imports(root):
    scripts = root / ".agents/agents/blender-agent/scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    from pcg.gn.graph import Graph, install_unit_cubes
    return Graph, install_unit_cubes


def _schema(graph, geometry):
    return graph.store(geometry, "pcg_core_schema_version", "INT", 1)


def _descriptor(graph, geometry, size, *, role, slot, support=-1):
    geometry = _schema(graph, geometry)
    for name, kind, value in (
        ("pcg_core_nominal_size", "FLOAT_VECTOR", size),
        ("pcg_core_rotation", "FLOAT_VECTOR", (0.0, 0.0, 0.0)),
        ("pcg_core_role", "INT", role),
        ("pcg_core_semantic_slot", "INT", slot),
        ("pcg_core_support_slot", "INT", support),
    ):
        geometry = graph.store(geometry, name, kind, value)
    return geometry


def build_resolve(Graph):
    inputs = [
        ("Width", "Float", 4.0), ("Depth", "Float", 3.0), ("Height", "Float", 3.0),
        ("Enabled", "Bool", True), ("Origin", "Vector", (0.0, 0.0, 0.0)),
        ("Recipe ID", "Int", 1000), ("Surface Seed", "Int", 0), ("Structure Seed", "Int", 0),
        ("Structure Salt", "Int", 8100), ("Surface Salt", "Int", 9000),
    ]
    outputs = inputs[:7] + [("Structure State", "Int"), ("Surface Salt", "Int"), ("State", "Geometry")]
    graph = Graph("PCG_Core_Resolve_v1", inputs, outputs,
                  description="Laboratory-only effective sizes, three lawful states, explicit one-point diagnostics.")
    incoming = graph.input.outputs
    sizes = {key: graph.math("MAXIMUM", incoming[key], 1.0, label=f"Effective {key}: >= 1m")
             for key in ("Width", "Depth", "Height")}
    for key, value in sizes.items():
        graph.out(key, value)
    for key in ("Enabled", "Origin", "Recipe ID", "Surface Seed", "Surface Salt"):
        graph.out(key, incoming[key])
    salted = graph.integer("ADD", incoming["Structure Seed"], incoming["Structure Salt"],
                           label="Laboratory namespace: seed + salt; not production RNG")
    state_id = graph.integer("FLOORED_MODULO", salted, 3, label="Laboratory lawful state modulo 3")
    graph.out("Structure State", state_id)
    clamps = [graph.compare("LESS_THAN", incoming[k], 1.0, kind="FLOAT") for k in sizes]
    clamped = graph.boolean("OR", graph.boolean("OR", clamps[0], clamps[1]), clamps[2])
    fallback = graph.switch("INT", clamped, 0, 1)
    error = graph.switch("INT", incoming["Enabled"], 2, 0)
    state = graph.one_point(incoming["Origin"], label="Exactly one POINT State packet")
    for name, kind, value in (
        ("pcg_core_schema_version", "INT", 1), ("pcg_core_rule_version", "INT", 1),
        ("pcg_core_assets_version", "INT", 1), ("pcg_core_recipe_id", "INT", incoming["Recipe ID"]),
        ("pcg_core_valid", "BOOLEAN", incoming["Enabled"]), ("pcg_core_error_code", "INT", error),
        ("pcg_core_fallback", "INT", fallback), ("pcg_core_structure_state", "INT", state_id),
        ("pcg_core_surface_seed", "INT", incoming["Surface Seed"]),
        ("pcg_core_structure_seed", "INT", incoming["Structure Seed"]),
        ("pcg_core_structure_salt", "INT", incoming["Structure Salt"]),
        ("pcg_core_surface_salt", "INT", incoming["Surface Salt"]),
    ):
        state = graph.store(state, name, kind, value)
    for key, value in sizes.items():
        state = graph.store(state, "pcg_core_requested_" + key.lower(), "FLOAT", incoming[key])
        state = graph.store(state, "pcg_core_effective_" + key.lower(), "FLOAT", value)
    graph.out("State", state)
    graph.tree["pcg_core_resolver_scope"] = "lab modulo(seed+salt,3), no production RNG or source-id adapter"
    return graph.tree


def build_layout(Graph):
    graph = Graph(
        "PCG_Core_Layout_v1",
        [("Width", "Float", 4.0), ("Depth", "Float", 3.0), ("Height", "Float", 3.0),
         ("Origin", "Vector", (0.0, 0.0, 0.0)), ("Structure State", "Int", 0), ("Enabled", "Bool", True)],
        [(n, "Geometry") for n in ("Body Domain", "Facade Cells", "Roof Domain", "Support Slots", "Attachment Domain")],
        description="Generic laboratory descriptor domains; no surface choices or production building law.",
    )
    incoming = graph.input.outputs
    width, depth, height, origin = [incoming[n] for n in ("Width", "Depth", "Height", "Origin")]
    state = incoming["Structure State"]
    state1 = graph.compare("EQUAL", state, 1, label="Complete balcony + support state")
    state2 = graph.compare("EQUAL", state, 2, label="Complete rooftop platform + equipment state")

    def point(x, y, z, label):
        return graph.one_point(graph.vector_add(origin, graph.vector(x, y, z)), label=label)

    body = point(0, 0, graph.math("MULTIPLY", height, 0.5), "Body descriptor")
    body = _descriptor(graph, body, graph.vector(width, depth, height), role=0, slot=0)
    front_y = graph.math("MULTIPLY", depth, -0.5)
    facade_y = graph.math("SUBTRACT", front_y, 0.05)
    facade_start = graph.vector_add(origin, graph.vector(graph.math("MULTIPLY", width, -0.25), facade_y,
                                                         graph.math("MULTIPLY", height, 0.5)))
    facade = graph.point_line(3, facade_start, graph.vector(graph.math("MULTIPLY", width, 0.25), 0, 0),
                              label="Three stable facade slots")
    index = graph.node("GeometryNodeInputIndex", "Temporary facade-domain coordinate").outputs["Index"]
    facade = _descriptor(graph, facade, (0.65, 0.12, 1.0), role=1, slot=index)

    roof = point(0, 0, graph.math("ADD", height, 0.1), "Roof-cap descriptor")
    roof = _descriptor(graph, roof, graph.vector(graph.math("ADD", width, 0.4),
                                                 graph.math("ADD", depth, 0.4), 0.2), role=6, slot=20)
    balcony_y = graph.math("SUBTRACT", front_y, 0.4)
    post_start = graph.vector_add(origin, graph.vector(-0.8, balcony_y, 0.45))
    posts = graph.point_line(2, post_start, (1.6, 0.0, 0.0), label="Balcony support slots 40 and 41")
    post_slot = graph.integer("ADD", index, 40)
    posts = _descriptor(graph, posts, (0.15, 0.15, 0.9), role=10, slot=post_slot)
    posts = graph.store(posts, "pcg_core_support_slot", "INT", post_slot)
    platform = point(0, 0, graph.math("ADD", height, 0.3), "Equipment support slot 42")
    platform = _descriptor(graph, platform, (1.4, 1.0, 0.2), role=8, slot=42, support=42)
    support = graph.join(graph.switch("GEOMETRY", state1, true=posts),
                         graph.switch("GEOMETRY", state2, true=platform), label="Legal state's support domain")
    balcony = point(0, balcony_y, 1.0, "Balcony slab supported at bottom z=.9")
    balcony = _descriptor(graph, balcony, (2.0, 0.8, 0.2), role=10, slot=10, support=40)
    equipment = point(0, 0, graph.math("ADD", height, 0.8), "Equipment supported by platform top")
    equipment = _descriptor(graph, equipment, (0.8, 0.6, 0.8), role=8, slot=11, support=42)
    attachment = graph.join(graph.switch("GEOMETRY", state1, true=balcony),
                            graph.switch("GEOMETRY", state2, true=equipment), label="Legal state's attachments")
    for name, domain in (("Body Domain", body), ("Facade Cells", facade), ("Roof Domain", roof),
                          ("Support Slots", support), ("Attachment Domain", attachment)):
        graph.out(name, graph.switch("GEOMETRY", incoming["Enabled"], true=domain,
                                     label=f"Enabled {name}"))
    return graph.tree


def build_boundary(Graph, install):
    graph = Graph("PCG_Core_Boundary_v1", [("Body Domain", "Geometry")],
                  [("Body Shell", "Geometry"), ("Instances", "Geometry")],
                  description="Explicit closed cube primitive at each body descriptor; closure belongs here.")
    body, instances = install(graph, graph.input.outputs["Body Domain"], label="Boundary")
    body = graph.store(body, "pcg_core_material_role", "INT", 10, domain="FACE")
    graph.out("Body Shell", body)
    graph.out("Instances", instances)
    return graph.tree


def build_essential(Graph, install):
    graph = Graph("PCG_Core_Essential_v1",
                  [("Roof Domain", "Geometry"), ("Support Slots", "Geometry"), ("Attachment Domain", "Geometry")],
                  [("Essential Structure", "Geometry"), ("Instances", "Geometry")],
                  description="Install complete roof/support/attachment domains; no independent part randomization.")
    geometries, instances = [], []
    for name in ("Roof Domain", "Support Slots", "Attachment Domain"):
        realized, unrealized = install(graph, graph.input.outputs[name], label=name)
        geometries.append(realized)
        instances.append(unrealized)
    essential = graph.join(*geometries, label="Essential components; no global Boolean or weld")
    essential = graph.store(essential, "pcg_core_material_role", "INT", 20, domain="FACE")
    graph.out("Essential Structure", essential)
    graph.out("Instances", graph.join(*instances))
    return graph.tree


def build_hosts(Graph, probe):
    graph = Graph("PCG_Core_Hosts_v1",
                  [("Facade Cells", "Geometry"), ("Attachment Domain", "Geometry"),
                   ("Recipe ID", "Int", 1000), ("State", "Geometry")],
                  [("Hosts", "Geometry")],
                  description="Publish complete stable semantic addresses; Index stays local to declared descriptor domain.")
    hosts = graph.join(graph.input.outputs["Facade Cells"], graph.input.outputs["Attachment Domain"],
                       label="Stable facade addresses plus legal-state attachment hosts")
    slot, _ = graph.named("pcg_core_semantic_slot", "INT")
    role, _ = graph.named("pcg_core_role", "INT")
    is_window = graph.compare("EQUAL", role, 1)
    family = graph.switch("INT", is_window, -1, 1)
    for name, kind, value in (
        ("pcg_core_schema_version", "INT", 1),
        ("pcg_core_recipe_id", "INT", graph.input.outputs["Recipe ID"]),
        ("pcg_core_wing", "INT", 0), ("pcg_core_facade", "INT", 0),
        ("pcg_core_unit", "INT", 0), ("pcg_core_floor", "INT", 0),
        ("pcg_core_address_valid", "BOOLEAN", graph.compare("GREATER_EQUAL", graph.input.outputs["Recipe ID"], 0)),
        ("pcg_core_opening_slot", "INT", graph.switch("INT", is_window, -1, slot)),
        ("pcg_core_roof_slot", "INT", graph.switch("INT", graph.compare("EQUAL", role, 8), -1, 20)),
        ("pcg_core_clearance", "FLOAT_VECTOR", (0.05, 0.05, 0.05)),
        ("pcg_core_family_id", "INT", family),
    ):
        hosts = graph.store(hosts, name, kind, value)
    context = graph.group(probe, "Correct State sample and explicit wrong-context diagnostics",
                          **{"Geometry": hosts, "State": graph.input.outputs["State"]})
    graph.out("Hosts", context.outputs["Geometry"])
    return graph.tree


def build_surface(Graph, install):
    graph = Graph("PCG_Core_Surface_v1",
                  [("Hosts", "Geometry"), ("Surface Seed", "Int", 0), ("Surface Salt", "Int", 9000)],
                  [("Surface", "Geometry"), ("Instances", "Geometry")],
                  description="Only actual window-family hosts receive superficial laboratory window blocks.")
    role, _ = graph.named("pcg_core_role", "INT")
    address_valid, _ = graph.named("pcg_core_address_valid", "BOOLEAN")
    family, _ = graph.named("pcg_core_family_id", "INT")
    delete = graph.node("GeometryNodeDeleteGeometry", "Compatibility: remove every non-window host", domain="POINT")
    graph.put(delete.inputs["Geometry"], graph.input.outputs["Hosts"])
    compatible = graph.boolean("AND", graph.compare("EQUAL", role, 1), address_valid)
    compatible = graph.boolean("AND", compatible, graph.compare("EQUAL", family, 1))
    graph.put(delete.inputs["Selection"], graph.boolean("NOT", compatible))
    hosts = delete.outputs["Geometry"]
    slot, _ = graph.named("pcg_core_semantic_slot", "INT")
    random = graph.node("FunctionNodeRandomValue", "Surface-only native random channel", data_type="FLOAT")
    graph.put(random.inputs["Min"], 0.65)
    graph.put(random.inputs["Max"], 0.95)
    graph.put(random.inputs["ID"], slot)
    seed = graph.integer("ADD", graph.input.outputs["Surface Seed"], graph.input.outputs["Surface Salt"])
    graph.put(random.inputs["Seed"], seed)
    hosts = graph.store(hosts, "pcg_core_surface_variant", "FLOAT", random.outputs["Value"])
    # Use the captured attribute for size.  Re-evaluating a random field after
    # Realize would move it into a different evaluation domain.
    variant, _ = graph.named("pcg_core_surface_variant", "FLOAT")
    size = graph.vector(variant, 0.12, graph.math("ADD", variant, 0.25))
    hosts = graph.store(hosts, "pcg_core_nominal_size", "FLOAT_VECTOR", size)
    surface, instances = install(graph, hosts, label="Surface")
    surface = graph.store(surface, "pcg_core_material_role", "INT", 30, domain="FACE")
    graph.out("Surface", surface)
    graph.out("Instances", instances)
    return graph.tree


def build_material(Graph):
    graph = Graph("PCG_Core_Material_v1",
                  [("Body Shell", "Geometry"), ("Essential Structure", "Geometry"), ("Surface", "Geometry"),
                   ("Body Material", "Material"), ("Cap Material", "Material"), ("Surface Material", "Material")],
                  [(n, "Geometry") for n in ("Body Shell", "Essential Structure", "Surface")],
                  description="Explicit role materials; no ObjectInfo/slot scanning or inferred cap material.")
    for geometry_name, material_name in (("Body Shell", "Body Material"),
                                          ("Essential Structure", "Cap Material"), ("Surface", "Surface Material")):
        node = graph.node("GeometryNodeSetMaterial", f"Explicit {material_name}")
        graph.put(node.inputs["Geometry"], graph.input.outputs[geometry_name])
        graph.put(node.inputs["Material"], graph.input.outputs[material_name])
        graph.out(geometry_name, node.outputs["Geometry"])
    return graph.tree


def build_assembly(Graph):
    graph = Graph("PCG_Core_Assembly_v1",
                  [(n, "Geometry") for n in ("Body Shell", "Essential Structure", "Surface", "Hosts", "State")],
                  [(n, "Geometry") for n in PUBLIC_OUTPUTS],
                  description="Join-only eight-output assembly; no boundary repair, Boolean, merge, or recipe rule.")
    incoming = graph.input.outputs
    shell = incoming["Body Shell"]
    details = graph.join(incoming["Essential Structure"], incoming["Surface"], label="Details = Essential + Surface")
    all_geometry = graph.join(shell, details, label="Geometry = Body + Details")
    for name, value in (
        ("Geometry", all_geometry), ("Shell", shell), ("Details", details),
        ("Body Shell", incoming["Body Shell"]), ("Essential Structure", incoming["Essential Structure"]),
        ("Surface", incoming["Surface"]), ("Hosts", incoming["Hosts"]), ("Resolved State", incoming["State"]),
    ):
        graph.out(name, value)
    return graph.tree


def build_root(Graph, modules):
    inputs = [
        ("Width", "Float", 4.0), ("Depth", "Float", 3.0), ("Height", "Float", 3.0),
        ("Enabled", "Bool", True), ("Origin", "Vector", (0.0, 0.0, 0.0)),
        ("Recipe ID", "Int", 1000), ("Surface Seed", "Int", 0), ("Structure Seed", "Int", 0),
        ("Structure Salt", "Int", 8100), ("Surface Salt", "Int", 9000),
        ("Body Material", "Material"), ("Cap Material", "Material"), ("Surface Material", "Material"),
    ]
    graph = Graph(ROOT_GROUP, inputs, [(n, "Geometry") for n in PUBLIC_OUTPUTS],
                  description="Standalone experimental contract pipeline, not one of the twelve production recipes.")
    incoming = graph.input.outputs
    resolve = graph.group(modules["Resolve"], "01 Resolve: constants and lawful complete state",
                          **{s[0]: incoming[s[0]] for s in inputs[:10]})
    layout = graph.group(modules["Layout"], "02 Layout: explicit descriptor domains",
                         **{n: resolve.outputs[n] for n in ("Width", "Depth", "Height", "Origin", "Structure State", "Enabled")})
    boundary = graph.group(modules["Boundary"], "03 Boundary: closed body only",
                           **{"Body Domain": layout.outputs["Body Domain"]})
    essential = graph.group(modules["Essential"], "04 Essential: declared support and attachments",
                            **{n: layout.outputs[n] for n in ("Roof Domain", "Support Slots", "Attachment Domain")})
    hosts = graph.group(modules["Hosts"], "05 Hosts: semantic addresses and State sample",
                        **{"Facade Cells": layout.outputs["Facade Cells"],
                           "Attachment Domain": layout.outputs["Attachment Domain"],
                           "Recipe ID": resolve.outputs["Recipe ID"], "State": resolve.outputs["State"]})
    surface = graph.group(modules["Surface"], "06 Surface: compatible hosts only",
                          **{"Hosts": hosts.outputs["Hosts"], "Surface Seed": resolve.outputs["Surface Seed"],
                             "Surface Salt": resolve.outputs["Surface Salt"]})
    material = graph.group(modules["Material"], "07 Material: explicit role inputs",
                           **{"Body Shell": boundary.outputs["Body Shell"],
                              "Essential Structure": essential.outputs["Essential Structure"],
                              "Surface": surface.outputs["Surface"],
                              **{n: incoming[n] for n in ("Body Material", "Cap Material", "Surface Material")}})
    assembly = graph.group(modules["Assembly"], "08 Assembly: Join-only outputs",
                           **{"Body Shell": material.outputs["Body Shell"],
                              "Essential Structure": material.outputs["Essential Structure"],
                              "Surface": material.outputs["Surface"], "Hosts": hosts.outputs["Hosts"],
                              "State": resolve.outputs["State"]})
    stages = (resolve, layout, boundary, essential, hosts, surface, material, assembly)
    for i, node in enumerate(stages):
        node.location = (i * 300, 0 if i not in (3, 4) else -(i - 2) * 300)
        node.width = 245
    graph.input.location = (-400, 0)
    graph.output.location = (2500, 0)
    for name in PUBLIC_OUTPUTS:
        graph.out(name, assembly.outputs[name])
    graph.tree["pcg_core_pipeline"] = "Resolve -> Layout -> Boundary/Essential/Hosts -> Surface -> Material -> Assembly"
    return graph.tree


def _material(name, color):
    import bpy
    if bpy.data.materials.get(name):
        raise ValueError(f"Refusing to replace material: {name}")
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*color, 1.0)
    material.use_nodes = True
    principled = material.node_tree.nodes.get("Principled BSDF")
    principled.inputs["Base Color"].default_value = (*color, 1.0)
    principled.inputs["Roughness"].default_value = 0.7
    return material


def _modifier_inputs(modifier, tree, values):
    from pcg.core.rna import interface_sockets, set_modifier_value
    if modifier.node_group is not tree:
        raise ValueError("Typed input assignment must target the declared tree")
    sockets = interface_sockets(tree)
    unknown = set(values) - set(sockets)
    if unknown:
        raise ValueError("Unknown declared input: " + ", ".join(sorted(unknown)))
    for name, socket in sockets.items():
        if name in values:
            set_modifier_value(modifier, socket, values[name])
        elif hasattr(socket, "default_value"):
            set_modifier_value(modifier, socket, socket.default_value)


def build_lab(root):
    """Construct data only, in an unsaved factory-startup Blender process."""
    import bpy
    from mathutils import Vector

    if bpy.data.filepath:
        raise ValueError("Contract lab requires a fresh unsaved process; existing .blend is read-only")
    if bpy.data.scenes.get(SCENE):
        raise ValueError("Contract lab already exists; do not rebuild over current state")
    Graph, install = _imports(root)
    from pcg.gn.contract_probe import build_contract_probe
    probe = build_contract_probe()
    modules = {"Resolve": build_resolve(Graph), "Layout": build_layout(Graph),
               "Boundary": build_boundary(Graph, install), "Essential": build_essential(Graph, install),
               "Hosts": build_hosts(Graph, probe), "Surface": build_surface(Graph, install),
               "Material": build_material(Graph), "Assembly": build_assembly(Graph)}
    tree = build_root(Graph, modules)
    scene = bpy.data.scenes.new(SCENE)
    bpy.context.window.scene = scene
    materials = {
        "Body Material": _material("PCG_Lab_Body", (0.58, 0.40, 0.25)),
        "Cap Material": _material("PCG_Lab_Cap", (0.22, 0.25, 0.28)),
        "Surface Material": _material("PCG_Lab_Surface", (0.08, 0.31, 0.46)),
    }
    cases = {
        "Lab_Default": {}, "Lab_Surface_1": {"Surface Seed": 1}, "Lab_Surface_2": {"Surface Seed": 2},
        "Lab_State_1": {"Structure Seed": 1}, "Lab_State_2": {"Structure Seed": 2},
        "Lab_Origin": {"Origin": (6.0, -4.0, 1.0)},
        "Lab_Clamped": {"Width": 0.1, "Depth": 0.2, "Height": -3.0},
        "Lab_Disabled": {"Enabled": False},
    }
    samples = {}
    for index, (name, params) in enumerate(cases.items()):
        mesh = bpy.data.meshes.new(name + "_Input")
        obj = bpy.data.objects.new(name, mesh)
        scene.collection.objects.link(obj)
        # Object display placement is independent of the pipeline Origin.
        obj.location = ((index % 3) * 7.0, (index // 3) * 7.0, 0.0)
        modifier = obj.modifiers.new("Contract Pipeline", "NODES")
        modifier.node_group = tree
        _modifier_inputs(modifier, tree, {**materials, **params})
        obj["pcg_core_sample"] = json.dumps(params, sort_keys=True)
        samples[name] = params

    # Standalone typed modifier field demonstration, not in the eight output
    # production-compatible root interface. State source remains explicit.
    state_wrapper = Graph("PCG_Core_Lab_State_Source_v1", [], [("Geometry", "Geometry")],
                          description="Fixed one-point State source for separate field context fixture.")
    resolver = state_wrapper.group(modules["Resolve"], "Default source State")
    state_wrapper.out("Geometry", resolver.outputs["State"])
    state_mesh = bpy.data.meshes.new("Lab_Field_State_Input")
    state_obj = bpy.data.objects.new("Lab_Field_State", state_mesh)
    scene.collection.objects.link(state_obj)
    state_mod = state_obj.modifiers.new("Explicit State Source", "NODES")
    state_mod.node_group = state_wrapper.tree
    state_obj.hide_render = True
    state_obj.hide_viewport = True

    field_wrapper = Graph("PCG_Core_Lab_Field_Modifier_v1",
                          [("Geometry", "Geometry"), ("Constant Float", "Float", 2.25), ("Field Float", "Float", 1.5)],
                          [("Geometry", "Geometry")], description="Separate modifier native constant/field proof.")
    for socket in field_wrapper.tree.interface.items_tree:
        if socket.item_type == "SOCKET" and socket.in_out == "INPUT" and socket.name == "Field Float":
            socket.force_non_field = False
    info = field_wrapper.node("GeometryNodeObjectInfo", "Explicit laboratory State source", transform_space="ORIGINAL")
    info.inputs["Object"].default_value = state_obj
    call = field_wrapper.group(probe, "Field context fixture",
                               **{"Geometry": field_wrapper.input.outputs["Geometry"],
                                  "State": info.outputs["Geometry"],
                                  "Constant Float": field_wrapper.input.outputs["Constant Float"],
                                  "Field Float": field_wrapper.input.outputs["Field Float"]})
    field_wrapper.out("Geometry", call.outputs["Geometry"])
    field_mesh = bpy.data.meshes.new("Lab_Field_Probe_Input")
    field_mesh.from_pydata([(0, 0, 0), (1, 0, 0), (2, 0, 0)], [], [])
    attr = field_mesh.attributes.new("lab_field_source", "FLOAT", "POINT")
    for value, item in zip((1.0, 2.0, 3.0), attr.data):
        item.value = value
    field_obj = bpy.data.objects.new("Lab_Field_Probe", field_mesh)
    scene.collection.objects.link(field_obj)
    field_mod = field_obj.modifiers.new("Native Field Fixture", "NODES")
    field_mod.node_group = field_wrapper.tree
    from pcg.core.rna import interface_sockets, set_modifier_attribute
    _modifier_inputs(field_mod, field_wrapper.tree, {})
    set_modifier_attribute(field_mod, interface_sockets(field_wrapper.tree)["Field Float"], "lab_field_source")
    field_obj.hide_render = True

    camera_data = bpy.data.cameras.new("PCG_Lab_Camera")
    camera = bpy.data.objects.new("PCG_Lab_Camera", camera_data)
    scene.collection.objects.link(camera)
    camera.location = (31, -35, 31)
    camera.rotation_euler = (Vector((8, 5, 2)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 38
    scene.camera = camera
    light_data = bpy.data.lights.new("PCG_Lab_Key", "AREA")
    light_data.energy = 3000
    light_data.shape = "DISK"
    light_data.size = 18
    light = bpy.data.objects.new("PCG_Lab_Key", light_data)
    scene.collection.objects.link(light)
    light.location = (0, -15, 25)
    light.rotation_euler = (Vector((8, 5, 0)) - light.location).to_track_quat("-Z", "Y").to_euler()
    world = bpy.data.worlds.new("PCG_Lab_World")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.35, 0.35, 0.35, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6
    scene.world = world
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    scene.render.resolution_percentage = 100
    metadata = {
        "schema": "pcg-contract-lab-v1", "root_group": ROOT_GROUP, "scene": SCENE,
        "experimental_recipe_id": 1000, "samples": samples,
        "modules": {name: module.name for name, module in modules.items()},
        "field_probe": field_obj.name,
        "scope": "Standalone minimal native contracts; no production model migration or RNG compatibility certification",
        "state_profile": "W/D/experimental Height; production floors/units/full state profile not implemented",
        "random": {"structure": "lab FLOORED_MODULO(StructureSeed+StructureSalt,3)",
                   "surface": "native RandomValue FLOAT [.65,.95], ID semantic_slot, Seed SurfaceSeed+SurfaceSalt",
                   "production": "Legacy algorithms/source salts untouched; adapters and recipe mapping future"},
    }
    scene["pcg_core_lab"] = json.dumps(metadata, sort_keys=True)
    tree["pcg_core_lab"] = json.dumps({"schema": metadata["schema"], "scope": metadata["scope"]}, sort_keys=True)
    bpy.context.view_layer.update()
    return metadata


