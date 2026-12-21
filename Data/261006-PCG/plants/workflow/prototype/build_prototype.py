"""Build the converged minimal 4-node-group PCG plant prototype (Blender 5.2 LTS).

Output:
  Data/261006-PCG/plants/output/PCG-Plants-Prototype.blend

Converged Design (Zero Redundant Control / Manual-Procedural Boundary):
1. Four species carriers (baked to real physical size so Instance Scale = 1.0 inherits object size):
   - 01_Mondstadt:     Mondstadt_Diamond3   (6-vert, 12-edge, 3-quad octahedron cross)
   - 02_Fontaine_Pine: Pine_ArchFrond       (arched V-ridge conifer bough, root pivot)
   - 03_Ginkgo:        Ginkgo_Diamond3      (6-vert, 12-edge, 3-quad octahedron cross)
   - 04_Chenyu_B:      Chenyu_CloudPad      (stacked shallow-domed diamond cloud pads)
2. Pure curve-driven wood (NO conflicting/duplicate panel sliders):
   - Width = 1:1 Bézier handle length (Curve Circle Radius = 0.5 -> FinalRadius = single handle length!)
   - Angularity = Edit Mode Color Attribute '折线度' on CURVES (no panel offset)
   - Longitudinal density = internal default (4.0 seg/m), Grow = internal default (1.0)
   - Top-level Wood exposes ONLY 1 parameter: `Radial Segments`
3. Focused high-value Foliage Domain & Foliage controls (9 tuning parameters total):
   - 1-2. Wood (`Curve to Mesh`):   Radial Segments
   - 3.   Domain (`Mesh to Volume`): Crown Start, Crown End, Smooth Iterations
   - 4.   Foliage (`Volume to Mesh`): Volume Shrink, Density, Align to Normal, Align to Tangent, Smooth Normal
   - Instance Scale fixed at 1.0 * ClusterObject.Scale (inherits real carrier size directly!)
   - Volume Shrink contracts each branch cluster domain inward along its smooth normal (clamped safely
     before centroid to prevent inversion on thin twigs) BEFORE point distribution, compensating for the
     physical radius of leaf cluster instances so the final canopy tightly fits the sculpted volume.
"""

import json
import math
import os
import bmesh
import bpy
import mathutils


ROOT = r"C:\Programs\Blender\Blender Project\Lab-B\Data\261006-PCG"
PLANTS_BLEND = os.path.join(ROOT, "PCG-Plants.blend")
LEAVES_TEX_BLEND = os.path.join(ROOT, "textures", "output", "PCG-Textures-Leaves.blend")
OUT_BLEND = os.path.join(ROOT, "plants", "output", "PCG-Plants-Prototype.blend")
CURVED_JSON = r"C:\Users\29121\.gemini\antigravity\brain\3c400627-87bc-47db-a43e-5ecff114dc9b\scratch\four_cases_curved.json"


CASE_CONFIGS = {
    "Mondstadt": {
        "scene_name": "01_Mondstadt",
        "ref_x": 3.3,
        "overview_x": 0.0,
        "cam_loc": (1.65, -7.2, 2.35),
        "cam_target": (1.65, 0.0, 1.85),
        "branch_radius_boost": 1.65,
        "radial_segments": 8,
        "carrier": "Diamond3",
        "carrier_scale": 0.44,  # 6-vert octahedron cross radius (real physical size, Scale=1.0)
        "vol_lump_scale": (1.05, 1.05, 1.00),
        "vol_voxel": 0.14,
        # 3. Mesh to Volume (only 3 exposed params!)
        "crown_start": 0.20,
        "crown_end": 1.00,
        "smooth_iters": 2,
        # 4. Volume to Mesh (5 converged params incl. Volume Shrink!)
        "volume_shrink": 0.14,
        "density": 11.5,
        "align_normal": 0.85,
        "align_tangent": 0.30,
        "smooth_normal": True,
        "bark_dark": (0.14, 0.095, 0.065, 1.0),
        "bark_light": (0.29, 0.21, 0.145, 1.0),
        "leaf_color_mult": 1.55,
        "leaf_count_override": 52,
        "leaf_size_override": 0.165,
    },
    "Fontaine_Pine": {
        "scene_name": "02_Fontaine_Pine",
        "ref_x": 3.8,
        "overview_x": 4.2,
        "cam_loc": (1.9, -9.8, 2.85),
        "cam_target": (1.9, 0.0, 2.55),
        "branch_radius_boost": 2.10,
        "radial_segments": 8,
        "carrier": "Pine_ArchFrond",
        "carrier_scale": 0.78,  # sleek real conifer frond (Scale=1.0)
        "vol_lump_scale": (0.94, 0.94, 0.70),
        "vol_top_taper": (3.5, 5.05, 0.80),  # sharp conical upper spire with reliable top-voxel support
        "vol_voxel": 0.10,
        "crown_start": 0.08,
        "crown_end": 1.00,
        "smooth_iters": 1,
        "volume_shrink": 0.12,
        "density": 13.5,
        "align_normal": 0.20,
        "align_tangent": 0.92,
        "smooth_normal": True,
        # Optional 5. Surface to Mesh supplemental cone for branchless conifer apex
        "tip_surface": {"z_bot": 3.95, "z_top": 4.94, "r_bot": 0.30, "r_top": 0.02, "density": 36.0},
        "bark_dark": (0.11, 0.085, 0.075, 1.0),
        "bark_light": (0.23, 0.175, 0.145, 1.0),
        "leaf_color_mult": 1.35,
        "leaf_count_override": 14,
        "leaf_size_override": None,
    },
    "Ginkgo": {
        "scene_name": "03_Ginkgo",
        "ref_x": 4.8,
        "overview_x": 8.8,
        "cam_loc": (2.4, -10.2, 2.45),
        "cam_target": (2.4, 0.0, 2.10),
        "branch_radius_boost": 1.65,
        "radial_segments": 8,
        "carrier": "Diamond3",
        "carrier_scale": 0.46,  # 6-vert octahedron cross radius (real physical size, Scale=1.0)
        "vol_lump_scale": (1.02, 1.02, 0.88),
        "vol_voxel": 0.15,
        "crown_start": 0.35,
        "crown_end": 1.00,
        "smooth_iters": 2,
        "volume_shrink": 0.18,
        "density": 11.0,
        "align_normal": 0.75,
        "align_tangent": 0.40,
        "smooth_normal": True,
        "bark_dark": (0.20, 0.165, 0.135, 1.0),
        "bark_light": (0.37, 0.315, 0.26, 1.0),
        "leaf_color_mult": 1.15,
        "leaf_count_override": None,
        "leaf_size_override": None,
    },
    "Chenyu_B": {
        "scene_name": "04_Chenyu_B",
        "ref_x": 5.4,
        "overview_x": 14.4,
        "cam_loc": (2.7, -11.0, 2.55),
        "cam_target": (2.7, 0.0, 2.20),
        "branch_radius_boost": 1.70,
        "radial_segments": 8,
        "carrier": "Chenyu_CloudPad",
        "carrier_scale": 0.78,  # baked physical cloud pad scale (Scale=1.0)
        "vol_lump_scale": (1.08, 1.08, 0.65),
        "vol_voxel": 0.15,
        "crown_start": 0.38,
        "crown_end": 1.00,
        "smooth_iters": 2,
        "volume_shrink": 0.16,
        "density": 8.5,
        "align_normal": 0.50,
        "align_tangent": 0.60,
        "smooth_normal": True,
        "bark_dark": (0.15, 0.12, 0.09, 1.0),
        "bark_light": (0.30, 0.245, 0.185, 1.0),
        "leaf_color_mult": 1.15,
        "leaf_count_override": None,
        "leaf_size_override": None,
    },
}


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


def set_mod_input(host_obj, mod, name, value):
    sock_ids = {
        item.name: item.identifier
        for item in mod.node_group.interface.items_tree
        if item.item_type == "SOCKET" and item.in_out == "INPUT"
    }
    sid = sock_ids[name]
    inp_group = mod.properties.inputs
    obj_p = getattr(inp_group, sid)
    if hasattr(obj_p, "value"):
        obj_p.value = value
    else:
        setattr(inp_group, sid, value)
    host_obj.update_tag()


def seat_curved_splines(all_splines):
    def sample_segments(pts, n_sub=16):
        out = []
        for k in range(len(pts) - 1):
            a = mathutils.Vector(pts[k]["co"])
            b = mathutils.Vector(pts[k + 1]["co"])
            for s_i in range(n_sub + 1):
                out.append(a.lerp(b, s_i / n_sub))
        return out

    seated = [[dict(p) for p in all_splines[0]]]
    pools = [sample_segments(all_splines[0])]
    for sp_idx in range(1, len(all_splines)):
        pts = [dict(p) for p in all_splines[sp_idx]]
        root = mathutils.Vector(pts[0]["co"])
        best_pt, best_d = None, 1e9
        for pool in pools:
            for cand in pool:
                d = (cand - root).length
                if d < best_d:
                    best_d, best_pt = d, cand
        if best_pt is not None and 0.004 < best_d < 0.35:
            pts[0]["co"] = [round(best_pt.x, 4), round(best_pt.y, 4), round(best_pt.z, 4)]
        seated.append(pts)
        pools.append(sample_segments(pts))
    return seated


def make_curved_bezier_object(name, splines_spec, angularity_fn, radius_mult=1.0, collection=None):
    """Build Blender 5.2 CURVES (Bézier) with 1:1 WYSIWYG handle radius!

    Because Curve Circle has Radius = 0.5 and Curve to Mesh.Scale = Length(HL - HR),
    each single handle length literally equals the exact physical tube radius in meters:
      half_span = r_phys * radius_mult
      => Length(HR - HL) = 2 * half_span
      => FinalRadius = 0.5 * (2 * half_span) = r_phys * radius_mult
    """
    c = bpy.data.curves.new(name + "_tmp", "CURVE")
    c.dimensions = "3D"

    all_ang = []
    for sp_idx, pts in enumerate(splines_spec):
        sp = c.splines.new("BEZIER")
        if len(pts) > 1:
            sp.bezier_points.add(len(pts) - 1)
        n_pts = len(pts)
        for i, p in enumerate(pts):
            co = mathutils.Vector(p["co"])
            t_dir = mathutils.Vector(p["tan"])
            t_dir = t_dir.normalized() if t_dir.length > 1e-6 else mathutils.Vector((0.0, 0.0, 1.0))
            r_phys = float(p["r"]) * radius_mult

            half_span = r_phys
            if i == n_pts - 1 and float(p["r"]) <= 0.002:
                half_span = 0.001

            bp = sp.bezier_points[i]
            bp.co = co
            bp.handle_left_type = "FREE"
            bp.handle_right_type = "FREE"
            bp.handle_left = co - t_dir * half_span
            bp.handle_right = co + t_dir * half_span
            bp.radius = 1.0

            bend_ang = 0.0
            if 0 < i < n_pts - 1:
                v_in = co - mathutils.Vector(pts[i - 1]["co"])
                v_out = mathutils.Vector(pts[i + 1]["co"]) - co
                if v_in.length > 1e-5 and v_out.length > 1e-5:
                    cos_a = max(-1.0, min(1.0, v_in.normalized().dot(v_out.normalized())))
                    bend_ang = math.degrees(math.acos(cos_a))
            all_ang.append(angularity_fn(sp_idx, i, n_pts, bend_ang))

    obj = bpy.data.objects.new(name, c)
    target_col = collection or bpy.context.scene.collection
    target_col.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="CURVES")
    curves_obj = bpy.context.active_object
    curves_obj.name = name
    curves_obj.data.name = name

    ca = curves_obj.data.color_attributes.new("折线度", "FLOAT_COLOR", "POINT")
    for idx, ang in enumerate(all_ang):
        if idx < len(ca.data):
            ca.data[idx].color = (ang, ang, ang, 1.0)
    curves_obj.data.attributes.active = ca
    return curves_obj


