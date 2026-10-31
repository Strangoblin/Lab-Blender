"""
Lab-B: "Dense Voronoi Fill" — overlap-free variable-size sphere packing node
group (Blender 5.2). Route 2, replacing the abandoned relaxation approach.

Voronoi-cell semantics without a texture node (see design-decisions.md):
  1. lattice of cell sites at spacing `cell` inside the container bbox
  2. jitter each site by +/- Jitter*cell per axis  -> N unique cell centers
     (jittered-lattice Worley, exactly what Blender's Voronoi texture is,
     but enumerable: no duplicate cells, count = site count)
  3. r_i = min over other centers |c_i - c_j| / 2  (single Index of Nearest,
     self excluded) clamped to distance-to-nearest-wall per axis
     => r_i + r_j <= |c_i - c_j| for every pair: NEVER overlapping
  4. unit UV sphere instanced per point, scaled by r (radius drives the
     instance SCALE field, so the attr never needs to survive realize)

Size spread: jitter j puts neighbour-center distances in [s(1-2j), s(1+2j)],
so r_max/r_min can reach ~3-4:1 with j ~ 0.3.

Env: V_CELL V_JITTER V_FACTOR V_SEED V_BOX (as elsewhere). MODE=LIB builds
object + group into the opened Library.blend and saves.
"""
import os
import time

GROUP_NAME = "Dense Voronoi Fill"
OBJ_NAME = "Voronoi Fill Container"
MOD_NAME = "VoronoiFill"
RADIUS_ATTR = "radius"


def fenv(key, default):
    return float(os.environ.get(key, default))


def ienv(key, default):
    return int(os.environ.get(key, default))


PARAMS = dict(
    cell=fenv("V_CELL", 0.4),       # lattice spacing ~= 2*r_max
    jitter=fenv("V_JITTER", 0.3),   # 0..0.5 fraction of cell
    rscale=fenv("V_FACTOR", 1.0),   # global shrink/gap factor
    seed=ienv("V_SEED", 7),
)
BOX = tuple(float(v) for v in os.environ.get("V_BOX", "4,3,2").split(","))

import bpy  # noqa: E402


def find_socket(node, direction, sock_type, index=0):
    coll = node.inputs if direction == "IN" else node.outputs
    hits = [s for s in coll if s.type == sock_type]
    if len(hits) <= index:
        raise RuntimeError(f"{node.bl_idname} has no {sock_type}#{index} in "
                           f"{[s.name for s in coll]}")
    return hits[index]


