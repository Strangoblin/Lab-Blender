"""Build the simplified production PCG-Flower deliverable (`PCG-Flower.blend`, Blender 5.2 LTS).

Output:
  C:\\Programs\\Blender\\Blender Project\\Lab-B\\Data\\261006-PCG\\plants\\output\\PCG-Flower.blend

Production Architecture (Tree Trunk & Branch Variant):
1. Stem (`1. Curve to Mesh`, exact PCG-Plants.blend curve contract):
   - Driven by Blender 5.2 `CURVES` object (`1:1` Bézier handle radius + Edit Mode `折线度` attribute).
   - Modifier exposes ONLY ONE geometric parameter: `Segments` (radial circle resolution).
2. Leaf & Petal (`2–3. Curve to Prefab`):
   - Zero procedural leaf/petal generation or sliders — 100% Prefab-driven!
   - Each spline in `Leaf Curves` / `Petal Curves` deforms `Leaf Prefab` / `Petal Prefab` smoothly
     along the spline with flip-free Z-Up tangent frames, `Curve Tilt` (`Ctrl+T`), proportional
     aspect-ratio scaling by `Spline Length`, and Edit Mode `Curve Radius` (`Alt+S`) width control.
3. Stamen (`4. Endpoint to Prefab`):
   - Directly instances `Stamen Prefab` on the top endpoint (`End=1`) of every stem spline,
     aligned to stem tip tangent and inheriting `1:1` prefab object scale.
4. Recursive node grouping (Lab-B/.agents/rules/node-grouping.md):
   - 13 clean geometry node groups, 0 Frames, 0 invalid links, 0 external libraries, 0 images.
   - 4-color semantic palette + clean left-to-right layout + `Debug View` (`0–3`).
"""

import math
import os
import bmesh
import bpy
import mathutils

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
# External historical source (optional local override via PCG_FLOWER_SRC env var, read-only)
SRC_BLEND = os.environ.get("PCG_FLOWER_SRC", r"D:\Blender\程序化案例\PCGFlower.blend")
OUT_BLEND = os.path.join(ROOT, "plants", "output", "PCG-Flower.blend")

# Semantic 4-color palette (aligned with PCG-Plants.blend & node-grouping.md)
COL_DATA = (0.12, 0.28, 0.50)    # 蓝：数据 / 句柄半径 / 归一化与标架
COL_FIXED = (0.13, 0.33, 0.25)   # 绿：核心几何 / 扫掠 / 预制件形变
COL_POLICY = (0.41, 0.22, 0.09)  # 橙：策略 / 折线度混合 / 顶梢对齐
COL_DETAIL = (0.43, 0.19, 0.36)  # 紫：表面属性 / 材质 / 调试视图


def get_input_by_id(node, identifier):
    for s in node.inputs:
        if s.identifier == identifier:
            return s
    raise KeyError(f"Input {identifier} not found on {node.name}")


def get_output_by_id(node, identifier):
    for s in node.outputs:
        if s.identifier == identifier:
            return s
    raise KeyError(f"Output {identifier} not found on {node.name}")


def add_group_node(ng, node_tree, label, loc, color):
    node = ng.nodes.new("GeometryNodeGroup")
    node.node_tree = node_tree
    node.label = label
    node.name = label
    node.location = loc
    node.use_custom_color = True
    node.color = color
    return node


def set_mod_input(host_obj, mod, name, value):
    for item in mod.node_group.interface.items_tree:
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name == name:
            sid = item.identifier
            inp = getattr(mod.properties.inputs, sid)
            if hasattr(inp, "value"):
                inp.value = value
            else:
                setattr(mod.properties.inputs, sid, value)
            host_obj.update_tag()
            return
    raise KeyError(f"Modifier input {name!r} not found")


# ---------------------------------------------------------------------------
# 1. Bake Clean Editable Prefab Meshes & Procedural Materials from PCG花
# ---------------------------------------------------------------------------

def bake_prefabs_from_source():
    """Read-only append PCG花 temporarily, bake single Petal, Leaf, Stamen prefabs
    normalized to clean +X (Petal/Leaf) and +Z (Stamen) contracts, then clean up source GN.
    """
    with bpy.data.libraries.load(SRC_BLEND, link=False) as (data_from, data_to):
        data_to.objects = ["PCG花"]

    src_obj = bpy.data.objects["PCG花"]
    bpy.context.scene.collection.objects.link(src_obj)
    src_ng = src_obj.modifiers[0].node_group
    src_go = [n for n in src_ng.nodes if n.bl_idname == "NodeGroupOutput"][0]

    # Remove dead disconnected wood-plank Image Texture node from `茎叶` material
    mat_stem = bpy.data.materials.get("茎叶")
    if mat_stem and mat_stem.node_tree:
        for n in list(mat_stem.node_tree.nodes):
            if n.bl_idname == "ShaderNodeTexImage" and not any(o.is_linked for o in n.outputs):
                mat_stem.node_tree.nodes.remove(n)

    mat_petal = bpy.data.materials["花瓣"]
    mat_stamen = bpy.data.materials["花蕊"]

    def eval_to_new_mesh(node_name, sock_name, new_name, mat):
        src_ng.links.new(src_ng.nodes[node_name].outputs[sock_name], src_go.inputs[0])
        src_obj.update_tag()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        ev = src_obj.evaluated_get(dg)
        me_eval = ev.to_mesh()
        me = me_eval.copy()
        ev.to_mesh_clear()
        me.name = new_name
        me.materials.clear()
        me.materials.append(mat)
        for p in me.polygons:
            p.use_smooth = True
        return me

    me_stamen = eval_to_new_mesh("变换几何体.003", "Geometry", "Prefab_Stamen_Mesh", mat_stamen)

    # Remove temporary source object
    bpy.data.objects.remove(src_obj, do_unlink=True)

    # Build clean, studio-grade pointed stylized Leaf & Petal prefabs along +X in [0, 1.0]
    # (zero bunching at tips, smooth longitudinal loops for silky Curve to Prefab deformation!)
    def build_stylized_blade_mesh(name, mat, seg_u=12, seg_v=6, max_half_w=0.30,
                                  peak_u=0.42, tip_sharp=0.85, cup_z=0.05,
                                  midrib_z=0.025, edge_curl=0.02):
        bm = bmesh.new()
        rows = []
        for i in range(seg_u + 1):
            u = i / seg_u
            # Organic leaf/petal width silhouette: smoothly swells from petiole (u=0) to peak_u, tapers cleanly to point at u=1
            if u <= peak_u:
                t = u / max(1e-4, peak_u)
                w = max_half_w * (0.06 + 0.94 * math.sin(t * math.pi * 0.5) ** 0.85)
            else:
                t = (u - peak_u) / max(1e-4, 1.0 - peak_u)
                w = max_half_w * (max(0.0, 1.0 - t ** 1.35) ** tip_sharp)
            row = []
            for j in range(seg_v + 1):
                v = -1.0 + 2.0 * (j / seg_v)  # [-1, +1]
                av = abs(v)
                y = v * w
                # Cross-sectional profile: gentle V-fold cupping + optional raised midrib + subtle edge roll
                z = (cup_z * (av ** 1.6) - midrib_z * max(0.0, 1.0 - av * 3.5) - edge_curl * (av ** 4)) * (math.sin(u * math.pi) ** 0.45)
                row.append(bm.verts.new((u, y, z)))
            rows.append(row)

        for i in range(seg_u):
            for j in range(seg_v):
                bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        uv_layer = mesh.uv_layers.new(name="UVMap")
        for poly in mesh.polygons:
            poly.use_smooth = True
            for li in poly.loop_indices:
                vco = mesh.vertices[mesh.loops[li].vertex_index].co
                uv_layer.data[li].uv = (vco.x, 0.5 + vco.y / max(0.01, 2.0 * max_half_w))
        mesh.materials.append(mat)
        return mesh

    # Leaf Prefab: pointed stylized leaf blade with clean central V-vein crease
    me_leaf = build_stylized_blade_mesh(
        "Prefab_Leaf_Mesh", mat_stem, seg_u=12, seg_v=6,
        max_half_w=0.26, peak_u=0.38, tip_sharp=0.95, cup_z=0.055, midrib_z=0.018, edge_curl=0.015
    )
    # Petal Prefab: lush rounded-point cupped rose petal
    me_petal = build_stylized_blade_mesh(
        "Prefab_Petal_Mesh", mat_petal, seg_u=12, seg_v=6,
        max_half_w=0.44, peak_u=0.58, tip_sharp=0.62, cup_z=0.11, midrib_z=0.0, edge_curl=0.025
    )

    # Stamen: center XY at 0, seat base at Z=0, real physical flower diameter ~0.18 m
    st_xs = [v.co.x for v in me_stamen.vertices]
    st_ys = [v.co.y for v in me_stamen.vertices]
    st_zs = [v.co.z for v in me_stamen.vertices]
    cx = 0.5 * (min(st_xs) + max(st_xs))
    cy = 0.5 * (min(st_ys) + max(st_ys))
    z0 = min(st_zs)
    cur_d = max(1e-4, max(max(st_xs) - min(st_xs), max(st_ys) - min(st_ys)))
    st_sc = 0.18 / cur_d
    for v in me_stamen.vertices:
        v.co = ((v.co.x - cx) * st_sc, (v.co.y - cy) * st_sc, (v.co.z - z0) * st_sc * 1.15)
    me_stamen.update()

    return me_leaf, me_petal, me_stamen, mat_stem, mat_petal, mat_stamen


