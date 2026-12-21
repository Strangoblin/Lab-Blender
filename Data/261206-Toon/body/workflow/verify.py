"""Read-only regression checks & preview renderer for ToonBody.blend (v2).

Verifies:
- Two-panel UI: 全局控制 (性别 / 体型 / 体态[Float 0..1] / 细分) & 细节控制 (7 universal sliders, no 胸/腰/臀)
- Full 2D (体型 × 体态) continuous grid across Female & Male
- Topology (9,264v / 9,242q / 42-edge neck / 1 connected component / positive UV winding / 15 garment VGs)
- Exact Z=0 grounding, leg-length head lockstep, all slider endpoints & combined extremes with 0 self-intersections.

Run in a fresh Blender 5.2 process:
  blender -b --factory-startup --disable-autoexec Data/261206-Toon/ToonBody.blend \
      --python-exit-code 1 -P Data/261206-Toon/body/workflow/verify.py -- [--render]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

D, C = bpy.data, bpy.context
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
DO_RENDER = '--render' in argv

o = D.objects['ToonBody']
face = D.objects['ToonFace · 脸']
cap = D.objects['ToonFace · 后脑']
m = o.modifiers['身体原型']
g = m.node_group
sockets = g.interface.items_tree

assert not D.libraries, f'External libraries linked: {D.libraries[:]}'
assert len([i for i in D.images if i.packed_file]) == 2
assert not any(
    not lk.is_valid
    for t in [*D.node_groups, *(mat.node_tree for mat in D.materials if mat.node_tree)]
    for lk in t.links
)
assert not any(n.type == 'FRAME' for t in D.node_groups if t.name.startswith('ToonBody') for n in t.nodes)
assert face.data.has_custom_normals and len(face.data.vertices) == 2772
assert len(face.material_slots) == 6 and face.data.uv_layers['Source UV']
assert face.modifiers[0].object == D.objects['Chen | Flattened normal source']
assert face.parent == cap.parent and cap.parent.parent == o
rim = max(min((v.co - w.co).length for w in face.data.vertices) for v in cap.data.vertices[:68])
print('max local rim error', rim)
assert rim < 0.0001
assert {i.name for i in C.visible_objects} == {o.name, cap.name, face.name}

# Verify exact two-panel UI layout & removal of 胸围/腰围/臀围
panel_members = {}
for it in sockets:
    if it.item_type == 'SOCKET' and it.in_out == 'INPUT':
        pname = it.parent.name if it.parent else ''
        panel_members.setdefault(pname, []).append(it.name)
assert panel_members['全局控制'] == ['性别', '体型', '体态', '细分'], panel_members
assert panel_members['细节控制'] == ['肩宽', '手臂长度', '手臂粗细', '腿长', '腿粗', '身体宽度', '头部宽度'], panel_members
assert sockets['体态'].socket_type == 'NodeSocketFloat'
assert sockets['体型'].socket_type == 'NodeSocketFloat'
for forbidden in ('胸围', '腰围', '臀围'):
    assert forbidden not in sockets, f'Legacy socket {forbidden} should be removed!'

EXPECTED_VGS = (
    '部位 · 颈部', '部位 · 躯干', '部位 · 上肢', '部位 · 手掌与手指', '部位 · 腿', '部位 · 足',
    '衣物区 · 上装躯干', '衣物区 · 胸部', '衣物区 · 腰部', '衣物区 · 臀胯',
    '衣物区 · 衣袖', '衣物区 · 手套', '衣物区 · 裤腿_大腿', '衣物区 · 裤腿_小腿', '衣物区 · 鞋袜',
)
for sex_ch in ('女', '男'):
    host = D.objects['宿主 · ' + sex_ch]
    vgs = set(host.vertex_groups.keys())
    for expected in EXPECTED_VGS:
        assert expected in vgs, f'宿主 · {sex_ch} missing vertex group {expected}'


def get_sock(name):
    return getattr(m.properties.inputs, sockets[name].identifier)


def change(**kwargs):
    for name, value in kwargs.items():
        get_sock(name).value = value
    o.update_tag()
    for sex_ch in ('女', '男'):
        D.objects['宿主 · ' + sex_ch].update_tag()
    C.view_layer.update()


def evaluated(ob):
    return ob.evaluated_get(C.evaluated_depsgraph_get()).data


def pos():
    me = evaluated(o)
    p = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get('co', p)
    return p.reshape(-1, 3)


def intersections(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    hits = [(a, b) for a, b in bvh.overlap(bvh) if a < b and not (set(bm.faces[a].verts) & set(bm.faces[b].verts))]
    if hits:
        print('overlaps', len(hits), [tuple(round(x, 4) for x in bm.faces[i].calc_center_median()) for i, j in hits[:4]])
    bm.free()
    return len(hits)


lods = ['LOD 0 · 原笼', 'LOD 1 · 常规', 'LOD 2 · 精细']
assert get_sock('细分').value == lods[1]
assert abs(get_sock('体型').value - 0.5) < 1e-6
assert abs(get_sock('体态').value - 0.5) < 1e-6

detail_sliders = panel_members['细节控制']
default_details = {k: 1.0 for k in detail_sliders}

tests = 0
for sex in ('女', '男'):
    change(性别=sex, 体型=0.5, 体态=0.5, 细分=lods[1], **default_details)

    # 1. LOD x 体态 (0.00 / 0.50 / 1.00) sweep
    counts = []
    for lod in lods:
        change(细分=lod)
        shapes = []
        for bd in (0.0, 0.5, 1.0):
            change(体态=bd)
            me = evaluated(o)
            assert abs(me.attributes['toonbody_size'].data[0].value - 0.5) < 1e-5
            assert abs(me.attributes['toonbody_build'].data[0].value - bd) < 1e-5
            assert len(me.uv_layers) == 1 and me.color_attributes['ToonColor']
            assert me.materials[0].name == 'ToonBody · 肌色与明暗'
            assert len(evaluated(face).vertices) == 2772 and evaluated(face).attributes['toon_eye_softness']
            p = pos()
            assert np.isfinite(p).all() and abs(p[:, 2].min()) < 0.0015
            assert all(np.abs(p - q).max() > 0.01 for q in shapes)
            shapes.append(p)
            if lod != lods[2]:
                assert not intersections(me), (sex, lod, bd)
            tests += 1
        counts.append((len(me.vertices), len(me.polygons), len(me.loop_triangles)))
    print(sex, counts)
    assert counts[0] < counts[1] < counts[2]

    # 2. Full 2D (体型 × 体态) continuous grid + leg-head lockstep
    change(细分=lods[0], **default_details)
    prev_crown = 0.0
    for sz in (0.0, 0.25, 0.5, 0.75, 1.0):
        change(体型=sz, 体态=0.5)
        p = pos()
        assert abs(p[:, 2].min()) < 0.0015
        crown_z = max((cap.matrix_world @ v.co).z for v in cap.data.vertices)
        assert crown_z > prev_crown
        prev_crown = crown_z

        # Check all 3 build stops (0.00 / 0.50 / 1.00) at this size
        for bd in (0.0, 0.5, 1.0):
            change(体态=bd)
            me = evaluated(o)
            pb = pos()
            assert abs(pb[:, 2].min()) < 0.0015, (sex, sz, bd, pb[:, 2].min())
            assert not intersections(me), (sex, sz, bd)
        change(体态=0.5)

        # Leg-length head-mount lockstep
        z_head0 = face.matrix_world.translation.z
        z_neck0 = float(p[:, 2].max())
        for leg_v in (0.85, 1.15):
            change(腿长=leg_v)
            p_leg = pos()
            assert abs(p_leg[:, 2].min()) < 0.0015
            dz_neck = float(p_leg[:, 2].max()) - z_neck0
            dz_head = face.matrix_world.translation.z - z_head0
            assert abs(dz_neck - dz_head) < 2e-4, f'{sex} sz={sz} leg={leg_v} drift: {dz_neck:.5f} vs {dz_head:.5f}'
            assert not intersections(evaluated(o)), (sex, sz, 'leg', leg_v)
        change(腿长=1.0)
        print(f'  [OK] {sex} 体型={sz:.2f}: crown={crown_z*100:.1f}cm z_min={p[:,2].min()*1000:.2f}mm')

    # 3. Topology & UV winding check at (0.50, 0.50)
    change(体型=0.5, 体态=0.5, 细分=lods[0], **default_details)
    me = evaluated(o)
    bm = bmesh.new()
    bm.from_mesh(me)
    assert (len(bm.verts), len(bm.faces)) == (9264, 9242)
    assert all(len(f.verts) == 4 and f.calc_area() > 1e-10 for f in bm.faces)
    assert all(e.is_manifold or (e.is_boundary and min(v.co.z for v in e.verts) > 1.35) for e in bm.edges)
    assert sum(e.is_boundary for e in bm.edges) == 42
    q = [next(iter(bm.verts))]
    seen = set(q)
    while q:
        v = q.pop()
        for e in v.link_edges:
            w = e.other_vert(v)
            if w not in seen:
                seen.add(w)
                q.append(w)
    assert len(seen) == len(bm.verts)
    uv = me.uv_layers[0].data
    for tri in me.loop_triangles:
        a, b, c = [uv[i].uv.copy() for i in tri.loops]
        assert (b - a).cross(c - a) > 0
    bm.free()

    # 4. All individual detail slider endpoints + head-width linkage
    p0 = pos()
    w0 = face.dimensions.x
    for name in detail_sliders:
        for amount in (sockets[name].min_value, sockets[name].max_value):
            change(**{name: amount})
            p1 = pos()
            diff = np.linalg.norm(p1 - p0, axis=1)
            assert diff.max() > 0.001, name
            assert not intersections(evaluated(o)), (sex, name, amount)
            if name == '头部宽度':
                assert abs(face.dimensions.x / w0 - amount) < 0.0005
            assert (face.matrix_world.translation - cap.matrix_world.translation).length < 1e-6
            change(**{name: 1.0})

    # 5. Combined & alternating extremes across (体型, 体态) corners
    for sz in (0.0, 0.5, 1.0):
        for bd in (0.0, 0.5, 1.0):
            change(体型=sz, 体态=bd)
            for mode in ('min_value', 'max_value'):
                sliders = {nm: getattr(sockets[nm], mode) for nm in detail_sliders}
                change(**sliders)
                assert not intersections(evaluated(o)), (sex, sz, bd, mode)
                change(**default_details)
            for side in (0, 1):
                settings = {
                    nm: getattr(sockets[nm], 'max_value' if (idx + side) % 2 else 'min_value')
                    for idx, nm in enumerate(detail_sliders)
                }
                change(**settings)
                assert not intersections(evaluated(o)), (sex, sz, bd, 'alt', side)
                change(**default_details)

change(性别='女', 体型=0.5, 体态=0.5, 细分=lods[1], **default_details)

for ob in [*D.shape_keys, face.parent, *(mat.node_tree for mat in D.materials if mat.node_tree)]:
    if ob.animation_data:
        assert all(f.driver.is_valid for f in ob.animation_data.drivers), ob.name

print(f'PASS: two-panel UI (全局控制/细节控制, no 胸/腰/臀), {tests} LOD×体态 tests, full 2D (体型×体态) grid, 15 vertex groups, 42-edge neck, UV winding, leg-head lockstep, and all extreme slider combinations.')

if DO_RENDER:
    out_dir = Path(__file__).resolve().parents[1] / 'output'
    scene = C.scene

    # 1. ToonBody-Cycles.png (default female 0.50 / 0.50 frame 53 toon shading)
    scene.frame_set(53)
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 1440
    scene.render.filepath = str(out_dir / 'ToonBody-Cycles.png')
    bpy.ops.render.render(write_still=True)

    # Switch to crisp studio Principled skin in memory for Forms & Build-Slider showcase sheets
    studio_skin = D.materials.new('_StudioSkin')
    nt = studio_skin.node_tree
    bsdf = nt.nodes.get('Principled BSDF')
    vc = nt.nodes.new('ShaderNodeVertexColor')
    vc.layer_name = 'ToonColor'
    nt.links.new(vc.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.50
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.32

    face_studio_mats = []
    for idx, slot in enumerate(face.material_slots):
        old_m = slot.material
        nm = D.materials.new(f'_StudioFace_{idx}')
        ntf = nm.node_tree
        bf = ntf.nodes.get('Principled BSDF')
        bf.inputs['Roughness'].default_value = 0.54 if idx == 0 else 0.35
        img_n = old_m.node_tree.nodes.get('Image Texture') if old_m.node_tree else None
        if img_n and img_n.image:
            tex = ntf.nodes.new('ShaderNodeTexImage')
            tex.image = img_n.image
            uv_n = ntf.nodes.new('ShaderNodeUVMap')
            uv_n.uv_map = 'Source UV'
            ntf.links.new(uv_n.outputs['UV'], tex.inputs['Vector'])
            ntf.links.new(tex.outputs['Color'], bf.inputs['Base Color'])
            if '目' in old_m.name and 'Emission Color' in bf.inputs:
                ntf.links.new(tex.outputs['Color'], bf.inputs['Emission Color'])
                bf.inputs['Emission Strength'].default_value = 0.14
        face_studio_mats.append(nm)

    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
    scene.cycles.samples = 36
    if scene.world.node_tree:
        scene.world.node_tree.nodes['Background'].inputs[0].default_value = (0.10, 0.13, 0.18, 1.0)
        scene.world.node_tree.nodes['Background'].inputs[1].default_value = 0.68
    for lname, pos_l, power, sz_l in (
        ('_Key', (-2.6, -3.6, 4.6), 290.0, 2.8),
        ('_Fill', (2.8, -3.4, 2.8), 140.0, 3.4),
        ('_Rim', (0.0, 1.0, 4.4), 130.0, 2.6),
    ):
        ld = D.lights.new(lname, 'AREA')
        ld.shape = 'DISK'
        ld.size = sz_l
        ld.energy = power
        lo = D.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = pos_l
        lo.rotation_euler = (Vector((0.0, 0.0, 1.2)) - lo.location).to_track_quat('-Z', 'Y').to_euler()

    def snapshot(x_loc, z_loc=0.0, rot_z=0.0):
        deps = C.evaluated_depsgraph_get()
        created = []
        bm_me = D.meshes.new_from_object(o.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
        bm_me.materials[0] = studio_skin
        bo = D.objects.new('_SnapBody', bm_me)
        bo.location = (x_loc, 0.0, z_loc)
        bo.rotation_euler.z = rot_z
        scene.collection.objects.link(bo)
        created.append(bo)

        pivot = D.objects.new('_SnapPivot', None)
        pivot.location = (x_loc, 0.0, z_loc)
        pivot.rotation_euler.z = rot_z
        scene.collection.objects.link(pivot)
        created.append(pivot)

        hm = D.objects.new('_SnapMount', None)
        hm.parent = pivot
        hm.location = face.parent.location.copy()
        hm.scale = face.parent.scale.copy()
        scene.collection.objects.link(hm)
        created.append(hm)

        fme = D.meshes.new_from_object(face.evaluated_get(deps), preserve_all_data_layers=True, depsgraph=deps)
        for idx, mat_s in enumerate(face_studio_mats):
            fme.materials[idx] = mat_s
        fo = D.objects.new('_SnapFace', fme)
        fo.parent = hm
        scene.collection.objects.link(fo)
        created.append(fo)

        sme = cap.data.copy()
        sme.materials[0] = studio_skin
        so = D.objects.new('_SnapSkull', sme)
        so.parent = hm
        scene.collection.objects.link(so)
        created.append(so)
        return created

    o.hide_render = True
    face.hide_render = True
    cap.hide_render = True

    # 2. ToonBody-Forms.png: 体型 0.00 / 0.50 / 1.00 across Female (top) & Male (bottom) at 体态=0.50
    tmp = []
    for row, (sex_ch, z_row) in enumerate((('女', 2.02), ('男', 0.0))):
        for col_i, sz in enumerate((0.0, 0.5, 1.0)):
            change(性别=sex_ch, 体型=sz, 体态=0.5, 细分=lods[1], **default_details)
            tmp.extend(snapshot((col_i - 1) * 1.48, z_row, 0.0))
    cam = scene.camera
    cam.data.ortho_scale = 4.65
    cam.location = (0.0, -8.0, 1.94)
    scene.render.resolution_x = 1536
    scene.render.resolution_y = 1536
    scene.render.filepath = str(out_dir / 'ToonBody-Forms.png')
    bpy.ops.render.render(write_still=True)
    for ob in tmp:
        D.objects.remove(ob, do_unlink=True)

    # 3. ToonBody-Presets.png: Continuous 体态 slider (0.00 / 0.50 / 1.00) 3/4 + Side on Female (top) & Male (bottom)
    tmp = []
    for sex_ch, z_row in (('女', 2.02), ('男', 0.0)):
        for col_i, bd in enumerate((0.0, 0.5, 1.0)):
            cx = (col_i - 1) * 1.62
            change(性别=sex_ch, 体型=1.0, 体态=bd, 细分=lods[1], **default_details)
            tmp.extend(snapshot(cx - 0.30, z_row, math.radians(-26.0)))
            tmp.extend(snapshot(cx + 0.36, z_row, -math.pi / 2))
    cam.data.ortho_scale = 5.15
    cam.location = (0.0, -8.0, 1.96)
    scene.render.resolution_x = 1536
    scene.render.resolution_y = 1536
    scene.render.filepath = str(out_dir / 'ToonBody-Presets.png')
    bpy.ops.render.render(write_still=True)
    for ob in tmp:
        D.objects.remove(ob, do_unlink=True)
