"""Build the unified parametric ToonBody.blend nude base-body maker (v2, Blender 5.2).

Powered by `nude_sculpt_v2.py` (C2 natural cubic splines + rounded spherical-teardrop
domes + volume-preserving Taubin fairing), calibrated against `庄方宜-FrancisSwimsuit.pmx`
for lush, silky-smooth female curves and athletic-to-heroic male musculature.

Modifier UI (two clean panels):
- 全局控制:
    - 性别 (Menu: 女 / 男)
    - 体型 (Float 0.00..1.00, default 0.50: 0.00 小型 ↔ 0.50 中型 ↔ 1.00 高挑)
    - 体态 (Float 0.00..1.00, default 0.50:
            女 = 女性化/丰腴程度 [0.00 清瘦 ↔ 0.50 标准 ↔ 1.00 丰腴曲线];
            男 = 男性化/肌肉与肩腰宽程度 [0.00 清瘦 ↔ 0.50 精干 ↔ 1.00 强壮])
    - 细分 (Menu: LOD 0 / LOD 1 / LOD 2)
- 细节控制 (sex-agnostic universal proportion controls; 胸围/腰围/臀围 removed):
    - 肩宽, 手臂长度, 手臂粗细, 腿长, 腿粗, 身体宽度, 头部宽度

Run in a fresh Blender 5.2 process:
  blender -b --factory-startup --disable-autoexec --python-exit-code 1 \
      -P Data/261206-Toon/body/workflow/build_toonbody.py -- <output.blend>
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector

WORKFLOW_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(WORKFLOW_DIR))

from nude_sculpt_v2 import (  # noqa: E402
    SIZE_ANCHORS,
    SculptedBody,
    _norm_z_anchor,
    collect_reference_audit,
    linear,
    smoothstep as S,
    smoothstep,
)

D, C = bpy.data, bpy.context
ROOT = WORKFLOW_DIR.parents[1]

target = Path(sys.argv[sys.argv.index('--') + 1]).resolve()
assert target.suffix == '.blend' and not target.exists(), target
assert not D.filepath, 'Run with --factory-startup and no .blend argument'

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = C.scene
scene.name = 'ToonBody'
scene.unit_settings.system = 'METRIC'
scene.world = D.worlds.new('Toon · 棚拍')

main_col = D.collections.new('ToonBody')
scene.collection.children.link(main_col)
host_col = D.collections.new('宿主')
main_col.children.link(host_col)
skel_col = D.collections.new('参照骨架')
main_col.children.link(skel_col)

body = D.objects.new('ToonBody', D.meshes.new('ToonBody · 控制器'))
main_col.objects.link(body)
mod = body.modifiers.new('身体原型', 'NODES')
body['身体来源'] = 'MakeHuman HM08 · v2 样条顺滑连续素体（参考 FrancisSwimsuit / 男管理员）'
body['版型'] = '赤足 A 姿裸模 · 单网格连续体型 × 连续体态（0.00–1.00）'
body['衣物层接口'] = '9,264 点 / 9,242 四边面 / 统一 UVMap / 15 组部位与衣物区顶点组'

# --- Build Geometry Nodes controller with two UI panels: 全局控制 / 细节控制 ---
tree = D.node_groups.new('ToonBody · 素体与细分', 'GeometryNodeTree')
tree.is_modifier = True
tree.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')

panel_global = tree.interface.new_panel('全局控制', default_closed=False)
panel_detail = tree.interface.new_panel('细节控制', default_closed=False)

lods = ('LOD 0 · 原笼', 'LOD 1 · 常规', 'LOD 2 · 精细')

# Panel 1: 全局控制 (性别 / 体型 / 体态 / 细分)
for name, stype, lo, hi, default, desc in [
    ('性别', 'NodeSocketMenu', 0, 0, 0, '切换女 / 男两套共享 HM08 拓扑的单网格宿主'),
    ('体型', 'NodeSocketFloat', 0.0, 1.0, 0.5, '连续体型大小：0.00 小型(A) ↔ 0.50 中型(B，衣物绑定基准) ↔ 1.00 高挑(C)'),
    ('体态', 'NodeSocketFloat', 0.0, 1.0, 0.5, '女：女性化与丰腴曲线程度（0 清瘦 ↔ 0.5 标准 ↔ 1.0 丰腴）；男：男性化程度（肌肉量、肩宽与腰腹核心，0 清瘦 ↔ 0.5 精干 ↔ 1.0 强壮）'),
    ('细分', 'NodeSocketMenu', 0, 0, 0, '身体 Catmull-Clark 细分级别，头面保持原样'),
]:
    item = tree.interface.new_socket(name=name, in_out='INPUT', socket_type=stype, parent=panel_global)
    if stype == 'NodeSocketFloat':
        item.min_value, item.max_value, item.default_value = lo, hi, default
    item.description = desc

# Panel 2: 细节控制 (universal sex-agnostic proportion controls; 胸围/腰围/臀围 removed)
detail_specs = [
    ('肩宽', 0.85, 1.15, '肩宽与上肢外扩倍率（不夹腋），1.00 为预设原值'),
    ('手臂长度', 0.85, 1.15, '沿手臂轴向伸缩，手掌与手指保持原比例'),
    ('手臂粗细', 0.80, 1.20, '沿手臂横截面缩放，手腕之前平滑衰减'),
    ('腿长', 0.85, 1.15, '腿段纵向比例，脚底锁定 Z=0 且头面同步升降'),
    ('腿粗', 0.80, 1.20, '大腿与小腿围度缩放，保护大腿内侧间隙'),
    ('身体宽度', 0.88, 1.12, '整体横向宽度倍率，不改变头宽'),
    ('头部宽度', 0.85, 1.15, '头部与颈口横向宽度倍率'),
]
for name, lo, hi, desc in detail_specs:
    item = tree.interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocketFloat', parent=panel_detail)
    item.min_value, item.max_value, item.default_value = lo, hi, 1.0
    item.description = desc

float_names = ('体型', '体态', '肩宽', '手臂长度', '手臂粗细', '腿长', '腿粗', '身体宽度', '头部宽度')
float_attrs = ('size', 'build', 'shoulder', 'arm_length', 'arm_girth', 'leg_length', 'leg_girth', 'body_width', 'head_width')

colors = ((0.12, 0.28, 0.50), (0.13, 0.33, 0.25), (0.41, 0.22, 0.09), (0.43, 0.19, 0.36))


def add_node(g, kind, x, y, label='', col=None):
    n = g.nodes.new(kind)
    n.location = (x, y)
    n.width = 210
    n.label = label
    if col is not None:
        n.use_custom_color = True
        n.color = colors[col]
    return n


def add_menu(group, socket, labels, data, x, y, title):
    n = add_node(group, 'GeometryNodeMenuSwitch', x, y, title, 2)
    n.data_type = data
    n.enum_items.clear()
    for lb in labels:
        n.enum_items.new(lb)
    group.links.new(socket, n.inputs['Menu'])
    return n


def bell_f(z: float, c: float, w: float) -> float:
    return math.exp(-((z - c) / w) ** 2)


# --- Build the 2 unified HM08 host meshes using nude_sculpt_v2 ---
host_data = {}

for sex_ch in ('女', '男'):
    ancA, ancB, ancC = SIZE_ANCHORS[sex_ch]
    sbA = SculptedBody(ancA, 0.50)
    sbB = SculptedBody(ancB, 0.50)
    sbC = SculptedBody(ancC, 0.50)
    sbB_low = SculptedBody(ancB, 0.00)
    sbB_hi = SculptedBody(ancB, 1.00)

    meB = sbB.build_mesh(f'HM08 连续素体 · {sex_ch}')

    # Measure neck mid-Y at chin level for exact head-mount alignment across A / B / C
    neck_y_abc = []
    for anc, pts_arr in ((ancA, sbA.mesh_coords), (ancB, sbB.mesh_coords), (ancC, sbC.mesh_coords)):
        cz = anc.chin * 0.001
        mask = np.abs(pts_arr[:, 2] - cz) < 0.022
        ys = pts_arr[mask, 1]
        neck_y_abc.append(float(0.5 * (ys.min() + ys.max())))

    obj = D.objects.new('宿主 · ' + sex_ch, meB)
    host_col.objects.link(obj)
    obj.hide_render = True
    sbB.populate_vertex_groups(obj)

    host_data[sex_ch] = {
        'obj': obj,
        'anchors': (ancA, ancB, ancC),
        'sculpts': (sbA, sbB, sbC),
        'ptsA': sbA.mesh_coords,
        'ptsC': sbC.mesh_coords,
        'pts_build_low': sbB_low.mesh_coords,
        'pts_build_hi': sbB_hi.mesh_coords,
        'neck_y': neck_y_abc,
    }

# --- Wire Geometry Nodes tree ---
inp = add_node(tree, 'NodeGroupInput', -980, 200)
out = add_node(tree, 'NodeGroupOutput', 980, 200)
link = tree.links.new

sex_sw = add_menu(tree, inp.outputs['性别'], ('女', '男'), 'GEOMETRY', -340, 200, '读取变形后的连续宿主')
lod_sw = add_menu(tree, inp.outputs['细分'], lods, 'INT', 290, 560, '身体 · 细分级别')
for i, nm in enumerate(lods):
    lod_sw.inputs[nm].default_value = i

for i, nm in enumerate(('女', '男')):
    n = add_node(tree, 'GeometryNodeObjectInfo', -660, 650 - 375 * i, '宿主 · ' + nm, 0)
    n.inputs['Object'].default_value = D.objects['宿主 · ' + nm]
    link(n.outputs['Geometry'], sex_sw.inputs[nm])

record = D.node_groups.new('ToonBody · 记录体型参数', 'GeometryNodeTree')
record.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
for name, st in [('Geometry', 'Geometry')] + [(k, 'Float') for k in float_names]:
    record.interface.new_socket(name=name, in_out='INPUT', socket_type='NodeSocket' + st)
ri = add_node(record, 'NodeGroupInput', 0, 0)
ro = add_node(record, 'NodeGroupOutput', 3200, 0)
prev = ri.outputs['Geometry']
for i, (name, key) in enumerate(zip(float_names, float_attrs)):
    n = add_node(record, 'GeometryNodeStoreNamedAttribute', 270 * (i + 1), 0, name, 3)
    n.data_type = 'FLOAT'
    n.inputs['Name'].default_value = 'toonbody_' + key
    record.links.new(prev, n.inputs['Geometry'])
    record.links.new(ri.outputs[name], n.inputs['Value'])
    prev = n.outputs['Geometry']
record.links.new(prev, ro.inputs[0])

attr_n = add_node(tree, 'GeometryNodeGroup', -25, 200, '输出比例属性', 3)
attr_n.node_tree = record
link(sex_sw.outputs[0], attr_n.inputs[0])
for name in float_names:
    link(inp.outputs[name], attr_n.inputs[name])

sub_n = add_node(tree, 'GeometryNodeSubdivisionSurface', 610, 200, 'Catmull-Clark · 保持脸部独立', 1)
link(attr_n.outputs[0], sub_n.inputs['Mesh'])
link(lod_sw.outputs[0], sub_n.inputs['Level'])
link(sub_n.outputs[0], out.inputs[0])

for name, default in [('性别', '女'), ('细分', lods[1])]:
    tree.interface.items_tree[name].default_value = default
mod.node_group = tree
C.view_layer.update()


def set_input(name, val):
    getattr(mod.properties.inputs, tree.interface.items_tree[name].identifier).value = val


for name, val in [('性别', '女'), ('细分', lods[1]), ('体型', 0.5), ('体态', 0.5)]:
    set_input(name, val)
for name in float_names[2:]:
    set_input(name, 1.0)


def enum_id(switch, key: str) -> int:
    return int(switch.inputs[key].identifier.split('_')[-1])


def drive(ob, path: str, expr: str, variables: dict[str, str], index: int | None = None):
    assert len(expr) < 240, f'Driver expression exceeds safe length ({len(expr)}): {expr}'
    fc = ob.driver_add(path) if index is None else ob.driver_add(path, index)
    dr = fc.driver
    for var_name, sock_name in variables.items():
        v = dr.variables.new()
        v.name = var_name
        if sock_name.startswith('@sk:'):
            sk_key = sock_name[4:]
            v.targets[0].id_type = 'KEY'
            v.targets[0].id = D.objects['宿主 · 女'].data.shape_keys
            v.targets[0].data_path = f'key_blocks["{sk_key}"].value'
        else:
            v.targets[0].id = body
            v.targets[0].data_path = (
                'modifiers["身体原型"].properties.inputs.'
                + tree.interface.items_tree[sock_name].identifier
                + '.value'
            )
    dr.expression = expr


# --- Build pure vertex-space Shape Keys on both hosts ---
LEG_STRETCH_B = {'女': 0.6870, '男': 0.7100}
leg_ratios_map = {}

for sex_ch in ('女', '男'):
    hd = host_data[sex_ch]
    obj = hd['obj']
    me = obj.data
    ancA, ancB, ancC = hd['anchors']
    sbA, sbB, sbC = hd['sculpts']
    m = ancB.is_male
    me.materials.append(None)

    leg_B = ancB.hip - ancB.ankle
    lrA = (ancA.hip - ancA.ankle) / leg_B
    lrC = (ancC.hip - ancC.ankle) / leg_B
    leg_ratios_map[sex_ch] = (lrA, 1.0, lrC)

    obj.shape_key_add(name='Basis')

    # 1-2. Continuous `体型` (0.00 Compact <-> 0.50 Medium <-> 1.00 Tall)
    skA = obj.shape_key_add(name='体型 · 小型 (0.00)', from_mix=False)
    skC = obj.shape_key_add(name='体型 · 高挑 (1.00)', from_mix=False)
    skA.data.foreach_set('co', np.ascontiguousarray(hd['ptsA'], dtype=np.float32).ravel())
    skC.data.foreach_set('co', np.ascontiguousarray(hd['ptsC'], dtype=np.float32).ravel())
    drive(skA, 'value', 'max(0, 1 - 2 * sz)', {'sz': '体型'})
    drive(skC, 'value', 'max(0, 2 * sz - 1)', {'sz': '体型'})

    scale_sz_expr = '(1.0 - 0.16 * max(0, 1 - 2 * sz) + 0.04 * max(0, 2 * sz - 1))'
    leg_sz_expr = f'(1.0 + ({lrA - 1.0:.6f}) * max(0, 1 - 2 * sz) + ({lrC - 1.0:.6f}) * max(0, 2 * sz - 1))'

    # 3-4. Continuous `体态` (Female: femininity/fullness 0..1; Male: masculinity/musculature 0..1)
    # Lock foot/toe verts below the ankle to Basis so `体态` never introduces toe-untangle drift across `体型` sizes.
    ptsB = sbB.mesh_coords
    zn_B = np.array([_norm_z_anchor(z * 1000.0, ancB) for z in ptsB[:, 2]], dtype=np.float32)
    foot_lock = np.clip((zn_B - 0.035) / (0.068 - 0.035), 0.0, 1.0)
    foot_lock = (foot_lock * foot_lock * (3.0 - 2.0 * foot_lock))[:, None]
    pts_b_low_clean = ptsB + (hd['pts_build_low'] - ptsB) * foot_lock
    pts_b_hi_clean = ptsB + (hd['pts_build_hi'] - ptsB) * foot_lock

    sk_b_low = obj.shape_key_add(name='体态 · 清瘦 (0.00)', from_mix=False)
    sk_b_hi = obj.shape_key_add(name='体态 · 强壮 (1.00)' if m else '体态 · 丰腴 (1.00)', from_mix=False)
    sk_b_low.data.foreach_set('co', np.ascontiguousarray(pts_b_low_clean, dtype=np.float32).ravel())
    sk_b_hi.data.foreach_set('co', np.ascontiguousarray(pts_b_hi_clean, dtype=np.float32).ravel())
    sk_b_low.slider_max = 1.2
    sk_b_hi.slider_max = 1.2
    drive(sk_b_low, 'value', f'max(0, 1 - 2 * bd) * {scale_sz_expr}', {'bd': '体态', 'sz': '体型'})
    drive(sk_b_hi, 'value', f'max(0, 2 * bd - 1) * {scale_sz_expr}', {'bd': '体态', 'sz': '体型'})

    # 5-11. Universal sex-agnostic detail sliders (肩宽 / 手臂 / 腿 / 身体宽度 / 颈部随头宽)
    sk_sh = obj.shape_key_add(name='滑杆 · 肩宽', from_mix=False)
    sk_arm_l = obj.shape_key_add(name='滑杆 · 手臂长度', from_mix=False)
    sk_arm_g = obj.shape_key_add(name='滑杆 · 手臂粗细', from_mix=False)
    sk_leg_l = obj.shape_key_add(name='滑杆 · 腿长', from_mix=False)
    sk_leg_g = obj.shape_key_add(name='滑杆 · 腿粗', from_mix=False)
    sk_bw = obj.shape_key_add(name='滑杆 · 身体宽度', from_mix=False)
    sk_hw = obj.shape_key_add(name='滑杆 · 颈部随头宽', from_mix=False)

    for sk in (sk_sh, sk_arm_l, sk_arm_g, sk_leg_l, sk_leg_g, sk_bw, sk_hw):
        sk.slider_min = -2.0
        sk.slider_max = 2.0

    sh_p = Vector(sbB.joints_m['L_Shoulder'])
    el_p = Vector(sbB.joints_m['L_Elbow'])
    wr_p = Vector(sbB.joints_m['L_Wrist'])
    arm_vec = wr_p - sh_p
    arm_dir = arm_vec.normalized()
    arm_len_m = arm_vec.length
    sh_x, el_x, wr_x = abs(sh_p.x), abs(el_p.x), abs(wr_p.x)
    hip_x = abs(sbB.joints_m['L_Hip'][0])
    knee_x = abs(sbB.joints_m['L_Knee'][0])
    ank_x = abs(sbB.joints_m['L_Ankle'][0])
    ws, ds = ancB.w_scale, ancB.d_scale
    dz_leg_b = LEG_STRETCH_B[sex_ch]

    for i, v in enumerate(me.vertices):
        x, y, z = v.co
        ax = abs(x)
        sgn = 1.0 if x >= 0.0 else -1.0
        zn = _norm_z_anchor(z * 1000.0, ancB)
        limb = sbB.arm_weights[i]
        hand = S(wr_x * 0.88, wr_x * 1.02, ax) * limb
        leg_axis = linear(zn, [(0.0, ank_x), (0.352, knee_x), (0.637, hip_x)])
        inner_guard = S(0.012 * ws, 0.045 * ws, ax)
        arm_cz = linear(ax, [(sh_x, sh_p.z), (el_x, el_p.z), (wr_x, wr_p.z)])

        # 肩宽 (smooth upper shoulder + rigid arm outward shift without axilla fold)
        w_sw = (1.0 - limb) * S(0.73, 0.86, zn) * (1.0 - S(0.90, 0.94, zn))
        sk_sh.data[i].co = (x + x * 0.095 * w_sw + sgn * 0.0135 * ws * limb, y, z)

        # 手臂长度
        p_sym = Vector((ax, y, z))
        along = (p_sym - sh_p).dot(arm_dir)
        reach = min(arm_len_m, max(0.0, along)) * limb * S(sh_x * 0.88, sh_x * 1.25, ax)
        sk_arm_l.data[i].co = (x + sgn * arm_dir.x * reach, y + arm_dir.y * reach, z + arm_dir.z * reach)

        # 手臂粗细
        arm_cy = linear(ax, [(sh_x, sh_p.y), (el_x, el_p.y), (wr_x, wr_p.y)])
        arm_fade = limb * (1.0 - hand) * S(sh_x * 0.95, el_x * 0.85, ax)
        sk_arm_g.data[i].co = (
            x + (z - arm_cz) * 0.42 * sgn * arm_fade,
            y + (y - arm_cy) * arm_fade,
            z + (z - arm_cz) * 0.72 * arm_fade,
        )

        # 腿长 (smooth stretch between ankle & hip; feet stay locked at Z=0, torso/neck rides rigidly)
        leg_t = min(1.0, max(0.0, (zn - 0.058) / 0.515))
        sk_leg_l.data[i].co = (x, y, z + dz_leg_b * leg_t)

        # 腿粗 (radial around femur/tibia axis, guarding inner thigh)
        leg_cy = linear(zn, [(0.0, 0.022), (0.16, 0.026), (0.26, 0.018), (0.352, -0.020), (0.55, -0.005)]) * ds
        leg_w = (1.0 - limb) * S(0.06, 0.16, zn) * (1.0 - S(0.45, 0.60, zn)) * inner_guard
        sk_leg_g.data[i].co = (x + (x - sgn * leg_axis) * 0.56 * leg_w, y + (y - leg_cy) * 0.56 * leg_w, z)

        # 身体宽度 & 颈部随头宽
        neck_w = S(0.91, 0.96, zn) * (1.0 - S(0.075 * ws, 0.145 * ws, ax))
        sk_bw.data[i].co = (x + x * (1.0 - neck_w), y, z)
        sk_hw.data[i].co = (x + x * neck_w, y, z)

    drive(sk_sh, 'value', f'((r - 1.0) / 0.15) * {scale_sz_expr}', {'r': '肩宽', 'sz': '体型'})
    drive(sk_arm_l, 'value', f'(r - 1.0) * {scale_sz_expr}', {'r': '手臂长度', 'sz': '体型'})
    drive(sk_arm_g, 'value', f'(r - 1.0) * {scale_sz_expr}', {'r': '手臂粗细', 'sz': '体型'})
    drive(sk_leg_l, 'value', f'(r - 1.0) * {leg_sz_expr}', {'r': '腿长', 'sz': '体型'})
    drive(sk_leg_g, 'value', f'(r - 1.0) * {scale_sz_expr}', {'r': '腿粗', 'sz': '体型'})
    drive(sk_bw, 'value', '(r - 1.0)', {'r': '身体宽度'})
    drive(sk_hw, 'value', '(r - 1.0)', {'r': '头部宽度'})

    me.update()
    obj.hide_set(True)

body.update_tag()
C.view_layer.update()

# --- Append detachable ToonFace & build matching skull cap ---
face_path = ROOT / 'ToonFace.blend'
assert face_path.is_file(), face_path
with D.libraries.load(str(face_path), link=False) as (src, dest):
    dest.objects = [
        'Chen | Transferred',
        'Chen | Flattened normal source',
        'Eye Light | Volume',
        'Nose Light | Volume',
        'Light Direction',
    ]
face, normals, eye, nose, light = dest.objects
heads_col = D.collections.new('ToonFace · 可拆头面')
main_col.children.link(heads_col)
helpers_col = D.collections.new('ToonFace · 法线与光向')
heads_col.children.link(helpers_col)
for obj in dest.objects:
    (heads_col if obj == face else helpers_col).objects.link(obj)
    if obj != face:
        obj.hide_set(True)
        obj.hide_render = True
face.name = 'ToonFace · 脸'

mount = D.objects.new('头部定位 · 跟随身体', None)
heads_col.objects.link(mount)
mount.parent = body
mount.hide_set(True)
mount.empty_display_size = 0.08
for obj in (face, normals):
    obj.parent = mount
    obj.location.x -= 1.25


def face_border(mesh):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0001)
    start = max((v for v in bm.verts if v.is_boundary), key=lambda v: v.co.z)
    ring = []
    v, last = start, None
    while not ring or v != start:
        ring.append(v.co.copy())
        last, v = v, next(e.other_vert(v) for e in v.link_edges if e.is_boundary and e.other_vert(v) != last)
        assert len(ring) <= 68
    bm.free()
    assert len(ring) == 68
    if ring[1].x < 0:
        ring = ring[:1] + ring[:0:-1]
    return ring


def build_skull(ring):
    center = Vector((0.0, 0.269, 0.19))
    radii = Vector((0.789, 0.948, 1.105))
    pole = Vector((0.0, 1.0, 0.42)).normalized()
    size, steps = len(ring), 14
    verts = list(ring)
    faces = []
    for j in range(1, steps):
        t = j / steps
        for pt in ring:
            d = Vector([(pt[k] - center[k]) / radii[k] for k in range(3)])
            arc = d.normalized().slerp(pole, t)
            r = 1.0 + (d.length - 1.0) * (1.0 - smoothstep(0.0, 0.56, t))
            verts.append(center + Vector([arc[k] * radii[k] * r for k in range(3)]))
        for i in range(size):
            a, b = (j - 1) * size + i, (j - 1) * size + (i + 1) % size
            faces.append((a, b, b + size, a + size))
    end = len(verts)
    verts.append(center + Vector([pole[k] * radii[k] for k in range(3)]))
    for i in range(size):
        faces.append((end - size + i, end - size + (i + 1) % size, end))
    mesh = D.meshes.new('ToonFace · 后脑补面')
    mesh.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    for _ in range(28):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=0.42, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm.verts:
        j, i = divmod(v.index, size)
        if j:
            i = min(i, size - i)
            v.co.z += 0.105 * bell_f(i, 9.5, 2.65) * bell_f(j, 1.6, 3.5)
            v.co.y += 0.086 * bell_f(i, 10.5, 2.2) * bell_f(j, 1.8, 3.1)
            if i <= 13:
                v.co.x *= 1.0 + 0.018 * bell_f(i, 8, 4) * bell_f(j, 2, 3)
                v.co.z += 0.105 * bell_f(i, 3.5, 5.1) * bell_f(j, 4, 3.4)
                v.co.z += 0.012 * bell_f(i, 9.3, 2.5) * bell_f(j, 2.4, 3.0)
            x, y, z = v.co
            radius = math.sqrt((x / 0.822) ** 2 + ((y - 0.224) / 1.03) ** 2 + ((z - 0.28) / 1.015) ** 2)
            if z > 0.24:
                w = smoothstep(0.24, 0.9, z) * smoothstep(0, 3, j)
                v.co = v.co.lerp(Vector((x / radius, 0.224 + (y - 0.224) / radius, 0.28 + (z - 0.28) / radius)), w)
    for _ in range(3):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary and v.co.z > 0.60], factor=0.36, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for v in bm.verts:
        if not v.is_boundary and v.co.z > 0.65:
            x, y, z = v.co
            radial = math.hypot(x / 0.821, (z - 0.28) / 1.012)
            if radial > 1.0:
                v.co = (x / radial, y, 0.28 + (z - 0.28) / radial)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if max(bm.faces, key=lambda f: f.calc_center_median().y).normal.y < 0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
    uv = bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        for lp in f.loops:
            j, i = divmod(lp.vert.index, size)
            theta = 2.0 * math.pi * i / size
            r = 0.48 * (1.0 - j / steps)
            lp[uv].uv = (0.5 + r * math.sin(theta), 0.5 + r * math.cos(theta))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    ob = D.objects.new('ToonFace · 后脑', mesh)
    heads_col.objects.link(ob)
    ob.parent = mount
    ob.vertex_groups.new(name='ToonFace_Rim').add(list(range(size)), 1.0, 'REPLACE')
    return ob


ring = face_border(face.data)
skull = build_skull(ring)
face.vertex_groups.new(name='ToonFace_Rim').add(
    [v.index for v in face.data.vertices if min((v.co - r).length for r in ring) < 0.0001],
    1.0,
    'REPLACE',
)

face_z_min = min(v.co.z for v in face.data.vertices)
skull_z_max = max(v.co.z for v in skull.data.vertices)
head_local_h = skull_z_max - face_z_min


def hm_vals(sex_ch: str):
    hd = host_data[sex_ch]
    out_hm = []
    for anc, ny in zip(hd['anchors'], hd['neck_y']):
        sz = (anc.bare_head_mm * 0.001) / head_local_h
        sx = sz * anc.head_w_mul
        sy = sz
        mz = (anc.bare_crown_mm * 0.001) - skull_z_max * sz
        my = ny - (0.047 if anc.is_male else 0.050) * (sy / 0.109)
        out_hm.append((my, mz, sx, sy, sz))
    return out_hm


hmF = hm_vals('女')
hmM = hm_vals('男')
male_id = enum_id(sex_sw, '男')


def compact_sex_pw(idx: int) -> str:
    fA, fB, fC = hmF[0][idx], hmF[1][idx], hmF[2][idx]
    mA, mB, mC = hmM[0][idx], hmM[1][idx], hmM[2][idx]
    dfA, dfC = fA - fB, fC - fB
    dmB = mB - fB
    dmA = (mA - mB) - dfA
    dmC = (mC - mB) - dfC
    return f'({fB:.5f}+({dfA:.5f})*a+({dfC:.5f})*c+(s=={male_id})*({dmB:.5f}+({dmA:.5f})*a+({dmC:.5f})*c))'


lrF_A, _, lrF_C = leg_ratios_map['女']
lrM_A, _, lrM_C = leg_ratios_map['男']
dFb, dFa, dFc = LEG_STRETCH_B['女'], LEG_STRETCH_B['女'] * (lrF_A - 1.0), LEG_STRETCH_B['女'] * (lrF_C - 1.0)
dMb, dMa, dMc = LEG_STRETCH_B['男'], LEG_STRETCH_B['男'] * (lrM_A - 1.0), LEG_STRETCH_B['男'] * (lrM_C - 1.0)
leg_dz_expr = (
    f'(leg-1)*({dFb:.4f}+({dFa:.4f})*a+({dFc:.4f})*c'
    f'+(s=={male_id})*({dMb - dFb:.4f}+({dMa - dFa:.4f})*a+({dMc - dFc:.4f})*c))'
)

sk_vars = {'s': '性别', 'a': '@sk:体型 · 小型 (0.00)', 'c': '@sk:体型 · 高挑 (1.00)'}
drive(mount, 'location', compact_sex_pw(0), sk_vars, index=1)
drive(mount, 'location', f'{compact_sex_pw(1)}+{leg_dz_expr}', {**sk_vars, 'leg': '腿长'}, index=2)
drive(mount, 'scale', f'{compact_sex_pw(2)}*hw', {**sk_vars, 'hw': '头部宽度'}, index=0)
drive(mount, 'scale', compact_sex_pw(3), sk_vars, index=1)
drive(mount, 'scale', compact_sex_pw(4), sk_vars, index=2)

# --- Continuous 22-landmark reference skeleton (hidden by default) ---
JOINT_ORDER = (
    'Pelvis', 'Spine', 'Chest', 'Neck', 'Head', 'Crown',
    'L_Shoulder', 'L_Elbow', 'L_Wrist', 'L_HandTip',
    'R_Shoulder', 'R_Elbow', 'R_Wrist', 'R_HandTip',
    'L_Hip', 'L_Knee', 'L_Ankle', 'L_Toe',
    'R_Hip', 'R_Knee', 'R_Ankle', 'R_Toe',
)
J_IDX = {k: i for i, k in enumerate(JOINT_ORDER)}
J_EDGES = [
    (J_IDX[a], J_IDX[b]) for a, b in (
        ('Pelvis', 'Spine'), ('Spine', 'Chest'), ('Chest', 'Neck'), ('Neck', 'Head'), ('Head', 'Crown'),
        ('Chest', 'L_Shoulder'), ('L_Shoulder', 'L_Elbow'), ('L_Elbow', 'L_Wrist'), ('L_Wrist', 'L_HandTip'),
        ('Chest', 'R_Shoulder'), ('R_Shoulder', 'R_Elbow'), ('R_Elbow', 'R_Wrist'), ('R_Wrist', 'R_HandTip'),
        ('Pelvis', 'L_Hip'), ('L_Hip', 'L_Knee'), ('L_Knee', 'L_Ankle'), ('L_Ankle', 'L_Toe'),
        ('Pelvis', 'R_Hip'), ('R_Hip', 'R_Knee'), ('R_Knee', 'R_Ankle'), ('R_Ankle', 'R_Toe'),
    )
]
for sex_ch in ('女', '男'):
    sbA, sbB, sbC = host_data[sex_ch]['sculpts']
    ancB = host_data[sex_ch]['anchors'][1]
    lrA, _, lrC = leg_ratios_map[sex_ch]
    dz_leg_b = LEG_STRETCH_B[sex_ch]
    leg_sz_expr = f'(1.0 + ({lrA - 1.0:.6f}) * max(0, 1 - 2 * sz) + ({lrC - 1.0:.6f}) * max(0, 2 * sz - 1))'

    sme = D.meshes.new(f'参照关节 · {sex_ch}')
    sme.from_pydata([sbB.joints_m[k] for k in JOINT_ORDER], J_EDGES, [])
    sob = D.objects.new(f'参照骨架 · {sex_ch}', sme)
    skel_col.objects.link(sob)
    sob.parent = body
    sob.show_in_front = True
    sob.hide_set(True)
    sob.hide_render = True
    sob.shape_key_add(name='Basis')
    ska = sob.shape_key_add(name='小型 (0.00)', from_mix=False)
    skc = sob.shape_key_add(name='高挑 (1.00)', from_mix=False)
    skl = sob.shape_key_add(name='腿长联动', from_mix=False)
    skl.slider_min, skl.slider_max = -2.0, 2.0
    for i, k in enumerate(JOINT_ORDER):
        ska.data[i].co = sbA.joints_m[k]
        skc.data[i].co = sbC.joints_m[k]
        bx, by, bz = sbB.joints_m[k]
        zn = _norm_z_anchor(bz * 1000.0, ancB)
        leg_t = min(1.0, max(0.0, (zn - 0.058) / 0.515))
        skl.data[i].co = (bx, by, bz + dz_leg_b * leg_t)
    drive(ska, 'value', 'max(0, 1 - 2 * sz)', {'sz': '体型'})
    drive(skc, 'value', 'max(0, 2 * sz - 1)', {'sz': '体型'})
    drive(skl, 'value', f'(r - 1.0) * {leg_sz_expr}', {'r': '腿长', 'sz': '体型'})

# --- Preserve ToonBody two-tone skin shader & 1-80 frame lighting ---
skin = D.materials['Chen | Face'].copy()
skin.name = 'ToonBody · 肌色与明暗'
base_color = (0.65, 0.399, 0.335, 1.0)
skin.diffuse_color = base_color
nt = skin.node_tree
mix = nt.nodes['Mix (Legacy)']
tex = nt.nodes['Image Texture']
socket = next(lk.to_socket for lk in nt.links if lk.from_node == tex)
nt.nodes.remove(tex)
socket.default_value = base_color
for sex_ch in ('女', '男'):
    D.objects['宿主 · ' + sex_ch].data.materials[0] = skin
skull.data.materials.append(skin)
for slot in face.material_slots:
    mat = slot.material
    mat.diffuse_color = {
        'Chen | 目': (0.24, 0.095, 0.048, 1),
        'Chen | 睫眉': (0.065, 0.035, 0.034, 1),
        'Chen | 口内': (0.27, 0.065, 0.086, 1),
        'Chen | 目白': (0.99, 0.925, 0.86, 1),
        'Chen | 目HL': (1, 1, 1, 1),
    }.get(mat.name, base_color)
    if mat.node_tree and mat.node_tree.nodes.get('Image Texture'):
        mat.node_tree.nodes.active = mat.node_tree.nodes['Image Texture']


def sample_colors(ob):
    me = ob.data
    layer = me.color_attributes.new(name='ToonColor', type='FLOAT_COLOR', domain='CORNER')
    me.color_attributes.active_color = layer
    cache = {}
    uv = me.uv_layers['Source UV']
    for slot in ob.material_slots:
        img = slot.material.node_tree.nodes['Image Texture'].image
        if img.name not in cache:
            w, h = img.size
            data = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(data)
            rgb = data.reshape(h, w, 4)[:, :, :3]
            cache[img.name] = np.where(rgb < 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    for f in me.polygons:
        img = ob.material_slots[f.material_index].material.node_tree.nodes['Image Texture'].image
        w, h = img.size
        buf = cache[img.name]
        for i in f.loop_indices:
            u, v = uv.data[i].uv
            rgb = buf[int(v * h) % h, int(u * w) % w]
            layer.data[i].color = (*rgb, 1.0)
    return layer


me_f = face.data
custom = [n.vector.copy() for n in me_f.corner_normals]
for poly in me_f.polygons:
    if poly.material_index == 0 and -0.83 < poly.center.z < -0.56 and poly.center.y > 0.08:
        for i in poly.loop_indices:
            if custom[i].dot(poly.normal) < 0.35:
                custom[i] = poly.normal.copy()
me_f.normals_split_custom_set(custom)
colors_face = sample_colors(face)
C.view_layer.update()
eval_face_data = face.evaluated_get(C.evaluated_depsgraph_get()).data
rim_colors, rim_normals = [], []
for pt in ring:
    near = min(face.data.vertices, key=lambda v: (v.co - pt).length)
    idx = next(l.index for l in face.data.loops if l.vertex_index == near.index)
    rim_colors.append(Vector(colors_face.data[idx].color))
    rim_normals.append(eval_face_data.corner_normals[idx].vector.copy())

cap = skull.data
cap_layer = cap.color_attributes.new(name='ToonColor', type='FLOAT_COLOR', domain='CORNER')
cap.color_attributes.active_color = cap_layer
normals_out = []
for lp in cap.loops:
    j, i = divmod(lp.vertex_index, len(ring))
    cap_layer.data[lp.index].color = rim_colors[i].lerp(Vector((0.59, 0.35, 0.295, 1.0)), smoothstep(0, 7, j))
    n = cap.vertices[lp.vertex_index].normal
    if min(i, 68 - i) < 17:
        n = rim_normals[i].lerp(n, smoothstep(0, 4, j)).normalized()
    normals_out.append(n.copy())
cap.normals_split_custom_set(normals_out)

tint_n = add_node(nt, 'ShaderNodeVertexColor', mix.location.x - 330, mix.location.y + 120, '肤色 · ToonColor', 0)
tint_n.layer_name = 'ToonColor'
nt.links.new(tint_n.outputs['Color'], socket)
for mat in (skin, face.material_slots[0].material):
    t = mat.node_tree
    direction = t.nodes['Vector Math'].inputs[0]
    if not direction.is_linked:
        t.links.new(t.nodes['Combine XYZ'].outputs['Vector'], direction)

for lib in list(D.libraries):
    D.libraries.remove(lib)

# --- Render, camera, viewport, and embedded docs ---
scene.frame_end = 80
scene.frame_set(53)
scene.render.engine = 'CYCLES'
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.view_settings.view_transform = 'Standard'
scene.render.resolution_x = 1280
scene.render.resolution_y = 1440
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_depth = '8'
scene.world.color = (0.044, 0.058, 0.085)
if scene.world.node_tree:
    bgn = scene.world.node_tree.nodes.get('Background')
    if bgn:
        bgn.inputs[0].default_value = (0.044, 0.058, 0.085, 1.0)

cam = D.objects.new('正交 · 素体', D.cameras.new('正交 · 素体'))
main_col.objects.link(cam)
cam.data.type = 'ORTHO'
cam.data.ortho_scale = 2.15
cam.location = (0.0, -5.0, 0.94)
cam.rotation_euler.x = math.pi / 2
cam.hide_set(True)
scene.camera = cam
scene.render.filepath = '//body/output/ToonBody-'

body.select_set(True)
C.view_layer.objects.active = body
for area in C.screen.areas:
    if area.type == 'VIEW_3D':
        sp = area.spaces.active
        sp.region_3d.view_perspective = 'ORTHO'
        sp.region_3d.view_rotation = Quaternion((math.sqrt(0.5), math.sqrt(0.5), 0, 0))
        sp.region_3d.view_location = (0.0, 0.0, 0.88)
        sp.region_3d.view_distance = 2.45
        sp.overlay.show_overlays = False
        sp.clip_start = 0.001
        sp.shading.type = 'SOLID'
        sp.shading.color_type = 'VERTEX'
        sp.shading.light = 'STUDIO'
        sp.shading.studio_light = 'paint.sl'
        sp.shading.show_specular_highlight = False
        sp.shading.show_cavity = True
        sp.shading.cavity_type = 'WORLD'
    if area.type == 'PROPERTIES':
        area.spaces.active.context = 'MODIFIER'

doc = D.texts.new('ToonBody · 使用说明与来源')
doc.write(
    '2026-12-21 · HM08 v2 统一连续裸模制作器（参考 庄方宜-FrancisSwimsuit / 男管理员）\n'
    '选中 ToonBody → 修改器「身体原型」：\n'
    '【全局控制】\n'
    '1. 性别：女 / 男两套共享 HM08 拓扑（9,264 点 / 9,242 四边面 / 42 边颈口 / 统一 UVMap）。\n'
    '2. 体型（0.00–1.00）：连续控制身形尺度——0.00 小型 ↔ 0.50 中型（衣物绑定基准）↔ 1.00 高挑。\n'
    '3. 体态（0.00–1.00）：\n'
    '   - 女体：控制女性化特征与丰腴程度（0.00 清瘦低体脂 ↔ 0.50 标准二次元曲线 ↔ 1.00 FrancisSwimsuit 丰腴挺拔胸臀与纤细腰线）。\n'
    '   - 男体：控制男性化程度（0.00 清瘦少年 ↔ 0.50 精干青年 ↔ 1.00 强壮宽肩厚胸肌与核心肌肉量）。\n'
    '4. 细分：LOD 0 / 1 / 2 Catmull-Clark 细分，头面保持原样。\n'
    '【细节控制】\n'
    '仅保留男女通用的比例微调：肩宽、手臂长度、手臂粗细、腿长、腿粗、身体宽度、头部宽度。\n'
    '（已取消仅单性别适配的胸围/腰围/臀围滑杆，由连续体态滑杆统一驱动。）\n'
)
doc.use_fake_user = True

meta_txt = D.texts.new('ToonBody · 连续体型参数.json')
meta_txt.write(json.dumps({
    'version': '2026-12-21 · Unified ToonBody Maker v2 (FrancisSwimsuit + Continuous 体态)',
    'topology': {'vertices': 9264, 'quads': 9242, 'neck_rim_edges': 42},
    'panels': {
        '全局控制': ['性别', '体型', '体态', '细分'],
        '细节控制': ['肩宽', '手臂长度', '手臂粗细', '腿长', '腿粗', '身体宽度', '头部宽度'],
    },
    'anchors': {
        sex_ch: {
            '0.00': {'code': host_data[sex_ch]['anchors'][0].code, 'bare_crown_mm': host_data[sex_ch]['anchors'][0].bare_crown_mm},
            '0.50': {'code': host_data[sex_ch]['anchors'][1].code, 'bare_crown_mm': host_data[sex_ch]['anchors'][1].bare_crown_mm},
            '1.00': {'code': host_data[sex_ch]['anchors'][2].code, 'bare_crown_mm': host_data[sex_ch]['anchors'][2].bare_crown_mm},
        }
        for sex_ch in ('女', '男')
    },
    'reference_audit': collect_reference_audit(),
}, ensure_ascii=False, indent=2))
meta_txt.use_fake_user = True

C.view_layer.update()
assert not D.libraries, f'External libraries remain: {D.libraries[:]}'
assert all(i.packed_file for i in D.images if i.type == 'IMAGE'), 'Unpacked image found'
bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True)
print('SAVED:', target)
