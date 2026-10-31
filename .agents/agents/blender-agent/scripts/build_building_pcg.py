"""Create the isolated building-PCG test scene from factory startup.

Blender Python only. Invoke with --background --factory-startup
--python-exit-code 1 --python this_script --
--target Data/261006-PCG/reviews/261006-PCG-base-rebuild.blend.
Refuses to replace an existing target or modify an already opened .blend.
The generated Geometry Nodes remain editable; no add-on is required.
"""

import argparse
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector


ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / "AGENTS.md").is_file() and (p / ".agents").is_dir())
PCG_ROOT = ROOT / "Data" / "261006-PCG"


def pcg_output_allowed(target):
    """Allow packaged PCG files and explicit legacy Data-level destinations."""
    target = Path(target).resolve()
    return target.suffix.lower() == ".blend" and (
        target.is_relative_to(PCG_ROOT.resolve())
        or target.parent == (ROOT / "Data").resolve())


def pcg_catalog_path(target, suffix=".catalog.json"):
    """Keep accepted catalogs in catalogs/, and review sidecars by the review."""
    target = Path(target).resolve()
    if target.name in {"261006-PCG.blend", "261006-PCG-References.blend"} and (
            target.parent in {PCG_ROOT.resolve(), (PCG_ROOT / "references").resolve(),
                              (ROOT / "Data").resolve()}):
        return PCG_ROOT / "catalogs" / (target.stem + suffix)
    return target.with_suffix(suffix)


