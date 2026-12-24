"""Merge PCG-Bush.blend and PCG-Flower.blend into the unified single deliverable PCG-Plants.blend.

Resolves all paths relative to this script location (`plants/workflow/merge_plants.py`):
  - Opens `Data/261006-PCG/PCG-Plants.blend` (Trees: 5 scenes, 23 geo node groups)
  - Appends Bush scenes (`05_Bush_Overview`, `06_Bush_Mode_Compare`) & Flower scenes
    (`07_Flower_Default`, `08_Flower_Variants`) from `plants/output/PCG-Bush.blend` and
    `plants/output/PCG-Flower.blend`
  - Deduplicates ALL shared node groups, `PCGL • UV Cycle` shader groups, packed leaf atlases,
    debug materials, studio world & lights (ZERO `.001` duplicates!)
  - Adds Bush & Flower collection instances into `00_Overview` for a unified 3-branch showcase
  - Verifies zero Frames, zero invalid links, zero `.001` duplicates, zero external libraries,
    zero unpacked images, and unchanged Tree mesh counts before saving `PCG-Plants.blend`.
"""

import math
import os
import bpy
import mathutils

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PLANTS_DIR = os.path.dirname(SCRIPT_DIR)
PCG_ROOT = os.path.dirname(PLANTS_DIR)

PLANTS_BLEND = os.path.join(PCG_ROOT, "PCG-Plants.blend")
BUSH_BLEND = os.path.join(PLANTS_DIR, "output", "PCG-Bush.blend")
FLOWER_BLEND = os.path.join(PLANTS_DIR, "output", "PCG-Flower.blend")


def base_name(name):
    if len(name) > 4 and name[-4] == "." and name[-3:].isdigit():
        return name[:-4]
    return name