def build_graph(ng, box=None):
    """Construct the full node graph in `ng`. Returns anchor sockets for tests."""
    box = box or BOX
    N = ng.nodes.new
    L = ng.links.new
    P = PARAMS
    cell = P["cell"]

    # ---------------- group interface ----------------
    gi = ng.interface
    gi.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    gi.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    gi.new_socket("Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    for name, typ, default, lo, hi in (
            ("Cell Size", "NodeSocketFloat", cell, 0.05, 10.0),
            ("Jitter", "NodeSocketFloat", P["jitter"], 0.0, 0.5),
            ("Radius Scale", "NodeSocketFloat", P["rscale"], 0.01, 2.0),
            ("Seed", "NodeSocketInt", P["seed"], 0, 10 ** 6)):
        item = gi.new_socket(name, in_out="INPUT", socket_type=typ)
        item.default_value = default
        try:
            item.min_value = lo
            item.max_value = hi
        except Exception:
            pass

    g_in = N("NodeGroupInput")
    g_out = N("NodeGroupOutput")
    i_cell = g_in.outputs["Cell Size"]
    i_jit = g_in.outputs["Jitter"]
    i_rs = g_in.outputs["Radius Scale"]
    i_seed = g_in.outputs["Seed"]

    def vconst(vec):
        # 5.2: Input Vector stores its value in node prop `vector`; the output
        # socket default_value is only an unlinked fallback. Setting the
        # socket default silently yields (0,0,0) through links (probe_jitter3).
        n = N("FunctionNodeInputVector")
        n.vector = vec
        return n

    # ---------------- 1. lattice of cell sites at the origin ------------
    bbox = N("GeometryNodeBoundBox")
    L(g_in.outputs["Geometry"], bbox.inputs["Geometry"])
    b_min = bbox.outputs["Min"]
    b_max = bbox.outputs["Max"]
    span = N("ShaderNodeVectorMath")
    span.operation = "SUBTRACT"
    L(b_max, span.inputs[0])
    L(b_min, span.inputs[1])
    sep_span = N("ShaderNodeSeparateXYZ")
    L(span.outputs[0], sep_span.inputs[0])

    # per-axis counts = clamp(floor(span/cell), 1, 512); sites are placed at
    # (k + 0.5) * cell so the lattice is inset half a cell from the walls
    # (a site ON the wall could jitter out of the box)
    axis_socks = {}
    for ax in ("X", "Y", "Z"):
        dv = N("ShaderNodeMath")
        dv.operation = "DIVIDE"
        L(sep_span.outputs[ax], dv.inputs[0])
        L(i_cell, dv.inputs[1])
        fl = N("ShaderNodeMath")
        fl.operation = "FLOOR"
        L(dv.outputs[0], fl.inputs[0])
        cl = N("ShaderNodeClamp")
        L(fl.outputs[0], cl.inputs["Value"])
        cl.inputs["Min"].default_value = 1.0
        cl.inputs["Max"].default_value = 512.0
        axis_socks[ax] = cl.outputs["Result"]

    # nested MeshLine stacking; lines anchored at the ORIGIN (a bbox_min
    # anchor would be re-added per nesting level: 3 levels -> 3*bbox_min);
    # translate by bbox_min exactly once after Realize.
    def make_line(axis):
        cmb = N("ShaderNodeCombineXYZ")
        L(i_cell, cmb.inputs[axis])
        line = N("GeometryNodeMeshLine")
        line.mode = "OFFSET"
        line.count_mode = "TOTAL"
        L(axis_socks[axis], line.inputs["Count"])
        L(cmb.outputs["Vector"], line.inputs["Offset"])
        return line

    line_x = make_line("X")
    line_y = make_line("Y")
    line_z = make_line("Z")
    pts_y = N("GeometryNodeMeshToPoints")
    L(line_y.outputs["Mesh"], pts_y.inputs["Mesh"])
    iop_xy = N("GeometryNodeInstanceOnPoints")
    L(pts_y.outputs["Points"], iop_xy.inputs["Points"])
    L(line_x.outputs["Mesh"], iop_xy.inputs["Instance"])
    pts_z = N("GeometryNodeMeshToPoints")
    L(line_z.outputs["Mesh"], pts_z.inputs["Mesh"])
    iop_xyz = N("GeometryNodeInstanceOnPoints")
    L(pts_z.outputs["Points"], iop_xyz.inputs["Points"])
    L(iop_xy.outputs["Instances"], iop_xyz.inputs["Instance"])
    realize = N("GeometryNodeRealizeInstances")
    L(iop_xyz.outputs["Instances"], realize.inputs["Geometry"])
    # single translate to the box: lattice sits at bbox_min + (k + 0.5)*cell
    pos_r = N("GeometryNodeInputPosition")
    tr_add = N("ShaderNodeVectorMath")
    tr_add.operation = "ADD"
    L(pos_r.outputs["Position"], tr_add.inputs[0])
    half_c = N("ShaderNodeMath")               # cell / 2
    half_c.operation = "MULTIPLY"
    L(i_cell, half_c.inputs[0])
    half_c.inputs[1].default_value = 0.5
    half3 = N("ShaderNodeCombineXYZ")          # (cell/2, cell/2, cell/2)
    L(half_c.outputs[0], half3.inputs["X"])
    L(half_c.outputs[0], half3.inputs["Y"])
    L(half_c.outputs[0], half3.inputs["Z"])
    off_add = N("ShaderNodeVectorMath")
    off_add.operation = "ADD"
    L(b_min, off_add.inputs[0])
    L(half3.outputs["Vector"], off_add.inputs[1])
    L(off_add.outputs[0], tr_add.inputs[1])
    tr = N("GeometryNodeSetPosition")
    L(realize.outputs["Geometry"], tr.inputs["Geometry"])
    L(tr_add.outputs[0], tr.inputs["Position"])
    sites = N("GeometryNodeMeshToPoints")
    L(tr.outputs["Geometry"], sites.inputs["Mesh"])

    # ---------------- 2. jitter sites into cell centers -----------------
    jit_r = N("FunctionNodeRandomValue")
    try:
        jit_r.data_type = "FLOAT_VECTOR"
    except Exception:
        jit_r.data_type = "VECTOR"
    vn1 = vconst((-1.0, -1.0, -1.0))
    vp1 = vconst((1.0, 1.0, 1.0))
    L(vn1.outputs[0], jit_r.inputs["Min"])
    L(vp1.outputs[0], jit_r.inputs["Max"])
    L(i_seed, jit_r.inputs["Seed"])
    # amplitude = Jitter * Cell Size (uniform per axis, seeded random scale)
    amp_m = N("ShaderNodeMath")
    amp_m.operation = "MULTIPLY"
    L(i_jit, amp_m.inputs[0])
    L(i_cell, amp_m.inputs[1])
    jit_v = N("ShaderNodeVectorMath")
    jit_v.operation = "SCALE"
    L(jit_r.outputs["Value"], jit_v.inputs[0])
    L(amp_m.outputs[0], jit_v.inputs["Scale"])
    center = N("ShaderNodeVectorMath")
    center.operation = "ADD"
    center_geo = N("GeometryNodeInputPosition")
    L(center_geo.outputs["Position"], center.inputs[0])
    L(jit_v.outputs[0], center.inputs[1])
    setp = N("GeometryNodeSetPosition")
    L(sites.outputs["Points"], setp.inputs["Geometry"])
    L(center.outputs[0], setp.inputs["Position"])
    c_geo = setp.outputs["Geometry"]

    # ---------------- 3. radius = nearest-other-center / 2 ---------------
    idx_n = N("GeometryNodeIndexOfNearest")
    # 5.2: Index of Nearest takes a Position FIELD (evaluated in the context
    # of the points geometry downstream), not a geometry input
    pos_c = N("GeometryNodeInputPosition")
    L(pos_c.outputs["Position"], idx_n.inputs["Position"])
    smp_p = N("GeometryNodeSampleIndex")
    try:
        smp_p.data_type = "FLOAT_VECTOR"
    except Exception:
        smp_p.data_type = "VECTOR"
    L(c_geo, find_socket(smp_p, "IN", "GEOMETRY"))
    L(pos_c.outputs["Position"], find_socket(smp_p, "IN", "VECTOR"))
    L(idx_n.outputs["Index"], find_socket(smp_p, "IN", "INT"))
    diff = N("ShaderNodeVectorMath")
    diff.operation = "SUBTRACT"
    L(pos_c.outputs["Position"], diff.inputs[0])
    L(smp_p.outputs["Value"], diff.inputs[1])
    half_m = N("ShaderNodeVectorMath")
    half_m.operation = "SCALE"
    L(diff.outputs[0], half_m.inputs[0])
    half_m.inputs["Scale"].default_value = 0.5
    r_near = N("ShaderNodeVectorMath")
    r_near.operation = "LENGTH"
    L(half_m.outputs[0], r_near.inputs[0])
    # 5.2: LENGTH exposes TWO outputs - a VECTOR one and the scalar on the
    # VALUE socket; outputs[0] (Vector) silently yields 0 when linked into a
    # Math VALUE input. Always grab the VALUE-typed output.
    r_near_out = next(s for s in r_near.outputs if s.type == "VALUE")

    # wall clamp: r <= distance to each wall (nearest wall per axis)
    pos_w = N("GeometryNodeInputPosition")
    dmin_x = N("ShaderNodeMath")
    dmin_x.operation = "MINIMUM"
    sep_min = N("ShaderNodeSeparateXYZ")
    L(b_min, sep_min.inputs[0])
    sep_max = N("ShaderNodeSeparateXYZ")
    L(b_max, sep_max.inputs[0])
    sep_p = N("ShaderNodeSeparateXYZ")
    L(pos_w.outputs["Position"], sep_p.inputs[0])
    wall = {}
    for ax in ("X", "Y", "Z"):
        # d_wall = min(p - min, max - p) per axis
        a = N("ShaderNodeMath")
        a.operation = "SUBTRACT"
        L(sep_p.outputs[ax], a.inputs[0])
        L(sep_min.outputs[ax], a.inputs[1])
        b = N("ShaderNodeMath")
        b.operation = "SUBTRACT"
        L(sep_max.outputs[ax], b.inputs[0])
        L(sep_p.outputs[ax], b.inputs[1])
        mn = N("ShaderNodeMath")
        mn.operation = "MINIMUM"
        L(a.outputs[0], mn.inputs[0])
        L(b.outputs[0], mn.inputs[1])
        wall[ax] = mn.outputs[0]
    wall_m = N("ShaderNodeMath")
    wall_m.operation = "MINIMUM"
    L(wall["X"], wall_m.inputs[0])
    L(wall["Y"], wall_m.inputs[1])
    wall2 = N("ShaderNodeMath")
    wall2.operation = "MINIMUM"
    L(wall_m.outputs[0], wall2.inputs[0])
    L(wall["Z"], wall2.inputs[1])
    r_wall = wall2.outputs[0]
    r_min = N("ShaderNodeMath")
    r_min.operation = "MINIMUM"
    L(r_near_out, r_min.inputs[0])
    L(r_wall, r_min.inputs[1])
    r_scl = N("ShaderNodeMath")
    r_scl.operation = "MULTIPLY"
    L(r_min.outputs[0], r_scl.inputs[0])
    L(i_rs, r_scl.inputs[1])

    store_r = N("GeometryNodeStoreNamedAttribute")
    store_r.data_type = "FLOAT"
    store_r.domain = "POINT"
    L(c_geo, store_r.inputs["Geometry"])
    L(r_scl.outputs[0], store_r.inputs["Value"])
    store_r.inputs["Name"].default_value = RADIUS_ATTR
    p_geo = store_r.outputs["Geometry"]

    # ---------------- 4. instance UV spheres scaled by radius ------------
    uvs = N("GeometryNodeMeshUVSphere")
    uvs.inputs["Segments"].default_value = 24
    uvs.inputs["Rings"].default_value = 12
    to_inst = N("GeometryNodeGeometryToInstance")
    L(uvs.outputs["Mesh"], to_inst.inputs["Geometry"])
    scl = N("ShaderNodeCombineXYZ")
    r_attr = N("GeometryNodeInputNamedAttribute")
    r_attr.data_type = "FLOAT"
    r_attr.inputs["Name"].default_value = RADIUS_ATTR
    L(r_attr.outputs["Attribute"], scl.inputs["X"])
    L(r_attr.outputs["Attribute"], scl.inputs["Y"])
    L(r_attr.outputs["Attribute"], scl.inputs["Z"])
    iop = N("GeometryNodeInstanceOnPoints")
    L(p_geo, iop.inputs["Points"])
    L(to_inst.outputs["Instances"], iop.inputs["Instance"])
    L(scl.outputs["Vector"], iop.inputs["Scale"])
    L(iop.outputs["Instances"], g_out.inputs["Geometry"])
    L(p_geo, g_out.inputs["Points"])

    ng.use_fake_user = True
    return {"centers": p_geo, "radius_attr": r_attr.outputs["Attribute"],
            "sphere_geo": iop.outputs["Instances"],
            "bbox_min": b_min, "bbox_max": b_max}


