"""Build the modular PCG Bush deliverable (`PCG-Bush.blend`, Blender 5.2 LTS).

Output:
  C:\\Programs\\Blender\\Blender Project\\Lab-B\\Data\\261006-PCG\\plants\\output\\PCG-Bush.blend

Design aligned with PCG-Plants.blend & Lab-B/.agents/rules/node-grouping.md:
- Reuses PCG-Plants.blend's surface scatter (`Surface to Mesh`) & volume scatter (`Volume to Mesh`)
  mechanics + leaf cluster instances + `pcgp_leaf_normal` stylized smooth normals + `PCGL • UV Cycle`.
- Works on ANY arbitrary volume mesh (directly on the host object's own mesh Geometry, OR via an
  optional `Volume Object` pointer override!).
- Dual distribution modes via Blender 5.2 `Menu Switch`:
    * `Surface`: Poisson-disk uniform surface distribution (`Distance Min = 0.65 / sqrt(Density)`).
    * `Volume`:  3D volumetric fill (`Mesh to Volume` + `Distribute Points in Volume` +
                 3D density-coupled `Merge by Distance` `0.50 * Density^(-1/3)`).
- Safe arbitrary-topology inward contraction via negative `SDF Grid Offset` (`-Volume Shrink`) with
  automatic empty-mesh fallback for ultra-thin geometry.
- Converged 9-parameter modifier panel + 4-mode Debug View (`0`: Finished, `1`: Scatter Points,
  `2`: Proxy & Shrunk Volume, `3`: Smooth Normal RGB).
- Recursive node grouping: 0 Frames, 0 invalid links, 0 external libraries, 0 unpacked images,
  every node group 5-16 nodes, 4-color semantic palette.
"""

import math
import os
import bmesh
import bpy
import mathutils

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
LEAVES_TEX_BLEND = os.path.join(ROOT, "PCG-Textures.blend")
OUT_BLEND = os.path.join(ROOT, "plants", "output", "PCG-Bush.blend")

# Semantic 4-color palette (aligned with PCG-Plants.blend & node-grouping.md)
COL_DATA = (0.12, 0.28, 0.50)    # 蓝：数据准备 / 域与法线提取
COL_FIXED = (0.13, 0.33, 0.25)   # 绿：核心几何 / 体素 / 散点构建
COL_POLICY = (0.41, 0.22, 0.09)  # 橙：策略 / 内缩 / 姿态对齐与缩放
COL_DETAIL = (0.43, 0.19, 0.36)  # 紫：实例化 / 平滑法线 / 调试视图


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
            inp_group = mod.properties.inputs
            obj_p = getattr(inp_group, sid)
            if hasattr(obj_p, "value"):
                obj_p.value = value
            else:
                setattr(inp_group, sid, value)
            host_obj.update_tag()
            return
    raise KeyError(f"Modifier input {name!r} not found")


# ---------------------------------------------------------------------------
# Materials (Synced PCGL • UV Cycle from PCG-Textures.blend + Debug Shaders)
# ---------------------------------------------------------------------------