def rebind_node_tree_refs(old_ng, new_ng):
    """Replace all references to old_ng with new_ng across Geometry & Shader node trees and modifiers."""
    if old_ng == new_ng:
        return
    for ng in bpy.data.node_groups:
        for n in ng.nodes:
            if hasattr(n, "node_tree") and n.node_tree == old_ng:
                # Preserve links by matching socket names when switching identical/compatible trees
                in_links = [(l.from_socket, l.to_socket.name) for l in ng.links if l.to_node == n]
                out_links = [(l.from_socket.name, l.to_socket) for l in ng.links if l.from_node == n]
                in_vals = {}
                for s in n.inputs:
                    if not s.is_linked and hasattr(s, "default_value") and s.type != "GEOMETRY":
                        v = s.default_value
                        in_vals[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
                n.node_tree = new_ng
                # Re-map socket names (handles Domain Mesh <-> Proxy Mesh compatibility!)
                alias_in = {"Proxy Mesh": "Domain Mesh", "Segments": "Radial Segments"}
                for src_s, dst_name in in_links:
                    target_name = dst_name if dst_name in n.inputs else alias_in.get(dst_name, dst_name)
                    if target_name in n.inputs:
                        ng.links.new(src_s, n.inputs[target_name])
                for src_name, dst_s in out_links:
                    if src_name in n.outputs:
                        ng.links.new(n.outputs[src_name], dst_s)
                for sname, val in in_vals.items():
                    tname = sname if sname in n.inputs else alias_in.get(sname, sname)
                    if tname in n.inputs and not n.inputs[tname].is_linked:
                        try:
                            n.inputs[tname].default_value = val
                        except Exception:
                            pass

    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        nt = mat.node_tree
        for n in nt.nodes:
            if n.bl_idname == "ShaderNodeGroup" and n.node_tree == old_ng:
                in_links = [(l.from_socket, l.to_socket.name) for l in nt.links if l.to_node == n]
                out_links = [(l.from_socket.name, l.to_socket) for l in nt.links if l.from_node == n]
                in_vals = {}
                for s in n.inputs:
                    if not s.is_linked and hasattr(s, "default_value"):
                        v = s.default_value
                        in_vals[s.name] = tuple(v) if hasattr(v, "__len__") and not isinstance(v, str) else v
                n.node_tree = new_ng
                for src_s, dst_name in in_links:
                    if dst_name in n.inputs:
                        nt.links.new(src_s, n.inputs[dst_name])
                for src_name, dst_s in out_links:
                    if src_name in n.outputs:
                        nt.links.new(n.outputs[src_name], dst_s)
                for sname, val in in_vals.items():
                    if sname in n.inputs and not n.inputs[sname].is_linked:
                        try:
                            n.inputs[sname].default_value = val
                        except Exception:
                            pass

    for ob in bpy.data.objects:
        for mod in ob.modifiers:
            if mod.type == "NODES" and mod.node_group == old_ng:
                mod.node_group = new_ng


def rebind_material_refs(old_mat, new_mat):
    if old_mat == new_mat:
        return
    for ng in bpy.data.node_groups:
        for n in ng.nodes:
            for s in n.inputs:
                if s.type == "MATERIAL" and not s.is_linked and s.default_value == old_mat:
                    s.default_value = new_mat
    for me in bpy.data.meshes:
        for i, m in enumerate(me.materials):
            if m == old_mat:
                me.materials[i] = new_mat


def snapshot_tree_metrics():
    metrics = {}
    for sc_name, ob_name in [
        ("01_Mondstadt", "PCG_Plant_Mondstadt"),
        ("02_Fontaine_Pine", "PCG_Plant_Fontaine_Pine"),
        ("03_Ginkgo", "PCG_Plant_Ginkgo"),
        ("04_Chenyu_B", "PCG_Plant_Chenyu_B"),
    ]:
        bpy.context.window.scene = bpy.data.scenes[sc_name]
        bpy.context.view_layer.update()
        ob = bpy.data.objects[ob_name]
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        metrics[ob_name] = (len(me.vertices), len(me.polygons))
        ev.to_mesh_clear()
    return metrics


def main():
    bpy.ops.wm.open_mainfile(filepath=PLANTS_BLEND)
    orig_trees = snapshot_tree_metrics()
    print("PRE-MERGE TREE METRICS:", orig_trees)

    orig_world = bpy.data.worlds["StudioWorld"]
    orig_sun_key = bpy.data.lights["Sun_Key"]
    orig_sun_fill = bpy.data.lights["Sun_Fill"]
    orig_ang_mat = bpy.data.materials["PCG_Debug_Angularity"]
    orig_geo_ngs = {g.name: g for g in bpy.data.node_groups if g.bl_idname == "GeometryNodeTree"}
    orig_shader_ngs = {g.name: g for g in bpy.data.node_groups if g.bl_idname == "ShaderNodeTree"}
    orig_img_names = set(bpy.data.images.keys())

    # ------------------------------------------------------------------
    # 1. Append Bush Scenes from PCG-Bush.blend
    # ------------------------------------------------------------------
    with bpy.data.libraries.load(BUSH_BLEND, link=False) as (df, dt):
        dt.scenes = ["00_Overview", "01_Mode_Compare"]

    bush_ov_sc, bush_cmp_sc = dt.scenes
    bush_ov_sc.name = "05_Bush_Overview"
    bush_cmp_sc.name = "06_Bush_Mode_Compare"

    # Rename Bush's distinct alignment group (`叶簇 · 双轴对齐与随机缩放.001`) cleanly
    for g in list(bpy.data.node_groups):
        if g.bl_idname == "GeometryNodeTree" and g.name.startswith("叶簇 · 双轴对齐与随机缩放."):
            g.name = "灌木 · 双轴对齐与随机缩放"
            for p_ng in bpy.data.node_groups:
                for n in p_ng.nodes:
                    if n.bl_idname == "GeometryNodeGroup" and n.node_tree == g:
                        n.label = "3. 灌木 · 双轴对齐与随机缩放"
                        n.name = "3. 灌木 · 双轴对齐与随机缩放"

    # Reuse Tree's exact `叶簇 · 实例化与逐域平滑法线` inside `PCG_Bush`
    bush_inst_ng = bpy.data.node_groups.get("叶簇 · 实例化与平滑法线")
    tree_inst_ng = orig_geo_ngs["叶簇 · 实例化与逐域平滑法线"]
    if bush_inst_ng is not None:
        rebind_node_tree_refs(bush_inst_ng, tree_inst_ng)

    # Deduplicate all appended `PCGL*` shader node groups -> reuse PCG-Plants' existing ones!
    for g in list(bpy.data.node_groups):
        if g.bl_idname == "ShaderNodeTree":
            bn = base_name(g.name)
            if bn != g.name and bn in orig_shader_ngs:
                rebind_node_tree_refs(g, orig_shader_ngs[bn])

    # ------------------------------------------------------------------
    # 2. Append Flower Scenes from PCG-Flower.blend
    # ------------------------------------------------------------------
    with bpy.data.libraries.load(FLOWER_BLEND, link=False) as (df, dt):
        dt.scenes = ["01_PCG_Flower", "02_Variants"]

    fl_def_sc, fl_var_sc = dt.scenes
    fl_def_sc.name = "07_Flower_Default"
    fl_var_sc.name = "08_Flower_Variants"

    # Deduplicate shared `曲线 ·` node groups between Tree and Flower:
    #   - Exact identical sub-groups -> reuse Tree's originals
    #   - Flower's high-density stem angularity & stem Curve to Mesh -> clean semantic names (no `.001`!)
    for g in list(bpy.data.node_groups):
        if g.bl_idname != "GeometryNodeTree":
            continue
        bn = base_name(g.name)
        if bn == g.name:
            continue
        if bn in ("曲线 · 手柄半径提取", "曲线 · 世界尺度uvWS", "曲线 · 表面属性与材质", "曲线 · 扫掠成网"):
            rebind_node_tree_refs(g, orig_geo_ngs[bn])
        elif bn == "曲线 · 折线度混合":
            g.name = "茎 · 折线度混合"
        elif bn == "Curve to Mesh":
            g.name = "Curve to Mesh · 茎"

    # Deduplicate `PCG_Debug_Angularity.001` -> reuse Tree's `PCG_Debug_Angularity`
    for m in list(bpy.data.materials):
        if base_name(m.name) == "PCG_Debug_Angularity" and m != orig_ang_mat:
            rebind_material_refs(m, orig_ang_mat)

    # Deduplicate World & Studio Lights across newly added scenes
    for sc in (bush_ov_sc, bush_cmp_sc, fl_def_sc, fl_var_sc):
        sc.world = orig_world
        for ob in sc.objects:
            if ob.type == "LIGHT":
                if ob.name.startswith("Sun_Key"):
                    ob.data = orig_sun_key
                elif ob.name.startswith("Sun_Fill"):
                    ob.data = orig_sun_fill

    # ------------------------------------------------------------------
    # 3. Enrich `00_Overview` with Bush & Flower Instances (Unified 3-Branch Showcase)
    # ------------------------------------------------------------------
    ov_sc = bpy.data.scenes["00_Overview"]
    ov_col = bpy.data.collections["Overview_Instances"]

    # Create clean single-asset overview collections for 4 Bushes + 2 Flowers in foreground row (Y = -3.4)
    # Back row (existing 4 Trees at Y=0): Mondstadt(0.0), Fontaine_Pine(4.2), Ginkgo(8.8), Chenyu_B(14.4)
    col_bush_ov = bpy.data.collections["PCG_Bushes"]
    col_fl_main = bpy.data.collections["PCG_Flower"]

    # Add Bush showcase collection instance cleanly centered in front-left/center (scaled nicely)
    inst_bush = bpy.data.objects.new("Overview_Bushes", None)
    inst_bush.instance_type = "COLLECTION"
    inst_bush.instance_collection = col_bush_ov
    inst_bush.location = (6.4, -3.5, 0.0)
    ov_col.objects.link(inst_bush)

    # Add Flower showcase instances flanking the foreground row!
    inst_fl1 = bpy.data.objects.new("Overview_Flower_Rose", None)
    inst_fl1.instance_type = "COLLECTION"
    inst_fl1.instance_collection = col_fl_main
    inst_fl1.location = (0.3, -3.4, 0.0)
    inst_fl1.scale = (0.72, 0.72, 0.72)
    ov_col.objects.link(inst_fl1)

    # Multi-stem flower cluster on front-right!
    col_fl_ms = bpy.data.collections.new("Overview_Flower_MultiStem_Src")
    for ob in bpy.data.collections["PCG_Flower_Variants"].objects:
        if ob.name.startswith("Flower_03_MultiStem"):
            col_fl_ms.objects.link(ob)
    inst_fl2 = bpy.data.objects.new("Overview_Flower_MultiStem", None)
    inst_fl2.instance_type = "COLLECTION"
    inst_fl2.instance_collection = col_fl_ms
    inst_fl2.location = (11.8, -3.4, 0.0)
    inst_fl2.scale = (0.78, 0.78, 0.78)
    ov_col.objects.link(inst_fl2)

    # Slightly pull back `Cam_Overview` to frame all 4 Trees + 4 Bushes + 2 Flowers cleanly!
    cam_ov = bpy.data.objects["Cam_Overview"]
    cam_ov.location = (7.2, -26.8, 3.8)
    cam_ov.rotation_euler = (mathutils.Vector((7.2, -0.8, 2.15)) - cam_ov.location).to_track_quat("-Z", "Y").to_euler()

    # ------------------------------------------------------------------
    # 4. Purge orphans & empty libraries; verify strict quality gates
    # ------------------------------------------------------------------
    bpy.context.window.scene = ov_sc
    bpy.ops.object.make_local(type="ALL")
    for _ in range(6):
        bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
    for lib in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib)

    # Verify Tree meshes are 100% UNCHANGED!
    post_trees = snapshot_tree_metrics()
    print("POST-MERGE TREE METRICS:", post_trees)
    assert post_trees == orig_trees, f"Tree metrics changed! {post_trees} vs {orig_trees}"

    # Verify Bush & Flower evaluate cleanly!
    for sc_name, ob_name in [
        ("05_Bush_Overview", "Bush_01_Mound_Surface"),
        ("05_Bush_Overview", "Bush_02_Hedge_Volume"),
        ("05_Bush_Overview", "Bush_03_Cloud_Surface"),
        ("05_Bush_Overview", "Bush_04_Conifer_Volume"),
        ("07_Flower_Default", "PCG_Flower"),
    ]:
        bpy.context.window.scene = bpy.data.scenes[sc_name]
        bpy.context.view_layer.update()
        ob = bpy.data.objects[ob_name]
        dg = bpy.context.evaluated_depsgraph_get()
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        print(f"  Verified {ob_name:24s}: verts={len(me.vertices):5d}, faces={len(me.polygons):5d}")
        assert len(me.vertices) > 200
        ev.to_mesh_clear()

    bpy.context.window.scene = ov_sc

    # Strict audit: 0 frames, 0 invalid links, 0 `.001` geo/shader groups, 0 external libs, 0 unpacked imgs
    geo_ngs = [g for g in bpy.data.node_groups if g.bl_idname == "GeometryNodeTree"]
    sh_ngs = [g for g in bpy.data.node_groups if g.bl_idname == "ShaderNodeTree"]
    dup_geo = [g.name for g in geo_ngs if base_name(g.name) != g.name]
    new_dup_sh = [g.name for g in sh_ngs if base_name(g.name) != g.name and g.name not in orig_shader_ngs]
    new_dup_imgs = [i.name for i in bpy.data.images if base_name(i.name) != i.name and i.name not in orig_img_names]
    frames = sum(sum(1 for n in g.nodes if n.bl_idname == "NodeFrame") for g in geo_ngs)
    inv_links = sum(sum(1 for l in g.links if not l.is_valid) for g in geo_ngs)
    unpacked = [i.name for i in bpy.data.images if i.filepath and not i.packed_file]

    print(f"AUDIT: scenes={len(bpy.data.scenes)}, geo_ngs={len(geo_ngs)}, sh_ngs={len(sh_ngs)}, imgs={len(bpy.data.images)}")
    print(f"       frames={frames}, invalid_links={inv_links}, libs={len(bpy.data.libraries)}, unpacked={unpacked}")
    print(f"       dup_geo={dup_geo}, new_dup_sh={new_dup_sh}, new_dup_imgs={new_dup_imgs}")
    print("SCENES:", [s.name for s in bpy.data.scenes])
    for g in sorted(geo_ngs, key=lambda x: x.name):
        print(f"  GEO NG: {g.name:28s} | nodes={len(g.nodes):2d}")

    assert frames == 0
    assert inv_links == 0
    assert len(bpy.data.libraries) == 0
    assert len(unpacked) == 0
    assert len(dup_geo) == 0, f"Duplicate geo NGs: {dup_geo}"
    assert len(new_dup_sh) == 0, f"New duplicate shader NGs: {new_dup_sh}"
    assert len(new_dup_imgs) == 0, f"New duplicate images: {new_dup_imgs}"

    bpy.ops.wm.save_as_mainfile(filepath=PLANTS_BLEND)
    print("SAVED UNIFIED:", PLANTS_BLEND)


if __name__ == "__main__":
    main()
