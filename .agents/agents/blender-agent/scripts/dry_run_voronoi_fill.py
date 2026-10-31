"""
Dry-run validation for Dense Voronoi Fill (headless, scratch file, no save).

Routes the group's real sphere output into a debug branch? No — spheres are
already instances of UV spheres scaled by 'radius'; read back the realized
mesh the same way as before (8-per... UV sphere verts are not 8-blocks).
Instead validate the 'Points' geometry + radius attr numerically through
evaluation, and rebuild sphere centers/radii independently for overlap check.

Checks:
  * radius == min(nearest-center/2, wall dist) * rscale  (vs numpy recompute)
  * all centers inside [bbox_min, bbox_max]
  * ZERO pairwise overlaps among spheres (the construction guarantee)
  * size histogram (r_max/r_min), density report
Env: V_CELL V_JITTER V_FACTOR V_SEED V_BOX as in the builder.
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402
import bpy  # noqa: E402

import build_voronoi_fill as B  # noqa: E402

BOX = B.BOX
P = B.PARAMS
EPS = 1e-7
SPHERE_VOL = 4.0 / 3.0 * np.pi

t0 = time.perf_counter()

ng = bpy.data.node_groups.new(B.GROUP_NAME, type="GeometryNodeTree")
anchors = B.build_graph(ng)
obj, mod = B.place_object(ng)
print(f"[dry] group built in {time.perf_counter() - t0:.2f}s, nodes={len(ng.nodes)}")

# ---- evaluate the Points output: read positions + radius attr ----------
out_node = next(n for n in ng.nodes if n.bl_idname == "NodeGroupOutput")
out_pts = out_node.inputs["Points"]
g_out_geo = out_node.inputs["Geometry"]
# keep only Points on the primary output for a clean read
for ln in list(g_out_geo.links):
    ng.links.remove(ln)

bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
ev = obj.evaluated_get(dg)

# to_mesh on a point cloud gives a single-vertex mesh per point? Use the
# "Points to Vertices"-free route: temporarily repoint the GEOMETRY output
# at points -> debug cubes (like the old scaffold) is overkill; instead read
# via evaluated mesh attributes on the realized UV-sphere output: vert
# centers per instance are not trivially separable. Simplest robust readback:
# point positions via mesh verts of instanced cubes at each point.
def make_cube_readback(pts_src):
    dbg_cube = ng.nodes.new("GeometryNodeMeshCube")
    dbg_cube.inputs["Size"].default_value = (2.0, 2.0, 2.0)
    inst = ng.nodes.new("GeometryNodeGeometryToInstance")
    ng.links.new(dbg_cube.outputs["Mesh"], inst.inputs["Geometry"])
    iop = ng.nodes.new("GeometryNodeInstanceOnPoints")
    ng.links.new(pts_src, iop.inputs["Points"])
    ng.links.new(inst.outputs["Instances"], iop.inputs["Instance"])
    rl = ng.nodes.new("GeometryNodeRealizeInstances")
    ng.links.new(iop.outputs["Instances"], rl.inputs["Geometry"])
    return rl.outputs["Geometry"]


def eval_geo(src):
    for ln in list(g_out_geo.links):
        ng.links.remove(ln)
    ng.links.new(src, g_out_geo)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    m = ev.to_mesh()
    arr = None
    if m is not None:
        arr = np.empty((len(m.vertices), 3))
        for i, v in enumerate(m.vertices):
            arr[i] = v.co
        ev.to_mesh_clear()
    return arr


# points with radius -> debug cubes (scale=1) realize -> centers
c_arr = eval_geo(make_cube_readback(anchors["centers"]))
centers = c_arr.reshape(len(c_arr) // 8, 8, 3).mean(axis=1)

# radius attr readback: store on POINT, read via named attr on evaluated
# mesh is unreliable; instead derive from instance scale on the SPHERE
# output: realized UV sphere half-extent along X = r (approx, UV sphere
# bounding box is symmetric) - use cube debug branch scaled by radius:
scl = ng.nodes.new("ShaderNodeCombineXYZ")
for ax in ("X", "Y", "Z"):
    ng.links.new(anchors["radius_attr"], scl.inputs[ax])
iop2 = None  # simpler: cubes scaled by attr, reuse make_cube_readback scale
# build: points -> cubes with scale = radius
dbg_cube = ng.nodes.new("GeometryNodeMeshCube")
dbg_cube.inputs["Size"].default_value = (2.0, 2.0, 2.0)
inst2 = ng.nodes.new("GeometryNodeGeometryToInstance")
ng.links.new(dbg_cube.outputs["Mesh"], inst2.inputs["Geometry"])
iop2 = ng.nodes.new("GeometryNodeInstanceOnPoints")
ng.links.new(anchors["centers"], iop2.inputs["Points"])
ng.links.new(inst2.outputs["Instances"], iop2.inputs["Instance"])
for ax in ("X", "Y", "Z"):
    ng.links.new(anchors["radius_attr"], scl.inputs[ax])
ng.links.new(scl.outputs["Vector"], iop2.inputs["Scale"])
rl2 = ng.nodes.new("GeometryNodeRealizeInstances")
ng.links.new(iop2.outputs["Instances"], rl2.inputs["Geometry"])
c2 = eval_geo(rl2.outputs["Geometry"])
n_pts = len(c2) // 8
blk = c2.reshape(n_pts, 8, 3)
radii = ((blk.max(axis=1) - blk.min(axis=1)) / 2.0).mean(axis=1)
print(f"[dry] pts={n_pts} r_min={radii.min():.4f} r_max={radii.max():.4f} "
      f"r_mean={radii.mean():.4f}  ratio={radii.max() / radii.min():.1f}:1")

# ---- independent recompute of the radius law ----------------------------
d = np.sqrt(((centers[:, None, :] - centers[None, :, :]) ** 2).sum(-1))
np.fill_diagonal(d, np.inf)
r_near = d.min(axis=1) / 2.0
half = np.array(BOX) / 2.0
w = np.minimum(np.minimum(half + centers, half - centers).min(axis=1), 1e9)
r_expect = np.minimum(r_near, w) * P["rscale"]
err = np.abs(radii - r_expect)
print(f"[dry] radius law max abs err = {err.max():.6f} "
      f"(expect nearest/2 & wall clamp, rscale={P['rscale']})")
print(f"[dry] expected: min={r_expect.min():.4f} max={r_expect.max():.4f} "
      f"mean={r_expect.mean():.4f}")
if n_pts <= 16:
    for i in range(n_pts):
        print(f"[dry] pt{i}: c={np.round(centers[i], 3).tolist()} "
              f"r_read={radii[i]:.4f} r_expect={r_expect[i]:.4f} "
              f"nearest={np.round(d[i].min(), 4):.4f} "
              f"wall={w[i]:.4f}")

# ---- containment --------------------------------------------------------
lo_bad = (centers < -half + EPS).any(axis=1).sum()
hi_bad = (centers > half - EPS).any(axis=1).sum()
print(f"[dry] centers outside bbox: lo={lo_bad} hi={hi_bad}")

# ---- overlap check (the construction guarantee) -------------------------
gap = d - (radii[:, None] + radii[None, :])
np.fill_diagonal(gap, np.inf)
bad = int((gap < -EPS).sum())
print(f"[dry] overlapping pairs (must be 0): {bad}")
print(f"[dry] smallest pairwise gap: "
      f"{float(gap[~np.isinf(gap)].min()):.6f}")

# ---- density ------------------------------------------------------------
vol = SPHERE_VOL * (radii ** 3).sum()
boxvol = float(np.prod(BOX))
print(f"[dry] jamming density = {vol / boxvol:.3f} "
      f"(inscribed-in-cell upper bound ~0.52)")

# histogram of sizes
h, _ = np.histogram(radii, bins=8)
print(f"[dry] radius histogram (8 bins, min..max): {h.tolist()}")
print("[dry] DONE")