# ---------------- object helpers ----------------
def make_box_mesh(name, dims):
    sx, sy, sz = (d / 2.0 for d in dims)
    verts = [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, sy, -sz), (-sx, sy, -sz),
             (-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, (), faces)
    mesh.update()
    return mesh


def place_object(ng, obj_name=OBJ_NAME, mesh_name="VoronoiBox"):
    if obj_name in bpy.data.objects:
        raise RuntimeError(f"'{obj_name}' already exists — aborting (no overwrite)")
    scene = bpy.context.scene or bpy.data.scenes[0]
    mesh = make_box_mesh(mesh_name, BOX)
    obj = bpy.data.objects.new(obj_name, mesh)
    scene.collection.objects.link(obj)
    mod = obj.modifiers.new(MOD_NAME, "NODES")
    mod.node_group = ng
    return obj, mod


# ---------------- entry point ----------------
if __name__ == "__main__":
    mode = os.environ.get("MODE", "DRY")
    t0 = time.perf_counter()
    ng = bpy.data.node_groups.new(GROUP_NAME, type="GeometryNodeTree")
    build_graph(ng)
    print(f"[build] group '{GROUP_NAME}' ready in {time.perf_counter() - t0:.2f}s"
          f"  nodes={len(ng.nodes)}")
    if mode == "LIB":
        obj, mod = place_object(ng)
        bpy.ops.wm.save_mainfile()
        print(f"[lib] saved. objects='{obj.name}' group='{ng.name}'")