def create_whole_tree_volume_mesh(name, vol_lumps, cell, lump_scale, voxel_size, col, top_taper=None):
    bm = bmesh.new()
    sx, sy, sz = lump_scale
    base_r = cell * 0.88
    for x, y, z, _cnt in vol_lumps:
        taper = 1.0
        if top_taper is not None:
            z_start, z_end, min_scale = top_taper
            if z > z_start:
                t = min(1.0, (z - z_start) / max(1e-4, z_end - z_start))
                taper = 1.0 + (min_scale - 1.0) * t
        mat = mathutils.Matrix.Translation((x, y, z)) @ mathutils.Matrix.Diagonal((base_r * sx * taper, base_r * sy * taper, base_r * sz * taper, 1.0))
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0, matrix=mat)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)

    m_rem = obj.modifiers.new("Remesh", "REMESH")
    m_rem.mode = "VOXEL"; m_rem.voxel_size = voxel_size; m_rem.use_smooth_shade = True
    m_sm = obj.modifiers.new("Smooth", "SMOOTH"); m_sm.factor = 0.5; m_sm.iterations = 3
    m_dec = obj.modifiers.new("Decimate", "DECIMATE"); m_dec.ratio = 0.10

    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")

    obj.display_type = "WIRE"
    obj.hide_render = True
    obj.hide_viewport = True
    return obj


