"""High-aesthetic HM08 nude base-body sculptor (v2, calibrated to FrancisSwimsuit & Endministrator).

Key improvements over legacy fit_chen.py / nude_archetypes.py:
- Replaces all narrow Gaussian bumps and hard-threshold `if` jumps with C2 natural
  cubic splines + C2 quintic broad anatomical fields + volume-preserving Taubin fairing.
- Female sculpting calibrated directly against `庄方宜-FrancisSwimsuit.pmx` (read-only
  reference measurements only — 100% CC0 HM08 9,264v/9,242q topology & UVMap):
  graceful arched lumbar S-curve, full lifted round teardrop bust, ultra-sleek waist,
  lush rounded lifted peach glutes & full upper-outer thighs tapering to slim calves.
- Continuous `体态` axis (0.00..1.00) with gender-authentic semantics:
  - Female: 0.00 slender low-fat -> 0.50 balanced anime -> 1.00 FrancisSwimsuit lush curvy
  - Male:   0.00 slim bishounen  -> 0.50 athletic toned -> 1.00 muscular broad heroic
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DATA = Path(__file__).resolve().parents[1] / 'reference' / 'HM08'


def linear(x: float, keys: list[tuple[float, float]]) -> float:
    for (a, s), (b, t) in zip(keys, keys[1:]):
        if x <= b:
            return s + (t - s) * max(0.0, (x - a) / (b - a))
    return keys[-1][1]


def read_base():
    """Read MakeHuman HM08 body quad cage (9,264 verts / 9,242 quads / 42-edge neck rim)."""
    verts, uv, faces = [], [], []
    joints = defaultdict(set)
    edges, opp = defaultdict(set), defaultdict(set)
    group = ''
    for line in (DATA / 'hm08.obj').read_text().splitlines():
        row = line.split()
        if not row:
            continue
        if row[0] == 'v':
            verts.append(tuple(map(float, row[1:])))
        elif row[0] == 'vt':
            uv.append(tuple(map(float, row[1:3])))
        elif row[0] == 'g':
            group = row[1]
        elif row[0] == 'f':
            ids = [int(i.split('/')[0]) - 1 for i in row[1:]]
            if group != 'body':
                joints[group].update(ids)
                continue
            assert len(ids) == 4
            faces.append((ids, [int(i.split('/')[1]) - 1 for i in row[1:]]))
            for i, index in enumerate(ids):
                edges[index].update((ids[i - 1], ids[(i + 1) % 4]))
                opp[index].add(ids[(i + 2) % 4])
    rim = [789, 791]
    while True:
        a, b = rim[-2:]
        options = edges[b] - opp[a] - {a}
        assert len(options) == 1
        w = options.pop()
        if w == rim[0]:
            break
        assert w not in rim
        rim.append(w)
    assert len(rim) == 42
    keep = set(rim)
    q = [min(edges, key=lambda i: verts[i][1])]
    while q:
        i = q.pop()
        if i not in keep:
            keep.add(i)
            q.extend(edges[i] - keep)
    keep = sorted(keep)
    lookup = {old: i for i, old in enumerate(keep)}
    polys, coords = [], []
    for ids, tex in faces:
        if all(i in lookup for i in ids):
            polys.append(tuple(lookup[i] for i in ids))
            coords.extend(uv[i] for i in tex)
    assert len(polys) == 9242 and len(keep) == 9264
    return np.array(verts), joints, keep, polys, coords


def collect_reference_audit() -> dict:
    """Record SHA-256 hashes of CC0 HM08 source files and any local read-only PMX references."""
    def sha256(p: Path) -> str:
        h = hashlib.sha256()
        with p.open('rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
        return h.hexdigest().upper()

    hm08_files = {}
    for name in ('hm08.obj', 'asian-female-young.target', 'asian-male-young.target'):
        p = DATA / name
        if p.is_file():
            hm08_files[name] = sha256(p)

    ref_root = DATA.parent
    pmx_refs = []
    if ref_root.is_dir():
        for pmx in sorted(ref_root.rglob('*.pmx')):
            pmx_refs.append({'file': pmx.name, 'sha256': sha256(pmx)})
    return {'hm08': hm08_files, 'local_pmx_refs': pmx_refs}


def natural_cubic_spline(x, y, xq):
    x, y, xq = map(lambda a: np.asarray(a, dtype=np.float64), (x, y, xq))
    h = np.diff(x)
    n = len(x)
    A = np.zeros((n, n), dtype=np.float64)
    b = np.zeros(n, dtype=np.float64)
    A[0, 0] = A[-1, -1] = 1.0
    for i in range(1, n - 1):
        A[i, i - 1], A[i, i], A[i, i + 1] = h[i - 1], 2.0 * (h[i - 1] + h[i]), h[i]
        b[i] = 6.0 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])
    M = np.linalg.solve(A, b)
    xq_c = np.clip(xq, x[0], x[-1])
    i = np.clip(np.searchsorted(x, xq_c) - 1, 0, n - 2)
    t = xq_c - x[i]
    hh = h[i]
    return (
        y[i]
        + ((y[i + 1] - y[i]) / hh - hh * (2.0 * M[i] + M[i + 1]) / 6.0) * t
        + (M[i] / 2.0) * t ** 2
        + ((M[i + 1] - M[i]) / (6.0 * hh)) * t ** 3
    )


def smoothstep(a: float, b: float, x: float) -> float:
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def quintic(x: float, c: float, r: float) -> float:
    """C2-continuous compactly supported bell centered at c with half-width r."""
    u = abs(x - c) / max(r, 1e-6)
    if u >= 1.0:
        return 0.0
    t = 1.0 - u
    return t * t * t * (10.0 * u * u + 5.0 * u + 1.0)


def spherical_dome(x: float, z: float, cx: float, cz: float, rx: float, rz: float, power: float = 0.62) -> float:
    """Smooth rounded hemisphere/teardrop dome (plump and round, NEVER a pointy cone)."""
    r = math.hypot((x - cx) / max(rx, 1e-6), (z - cz) / max(rz, 1e-6))
    if r >= 1.0:
        return 0.0
    # Smooth C2 blend to zero at rim while keeping full round crown inside r < 0.75
    core = (1.0 - r * r) ** power
    rim = smoothstep(1.0, 0.72, r)
    return core * rim


@dataclass(frozen=True)
class SizeAnchor:
    code: str
    sex: str            # '女' or '男'
    grade: str          # '小型', '中型', '高挑'
    bare_crown_mm: float
    bare_head_mm: float
    # Barefoot vertical landmarks (mm): foot=0, ankle, knee, crotch, hip, waist, chest, shoulder, neck_base, chin
    ankle: float
    knee: float
    crotch: float
    hip: float
    waist: float
    chest: float
    shoulder: float
    neck_base: float
    chin: float
    # Joint spans & limbs (mm)
    sh_x: float         # single-side shoulder cap target X
    upper_arm: float
    fore_arm: float
    hand_len: float
    arm_angle_deg: float
    # Base scale multipliers
    w_scale: float
    d_scale: float
    arm_rad_scale: float
    hand_scale: float
    head_w_mul: float
    target_w: float     # HM08 adult sex target blend weight

    @property
    def is_male(self) -> bool:
        return self.sex == '男'

    @property
    def neck_top(self) -> float:
        return self.chin + self.bare_head_mm * 0.30


# Barefoot size anchors (0.00 = A Compact, 0.50 = B Medium, 1.00 = C Tall)
SIZE_ANCHORS: dict[str, tuple[SizeAnchor, SizeAnchor, SizeAnchor]] = {
    '女': (
        SizeAnchor(
            code='FA', sex='女', grade='小型',
            bare_crown_mm=1425.0, bare_head_mm=214.0,
            ankle=65.0, knee=432.0, crotch=722.0, hip=796.0,
            waist=944.0, chest=1048.0, shoulder=1124.0, neck_base=1180.0, chin=1211.0,
            sh_x=130.0, upper_arm=196.0, fore_arm=182.0, hand_len=104.0, arm_angle_deg=37.0,
            w_scale=0.815, d_scale=0.810, arm_rad_scale=0.77, hand_scale=0.82, head_w_mul=1.00, target_w=0.75,
        ),
        SizeAnchor(
            code='FB', sex='女', grade='中型',
            bare_crown_mm=1656.0, bare_head_mm=248.0,
            ankle=75.0, knee=514.0, crotch=850.0, hip=936.0,
            waist=1104.0, chest=1222.0, shoulder=1302.0, neck_base=1366.0, chin=1408.0,
            sh_x=148.0, upper_arm=226.0, fore_arm=224.0, hand_len=118.0, arm_angle_deg=36.0,
            w_scale=0.960, d_scale=0.965, arm_rad_scale=0.90, hand_scale=0.95, head_w_mul=1.00, target_w=1.00,
        ),
        SizeAnchor(
            code='FC', sex='女', grade='高挑',
            bare_crown_mm=1735.0, bare_head_mm=238.0,
            ankle=78.0, knee=548.0, crotch=910.0, hip=994.0,
            waist=1162.0, chest=1284.0, shoulder=1376.0, neck_base=1448.0, chin=1497.0,
            sh_x=152.0, upper_arm=238.0, fore_arm=240.0, hand_len=124.0, arm_angle_deg=36.0,
            w_scale=1.000, d_scale=1.000, arm_rad_scale=0.89, hand_scale=0.96, head_w_mul=0.99, target_w=1.00,
        ),
    ),
    '男': (
        SizeAnchor(
            code='MA', sex='男', grade='小型',
            bare_crown_mm=1470.0, bare_head_mm=228.0,
            ankle=67.0, knee=442.0, crotch=720.0, hip=790.0,
            waist=946.0, chest=1060.0, shoulder=1142.0, neck_base=1200.0, chin=1242.0,
            sh_x=154.0, upper_arm=212.0, fore_arm=192.0, hand_len=112.0, arm_angle_deg=36.5,
            w_scale=0.805, d_scale=0.805, arm_rad_scale=0.76, hand_scale=0.83, head_w_mul=1.02, target_w=0.65,
        ),
        SizeAnchor(
            code='MB', sex='男', grade='中型',
            bare_crown_mm=1705.0, bare_head_mm=254.0,
            ankle=77.0, knee=518.0, crotch=848.0, hip=924.0,
            waist=1106.0, chest=1240.0, shoulder=1336.0, neck_base=1404.0, chin=1451.0,
            sh_x=184.0, upper_arm=244.0, fore_arm=236.0, hand_len=130.0, arm_angle_deg=35.5,
            w_scale=0.940, d_scale=0.935, arm_rad_scale=0.90, hand_scale=0.93, head_w_mul=1.03, target_w=0.90,
        ),
        SizeAnchor(
            code='MC', sex='男', grade='高挑',
            bare_crown_mm=1785.0, bare_head_mm=262.0,
            ankle=81.0, knee=540.0, crotch=890.0, hip=968.0,
            waist=1158.0, chest=1298.0, shoulder=1400.0, neck_base=1474.0, chin=1523.0,
            sh_x=196.0, upper_arm=258.0, fore_arm=250.0, hand_len=138.0, arm_angle_deg=35.0,
            w_scale=1.000, d_scale=1.000, arm_rad_scale=0.97, hand_scale=0.98, head_w_mul=1.04, target_w=1.00,
        ),
    ),
}

_HM08_CACHE = None


def _hm08():
    global _HM08_CACHE
    if _HM08_CACHE is None:
        verts, joints, keep, polys, uv = read_base()
        tf = np.loadtxt(DATA / 'asian-female-young.target')
        tm = np.loadtxt(DATA / 'asian-male-young.target')
        _HM08_CACHE = (verts, joints, keep, polys, uv, tf, tm)
    return _HM08_CACHE


def _norm_z_anchor(z_mm: float, anc: SizeAnchor) -> float:
    """Normalized anatomical height [0..1] for cross-size landmark consistency."""
    ks = [0.0, anc.ankle, anc.knee, anc.crotch, anc.hip, anc.waist, anc.chest, anc.shoulder, anc.neck_base, anc.neck_top]
    vs = [0.0, 0.050, 0.352, 0.583, 0.637, 0.745, 0.823, 0.882, 0.928, 1.000]
    return float(np.interp(z_mm, ks, vs))


def taubin_fair(
    bm: bmesh.types.BMesh,
    iters: int,
    lam: float,
    neck_z_guard: float,
    wr_x_guard: float,
    arm_weights: list[float],
):
    """Volume-preserving Taubin fairing: removes HM08 realistic skin pits & rib creases
    while preserving bust/glute/muscle volume, 42-edge neck rim, hands, and toes.
    """
    mu = -(lam + 0.012)
    movable = []
    for v in bm.verts:
        if v.is_boundary or v.co.z > neck_z_guard:
            continue
        # Keep hands & fingers crisp
        if arm_weights[v.index] > 0.6 and abs(v.co.x) > wr_x_guard:
            continue
        # Keep toes & foot plantar contour crisp
        if v.co.z < 0.045:
            continue
        movable.append(v)

    for _ in range(iters):
        for factor in (lam, mu):
            deltas = {}
            for v in movable:
                nbrs = [e.other_vert(v) for e in v.link_edges]
                if not nbrs:
                    continue
                avg = sum((w.co for w in nbrs), Vector()) / len(nbrs)
                deltas[v] = (avg - v.co) * factor
            for v, d in deltas.items():
                v.co += d


def untangle_local_overlaps(bm: bmesh.types.BMesh) -> int:
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)
    hits = [(a, b) for a, b in bvh.overlap(bvh) if a < b and not (set(bm.faces[a].verts) & set(bm.faces[b].verts))]
    for _ in range(6):
        if not hits:
            break
        bad = set()
        for a, b in hits:
            bad.update(bm.faces[a].verts)
            bad.update(bm.faces[b].verts)
        bmesh.ops.smooth_vert(bm, verts=[v for v in bad if not v.is_boundary], factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bvh = BVHTree.FromBMesh(bm)
        hits = [(a, b) for a, b in bvh.overlap(bvh) if a < b and not (set(bm.faces[a].verts) & set(bm.faces[b].verts))]
    return len(hits)


class SculptedBody:
    """Build one silky-smooth anime HM08 nude body for a given (SizeAnchor, build_t in [0..1]).

    build_t (体态):
      - Female: 0.00 slender low-fat <-> 0.50 standard anime <-> 1.00 FrancisSwimsuit lush curvy
      - Male:   0.00 slim bishounen  <-> 0.50 athletic toned <-> 1.00 muscular heroic
    """

    def __init__(self, anc: SizeAnchor, build_t: float = 0.5):
        self.anc = anc
        self.build_t = float(build_t)
        verts, joints, keep, self.polys, self.uv, tf, tm = _hm08()
        base = verts.copy()
        m = anc.is_male
        if m:
            base[tm[:, 0].astype(int)] += tm[:, 1:] * anc.target_w
        else:
            base[tf[:, 0].astype(int)] += tf[:, 1:] * anc.target_w

        joint = lambda k: Vector(base[list(joints['joint-l-' + k])].mean(axis=0))
        sh_j, el_j, wr_j = joint('shoulder'), joint('elbow'), joint('hand')
        kn_j, an_j = joint('knee'), joint('ankle')
        pel_j = Vector(base[list(joints['joint-pelvis'])].mean(axis=0))
        sp2_j = Vector(base[list(joints['joint-spine-2'])].mean(axis=0))
        sp1_j = Vector(base[list(joints['joint-spine-1'])].mean(axis=0))
        nk_j = Vector(base[list(joints['joint-neck'])].mean(axis=0))

        y_min = float(base[keep, 1].min())
        y_max = float(base[keep, 1].max())
        crotch_y = pel_j.y - (0.86 if m else 0.77)

        y_knots = np.array([y_min, an_j.y, kn_j.y, crotch_y, pel_j.y, sp2_j.y, sp1_j.y - 0.35, sh_j.y, nk_j.y, y_max])
        z_knots = np.array([
            0.0, anc.ankle, anc.knee, anc.crotch, anc.hip,
            anc.waist, anc.chest, anc.shoulder, anc.neck_base, anc.neck_top,
        ])
        zn_knots = np.array([0.0, 0.050, 0.352, 0.583, 0.637, 0.745, 0.823, 0.882, 0.928, 1.000])

        # Continuous `体态` interpolation weights: b in [-1 (0.00), 0 (0.50), +1 (1.00)]
        b_signed = (self.build_t - 0.5) * 2.0
        w_low = max(0.0, -b_signed)   # 0.00 slender/slim
        w_hi = max(0.0, b_signed)     # 1.00 lush (F) / muscular (M)

        # Arm A-pose target joints (male shoulders widen naturally with `体态`!)
        rad = math.radians(anc.arm_angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        if m:
            sh_x_eff = anc.sh_x + (-20.0 * w_low + 18.0 * w_hi) * anc.w_scale
            arm_rad_eff = 93.0 * anc.arm_rad_scale * (1.0 - 0.14 * w_low + 0.17 * w_hi)
        else:
            # Feminine shoulders stay delicate & sleek even at lush 1.00 (FrancisSwimsuit look!)
            sh_x_eff = anc.sh_x + (-5.0 * w_low + 1.5 * w_hi) * anc.w_scale
            arm_rad_eff = 87.0 * anc.arm_rad_scale * (1.0 - 0.10 * w_low + 0.07 * w_hi)
        hand_rad_eff = (92.0 if m else 90.0) * anc.hand_scale

        sh_dst = Vector((sh_x_eff, anc.shoulder - (5.0 if m else 3.0), 2.0))
        el_dst = Vector((sh_dst.x + anc.upper_arm * ca, sh_dst.y - anc.upper_arm * sa, 6.0))
        wr_dst = Vector((el_dst.x + anc.fore_arm * ca, el_dst.y - anc.fore_arm * sa, -15.0))
        src_arm = [sh_j, el_j, wr_j]
        dst_arm = [sh_dst, el_dst, wr_dst]

        def seg_fn(i: int):
            A = src_arm[i + 1] - src_arm[i]
            B = dst_arm[i + 1] - dst_arm[i]
            ax = A.normalized()
            rot = A.rotation_difference(B)

            def xf(p: Vector) -> Vector:
                rel = p - src_arm[i]
                along = rel.dot(ax)
                if i == 1 and along > A.length:
                    th = smoothstep(0.0, 0.35, along - A.length)
                    rs = arm_rad_eff + (hand_rad_eff - arm_rad_eff) * th
                    beyond = along - A.length
                    perp = rel - ax * along
                    return dst_arm[i] + rot @ (perp * rs + ax * (B.length + beyond * hand_rad_eff))
                # Gentle biceps/deltoid taper on upper arm for muscular male
                rad_local = arm_rad_eff
                if i == 0 and m and w_hi > 0.0:
                    u_arm = min(1.0, max(0.0, along / max(A.length, 1e-4)))
                    rad_local *= 1.0 + 0.14 * w_hi * (quintic(u_arm, 0.18, 0.25) + 0.75 * quintic(u_arm, 0.56, 0.30))
                delta = (B.length / A.length - rad_local) * min(A.length, max(0.0, along))
                return dst_arm[i] + rot @ (rel * rad_local + ax * delta)

            return xf

        up_fn, lo_fn = seg_fn(0), seg_fn(1)

        # Precompute C2 vertical & radial splines for all kept vertices
        raw_pts = base[keep]
        z_all = natural_cubic_spline(y_knots, z_knots, raw_pts[:, 1])
        zn_all = np.clip(np.interp(z_all, z_knots, zn_knots), 0.0, 1.0)

        # ---- C2 SPLINE ENVELOPES ----
        if not m:
            # Female width & depth splines (calibrated directly to FrancisSwimsuit at 1.00):
            # knots = [foot, ankle, knee, crotch, hip, waist, chest, shoulder, neck_base, neck_top]
            wr_mid = np.array([86.0, 74.0, 79.0, 91.0, 94.0, 82.0, 88.0, 89.0, 74.0, 72.0])
            wr_low = np.array([84.0, 71.0, 74.0, 82.0, 84.0, 82.0, 83.0, 85.0, 71.0, 70.0])
            wr_hi  = np.array([86.0, 73.0, 81.0, 96.5, 97.5, 81.0, 91.0, 89.0, 73.0, 72.0])

            dp_mid = np.array([89.0, 77.0, 82.0, 92.0, 93.0, 81.0, 96.0, 91.0, 77.0, 76.0])
            dp_low = np.array([87.0, 74.0, 76.0, 83.0, 84.0, 78.0, 85.0, 86.0, 74.0, 74.0])
            dp_hi  = np.array([89.0, 77.0, 84.0, 97.0, 98.0, 80.0, 101.0, 92.0, 77.0, 76.0])

            wr_k = (wr_mid + (wr_low - wr_mid) * w_low + (wr_hi - wr_mid) * w_hi) * anc.w_scale
            dp_k = (dp_mid + (dp_low - dp_mid) * w_low + (dp_hi - dp_mid) * w_hi) * anc.d_scale

            # Graceful arched lumbar S-curve (balanced & sensual, never hyper-lordotic!)
            cy_mid = np.array([0.48, 0.44, 0.30, 0.25, 0.24, 0.40, 0.44, 0.30, 0.30, 0.34])
            cy_low = np.array([0.48, 0.44, 0.30, 0.28, 0.26, 0.33, 0.36, 0.28, 0.30, 0.34])
            cy_hi  = np.array([0.48, 0.44, 0.30, 0.22, 0.22, 0.48, 0.51, 0.31, 0.30, 0.34])
            cy_k = cy_mid + (cy_low - cy_mid) * w_low + (cy_hi - cy_mid) * w_hi

            ins_k = np.array([38.0, 34.0, 21.0, 6.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]) * anc.w_scale
            nk_k  = np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.96, 0.77, 0.84])
        else:
            # Male width & depth splines:
            # 0.00 = slim youthful bishounen, 0.50 = athletic adult, 1.00 = muscular heroic!
            wr_mid = np.array([88.0, 78.0, 82.0, 87.0, 88.0, 90.0, 102.0, 106.0, 82.0, 78.0])
            wr_low = np.array([85.0, 73.0, 75.0, 79.0, 80.0, 81.0, 88.0, 92.0, 76.0, 74.0])
            wr_hi  = np.array([90.0, 81.0, 87.0, 95.0, 96.0, 100.0, 113.0, 116.0, 90.0, 83.0])

            dp_mid = np.array([90.0, 80.0, 83.0, 88.0, 89.0, 90.0, 96.0, 97.0, 86.0, 80.0])
            dp_low = np.array([87.0, 75.0, 77.0, 80.0, 81.0, 81.0, 85.0, 87.0, 79.0, 76.0])
            dp_hi  = np.array([92.0, 84.0, 88.0, 95.0, 96.0, 99.0, 104.0, 105.0, 92.0, 83.0])

            wr_k = (wr_mid + (wr_low - wr_mid) * w_low + (wr_hi - wr_mid) * w_hi) * anc.w_scale
            dp_k = (dp_mid + (dp_low - dp_mid) * w_low + (dp_hi - dp_mid) * w_hi) * anc.d_scale

            cy_k = np.array([0.28, 0.25, 0.08, 0.14, 0.15, 0.07, 0.09, 0.09, 0.14, 0.22])
            ins_k = np.array([46.0, 42.0, 28.0, 8.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]) * anc.w_scale
            nk_k  = np.array([1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.98, 0.84, 0.89])

        wr_all = natural_cubic_spline(zn_knots, wr_k, zn_all)
        dp_all = natural_cubic_spline(zn_knots, dp_k, zn_all)
        cy_all = natural_cubic_spline(zn_knots, cy_k, zn_all)
        ins_all = np.maximum(0.0, natural_cubic_spline(zn_knots, ins_k, zn_all))
        nk_all = natural_cubic_spline(zn_knots, nk_k, zn_all)

        # ---- VERTEX TRANSFORM + C2 ANATOMICAL SCULPTING ----
        self.points: list[Vector] = []
        self.arm_weights: list[float] = []
        self.part_groups: list[str] = []
        ws, ds = anc.w_scale, anc.d_scale

        for idx, raw in enumerate(raw_pts):
            x, y, d = float(raw[0]), float(raw[1]), float(raw[2])
            sgn = 1.0 if x >= 0.0 else -1.0
            ax = abs(x)
            z = float(z_all[idx])
            zn = float(zn_all[idx])

            a = ax * float(wr_all[idx]) - float(ins_all[idx]) * smoothstep(0.0, 0.82, ax)
            b = (float(cy_all[idx]) - d) * float(dp_all[idx])

            # Joint-space A-pose arm blend (strict leg guard y < pelvis - 1.0)
            p = Vector((ax, y, d))
            if y < pel_j.y - 1.0:
                aw = 0.0
            else:
                thr = sh_j.x - 0.18 + 0.96 * smoothstep(sh_j.y - 0.74, sh_j.y - 1.80, y)
                aw = smoothstep(thr, thr + 0.84, ax)
                if y < sh_j.y - 1.02 and ax > 2.05 + 0.30 * m:
                    aw = 1.0
                if y < sh_j.y - 0.90 and ax < 1.72 + 0.18 * m:
                    aw = 0.0
            eb = smoothstep(-0.43, 0.49, (p - el_j).dot((wr_j - sh_j).normalized()))
            limb = up_fn(p).lerp(lo_fn(p), eb)
            limb.z *= -1.0

            pt = Vector((a, z, b)).lerp(limb, aw)
            X, Z, Y = pt.x, pt.y, pt.z
            trunk_w = 1.0 - aw

            # Smooth C2 neck cylinder transition
            X *= float(nk_all[idx]) * trunk_w + aw

            zn2 = _norm_z_anchor(Z, anc)
            xn = X / max(0.5, ws)
            front = smoothstep(8.0 * ds, -55.0 * ds, Y)
            back = smoothstep(-8.0 * ds, 50.0 * ds, Y)
            inner_guard = smoothstep(14.0, 46.0, xn)

            if not m:
                # ---- FEMALE SCULPTING (FrancisSwimsuit calibrated at build_t=1.00!) ----
                # 0. Graceful diagonal neck-to-shoulder trapezius transition (zero coat-hanger shelf)
                w_ftrap = spherical_dome(xn, zn2, 56.0, 0.902, 58.0, 0.040, power=0.62) * trunk_w
                Z += (5.5 - 1.5 * w_low + 2.0 * w_hi) * ds * w_ftrap

                # 1. TRUE FULL ROUNDED TEARDROP BUST (soft round crown + plump lower globe + natural cleavage)
                dome_main  = spherical_dome(xn, zn2, 54.0, 0.806, 60.0, 0.058, power=0.38) * front * trunk_w
                dome_lower = spherical_dome(xn, zn2, 56.0, 0.786, 62.0, 0.044, power=0.40) * front * trunk_w
                dome_up    = spherical_dome(xn, zn2, 52.0, 0.838, 56.0, 0.052, power=0.58) * front * trunk_w
                dome_in    = spherical_dome(xn, zn2, 30.0, 0.806, 34.0, 0.048, power=0.50) * front * trunk_w

                bust_fwd = (15.5 - 26.0 * w_low + 19.0 * w_hi) * ds
                bust_up  = (3.5 - 2.5 * w_low + 4.0 * w_hi) * ds
                bust_lat = (4.0 - 3.0 * w_low + 6.5 * w_hi) * ws

                Y -= (
                    bust_fwd * dome_main
                    + (0.56 * max(0.0, bust_fwd)) * dome_lower
                    + (0.36 * bust_fwd) * dome_up
                    + (0.34 * max(0.0, bust_fwd)) * dome_in
                )
                Z += bust_up * dome_up - (0.22 * max(0.0, bust_fwd)) * dome_lower
                X += bust_lat * (dome_main + 0.5 * dome_lower) * smoothstep(38.0, 90.0, xn)

                # 2. Sleek natural hourglass waist (~172mm at 0.50, ~164mm at 1.00 — exact FrancisSwimsuit!)
                w_waist = quintic(zn2, 0.742, 0.088) * trunk_w
                waist_in = (-4.0 + 4.0 * w_low - 3.0 * w_hi) * ws
                X += waist_in * w_waist * smoothstep(18.0, 82.0, xn)
                Y -= (5.0 - 4.0 * w_low + 6.5 * w_hi) * ds * quintic(zn2, 0.735, 0.085) * back * trunk_w

                # 3. Lush rounded hips & full upper-outer thigh sweep (exact FrancisSwimsuit ~342mm @ 1.00!)
                w_hip_lat = quintic(zn2, 0.592, 0.120) * trunk_w * inner_guard
                hip_add = (5.0 - 8.0 * w_low + 7.0 * w_hi) * ws
                X += hip_add * w_hip_lat * smoothstep(65.0, 145.0, xn)

                w_uth = quintic(zn2, 0.492, 0.130) * trunk_w * inner_guard
                X += (4.0 - 6.0 * w_low + 7.5 * w_hi) * ws * w_uth * smoothstep(72.0, 138.0, xn)

                # 4. ROUNDED LIFTED PEACH GLUTES (plump spherical dome, smooth round curve)
                gl_dome = spherical_dome(xn, zn2, 62.0, 0.614, 78.0, 0.092, power=0.50) * back * trunk_w * inner_guard
                glute_back = (13.5 - 10.5 * w_low + 14.5 * w_hi) * ds
                glute_lift = (5.0 - 3.5 * w_low + 6.0 * w_hi) * ds
                Y += glute_back * gl_dome
                Z += glute_lift * gl_dome

                # Smooth feminine calf fullness & slender ankle
                w_calf = quintic(zn2, 0.255, 0.110) * trunk_w * inner_guard
                X += (3.0 - 2.5 * w_low + 3.0 * w_hi) * ws * w_calf * smoothstep(55.0, 105.0, xn)
                Y += (3.5 - 2.5 * w_low + 4.0 * w_hi) * ds * w_calf * back
            else:
                # ---- MALE SCULPTING (0.00 slim bishounen <-> 0.50 athletic <-> 1.00 muscular heroic!) ----
                # 1. Strong angled trapezius bridge (eliminates horizontal coat-hanger shoulder) + rounded deltoid
                w_trap_hi = spherical_dome(xn, zn2, 64.0, 0.904, 68.0, 0.042, power=0.58) * trunk_w
                w_trap_br = spherical_dome(xn, zn2, 108.0, 0.892, 66.0, 0.036, power=0.62) * trunk_w
                Z += (12.5 - 6.0 * w_low + 15.0 * w_hi) * ds * w_trap_hi
                Z += (6.5 - 3.5 * w_low + 8.5 * w_hi) * ds * w_trap_br
                Y += (4.0 - 2.5 * w_low + 7.0 * w_hi) * ds * w_trap_hi * back

                w_delt = spherical_dome(xn, zn2, 178.0, 0.866, 68.0, 0.056, power=0.56)
                X += (8.0 - 9.0 * w_low + 14.0 * w_hi) * ws * w_delt
                Z += (1.5 - 1.5 * w_low + 3.5 * w_hi) * ds * w_delt * smoothstep(-25.0, 35.0, Z - anc.shoulder + 12.0)

                # 2. Broad, FLAT-FRONTED heroic pectoral slab (high clavicle-to-pec vertical plane, NEVER breast-like!)
                front_flat = smoothstep(10.0 * ds, -20.0 * ds, Y)
                w_pec_plate = (
                    smoothstep(0.784, 0.806, zn2) * (1.0 - smoothstep(0.864, 0.902, zn2))
                    * smoothstep(10.0, 38.0, xn) * (1.0 - smoothstep(126.0, 174.0, xn))
                    * front_flat * trunk_w
                )
                # Fill upper clavicular chest so side profile forms a clean vertical plane instead of a pointed apex
                w_clav_fill = (
                    smoothstep(0.828, 0.858, zn2) * (1.0 - smoothstep(0.885, 0.916, zn2))
                    * (1.0 - smoothstep(118.0, 165.0, xn))
                    * front_flat * trunk_w
                )
                # Subtle lower-pec undercut crease (tight muscular line, never protruding mound)
                w_pec_low = (
                    quintic(zn2, 0.782, 0.016)
                    * smoothstep(16.0, 50.0, xn) * (1.0 - smoothstep(115.0, 155.0, xn))
                    * front_flat * trunk_w
                )
                pec_fwd = (4.5 - 4.0 * w_low + 6.8 * w_hi) * ds
                Y -= pec_fwd * w_pec_plate
                Y -= (0.72 * max(0.0, pec_fwd) + 2.5 * w_hi * ds) * w_clav_fill
                Y += (0.20 * max(0.0, pec_fwd)) * w_pec_low
                # Upper-back scapular thickness to balance broad chest front-to-back
                w_uback = quintic(zn2, 0.848, 0.068) * (1.0 - smoothstep(110.0, 168.0, xn)) * back * trunk_w
                Y += (4.0 - 3.0 * w_low + 8.5 * w_hi) * ds * w_uback

                # 3. Wide latissimus dorsi V-taper (back & upper sides)
                w_lat = quintic(zn2, 0.810, 0.088) * smoothstep(75.0, 148.0, xn) * trunk_w
                X += (6.0 - 8.0 * w_low + 13.0 * w_hi) * ws * w_lat
                Y += (5.0 - 4.0 * w_low + 10.0 * w_hi) * ds * w_lat * back

                # 4. Taut muscular core, obliques & V-line (waist widens cleanly with muscle at 1.00!)
                w_core = quintic(zn2, 0.722, 0.095) * trunk_w
                Y -= (4.0 - 3.2 * w_low + 8.0 * w_hi) * ds * w_core * front_flat * (1.0 - smoothstep(68.0, 118.0, xn))
                Y += (1.8 - 1.4 * w_low + 3.0 * w_hi) * ds * w_core * front_flat * quintic(xn, 0.0, 14.0)
                X += (0.0 - 8.0 * w_low + 11.0 * w_hi) * ws * w_core * smoothstep(40.0, 120.0, xn)

                # 5. Firm tight male glutes & sleek athletic legs
                w_mgl = spherical_dome(xn, zn2, 62.0, 0.600, 66.0, 0.075, power=0.60) * back * trunk_w * inner_guard
                Y += (4.5 - 3.5 * w_low + 7.0 * w_hi) * ds * w_mgl
                Z += (2.5 - 2.0 * w_low + 4.5 * w_hi) * ds * w_mgl

                w_quad = quintic(zn2, 0.470, 0.145) * trunk_w * inner_guard
                X += (4.5 - 6.0 * w_low + 9.0 * w_hi) * ws * w_quad * smoothstep(68.0, 130.0, xn)
                Y -= (4.5 - 3.5 * w_low + 7.5 * w_hi) * ds * w_quad * front * quintic(xn, 88.0, 48.0)

                w_mcalf = quintic(zn2, 0.255, 0.110) * trunk_w * inner_guard
                X += (3.0 - 3.0 * w_low + 6.0 * w_hi) * ws * w_mcalf * smoothstep(55.0, 105.0, xn)
                Y += (4.0 - 3.0 * w_low + 7.0 * w_hi) * ds * w_mcalf * back

            # Foot toe splay stabilization
            if zn2 < 0.09:
                X += 0.050 * max(0.0, -Y) * smoothstep(0.09, 0.05, zn2)

            self.points.append(Vector((sgn * X * 0.001, Y * 0.001, Z * 0.001)))
            self.arm_weights.append(aw)
            self.part_groups.append(
                ('手掌与手指' if X > dst_arm[2].x - 7.0 * anc.hand_scale else '上肢')
                if aw > 0.48
                else ('颈部' if zn2 > 0.915 else '足' if zn2 < 0.068 else '腿' if zn2 < 0.585 else '躯干')
            )

        # Build smoothed Blender mesh in memory to run Taubin fairing & exact grounding
        self.mesh_coords = self._fair_and_ground(wr_dst.x * 0.001)
        self.joints_m = self._compute_joints_m(sh_dst, el_dst, wr_dst)

    def _fair_and_ground(self, wr_x_m: float) -> np.ndarray:
        anc = self.anc
        me = bpy.data.meshes.new('_tmp_sculpt')
        me.from_pydata(self.points, [], self.polys)
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()

        # Global volume-preserving Taubin fairing: silky-smooth zero-pit anime surface!
        taubin_fair(
            bm,
            iters=9 if not anc.is_male else 7,
            lam=0.46 if not anc.is_male else 0.42,
            neck_z_guard=(anc.neck_top - 32.0) * 0.001,
            wr_x_guard=wr_x_m - 0.014,
            arm_weights=self.arm_weights,
        )

        # Extra subtle Laplacian pass specifically over sternum/chest/abdomen to kill any HM08 rib/navel pit
        for _ in range(4 if not anc.is_male else 3):
            patch = [
                v for v in bm.verts
                if not v.is_boundary
                and self.arm_weights[v.index] < 0.25
                and anc.hip * 0.001 < v.co.z < anc.neck_base * 0.001
                and abs(v.co.x) < 0.14 * anc.w_scale
            ]
            if patch:
                bmesh.ops.smooth_vert(bm, verts=patch, factor=0.35, use_axis_x=True, use_axis_y=True, use_axis_z=True)

        # Ground both forefoot & heel cleanly to Z = 0.000
        min_z = min(v.co.z for v in bm.verts)
        for v in bm.verts:
            v.co.z -= min_z

        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        ov = untangle_local_overlaps(bm)
        assert ov == 0, f'{anc.code} (build={self.build_t}) still has {ov} overlaps!'

        # Final re-ground after untangle
        min_z2 = min(v.co.z for v in bm.verts)
        for v in bm.verts:
            v.co.z -= min_z2

        coords = np.array([v.co[:] for v in bm.verts], dtype=np.float32)
        bm.free()
        bpy.data.meshes.remove(me)
        return coords

    def _compute_joints_m(self, sh_dst: Vector, el_dst: Vector, wr_dst: Vector) -> dict[str, list[float]]:
        anc = self.anc
        pts = self.mesh_coords
        rad = math.radians(anc.arm_angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)

        def leg_xy(z_m: float):
            mask = (pts[:, 0] > 0.01) & (pts[:, 0] < 0.22) & (np.abs(pts[:, 2] - z_m) < 0.025)
            if mask.sum() < 4:
                return (0.075 * anc.w_scale, 0.0)
            return (float(pts[mask, 0].mean()), float(pts[mask, 1].mean()))

        hip_x, hip_y = leg_xy(anc.hip * 0.001)
        knee_x, knee_y = leg_xy(anc.knee * 0.001)
        ank_x, ank_y = leg_xy(anc.ankle * 0.001)
        foot_mask = (pts[:, 0] > 0.01) & (pts[:, 2] < 0.05)
        toe_y = float(pts[foot_mask, 1].min()) if foot_mask.sum() else -0.14

        sh_jx = (sh_dst.x - 36.0 * anc.w_scale) * 0.001
        sh_jy, sh_jz = 0.004, anc.shoulder * 0.001
        el_jx, el_jy, el_jz = el_dst.x * 0.001, -el_dst.z * 0.001, el_dst.y * 0.001
        wr_jx, wr_jy, wr_jz = wr_dst.x * 0.001, -wr_dst.z * 0.001, wr_dst.y * 0.001
        ht_x = (wr_dst.x + anc.hand_len * ca) * 0.001
        ht_y = -wr_dst.z * 0.001
        ht_z = (wr_dst.y - anc.hand_len * sa) * 0.001

        j = {
            'Pelvis': [0.0, hip_y, anc.hip * 0.001],
            'Spine': [0.0, hip_y * 0.5, anc.waist * 0.001],
            'Chest': [0.0, 0.0, anc.chest * 0.001],
            'Neck': [0.0, 0.008, anc.neck_base * 0.001],
            'Head': [0.0, 0.004, (anc.chin + anc.bare_head_mm * 0.22) * 0.001],
            'Crown': [0.0, 0.0, anc.bare_crown_mm * 0.001],
        }
        for side, sgn in (('L', 1.0), ('R', -1.0)):
            j[f'{side}_Shoulder'] = [sgn * sh_jx, sh_jy, sh_jz]
            j[f'{side}_Elbow'] = [sgn * el_jx, el_jy, el_jz]
            j[f'{side}_Wrist'] = [sgn * wr_jx, wr_jy, wr_jz]
            j[f'{side}_HandTip'] = [sgn * ht_x, ht_y, ht_z]
            j[f'{side}_Hip'] = [sgn * hip_x, hip_y, anc.hip * 0.001]
            j[f'{side}_Knee'] = [sgn * knee_x, knee_y, anc.knee * 0.001]
            j[f'{side}_Ankle'] = [sgn * ank_x, ank_y, anc.ankle * 0.001]
            j[f'{side}_Toe'] = [sgn * (ank_x + 0.006), toe_y * 0.86, 0.014]
        return {k: [round(x, 5) for x in v] for k, v in j.items()}

    def build_mesh(self, mesh_name: str) -> bpy.types.Mesh:
        anc = self.anc
        me = bpy.data.meshes.new(mesh_name)
        me.from_pydata(self.mesh_coords.tolist(), [], self.polys)
        assert not me.validate(verbose=True)
        uv = me.uv_layers.new(name='UVMap')
        for i, p in enumerate(self.uv):
            uv.data[i].uv = p
        for f in me.polygons:
            f.use_smooth = True

        # Paint soft, silky anime skin ToonColor vertex attribute
        tint = me.color_attributes.new(name='ToonColor', type='FLOAT_COLOR', domain='CORNER')
        me.color_attributes.active_color = tint
        shades = []
        el_x = abs(self.joints_m['L_Elbow'][0])
        wr_x = abs(self.joints_m['L_Wrist'][0])
        for i, v in enumerate(me.vertices):
            x, y, z = v.co
            zn = _norm_z_anchor(z * 1000.0, anc)
            limb = self.arm_weights[i]
            hand = smoothstep(wr_x * 0.88, wr_x * 1.03, abs(x)) * limb
            front = smoothstep(0.005, -0.065 * anc.d_scale, y)
            warm = 0.055 * quintic(zn, 0.34, 0.08) + 0.028 * quintic(zn, 0.07, 0.06)
            warm += limb * (0.048 * quintic(abs(x), el_x, 0.065) + 0.055 * hand)
            warm += 0.024 * quintic(zn, 0.86, 0.12) * front
            shade = 0.036 * quintic(zn, 0.93, 0.06)
            if not anc.is_male:
                shade += 0.024 * quintic(zn, 0.775, 0.032) * front * (0.5 + 0.5 * self.build_t)
            shade += 0.055 * quintic(abs(x) / max(0.5, anc.w_scale), 0.0, 0.015) * quintic(zn, 0.71, 0.022) * front
            if self.part_groups[i] in ('手掌与手指', '足'):
                shade += 0.014
            shades.append((0.662 * (1.0 - shade), 0.410 * (1.0 - warm - shade), 0.348 * (1.0 - 0.95 * warm - shade), 1.0))
        for lp in me.loops:
            tint.data[lp.index].color = shades[lp.vertex_index]
        me.update()
        return me

    def populate_vertex_groups(self, obj: bpy.types.Object) -> None:
        anc = self.anc
        me = obj.data
        part_vgs = {nm: obj.vertex_groups.new(name='部位 · ' + nm) for nm in ('颈部', '躯干', '上肢', '手掌与手指', '腿', '足')}
        g_vgs = {
            nm: obj.vertex_groups.new(name='衣物区 · ' + nm)
            for nm in ('上装躯干', '胸部', '腰部', '臀胯', '衣袖', '手套', '裤腿_大腿', '裤腿_小腿', '鞋袜')
        }
        wr_x = abs(self.joints_m['L_Wrist'][0])
        sh_x = abs(self.joints_m['L_Shoulder'][0])

        for i, v in enumerate(me.vertices):
            x, y, z = v.co
            ax = abs(x)
            zn = _norm_z_anchor(z * 1000.0, anc)
            limb = self.arm_weights[i]
            part_vgs[self.part_groups[i]].add([i], 1.0, 'REPLACE')

            torso = (1.0 - limb) * smoothstep(0.58, 0.65, zn) * (1.0 - smoothstep(0.90, 0.94, zn))
            chest = (1.0 - limb) * smoothstep(0.75, 0.81, zn) * (1.0 - smoothstep(0.86, 0.91, zn))
            waist = (1.0 - limb) * smoothstep(0.66, 0.72, zn) * (1.0 - smoothstep(0.76, 0.82, zn))
            hip = (1.0 - limb) * smoothstep(0.50, 0.59, zn) * (1.0 - smoothstep(0.66, 0.73, zn))
            glove = limb * smoothstep(wr_x * 0.90, wr_x * 1.02, ax)
            sleeve = limb * smoothstep(sh_x * 0.92, sh_x * 1.25, ax) * (1.0 - glove)
            thigh = (1.0 - limb) * smoothstep(0.32, 0.39, zn) * (1.0 - smoothstep(0.56, 0.62, zn))
            shin = (1.0 - limb) * smoothstep(0.05, 0.09, zn) * (1.0 - smoothstep(0.32, 0.38, zn))
            shoe = (1.0 - limb) * (1.0 - smoothstep(0.06, 0.10, zn))

            for key, w in (
                ('上装躯干', torso), ('胸部', chest), ('腰部', waist), ('臀胯', hip),
                ('衣袖', sleeve), ('手套', glove), ('裤腿_大腿', thigh), ('裤腿_小腿', shin), ('鞋袜', shoe),
            ):
                if w > 1e-4:
                    g_vgs[key].add([i], float(w), 'REPLACE')