def create_angularity_debug_material():
    mat = bpy.data.materials.new("PCG_Debug_Angularity")
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (500, 0)
    attr = nt.nodes.new("ShaderNodeAttribute"); attr.location = (-200, 0); attr.attribute_name = "debug_angularity"
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (40, 0)
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.12, 0.35, 0.95, 1.0)
    ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (0.95, 0.18, 0.12, 1.0)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (300, 0)
    nt.links.new(attr.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# 2. Curve to Mesh (Exact Tree Trunk/Branch Module from PCG-Plants.blend)
# ---------------------------------------------------------------------------

def build_ng_get_handle_radius():
    ng = bpy.data.node_groups.new("曲线 · 手柄半径提取", "GeometryNodeTree")
    ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Radius", in_out="OUTPUT", socket_type="NodeSocketFloat")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-500, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (400, 0)
    hp = ng.nodes.new("GeometryNodeInputCurveHandlePositions"); hp.location = (-500, -180)
    sub = ng.nodes.new("ShaderNodeVectorMath"); sub.location = (-280, -180); sub.operation = "SUBTRACT"
    vlen = ng.nodes.new("ShaderNodeVectorMath"); vlen.location = (-80, -180); vlen.operation = "LENGTH"
    cap = ng.nodes.new("GeometryNodeCaptureAttribute"); cap.location = (140, 0)
    cap.domain = "POINT"; cap.capture_items.new("FLOAT", name="Radius")

    ng.links.new(hp.outputs["Left"], sub.inputs[0])
    ng.links.new(hp.outputs["Right"], sub.inputs[1])
    ng.links.new(sub.outputs["Vector"], vlen.inputs[0])
    ng.links.new(gi.outputs["Curve"], cap.inputs["Geometry"])
    ng.links.new(vlen.outputs["Value"], cap.inputs["Radius"])
    ng.links.new(cap.outputs["Geometry"], go.inputs["Curve"])
    ng.links.new(cap.outputs["Radius"], go.inputs["Radius"])
    return ng


def build_ng_get_uvws():
    ng = bpy.data.node_groups.new("曲线 · 世界尺度uvWS", "GeometryNodeTree")
    ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Profile Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Profile Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("uvWS", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-520, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (480, 0)
    sp_param = ng.nodes.new("GeometryNodeSplineParameter"); sp_param.location = (-520, 180)
    cap_c = ng.nodes.new("GeometryNodeCaptureAttribute"); cap_c.location = (-220, 120)
    cap_c.domain = "POINT"; cap_c.capture_items.new("FLOAT", name="Length")
    pos = ng.nodes.new("GeometryNodeInputPosition"); pos.location = (-520, -200)
    cap_p = ng.nodes.new("GeometryNodeCaptureAttribute"); cap_p.location = (-220, -120)
    cap_p.domain = "POINT"; cap_p.capture_items.new("VECTOR", name="ProfPos")
    sep = ng.nodes.new("ShaderNodeSeparateXYZ"); sep.location = (40, -140)
    comb = ng.nodes.new("ShaderNodeCombineXYZ"); comb.location = (240, -60)

    ng.links.new(gi.outputs["Curve"], cap_c.inputs["Geometry"])
    ng.links.new(sp_param.outputs["Length"], cap_c.inputs["Length"])
    ng.links.new(gi.outputs["Profile Curve"], cap_p.inputs["Geometry"])
    ng.links.new(pos.outputs["Position"], cap_p.inputs["ProfPos"])
    ng.links.new(cap_p.outputs["ProfPos"], sep.inputs["Vector"])
    ng.links.new(sep.outputs["X"], comb.inputs["X"])
    ng.links.new(sep.outputs["Y"], comb.inputs["Y"])
    ng.links.new(cap_c.outputs["Length"], comb.inputs["Z"])
    ng.links.new(cap_c.outputs["Geometry"], go.inputs["Curve"])
    ng.links.new(cap_p.outputs["Geometry"], go.inputs["Profile Curve"])
    ng.links.new(comb.outputs["Vector"], go.inputs["uvWS"])
    return ng


def build_ng_mix_poly_angularity(seg_per_meter=12.0):
    """Reads Edit Mode Color Attribute '折线度' strictly from curve vertices."""
    ng = bpy.data.node_groups.new("曲线 · 折线度混合", "GeometryNodeTree")
    ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Angularity", in_out="OUTPUT", socket_type="NodeSocketFloat")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-960, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (860, 0)

    spl_len = ng.nodes.new("GeometryNodeSplineLength"); spl_len.location = (-960, 240)
    m_mul = ng.nodes.new("ShaderNodeMath"); m_mul.location = (-740, 240); m_mul.operation = "MULTIPLY_ADD"
    m_mul.inputs[1].default_value = seg_per_meter; m_mul.inputs[2].default_value = 1.0
    m_ceil = ng.nodes.new("ShaderNodeMath"); m_ceil.location = (-560, 240); m_ceil.operation = "CEIL"
    m_max = ng.nodes.new("ShaderNodeMath"); m_max.location = (-380, 240); m_max.operation = "MAXIMUM"; m_max.inputs[1].default_value = 4.0

    cap_cnt = ng.nodes.new("GeometryNodeCaptureAttribute"); cap_cnt.location = (-180, 120)
    cap_cnt.domain = "CURVE"; cap_cnt.capture_items.new("INT", name="SegCount")

    na = ng.nodes.new("GeometryNodeInputNamedAttribute"); na.location = (-960, -220)
    na.data_type = "FLOAT_COLOR"; na.inputs["Name"].default_value = "折线度"
    sep_col = ng.nodes.new("FunctionNodeSeparateColor"); sep_col.location = (-740, -220)

    cap_ang = ng.nodes.new("GeometryNodeCaptureAttribute"); cap_ang.location = (20, 120)
    cap_ang.domain = "POINT"; cap_ang.capture_items.new("FLOAT", name="Angularity")

    res_bez = ng.nodes.new("GeometryNodeResampleCurve"); res_bez.location = (240, 180); res_bez.inputs["Mode"].default_value = "Count"
    to_poly = ng.nodes.new("GeometryNodeCurveSplineType"); to_poly.location = (240, -80); to_poly.spline_type = "POLY"
    res_poly = ng.nodes.new("GeometryNodeResampleCurve"); res_poly.location = (420, -80); res_poly.inputs["Mode"].default_value = "Count"

    idx = ng.nodes.new("GeometryNodeInputIndex"); idx.location = (240, -280)
    pos = ng.nodes.new("GeometryNodeInputPosition"); pos.location = (240, -380)
    samp = ng.nodes.new("GeometryNodeSampleIndex"); samp.location = (440, -260); samp.data_type = "FLOAT_VECTOR"; samp.domain = "POINT"
    mix_pos = ng.nodes.new("ShaderNodeMix"); mix_pos.location = (620, -140); mix_pos.data_type = "VECTOR"; mix_pos.clamp_factor = True
    set_pos = ng.nodes.new("GeometryNodeSetPosition"); set_pos.location = (680, 140)

    ng.links.new(spl_len.outputs["Length"], m_mul.inputs[0])
    ng.links.new(m_mul.outputs["Value"], m_ceil.inputs[0])
    ng.links.new(m_ceil.outputs["Value"], m_max.inputs[0])
    ng.links.new(gi.outputs["Curve"], cap_cnt.inputs["Geometry"])
    ng.links.new(m_max.outputs["Value"], cap_cnt.inputs["SegCount"])
    ng.links.new(na.outputs["Attribute"], sep_col.inputs["Color"])
    ng.links.new(cap_cnt.outputs["Geometry"], cap_ang.inputs["Geometry"])
    ng.links.new(sep_col.outputs["Red"], cap_ang.inputs["Angularity"])
    ng.links.new(cap_ang.outputs["Geometry"], res_bez.inputs["Curve"])
    ng.links.new(cap_cnt.outputs["SegCount"], res_bez.inputs["Count"])
    ng.links.new(cap_ang.outputs["Geometry"], to_poly.inputs["Curve"])
    ng.links.new(to_poly.outputs["Curve"], res_poly.inputs["Curve"])
    ng.links.new(cap_cnt.outputs["SegCount"], res_poly.inputs["Count"])
    ng.links.new(res_poly.outputs["Curve"], samp.inputs["Geometry"])
    ng.links.new(pos.outputs["Position"], samp.inputs["Value"])
    ng.links.new(idx.outputs["Index"], samp.inputs["Index"])
    ng.links.new(cap_ang.outputs["Angularity"], get_input_by_id(mix_pos, "Factor_Float"))
    ng.links.new(pos.outputs["Position"], get_input_by_id(mix_pos, "A_Vector"))
    ng.links.new(samp.outputs["Value"], get_input_by_id(mix_pos, "B_Vector"))
    ng.links.new(res_bez.outputs["Curve"], set_pos.inputs["Geometry"])
    ng.links.new(get_output_by_id(mix_pos, "Result_Vector"), set_pos.inputs["Position"])
    ng.links.new(set_pos.outputs["Geometry"], go.inputs["Curve"])
    ng.links.new(cap_ang.outputs["Angularity"], go.inputs["Angularity"])
    return ng


def build_ng_sweep_curve_uvws(ng_uvws):
    ng = bpy.data.node_groups.new("曲线 · 扫掠成网", "GeometryNodeTree")
    ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Radius", in_out="INPUT", socket_type="NodeSocketFloat")
    s_seg = ng.interface.new_socket("Segments", in_out="INPUT", socket_type="NodeSocketInt")
    s_seg.default_value = 8; s_seg.min_value = 3; s_seg.max_value = 24
    ng.interface.new_socket("Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("uvWS", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-680, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (560, 0)

    # Curve Circle Radius=0.5 + Scale=Length(HL-HR) => FinalRadius = single handle length (1:1 WYSIWYG)
    circle = ng.nodes.new("GeometryNodeCurvePrimitiveCircle"); circle.location = (-380, -140)
    circle.mode = "RADIUS"; circle.inputs["Radius"].default_value = 0.5

    g_uvws = add_group_node(ng, ng_uvws, "世界尺度uvWS", (-80, 40), COL_DATA)
    c2m = ng.nodes.new("GeometryNodeCurveToMesh"); c2m.location = (240, 80); c2m.inputs["Fill Caps"].default_value = True

    ng.links.new(gi.outputs["Segments"], circle.inputs["Resolution"])
    ng.links.new(gi.outputs["Curve"], g_uvws.inputs["Curve"])
    ng.links.new(circle.outputs["Curve"], g_uvws.inputs["Profile Curve"])
    ng.links.new(g_uvws.outputs["Curve"], c2m.inputs["Curve"])
    ng.links.new(g_uvws.outputs["Profile Curve"], c2m.inputs["Profile Curve"])
    ng.links.new(gi.outputs["Radius"], c2m.inputs["Scale"])
    ng.links.new(c2m.outputs["Mesh"], go.inputs["Mesh"])
    ng.links.new(g_uvws.outputs["Curve"], go.inputs["Curve"])
    ng.links.new(g_uvws.outputs["uvWS"], go.inputs["uvWS"])
    return ng


def build_ng_stem_surface():
    ng = bpy.data.node_groups.new("曲线 · 表面属性与材质", "GeometryNodeTree")
    ng.interface.new_socket("Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("uvWS", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Angularity", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Material", in_out="INPUT", socket_type="NodeSocketMaterial")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-660, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (560, 0)

    sna_uv = ng.nodes.new("GeometryNodeStoreNamedAttribute"); sna_uv.location = (-360, 80)
    sna_uv.domain = "POINT"; sna_uv.data_type = "FLOAT_VECTOR"; sna_uv.inputs["Name"].default_value = "uvWS"
    sna_ang = ng.nodes.new("GeometryNodeStoreNamedAttribute"); sna_ang.location = (-120, 80)
    sna_ang.domain = "POINT"; sna_ang.data_type = "FLOAT"; sna_ang.inputs["Name"].default_value = "debug_angularity"
    smooth = ng.nodes.new("GeometryNodeSetShadeSmooth"); smooth.location = (120, 80); smooth.inputs["Shade Smooth"].default_value = True
    set_mat = ng.nodes.new("GeometryNodeSetMaterial"); set_mat.location = (320, 80)

    ng.links.new(gi.outputs["Mesh"], sna_uv.inputs["Geometry"])
    ng.links.new(gi.outputs["uvWS"], sna_uv.inputs["Value"])
    ng.links.new(sna_uv.outputs["Geometry"], sna_ang.inputs["Geometry"])
    ng.links.new(gi.outputs["Angularity"], sna_ang.inputs["Value"])
    ng.links.new(sna_ang.outputs["Geometry"], smooth.inputs["Geometry"])
    ng.links.new(smooth.outputs["Geometry"], set_mat.inputs["Geometry"])
    ng.links.new(gi.outputs["Material"], set_mat.inputs["Material"])
    ng.links.new(set_mat.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def build_ng_curve_to_mesh():
    """Stage 1: `Curve to Mesh` (Stem) — ONLY exposes `Segments` (exact PCG-Plants contract)."""
    ng_hr = build_ng_get_handle_radius()
    ng_uvws = build_ng_get_uvws()
    ng_mix = build_ng_mix_poly_angularity(seg_per_meter=12.0)
    ng_sweep = build_ng_sweep_curve_uvws(ng_uvws)
    ng_surf = build_ng_stem_surface()

    ng = bpy.data.node_groups.new("Curve to Mesh", "GeometryNodeTree")
    ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_seg = ng.interface.new_socket("Segments", in_out="INPUT", socket_type="NodeSocketInt")
    s_seg.default_value = 8; s_seg.min_value = 3; s_seg.max_value = 24
    ng.interface.new_socket("Material", in_out="INPUT", socket_type="NodeSocketMaterial")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-780, 0)
    g_rad = add_group_node(ng, ng_hr, "手柄半径提取", (-480, 120), COL_DATA)
    g_poly = add_group_node(ng, ng_mix, "折线度混合", (-180, 120), COL_POLICY)
    g_sweep = add_group_node(ng, ng_sweep, "扫掠成网", (120, 80), COL_FIXED)
    g_surf = add_group_node(ng, ng_surf, "表面属性与材质", (420, 80), COL_DETAIL)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (720, 0)

    ng.links.new(gi.outputs["Curve"], g_rad.inputs["Curve"])
    ng.links.new(g_rad.outputs["Curve"], g_poly.inputs["Curve"])
    ng.links.new(g_poly.outputs["Curve"], g_sweep.inputs["Curve"])
    ng.links.new(g_rad.outputs["Radius"], g_sweep.inputs["Radius"])
    ng.links.new(gi.outputs["Segments"], g_sweep.inputs["Segments"])
    ng.links.new(g_sweep.outputs["Mesh"], g_surf.inputs["Mesh"])
    ng.links.new(g_sweep.outputs["uvWS"], g_surf.inputs["uvWS"])
    ng.links.new(g_poly.outputs["Angularity"], g_surf.inputs["Angularity"])
    ng.links.new(gi.outputs["Material"], g_surf.inputs["Material"])
    ng.links.new(g_surf.outputs["Geometry"], go.inputs["Geometry"])
    ng.links.new(g_sweep.outputs["Curve"], go.inputs["Curve"])
    return ng


# ---------------------------------------------------------------------------
# 3. Curve to Prefab (Shared Module for Leaf Curves & Petal Curves)
# ---------------------------------------------------------------------------

def build_ng_prefab_normalize():
    """Normalize prefab local coordinates along +X -> t in [0, 1], plus proportional ratio s = CurveLen / PrefabLen."""
    ng = bpy.data.node_groups.new("预制 · 归一化与比例", "GeometryNodeTree")
    ng.interface.new_socket("Prefab", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Spline", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Factor", in_out="OUTPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Local Y", in_out="OUTPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Local Z", in_out="OUTPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Ratio Scale", in_out="OUTPUT", socket_type="NodeSocketFloat")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-960, 0)
    bbox = ng.nodes.new("GeometryNodeBoundBox"); bbox.location = (-660, 180)
    sep_min = ng.nodes.new("ShaderNodeSeparateXYZ"); sep_min.location = (-400, 260)
    sep_max = ng.nodes.new("ShaderNodeSeparateXYZ"); sep_max.location = (-400, 100)
    m_span = ng.nodes.new("ShaderNodeMath"); m_span.location = (-160, 180); m_span.operation = "SUBTRACT"
    m_safe = ng.nodes.new("ShaderNodeMath"); m_safe.location = (60, 180); m_safe.operation = "MAXIMUM"; m_safe.inputs[1].default_value = 0.001

    pos = ng.nodes.new("GeometryNodeInputPosition"); pos.location = (-660, -120)
    sep_p = ng.nodes.new("ShaderNodeSeparateXYZ"); sep_p.location = (-400, -120)
    m_dx = ng.nodes.new("ShaderNodeMath"); m_dx.location = (-160, -40); m_dx.operation = "SUBTRACT"
    m_div = ng.nodes.new("ShaderNodeMath"); m_div.location = (280, 60); m_div.operation = "DIVIDE"; m_div.use_clamp = True

    clen = ng.nodes.new("GeometryNodeCurveLength"); clen.location = (-160, -320)
    m_ratio = ng.nodes.new("ShaderNodeMath"); m_ratio.location = (280, -240); m_ratio.operation = "DIVIDE"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (580, 0)

    ng.links.new(gi.outputs["Prefab"], bbox.inputs["Geometry"])
    ng.links.new(bbox.outputs["Min"], sep_min.inputs["Vector"])
    ng.links.new(bbox.outputs["Max"], sep_max.inputs["Vector"])
    ng.links.new(sep_max.outputs["X"], m_span.inputs[0])
    ng.links.new(sep_min.outputs["X"], m_span.inputs[1])
    ng.links.new(m_span.outputs["Value"], m_safe.inputs[0])

    ng.links.new(pos.outputs["Position"], sep_p.inputs["Vector"])
    ng.links.new(sep_p.outputs["X"], m_dx.inputs[0])
    ng.links.new(sep_min.outputs["X"], m_dx.inputs[1])
    ng.links.new(m_dx.outputs["Value"], m_div.inputs[0])
    ng.links.new(m_safe.outputs["Value"], m_div.inputs[1])

    ng.links.new(gi.outputs["Spline"], clen.inputs["Curve"])
    ng.links.new(clen.outputs["Length"], m_ratio.inputs[0])
    ng.links.new(m_safe.outputs["Value"], m_ratio.inputs[1])

    ng.links.new(m_div.outputs["Value"], go.inputs["Factor"])
    ng.links.new(sep_p.outputs["Y"], go.inputs["Local Y"])
    ng.links.new(sep_p.outputs["Z"], go.inputs["Local Z"])
    ng.links.new(m_ratio.outputs["Value"], go.inputs["Ratio Scale"])
    return ng


def build_ng_curve_flipfree_frame():
    """Sample single spline at Factor -> flip-free Z-Up basis (B, N) rotated by Curve Tilt + Curve Radius."""
    ng = bpy.data.node_groups.new("预制 · 曲线无翻转标架", "GeometryNodeTree")
    ng.interface.new_socket("Spline", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Factor", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Position", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Side B", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Up N", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Curve Radius", in_out="OUTPUT", socket_type="NodeSocketFloat")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1040, 0)
    tilt_in = ng.nodes.new("GeometryNodeInputCurveTilt"); tilt_in.location = (-1040, -240)
    rad_in = ng.nodes.new("GeometryNodeInputRadius"); rad_in.location = (-1040, -380)

    sc_t = ng.nodes.new("GeometryNodeSampleCurve"); sc_t.location = (-700, 140)
    sc_t.data_type = "FLOAT"; sc_t.mode = "FACTOR"
    sc_r = ng.nodes.new("GeometryNodeSampleCurve"); sc_r.location = (-700, -260)
    sc_r.data_type = "FLOAT"; sc_r.mode = "FACTOR"

    # Flip-free Z-up frame: B0 = Normalize(Cross(Up, T)), fallback (0,1,0) if T near vertical
    v_up = ng.nodes.new("FunctionNodeInputVector"); v_up.location = (-700, -40); v_up.vector = (0.0, 0.0, 1.0)
    v_fb = ng.nodes.new("FunctionNodeInputVector"); v_fb.location = (-440, -140); v_fb.vector = (0.0, 1.0, 0.0)
    v_cross_b = ng.nodes.new("ShaderNodeVectorMath"); v_cross_b.location = (-440, 80); v_cross_b.operation = "CROSS_PRODUCT"
    v_len_b = ng.nodes.new("ShaderNodeVectorMath"); v_len_b.location = (-200, -40); v_len_b.operation = "LENGTH"
    cmp_ok = ng.nodes.new("FunctionNodeCompare"); cmp_ok.location = (20, -40); cmp_ok.data_type = "FLOAT"; cmp_ok.operation = "GREATER_THAN"
    cmp_ok.inputs["B"].default_value = 0.001
    sw_b = ng.nodes.new("GeometryNodeSwitch"); sw_b.location = (240, 60); sw_b.input_type = "VECTOR"
    v_norm_b = ng.nodes.new("ShaderNodeVectorMath"); v_norm_b.location = (460, 60); v_norm_b.operation = "NORMALIZE"
    v_cross_n = ng.nodes.new("ShaderNodeVectorMath"); v_cross_n.location = (460, -140); v_cross_n.operation = "CROSS_PRODUCT"

    rot_b = ng.nodes.new("ShaderNodeVectorRotate"); rot_b.location = (700, 80); rot_b.rotation_type = "AXIS_ANGLE"
    rot_n = ng.nodes.new("ShaderNodeVectorRotate"); rot_n.location = (700, -140); rot_n.rotation_type = "AXIS_ANGLE"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (980, 0)

    ng.links.new(gi.outputs["Spline"], sc_t.inputs["Curves"])
    ng.links.new(tilt_in.outputs["Tilt"], sc_t.inputs["Value"])
    ng.links.new(gi.outputs["Factor"], sc_t.inputs["Factor"])

    ng.links.new(gi.outputs["Spline"], sc_r.inputs["Curves"])
    ng.links.new(rad_in.outputs["Radius"], sc_r.inputs["Value"])
    ng.links.new(gi.outputs["Factor"], sc_r.inputs["Factor"])

    ng.links.new(v_up.outputs["Vector"], v_cross_b.inputs[0])
    ng.links.new(sc_t.outputs["Tangent"], v_cross_b.inputs[1])
    ng.links.new(v_cross_b.outputs["Vector"], v_len_b.inputs[0])
    ng.links.new(v_len_b.outputs["Value"], cmp_ok.inputs["A"])
    ng.links.new(cmp_ok.outputs["Result"], sw_b.inputs["Switch"])
    ng.links.new(v_fb.outputs["Vector"], sw_b.inputs["False"])
    ng.links.new(v_cross_b.outputs["Vector"], sw_b.inputs["True"])
    ng.links.new(sw_b.outputs["Output"], v_norm_b.inputs[0])

    ng.links.new(sc_t.outputs["Tangent"], v_cross_n.inputs[0])
    ng.links.new(v_norm_b.outputs["Vector"], v_cross_n.inputs[1])

    ng.links.new(v_norm_b.outputs["Vector"], rot_b.inputs["Vector"])
    ng.links.new(sc_t.outputs["Tangent"], rot_b.inputs["Axis"])
    ng.links.new(sc_t.outputs["Value"], rot_b.inputs["Angle"])

    ng.links.new(v_cross_n.outputs["Vector"], rot_n.inputs["Vector"])
    ng.links.new(sc_t.outputs["Tangent"], rot_n.inputs["Axis"])
    ng.links.new(sc_t.outputs["Value"], rot_n.inputs["Angle"])

    ng.links.new(sc_t.outputs["Position"], go.inputs["Position"])
    ng.links.new(rot_b.outputs["Vector"], go.inputs["Side B"])
    ng.links.new(rot_n.outputs["Vector"], go.inputs["Up N"])
    ng.links.new(sc_r.outputs["Value"], go.inputs["Curve Radius"])
    return ng


def build_ng_deform_prefab_to_frame():
    """Place each prefab vertex at P_curve + (y * Ratio * Radius * ObjScale.Y) * B + (z * Ratio * ObjScale.Z) * N."""
    ng = bpy.data.node_groups.new("预制 · 沿曲线形变定位", "GeometryNodeTree")
    ng.interface.new_socket("Prefab", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Curve Position", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Side B", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Up N", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Local Y", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Local Z", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Ratio Scale", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Curve Radius", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-920, 0)
    sep_os = ng.nodes.new("ShaderNodeSeparateXYZ"); sep_os.location = (-640, -320)

    # y_off = Local Y * Ratio * CurveRadius * ObjScale.Y
    m_y1 = ng.nodes.new("ShaderNodeMath"); m_y1.location = (-600, 60); m_y1.operation = "MULTIPLY"
    m_y2 = ng.nodes.new("ShaderNodeMath"); m_y2.location = (-360, 60); m_y2.operation = "MULTIPLY"
    m_y3 = ng.nodes.new("ShaderNodeMath"); m_y3.location = (-140, 60); m_y3.operation = "MULTIPLY"
    v_sb = ng.nodes.new("ShaderNodeVectorMath"); v_sb.location = (100, 120); v_sb.operation = "SCALE"

    # z_off = Local Z * Ratio * ObjScale.Z
    m_z1 = ng.nodes.new("ShaderNodeMath"); m_z1.location = (-360, -180); m_z1.operation = "MULTIPLY"
    m_z2 = ng.nodes.new("ShaderNodeMath"); m_z2.location = (-140, -180); m_z2.operation = "MULTIPLY"
    v_sn = ng.nodes.new("ShaderNodeVectorMath"); v_sn.location = (100, -140); v_sn.operation = "SCALE"

    v_add1 = ng.nodes.new("ShaderNodeVectorMath"); v_add1.location = (340, 80); v_add1.operation = "ADD"
    v_add2 = ng.nodes.new("ShaderNodeVectorMath"); v_add2.location = (560, 80); v_add2.operation = "ADD"
    set_p = ng.nodes.new("GeometryNodeSetPosition"); set_p.location = (800, 140)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (1080, 140)

    ng.links.new(gi.outputs["Object Scale"], sep_os.inputs["Vector"])
    ng.links.new(gi.outputs["Local Y"], m_y1.inputs[0])
    ng.links.new(gi.outputs["Ratio Scale"], m_y1.inputs[1])
    ng.links.new(m_y1.outputs["Value"], m_y2.inputs[0])
    ng.links.new(gi.outputs["Curve Radius"], m_y2.inputs[1])
    ng.links.new(m_y2.outputs["Value"], m_y3.inputs[0])
    ng.links.new(sep_os.outputs["Y"], m_y3.inputs[1])
    ng.links.new(gi.outputs["Side B"], v_sb.inputs[0])
    ng.links.new(m_y3.outputs["Value"], v_sb.inputs["Scale"])

    ng.links.new(gi.outputs["Local Z"], m_z1.inputs[0])
    ng.links.new(gi.outputs["Ratio Scale"], m_z1.inputs[1])
    ng.links.new(m_z1.outputs["Value"], m_z2.inputs[0])
    ng.links.new(sep_os.outputs["Z"], m_z2.inputs[1])
    ng.links.new(gi.outputs["Up N"], v_sn.inputs[0])
    ng.links.new(m_z2.outputs["Value"], v_sn.inputs["Scale"])

    ng.links.new(gi.outputs["Curve Position"], v_add1.inputs[0])
    ng.links.new(v_sb.outputs["Vector"], v_add1.inputs[1])
    ng.links.new(v_add1.outputs["Vector"], v_add2.inputs[0])
    ng.links.new(v_sn.outputs["Vector"], v_add2.inputs[1])

    ng.links.new(gi.outputs["Prefab"], set_p.inputs["Geometry"])
    ng.links.new(v_add2.outputs["Vector"], set_p.inputs["Position"])
    ng.links.new(set_p.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def build_ng_curve_to_prefab():
    """Stages 2–3 (Shared): Deform & place a Prefab smoothly along every spline of a CURVES object."""
    ng_norm = build_ng_prefab_normalize()
    ng_frm = build_ng_curve_flipfree_frame()
    ng_def = build_ng_deform_prefab_to_frame()

    ng = bpy.data.node_groups.new("Curve to Prefab", "GeometryNodeTree")
    ng.interface.new_socket("Curves", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Prefab", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_os = ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    s_os.default_value = (1.0, 1.0, 1.0)
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1040, 0)
    fi = ng.nodes.new("GeometryNodeForeachGeometryElementInput"); fi.location = (-740, 120)
    g_norm = add_group_node(ng, ng_norm, "归一化与比例", (-420, 160), COL_DATA)
    g_frm = add_group_node(ng, ng_frm, "曲线无翻转标架", (-80, 160), COL_POLICY)
    g_def = add_group_node(ng, ng_def, "沿曲线形变定位", (280, 100), COL_FIXED)
    fo = ng.nodes.new("GeometryNodeForeachGeometryElementOutput"); fo.location = (640, 100)
    fi.pair_with_output(fo); fo.domain = "CURVE"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (940, 100)

    ng.links.new(gi.outputs["Curves"], fi.inputs["Geometry"])
    ng.links.new(gi.outputs["Prefab"], g_norm.inputs["Prefab"])
    ng.links.new(fi.outputs["Element"], g_norm.inputs["Spline"])

    ng.links.new(fi.outputs["Element"], g_frm.inputs["Spline"])
    ng.links.new(g_norm.outputs["Factor"], g_frm.inputs["Factor"])

    ng.links.new(gi.outputs["Prefab"], g_def.inputs["Prefab"])
    ng.links.new(g_frm.outputs["Position"], g_def.inputs["Curve Position"])
    ng.links.new(g_frm.outputs["Side B"], g_def.inputs["Side B"])
    ng.links.new(g_frm.outputs["Up N"], g_def.inputs["Up N"])
    ng.links.new(g_norm.outputs["Local Y"], g_def.inputs["Local Y"])
    ng.links.new(g_norm.outputs["Local Z"], g_def.inputs["Local Z"])
    ng.links.new(g_norm.outputs["Ratio Scale"], g_def.inputs["Ratio Scale"])
    ng.links.new(g_frm.outputs["Curve Radius"], g_def.inputs["Curve Radius"])
    ng.links.new(gi.outputs["Object Scale"], g_def.inputs["Object Scale"])

    ng.links.new(g_def.outputs["Geometry"], fo.inputs["Generation_0"])
    ng.links.new(fo.outputs["Generation_0"], go.inputs["Geometry"])
    return ng


# ---------------------------------------------------------------------------
# 4. Endpoint to Prefab (Stamen Instanced Directly at Stem Top)
# ---------------------------------------------------------------------------

def build_ng_endpoint_to_prefab():
    """Stage 4: Instance Stamen Prefab directly at the top endpoint of every stem spline."""
    ng = bpy.data.node_groups.new("Endpoint to Prefab", "GeometryNodeTree")
    ng.interface.new_socket("Stem Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Prefab", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_os = ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    s_os.default_value = (1.0, 1.0, 1.0)
    ng.interface.new_socket("Instances", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-720, 0)
    ep = ng.nodes.new("GeometryNodeCurveEndpointSelection"); ep.location = (-400, 180)
    ep.inputs["Start Size"].default_value = 0; ep.inputs["End Size"].default_value = 1
    tan = ng.nodes.new("GeometryNodeInputTangent"); tan.location = (-720, -220)
    ar = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar.location = (-400, -180)
    ar.axis = "Z"; ar.pivot_axis = "AUTO"
    iop = ng.nodes.new("GeometryNodeInstanceOnPoints"); iop.location = (-60, 40)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (260, 40)

    ng.links.new(tan.outputs["Tangent"], ar.inputs["Vector"])
    ng.links.new(gi.outputs["Stem Curve"], iop.inputs["Points"])
    ng.links.new(ep.outputs["Selection"], iop.inputs["Selection"])
    ng.links.new(gi.outputs["Prefab"], iop.inputs["Instance"])
    ng.links.new(ar.outputs["Rotation"], iop.inputs["Rotation"])
    ng.links.new(gi.outputs["Object Scale"], iop.inputs["Scale"])
    ng.links.new(iop.outputs["Instances"], go.inputs["Instances"])
    return ng


# ---------------------------------------------------------------------------
# 5. Debug View Switch & Top-Level `PCG_Flower`
# ---------------------------------------------------------------------------

def build_ng_flower_debug_switch(ang_mat):
    """Stage 5: Debug View Switch (0: Full Plant, 1: Stem Only, 2: Bloom [Petals+Stamen], 3: Angularity)."""
    ng = bpy.data.node_groups.new("调试 · 植株视图切换", "GeometryNodeTree")
    ng.interface.new_socket("Debug View", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Stem", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Leaves", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Petals", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Stamen", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-760, 0)
    j_bloom = ng.nodes.new("GeometryNodeJoinGeometry"); j_bloom.location = (-360, -80)
    j_full = ng.nodes.new("GeometryNodeJoinGeometry"); j_full.location = (-80, 140)
    mat_ang = ng.nodes.new("GeometryNodeSetMaterial"); mat_ang.location = (-80, -240); mat_ang.inputs["Material"].default_value = ang_mat

    sw = ng.nodes.new("GeometryNodeIndexSwitch"); sw.location = (240, 40); sw.data_type = "GEOMETRY"
    while len(sw.index_switch_items) < 4:
        sw.index_switch_items.new()
    go = ng.nodes.new("NodeGroupOutput"); go.location = (540, 40)

    ng.links.new(gi.outputs["Petals"], j_bloom.inputs["Geometry"])
    ng.links.new(gi.outputs["Stamen"], j_bloom.inputs["Geometry"])

    ng.links.new(gi.outputs["Stem"], j_full.inputs["Geometry"])
    ng.links.new(gi.outputs["Leaves"], j_full.inputs["Geometry"])
    ng.links.new(j_bloom.outputs["Geometry"], j_full.inputs["Geometry"])

    ng.links.new(gi.outputs["Stem"], mat_ang.inputs["Geometry"])

    ng.links.new(gi.outputs["Debug View"], sw.inputs["Index"])
    ng.links.new(j_full.outputs["Geometry"], sw.inputs[1])   # 0: Full Flower
    ng.links.new(gi.outputs["Stem"], sw.inputs[2])           # 1: Stem only
    ng.links.new(j_bloom.outputs["Geometry"], sw.inputs[3])  # 2: Bloom (Petals + Stamen)
    ng.links.new(mat_ang.outputs["Geometry"], sw.inputs[4])  # 3: Angularity heatmap
    ng.links.new(sw.outputs["Output"], go.inputs["Geometry"])
    return ng


def build_ng_pcg_flower(ang_mat):
    """Top-Level `PCG_Flower` (13 nodes incl. Object Infos, 0 Frames, ONLY 1 geometric param: `Segments`)."""
    ng_c2m = build_ng_curve_to_mesh()
    ng_c2p = build_ng_curve_to_prefab()
    ng_ep = build_ng_endpoint_to_prefab()
    ng_dbg = build_ng_flower_debug_switch(ang_mat)

    ng = bpy.data.node_groups.new("PCG_Flower", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")

    s_dbg = ng.interface.new_socket("Debug View", in_out="INPUT", socket_type="NodeSocketInt")
    s_dbg.default_value = 0; s_dbg.min_value = 0; s_dbg.max_value = 3
    s_dbg.description = "0: 完整植株 | 1: 仅根茎 | 2: 仅花头(花+蕊) | 3: 折线度热力图"

    p_assets = ng.interface.new_panel("Assets", default_closed=False)
    ng.interface.new_socket("Stem Curves", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Leaf Curves", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Petal Curves", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Leaf Prefab", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Petal Prefab", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Stamen Prefab", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Stem Material", in_out="INPUT", socket_type="NodeSocketMaterial", parent=p_assets)

    p_stem = ng.interface.new_panel("Stem", default_closed=False)
    s_seg = ng.interface.new_socket("Segments", in_out="INPUT", socket_type="NodeSocketInt", parent=p_stem)
    s_seg.default_value = 8; s_seg.min_value = 3; s_seg.max_value = 24
    s_seg.description = "茎截面圆环段数（粗细由手柄 1:1 物理控制，折线度由点颜色属性控制）"

    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1160, 0)

    oi_sc = ng.nodes.new("GeometryNodeObjectInfo"); oi_sc.location = (-780, 420); oi_sc.transform_space = "RELATIVE"; oi_sc.label = "茎曲线"
    oi_lc = ng.nodes.new("GeometryNodeObjectInfo"); oi_lc.location = (-780, 140); oi_lc.transform_space = "RELATIVE"; oi_lc.label = "叶曲线"
    oi_lp = ng.nodes.new("GeometryNodeObjectInfo"); oi_lp.location = (-780, -40); oi_lp.transform_space = "ORIGINAL"; oi_lp.label = "叶预制件"
    oi_pc = ng.nodes.new("GeometryNodeObjectInfo"); oi_pc.location = (-780, -240); oi_pc.transform_space = "RELATIVE"; oi_pc.label = "花曲线"
    oi_pp = ng.nodes.new("GeometryNodeObjectInfo"); oi_pp.location = (-780, -420); oi_pp.transform_space = "ORIGINAL"; oi_pp.label = "花预制件"
    oi_sp = ng.nodes.new("GeometryNodeObjectInfo"); oi_sp.location = (-400, -420); oi_sp.transform_space = "ORIGINAL"; oi_sp.label = "蕊预制件"

    g1_stem = add_group_node(ng, ng_c2m, "1. Curve to Mesh · 茎", (-340, 400), COL_FIXED)
    g2_leaf = add_group_node(ng, ng_c2p, "2. Curve to Prefab · 叶", (-340, 80), COL_FIXED)
    g3_petal = add_group_node(ng, ng_c2p, "3. Curve to Prefab · 花", (-340, -180), COL_FIXED)
    g4_stam = add_group_node(ng, ng_ep, "4. Endpoint to Prefab · 蕊", (40, -220), COL_POLICY)
    g5_dbg = add_group_node(ng, ng_dbg, "5. 调试 · 植株视图切换", (420, 120), COL_DETAIL)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (760, 120)

    ng.links.new(gi.outputs["Stem Curves"], oi_sc.inputs["Object"])
    ng.links.new(gi.outputs["Leaf Curves"], oi_lc.inputs["Object"])
    ng.links.new(gi.outputs["Leaf Prefab"], oi_lp.inputs["Object"])
    ng.links.new(gi.outputs["Petal Curves"], oi_pc.inputs["Object"])
    ng.links.new(gi.outputs["Petal Prefab"], oi_pp.inputs["Object"])
    ng.links.new(gi.outputs["Stamen Prefab"], oi_sp.inputs["Object"])

    ng.links.new(oi_sc.outputs["Geometry"], g1_stem.inputs["Curve"])
    ng.links.new(gi.outputs["Segments"], g1_stem.inputs["Segments"])
    ng.links.new(gi.outputs["Stem Material"], g1_stem.inputs["Material"])

    ng.links.new(oi_lc.outputs["Geometry"], g2_leaf.inputs["Curves"])
    ng.links.new(oi_lp.outputs["Geometry"], g2_leaf.inputs["Prefab"])
    ng.links.new(oi_lp.outputs["Scale"], g2_leaf.inputs["Object Scale"])

    ng.links.new(oi_pc.outputs["Geometry"], g3_petal.inputs["Curves"])
    ng.links.new(oi_pp.outputs["Geometry"], g3_petal.inputs["Prefab"])
    ng.links.new(oi_pp.outputs["Scale"], g3_petal.inputs["Object Scale"])

    ng.links.new(g1_stem.outputs["Curve"], g4_stam.inputs["Stem Curve"])
    ng.links.new(oi_sp.outputs["Geometry"], g4_stam.inputs["Prefab"])
    ng.links.new(oi_sp.outputs["Scale"], g4_stam.inputs["Object Scale"])

    ng.links.new(gi.outputs["Debug View"], g5_dbg.inputs["Debug View"])
    ng.links.new(g1_stem.outputs["Geometry"], g5_dbg.inputs["Stem"])
    ng.links.new(g2_leaf.outputs["Geometry"], g5_dbg.inputs["Leaves"])
    ng.links.new(g3_petal.outputs["Geometry"], g5_dbg.inputs["Petals"])
    ng.links.new(g4_stam.outputs["Instances"], g5_dbg.inputs["Stamen"])
    ng.links.new(g5_dbg.outputs["Geometry"], go.inputs["Geometry"])
    return ng


# ---------------------------------------------------------------------------
# 6. Blender 5.2 CURVES Builders (1:1 Handle Radius + Edit Mode `折线度`)
# ---------------------------------------------------------------------------

def make_curves_object(name, splines_spec, col, add_angularity=True):
    """Build Blender 5.2 CURVES object with Bézier points.

    Each spline in splines_spec is a list of dicts:
      {"co": (x,y,z), "hl": (x,y,z) or None, "hr": (x,y,z) or None,
       "r_handle": float (for 1:1 handle radius stems), "rad": float (curve radius, default 1.0),
       "tilt": float (radians), "ang": float (0..1 for 折线度)}
    """
    c = bpy.data.curves.new(name + "_tmp", "CURVE")
    c.dimensions = "3D"
    all_ang = []

    for pts in splines_spec:
        sp = c.splines.new("BEZIER")
        if len(pts) > 1:
            sp.bezier_points.add(len(pts) - 1)
        n_pts = len(pts)
        for i, p in enumerate(pts):
            co = mathutils.Vector(p["co"])
            bp = sp.bezier_points[i]
            bp.co = co
            bp.radius = float(p.get("rad", 1.0))
            bp.tilt = float(p.get("tilt", 0.0))

            if p.get("hl") is not None and p.get("hr") is not None:
                bp.handle_left_type = "FREE"
                bp.handle_right_type = "FREE"
                bp.handle_left = mathutils.Vector(p["hl"])
                bp.handle_right = mathutils.Vector(p["hr"])
            elif p.get("r_handle") is not None:
                # 1:1 WYSIWYG handle radius aligned along tangent
                if i == 0:
                    t_dir = mathutils.Vector(pts[1]["co"]) - co
                elif i == n_pts - 1:
                    t_dir = co - mathutils.Vector(pts[i - 1]["co"])
                else:
                    t_dir = mathutils.Vector(pts[i + 1]["co"]) - mathutils.Vector(pts[i - 1]["co"])
                t_dir = t_dir.normalized() if t_dir.length > 1e-6 else mathutils.Vector((0.0, 0.0, 1.0))
                h = float(p["r_handle"])
                bp.handle_left_type = "FREE"
                bp.handle_right_type = "FREE"
                bp.handle_left = co - t_dir * h
                bp.handle_right = co + t_dir * h
            else:
                bp.handle_left_type = "AUTO"
                bp.handle_right_type = "AUTO"

            all_ang.append(float(p.get("ang", 0.15)))

    obj = bpy.data.objects.new(name, c)
    col.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="CURVES")
    curves_obj = bpy.context.active_object
    curves_obj.name = name
    curves_obj.data.name = name

    if add_angularity:
        ca = curves_obj.data.color_attributes.new("折线度", "FLOAT_COLOR", "POINT")
        for idx, ang in enumerate(all_ang):
            if idx < len(ca.data):
                ca.data[idx].color = (ang, ang, ang, 1.0)
        curves_obj.data.attributes.active = ca
    return curves_obj


def eval_stem_point(stem_pts, t):
    """Evaluate smooth piecewise cubic/linear point & tangent along stem control points for seating leaves/petals."""
    n = len(stem_pts) - 1
    u = max(0.0, min(1.0, t)) * n
    i0 = min(n - 1, int(math.floor(u)))
    f = u - i0
    p0 = mathutils.Vector(stem_pts[i0]["co"])
    p1 = mathutils.Vector(stem_pts[i0 + 1]["co"])
    pos = p0.lerp(p1, f)
    tan = (p1 - p0).normalized() if (p1 - p0).length > 1e-6 else mathutils.Vector((0, 0, 1))
    return pos, tan


def build_flower_curves_rose(stem_pts):
    """Generate artistic rose leaf curves (stem leaves + 5 calyx) & 3-tier cupped petal curves."""
    tip_pos, tip_tan = eval_stem_point(stem_pts, 1.0)
    # Build tangent frame at bloom tip so petals naturally orient with bent stems!
    q_tip = mathutils.Vector((0, 0, 1)).rotation_difference(tip_tan)

    def world_pt(origin, local_v):
        return tuple(origin + (q_tip @ mathutils.Vector(local_v)))

    # Leaves along stem (golden-angle spiral, 6 lush arching leaves + 5 short calyx sepals under bloom)
    leaf_splines = []
    golden = math.radians(137.5)
    for k in range(6):
        t = 0.16 + 0.115 * k
        base, _ = eval_stem_point(stem_pts, t)
        ang = k * golden + 0.35
        length = 0.88 - 0.08 * k
        dx, dy = math.cos(ang), math.sin(ang)
        p0 = base
        p1 = base + mathutils.Vector((dx * length * 0.42, dy * length * 0.42, length * 0.36))
        p2 = base + mathutils.Vector((dx * length * 0.85, dy * length * 0.85, length * 0.24))
        p3 = base + mathutils.Vector((dx * length * 1.05, dy * length * 1.05, -length * 0.06))
        leaf_splines.append([
            {"co": tuple(p0), "rad": 0.90},
            {"co": tuple(p1), "rad": 1.05},
            {"co": tuple(p2), "rad": 1.00},
            {"co": tuple(p3), "rad": 0.85},
        ])

    # 5 short spreading calyx/sepals right under the flower head
    calyx_base = tip_pos - tip_tan * 0.03
    for k in range(5):
        ang = 2.0 * math.pi * k / 5.0 + 0.2
        dx, dy = math.cos(ang), math.sin(ang)
        leaf_splines.append([
            {"co": world_pt(calyx_base, (dx * 0.015, dy * 0.015, 0.0)), "rad": 0.72},
            {"co": world_pt(calyx_base, (dx * 0.14, dy * 0.14, 0.01)), "rad": 0.78},
            {"co": world_pt(calyx_base, (dx * 0.27, dy * 0.27, -0.05)), "rad": 0.65},
        ])

    # 3 concentric tiers of rose petals around tip_pos (18 petals total)
    petal_splines = []
    tiers = [
        # (count, phase, r_base, z_base, mid_r, mid_z, tip_r, tip_z, rad)
        (5, 0.15, 0.045, 0.02, 0.12, 0.18, 0.09, 0.32, 0.82),   # Inner upright cupped bud
        (6, 0.65, 0.060, 0.01, 0.20, 0.16, 0.24, 0.31, 0.95),   # Middle bloom petals
        (7, 0.35, 0.070, 0.00, 0.26, 0.10, 0.37, 0.19, 1.05),   # Outer spreading petals
    ]
    for cnt, phase, rb, zb, mr, mz, tr, tz, w_rad in tiers:
        for k in range(cnt):
            ang = 2.0 * math.pi * k / cnt + phase
            dx, dy = math.cos(ang), math.sin(ang)
            # Slight organic petal-to-petal height & twist variation
            jit = 0.025 * math.sin(k * 2.3 + phase * 5.0)
            petal_splines.append([
                {"co": world_pt(tip_pos, (dx * rb, dy * rb, zb)), "rad": w_rad * 0.85, "tilt": jit * 2.5},
                {"co": world_pt(tip_pos, (dx * mr, dy * mr, mz + jit)), "rad": w_rad, "tilt": jit * 2.5},
                {"co": world_pt(tip_pos, (dx * tr, dy * tr, tz + jit * 1.4)), "rad": w_rad * 0.95, "tilt": jit * 2.5},
            ])
    return leaf_splines, petal_splines


def build_flower_curves_open(stem_pts):
    """Wide open 10-petal lily/cosmos-style bloom purely by curving petals outward."""
    tip_pos, tip_tan = eval_stem_point(stem_pts, 1.0)
    q_tip = mathutils.Vector((0, 0, 1)).rotation_difference(tip_tan)

    def world_pt(origin, local_v):
        return tuple(origin + (q_tip @ mathutils.Vector(local_v)))

    leaf_splines = []
    for k in range(4):
        t = 0.18 + 0.16 * k
        base, _ = eval_stem_point(stem_pts, t)
        ang = k * math.radians(145.0) + 0.6
        dx, dy = math.cos(ang), math.sin(ang)
        length = 0.78 - 0.07 * k
        leaf_splines.append([
            {"co": tuple(base), "rad": 0.75},
            {"co": tuple(base + mathutils.Vector((dx * length * 0.45, dy * length * 0.45, length * 0.40))), "rad": 0.85},
            {"co": tuple(base + mathutils.Vector((dx * length * 0.98, dy * length * 0.98, length * 0.05))), "rad": 0.70},
        ])

    petal_splines = []
    for tier_i, (cnt, phase, tz, tr, w_rad) in enumerate([(5, 0.0, 0.13, 0.42, 0.78), (5, math.pi/5.0, 0.06, 0.44, 0.84)]):
        for k in range(cnt):
            ang = 2.0 * math.pi * k / cnt + phase
            dx, dy = math.cos(ang), math.sin(ang)
            petal_splines.append([
                {"co": world_pt(tip_pos, (dx * 0.04, dy * 0.04, 0.01)), "rad": w_rad * 0.8},
                {"co": world_pt(tip_pos, (dx * tr * 0.55, dy * tr * 0.55, tz + 0.06)), "rad": w_rad},
                {"co": world_pt(tip_pos, (dx * tr, dy * tr, tz - 0.04)), "rad": w_rad * 0.9},
            ])
    return leaf_splines, petal_splines


def setup_studio(scene, world, sun_key_d, sun_fill_d, cam_loc, cam_target, prefix):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.world = world

    col = bpy.data.collections.new(f"Studio_{prefix}")
    scene.collection.children.link(col)

    sun = bpy.data.objects.new(f"Sun_Key_{prefix}", sun_key_d)
    sun.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))
    col.objects.link(sun)

    fill = bpy.data.objects.new(f"Sun_Fill_{prefix}", sun_fill_d)
    fill.rotation_euler = (math.radians(65), 0.0, math.radians(145))
    col.objects.link(fill)

    cam_d = bpy.data.cameras.new(f"Cam_{prefix}")
    cam_d.lens = 50.0
    cam = bpy.data.objects.new(f"Cam_{prefix}", cam_d)
    cam.location = cam_loc
    cam.rotation_euler = (mathutils.Vector(cam_target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam)
    scene.camera = cam


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Bake Prefabs & Materials from source PCG花
    me_leaf, me_petal, me_stamen, mat_stem, mat_petal, mat_stamen = bake_prefabs_from_source()
    ang_mat = create_angularity_debug_material()

    # 2. Build modular curve-driven PCG_Flower node group
    ng_flower = build_ng_pcg_flower(ang_mat)

    world = bpy.data.worlds.new("StudioWorld")
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.48, 0.54, 0.62, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    sun_key_d = bpy.data.lights.new("Sun_Key", "SUN"); sun_key_d.energy = 3.2; sun_key_d.color = (1.0, 0.96, 0.88)
    sun_fill_d = bpy.data.lights.new("Sun_Fill", "SUN"); sun_fill_d.energy = 1.0; sun_fill_d.color = (0.72, 0.84, 1.0)

    # 3. Shared Prefabs collection (neatly positioned at X=-1.8 for 1:1 inspection when unhidden)
    sc_main = bpy.context.scene
    sc_main.name = "01_PCG_Flower"
    setup_studio(sc_main, world, sun_key_d, sun_fill_d, (2.6, -4.0, 2.25), (0.0, 0.0, 0.98), "Flower")

    col_prefabs = bpy.data.collections.new("Flower_Prefabs")
    col_main = bpy.data.collections.new("PCG_Flower")
    sc_main.collection.children.link(col_prefabs)
    sc_main.collection.children.link(col_main)

    def add_prefab(name, mesh, loc):
        ob = bpy.data.objects.new(name, mesh)
        ob.location = loc
        ob.hide_viewport = True
        ob.hide_render = True
        col_prefabs.objects.link(ob)
        return ob

    ob_leaf_p = add_prefab("Prefab_Leaf", me_leaf, (-2.2, 0.0, 0.5))
    ob_petal_p = add_prefab("Prefab_Petal", me_petal, (-2.2, 0.8, 0.5))
    ob_stamen_p = add_prefab("Prefab_Stamen", me_stamen, (-2.2, 1.5, 0.5))

    def spawn_flower_assembly(name, col, loc, stem_splines, leaf_splines, petal_splines, segments=8):
        ob_sc = make_curves_object(f"{name}_Stem_Curves", stem_splines, col, add_angularity=True)
        ob_lc = make_curves_object(f"{name}_Leaf_Curves", leaf_splines, col, add_angularity=False)
        ob_pc = make_curves_object(f"{name}_Petal_Curves", petal_splines, col, add_angularity=False)
        for c_ob in (ob_sc, ob_lc, ob_pc):
            c_ob.location = loc
            c_ob.hide_render = True  # Keep visible in viewport for direct editing, hide driver curves in render!

        host = bpy.data.objects.new(name, bpy.data.meshes.new(f"{name}_Host"))
        host.location = loc
        col.objects.link(host)
        mod = host.modifiers.new("PCG_Flower", "NODES")
        mod.node_group = ng_flower
        set_mod_input(host, mod, "Stem Curves", ob_sc)
        set_mod_input(host, mod, "Leaf Curves", ob_lc)
        set_mod_input(host, mod, "Petal Curves", ob_pc)
        set_mod_input(host, mod, "Leaf Prefab", ob_leaf_p)
        set_mod_input(host, mod, "Petal Prefab", ob_petal_p)
        set_mod_input(host, mod, "Stamen Prefab", ob_stamen_p)
        set_mod_input(host, mod, "Stem Material", mat_stem)
        set_mod_input(host, mod, "Segments", segments)
        return host

    # Canonical Rose Stem (1:1 handle radius: 0.030m base -> 0.015m top)
    rose_stem = [
        {"co": (0.00, 0.00, 0.00), "r_handle": 0.030, "ang": 0.15},
        {"co": (0.04, -0.02, 0.42), "r_handle": 0.026, "ang": 0.20},
        {"co": (0.09, -0.03, 0.88), "r_handle": 0.022, "ang": 0.25},
        {"co": (0.04, -0.01, 1.32), "r_handle": 0.018, "ang": 0.20},
        {"co": (-0.01, 0.01, 1.66), "r_handle": 0.015, "ang": 0.15},
    ]
    rose_leaves, rose_petals = build_flower_curves_rose(rose_stem)
    ob_main = spawn_flower_assembly("PCG_Flower", col_main, (0.0, 0.0, 0.0), [rose_stem], rose_leaves, rose_petals, segments=8)

    # 4. Scene 2: `02_Variants` (Pure Curve-Driven Variations — Same Prefabs & 1-Param Modifier!)
    sc_var = bpy.data.scenes.new("02_Variants")
    setup_studio(sc_var, world, sun_key_d, sun_fill_d, (0.0, -9.0, 2.55), (0.0, 0.0, 0.95), "Variants")
    col_var = bpy.data.collections.new("PCG_Flower_Variants")
    sc_var.collection.children.link(col_var)
    sc_var.collection.children.link(col_prefabs)
    bpy.context.window.scene = sc_var

    # Variant 1: Canonical Rose
    spawn_flower_assembly("Flower_01_Rose", col_var, (-1.9, 0.0, 0.0), [rose_stem], rose_leaves, rose_petals, segments=8)

    # Variant 2: Open Sweeping Bloom (wide 10-petal bloom on tall curving stem)
    open_stem = [
        {"co": (0.00, 0.00, 0.00), "r_handle": 0.025, "ang": 0.12},
        {"co": (-0.08, 0.02, 0.55), "r_handle": 0.021, "ang": 0.18},
        {"co": (-0.04, -0.03, 1.15), "r_handle": 0.017, "ang": 0.20},
        {"co": (0.06, -0.02, 1.62), "r_handle": 0.014, "ang": 0.12},
    ]
    open_leaves, open_petals = build_flower_curves_open(open_stem)
    spawn_flower_assembly("Flower_02_OpenBloom", col_var, (0.0, 0.0, 0.0), [open_stem], open_leaves, open_petals, segments=8)

    # Variant 3: Multi-Stem Bouquet (3 stems in ONE Stem Curves object -> Stamen auto-placed at all 3 tips!)
    ms_stems = [
        [
            {"co": (0.00, 0.00, 0.00), "r_handle": 0.026, "ang": 0.15},
            {"co": (-0.04, 0.00, 0.60), "r_handle": 0.021, "ang": 0.20},
            {"co": (-0.08, -0.02, 1.38), "r_handle": 0.015, "ang": 0.15},
        ],
        [
            {"co": (0.02, 0.02, 0.00), "r_handle": 0.024, "ang": 0.15},
            {"co": (0.18, 0.06, 0.52), "r_handle": 0.019, "ang": 0.22},
            {"co": (0.36, 0.08, 1.04), "r_handle": 0.014, "ang": 0.15},
        ],
        [
            {"co": (-0.02, -0.02, 0.00), "r_handle": 0.022, "ang": 0.15},
            {"co": (-0.20, -0.08, 0.45), "r_handle": 0.018, "ang": 0.22},
            {"co": (-0.38, -0.10, 0.92), "r_handle": 0.013, "ang": 0.15},
        ],
    ]
    ms_leaves, ms_petals = [], []
    for idx_s, sp in enumerate(ms_stems):
        ls, ps = build_flower_curves_rose(sp) if idx_s == 0 else build_flower_curves_open(sp)
        ms_leaves.extend(ls[:4] if idx_s > 0 else ls)
        ms_petals.extend(ps)
    spawn_flower_assembly("Flower_03_MultiStem", col_var, (1.85, 0.0, 0.0), ms_stems, ms_leaves, ms_petals, segments=8)

    # 5. Cleanup & Purge orphan datablocks / empty append library stubs
    bpy.context.window.scene = sc_main
    bpy.ops.object.make_local(type="ALL")
    for _ in range(5):
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)

    # 6. Audit before saving
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob_main.evaluated_get(dg)
    me = ev.to_mesh()
    print(f"PCG_Flower evaluated: verts={len(me.vertices)}, faces={len(me.polygons)}, mats={[m.name if m else None for m in me.materials]}")
    assert len(me.vertices) > 500
    ev.to_mesh_clear()

    g_trees = [g for g in bpy.data.node_groups if g.bl_idname == "GeometryNodeTree"]
    total_frames = sum(sum(1 for n in g.nodes if n.bl_idname == "NodeFrame") for g in g_trees)
    total_invalid = sum(sum(1 for l in g.links if not l.is_valid) for g in g_trees)
    max_nodes = max(len(g.nodes) for g in g_trees)
    unpacked_imgs = [i.name for i in bpy.data.images if i.filepath and not i.packed_file]
    exposed_params = [
        item.name for item in ng_flower.interface.items_tree
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name != "Geometry"
    ]
    print("Exposed inputs:", exposed_params)
    print(f"AUDIT: geo_ngs={len(g_trees)}, max_nodes={max_nodes}, frames={total_frames}, invalid_links={total_invalid}, libs={len(bpy.data.libraries)}, images={len(bpy.data.images)}, unpacked_imgs={unpacked_imgs}")
    for g in sorted(g_trees, key=lambda x: x.name):
        print(f"  NG: {g.name:28s} | nodes={len(g.nodes):2d} | frames={sum(1 for n in g.nodes if n.bl_idname=='NodeFrame')}")

    assert total_frames == 0
    assert total_invalid == 0
    assert len(bpy.data.libraries) == 0
    assert len(unpacked_imgs) == 0

    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("SAVED:", OUT_BLEND)


if __name__ == "__main__":
    main()