class Graph:
    def __init__(self, name, inputs, outputs):
        self.tree = bpy.data.node_groups.new(name, "GeometryNodeTree")
        self.tree.use_fake_user = True
        self.index = 0
        for direction, specs in (("INPUT", inputs), ("OUTPUT", outputs)):
            for spec in specs:
                name, kind, *settings = spec
                socket = self.tree.interface.new_socket(
                    name=name, in_out=direction, socket_type="NodeSocket" + kind)
                if settings:
                    socket.default_value = settings[0]
                if len(settings) > 1:
                    socket.min_value, socket.max_value = settings[1:3]
                if len(settings) > 3:
                    socket.description = settings[3]
        self.inp = self.node("NodeGroupInput", "Parameters")
        self.out = self.node("NodeGroupOutput", "Result")

    def node(self, kind, label, **properties):
        node = self.tree.nodes.new(kind)
        node.label = label
        node.name = label
        node.width = 205
        for key, value in properties.items():
            setattr(node, key, value)
        node.location = ((self.index // 6) * 270, -(self.index % 6) * 250)
        self.index += 1
        return node

    def put(self, node, socket, value):
        target = node.inputs[socket]
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, target)
        else:
            target.default_value = value
        return node

    def math(self, op, a, b=None, label=None):
        n = self.node("ShaderNodeMath", label or op, operation=op)
        self.put(n, 0, a)
        if b is not None:
            self.put(n, 1, b)
        return n.outputs["Value"]

    def boolean(self, op, a, b=None, label=None):
        n = self.node("FunctionNodeBooleanMath", label or op, operation=op)
        self.put(n, 0, a)
        if b is not None:
            self.put(n, 1, b)
        return n.outputs[0]

    def vector(self, x=0.0, y=0.0, z=0.0, label="Vector"):
        n = self.node("ShaderNodeCombineXYZ", label)
        for key, val in zip(("X", "Y", "Z"), (x, y, z)):
            self.put(n, key, val)
        return n.outputs["Vector"]

    def split(self, vector, label="Components"):
        n = self.node("ShaderNodeSeparateXYZ", label)
        self.put(n, "Vector", vector)
        return n.outputs

    def switch(self, kind, condition, no=None, yes=None, label="Choose"):
        n = self.node("GeometryNodeSwitch", label, input_type=kind)
        self.put(n, "Switch", condition)
        if no is not None:
            self.put(n, "False", no)
        if yes is not None:
            self.put(n, "True", yes)
        return n.outputs["Output"]

    def join(self, geometries, label="Join patches"):
        n = self.node("GeometryNodeJoinGeometry", label)
        for geo in geometries:
            self.put(n, "Geometry", geo)
        return n.outputs["Geometry"]

    def material(self, geometry, material, label):
        n = self.node("GeometryNodeSetMaterial", label)
        self.put(n, "Geometry", geometry)
        self.put(n, "Material", material)
        return n.outputs["Geometry"]

    def finish(self, values):
        for name, value in values.items():
            self.put(self.out, name, value)
        self.inp.location = (-340, 0)
        self.out.location = (((self.index + 5) // 6) * 270 + 80, 0)
        return self.tree


def material(name, color, roughness=0.55, metallic=0.0, wood=False, emission=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, 1.0)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission
    if wood:
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        coord = nodes.new("ShaderNodeTexCoord")
        scale = nodes.new("ShaderNodeVectorMath")
        scale.operation = "MULTIPLY"
        scale.inputs[1].default_value = (1.8, 1.8, 28.0)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 2.0
        noise.inputs["Detail"].default_value = 2.0
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (*(c * 0.5 for c in color), 1)
        ramp.color_ramp.elements[1].color = (*(min(c * 1.3, 1) for c in color), 1)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.2
        bump.inputs["Distance"].default_value = 0.035
        links.new(coord.outputs["Object"], scale.inputs[0])
        links.new(scale.outputs["Vector"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        for i, n in enumerate((coord, scale, noise, ramp, bump)):
            n.location = (-950 + i * 190, -100)
    return mat


def patch(name, kind, style, mats, collection):
    """Open-boundary surface patch: only its perimeter is open, on the cell edge.

    Outward local normal +Y. All ring winding stays consistent. Glass seals
    the recess rather than leaving a hole or overlapping a complete wall.
    """
    vertices, faces, indices = [], [], []

    def ring(xhalf, zhalf, y, zcenter=0):
        start = len(vertices)
        vertices.extend([(-xhalf, y, zcenter - zhalf),
                         (-xhalf, y, zcenter + zhalf),
                         (xhalf, y, zcenter + zhalf),
                         (xhalf, y, zcenter - zhalf)])
        return list(range(start, start + 4))

    outer = ring(0.5, 0.5, 0.0)
    if kind == "Blank":
        faces.append(tuple(outer))
        indices.append(0)
    else:
        if kind == "Door":
            xhalf, zhalf, zcenter = 0.30, 0.42, -0.04
        else:
            xhalf, zhalf = [(0.445, 0.425), (0.32, 0.31), (0.32, 0.29)][style]
            zcenter = 0.0
        rim = ring(xhalf, zhalf, 0.0, zcenter)
        inner = ring(xhalf - 0.04, zhalf - 0.04, 0.025, zcenter)
        recess = ring(xhalf - 0.04, zhalf - 0.04, -0.065, zcenter)
        for a, b, mi in ((outer, rim, 0), (rim, inner, 1), (inner, recess, 1)):
            for i in range(4):
                j = (i + 1) % 4
                faces.append((a[i], a[j], b[j], b[i]))
                indices.append(mi)
        faces.append(tuple(recess))
        indices.append(2 if kind == "Window" else 3)
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(vertices, [], faces)
    for mat in mats:
        mesh.materials.append(mat)
    for polygon, mi in zip(mesh.polygons, indices):
        polygon.material_index = mi
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.hide_render = True
    obj.hide_set(True)
    obj["PCG role"] = "Surface patch; local +Y outward; open cell perimeter welds to neighbors"
    return obj


def make_grid():
    g = Graph("PCG_01_GridDomain", [
        ("Style", "Int", 0), ("Width Bays", "Int", 6),
        ("Depth Bays", "Int", 5), ("Floors", "Int", 24),
        ("Bay Width", "Float", 3.0), ("Floor Height", "Float", 3.4)], [
        ("Domain", "Geometry"), ("Width", "Float"), ("Depth", "Float"),
        ("Height", "Float"), ("X Segments", "Int"), ("X Tile Width", "Float")])
    p = g.inp.outputs
    cabin = g.math("GREATER_THAN", p["Style"], 1.5, "Cabin needs ridge-aligned X sampling")
    factor = g.switch("INT", cabin, 1, 2, "Double X cells for cabin ridge")
    nx = g.math("MULTIPLY", p["Width Bays"], factor, "X boundary cells")
    width = g.math("MULTIPLY", p["Width Bays"], p["Bay Width"], "Width = bays x spacing")
    depth = g.math("MULTIPLY", p["Depth Bays"], p["Bay Width"], "Depth = bays x spacing")
    height = g.math("MULTIPLY", p["Floors"], p["Floor Height"], "Eave / flat-roof height")
    tile = g.math("DIVIDE", p["Bay Width"], factor, "X patch width")
    cube = g.node("GeometryNodeMeshCube", "Rectangular occupied-domain BOUNDARY only")
    g.put(cube, "Size", g.vector(width, depth, height, "Domain dimensions"))
    g.put(cube, "Vertices X", g.math("ADD", nx, 1))
    g.put(cube, "Vertices Y", g.math("ADD", p["Depth Bays"], 1))
    g.put(cube, "Vertices Z", g.math("ADD", p["Floors"], 1))
    shift = g.node("GeometryNodeTransform", "Ground at z=0")
    g.put(shift, "Geometry", cube.outputs["Mesh"])
    g.put(shift, "Translation", g.vector(z=g.math("MULTIPLY", height, 0.5)))
    g.tree.description = "Structured surface domain of a full rectangular occupancy; interior cells are never meshed."
    return g.finish({"Domain": shift.outputs["Geometry"], "Width": width,
                     "Depth": depth, "Height": height, "X Segments": nx, "X Tile Width": tile})


def make_facade(assets):
    g = Graph("PCG_02_FacadeFill", [
        ("Domain", "Geometry"), ("Style", "Int", 0),
        ("X Tile Width", "Float", 3), ("Bay Width", "Float", 3),
        ("Floor Height", "Float", 3.4), ("Seed", "Int", 7),
        ("Window Probability", "Float", 1.0)], [("Instances", "Geometry")])
    p = g.inp.outputs
    normal = g.node("GeometryNodeInputNormal", "Domain face normal")
    capture = g.node("GeometryNodeCaptureAttribute", "Preserve normals across Face to Point", domain="FACE")
    capture.capture_items.new("VECTOR", "Face Normal")
    g.put(capture, "Geometry", p["Domain"])
    g.put(capture, "Face Normal", normal.outputs["Normal"])
    norm = capture.outputs["Face Normal"]
    nxyz = g.split(norm, "Captured normal axes")
    side = g.math("LESS_THAN", g.math("ABSOLUTE", nxyz["Z"]), 0.5, "Vertical boundary only")
    pts = g.node("GeometryNodeMeshToPoints", "One anchor per exposed wall face", mode="FACES")
    g.put(pts, "Mesh", capture.outputs["Geometry"])
    g.put(pts, "Selection", side)
    yside = g.math("GREATER_THAN", g.math("ABSOLUTE", nxyz["X"]), 0.5, "Left / right facade")
    tile = g.switch("FLOAT", yside, p["X Tile Width"], p["Bay Width"], "Patch width on this face")
    urban = g.math("GREATER_THAN", p["Style"], 0.5, "Urban or cabin")
    cabin = g.math("GREATER_THAN", p["Style"], 1.5, "Cabin")
    choices = []
    for kind in ("Blank", "Window", "Door"):
        source = []
        for style in range(3):
            node = g.node("GeometryNodeObjectInfo", f"{kind}: style {style}", transform_space="ORIGINAL")
            g.put(node, "Object", assets[(style, kind)])
            g.put(node, "As Instance", False)
            source.append(node.outputs["Geometry"])
        first = g.switch("GEOMETRY", urban, source[0], source[1], f"{kind}: tower / urban")
        choices.append(g.switch("GEOMETRY", cabin, first, source[2], f"{kind}: cabin override"))
    library = g.node("GeometryNodeGeometryToInstance", "Patch palette: 0 blank, 1 window, 2 door")
    # New multi-input links are inserted at the top. Reverse insertion keeps
    # the evaluated instance indices in the documented Blank/Window/Door order.
    for geo in reversed(choices):
        g.put(library, "Geometry", geo)
    random = g.node("FunctionNodeRandomValue", "Seeded window choice", data_type="FLOAT")
    g.put(random, "Min", 0.0)
    g.put(random, "Max", 1.0)
    g.put(random, "Seed", p["Seed"])
    is_window = g.math("LESS_THAN", random.outputs["Value"], p["Window Probability"], "Window / plain wall")
    palette = g.switch("INT", is_window, 0, 1, "Window priority")
    position = g.node("GeometryNodeInputPosition", "Wall-anchor position")
    xyz = g.split(position.outputs["Position"])
    front = g.math("LESS_THAN", nxyz["Y"], -0.5, "Front facade = negative Y")
    ground = g.math("LESS_THAN", xyz["Z"], p["Floor Height"], "Ground storey")
    near_x = g.boolean("AND", g.math("GREATER_THAN", xyz["X"], -0.0001),
                       g.math("LESS_THAN", xyz["X"], tile), "One center / center-right entrance bay")
    door = g.boolean("AND", g.boolean("AND", front, ground), near_x, "Door overrides window selection")
    palette = g.switch("INT", door, palette, 2, "Door priority")
    rotate = g.node("FunctionNodeAlignEulerToVector", "Orient local +Y outward, keep Z vertical", axis="Y", pivot_axis="Z")
    g.put(rotate, "Vector", norm)
    inst = g.node("GeometryNodeInstanceOnPoints", "Replace each wall face with a complete surface patch")
    g.put(inst, "Points", pts.outputs["Points"])
    g.put(inst, "Instance", library.outputs["Instances"])
    g.put(inst, "Pick Instance", True)
    g.put(inst, "Instance Index", palette)
    g.put(inst, "Rotation", rotate.outputs["Rotation"])
    g.put(inst, "Scale", g.vector(tile, 1.0, p["Floor Height"], "Normalize patch to physical bay"))
    g.tree.description = "Face-domain classification and seeded surface patch placement; no interior geometry."
    return g.finish({"Instances": inst.outputs["Instances"]})


def make_closure(roof_mat, base_mat, wood_mat):
    g = Graph("PCG_03_Closure", [
        ("Domain", "Geometry"), ("Style", "Int", 0),
        ("Width", "Float", 18), ("Depth", "Float", 15), ("Height", "Float", 81.6),
        ("X Segments", "Int", 6), ("Roof Height", "Float", 2.0)], [("Geometry", "Geometry")])
    p = g.inp.outputs
    normal = g.node("GeometryNodeInputNormal", "Boundary face normal")
    nz = g.split(normal.outputs["Normal"])["Z"]
    top = g.math("GREATER_THAN", nz, 0.5, "Top cap")
    base = g.math("LESS_THAN", nz, -0.5, "Bottom cap")

    def subset(keep, label):
        delete = g.node("GeometryNodeDeleteGeometry", label, domain="FACE", mode="ALL")
        g.put(delete, "Geometry", p["Domain"])
        g.put(delete, "Selection", g.boolean("NOT", keep))
        return delete.outputs["Geometry"]

    top_geo = subset(top, "Keep top boundary with shared sampling")
    base_geo = g.material(subset(base, "Keep sealed bottom"), base_mat, "Foundation surface")
    cabin = g.math("GREATER_THAN", p["Style"], 1.5, "Cabin roof mode")
    positive_roof = g.math("GREATER_THAN", p["Roof Height"], 0.01, "Roof rise above one centimeter")
    effective_roof = g.switch("FLOAT", positive_roof, 0.0, p["Roof Height"], "Flatten sub-centimeter roof rises consistently")
    pitch = g.switch("FLOAT", cabin, 0.0, effective_roof, "Ridge rise; zero for flat roofs")
    pos = g.node("GeometryNodeInputPosition", "Roof / gable sample position")
    xyz = g.split(pos.outputs["Position"])
    half = g.math("MULTIPLY", p["Width"], 0.5)
    profile = g.math("SUBTRACT", 1.0, g.math("DIVIDE", g.math("ABSOLUTE", xyz["X"]), half), "Triangle roof profile; ridge sample guaranteed")
    rise = g.math("MULTIPLY", pitch, profile, "Ridge height at X")
    deform = g.node("GeometryNodeSetPosition", "Raise top grid into a true double-pitch roof")
    g.put(deform, "Geometry", top_geo)
    g.put(deform, "Offset", g.vector(z=rise))
    roof_geo = g.material(deform.outputs["Geometry"], roof_mat, "Roof surface")

    grid = g.node("GeometryNodeMeshGrid", "Gable strip: identical X samples, two height rows")
    g.put(grid, "Size X", p["Width"])
    g.put(grid, "Size Y", 1.0)
    g.put(grid, "Vertices X", g.math("ADD", p["X Segments"], 1))
    g.put(grid, "Vertices Y", 2)
    row = g.math("ADD", xyz["Y"], 0.5, "Strip row 0=eave / 1=roof")
    gable_z = g.math("ADD", p["Height"], g.math("MULTIPLY", rise, row))
    halfdepth = g.math("MULTIPLY", p["Depth"], 0.5)
    gables = []
    for positive in (False, True):
        setpos = g.node("GeometryNodeSetPosition", "Back gable" if positive else "Front gable")
        g.put(setpos, "Geometry", grid.outputs["Mesh"])
        g.put(setpos, "Position", g.vector(xyz["X"], halfdepth if positive else g.math("MULTIPLY", halfdepth, -1.0), gable_z))
        geo = setpos.outputs["Geometry"]
        if positive:
            flip = g.node("GeometryNodeFlipFaces", "Back gable outward winding")
            g.put(flip, "Mesh", geo)
            geo = flip.outputs["Mesh"]
        gables.append(geo)
    gables_geo = g.material(g.join(gables, "Two gable end patches"), wood_mat, "Wooden gables")
    use_gable = g.boolean("AND", cabin, positive_roof, "Roof and gables use the same effective rise")
    gables_geo = g.switch("GEOMETRY", use_gable, None, gables_geo, "Cabin with positive roof rise only")
    g.tree.description = "Roof, floor and cabin gables use the same boundary samples as facade patches."
    return g.finish({"Geometry": g.join([roof_geo, base_geo, gables_geo], "Complete boundary caps")})


PARAMETERS = [
    ("Style", "Int", 0, 0, 2, "0 = skyscraper, 1 = urban block, 2 = wooden cabin. Shape sizes use the other controls."),
    ("Width Bays", "Int", 6, 1, 24, "Width measured in Bay Width units; cabin front/back use half-bays for ridge alignment."),
    ("Depth Bays", "Int", 5, 1, 24, "Depth measured in Bay Width units."),
    ("Floors", "Int", 24, 1, 64, "Number of exterior storeys; no interior floors are created."),
    ("Bay Width", "Float", 3.0, 1.0, 6.0, "Horizontal grid spacing in meters."),
    ("Floor Height", "Float", 3.4, 2.0, 6.0, "Vertical grid spacing in meters."),
    ("Roof Height", "Float", 2.2, 0.0, 6.0, "Cabin ridge rise above the eaves; rises up to 0.01m use a flat cap. Ignored by other styles."),
    ("Seed", "Int", 7, 0, 100000, "Reproducible facade window selection."),
    ("Window Probability", "Float", 1.0, 0.0, 1.0, "Probability of a sealed recessed window per wall cell; entrance always wins."),
]


def make_building(grid_tree, facade_tree, closure_tree):
    g = Graph("PCG_Building", PARAMETERS, [("Geometry", "Geometry")])
    g.tree.is_modifier = True
    g.tree.description = "Exterior-only building PCG: structured domain -> patch rules -> caps -> realization and boundary weld."
    p = g.inp.outputs
    grid = g.node("GeometryNodeGroup", "01 / Standard grid domain")
    grid.node_tree = grid_tree
    grid.location = (0, 0)
    for name in ("Style", "Width Bays", "Depth Bays", "Floors", "Bay Width", "Floor Height"):
        g.put(grid, name, p[name])
    facade = g.node("GeometryNodeGroup", "02 / Rules and facade patch fill")
    facade.node_tree = facade_tree
    facade.location = (300, 0)
    g.put(facade, "Domain", grid.outputs["Domain"])
    g.put(facade, "X Tile Width", grid.outputs["X Tile Width"])
    for name in ("Style", "Bay Width", "Floor Height", "Seed", "Window Probability"):
        g.put(facade, name, p[name])
    cap = g.node("GeometryNodeGroup", "03 / Roof, gables and sealed base")
    cap.node_tree = closure_tree
    cap.location = (300, -460)
    g.put(cap, "Domain", grid.outputs["Domain"])
    for name in ("Width", "Depth", "Height", "X Segments"):
        g.put(cap, name, grid.outputs[name])
    for name in ("Style", "Roof Height"):
        g.put(cap, name, p[name])
    joined = g.join([facade.outputs["Instances"], cap.outputs["Geometry"]], "04 / All exterior patches")
    joined.node.location = (600, 0)
    realize = g.node("GeometryNodeRealizeInstances", "Realize only at finish")
    realize.location = (870, 0)
    g.put(realize, "Geometry", joined)
    merge = g.node("GeometryNodeMergeByDistance", "Weld matching grid-boundary vertices")
    # Blender 5.2 exposes this setting as a menu socket instead of node.mode.
    if "Mode" in merge.inputs:
        g.put(merge, "Mode", "All")
    elif hasattr(merge, "mode"):
        merge.mode = "ALL"
    merge.location = (1140, 0)
    g.put(merge, "Geometry", realize.outputs["Geometry"])
    threshold = g.math("MULTIPLY", g.math("MINIMUM", p["Bay Width"], p["Floor Height"]), 0.00001,
                       "Weld tolerance = min(grid spacing) x 1e-5")
    threshold.node.location = (880, -300)
    threshold.node.inputs[0].links[0].from_node.location = (600, -300)
    g.put(merge, "Distance", threshold)
    g.put(g.out, "Geometry", merge.outputs["Geometry"])
    g.out.location = (1430, 0)
    g.inp.location = (-320, 0)
    return g.tree


PRESETS = [
    ("PCG_Skyscraper", (-26, 8, 0), dict(Style=0, **{
        "Width Bays": 6, "Depth Bays": 5, "Floors": 24, "Bay Width": 3.0,
        "Floor Height": 3.4, "Roof Height": 0.0, "Seed": 7, "Window Probability": 1.0})),
    ("PCG_Urban", (7, 2, 0), dict(Style=1, **{
        "Width Bays": 5, "Depth Bays": 4, "Floors": 6, "Bay Width": 3.0,
        "Floor Height": 3.2, "Roof Height": 0.0, "Seed": 21, "Window Probability": 0.92})),
    ("PCG_Cabin", (32, -7, 0), dict(Style=2, **{
        "Width Bays": 4, "Depth Bays": 3, "Floors": 1, "Bay Width": 2.4,
        "Floor Height": 3.2, "Roof Height": 2.2, "Seed": 42, "Window Probability": 0.58})),
]


def create_camera(name, location, target, scale, collection):
    data = bpy.data.cameras.new(name)
    data.type = "ORTHO"
    data.ortho_scale = scale
    data.clip_end = 1000
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    return obj


def set_modifier_input(modifier, identifier, value):
    """Blender 5.2 uses typed input RNA; older versions use ID properties."""
    interface = getattr(modifier, "properties", None)
    if interface is not None and hasattr(interface, "inputs"):
        getattr(interface.inputs, identifier).value = value
    else:
        modifier[identifier] = value


def fit_camera(scene, camera, objects, margin=0.08):
    """Fit evaluated bounds at the actual render aspect, including roof and base."""
    from bpy_extras.object_utils import world_to_camera_view

    deps = bpy.context.evaluated_depsgraph_get()
    points = [world_to_camera_view(scene, camera, obj.matrix_world @ Vector(corner))
              for obj in objects for corner in obj.evaluated_get(deps).bound_box]
    xmin, xmax = min(p.x for p in points), max(p.x for p in points)
    ymin, ymax = min(p.y for p in points), max(p.y for p in points)
    frame = camera.data.view_frame(scene=scene)
    spanx = max(p.x for p in frame) - min(p.x for p in frame)
    spany = max(p.y for p in frame) - min(p.y for p in frame)
    shift = Vector((((xmin + xmax) * 0.5 - 0.5) * spanx,
                    ((ymin + ymax) * 0.5 - 0.5) * spany, 0))
    camera.location += camera.rotation_euler.to_quaternion() @ shift
    camera.data.ortho_scale *= max(xmax - xmin, ymax - ymin) / (1 - 2 * margin)
    bpy.context.view_layer.update()


def make_scene(target):
    scene = bpy.context.scene
    scene.name = "PCG_Test_Lab"
    # Only this isolated, unsaved factory scene may be cleared.
    for obj in list(scene.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    buildings = bpy.data.collections.new("PCG_02_Buildings")
    modules = bpy.data.collections.new("PCG_01_Surface_Modules [hidden sources]")
    stage = bpy.data.collections.new("PCG_03_Preview_Stage")
    for coll in (modules, buildings, stage):
        scene.collection.children.link(coll)
    glass = material("PCG_Glass_Sealed", (0.055, 0.17, 0.24), 0.23, 0.48, emission=0.10)
    door_mat = material("PCG_Entrance", (0.12, 0.07, 0.035), 0.55)
    walls = [material("PCG_Wall_Tower", (0.15, 0.20, 0.24), 0.42, 0.22),
             material("PCG_Wall_Urban", (0.62, 0.47, 0.31), 0.76),
             material("PCG_Wall_Timber", (0.38, 0.17, 0.055), 0.75, wood=True)]
    frames = [material("PCG_Frame_Tower", (0.40, 0.47, 0.52), 0.32, 0.65),
              material("PCG_Frame_Urban", (0.84, 0.79, 0.65), 0.53),
              material("PCG_Frame_Timber", (0.16, 0.065, 0.024), 0.7)]
    roof = material("PCG_Roof", (0.15, 0.12, 0.095), 0.8)
    base = material("PCG_Foundation", (0.23, 0.24, 0.25), 0.85)
    assets = {}
    for style in range(3):
        for kind in ("Blank", "Window", "Door"):
            assets[(style, kind)] = patch(f"PCG_Module_{style}_{kind}", kind, style,
                                          [walls[style], frames[style], glass, door_mat], modules)
    tree = make_building(make_grid(), make_facade(assets), make_closure(roof, base, walls[2]))
    identifiers = {s.name: s.identifier for s in tree.interface.items_tree
                   if s.item_type == "SOCKET" and s.in_out == "INPUT"}
    objs = []
    for name, location, preset in PRESETS:
        obj = bpy.data.objects.new(name, bpy.data.meshes.new(name + "_Holder"))
        buildings.objects.link(obj)
        obj.location = location
        mod = obj.modifiers.new("PCG Building", "NODES")
        mod.node_group = tree
        for key, value in preset.items():
            set_modifier_input(mod, identifiers[key], value)
        obj["PCG preset"] = json.dumps(preset, ensure_ascii=False)
        obj["PCG scope"] = "Single closed exterior shell; no rooms; no interior voxels."
        objs.append(obj)
    groundmat = material("PCG_Preview_Ground", (0.16, 0.19, 0.22), 0.95)
    mesh = bpy.data.meshes.new("PCG_Ground_Mesh")
    mesh.from_pydata([(-200, -200, -0.035), (200, -200, -0.035),
                     (200, 200, -0.035), (-200, 200, -0.035)], [], [(0, 1, 2, 3)])
    mesh.materials.append(groundmat)
    stage.objects.link(bpy.data.objects.new("PCG_Preview_Ground", mesh))
    sun_data = bpy.data.lights.new("PCG_Sun", "SUN")
    sun_data.energy = 2.0
    sun_data.angle = math.radians(12)
    sun = bpy.data.objects.new("PCG_Sun", sun_data)
    stage.objects.link(sun)
    sun.rotation_euler = (math.radians(28), math.radians(-25), math.radians(-30))
    area_data = bpy.data.lights.new("PCG_Fill", "AREA")
    area_data.energy = 18000
    area_data.shape = "DISK"
    area_data.size = 80
    area = bpy.data.objects.new("PCG_Fill", area_data)
    stage.objects.link(area)
    area.location = (15, -35, 55)
    area.rotation_euler = (Vector((0, 0, 25)) - area.location).to_track_quat("-Z", "Y").to_euler()
    scene.world = bpy.data.worlds.new("PCG_Preview_World")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.25, 0.32, 0.43, 1)
    bg.inputs["Strength"].default_value = 0.45
    overview = create_camera("PCG_Camera_Overview", (135, -195, 123), (-1, 1, 34), 111, stage)
    scene.camera = overview
    for obj in objs:
        preset = json.loads(obj["PCG preset"])
        width = preset["Width Bays"] * preset["Bay Width"]
        depth = preset["Depth Bays"] * preset["Bay Width"]
        height = preset["Floors"] * preset["Floor Height"] + preset["Roof Height"]
        center = obj.location + Vector((0, 0, height * 0.46))
        distance = max(width, depth, height) * 2.8
        create_camera(obj.name.replace("PCG_", "PCG_Camera_"),
                      center + Vector((distance * 0.7, -distance, distance * 0.58)),
                      center, max(height * 1.28, width * 1.7, depth * 1.7), stage)
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1400
    scene.render.resolution_y = 1100
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(target.with_name(target.stem + "-preview.png"))
    scene.view_settings.view_transform = "AgX"
    scene.unit_settings.system = "METRIC"
    for obj in scene.objects:
        obj.select_set(False)
    objs[1].select_set(True)
    bpy.context.view_layer.objects.active = objs[1]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.shading.type = "MATERIAL"
                space.region_3d.view_rotation = overview.rotation_euler.to_quaternion()
                space.region_3d.view_distance = 145
                space.region_3d.view_location = (-1, 1, 33)
    readme = bpy.data.texts.new("README_PCG_方案与使用.txt")
    readme.write("""261006 独立建筑 PCG — 外壳测试

三种预设：PCG_Skyscraper / PCG_Urban / PCG_Cabin。
选择对象，修改 PCG Building 几何节点修改器参数即可重新生成。
Style: 0 摩天楼；1 市区楼房；2 木屋。切换 Style 只改变部件/屋顶规则，尺寸由其它参数控制。

流程：01 基础部件（隐藏源集合）→ 标准矩形表面网格域 → 面领域规则填充 →
屋顶/山墙/底面闭合 → Realize Instances → Merge by Distance。
窗户凹面直接替代墙面并封闭；不生成房间、内墙、内部体素。
模块外边界精确对齐网格，焊接容差 = min(格宽,层高)*1e-5。
木屋所有 X 边界采用双倍细分以包含屋脊；正背立面使用半格模块。
Roof Height≤0.01m 按平顶并跳过山墙；其它两类建筑始终使用平屋顶。
Seed 控制窗/普通墙选取；Window Probability=1 时除入口以外全部为窗。

首版范围：矩形占地、平直楼层、单闭合外壳；无退台、不规则占地、阳台、屋檐和室内。
扩展路径：整数格占据函数 F(i,j,k) → 六邻居外露面 → 同一面片库。
不能用“填满方块再焊接”代替外露面判断；焊接不会消除内部重复面。

基础部件在 PCG_01_Surface_Modules 集合内，仅隐藏以避免出现在预览中。
主节点组 PCG_Building 内含三个清晰编号的子组，最终阶段在主组右侧。
预览地面/相机/灯光在 PCG_03_Preview_Stage；它们不属于建筑求值网格。
详细方案和重建/验证脚本位于项目 .agents/agents/blender-agent/。
""")
    bpy.context.view_layer.update()
    fit_camera(scene, overview, objs)
    scene.render.resolution_x, scene.render.resolution_y = 1000, 1100
    for obj in objs:
        camera = bpy.data.objects[obj.name.replace("PCG_", "PCG_Camera_")]
        fit_camera(scene, camera, [obj])
    scene.render.resolution_x, scene.render.resolution_y = 1400, 1100
    return objs


def main():
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", default="Data/261006-PCG/reviews/261006-PCG-base-rebuild.blend")
    args = parser.parse_args(arguments)
    target = Path(args.target)
    target = target.resolve() if target.is_absolute() else (ROOT / target).resolve()
    if not pcg_output_allowed(target):
        raise ValueError("Target must be a new .blend inside Data/261006-PCG/ or an explicit Data-level destination.")
    if target.exists():
        raise FileExistsError(f"Refusing to overwrite existing target: {target}")
    if not bpy.app.background:
        raise RuntimeError("Builder is background-only; it must not clear an unsaved interactive scene.")
    if bpy.data.filepath:
        raise RuntimeError("Use an isolated --factory-startup process; an existing file is already open.")
    target.parent.mkdir(parents=True, exist_ok=True)
    objs = make_scene(target)
    deps = bpy.context.evaluated_depsgraph_get()
    summary = []
    for obj in objs:
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        summary.append({"object": obj.name, "vertices": len(mesh.vertices), "faces": len(mesh.polygons)})
        if not mesh.polygons:
            raise RuntimeError(f"No geometry generated for {obj.name}")
        evaluated.to_mesh_clear()
    # This initial save is new; no existing user file or timeline is replaced.
    bpy.ops.wm.save_as_mainfile(filepath=str(target), check_existing=True)
    print("__PCG_BUILD__" + json.dumps({"file": str(target), "objects": summary}))


if __name__ == "__main__":
    main()