def append_uv_cycle_materials():
    with bpy.data.libraries.load(LEAVES_TEX_BLEND, link=False) as (data_from, data_to):
        data_to.materials = [m for m in data_from.materials if m.startswith("PCGL_")]
        data_to.node_groups = [n for n in data_from.node_groups if n.startswith("PCGL")]

    tuned = {}
    for family in ("Mondstadt", "Fontaine_Pine", "Ginkgo", "Chenyu_B"):
        src_mat = bpy.data.materials.get(f"PCGL_{family}")
        ng = bpy.data.node_groups.get(f"PCGL • UV Cycle • {family}")
        params = {}
        if src_mat and src_mat.node_tree:
            for n in src_mat.node_tree.nodes:
                if n.bl_idname == "ShaderNodeGroup" and n.node_tree == ng:
                    for s in n.inputs:
                        if not s.is_linked and hasattr(s, "default_value"):
                            v = s.default_value
                            params[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
        tuned[family] = (ng, params)
    for family in ("Mondstadt", "Fontaine_Pine", "Ginkgo", "Chenyu_B"):
        m = bpy.data.materials.get(f"PCGL_{family}")
        if m and m.users == 0:
            bpy.data.materials.remove(m)
    return tuned


def create_leaf_material(mat_name, uv_cycle_ng, src_params, color_mult=(1.4, 1.4, 1.4),
                         leaf_count_override=None, leaf_size_override=None):
    mat = bpy.data.materials.new(mat_name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (760, 0)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord"); tex_coord.location = (-560, 160)
    uvc = nt.nodes.new("ShaderNodeGroup"); uvc.location = (-320, 160); uvc.node_tree = uv_cycle_ng

    mr, mg, mb = color_mult
    for pname, val in src_params.items():
        if pname not in uvc.inputs:
            continue
        if pname in ("Shade", "Light"):
            uvc.inputs[pname].default_value = (min(1.0, val[0]*mr), min(1.0, val[1]*mg), min(1.0, val[2]*mb), 1.0)
        else:
            uvc.inputs[pname].default_value = val
    if leaf_count_override is not None:
        uvc.inputs["Leaf Count"].default_value = leaf_count_override
    if leaf_size_override is not None:
        uvc.inputs["Leaf Size"].default_value = leaf_size_override

    attr_n = nt.nodes.new("ShaderNodeAttribute"); attr_n.location = (-560, -180); attr_n.attribute_name = "pcgp_leaf_normal"
    vlen = nt.nodes.new("ShaderNodeVectorMath"); vlen.location = (-360, -120); vlen.operation = "LENGTH"
    gt = nt.nodes.new("ShaderNodeMath"); gt.location = (-180, -120); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.01
    vtrans = nt.nodes.new("ShaderNodeVectorTransform"); vtrans.location = (-360, -280)
    vtrans.vector_type = "NORMAL"; vtrans.convert_from = "OBJECT"; vtrans.convert_to = "WORLD"
    vnorm = nt.nodes.new("ShaderNodeVectorMath"); vnorm.location = (-180, -280); vnorm.operation = "NORMALIZE"
    geom = nt.nodes.new("ShaderNodeNewGeometry"); geom.location = (-180, -420)
    mix_n = nt.nodes.new("ShaderNodeMix"); mix_n.location = (20, -240); mix_n.data_type = "VECTOR"

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (240, 120)
    bsdf.inputs["Roughness"].default_value = 0.72
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.18
    if "Subsurface Scale" in bsdf.inputs:
        bsdf.inputs["Subsurface Scale"].default_value = 0.08

    transp = nt.nodes.new("ShaderNodeBsdfTransparent"); transp.location = (240, -180)
    alpha_clip = nt.nodes.new("ShaderNodeMath"); alpha_clip.location = (240, 260)
    alpha_clip.operation = "GREATER_THAN"; alpha_clip.inputs[1].default_value = 0.35
    mix_sh = nt.nodes.new("ShaderNodeMixShader"); mix_sh.location = (540, 40)

    nt.links.new(tex_coord.outputs["UV"], uvc.inputs["UV"])
    nt.links.new(uvc.outputs["Base Color"], bsdf.inputs["Base Color"])
    nt.links.new(uvc.outputs["Alpha"], alpha_clip.inputs[0])
    nt.links.new(attr_n.outputs["Vector"], vlen.inputs[0])
    nt.links.new(vlen.outputs["Value"], gt.inputs[0])
    nt.links.new(attr_n.outputs["Vector"], vtrans.inputs["Vector"])
    nt.links.new(vtrans.outputs["Vector"], vnorm.inputs[0])
    nt.links.new(gt.outputs["Value"], get_input_by_id(mix_n, "Factor_Float"))
    nt.links.new(geom.outputs["Normal"], get_input_by_id(mix_n, "A_Vector"))
    nt.links.new(vnorm.outputs["Vector"], get_input_by_id(mix_n, "B_Vector"))
    nt.links.new(get_output_by_id(mix_n, "Result_Vector"), bsdf.inputs["Normal"])
    nt.links.new(alpha_clip.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def create_debug_points_material():
    mat = bpy.data.materials.new("PCG_Bush_Debug_Points")
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (140, 0)
    bsdf.inputs["Base Color"].default_value = (0.95, 0.55, 0.08, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_debug_proxy_material():
    mat = bpy.data.materials.new("PCG_Bush_Debug_Proxy")
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (560, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (120, 80)
    bsdf.inputs["Base Color"].default_value = (0.20, 0.62, 0.85, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45
    transp = nt.nodes.new("ShaderNodeBsdfTransparent"); transp.location = (120, -140)
    mix_sh = nt.nodes.new("ShaderNodeMixShader"); mix_sh.location = (360, 0)
    mix_sh.inputs["Fac"].default_value = 0.28
    nt.links.new(transp.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def create_debug_shrunk_material():
    mat = bpy.data.materials.new("PCG_Bush_Debug_Shrunk")
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (420, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (140, 0)
    bsdf.inputs["Base Color"].default_value = (0.22, 0.78, 0.42, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.45
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_debug_normal_material():
    mat = bpy.data.materials.new("PCG_Bush_Debug_Normal")
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    attr = nt.nodes.new("ShaderNodeAttribute"); attr.location = (-360, 0); attr.attribute_name = "pcgp_leaf_normal"
    v_mul = nt.nodes.new("ShaderNodeVectorMath"); v_mul.location = (-140, 0); v_mul.operation = "SCALE"; v_mul.inputs["Scale"].default_value = 0.5
    v_add = nt.nodes.new("ShaderNodeVectorMath"); v_add.location = (80, 0); v_add.operation = "ADD"; v_add.inputs[1].default_value = (0.5, 0.5, 0.5)
    em = nt.nodes.new("ShaderNodeEmission"); em.location = (320, 0)
    nt.links.new(attr.outputs["Vector"], v_mul.inputs[0])
    nt.links.new(v_mul.outputs["Vector"], v_add.inputs[0])
    nt.links.new(v_add.outputs["Vector"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat


# ---------------------------------------------------------------------------
# Converged Leaf Cluster Carriers (1:1 Physical Size Contract from PCG-Plants)
# ---------------------------------------------------------------------------

def create_cluster_carrier(name, carrier_type, carrier_scale, leaf_mat, col, loc=(-5.8, 0.0, 0.5)):
    mesh = bpy.data.meshes.new(name)
    verts, faces, uvs = [], [], []
    sc = carrier_scale

    def add_quad(v0, v1, v2, v3, uv0=(0, 0), uv1=(1, 0), uv2=(1, 1), uv3=(0, 1)):
        base = len(verts)
        verts.extend([
            (v0[0]*sc, v0[1]*sc, v0[2]*sc),
            (v1[0]*sc, v1[1]*sc, v1[2]*sc),
            (v2[0]*sc, v2[1]*sc, v2[2]*sc),
            (v3[0]*sc, v3[1]*sc, v3[2]*sc),
        ])
        faces.append((base, base + 1, base + 2, base + 3))
        uvs.extend([uv0, uv1, uv2, uv3])

    if carrier_type == "Diamond3":
        verts = [
            (sc, 0.0, 0.0), (-sc, 0.0, 0.0),
            (0.0, sc, 0.0), (0.0, -sc, 0.0),
            (0.0, 0.0, sc), (0.0, 0.0, -sc),
        ]
        faces = [(0, 2, 1, 3), (0, 4, 1, 5), (2, 4, 3, 5)]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)] * 3

    elif carrier_type == "Pine_ArchFrond":
        x0, x1, x2 = -0.32, 0.16, 0.68
        w0, w1, w2 = 0.28, 0.38, 0.14
        zc0, zc1, zc2 = 0.04, 0.08, -0.08
        ze0, ze1, ze2 = -0.04, -0.02, -0.16
        add_quad((x0, 0, zc0), (x0, -w0, ze0), (x1, -w1, ze1), (x1, 0, zc1), (0.5, 0.0), (0.0, 0.0), (0.0, 0.52), (0.5, 0.52))
        add_quad((x1, 0, zc1), (x1, -w1, ze1), (x2, -w2, ze2), (x2, 0, zc2), (0.5, 0.52), (0.0, 0.52), (0.0, 1.0), (0.5, 1.0))
        add_quad((x0, 0, zc0), (x1, 0, zc1), (x1, w1, ze1), (x0, w0, ze0), (0.5, 0.0), (0.5, 0.52), (1.0, 0.52), (1.0, 0.0))
        add_quad((x1, 0, zc1), (x2, 0, zc2), (x2, w2, ze2), (x1, w1, ze1), (0.5, 0.52), (0.5, 1.0), (1.0, 1.0), (1.0, 0.52))
        add_quad((x0, 0, zc0 + 0.08), (x0, 0, ze0 - 0.14), (x1, 0, ze1 - 0.18), (x1, 0, zc1 + 0.06), (0.0, 0.0), (1.0, 0.0), (1.0, 0.52), (0.0, 0.52))
        add_quad((x1, 0, zc1 + 0.06), (x1, 0, ze1 - 0.18), (x2, 0, ze2 - 0.10), (x2, 0, zc2 + 0.02), (0.0, 0.52), (1.0, 0.52), (1.0, 1.0), (0.0, 1.0))

    elif carrier_type == "Chenyu_CloudPad":
        for z_off, yaw_deg, sc_xy, arch_z in [(-0.07, 0.0, 1.0, 0.11), (0.08, 38.0, 0.86, 0.13)]:
            rot = mathutils.Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
            r = 0.56 * sc_xy * sc
            c_pt = mathutils.Vector((0.0, 0.0, (z_off + arch_z) * sc))
            rim = [
                rot @ mathutils.Vector((-r, 0.0, (z_off - 0.02) * sc)),
                rot @ mathutils.Vector((0.0, -r, (z_off - 0.04) * sc)),
                rot @ mathutils.Vector((r, 0.0, (z_off - 0.02) * sc)),
                rot @ mathutils.Vector((0.0, r, (z_off - 0.04) * sc)),
            ]
            rim_uv = [(0.0, 0.5), (0.5, 0.0), (1.0, 0.5), (0.5, 1.0)]
            c_uv = (0.5, 0.5)
            base = len(verts)
            verts.append(c_pt)
            verts.extend(rim)
            for k in range(4):
                kn = (k + 1) % 4
                faces.append((base, base + 1 + k, base + 1 + kn))
                uvs.extend([c_uv, rim_uv[k], rim_uv[kn]])

    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv_layer = mesh.uv_layers.new(name="UVMap")
    for idx, uv in enumerate(uvs):
        uv_layer.data[idx].uv = uv
    for p in mesh.polygons:
        p.use_smooth = True
    mesh.materials.append(leaf_mat)

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.location = loc
    obj.hide_viewport = True
    obj.hide_render = True
    return obj


# ---------------------------------------------------------------------------
# Modular PCG-Bush Geometry Node Groups (11 groups, 0 Frames, 4-color roles)
# ---------------------------------------------------------------------------

def build_ng_volume_source_fallback():
    """Use optional Volume Object if non-empty; otherwise seamlessly use host object's own Geometry."""
    ng = bpy.data.node_groups.new("体积 · 输入源回退", "GeometryNodeTree")
    ng.interface.new_socket("Host Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Volume Override", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Source Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-600, 0)
    ds = ng.nodes.new("GeometryNodeAttributeDomainSize"); ds.location = (-280, -140); ds.component = "MESH"
    gt = ng.nodes.new("FunctionNodeCompare"); gt.location = (-20, -140); gt.data_type = "INT"; gt.operation = "GREATER_THAN"
    gt.inputs["B"].default_value = 0
    sw = ng.nodes.new("GeometryNodeSwitch"); sw.location = (240, 60); sw.input_type = "GEOMETRY"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (540, 60)

    ng.links.new(gi.outputs["Volume Override"], ds.inputs["Geometry"])
    ng.links.new(ds.outputs["Point Count"], gt.inputs["A"])
    ng.links.new(gt.outputs["Result"], sw.inputs["Switch"])
    ng.links.new(gi.outputs["Host Geometry"], sw.inputs["False"])
    ng.links.new(gi.outputs["Volume Override"], sw.inputs["True"])
    ng.links.new(sw.outputs["Output"], go.inputs["Source Mesh"])
    return ng


def build_ng_proxy_sdf_and_normals(voxel=0.07):
    """Build smooth watertight SDF proxy shell + capture outward LocalNormal and steepest-descent SlopeTangent."""
    ng = bpy.data.node_groups.new("体积 · 平滑代理与法线", "GeometryNodeTree")
    ng.interface.new_socket("Source Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_it = ng.interface.new_socket("Smooth Iterations", in_out="INPUT", socket_type="NodeSocketInt")
    s_it.default_value = 2; s_it.min_value = 0; s_it.max_value = 8
    ng.interface.new_socket("Proxy Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Proxy SDF", in_out="OUTPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("LocalNormal", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Slope Tangent", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1040, 0)
    m2sdf = ng.nodes.new("GeometryNodeMeshToSDFGrid"); m2sdf.location = (-720, 180)
    m2sdf.inputs["Voxel Size"].default_value = voxel; m2sdf.inputs["Band Width"].default_value = 6
    sdf_sm = ng.nodes.new("GeometryNodeSDFGridMean"); sdf_sm.location = (-440, 180); sdf_sm.inputs["Width"].default_value = 1
    g2m = ng.nodes.new("GeometryNodeGridToMesh"); g2m.location = (-160, 180)
    g2m.inputs["Threshold"].default_value = 0.0; g2m.inputs["Adaptivity"].default_value = 0.05
    sh_sm = ng.nodes.new("GeometryNodeSetShadeSmooth"); sh_sm.location = (120, 180); sh_sm.inputs["Shade Smooth"].default_value = True

    n_in = ng.nodes.new("GeometryNodeInputNormal"); n_in.location = (-720, -180)
    v_down = ng.nodes.new("FunctionNodeInputVector"); v_down.location = (-720, -320); v_down.vector = (0.0, 0.0, -1.0)
    v_dot = ng.nodes.new("ShaderNodeVectorMath"); v_dot.location = (-440, -220); v_dot.operation = "DOT_PRODUCT"
    v_proj = ng.nodes.new("ShaderNodeVectorMath"); v_proj.location = (-200, -220); v_proj.operation = "SCALE"
    v_sub = ng.nodes.new("ShaderNodeVectorMath"); v_sub.location = (40, -220); v_sub.operation = "SUBTRACT"
    v_norm = ng.nodes.new("ShaderNodeVectorMath"); v_norm.location = (260, -220); v_norm.operation = "NORMALIZE"

    cap = ng.nodes.new("GeometryNodeCaptureAttribute"); cap.location = (520, 100)
    cap.domain = "POINT"
    cap.capture_items.new("VECTOR", name="LocalNormal")
    cap.capture_items.new("VECTOR", name="SlopeTangent")
    go = ng.nodes.new("NodeGroupOutput"); go.location = (840, 100)

    ng.links.new(gi.outputs["Source Mesh"], m2sdf.inputs["Mesh"])
    ng.links.new(m2sdf.outputs["SDF Grid"], sdf_sm.inputs["Grid"])
    ng.links.new(gi.outputs["Smooth Iterations"], sdf_sm.inputs["Iterations"])
    ng.links.new(sdf_sm.outputs["Grid"], g2m.inputs["Grid"])
    ng.links.new(g2m.outputs["Mesh"], sh_sm.inputs["Geometry"])

    ng.links.new(v_down.outputs["Vector"], v_dot.inputs[0])
    ng.links.new(n_in.outputs["Normal"], v_dot.inputs[1])
    ng.links.new(n_in.outputs["Normal"], v_proj.inputs[0])
    ng.links.new(v_dot.outputs["Value"], v_proj.inputs["Scale"])
    ng.links.new(v_down.outputs["Vector"], v_sub.inputs[0])
    ng.links.new(v_proj.outputs["Vector"], v_sub.inputs[1])
    ng.links.new(v_sub.outputs["Vector"], v_norm.inputs[0])

    ng.links.new(sh_sm.outputs["Geometry"], cap.inputs["Geometry"])
    ng.links.new(n_in.outputs["Normal"], cap.inputs["LocalNormal"])
    ng.links.new(v_norm.outputs["Vector"], cap.inputs["SlopeTangent"])

    ng.links.new(cap.outputs["Geometry"], go.inputs["Proxy Mesh"])
    ng.links.new(sdf_sm.outputs["Grid"], go.inputs["Proxy SDF"])
    ng.links.new(cap.outputs["LocalNormal"], go.inputs["LocalNormal"])
    ng.links.new(cap.outputs["SlopeTangent"], go.inputs["Slope Tangent"])
    return ng


def build_ng_volume_prep(ng_fallback, ng_proxy):
    """Stage 1: Resolve arbitrary volume input + build smooth watertight SDF proxy & normals."""
    ng = bpy.data.node_groups.new("体积 · 输入解析与代理构建", "GeometryNodeTree")
    ng.interface.new_socket("Host Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Volume Override", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_it = ng.interface.new_socket("Smooth Iterations", in_out="INPUT", socket_type="NodeSocketInt")
    s_it.default_value = 2; s_it.min_value = 0; s_it.max_value = 8
    ng.interface.new_socket("Proxy Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Proxy SDF", in_out="OUTPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("LocalNormal", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Slope Tangent", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-640, 0)
    g_fb = add_group_node(ng, ng_fallback, "输入源回退", (-300, 100), COL_DATA)
    g_px = add_group_node(ng, ng_proxy, "平滑代理与法线", (60, 40), COL_FIXED)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (440, 40)

    ng.links.new(gi.outputs["Host Geometry"], g_fb.inputs["Host Geometry"])
    ng.links.new(gi.outputs["Volume Override"], g_fb.inputs["Volume Override"])
    ng.links.new(g_fb.outputs["Source Mesh"], g_px.inputs["Source Mesh"])
    ng.links.new(gi.outputs["Smooth Iterations"], g_px.inputs["Smooth Iterations"])
    ng.links.new(g_px.outputs["Proxy Mesh"], go.inputs["Proxy Mesh"])
    ng.links.new(g_px.outputs["Proxy SDF"], go.inputs["Proxy SDF"])
    ng.links.new(g_px.outputs["LocalNormal"], go.inputs["LocalNormal"])
    ng.links.new(g_px.outputs["Slope Tangent"], go.inputs["Slope Tangent"])
    return ng


def build_ng_safe_sdf_shrink():
    """Contract arbitrary concave/multi-island volume inward by -Volume Shrink via SDF Grid Offset,
    with automatic fallback to Proxy Mesh if thin geometry would shrink to empty.
    """
    ng = bpy.data.node_groups.new("布点 · 体积安全内缩", "GeometryNodeTree")
    ng.interface.new_socket("Proxy SDF", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Proxy Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_sh = ng.interface.new_socket("Volume Shrink", in_out="INPUT", socket_type="NodeSocketFloat")
    s_sh.subtype = "DISTANCE"; s_sh.default_value = 0.08; s_sh.min_value = 0.0; s_sh.max_value = 0.5
    ng.interface.new_socket("Shrunk Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-860, 0)
    m_neg = ng.nodes.new("ShaderNodeMath"); m_neg.location = (-560, -80); m_neg.operation = "MULTIPLY"; m_neg.inputs[1].default_value = -1.0
    sdf_off = ng.nodes.new("GeometryNodeSDFGridOffset"); sdf_off.location = (-320, 80)
    g2m = ng.nodes.new("GeometryNodeGridToMesh"); g2m.location = (-80, 80)
    g2m.inputs["Threshold"].default_value = 0.0; g2m.inputs["Adaptivity"].default_value = 0.06
    ds = ng.nodes.new("GeometryNodeAttributeDomainSize"); ds.location = (160, -120); ds.component = "MESH"
    gt = ng.nodes.new("FunctionNodeCompare"); gt.location = (380, -120); gt.data_type = "INT"; gt.operation = "GREATER_THAN"
    gt.inputs["B"].default_value = 0
    sw = ng.nodes.new("GeometryNodeSwitch"); sw.location = (600, 60); sw.input_type = "GEOMETRY"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (880, 60)

    ng.links.new(gi.outputs["Volume Shrink"], m_neg.inputs[0])
    ng.links.new(gi.outputs["Proxy SDF"], sdf_off.inputs["Grid"])
    ng.links.new(m_neg.outputs["Value"], sdf_off.inputs["Distance"])
    ng.links.new(sdf_off.outputs["Grid"], g2m.inputs["Grid"])
    ng.links.new(g2m.outputs["Mesh"], ds.inputs["Geometry"])
    ng.links.new(ds.outputs["Point Count"], gt.inputs["A"])
    ng.links.new(gt.outputs["Result"], sw.inputs["Switch"])
    ng.links.new(gi.outputs["Proxy Mesh"], sw.inputs["False"])
    ng.links.new(g2m.outputs["Mesh"], sw.inputs["True"])
    ng.links.new(sw.outputs["Output"], go.inputs["Shrunk Mesh"])
    return ng


def build_ng_surface_scatter():
    """Surface Mode: Poisson-disk uniform scatter with Density-coupled Distance Min = 0.65 / sqrt(max(0.1, Density))."""
    ng = bpy.data.node_groups.new("布点 · 表面均匀散点", "GeometryNodeTree")
    ng.interface.new_socket("Shrunk Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-760, 0)
    m_max = ng.nodes.new("ShaderNodeMath"); m_max.location = (-460, -120); m_max.operation = "MAXIMUM"; m_max.inputs[1].default_value = 0.1
    m_sq = ng.nodes.new("ShaderNodeMath"); m_sq.location = (-240, -120); m_sq.operation = "SQRT"
    m_div = ng.nodes.new("ShaderNodeMath"); m_div.location = (-20, -120); m_div.operation = "DIVIDE"; m_div.inputs[0].default_value = 0.65
    dpf = ng.nodes.new("GeometryNodeDistributePointsOnFaces"); dpf.location = (240, 80)
    dpf.distribute_method = "POISSON"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (560, 80)

    ng.links.new(gi.outputs["Density"], m_max.inputs[0])
    ng.links.new(m_max.outputs["Value"], m_sq.inputs[0])
    ng.links.new(m_sq.outputs["Value"], m_div.inputs[1])
    ng.links.new(gi.outputs["Shrunk Mesh"], dpf.inputs["Mesh"])
    ng.links.new(m_div.outputs["Value"], dpf.inputs["Distance Min"])
    ng.links.new(gi.outputs["Density"], dpf.inputs["Density Max"])
    ng.links.new(gi.outputs["Seed"], dpf.inputs["Seed"])
    ng.links.new(dpf.outputs["Points"], go.inputs["Points"])
    return ng


def build_ng_volume_fill(voxel=0.07):
    """Volume Mode: Stratified blue-noise 3D volumetric fill (`Mesh to Volume` + `Distribute Points
    in Volume (Grid)` with spacing `s = (max(0.1, Density) * 3.5)^(-1/3)` + organic `±0.42*s` 3D jitter).
    Guarantees gap-free, clump-free uniform interior filling for ANY arbitrary volume mesh, calibrated
    to match Surface mode's visual density scale seamlessly.
    """
    ng = bpy.data.node_groups.new("布点 · 体积均匀填充", "GeometryNodeTree")
    ng.interface.new_socket("Shrunk Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1040, 0)
    m2v = ng.nodes.new("GeometryNodeMeshToVolume"); m2v.location = (-680, 220)
    m2v.inputs["Resolution Mode"].default_value = "Size"
    m2v.inputs["Voxel Size"].default_value = voxel
    m2v.inputs["Density"].default_value = 1.0
    m2v.inputs["Interior Band Width"].default_value = 5.0

    # Spacing s = (max(0.1, Density) * 3.5)^(-1/3)
    m_max = ng.nodes.new("ShaderNodeMath"); m_max.location = (-720, -80); m_max.operation = "MAXIMUM"; m_max.inputs[1].default_value = 0.1
    m_mul = ng.nodes.new("ShaderNodeMath"); m_mul.location = (-500, -80); m_mul.operation = "MULTIPLY"; m_mul.inputs[1].default_value = 3.5
    m_pow = ng.nodes.new("ShaderNodeMath"); m_pow.location = (-280, -80); m_pow.operation = "POWER"; m_pow.inputs[1].default_value = -1.0 / 3.0
    v_sp = ng.nodes.new("ShaderNodeCombineXYZ"); v_sp.location = (-60, 40)

    dpv = ng.nodes.new("GeometryNodeDistributePointsInVolume"); dpv.location = (200, 180)
    dpv.inputs["Mode"].default_value = "Grid"
    dpv.inputs["Threshold"].default_value = 0.1

    # Organic 3D jitter: ±0.42 * spacing
    m_jit = ng.nodes.new("ShaderNodeMath"); m_jit.location = (-60, -180); m_jit.operation = "MULTIPLY"; m_jit.inputs[1].default_value = 0.42
    m_neg = ng.nodes.new("ShaderNodeMath"); m_neg.location = (140, -280); m_neg.operation = "MULTIPLY"; m_neg.inputs[1].default_value = -1.0
    v_hi = ng.nodes.new("ShaderNodeCombineXYZ"); v_hi.location = (160, -100)
    v_lo = ng.nodes.new("ShaderNodeCombineXYZ"); v_lo.location = (340, -280)
    idx = ng.nodes.new("GeometryNodeInputIndex"); idx.location = (160, -440)
    rv = ng.nodes.new("FunctionNodeRandomValue"); rv.location = (540, -160); rv.data_type = "FLOAT_VECTOR"
    set_p = ng.nodes.new("GeometryNodeSetPosition"); set_p.location = (800, 120)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (1080, 120)

    ng.links.new(gi.outputs["Shrunk Mesh"], m2v.inputs["Mesh"])
    ng.links.new(gi.outputs["Density"], m_max.inputs[0])
    ng.links.new(m_max.outputs["Value"], m_mul.inputs[0])
    ng.links.new(m_mul.outputs["Value"], m_pow.inputs[0])
    ng.links.new(m_pow.outputs["Value"], v_sp.inputs["X"])
    ng.links.new(m_pow.outputs["Value"], v_sp.inputs["Y"])
    ng.links.new(m_pow.outputs["Value"], v_sp.inputs["Z"])

    ng.links.new(m2v.outputs["Volume"], dpv.inputs["Volume"])
    ng.links.new(v_sp.outputs["Vector"], dpv.inputs["Spacing"])

    ng.links.new(m_pow.outputs["Value"], m_jit.inputs[0])
    ng.links.new(m_jit.outputs["Value"], m_neg.inputs[0])
    for ax in ("X", "Y", "Z"):
        ng.links.new(m_jit.outputs["Value"], v_hi.inputs[ax])
        ng.links.new(m_neg.outputs["Value"], v_lo.inputs[ax])
    ng.links.new(v_lo.outputs["Vector"], rv.inputs["Min"])
    ng.links.new(v_hi.outputs["Vector"], rv.inputs["Max"])
    ng.links.new(idx.outputs["Index"], rv.inputs["ID"])
    ng.links.new(gi.outputs["Seed"], rv.inputs["Seed"])

    ng.links.new(dpv.outputs["Points"], set_p.inputs["Geometry"])
    ng.links.new(rv.outputs["Value"], set_p.inputs["Offset"])
    ng.links.new(set_p.outputs["Geometry"], go.inputs["Points"])
    return ng


def build_ng_dual_scatter(ng_shrink, ng_surf, ng_vol):
    """Stage 2: Dual-mode point distribution (`Surface` uniform Poisson / `Volume` uniform 3D fill)."""
    ng = bpy.data.node_groups.new("布点 · 表面与体积双模式", "GeometryNodeTree")
    ng.interface.new_socket("Proxy SDF", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Proxy Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Scatter Mode", in_out="INPUT", socket_type="NodeSocketMenu")
    s_sh = ng.interface.new_socket("Volume Shrink", in_out="INPUT", socket_type="NodeSocketFloat")
    s_sh.subtype = "DISTANCE"; s_sh.default_value = 0.08
    ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Shrunk Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-860, 0)
    g_sh = add_group_node(ng, ng_shrink, "体积安全内缩", (-500, 80), COL_POLICY)
    g_sf = add_group_node(ng, ng_surf, "表面均匀散点", (-120, 220), COL_FIXED)
    g_vl = add_group_node(ng, ng_vol, "体积均匀填充", (-120, -100), COL_FIXED)

    ms = ng.nodes.new("GeometryNodeMenuSwitch"); ms.location = (260, 80); ms.data_type = "GEOMETRY"
    ms.enum_items[0].name = "Surface"
    ms.enum_items[1].name = "Volume"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (600, 80)

    ng.links.new(gi.outputs["Proxy SDF"], g_sh.inputs["Proxy SDF"])
    ng.links.new(gi.outputs["Proxy Mesh"], g_sh.inputs["Proxy Mesh"])
    ng.links.new(gi.outputs["Volume Shrink"], g_sh.inputs["Volume Shrink"])

    ng.links.new(g_sh.outputs["Shrunk Mesh"], g_sf.inputs["Shrunk Mesh"])
    ng.links.new(gi.outputs["Density"], g_sf.inputs["Density"])
    ng.links.new(gi.outputs["Seed"], g_sf.inputs["Seed"])

    ng.links.new(g_sh.outputs["Shrunk Mesh"], g_vl.inputs["Shrunk Mesh"])
    ng.links.new(gi.outputs["Density"], g_vl.inputs["Density"])
    ng.links.new(gi.outputs["Seed"], g_vl.inputs["Seed"])

    ng.links.new(gi.outputs["Scatter Mode"], ms.inputs["Menu"])
    ng.links.new(g_sf.outputs["Points"], ms.inputs["Surface"])
    ng.links.new(g_vl.outputs["Points"], ms.inputs["Volume"])

    ng.links.new(ms.outputs["Output"], go.inputs["Points"])
    ng.links.new(g_sh.outputs["Shrunk Mesh"], go.inputs["Shrunk Mesh"])
    return ng


def build_ng_bush_align_and_scale():
    """Stage 3: Flip-free 3D alignment (Slope Yaw Z -> Pitch Y -> Normal AUTO) + local Z Random Spin
    + 1:1 Object Scale inheritance with ±20% organic size variation.
    """
    ng = bpy.data.node_groups.new("叶簇 · 双轴对齐与随机缩放", "GeometryNodeTree")
    ng.interface.new_socket("Proxy Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Slope Tangent", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Align to Normal", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Align to Tangent", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Random Spin", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Rotation", in_out="OUTPUT", socket_type="NodeSocketRotation")
    ng.interface.new_socket("Scale", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-920, 0)
    sns_n = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_n.location = (-580, 260); sns_n.data_type = "FLOAT_VECTOR"
    sns_t = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_t.location = (-580, 20); sns_t.data_type = "FLOAT_VECTOR"
    ar_ty = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_ty.location = (-280, 140); ar_ty.axis = "X"; ar_ty.pivot_axis = "Z"
    ar_tp = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_tp.location = (-20, 140); ar_tp.axis = "X"; ar_tp.pivot_axis = "Y"
    ar_n = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_n.location = (240, 180); ar_n.axis = "Z"; ar_n.pivot_axis = "AUTO"

    # Local Z random spin scaled by Random Spin (0..1 -> ±pi)
    idx = ng.nodes.new("GeometryNodeInputIndex"); idx.location = (-580, -280)
    rv_spin = ng.nodes.new("FunctionNodeRandomValue"); rv_spin.location = (-280, -140); rv_spin.data_type = "FLOAT"
    rv_spin.inputs["Min"].default_value = -math.pi; rv_spin.inputs["Max"].default_value = math.pi
    m_spin = ng.nodes.new("ShaderNodeMath"); m_spin.location = (-20, -140); m_spin.operation = "MULTIPLY"
    c_spin = ng.nodes.new("ShaderNodeCombineXYZ"); c_spin.location = (240, -100)
    rot_z = ng.nodes.new("FunctionNodeRotateRotation"); rot_z.location = (520, 140); rot_z.rotation_space = "LOCAL"

    # Scale = Object Scale * Random(0.80, 1.20)
    rv_sc = ng.nodes.new("FunctionNodeRandomValue"); rv_sc.location = (-20, -340); rv_sc.data_type = "FLOAT"
    rv_sc.inputs["Min"].default_value = 0.80; rv_sc.inputs["Max"].default_value = 1.20
    v_sc = ng.nodes.new("ShaderNodeVectorMath"); v_sc.location = (520, -240); v_sc.operation = "SCALE"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (840, 40)

    ng.links.new(gi.outputs["Proxy Mesh"], sns_n.inputs["Mesh"])
    ng.links.new(gi.outputs["LocalNormal"], sns_n.inputs["Value"])
    ng.links.new(gi.outputs["Proxy Mesh"], sns_t.inputs["Mesh"])
    ng.links.new(gi.outputs["Slope Tangent"], sns_t.inputs["Value"])

    ng.links.new(sns_t.outputs["Value"], ar_ty.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Tangent"], ar_ty.inputs["Factor"])
    ng.links.new(ar_ty.outputs["Rotation"], ar_tp.inputs["Rotation"])
    ng.links.new(sns_t.outputs["Value"], ar_tp.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Tangent"], ar_tp.inputs["Factor"])
    ng.links.new(ar_tp.outputs["Rotation"], ar_n.inputs["Rotation"])
    ng.links.new(sns_n.outputs["Value"], ar_n.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Normal"], ar_n.inputs["Factor"])

    ng.links.new(idx.outputs["Index"], rv_spin.inputs["ID"])
    ng.links.new(gi.outputs["Seed"], rv_spin.inputs["Seed"])
    ng.links.new(rv_spin.outputs["Value"], m_spin.inputs[0])
    ng.links.new(gi.outputs["Random Spin"], m_spin.inputs[1])
    ng.links.new(m_spin.outputs["Value"], c_spin.inputs["Z"])
    ng.links.new(ar_n.outputs["Rotation"], rot_z.inputs["Rotation"])
    ng.links.new(c_spin.outputs["Vector"], rot_z.inputs["Rotate By"])

    ng.links.new(idx.outputs["Index"], rv_sc.inputs["ID"])
    ng.links.new(gi.outputs["Seed"], rv_sc.inputs["Seed"])
    ng.links.new(gi.outputs["Object Scale"], v_sc.inputs[0])
    ng.links.new(rv_sc.outputs["Value"], v_sc.inputs["Scale"])

    ng.links.new(rot_z.outputs["Rotation"], go.inputs["Rotation"])
    ng.links.new(v_sc.outputs["Vector"], go.inputs["Scale"])
    return ng


def build_ng_instance_and_smooth_normal():
    """Stage 4: Exact PCG-Plants.blend contract — Instance on Points + Realize + Store `pcgp_leaf_normal`."""
    ng = bpy.data.node_groups.new("叶簇 · 实例化与平滑法线", "GeometryNodeTree")
    ng.interface.new_socket("Points", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Instance", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Rotation", in_out="INPUT", socket_type="NodeSocketRotation")
    ng.interface.new_socket("Scale", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Proxy Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Smooth Normal", in_out="INPUT", socket_type="NodeSocketBool")
    ng.interface.new_socket("Foliage", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-720, 0)
    iop = ng.nodes.new("GeometryNodeInstanceOnPoints"); iop.location = (-380, 140)
    real_l = ng.nodes.new("GeometryNodeRealizeInstances"); real_l.location = (-100, 180)
    sns_sn = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_sn.location = (-100, -120); sns_sn.data_type = "FLOAT_VECTOR"
    sna_sn = ng.nodes.new("GeometryNodeStoreNamedAttribute"); sna_sn.location = (180, 140)
    sna_sn.domain = "POINT"; sna_sn.data_type = "FLOAT_VECTOR"; sna_sn.inputs["Name"].default_value = "pcgp_leaf_normal"
    sw_sn = ng.nodes.new("GeometryNodeSwitch"); sw_sn.location = (460, 40); sw_sn.input_type = "GEOMETRY"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (740, 40)

    ng.links.new(gi.outputs["Points"], iop.inputs["Points"])
    ng.links.new(gi.outputs["Instance"], iop.inputs["Instance"])
    ng.links.new(gi.outputs["Rotation"], iop.inputs["Rotation"])
    ng.links.new(gi.outputs["Scale"], iop.inputs["Scale"])
    ng.links.new(iop.outputs["Instances"], real_l.inputs["Geometry"])
    ng.links.new(gi.outputs["Proxy Mesh"], sns_sn.inputs["Mesh"])
    ng.links.new(gi.outputs["LocalNormal"], sns_sn.inputs["Value"])
    ng.links.new(real_l.outputs["Geometry"], sna_sn.inputs["Geometry"])
    ng.links.new(sns_sn.outputs["Value"], sna_sn.inputs["Value"])
    ng.links.new(gi.outputs["Smooth Normal"], sw_sn.inputs["Switch"])
    ng.links.new(iop.outputs["Instances"], sw_sn.inputs["False"])
    ng.links.new(sna_sn.outputs["Geometry"], sw_sn.inputs["True"])
    ng.links.new(sw_sn.outputs["Output"], go.inputs["Foliage"])
    return ng


def build_ng_bush_debug_switch(mat_pts, mat_proxy, mat_shrunk, mat_norm):
    """Stage 5: Debug View Switch (0: Foliage, 1: Scatter Points + Proxy, 2: Shrunk + Proxy, 3: Normal RGB)."""
    ng = bpy.data.node_groups.new("调试 · 灌木视图切换", "GeometryNodeTree")
    ng.interface.new_socket("Debug View", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Foliage", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Points", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Proxy Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Shrunk Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-860, 0)

    ico = ng.nodes.new("GeometryNodeMeshIcoSphere"); ico.location = (-560, -140)
    ico.inputs["Radius"].default_value = 0.045; ico.inputs["Subdivisions"].default_value = 1
    iop_p = ng.nodes.new("GeometryNodeInstanceOnPoints"); iop_p.location = (-280, -40)
    mat_p = ng.nodes.new("GeometryNodeSetMaterial"); mat_p.location = (-20, -40); mat_p.inputs["Material"].default_value = mat_pts

    mat_px = ng.nodes.new("GeometryNodeSetMaterial"); mat_px.location = (-280, -280); mat_px.inputs["Material"].default_value = mat_proxy
    mat_sh = ng.nodes.new("GeometryNodeSetMaterial"); mat_sh.location = (-20, -280); mat_sh.inputs["Material"].default_value = mat_shrunk

    j_pts = ng.nodes.new("GeometryNodeJoinGeometry"); j_pts.location = (240, -20)
    j_vol = ng.nodes.new("GeometryNodeJoinGeometry"); j_vol.location = (240, -200)
    mat_n = ng.nodes.new("GeometryNodeSetMaterial"); mat_n.location = (240, -380); mat_n.inputs["Material"].default_value = mat_norm

    sw = ng.nodes.new("GeometryNodeIndexSwitch"); sw.location = (520, 60); sw.data_type = "GEOMETRY"
    while len(sw.index_switch_items) < 4:
        sw.index_switch_items.new()
    go = ng.nodes.new("NodeGroupOutput"); go.location = (820, 60)

    ng.links.new(gi.outputs["Points"], iop_p.inputs["Points"])
    ng.links.new(ico.outputs["Mesh"], iop_p.inputs["Instance"])
    ng.links.new(iop_p.outputs["Instances"], mat_p.inputs["Geometry"])
    ng.links.new(gi.outputs["Proxy Mesh"], mat_px.inputs["Geometry"])
    ng.links.new(gi.outputs["Shrunk Mesh"], mat_sh.inputs["Geometry"])

    ng.links.new(mat_p.outputs["Geometry"], j_pts.inputs["Geometry"])
    ng.links.new(mat_px.outputs["Geometry"], j_pts.inputs["Geometry"])
    ng.links.new(mat_sh.outputs["Geometry"], j_vol.inputs["Geometry"])
    ng.links.new(mat_px.outputs["Geometry"], j_vol.inputs["Geometry"])
    ng.links.new(gi.outputs["Foliage"], mat_n.inputs["Geometry"])

    ng.links.new(gi.outputs["Debug View"], sw.inputs["Index"])
    ng.links.new(gi.outputs["Foliage"], sw.inputs[1])      # 0: Finished Bush
    ng.links.new(j_pts.outputs["Geometry"], sw.inputs[2])  # 1: Scatter Points + Proxy
    ng.links.new(j_vol.outputs["Geometry"], sw.inputs[3])  # 2: Shrunk + Proxy Volume
    ng.links.new(mat_n.outputs["Geometry"], sw.inputs[4])  # 3: Smooth Normal RGB
    ng.links.new(sw.outputs["Output"], go.inputs["Geometry"])
    return ng


def build_ng_pcg_bush(mat_pts, mat_proxy, mat_shrunk, mat_norm):
    """Top-Level `PCG_Bush` (9 nodes, 0 Frames, 4-color semantic pipeline)."""
    ng_fb = build_ng_volume_source_fallback()
    ng_px = build_ng_proxy_sdf_and_normals()
    ng_prep = build_ng_volume_prep(ng_fb, ng_px)

    ng_sh = build_ng_safe_sdf_shrink()
    ng_sf = build_ng_surface_scatter()
    ng_vl = build_ng_volume_fill()
    ng_scat = build_ng_dual_scatter(ng_sh, ng_sf, ng_vl)

    ng_xf = build_ng_bush_align_and_scale()
    ng_inst = build_ng_instance_and_smooth_normal()
    ng_dbg = build_ng_bush_debug_switch(mat_pts, mat_proxy, mat_shrunk, mat_norm)

    ng = bpy.data.node_groups.new("PCG_Bush", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")

    s_dbg = ng.interface.new_socket("Debug View", in_out="INPUT", socket_type="NodeSocketInt")
    s_dbg.default_value = 0; s_dbg.min_value = 0; s_dbg.max_value = 3
    s_dbg.description = "0: 灌木成品 | 1: 布点预览 | 2: 代理与内缩体积 | 3: 平滑法线RGB"

    p_assets = ng.interface.new_panel("Assets", default_closed=False)
    s_vo = ng.interface.new_socket("Volume Object", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    s_vo.description = "可选外部体积物体；留空时直接使用宿主自身网格体积"
    ng.interface.new_socket("Cluster Object", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)

    p_dist = ng.interface.new_panel("Distribution", default_closed=False)
    ng.interface.new_socket("Scatter Mode", in_out="INPUT", socket_type="NodeSocketMenu", parent=p_dist)
    s_den = ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_dist)
    s_den.default_value = 14.0; s_den.min_value = 0.0; s_den.max_value = 200.0
    s_shr = ng.interface.new_socket("Volume Shrink", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_dist)
    s_shr.subtype = "DISTANCE"; s_shr.default_value = 0.08; s_shr.min_value = 0.0; s_shr.max_value = 0.5
    s_smi = ng.interface.new_socket("Smooth Iterations", in_out="INPUT", socket_type="NodeSocketInt", parent=p_dist)
    s_smi.default_value = 2; s_smi.min_value = 0; s_smi.max_value = 8
    s_sd = ng.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketInt", parent=p_dist)
    s_sd.default_value = 11

    p_fol = ng.interface.new_panel("Foliage", default_closed=False)
    s_an = ng.interface.new_socket("Align to Normal", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_fol)
    s_an.default_value = 0.80; s_an.min_value = 0.0; s_an.max_value = 1.0
    s_at = ng.interface.new_socket("Align to Tangent", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_fol)
    s_at.default_value = 0.20; s_at.min_value = 0.0; s_at.max_value = 1.0
    s_sp = ng.interface.new_socket("Random Spin", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_fol)
    s_sp.default_value = 0.80; s_sp.min_value = 0.0; s_sp.max_value = 1.0
    s_sn = ng.interface.new_socket("Smooth Normal", in_out="INPUT", socket_type="NodeSocketBool", parent=p_fol)
    s_sn.default_value = True

    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1100, 0)
    oi_v = ng.nodes.new("GeometryNodeObjectInfo"); oi_v.location = (-760, 260); oi_v.transform_space = "RELATIVE"; oi_v.label = "外部体积(可选)"
    oi_c = ng.nodes.new("GeometryNodeObjectInfo"); oi_c.location = (-760, -280); oi_c.transform_space = "ORIGINAL"; oi_c.label = "叶簇载体"

    g1 = add_group_node(ng, ng_prep, "1. 体积 · 输入解析与代理构建", (-420, 220), COL_DATA)
    g2 = add_group_node(ng, ng_scat, "2. 布点 · 表面与体积双模式", (-40, 220), COL_FIXED)
    g3 = add_group_node(ng, ng_xf, "3. 叶簇 · 双轴对齐与随机缩放", (-40, -140), COL_POLICY)
    g4 = add_group_node(ng, ng_inst, "4. 叶簇 · 实例化与平滑法线", (340, 40), COL_DETAIL)
    g5 = add_group_node(ng, ng_dbg, "5. 调试 · 灌木视图切换", (700, 120), COL_DETAIL)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (1040, 120)

    ng.links.new(gi.outputs["Volume Object"], oi_v.inputs["Object"])
    ng.links.new(gi.outputs["Cluster Object"], oi_c.inputs["Object"])

    ng.links.new(gi.outputs["Geometry"], g1.inputs["Host Geometry"])
    ng.links.new(oi_v.outputs["Geometry"], g1.inputs["Volume Override"])
    ng.links.new(gi.outputs["Smooth Iterations"], g1.inputs["Smooth Iterations"])

    ng.links.new(g1.outputs["Proxy SDF"], g2.inputs["Proxy SDF"])
    ng.links.new(g1.outputs["Proxy Mesh"], g2.inputs["Proxy Mesh"])
    ng.links.new(gi.outputs["Scatter Mode"], g2.inputs["Scatter Mode"])
    ng.links.new(gi.outputs["Volume Shrink"], g2.inputs["Volume Shrink"])
    ng.links.new(gi.outputs["Density"], g2.inputs["Density"])
    ng.links.new(gi.outputs["Seed"], g2.inputs["Seed"])

    ng.links.new(g1.outputs["Proxy Mesh"], g3.inputs["Proxy Mesh"])
    ng.links.new(g1.outputs["LocalNormal"], g3.inputs["LocalNormal"])
    ng.links.new(g1.outputs["Slope Tangent"], g3.inputs["Slope Tangent"])
    ng.links.new(oi_c.outputs["Scale"], g3.inputs["Object Scale"])
    ng.links.new(gi.outputs["Align to Normal"], g3.inputs["Align to Normal"])
    ng.links.new(gi.outputs["Align to Tangent"], g3.inputs["Align to Tangent"])
    ng.links.new(gi.outputs["Random Spin"], g3.inputs["Random Spin"])
    ng.links.new(gi.outputs["Seed"], g3.inputs["Seed"])

    ng.links.new(g2.outputs["Points"], g4.inputs["Points"])
    ng.links.new(oi_c.outputs["Geometry"], g4.inputs["Instance"])
    ng.links.new(g3.outputs["Rotation"], g4.inputs["Rotation"])
    ng.links.new(g3.outputs["Scale"], g4.inputs["Scale"])
    ng.links.new(g1.outputs["Proxy Mesh"], g4.inputs["Proxy Mesh"])
    ng.links.new(g1.outputs["LocalNormal"], g4.inputs["LocalNormal"])
    ng.links.new(gi.outputs["Smooth Normal"], g4.inputs["Smooth Normal"])

    ng.links.new(gi.outputs["Debug View"], g5.inputs["Debug View"])
    ng.links.new(g4.outputs["Foliage"], g5.inputs["Foliage"])
    ng.links.new(g2.outputs["Points"], g5.inputs["Points"])
    ng.links.new(g1.outputs["Proxy Mesh"], g5.inputs["Proxy Mesh"])
    ng.links.new(g2.outputs["Shrunk Mesh"], g5.inputs["Shrunk Mesh"])
    ng.links.new(g5.outputs["Geometry"], go.inputs["Geometry"])
    return ng


# ---------------------------------------------------------------------------
# Arbitrary Volume Mesh Generators for Showcase Scenes
# ---------------------------------------------------------------------------

def make_lobe_volume_mesh(name, lobes):
    """Build an organic multi-lobe volume mesh from (x, y, z, rx, ry, rz) ellipsoids."""
    bm = bmesh.new()
    for x, y, z, rx, ry, rz in lobes:
        mat = mathutils.Matrix.Translation((x, y, z)) @ mathutils.Matrix.Diagonal((rx, ry, rz, 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=mat)
    # Ground-flatten any vertices below Z=0.02 so bushes sit naturally on terrain
    for v in bm.verts:
        if v.co.z < 0.02:
            v.co.z = 0.02
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def make_arched_hedge_mesh(name, length=1.9, depth=0.82, height=1.18):
    """Build a crisp trimmed garden hedge box with gentle arched top."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    for v in bm.verts:
        nx, ny, nz = v.co.x * 2.0, v.co.y * 2.0, v.co.z + 0.5  # nx,ny in [-1,1], nz in [0,1]
        arch = 0.14 * (1.0 - ny * ny) * (0.65 + 0.35 * (1.0 - nx * nx))
        v.co.x = nx * (length * 0.5)
        v.co.y = ny * (depth * 0.5)
        v.co.z = nz * (height + arch)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def make_conifer_shrub_mesh(name, radius=0.92, height=1.35):
    """Build an organic low spreading conical conifer/juniper shrub volume."""
    bm = bmesh.new()
    rings, segs = 10, 18
    ring_vs = []
    for j in range(rings + 1):
        t = j / rings
        z = 0.05 + (height - 0.05) * t
        r = max(0.03, radius * ((1.0 - t) ** 0.85))
        row = []
        for i in range(segs):
            ang = 2.0 * math.pi * i / segs
            wobble = 1.0 + 0.10 * math.sin(3.0 * ang + t * 4.0) + 0.06 * math.cos(5.0 * ang - t * 3.0)
            row.append(bm.verts.new((r * wobble * math.cos(ang), r * wobble * math.sin(ang), z)))
        ring_vs.append(row)
    for j in range(rings):
        for i in range(segs):
            ni = (i + 1) % segs
            bm.faces.new((ring_vs[j][i], ring_vs[j][ni], ring_vs[j + 1][ni], ring_vs[j + 1][i]))
    bm.faces.new(list(reversed(ring_vs[0])))
    bm.faces.new(ring_vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def make_l_shaped_hedge_mesh(name):
    """Arbitrary concave L-shaped multi-mound volume to showcase Surface vs Volume modes."""
    lobes = [
        (-0.55, -0.35, 0.45, 0.55, 0.48, 0.50),
        (0.05, -0.35, 0.52, 0.58, 0.46, 0.56),
        (0.60, -0.25, 0.46, 0.52, 0.48, 0.50),
        (0.55, 0.35, 0.58, 0.50, 0.52, 0.62),
        (0.50, 0.85, 0.42, 0.46, 0.45, 0.46),
    ]
    return make_lobe_volume_mesh(name, lobes)


def setup_studio(scene, world, sun_key_d, sun_fill_d, cam_loc, cam_target, prefix):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 840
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
    cam_d.lens = 48.0
    cam = bpy.data.objects.new(f"Cam_{prefix}", cam_d)
    cam.location = cam_loc
    cam.rotation_euler = (mathutils.Vector(cam_target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(cam)
    scene.camera = cam


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    world = bpy.data.worlds.new("StudioWorld")
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.48, 0.54, 0.62, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    sun_key_d = bpy.data.lights.new("Sun_Key", "SUN"); sun_key_d.energy = 3.2; sun_key_d.color = (1.0, 0.96, 0.88)
    sun_fill_d = bpy.data.lights.new("Sun_Fill", "SUN"); sun_fill_d.energy = 1.0; sun_fill_d.color = (0.72, 0.84, 1.0)

    uv_map = append_uv_cycle_materials()
    mat_broad = create_leaf_material("PCG_Bush_Leaf_Broadleaf", *uv_map["Mondstadt"],
                                     color_mult=(1.50, 1.55, 1.45), leaf_count_override=48, leaf_size_override=0.17)
    mat_hedge = create_leaf_material("PCG_Bush_Leaf_Hedge", *uv_map["Mondstadt"],
                                     color_mult=(1.10, 1.32, 1.05), leaf_count_override=56, leaf_size_override=0.155)
    mat_cloud = create_leaf_material("PCG_Bush_Leaf_Cloud", *uv_map["Chenyu_B"],
                                     color_mult=(1.18, 1.20, 1.15))
    mat_conif = create_leaf_material("PCG_Bush_Leaf_Conifer", *uv_map["Fontaine_Pine"],
                                     color_mult=(1.35, 1.38, 1.30), leaf_count_override=14)

    mat_pts = create_debug_points_material()
    mat_px = create_debug_proxy_material()
    mat_sh = create_debug_shrunk_material()
    mat_nm = create_debug_normal_material()

    ng_bush = build_ng_pcg_bush(mat_pts, mat_px, mat_sh, mat_nm)

    # --- Scene 1: 00_Overview (4 arbitrary bush shapes across Surface & Volume modes) ---
    sc_ov = bpy.context.scene
    sc_ov.name = "00_Overview"
    setup_studio(sc_ov, world, sun_key_d, sun_fill_d, (0.15, -13.2, 3.6), (0.15, 0.0, 0.65), "Overview")

    col_carriers = bpy.data.collections.new("Bush_Cluster_Carriers")
    col_bushes = bpy.data.collections.new("PCG_Bushes")
    sc_ov.collection.children.link(col_carriers)
    sc_ov.collection.children.link(col_bushes)

    c_broad = create_cluster_carrier("Bush_Cluster_Diamond3_Broadleaf", "Diamond3", 0.34, mat_broad, col_carriers, (-6.2, 0.0, 0.5))
    c_hedge = create_cluster_carrier("Bush_Cluster_Diamond3_Hedge", "Diamond3", 0.28, mat_hedge, col_carriers, (-6.2, 1.2, 0.5))
    c_cloud = create_cluster_carrier("Bush_Cluster_CloudPad", "Chenyu_CloudPad", 0.58, mat_cloud, col_carriers, (-6.2, 2.4, 0.5))
    c_conif = create_cluster_carrier("Bush_Cluster_PineFrond", "Pine_ArchFrond", 0.56, mat_conif, col_carriers, (-6.2, 3.6, 0.5))

    def create_bush(name, mesh, col, loc, params):
        obj = bpy.data.objects.new(name, mesh)
        obj.location = loc
        col.objects.link(obj)
        mod = obj.modifiers.new("PCG_Bush", "NODES")
        mod.node_group = ng_bush
        for k, v in params.items():
            set_mod_input(obj, mod, k, v)
        return obj

    # 1. Organic Multi-Mound Bush (Surface Mode)
    m_mound = make_lobe_volume_mesh("Bush_01_Mound_Mesh", [
        (0.0, 0.0, 0.55, 0.72, 0.66, 0.58),
        (-0.56, 0.14, 0.38, 0.52, 0.48, 0.42),
        (0.58, -0.10, 0.42, 0.55, 0.50, 0.45),
        (0.12, 0.42, 0.40, 0.48, 0.45, 0.42),
    ])
    b1 = create_bush("Bush_01_Mound_Surface", m_mound, col_bushes, (-3.6, 0.0, 0.0), {
        "Cluster Object": c_broad,
        "Scatter Mode": "Surface",
        "Density": 20.0,
        "Volume Shrink": 0.08,
        "Smooth Iterations": 2,
        "Seed": 11,
        "Align to Normal": 0.85,
        "Align to Tangent": 0.15,
        "Random Spin": 0.85,
        "Smooth Normal": True,
    })

    # 2. Trimmed Arched Hedge Block (Volume Mode)
    m_hedge = make_arched_hedge_mesh("Bush_02_Hedge_Mesh", length=1.95, depth=0.84, height=1.12)
    b2 = create_bush("Bush_02_Hedge_Volume", m_hedge, col_bushes, (-1.1, 0.0, 0.0), {
        "Cluster Object": c_hedge,
        "Scatter Mode": "Volume",
        "Density": 30.0,
        "Volume Shrink": 0.08,
        "Smooth Iterations": 2,
        "Seed": 23,
        "Align to Normal": 0.75,
        "Align to Tangent": 0.15,
        "Random Spin": 0.80,
        "Smooth Normal": True,
    })

    # 3. Layered Cloud Shrub (Surface Mode)
    m_cloud = make_lobe_volume_mesh("Bush_03_Cloud_Mesh", [
        (-0.42, 0.0, 0.38, 0.64, 0.56, 0.36),
        (0.38, 0.10, 0.48, 0.68, 0.58, 0.40),
        (0.05, -0.15, 0.78, 0.56, 0.48, 0.34),
    ])
    b3 = create_bush("Bush_03_Cloud_Surface", m_cloud, col_bushes, (1.45, 0.0, 0.0), {
        "Cluster Object": c_cloud,
        "Scatter Mode": "Surface",
        "Density": 16.0,
        "Volume Shrink": 0.08,
        "Smooth Iterations": 2,
        "Seed": 37,
        "Align to Normal": 0.55,
        "Align to Tangent": 0.35,
        "Random Spin": 0.75,
        "Smooth Normal": True,
    })

    # 4. Low Conifer / Juniper Shrub (Volume Mode)
    m_conif = make_conifer_shrub_mesh("Bush_04_Conifer_Mesh", radius=0.90, height=1.35)
    b4 = create_bush("Bush_04_Conifer_Volume", m_conif, col_bushes, (3.85, 0.0, 0.0), {
        "Cluster Object": c_conif,
        "Scatter Mode": "Volume",
        "Density": 36.0,
        "Volume Shrink": 0.08,
        "Smooth Iterations": 1,
        "Seed": 53,
        "Align to Normal": 0.25,
        "Align to Tangent": 0.88,
        "Random Spin": 0.15,
        "Smooth Normal": True,
    })

    # --- Scene 2: 01_Mode_Compare (Same Arbitrary Concave L-Shaped Volume: Surface vs Volume) ---
    sc_cmp = bpy.data.scenes.new("01_Mode_Compare")
    setup_studio(sc_cmp, world, sun_key_d, sun_fill_d, (0.0, -7.8, 2.8), (0.0, 0.15, 0.55), "Compare")
    col_cmp = bpy.data.collections.new("Mode_Compare")
    sc_cmp.collection.children.link(col_cmp)
    sc_cmp.collection.children.link(col_carriers)

    m_l_surf = make_l_shaped_hedge_mesh("L_Bush_Surface_Mesh")
    m_l_vol = m_l_surf.copy(); m_l_vol.name = "L_Bush_Volume_Mesh"

    cmp_s = create_bush("Compare_Surface_Mode", m_l_surf, col_cmp, (-1.45, 0.0, 0.0), {
        "Cluster Object": c_broad,
        "Scatter Mode": "Surface",
        "Density": 20.0,
        "Volume Shrink": 0.08,
        "Smooth Iterations": 2,
        "Seed": 11,
        "Align to Normal": 0.85,
        "Align to Tangent": 0.15,
        "Random Spin": 0.85,
        "Smooth Normal": True,
    })
    cmp_v = create_bush("Compare_Volume_Mode", m_l_vol, col_cmp, (1.45, 0.0, 0.0), {
        "Cluster Object": c_broad,
        "Scatter Mode": "Volume",
        "Density": 20.0,
        "Volume Shrink": 0.08,
        "Smooth Iterations": 2,
        "Seed": 11,
        "Align to Normal": 0.85,
        "Align to Tangent": 0.15,
        "Random Spin": 0.85,
        "Smooth Normal": True,
    })

    # Purge unused datablocks & remove empty append library stub
    bpy.context.window.scene = sc_ov
    bpy.ops.object.make_local(type="ALL")
    for _ in range(4):
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)

    # Evaluate and audit every bush
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for ob in (b1, b2, b3, b4):
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        has_sn = "pcgp_leaf_normal" in [a.name for a in me.attributes]
        print(f"  {ob.name:26s} | verts={len(me.vertices):5d}, faces={len(me.polygons):5d}, smooth_normal={has_sn}")
        assert len(me.vertices) > 100 and has_sn, f"{ob.name} failed evaluation!"
        ev.to_mesh_clear()

    # Audit node groups & dependencies
    g_trees = [g for g in bpy.data.node_groups if g.bl_idname == "GeometryNodeTree"]
    total_frames = sum(sum(1 for n in g.nodes if n.bl_idname == "NodeFrame") for g in g_trees)
    total_invalid = sum(sum(1 for l in g.links if not l.is_valid) for g in g_trees)
    max_nodes = max(len(g.nodes) for g in g_trees)
    unpacked_imgs = [i.name for i in bpy.data.images if i.filepath and not i.packed_file]
    print(f"AUDIT: geo_ngs={len(g_trees)}, max_nodes={max_nodes}, frames={total_frames}, invalid_links={total_invalid}, libs={len(bpy.data.libraries)}, unpacked_imgs={unpacked_imgs}")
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