def create_cone_surface_mesh(name, trunk_spec, spec, col):
    """Create an open-bottom smooth conical surface mesh for supplemental apex foliage (`Surface to Mesh`)."""
    p_lo = mathutils.Vector(trunk_spec[0][-2]["co"])
    p_hi = mathutils.Vector(trunk_spec[0][-1]["co"])
    z_bot, z_top = spec["z_bot"], spec["z_top"]
    r_bot, r_top = spec["r_bot"], spec["r_top"]
    seg_r, rings = 16, 6

    bm = bmesh.new()
    ring_verts = []
    for j in range(rings + 1):
        t = j / rings
        z = z_bot + (z_top - z_bot) * t
        frac = max(0.0, min(1.0, (z - p_lo.z) / max(1e-4, p_hi.z - p_lo.z)))
        center = p_lo.lerp(p_hi, frac)
        # Gentle concave conifer taper toward the sharp needle apex
        r = r_bot * ((1.0 - t) ** 1.15) + r_top * t
        row = []
        for i in range(seg_r):
            ang = 2.0 * math.pi * i / seg_r
            v = bm.verts.new((center.x + r * math.cos(ang), center.y + r * math.sin(ang), z))
            row.append(v)
        ring_verts.append(row)

    for j in range(rings):
        for i in range(seg_r):
            ni = (i + 1) % seg_r
            bm.faces.new((ring_verts[j][i], ring_verts[j][ni], ring_verts[j + 1][ni], ring_verts[j + 1][i]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.display_type = "WIRE"
    obj.hide_render = True
    obj.hide_viewport = True
    return obj


def append_all_uv_cycle_materials():
    with bpy.data.libraries.load(LEAVES_TEX_BLEND, link=False) as (data_from, data_to):
        data_to.materials = [m for m in data_from.materials if m.startswith("PCGL_")]
        data_to.node_groups = [n for n in data_from.node_groups if n.startswith("PCGL")]
    tuned = {}
    for case in CASE_CONFIGS:
        src_mat = bpy.data.materials.get(f"PCGL_{case}")
        ng = bpy.data.node_groups.get(f"PCGL • UV Cycle • {case}")
        params = {}
        if src_mat and src_mat.node_tree:
            for n in src_mat.node_tree.nodes:
                if n.bl_idname == "ShaderNodeGroup" and n.node_tree == ng:
                    for s in n.inputs:
                        if not s.is_linked and hasattr(s, "default_value"):
                            v = s.default_value
                            params[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
        tuned[case] = (ng, params)
    for case in CASE_CONFIGS:
        m = bpy.data.materials.get(f"PCGL_{case}")
        if m and m.users == 0:
            bpy.data.materials.remove(m)
    return tuned


def append_original_case_reference(case, ref_col, offset_x):
    wn = f"PCGP_{case}_Original_Wood"
    fn = f"PCGP_{case}_Original_Foliage"
    with bpy.data.libraries.load(PLANTS_BLEND, link=False) as (data_from, data_to):
        data_to.objects = [n for n in data_from.objects if n in (wn, fn)]
    for obj in data_to.objects:
        if obj is not None:
            ref_col.objects.link(obj)
            obj.location = (offset_x, 0.0, 0.0)


def create_bark_material(name, dark_col, light_col):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (300, 0)
    bsdf.inputs["Roughness"].default_value = 0.86; bsdf.inputs["Specular IOR Level"].default_value = 0.14
    attr = nt.nodes.new("ShaderNodeAttribute"); attr.location = (-500, 100); attr.attribute_name = "uvWS"
    mapping = nt.nodes.new("ShaderNodeMapping"); mapping.location = (-300, 100); mapping.inputs["Scale"].default_value = (4.0, 4.0, 1.2)
    noise = nt.nodes.new("ShaderNodeTexNoise"); noise.location = (-100, 100)
    noise.inputs["Scale"].default_value = 5.5; noise.inputs["Detail"].default_value = 6.0; noise.inputs["Roughness"].default_value = 0.65
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (80, 150)
    ramp.color_ramp.elements[0].position = 0.30; ramp.color_ramp.elements[0].color = dark_col
    ramp.color_ramp.elements[1].position = 0.72; ramp.color_ramp.elements[1].color = light_col
    bump = nt.nodes.new("ShaderNodeBump"); bump.location = (80, -120)
    bump.inputs["Strength"].default_value = 0.22; bump.inputs["Distance"].default_value = 0.02

    nt.links.new(attr.outputs["Vector"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def create_leaf_material(case, uv_cycle_ng, src_params, cfg):
    mat = bpy.data.materials.new(f"PCG_Leaf_{case}")
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (760, 0)
    tex_coord = nt.nodes.new("ShaderNodeTexCoord"); tex_coord.location = (-560, 160)
    uvc = nt.nodes.new("ShaderNodeGroup"); uvc.location = (-320, 160); uvc.node_tree = uv_cycle_ng

    mult = cfg["leaf_color_mult"]
    for pname, val in src_params.items():
        if pname not in uvc.inputs: continue
        if pname in ("Shade", "Light"):
            uvc.inputs[pname].default_value = (min(1.0, val[0]*mult), min(1.0, val[1]*mult), min(1.0, val[2]*mult), 1.0)
        else:
            uvc.inputs[pname].default_value = val
    if cfg.get("leaf_count_override") is not None:
        uvc.inputs["Leaf Count"].default_value = cfg["leaf_count_override"]
    if cfg.get("leaf_size_override") is not None:
        uvc.inputs["Leaf Size"].default_value = cfg["leaf_size_override"]

    attr_n = nt.nodes.new("ShaderNodeAttribute"); attr_n.location = (-560, -180); attr_n.attribute_name = "pcgp_leaf_normal"
    vlen = nt.nodes.new("ShaderNodeVectorMath"); vlen.location = (-360, -120); vlen.operation = "LENGTH"
    gt = nt.nodes.new("ShaderNodeMath"); gt.location = (-180, -120); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = 0.01
    vtrans = nt.nodes.new("ShaderNodeVectorTransform"); vtrans.location = (-360, -280)
    vtrans.vector_type = "NORMAL"; vtrans.convert_from = "OBJECT"; vtrans.convert_to = "WORLD"
    vnorm = nt.nodes.new("ShaderNodeVectorMath"); vnorm.location = (-180, -280); vnorm.operation = "NORMALIZE"
    geom = nt.nodes.new("ShaderNodeNewGeometry"); geom.location = (-180, -420)
    mix_n = nt.nodes.new("ShaderNodeMix"); mix_n.location = (20, -240); mix_n.data_type = "VECTOR"

    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (240, 120)
    bsdf.inputs["Roughness"].default_value = 0.72; bsdf.inputs["Specular IOR Level"].default_value = 0.12
    if "Subsurface Weight" in bsdf.inputs: bsdf.inputs["Subsurface Weight"].default_value = 0.18
    if "Subsurface Scale" in bsdf.inputs: bsdf.inputs["Subsurface Scale"].default_value = 0.08

    transp = nt.nodes.new("ShaderNodeBsdfTransparent"); transp.location = (240, -180)
    alpha_clip = nt.nodes.new("ShaderNodeMath"); alpha_clip.location = (240, 260); alpha_clip.operation = "GREATER_THAN"; alpha_clip.inputs[1].default_value = 0.35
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


def create_partition_debug_material():
    mat = bpy.data.materials.new("PCG_Debug_ClusterDomains")
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (640, 0)
    attr = nt.nodes.new("ShaderNodeAttribute"); attr.location = (-360, 0); attr.attribute_name = "branch_id"
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise"); wn.location = (-160, 0); wn.noise_dimensions = "1D"
    comb = nt.nodes.new("ShaderNodeCombineColor"); comb.location = (40, 0); comb.mode = "HSV"
    comb.inputs["Green"].default_value = 0.58; comb.inputs["Blue"].default_value = 0.85
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (280, 0)
    bsdf.inputs["Roughness"].default_value = 0.45; bsdf.inputs["Alpha"].default_value = 0.72
    nt.links.new(attr.outputs["Fac"], wn.inputs["W"])
    nt.links.new(wn.outputs["Value"], comb.inputs["Red"])
    nt.links.new(comb.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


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


def create_species_cluster(name, carrier_type, carrier_scale, leaf_mat, col):
    """Build converged leaf cluster carriers baked at real physical scale (Instance Scale = 1.0):
    - Diamond3 (01 Mondstadt & 03 Ginkgo): exact 6-vert, 12-edge, 3-quad octahedron cross
    - Pine_ArchFrond (02 Fontaine_Pine):   arched V-ridge drooping frond, root pivot
    - Chenyu_CloudPad (04 Chenyu_B):       2-layer shallow convex diamond cloud pad
    """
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
        # Exact 6-vertex octahedron cross (6 verts, 12 edges, 3 orthogonal diamond quads!)
        verts = [
            (sc, 0.0, 0.0), (-sc, 0.0, 0.0),
            (0.0, sc, 0.0), (0.0, -sc, 0.0),
            (0.0, 0.0, sc), (0.0, 0.0, -sc),
        ]
        faces = [
            (0, 2, 1, 3),  # XY diamond
            (0, 4, 1, 5),  # XZ diamond
            (2, 4, 3, 5),  # YZ diamond
        ]
        uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)] * 3

    elif carrier_type == "Pine_ArchFrond":
        # Pivot seated ~32% along frond so roots sit snugly near the branch/trunk while tips sweep cleanly
        # to the sculpted cone silhouette without +0.6m outward overshoot!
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
    # Place neatly to the left (-2.0 m on X) so user can unhide & compare physical size 1:1 with tree!
    obj.location = (-2.0, 0.0, 0.8)
    obj.hide_viewport = True
    obj.hide_render = True
    return obj


# ---------------------------------------------------------------------------
# Internal Helpers for Curve to Mesh
# ---------------------------------------------------------------------------

# Semantic node-group color palette (aligned with PCG-Buildings.blend)
COL_DATA = (0.12, 0.28, 0.50)    # 蓝：数据准备 / 域与属性提取
COL_FIXED = (0.13, 0.33, 0.25)   # 绿：固 / 确定性几何与体素构建
COL_POLICY = (0.41, 0.22, 0.09)  # 橙：策 / 切分、内缩、对齐与混合策略
COL_DETAIL = (0.43, 0.19, 0.36)  # 紫：饰 / 表面属性、平滑法线、材质与调试视图


def add_group_node(ng, node_tree, label, loc, color):
    node = ng.nodes.new("GeometryNodeGroup")
    node.node_tree = node_tree
    node.label = label
    node.name = label
    node.location = loc
    node.use_custom_color = True
    node.color = color
    return node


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


def build_ng_mix_poly_angularity():
    """Reads Edit Mode Color Attribute '折线度' strictly from curve vertices (no panel override!)."""
    ng = bpy.data.node_groups.new("曲线 · 折线度混合", "GeometryNodeTree")
    ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Angularity", in_out="OUTPUT", socket_type="NodeSocketFloat")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-960, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (860, 0)

    spl_len = ng.nodes.new("GeometryNodeSplineLength"); spl_len.location = (-960, 240)
    m_mul = ng.nodes.new("ShaderNodeMath"); m_mul.location = (-740, 240); m_mul.operation = "MULTIPLY_ADD"
    m_mul.inputs[1].default_value = 4.0; m_mul.inputs[2].default_value = 1.0
    m_ceil = ng.nodes.new("ShaderNodeMath"); m_ceil.location = (-560, 240); m_ceil.operation = "CEIL"
    m_max = ng.nodes.new("ShaderNodeMath"); m_max.location = (-380, 240); m_max.operation = "MAXIMUM"; m_max.inputs[1].default_value = 2.0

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
    s_rad = ng.interface.new_socket("Radial Segments", in_out="INPUT", socket_type="NodeSocketInt")
    s_rad.default_value = 8; s_rad.min_value = 3; s_rad.max_value = 24
    ng.interface.new_socket("Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Tangent", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("uvWS", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-680, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (560, 0)

    tan = ng.nodes.new("GeometryNodeInputTangent"); tan.location = (-680, 220)
    cap_tan = ng.nodes.new("GeometryNodeCaptureAttribute"); cap_tan.location = (-380, 120)
    cap_tan.domain = "POINT"; cap_tan.capture_items.new("VECTOR", name="Tangent")

    # Curve Circle Radius=0.5 + Scale=Length(HL-HR) => FinalRadius = single handle length (1:1 WYSIWYG)
    circle = ng.nodes.new("GeometryNodeCurvePrimitiveCircle"); circle.location = (-380, -140)
    circle.mode = "RADIUS"; circle.inputs["Radius"].default_value = 0.5

    g_uvws = add_group_node(ng, ng_uvws, "世界尺度uvWS", (-80, 40), COL_DATA)
    c2m = ng.nodes.new("GeometryNodeCurveToMesh"); c2m.location = (240, 80); c2m.inputs["Fill Caps"].default_value = True

    ng.links.new(gi.outputs["Curve"], cap_tan.inputs["Geometry"])
    ng.links.new(tan.outputs["Tangent"], cap_tan.inputs["Tangent"])
    ng.links.new(gi.outputs["Radial Segments"], circle.inputs["Resolution"])
    ng.links.new(cap_tan.outputs["Geometry"], g_uvws.inputs["Curve"])
    ng.links.new(circle.outputs["Curve"], g_uvws.inputs["Profile Curve"])
    ng.links.new(g_uvws.outputs["Curve"], c2m.inputs["Curve"])
    ng.links.new(g_uvws.outputs["Profile Curve"], c2m.inputs["Profile Curve"])
    ng.links.new(gi.outputs["Radius"], c2m.inputs["Scale"])
    ng.links.new(c2m.outputs["Mesh"], go.inputs["Mesh"])
    ng.links.new(cap_tan.outputs["Tangent"], go.inputs["Tangent"])
    ng.links.new(cap_tan.outputs["Geometry"], go.inputs["Curve"])
    ng.links.new(g_uvws.outputs["uvWS"], go.inputs["uvWS"])
    return ng


def build_ng_wood_surface():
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


# ---------------------------------------------------------------------------
# THE 4 CONVERGED CORE NODE GROUPS (Internally Sub-Grouped like PCG-Buildings):
#   1-2. Curve to Mesh  (ONLY Radial Segments exposed)
#   3.   Mesh to Volume (ONLY Crown Start, Crown End, Smooth Iterations exposed)
#   4.   Volume to Mesh (Volume Shrink, Density, Align Normal/Tangent, Smooth Normal)
# ---------------------------------------------------------------------------

def build_ng_curve_to_mesh(ng_handle_r, ng_uvws, ng_mix_poly):
    ng_sweep = build_ng_sweep_curve_uvws(ng_uvws)
    ng_surf = build_ng_wood_surface()

    ng = bpy.data.node_groups.new("Curve to Mesh", "GeometryNodeTree")
    ng.interface.new_socket("Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_rad = ng.interface.new_socket("Radial Segments", in_out="INPUT", socket_type="NodeSocketInt")
    s_rad.default_value = 8; s_rad.min_value = 3; s_rad.max_value = 24
    ng.interface.new_socket("Material", in_out="INPUT", socket_type="NodeSocketMaterial")

    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Tangent", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Curve", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-780, 0)
    g_rad = add_group_node(ng, ng_handle_r, "手柄半径提取", (-480, 120), COL_DATA)
    g_poly = add_group_node(ng, ng_mix_poly, "折线度混合", (-180, 120), COL_POLICY)
    g_sweep = add_group_node(ng, ng_sweep, "扫掠成网", (120, 80), COL_FIXED)
    g_surf = add_group_node(ng, ng_surf, "表面属性与材质", (420, 80), COL_DETAIL)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (720, 0)

    ng.links.new(gi.outputs["Curve"], g_rad.inputs["Curve"])
    ng.links.new(g_rad.outputs["Curve"], g_poly.inputs["Curve"])
    ng.links.new(g_poly.outputs["Curve"], g_sweep.inputs["Curve"])
    ng.links.new(g_rad.outputs["Radius"], g_sweep.inputs["Radius"])
    ng.links.new(gi.outputs["Radial Segments"], g_sweep.inputs["Radial Segments"])
    ng.links.new(g_sweep.outputs["Mesh"], g_surf.inputs["Mesh"])
    ng.links.new(g_sweep.outputs["uvWS"], g_surf.inputs["uvWS"])
    ng.links.new(g_poly.outputs["Angularity"], g_surf.inputs["Angularity"])
    ng.links.new(gi.outputs["Material"], g_surf.inputs["Material"])
    ng.links.new(g_surf.outputs["Geometry"], go.inputs["Geometry"])
    ng.links.new(g_sweep.outputs["Tangent"], go.inputs["Tangent"])
    ng.links.new(g_sweep.outputs["Curve"], go.inputs["Curve"])
    return ng


def build_ng_tree_sdf_and_grid(voxel=0.12):
    ng = bpy.data.node_groups.new("域 · 整树体素点阵与SDF", "GeometryNodeTree")
    ng.interface.new_socket("Volume Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Tree SDF", in_out="OUTPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Grid Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-560, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (520, 0)

    m2sdf = ng.nodes.new("GeometryNodeMeshToSDFGrid"); m2sdf.location = (-160, 180)
    m2sdf.inputs["Voxel Size"].default_value = voxel; m2sdf.inputs["Band Width"].default_value = 4

    m2v = ng.nodes.new("GeometryNodeMeshToVolume"); m2v.location = (-160, -100)
    m2v.inputs["Resolution Mode"].default_value = "Size"
    m2v.inputs["Voxel Size"].default_value = voxel
    m2v.inputs["Density"].default_value = 1.0
    m2v.inputs["Interior Band Width"].default_value = 5.0

    dpv = ng.nodes.new("GeometryNodeDistributePointsInVolume"); dpv.location = (180, -100)
    dpv.inputs["Mode"].default_value = "Grid"
    dpv.inputs["Spacing"].default_value = (voxel, voxel, voxel)

    ng.links.new(gi.outputs["Volume Mesh"], m2sdf.inputs["Mesh"])
    ng.links.new(gi.outputs["Volume Mesh"], m2v.inputs["Mesh"])
    ng.links.new(m2v.outputs["Volume"], dpv.inputs["Volume"])
    ng.links.new(m2sdf.outputs["SDF Grid"], go.inputs["Tree SDF"])
    ng.links.new(dpv.outputs["Points"], go.inputs["Grid Points"])
    return ng


def build_ng_sample_branch_crown(voxel=0.12):
    ng = bpy.data.node_groups.new("域 · 树枝冠段采样", "GeometryNodeTree")
    ng.interface.new_socket("Branch Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Crown Start", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Crown End", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Branch Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branch ID", in_out="OUTPUT", socket_type="NodeSocketInt")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-660, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (540, 0)

    idx_c = ng.nodes.new("GeometryNodeInputIndex"); idx_c.location = (-660, -180)
    cap_bid = ng.nodes.new("GeometryNodeCaptureAttribute"); cap_bid.location = (-360, 60)
    cap_bid.domain = "CURVE"; cap_bid.capture_items.new("INT", name="branch_id")
    trim_b = ng.nodes.new("GeometryNodeTrimCurve"); trim_b.location = (-80, 60); trim_b.mode = "FACTOR"
    c2p = ng.nodes.new("GeometryNodeCurveToPoints"); c2p.location = (220, 60); c2p.mode = "LENGTH"
    c2p.inputs["Length"].default_value = voxel * 0.8

    ng.links.new(gi.outputs["Branch Curve"], cap_bid.inputs["Geometry"])
    ng.links.new(idx_c.outputs["Index"], cap_bid.inputs["branch_id"])
    ng.links.new(cap_bid.outputs["Geometry"], trim_b.inputs["Curve"])
    ng.links.new(gi.outputs["Crown Start"], trim_b.inputs["Start"])
    ng.links.new(gi.outputs["Crown End"], trim_b.inputs["End"])
    ng.links.new(trim_b.outputs["Curve"], c2p.inputs["Curve"])
    ng.links.new(c2p.outputs["Points"], go.inputs["Branch Points"])
    ng.links.new(cap_bid.outputs["branch_id"], go.inputs["Branch ID"])
    return ng


def build_ng_voronoi_partition(max_reach=0.90):
    ng = bpy.data.node_groups.new("域 · 曲线Voronoi归属与裁剪", "GeometryNodeTree")
    ng.interface.new_socket("Grid Points", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branch Points", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branch ID", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Partitioned Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-680, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (620, 0)

    sn = ng.nodes.new("GeometryNodeSampleNearest"); sn.location = (-360, -80); sn.domain = "POINT"
    si = ng.nodes.new("GeometryNodeSampleIndex"); si.location = (-120, -80); si.data_type = "INT"; si.domain = "POINT"
    sna_vid = ng.nodes.new("GeometryNodeStoreNamedAttribute"); sna_vid.location = (120, 100)
    sna_vid.domain = "POINT"; sna_vid.data_type = "INT"; sna_vid.inputs["Name"].default_value = "voronoi_branch_id"

    prox = ng.nodes.new("GeometryNodeProximity"); prox.location = (-120, -280); prox.target_element = "POINTS"
    cmp_far = ng.nodes.new("FunctionNodeCompare"); cmp_far.location = (120, -240); cmp_far.data_type = "FLOAT"; cmp_far.operation = "GREATER_THAN"
    cmp_far.inputs["B"].default_value = max_reach
    del_far = ng.nodes.new("GeometryNodeDeleteGeometry"); del_far.location = (380, 60); del_far.domain = "POINT"

    ng.links.new(gi.outputs["Branch Points"], sn.inputs["Geometry"])
    ng.links.new(gi.outputs["Branch Points"], si.inputs["Geometry"])
    ng.links.new(gi.outputs["Branch ID"], si.inputs["Value"])
    ng.links.new(sn.outputs["Index"], si.inputs["Index"])
    ng.links.new(gi.outputs["Grid Points"], sna_vid.inputs["Geometry"])
    ng.links.new(si.outputs["Value"], sna_vid.inputs["Value"])
    ng.links.new(gi.outputs["Branch Points"], prox.inputs["Geometry"])
    ng.links.new(prox.outputs["Distance"], cmp_far.inputs["A"])
    ng.links.new(sna_vid.outputs["Geometry"], del_far.inputs["Geometry"])
    ng.links.new(cmp_far.outputs["Result"], del_far.inputs["Selection"])
    ng.links.new(del_far.outputs["Geometry"], go.inputs["Partitioned Points"])
    return ng


def build_ng_rebuild_branch_sdf(voxel=0.12, cluster_gap=0.02):
    ng = bpy.data.node_groups.new("域 · 单枝SDF叶簇域重建", "GeometryNodeTree")
    ng.interface.new_socket("Partitioned Points", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Tree SDF", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Branch Index", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Smooth Iterations", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Domain Instance", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-960, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (960, 0)

    na_vid = ng.nodes.new("GeometryNodeInputNamedAttribute"); na_vid.location = (-960, -240)
    na_vid.data_type = "INT"; na_vid.inputs["Name"].default_value = "voronoi_branch_id"
    cmp_eq = ng.nodes.new("FunctionNodeCompare"); cmp_eq.location = (-700, -140); cmp_eq.data_type = "INT"; cmp_eq.operation = "EQUAL"
    sep_pts = ng.nodes.new("GeometryNodeSeparateGeometry"); sep_pts.location = (-460, 80); sep_pts.domain = "POINT"

    p2sdf = ng.nodes.new("GeometryNodePointsToSDFGrid"); p2sdf.location = (-220, 120)
    p2sdf.inputs["Radius"].default_value = voxel * 1.28; p2sdf.inputs["Voxel Size"].default_value = voxel

    sdf_int = ng.nodes.new("GeometryNodeSDFGridBoolean"); sdf_int.location = (20, 140); sdf_int.operation = "INTERSECT"
    sdf_off = ng.nodes.new("GeometryNodeSDFGridOffset"); sdf_off.location = (220, 140)
    sdf_off.inputs["Distance"].default_value = cluster_gap
    sdf_mean = ng.nodes.new("GeometryNodeSDFGridMean"); sdf_mean.location = (400, 120); sdf_mean.inputs["Width"].default_value = 1

    g2m = ng.nodes.new("GeometryNodeGridToMesh"); g2m.location = (580, 120)
    g2m.inputs["Threshold"].default_value = 0.0; g2m.inputs["Adaptivity"].default_value = 0.08
    sh_sm = ng.nodes.new("GeometryNodeSetShadeSmooth"); sh_sm.location = (740, 160); sh_sm.inputs["Shade Smooth"].default_value = True
    sna_bid = ng.nodes.new("GeometryNodeStoreNamedAttribute"); sna_bid.location = (740, -20)
    sna_bid.domain = "POINT"; sna_bid.data_type = "INT"; sna_bid.inputs["Name"].default_value = "branch_id"
    g2i = ng.nodes.new("GeometryNodeGeometryToInstance"); g2i.location = (740, -220)

    ng.links.new(na_vid.outputs["Attribute"], cmp_eq.inputs["A"])
    ng.links.new(gi.outputs["Branch Index"], cmp_eq.inputs["B"])
    ng.links.new(gi.outputs["Partitioned Points"], sep_pts.inputs["Geometry"])
    ng.links.new(cmp_eq.outputs["Result"], sep_pts.inputs["Selection"])
    ng.links.new(sep_pts.outputs["Selection"], p2sdf.inputs["Points"])
    ng.links.new(p2sdf.outputs["SDF Grid"], sdf_int.inputs[1])
    ng.links.new(gi.outputs["Tree SDF"], sdf_int.inputs[1])
    ng.links.new(sdf_int.outputs["Grid"], sdf_off.inputs["Grid"])
    ng.links.new(sdf_off.outputs["Grid"], sdf_mean.inputs["Grid"])
    ng.links.new(gi.outputs["Smooth Iterations"], sdf_mean.inputs["Iterations"])
    ng.links.new(sdf_mean.outputs["Grid"], g2m.inputs["Grid"])
    ng.links.new(g2m.outputs["Mesh"], sh_sm.inputs["Geometry"])
    ng.links.new(sh_sm.outputs["Geometry"], sna_bid.inputs["Geometry"])
    ng.links.new(gi.outputs["Branch Index"], sna_bid.inputs["Value"])
    ng.links.new(sna_bid.outputs["Geometry"], g2i.inputs["Geometry"])
    ng.links.new(g2i.outputs["Instances"], go.inputs["Domain Instance"])
    return ng


def build_ng_mesh_to_volume():
    """Node Group 3: `Mesh to Volume` — Internally sub-grouped into 4 atomic blocks + For Each (CURVE)."""
    VOXEL, MAX_REACH, CLUSTER_GAP = 0.12, 0.90, 0.02
    ng_grid = build_ng_tree_sdf_and_grid(VOXEL)
    ng_br = build_ng_sample_branch_crown(VOXEL)
    ng_vor = build_ng_voronoi_partition(MAX_REACH)
    ng_sdf = build_ng_rebuild_branch_sdf(VOXEL, CLUSTER_GAP)

    ng = bpy.data.node_groups.new("Mesh to Volume", "GeometryNodeTree")
    ng.interface.new_socket("Volume Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branch Curve", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_cs = ng.interface.new_socket("Crown Start", in_out="INPUT", socket_type="NodeSocketFloat")
    s_cs.default_value = 0.20; s_cs.min_value = 0.0; s_cs.max_value = 0.95
    s_ce = ng.interface.new_socket("Crown End", in_out="INPUT", socket_type="NodeSocketFloat")
    s_ce.default_value = 1.00; s_ce.min_value = 0.05; s_ce.max_value = 1.0
    s_sm = ng.interface.new_socket("Smooth Iterations", in_out="INPUT", socket_type="NodeSocketInt")
    s_sm.default_value = 2; s_sm.min_value = 0; s_sm.max_value = 8
    ng.interface.new_socket("Cluster Volumes", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-960, 0)
    g_grid = add_group_node(ng, ng_grid, "整树体素点阵与SDF", (-620, 180), COL_DATA)
    g_br = add_group_node(ng, ng_br, "树枝冠段采样", (-620, -140), COL_POLICY)
    g_vor = add_group_node(ng, ng_vor, "曲线Voronoi归属与裁剪", (-280, 20), COL_POLICY)

    fi = ng.nodes.new("GeometryNodeForeachGeometryElementInput"); fi.location = (60, -120)
    g_sdf = add_group_node(ng, ng_sdf, "单枝SDF叶簇域重建", (360, 60), COL_FIXED)
    fo = ng.nodes.new("GeometryNodeForeachGeometryElementOutput"); fo.location = (700, 20)
    fi.pair_with_output(fo); fo.domain = "CURVE"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (980, 20)

    ng.links.new(gi.outputs["Volume Mesh"], g_grid.inputs["Volume Mesh"])
    ng.links.new(gi.outputs["Branch Curve"], g_br.inputs["Branch Curve"])
    ng.links.new(gi.outputs["Crown Start"], g_br.inputs["Crown Start"])
    ng.links.new(gi.outputs["Crown End"], g_br.inputs["Crown End"])

    ng.links.new(g_grid.outputs["Grid Points"], g_vor.inputs["Grid Points"])
    ng.links.new(g_br.outputs["Branch Points"], g_vor.inputs["Branch Points"])
    ng.links.new(g_br.outputs["Branch ID"], g_vor.inputs["Branch ID"])

    ng.links.new(gi.outputs["Branch Curve"], fi.inputs["Geometry"])
    ng.links.new(g_vor.outputs["Partitioned Points"], g_sdf.inputs["Partitioned Points"])
    ng.links.new(g_grid.outputs["Tree SDF"], g_sdf.inputs["Tree SDF"])
    ng.links.new(fi.outputs["Index"], g_sdf.inputs["Branch Index"])
    ng.links.new(gi.outputs["Smooth Iterations"], g_sdf.inputs["Smooth Iterations"])
    ng.links.new(g_sdf.outputs["Domain Instance"], fo.inputs["Generation_0"])
    ng.links.new(fo.outputs["Generation_0"], go.inputs["Cluster Volumes"])
    return ng


def build_ng_prepare_cluster_domain():
    ng = bpy.data.node_groups.new("叶簇 · 单域法线与种子准备", "GeometryNodeTree")
    ng.interface.new_socket("Domain Instance", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branch Index", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Domain Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Seed", in_out="OUTPUT", socket_type="NodeSocketInt")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-620, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (540, 0)

    real_vol = ng.nodes.new("GeometryNodeRealizeInstances"); real_vol.location = (-360, 120)
    sh_sm = ng.nodes.new("GeometryNodeSetShadeSmooth"); sh_sm.location = (-120, 120); sh_sm.inputs["Shade Smooth"].default_value = True
    n_in = ng.nodes.new("GeometryNodeInputNormal"); n_in.location = (-120, -60)
    cap_n = ng.nodes.new("GeometryNodeCaptureAttribute"); cap_n.location = (180, 120)
    cap_n.domain = "POINT"; cap_n.capture_items.new("VECTOR", name="LocalNormal")

    m_seed = ng.nodes.new("ShaderNodeMath"); m_seed.location = (180, -160); m_seed.operation = "MULTIPLY_ADD"
    m_seed.inputs[1].default_value = 31.0; m_seed.inputs[2].default_value = 11.0

    ng.links.new(gi.outputs["Domain Instance"], real_vol.inputs["Geometry"])
    ng.links.new(real_vol.outputs["Geometry"], sh_sm.inputs["Geometry"])
    ng.links.new(sh_sm.outputs["Geometry"], cap_n.inputs["Geometry"])
    ng.links.new(n_in.outputs["Normal"], cap_n.inputs["LocalNormal"])
    ng.links.new(gi.outputs["Branch Index"], m_seed.inputs[0])
    ng.links.new(cap_n.outputs["Geometry"], go.inputs["Domain Mesh"])
    ng.links.new(cap_n.outputs["LocalNormal"], go.inputs["LocalNormal"])
    ng.links.new(m_seed.outputs["Value"], go.inputs["Seed"])
    return ng


def build_ng_shrink_domain_normal():
    """Safe inward normal contraction: P' = P - min(Volume Shrink, max(0, 0.65 * dot(P - Centroid, LocalNormal))) * LocalNormal."""
    ng = bpy.data.node_groups.new("叶簇 · 安全法向内缩", "GeometryNodeTree")
    ng.interface.new_socket("Domain Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Volume Shrink", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Shrunk Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-980, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (960, 0)

    pos_v = ng.nodes.new("GeometryNodeInputPosition"); pos_v.location = (-980, -220)
    stat_c = ng.nodes.new("GeometryNodeAttributeStatistic"); stat_c.location = (-700, -140)
    stat_c.data_type = "FLOAT_VECTOR"; stat_c.domain = "POINT"
    v_sub = ng.nodes.new("ShaderNodeVectorMath"); v_sub.location = (-460, -180); v_sub.operation = "SUBTRACT"
    v_dot = ng.nodes.new("ShaderNodeVectorMath"); v_dot.location = (-260, -180); v_dot.operation = "DOT_PRODUCT"
    m_cap = ng.nodes.new("ShaderNodeMath"); m_cap.location = (-60, -160); m_cap.operation = "MULTIPLY"; m_cap.inputs[1].default_value = 0.65
    m_pos = ng.nodes.new("ShaderNodeMath"); m_pos.location = (120, -160); m_pos.operation = "MAXIMUM"; m_pos.inputs[1].default_value = 0.0
    m_min = ng.nodes.new("ShaderNodeMath"); m_min.location = (300, -120); m_min.operation = "MINIMUM"
    m_neg = ng.nodes.new("ShaderNodeMath"); m_neg.location = (480, -120); m_neg.operation = "MULTIPLY"; m_neg.inputs[1].default_value = -1.0
    v_off = ng.nodes.new("ShaderNodeVectorMath"); v_off.location = (640, -120); v_off.operation = "SCALE"
    set_pos = ng.nodes.new("GeometryNodeSetPosition"); set_pos.location = (780, 80)

    stat_attr_in = [s for s in stat_c.inputs if s.name == "Attribute" and s.enabled][0]
    stat_mean_out = [s for s in stat_c.outputs if s.name == "Mean" and s.enabled][0]

    ng.links.new(gi.outputs["Domain Mesh"], stat_c.inputs["Geometry"])
    ng.links.new(pos_v.outputs["Position"], stat_attr_in)
    ng.links.new(pos_v.outputs["Position"], v_sub.inputs[0])
    ng.links.new(stat_mean_out, v_sub.inputs[1])
    ng.links.new(v_sub.outputs["Vector"], v_dot.inputs[0])
    ng.links.new(gi.outputs["LocalNormal"], v_dot.inputs[1])
    ng.links.new(v_dot.outputs["Value"], m_cap.inputs[0])
    ng.links.new(m_cap.outputs["Value"], m_pos.inputs[0])
    ng.links.new(gi.outputs["Volume Shrink"], m_min.inputs[0])
    ng.links.new(m_pos.outputs["Value"], m_min.inputs[1])
    ng.links.new(m_min.outputs["Value"], m_neg.inputs[0])
    ng.links.new(gi.outputs["LocalNormal"], v_off.inputs[0])
    ng.links.new(m_neg.outputs["Value"], v_off.inputs["Scale"])
    ng.links.new(gi.outputs["Domain Mesh"], set_pos.inputs["Geometry"])
    ng.links.new(v_off.outputs["Vector"], set_pos.inputs["Offset"])
    ng.links.new(set_pos.outputs["Geometry"], go.inputs["Shrunk Mesh"])
    return ng


def build_ng_scatter_hollow_shell():
    """Distribute points on the normal-shrunk cluster shell (R^2 surface density) + subtle inward jitter.

    Avoids R^3 volume starvation on narrow conifer spire domains and eliminates per-branch voxel drop-out,
    while preserving genuine hollow-shell depth (0..0.14 m inward along -Normal).
    """
    ng = bpy.data.node_groups.new("叶簇 · 空心壳层散点", "GeometryNodeTree")
    ng.interface.new_socket("Shrunk Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-660, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (620, 0)

    dpf = ng.nodes.new("GeometryNodeDistributePointsOnFaces"); dpf.location = (-300, 120)
    dpf.distribute_method = "RANDOM"

    idx = ng.nodes.new("GeometryNodeInputIndex"); idx.location = (-300, -180)
    rv_d = ng.nodes.new("FunctionNodeRandomValue"); rv_d.location = (-60, -140); rv_d.data_type = "FLOAT"
    rv_d.inputs["Min"].default_value = -0.14; rv_d.inputs["Max"].default_value = 0.0
    v_off = ng.nodes.new("ShaderNodeVectorMath"); v_off.location = (160, -80); v_off.operation = "SCALE"
    set_p = ng.nodes.new("GeometryNodeSetPosition"); set_p.location = (380, 100)

    ng.links.new(gi.outputs["Shrunk Mesh"], dpf.inputs["Mesh"])
    ng.links.new(gi.outputs["Density"], dpf.inputs["Density"])
    ng.links.new(gi.outputs["Seed"], dpf.inputs["Seed"])

    ng.links.new(idx.outputs["Index"], rv_d.inputs["ID"])
    ng.links.new(gi.outputs["Seed"], rv_d.inputs["Seed"])
    ng.links.new(dpf.outputs["Normal"], v_off.inputs[0])
    ng.links.new(rv_d.outputs["Value"], v_off.inputs["Scale"])

    ng.links.new(dpf.outputs["Points"], set_p.inputs["Geometry"])
    ng.links.new(v_off.outputs["Vector"], set_p.inputs["Offset"])
    ng.links.new(set_p.outputs["Geometry"], go.inputs["Points"])
    return ng


def build_ng_leaf_align_and_scale():
    ng = bpy.data.node_groups.new("叶簇 · 双轴对齐与随机缩放", "GeometryNodeTree")
    ng.interface.new_socket("Domain Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Branch Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branch Tangent", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Align to Normal", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Align to Tangent", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Seed", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Rotation", in_out="OUTPUT", socket_type="NodeSocketRotation")
    ng.interface.new_socket("Scale", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-700, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (620, 0)

    # Flip-free 3D basis:
    #   1) Yaw X -> Branch Tangent around Z (keeps Z upright on all 360 deg, zero flip on -X side!)
    #   2) Pitch X -> Branch Tangent around Y (preserves true 3D drooping pitch of conifer branches!)
    #   3) Tilt Z -> LocalNormal (AUTO) for soft organic outward crown fullness.
    sns_n = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_n.location = (-400, 200); sns_n.data_type = "FLOAT_VECTOR"
    sns_t = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_t.location = (-400, -20); sns_t.data_type = "FLOAT_VECTOR"
    ar_ty = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_ty.location = (-120, 120); ar_ty.axis = "X"; ar_ty.pivot_axis = "Z"
    ar_tp = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_tp.location = (120, 120); ar_tp.axis = "X"; ar_tp.pivot_axis = "Y"
    ar_n = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_n.location = (360, 160); ar_n.axis = "Z"; ar_n.pivot_axis = "AUTO"

    idx = ng.nodes.new("GeometryNodeInputIndex"); idx.location = (-360, -260)
    rv_sc = ng.nodes.new("FunctionNodeRandomValue"); rv_sc.location = (20, -220); rv_sc.data_type = "FLOAT"
    rv_sc.inputs["Min"].default_value = 0.78; rv_sc.inputs["Max"].default_value = 1.22
    v_sc = ng.nodes.new("ShaderNodeVectorMath"); v_sc.location = (360, -180); v_sc.operation = "SCALE"

    ng.links.new(gi.outputs["Domain Mesh"], sns_n.inputs["Mesh"])
    ng.links.new(gi.outputs["LocalNormal"], sns_n.inputs["Value"])
    ng.links.new(gi.outputs["Branch Mesh"], sns_t.inputs["Mesh"])
    ng.links.new(gi.outputs["Branch Tangent"], sns_t.inputs["Value"])
    ng.links.new(sns_t.outputs["Value"], ar_ty.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Tangent"], ar_ty.inputs["Factor"])
    ng.links.new(ar_ty.outputs["Rotation"], ar_tp.inputs["Rotation"])
    ng.links.new(sns_t.outputs["Value"], ar_tp.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Tangent"], ar_tp.inputs["Factor"])
    ng.links.new(ar_tp.outputs["Rotation"], ar_n.inputs["Rotation"])
    ng.links.new(sns_n.outputs["Value"], ar_n.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Normal"], ar_n.inputs["Factor"])

    ng.links.new(idx.outputs["Index"], rv_sc.inputs["ID"])
    ng.links.new(gi.outputs["Seed"], rv_sc.inputs["Seed"])
    ng.links.new(gi.outputs["Object Scale"], v_sc.inputs[0])
    ng.links.new(rv_sc.outputs["Value"], v_sc.inputs["Scale"])

    ng.links.new(ar_n.outputs["Rotation"], go.inputs["Rotation"])
    ng.links.new(v_sc.outputs["Vector"], go.inputs["Scale"])
    return ng


def build_ng_instance_and_smooth_normal():
    ng = bpy.data.node_groups.new("叶簇 · 实例化与逐域平滑法线", "GeometryNodeTree")
    ng.interface.new_socket("Points", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Instance", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Rotation", in_out="INPUT", socket_type="NodeSocketRotation")
    ng.interface.new_socket("Scale", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Domain Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Smooth Normal", in_out="INPUT", socket_type="NodeSocketBool")
    ng.interface.new_socket("Foliage", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-700, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (680, 0)

    iop = ng.nodes.new("GeometryNodeInstanceOnPoints"); iop.location = (-360, 120)
    real_leaves = ng.nodes.new("GeometryNodeRealizeInstances"); real_leaves.location = (-100, 180)
    sns_sn = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_sn.location = (-100, -100); sns_sn.data_type = "FLOAT_VECTOR"
    sna_sn = ng.nodes.new("GeometryNodeStoreNamedAttribute"); sna_sn.location = (180, 140)
    sna_sn.domain = "POINT"; sna_sn.data_type = "FLOAT_VECTOR"; sna_sn.inputs["Name"].default_value = "pcgp_leaf_normal"
    sw_sn = ng.nodes.new("GeometryNodeSwitch"); sw_sn.location = (440, 40); sw_sn.input_type = "GEOMETRY"

    ng.links.new(gi.outputs["Points"], iop.inputs["Points"])
    ng.links.new(gi.outputs["Instance"], iop.inputs["Instance"])
    ng.links.new(gi.outputs["Rotation"], iop.inputs["Rotation"])
    ng.links.new(gi.outputs["Scale"], iop.inputs["Scale"])
    ng.links.new(iop.outputs["Instances"], real_leaves.inputs["Geometry"])
    ng.links.new(gi.outputs["Domain Mesh"], sns_sn.inputs["Mesh"])
    ng.links.new(gi.outputs["LocalNormal"], sns_sn.inputs["Value"])
    ng.links.new(real_leaves.outputs["Geometry"], sna_sn.inputs["Geometry"])
    ng.links.new(sns_sn.outputs["Value"], sna_sn.inputs["Value"])
    ng.links.new(gi.outputs["Smooth Normal"], sw_sn.inputs["Switch"])
    ng.links.new(iop.outputs["Instances"], sw_sn.inputs["False"])
    ng.links.new(sna_sn.outputs["Geometry"], sw_sn.inputs["True"])
    ng.links.new(sw_sn.outputs["Output"], go.inputs["Foliage"])
    return ng


def build_ng_volume_to_mesh():
    """Node Group 4: `Volume to Mesh` — Internally sub-grouped into 5 clean blocks inside For Each (INSTANCE)."""
    ng_prep = build_ng_prepare_cluster_domain()
    ng_shrink = build_ng_shrink_domain_normal()
    ng_scatter = build_ng_scatter_hollow_shell()
    ng_xform = build_ng_leaf_align_and_scale()
    ng_inst = build_ng_instance_and_smooth_normal()

    ng = bpy.data.node_groups.new("Volume to Mesh", "GeometryNodeTree")
    ng.interface.new_socket("Cluster Volumes", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Instance", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_isc = ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    s_isc.default_value = (1.0, 1.0, 1.0)
    ng.interface.new_socket("Branch Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branch Tangent", in_out="INPUT", socket_type="NodeSocketVector")
    s_sh = ng.interface.new_socket("Volume Shrink", in_out="INPUT", socket_type="NodeSocketFloat")
    s_sh.subtype = "DISTANCE"; s_sh.default_value = 0.14; s_sh.min_value = 0.0; s_sh.max_value = 1.0
    s_den = ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat"); s_den.default_value = 20.0; s_den.min_value = 0.0; s_den.max_value = 200.0
    s_an = ng.interface.new_socket("Align to Normal", in_out="INPUT", socket_type="NodeSocketFloat"); s_an.default_value = 0.80; s_an.min_value = 0.0; s_an.max_value = 1.0
    s_at = ng.interface.new_socket("Align to Tangent", in_out="INPUT", socket_type="NodeSocketFloat"); s_at.default_value = 0.35; s_at.min_value = 0.0; s_at.max_value = 1.0
    s_sn = ng.interface.new_socket("Smooth Normal", in_out="INPUT", socket_type="NodeSocketBool"); s_sn.default_value = True
    ng.interface.new_socket("Foliage", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1180, 0)
    fi = ng.nodes.new("GeometryNodeForeachGeometryElementInput"); fi.location = (-880, 120)
    g_prep = add_group_node(ng, ng_prep, "单域法线与种子准备", (-580, 140), COL_DATA)
    g_shrink = add_group_node(ng, ng_shrink, "安全法向内缩", (-260, 220), COL_POLICY)
    g_scat = add_group_node(ng, ng_scatter, "空心壳层散点", (60, 220), COL_FIXED)
    g_xf = add_group_node(ng, ng_xform, "双轴对齐与随机缩放", (60, -80), COL_POLICY)
    g_inst = add_group_node(ng, ng_inst, "实例化与逐域平滑法线", (400, 100), COL_DETAIL)
    fo = ng.nodes.new("GeometryNodeForeachGeometryElementOutput"); fo.location = (740, 100)
    fi.pair_with_output(fo); fo.domain = "INSTANCE"
    go = ng.nodes.new("NodeGroupOutput"); go.location = (1020, 100)

    ng.links.new(gi.outputs["Cluster Volumes"], fi.inputs["Geometry"])
    ng.links.new(fi.outputs["Element"], g_prep.inputs["Domain Instance"])
    ng.links.new(fi.outputs["Index"], g_prep.inputs["Branch Index"])

    ng.links.new(g_prep.outputs["Domain Mesh"], g_shrink.inputs["Domain Mesh"])
    ng.links.new(g_prep.outputs["LocalNormal"], g_shrink.inputs["LocalNormal"])
    ng.links.new(gi.outputs["Volume Shrink"], g_shrink.inputs["Volume Shrink"])

    ng.links.new(g_shrink.outputs["Shrunk Mesh"], g_scat.inputs["Shrunk Mesh"])
    ng.links.new(gi.outputs["Density"], g_scat.inputs["Density"])
    ng.links.new(g_prep.outputs["Seed"], g_scat.inputs["Seed"])

    ng.links.new(g_prep.outputs["Domain Mesh"], g_xf.inputs["Domain Mesh"])
    ng.links.new(g_prep.outputs["LocalNormal"], g_xf.inputs["LocalNormal"])
    ng.links.new(gi.outputs["Branch Mesh"], g_xf.inputs["Branch Mesh"])
    ng.links.new(gi.outputs["Branch Tangent"], g_xf.inputs["Branch Tangent"])
    ng.links.new(gi.outputs["Object Scale"], g_xf.inputs["Object Scale"])
    ng.links.new(gi.outputs["Align to Normal"], g_xf.inputs["Align to Normal"])
    ng.links.new(gi.outputs["Align to Tangent"], g_xf.inputs["Align to Tangent"])
    ng.links.new(g_prep.outputs["Seed"], g_xf.inputs["Seed"])

    ng.links.new(g_scat.outputs["Points"], g_inst.inputs["Points"])
    ng.links.new(gi.outputs["Instance"], g_inst.inputs["Instance"])
    ng.links.new(g_xf.outputs["Rotation"], g_inst.inputs["Rotation"])
    ng.links.new(g_xf.outputs["Scale"], g_inst.inputs["Scale"])
    ng.links.new(g_prep.outputs["Domain Mesh"], g_inst.inputs["Domain Mesh"])
    ng.links.new(g_prep.outputs["LocalNormal"], g_inst.inputs["LocalNormal"])
    ng.links.new(gi.outputs["Smooth Normal"], g_inst.inputs["Smooth Normal"])

    ng.links.new(g_inst.outputs["Foliage"], fo.inputs["Generation_0"])
    ng.links.new(fo.outputs["Generation_0"], go.inputs["Foliage"])
    return ng


# ---------------------------------------------------------------------------
# OPTIONAL 5TH STANDALONE NODE GROUP: `Surface to Mesh`
#   Supplemental surface-scatter foliage (e.g., conical pine apex patch where
#   no real branches exist, without polluting the branch skeleton!).
#   Internally sub-grouped into 4 `表面 ·` blocks, 0 Frames, 4-color roles.
# ---------------------------------------------------------------------------

def build_ng_surface_normal_and_slope():
    """Smooth-shade surface, capture outward LocalNormal, and derive steepest-descent Slope Tangent:
      T_slope = Normalize(D - (D . N) * N), where D = (0, 0, -1).
    On a cone, T_slope automatically points outward & downward along the exact cone generatrix!
    """
    ng = bpy.data.node_groups.new("表面 · 法线与坡向切线", "GeometryNodeTree")
    ng.interface.new_socket("Surface Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Surface Mesh", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="OUTPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Slope Tangent", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-780, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (760, 0)

    sh_sm = ng.nodes.new("GeometryNodeSetShadeSmooth"); sh_sm.location = (-480, 140); sh_sm.inputs["Shade Smooth"].default_value = True
    n_in = ng.nodes.new("GeometryNodeInputNormal"); n_in.location = (-760, -180)
    v_down = ng.nodes.new("FunctionNodeInputVector"); v_down.location = (-760, -320); v_down.vector = (0.0, 0.0, -1.0)
    v_dot = ng.nodes.new("ShaderNodeVectorMath"); v_dot.location = (-480, -220); v_dot.operation = "DOT_PRODUCT"
    v_proj = ng.nodes.new("ShaderNodeVectorMath"); v_proj.location = (-260, -220); v_proj.operation = "SCALE"
    v_sub = ng.nodes.new("ShaderNodeVectorMath"); v_sub.location = (-40, -220); v_sub.operation = "SUBTRACT"
    v_norm = ng.nodes.new("ShaderNodeVectorMath"); v_norm.location = (180, -220); v_norm.operation = "NORMALIZE"

    cap = ng.nodes.new("GeometryNodeCaptureAttribute"); cap.location = (440, 80)
    cap.domain = "POINT"
    cap.capture_items.new("VECTOR", name="LocalNormal")
    cap.capture_items.new("VECTOR", name="SlopeTangent")

    ng.links.new(gi.outputs["Surface Mesh"], sh_sm.inputs["Geometry"])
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
    ng.links.new(cap.outputs["Geometry"], go.inputs["Surface Mesh"])
    ng.links.new(cap.outputs["LocalNormal"], go.inputs["LocalNormal"])
    ng.links.new(cap.outputs["SlopeTangent"], go.inputs["Slope Tangent"])
    return ng


def build_ng_surface_poisson_scatter():
    """Poisson-disk surface scatter with Density-coupled Distance Min = 0.65 / sqrt(max(0.1, Density))."""
    ng = bpy.data.node_groups.new("表面 · 均匀布点", "GeometryNodeTree")
    ng.interface.new_socket("Surface Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Points", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-720, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (520, 0)

    m_max = ng.nodes.new("ShaderNodeMath"); m_max.location = (-440, -140); m_max.operation = "MAXIMUM"; m_max.inputs[1].default_value = 0.1
    m_sq = ng.nodes.new("ShaderNodeMath"); m_sq.location = (-240, -140); m_sq.operation = "SQRT"
    m_div = ng.nodes.new("ShaderNodeMath"); m_div.location = (-40, -140); m_div.operation = "DIVIDE"; m_div.inputs[0].default_value = 0.65

    dpf = ng.nodes.new("GeometryNodeDistributePointsOnFaces"); dpf.location = (200, 60)
    dpf.distribute_method = "POISSON"
    dpf.inputs["Seed"].default_value = 23

    ng.links.new(gi.outputs["Density"], m_max.inputs[0])
    ng.links.new(m_max.outputs["Value"], m_sq.inputs[0])
    ng.links.new(m_sq.outputs["Value"], m_div.inputs[1])
    ng.links.new(gi.outputs["Surface Mesh"], dpf.inputs["Mesh"])
    ng.links.new(m_div.outputs["Value"], dpf.inputs["Distance Min"])
    ng.links.new(gi.outputs["Density"], dpf.inputs["Density Max"])
    ng.links.new(dpf.outputs["Points"], go.inputs["Points"])
    return ng


def build_ng_surface_align_and_scale():
    """Flip-free 3D slope alignment (Yaw Z -> Pitch Y -> Normal AUTO) + real Object Scale inheritance."""
    ng = bpy.data.node_groups.new("表面 · 坡向对齐与缩放", "GeometryNodeTree")
    ng.interface.new_socket("Surface Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("LocalNormal", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Slope Tangent", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    ng.interface.new_socket("Align to Normal", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Align to Tangent", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.interface.new_socket("Rotation", in_out="OUTPUT", socket_type="NodeSocketRotation")
    ng.interface.new_socket("Scale", in_out="OUTPUT", socket_type="NodeSocketVector")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-740, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (660, 0)

    sns_n = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_n.location = (-400, 200); sns_n.data_type = "FLOAT_VECTOR"
    sns_t = ng.nodes.new("GeometryNodeSampleNearestSurface"); sns_t.location = (-400, -20); sns_t.data_type = "FLOAT_VECTOR"
    ar_ty = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_ty.location = (-120, 120); ar_ty.axis = "X"; ar_ty.pivot_axis = "Z"
    ar_tp = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_tp.location = (120, 120); ar_tp.axis = "X"; ar_tp.pivot_axis = "Y"
    ar_n = ng.nodes.new("FunctionNodeAlignRotationToVector"); ar_n.location = (360, 160); ar_n.axis = "Z"; ar_n.pivot_axis = "AUTO"

    idx = ng.nodes.new("GeometryNodeInputIndex"); idx.location = (-360, -260)
    rv_sc = ng.nodes.new("FunctionNodeRandomValue"); rv_sc.location = (20, -220); rv_sc.data_type = "FLOAT"
    rv_sc.inputs["Min"].default_value = 0.80; rv_sc.inputs["Max"].default_value = 1.15; rv_sc.inputs["Seed"].default_value = 29
    v_sc = ng.nodes.new("ShaderNodeVectorMath"); v_sc.location = (360, -180); v_sc.operation = "SCALE"

    ng.links.new(gi.outputs["Surface Mesh"], sns_n.inputs["Mesh"])
    ng.links.new(gi.outputs["LocalNormal"], sns_n.inputs["Value"])
    ng.links.new(gi.outputs["Surface Mesh"], sns_t.inputs["Mesh"])
    ng.links.new(gi.outputs["Slope Tangent"], sns_t.inputs["Value"])
    ng.links.new(sns_t.outputs["Value"], ar_ty.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Tangent"], ar_ty.inputs["Factor"])
    ng.links.new(ar_ty.outputs["Rotation"], ar_tp.inputs["Rotation"])
    ng.links.new(sns_t.outputs["Value"], ar_tp.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Tangent"], ar_tp.inputs["Factor"])
    ng.links.new(ar_tp.outputs["Rotation"], ar_n.inputs["Rotation"])
    ng.links.new(sns_n.outputs["Value"], ar_n.inputs["Vector"])
    ng.links.new(gi.outputs["Align to Normal"], ar_n.inputs["Factor"])

    ng.links.new(idx.outputs["Index"], rv_sc.inputs["ID"])
    ng.links.new(gi.outputs["Object Scale"], v_sc.inputs[0])
    ng.links.new(rv_sc.outputs["Value"], v_sc.inputs["Scale"])
    ng.links.new(ar_n.outputs["Rotation"], go.inputs["Rotation"])
    ng.links.new(v_sc.outputs["Vector"], go.inputs["Scale"])
    return ng


def build_ng_surface_to_mesh(ng_inst_sn):
    """Standalone Node Group 5: `Surface to Mesh` — Direct surface-patch foliage scatter & smooth normal.

    Can be used independently or wired as an optional supplemental patch (e.g. conical apex on conifers)
    without adding fake branches to the branch skeleton.
    """
    ng_prep = build_ng_surface_normal_and_slope()
    ng_scat = build_ng_surface_poisson_scatter()
    ng_xf = build_ng_surface_align_and_scale()

    ng = bpy.data.node_groups.new("Surface to Mesh", "GeometryNodeTree")
    ng.interface.new_socket("Surface Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Instance", in_out="INPUT", socket_type="NodeSocketGeometry")
    s_isc = ng.interface.new_socket("Object Scale", in_out="INPUT", socket_type="NodeSocketVector")
    s_isc.default_value = (1.0, 1.0, 1.0)
    s_den = ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat")
    s_den.default_value = 30.0; s_den.min_value = 0.0; s_den.max_value = 200.0
    s_an = ng.interface.new_socket("Align to Normal", in_out="INPUT", socket_type="NodeSocketFloat")
    s_an.default_value = 0.25; s_an.min_value = 0.0; s_an.max_value = 1.0
    s_at = ng.interface.new_socket("Align to Tangent", in_out="INPUT", socket_type="NodeSocketFloat")
    s_at.default_value = 0.90; s_at.min_value = 0.0; s_at.max_value = 1.0
    s_sn = ng.interface.new_socket("Smooth Normal", in_out="INPUT", socket_type="NodeSocketBool")
    s_sn.default_value = True
    ng.interface.new_socket("Foliage", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-960, 0)
    g_prep = add_group_node(ng, ng_prep, "法线与坡向切线", (-600, 140), COL_DATA)
    g_scat = add_group_node(ng, ng_scat, "均匀布点", (-240, 220), COL_FIXED)
    g_xf = add_group_node(ng, ng_xf, "坡向对齐与缩放", (-240, -100), COL_POLICY)
    g_inst = add_group_node(ng, ng_inst_sn, "实例化与平滑法线", (140, 80), COL_DETAIL)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (480, 80)

    ng.links.new(gi.outputs["Surface Mesh"], g_prep.inputs["Surface Mesh"])
    ng.links.new(g_prep.outputs["Surface Mesh"], g_scat.inputs["Surface Mesh"])
    ng.links.new(gi.outputs["Density"], g_scat.inputs["Density"])

    ng.links.new(g_prep.outputs["Surface Mesh"], g_xf.inputs["Surface Mesh"])
    ng.links.new(g_prep.outputs["LocalNormal"], g_xf.inputs["LocalNormal"])
    ng.links.new(g_prep.outputs["Slope Tangent"], g_xf.inputs["Slope Tangent"])
    ng.links.new(gi.outputs["Object Scale"], g_xf.inputs["Object Scale"])
    ng.links.new(gi.outputs["Align to Normal"], g_xf.inputs["Align to Normal"])
    ng.links.new(gi.outputs["Align to Tangent"], g_xf.inputs["Align to Tangent"])

    ng.links.new(g_scat.outputs["Points"], g_inst.inputs["Points"])
    ng.links.new(gi.outputs["Instance"], g_inst.inputs["Instance"])
    ng.links.new(g_xf.outputs["Rotation"], g_inst.inputs["Rotation"])
    ng.links.new(g_xf.outputs["Scale"], g_inst.inputs["Scale"])
    ng.links.new(g_prep.outputs["Surface Mesh"], g_inst.inputs["Domain Mesh"])
    ng.links.new(g_prep.outputs["LocalNormal"], g_inst.inputs["LocalNormal"])
    ng.links.new(gi.outputs["Smooth Normal"], g_inst.inputs["Smooth Normal"])
    ng.links.new(g_inst.outputs["Foliage"], go.inputs["Foliage"])
    return ng


def build_ng_debug_view_switch(part_dbg_mat, ang_mat):
    ng = bpy.data.node_groups.new("调试 · 视图切换", "GeometryNodeTree")
    ng.interface.new_socket("Debug View", in_out="INPUT", socket_type="NodeSocketInt")
    ng.interface.new_socket("Trunk", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Branches", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Cluster Volumes", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Surface Mesh", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Foliage", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Surface Foliage", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-760, 0)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (680, 0)

    join_wood = ng.nodes.new("GeometryNodeJoinGeometry"); join_wood.location = (-380, 180)
    join_full = ng.nodes.new("GeometryNodeJoinGeometry"); join_full.location = (40, 220)
    real_doms = ng.nodes.new("GeometryNodeRealizeInstances"); real_doms.location = (-380, -100)
    join_proxy = ng.nodes.new("GeometryNodeJoinGeometry"); join_proxy.location = (-180, -100)
    mat_doms = ng.nodes.new("GeometryNodeSetMaterial"); mat_doms.location = (20, -100); mat_doms.inputs["Material"].default_value = part_dbg_mat
    join_doms = ng.nodes.new("GeometryNodeJoinGeometry"); join_doms.location = (200, 0)
    mat_ang = ng.nodes.new("GeometryNodeSetMaterial"); mat_ang.location = (200, -200); mat_ang.inputs["Material"].default_value = ang_mat

    idx_sw = ng.nodes.new("GeometryNodeIndexSwitch"); idx_sw.location = (420, 40); idx_sw.data_type = "GEOMETRY"
    while len(idx_sw.index_switch_items) < 4:
        idx_sw.index_switch_items.new()

    ng.links.new(gi.outputs["Trunk"], join_wood.inputs["Geometry"])
    ng.links.new(gi.outputs["Branches"], join_wood.inputs["Geometry"])
    ng.links.new(join_wood.outputs["Geometry"], join_full.inputs["Geometry"])
    ng.links.new(gi.outputs["Foliage"], join_full.inputs["Geometry"])
    ng.links.new(gi.outputs["Surface Foliage"], join_full.inputs["Geometry"])
    ng.links.new(gi.outputs["Cluster Volumes"], real_doms.inputs["Geometry"])
    ng.links.new(real_doms.outputs["Geometry"], join_proxy.inputs["Geometry"])
    ng.links.new(gi.outputs["Surface Mesh"], join_proxy.inputs["Geometry"])
    ng.links.new(join_proxy.outputs["Geometry"], mat_doms.inputs["Geometry"])
    ng.links.new(join_wood.outputs["Geometry"], join_doms.inputs["Geometry"])
    ng.links.new(mat_doms.outputs["Geometry"], join_doms.inputs["Geometry"])
    ng.links.new(join_wood.outputs["Geometry"], mat_ang.inputs["Geometry"])

    ng.links.new(gi.outputs["Debug View"], idx_sw.inputs["Index"])
    ng.links.new(join_full.outputs["Geometry"], idx_sw.inputs[1])
    ng.links.new(join_wood.outputs["Geometry"], idx_sw.inputs[2])
    ng.links.new(join_doms.outputs["Geometry"], idx_sw.inputs[3])
    ng.links.new(mat_ang.outputs["Geometry"], idx_sw.inputs[4])
    ng.links.new(idx_sw.outputs["Output"], go.inputs["Geometry"])
    return ng


def build_ng_plant_minimal(ng_c2m, ng_m2v, ng_v2m, ng_s2m, part_dbg_mat, ang_mat):
    """Converged 4-Core + Optional 5th Surface Patch Top-Level Tree (`PCG_Plant_Minimal`):
      Zero Frame clutter — every stage & view switch is a color-coded Node Group!
        Wood (1-2):   Radial Segments
        Domain (3):   Crown Start, Crown End, Smooth Iterations
        Foliage (4):  Volume Shrink, Density, Align to Normal, Align to Tangent, Smooth Normal
        Patch (5):    Optional Surface Mesh + Surface Density (for branchless areas like pine apex)
    """
    ng_dbg = build_ng_debug_view_switch(part_dbg_mat, ang_mat)

    ng = bpy.data.node_groups.new("PCG_Plant_Minimal", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")

    s_dbg = ng.interface.new_socket("Debug View", in_out="INPUT", socket_type="NodeSocketInt")
    s_dbg.default_value = 0; s_dbg.min_value = 0; s_dbg.max_value = 3

    p_assets = ng.interface.new_panel("Assets", default_closed=False)
    ng.interface.new_socket("Trunk Curves", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Branch Curves", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Tree Volume", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Surface Mesh", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Cluster Object", in_out="INPUT", socket_type="NodeSocketObject", parent=p_assets)
    ng.interface.new_socket("Bark Material", in_out="INPUT", socket_type="NodeSocketMaterial", parent=p_assets)

    p_wood = ng.interface.new_panel("1-2. Wood", default_closed=False)
    s_rs = ng.interface.new_socket("Radial Segments", in_out="INPUT", socket_type="NodeSocketInt", parent=p_wood)
    s_rs.default_value = 8; s_rs.min_value = 3; s_rs.max_value = 24

    p_m2v = ng.interface.new_panel("3. Mesh to Volume", default_closed=False)
    s_cs = ng.interface.new_socket("Crown Start", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_m2v)
    s_cs.default_value = 0.20; s_cs.min_value = 0.0; s_cs.max_value = 0.95
    s_ce = ng.interface.new_socket("Crown End", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_m2v)
    s_ce.default_value = 1.00; s_ce.min_value = 0.05; s_ce.max_value = 1.0
    s_si = ng.interface.new_socket("Smooth Iterations", in_out="INPUT", socket_type="NodeSocketInt", parent=p_m2v)
    s_si.default_value = 2; s_si.min_value = 0; s_si.max_value = 8

    p_v2m = ng.interface.new_panel("4. Volume to Mesh", default_closed=False)
    s_sh = ng.interface.new_socket("Volume Shrink", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_v2m)
    s_sh.subtype = "DISTANCE"; s_sh.default_value = 0.14; s_sh.min_value = 0.0; s_sh.max_value = 1.0
    s_den = ng.interface.new_socket("Density", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_v2m)
    s_den.default_value = 20.0; s_den.min_value = 0.0; s_den.max_value = 200.0
    s_an = ng.interface.new_socket("Align to Normal", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_v2m)
    s_an.default_value = 0.80; s_an.min_value = 0.0; s_an.max_value = 1.0
    s_at = ng.interface.new_socket("Align to Tangent", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_v2m)
    s_at.default_value = 0.35; s_at.min_value = 0.0; s_at.max_value = 1.0
    s_sn = ng.interface.new_socket("Smooth Normal", in_out="INPUT", socket_type="NodeSocketBool", parent=p_v2m)
    s_sn.default_value = True

    p_s2m = ng.interface.new_panel("5. Surface to Mesh (Optional)", default_closed=True)
    s_sden = ng.interface.new_socket("Surface Density", in_out="INPUT", socket_type="NodeSocketFloat", parent=p_s2m)
    s_sden.default_value = 30.0; s_sden.min_value = 0.0; s_sden.max_value = 200.0

    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")

    gi = ng.nodes.new("NodeGroupInput"); gi.location = (-1140, 0)
    oi_t = ng.nodes.new("GeometryNodeObjectInfo"); oi_t.location = (-780, 400); oi_t.transform_space = "RELATIVE"; oi_t.label = "主干曲线"
    oi_b = ng.nodes.new("GeometryNodeObjectInfo"); oi_b.location = (-780, 120); oi_b.transform_space = "RELATIVE"; oi_b.label = "树枝曲线"
    oi_v = ng.nodes.new("GeometryNodeObjectInfo"); oi_v.location = (-420, -220); oi_v.transform_space = "RELATIVE"; oi_v.label = "整树体积"
    oi_s = ng.nodes.new("GeometryNodeObjectInfo"); oi_s.location = (-420, -480); oi_s.transform_space = "RELATIVE"; oi_s.label = "补充表面"
    oi_c = ng.nodes.new("GeometryNodeObjectInfo"); oi_c.location = (-40, -340); oi_c.transform_space = "ORIGINAL"; oi_c.label = "叶簇载体"

    g1_trunk = add_group_node(ng, ng_c2m, "1. Curve to Mesh · 主干", (-420, 400), COL_FIXED)
    g2_branch = add_group_node(ng, ng_c2m, "2. Curve to Mesh · 树枝", (-420, 120), COL_FIXED)
    g3_m2v = add_group_node(ng, ng_m2v, "3. Mesh to Volume · 叶簇域", (-40, -100), COL_DATA)
    g4_v2m = add_group_node(ng, ng_v2m, "4. Volume to Mesh · 叶簇", (340, -60), COL_FIXED)
    g5_s2m = add_group_node(ng, ng_s2m, "5. Surface to Mesh · 表面补叶", (340, -380), COL_POLICY)
    g_dbg = add_group_node(ng, ng_dbg, "调试视图切换", (720, 120), COL_DETAIL)
    go = ng.nodes.new("NodeGroupOutput"); go.location = (1040, 120)

    # Wire 1: Trunk
    ng.links.new(gi.outputs["Trunk Curves"], oi_t.inputs["Object"])
    ng.links.new(oi_t.outputs["Geometry"], g1_trunk.inputs["Curve"])
    ng.links.new(gi.outputs["Radial Segments"], g1_trunk.inputs["Radial Segments"])
    ng.links.new(gi.outputs["Bark Material"], g1_trunk.inputs["Material"])

    # Wire 2: Branches
    ng.links.new(gi.outputs["Branch Curves"], oi_b.inputs["Object"])
    ng.links.new(oi_b.outputs["Geometry"], g2_branch.inputs["Curve"])
    ng.links.new(gi.outputs["Radial Segments"], g2_branch.inputs["Radial Segments"])
    ng.links.new(gi.outputs["Bark Material"], g2_branch.inputs["Material"])

    # Wire 3: Mesh to Volume
    ng.links.new(gi.outputs["Tree Volume"], oi_v.inputs["Object"])
    ng.links.new(oi_v.outputs["Geometry"], g3_m2v.inputs["Volume Mesh"])
    ng.links.new(g2_branch.outputs["Curve"], g3_m2v.inputs["Branch Curve"])
    ng.links.new(gi.outputs["Crown Start"], g3_m2v.inputs["Crown Start"])
    ng.links.new(gi.outputs["Crown End"], g3_m2v.inputs["Crown End"])
    ng.links.new(gi.outputs["Smooth Iterations"], g3_m2v.inputs["Smooth Iterations"])

    # Wire 4: Volume to Mesh
    ng.links.new(gi.outputs["Cluster Object"], oi_c.inputs["Object"])
    ng.links.new(g3_m2v.outputs["Cluster Volumes"], g4_v2m.inputs["Cluster Volumes"])
    ng.links.new(oi_c.outputs["Geometry"], g4_v2m.inputs["Instance"])
    ng.links.new(oi_c.outputs["Scale"], g4_v2m.inputs["Object Scale"])
    ng.links.new(g2_branch.outputs["Geometry"], g4_v2m.inputs["Branch Mesh"])
    ng.links.new(g2_branch.outputs["Tangent"], g4_v2m.inputs["Branch Tangent"])
    ng.links.new(gi.outputs["Volume Shrink"], g4_v2m.inputs["Volume Shrink"])
    ng.links.new(gi.outputs["Density"], g4_v2m.inputs["Density"])
    ng.links.new(gi.outputs["Align to Normal"], g4_v2m.inputs["Align to Normal"])
    ng.links.new(gi.outputs["Align to Tangent"], g4_v2m.inputs["Align to Tangent"])
    ng.links.new(gi.outputs["Smooth Normal"], g4_v2m.inputs["Smooth Normal"])

    # Wire 5: Optional Surface to Mesh
    ng.links.new(gi.outputs["Surface Mesh"], oi_s.inputs["Object"])
    ng.links.new(oi_s.outputs["Geometry"], g5_s2m.inputs["Surface Mesh"])
    ng.links.new(oi_c.outputs["Geometry"], g5_s2m.inputs["Instance"])
    ng.links.new(oi_c.outputs["Scale"], g5_s2m.inputs["Object Scale"])
    ng.links.new(gi.outputs["Surface Density"], g5_s2m.inputs["Density"])
    ng.links.new(gi.outputs["Align to Normal"], g5_s2m.inputs["Align to Normal"])
    ng.links.new(gi.outputs["Align to Tangent"], g5_s2m.inputs["Align to Tangent"])
    ng.links.new(gi.outputs["Smooth Normal"], g5_s2m.inputs["Smooth Normal"])

    # Wire Debug View Switch
    ng.links.new(gi.outputs["Debug View"], g_dbg.inputs["Debug View"])
    ng.links.new(g1_trunk.outputs["Geometry"], g_dbg.inputs["Trunk"])
    ng.links.new(g2_branch.outputs["Geometry"], g_dbg.inputs["Branches"])
    ng.links.new(g3_m2v.outputs["Cluster Volumes"], g_dbg.inputs["Cluster Volumes"])
    ng.links.new(oi_s.outputs["Geometry"], g_dbg.inputs["Surface Mesh"])
    ng.links.new(g4_v2m.outputs["Foliage"], g_dbg.inputs["Foliage"])
    ng.links.new(g5_s2m.outputs["Foliage"], g_dbg.inputs["Surface Foliage"])
    ng.links.new(g_dbg.outputs["Geometry"], go.inputs["Geometry"])
    return ng


def setup_scene_studio(scene, world, sun_key_data, sun_fill_data, cam_loc, cam_target, name_prefix):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 840
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    scene.world = world

    studio_col = bpy.data.collections.new(f"Studio_{name_prefix}")
    scene.collection.children.link(studio_col)

    sun = bpy.data.objects.new(f"Sun_Key_{name_prefix}", sun_key_data)
    sun.rotation_euler = (math.radians(48), math.radians(15), math.radians(-35))
    studio_col.objects.link(sun)

    fill = bpy.data.objects.new(f"Sun_Fill_{name_prefix}", sun_fill_data)
    fill.rotation_euler = (math.radians(65), 0.0, math.radians(145))
    studio_col.objects.link(fill)

    cam_d = bpy.data.cameras.new(f"Cam_{name_prefix}")
    cam_d.lens = 45.0
    cam = bpy.data.objects.new(f"Cam_{name_prefix}", cam_d)
    cam.location = cam_loc
    direction = mathutils.Vector(cam_target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    studio_col.objects.link(cam)
    scene.camera = cam


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with open(CURVED_JSON, "r", encoding="utf-8") as f:
        curved_data = json.load(f)

    world = bpy.data.worlds.new("StudioWorld")
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.48, 0.54, 0.62, 1.0)
        bg.inputs["Strength"].default_value = 0.85
    sun_key_d = bpy.data.lights.new("Sun_Key", "SUN"); sun_key_d.energy = 3.2; sun_key_d.color = (1.0, 0.96, 0.88)
    sun_fill_d = bpy.data.lights.new("Sun_Fill", "SUN"); sun_fill_d.energy = 1.0; sun_fill_d.color = (0.72, 0.84, 1.0)

    uv_cycle_map = append_all_uv_cycle_materials()
    part_dbg_mat = create_partition_debug_material()
    ang_mat = create_angularity_debug_material()

    ng_hr = build_ng_get_handle_radius()
    ng_uvws = build_ng_get_uvws()
    ng_mix = build_ng_mix_poly_angularity()
    ng_c2m = build_ng_curve_to_mesh(ng_hr, ng_uvws, ng_mix)
    ng_m2v = build_ng_mesh_to_volume()
    ng_v2m = build_ng_volume_to_mesh()
    ng_inst_sn = bpy.data.node_groups["叶簇 · 实例化与逐域平滑法线"]
    ng_s2m = build_ng_surface_to_mesh(ng_inst_sn)
    ng_tree = build_ng_plant_minimal(ng_c2m, ng_m2v, ng_v2m, ng_s2m, part_dbg_mat, ang_mat)

    overview_scene = bpy.context.scene
    overview_scene.name = "00_Overview"
    setup_scene_studio(overview_scene, world, sun_key_d, sun_fill_d, (7.2, -24.5, 3.6), (7.2, 0.0, 2.4), "Overview")
    ov_col = bpy.data.collections.new("Overview_Instances")
    overview_scene.collection.children.link(ov_col)

    for case, cfg in CASE_CONFIGS.items():
        sc = bpy.data.scenes.new(cfg["scene_name"])
        bpy.context.window.scene = sc
        setup_scene_studio(sc, world, sun_key_d, sun_fill_d, cfg["cam_loc"], cfg["cam_target"], case)

        col_proto = bpy.data.collections.new(f"PCG_Plant_{case}")
        col_ref = bpy.data.collections.new(f"Reference_{case}")
        sc.collection.children.link(col_proto)
        sc.collection.children.link(col_ref)

        append_original_case_reference(case, col_ref, cfg["ref_x"])

        bark_mat = create_bark_material(f"PCG_Bark_{case}", cfg["bark_dark"], cfg["bark_light"])
        uv_ng, src_params = uv_cycle_map[case]
        leaf_mat = create_leaf_material(case, uv_ng, src_params, cfg)

        seated = seat_curved_splines(curved_data[case]["splines"])
        trunk_spec = [seated[0]]
        # Keep branch skeleton 100% pure authentic extracted branches (NO fake spire twigs!)
        branch_spec = list(seated[1:])

        def trunk_ang(_sp, i, n, bend_deg):
            if i == 0: return 0.12
            if i == n - 1: return 0.25
            return min(0.85, 0.25 + bend_deg / 45.0) if case != "Fontaine_Pine" else 0.20

        def branch_ang(_sp, i, n, bend_deg):
            if i == 0 or i == n - 1: return 0.25
            return min(0.90, 0.30 + bend_deg / 40.0) if case != "Fontaine_Pine" else min(0.65, 0.20 + bend_deg / 50.0)

        # 1:1 WYSIWYG handle lengths (ZERO thickness scale multiplier needed on modifier!)
        trunk_obj = make_curved_bezier_object(
            f"{case}_Main_Trunk", trunk_spec, trunk_ang, radius_mult=1.0, collection=col_proto
        )
        branch_obj = make_curved_bezier_object(
            f"{case}_Part_Branches", branch_spec, branch_ang, radius_mult=cfg["branch_radius_boost"], collection=col_proto
        )
        vol_obj = create_whole_tree_volume_mesh(
            f"{case}_Tree_Volume",
            curved_data[case]["vol_lumps"],
            curved_data[case]["cell"],
            cfg["vol_lump_scale"],
            cfg["vol_voxel"],
            col_proto,
            top_taper=cfg.get("vol_top_taper"),
        )
        cluster_obj = create_species_cluster(
            f"{case}_Cluster_{cfg['carrier']}", cfg["carrier"], cfg["carrier_scale"], leaf_mat, col_proto
        )

        surf_obj = None
        if cfg.get("tip_surface"):
            surf_obj = create_cone_surface_mesh(f"{case}_Tip_Surface", trunk_spec, cfg["tip_surface"], col_proto)

        host_mesh = bpy.data.meshes.new(f"PCG_Plant_{case}_Host")
        host_obj = bpy.data.objects.new(f"PCG_Plant_{case}", host_mesh)
        col_proto.objects.link(host_obj)
        mod = host_obj.modifiers.new("PCG_Plant_Minimal", "NODES")
        mod.node_group = ng_tree

        # Populate assets + converged parameters!
        set_mod_input(host_obj, mod, "Trunk Curves", trunk_obj)
        set_mod_input(host_obj, mod, "Branch Curves", branch_obj)
        set_mod_input(host_obj, mod, "Tree Volume", vol_obj)
        if surf_obj is not None:
            set_mod_input(host_obj, mod, "Surface Mesh", surf_obj)
            set_mod_input(host_obj, mod, "Surface Density", cfg["tip_surface"]["density"])
        set_mod_input(host_obj, mod, "Cluster Object", cluster_obj)
        set_mod_input(host_obj, mod, "Bark Material", bark_mat)
        set_mod_input(host_obj, mod, "Radial Segments", cfg["radial_segments"])
        set_mod_input(host_obj, mod, "Crown Start", cfg["crown_start"])
        set_mod_input(host_obj, mod, "Crown End", cfg["crown_end"])
        set_mod_input(host_obj, mod, "Smooth Iterations", cfg["smooth_iters"])
        set_mod_input(host_obj, mod, "Volume Shrink", cfg["volume_shrink"])
        set_mod_input(host_obj, mod, "Density", cfg["density"])
        set_mod_input(host_obj, mod, "Align to Normal", cfg["align_normal"])
        set_mod_input(host_obj, mod, "Align to Tangent", cfg["align_tangent"])
        set_mod_input(host_obj, mod, "Smooth Normal", cfg["smooth_normal"])

        inst_empty = bpy.data.objects.new(f"Overview_{case}", None)
        inst_empty.instance_type = "COLLECTION"
        inst_empty.instance_collection = col_proto
        inst_empty.location = (cfg["overview_x"], 0.0, 0.0)
        ov_col.objects.link(inst_empty)

    bpy.context.window.scene = overview_scene

    for c in list(bpy.data.curves):
        if c.users == 0:
            bpy.data.curves.remove(c)

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("SAVED:", OUT_BLEND)
    print("Exposed top-level modifier inputs:", [
        item.name for item in ng_tree.interface.items_tree
        if item.item_type == "SOCKET" and item.in_out == "INPUT" and item.name != "Geometry"
    ])
    for case, cfg in CASE_CONFIGS.items():
        co = bpy.data.objects[f"{case}_Cluster_{cfg['carrier']}"]
        print(f"  {case:14s} | Carrier={co.name:30s} | verts={len(co.data.vertices):2d}, edges={len(co.data.edges):2d}, polys={len(co.data.polygons):2d}, dim={[round(x,3) for x in co.dimensions]}")


if __name__ == "__main__":
    main()
