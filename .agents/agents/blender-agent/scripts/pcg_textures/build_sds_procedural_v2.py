"""Build SDS-Procedural-v2: procedural reconstruction of the SDS output flow."""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
OUT = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v2"
BLEND_PATH = OUT / "SDS-Procedural-v2.blend"
PREVIEWS = OUT / "previews"
REPORTS = OUT / "reports"
RECOVERY = OUT / "recovery"

V1_PATH = Path(__file__).with_name("build_sds_procedural.py")
spec = importlib.util.spec_from_file_location("sds_v1", V1_PATH)
v1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v1)

N = v1.N
L = v1.L
def M(tree, op, a, b=None, loc=(0, 0), clamp=False, label=None):
    if isinstance(clamp, str):
        if label is None:
            label = clamp
        clamp = False
    node = N(tree, "ShaderNodeMath", loc, label)
    node.operation = op
    node.use_clamp = clamp
    for index, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (int, float)):
            node.inputs[index].default_value = float(value)
        else:
            L(tree, value, node.inputs[index])
    return node.outputs[0]
def VM(tree, op, a, b=None, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeVectorMath", loc, label)
    node.operation = op
    for index, value in enumerate((a, b)):
        if value is None:
            continue
        if isinstance(value, (tuple, list)):
            node.inputs[index].default_value = value
        else:
            L(tree, value, node.inputs[index])
    return node.outputs["Vector"]
mix_color = v1.mix_color
def noise_fac(tree, vector, scale, detail=6.0, roughness=0.6, distortion=0.0, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeTexNoise", loc, label)
    if vector is not None:
        L(tree, vector, node.inputs["Vector"])
    for name, value in (("Scale", scale), ("Detail", detail), ("Roughness", roughness), ("Distortion", distortion)):
        if isinstance(value, (int, float)):
            node.inputs[name].default_value = float(value)
        else:
            L(tree, value, node.inputs[name])
    node.inputs["Lacunarity"].default_value = 2.0
    return node.outputs["Fac"]


def M3(tree, op, a, b, c, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeMath", loc, label)
    node.operation = op
    for index, value in enumerate((a, b, c)):
        if value is None:
            continue
        if isinstance(value, (int, float)):
            node.inputs[index].default_value = float(value)
        else:
            L(tree, value, node.inputs[index])
    return node.outputs[0]


def vscale(tree, vector, scale, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeVectorMath", loc, label)
    node.operation = "SCALE"
    L(tree, vector, node.inputs["Vector"])
    if isinstance(scale, (int, float)):
        node.inputs["Scale"].default_value = float(scale)
    else:
        L(tree, scale, node.inputs["Scale"])
    return node.outputs["Vector"]


def map_range_node(tree, value, lo, hi, loc=(0, 0), label=None):
    node = N(tree, "ShaderNodeMapRange", loc, label)
    node.interpolation_type = "SMOOTHSTEP"
    L(tree, value, node.inputs["Value"])
    for name, bound in (("From Min", lo), ("From Max", hi)):
        if isinstance(bound, (int, float)):
            node.inputs[name].default_value = float(bound)
        else:
            L(tree, bound, node.inputs[name])
    node.inputs["To Min"].default_value = 0.0
    node.inputs["To Max"].default_value = 1.0
    return node


def smooth(tree, value, lo, hi, loc=(0, 0), label=None):
    return map_range_node(tree, value, lo, hi, loc, label).outputs["Result"]


uv_mapping = v1.uv_mapping
generator_shell = v1.generator_shell
finish_group = v1.finish_group
def bump_from_height(tree, height, strength, distance=0.1, loc=(1000, -400)):
    bump = N(tree, "ShaderNodeBump", loc)
    bump.inputs["Distance"].default_value = float(distance)
    L(tree, height, bump.inputs["Height"])
    if isinstance(strength, (int, float)):
        bump.inputs["Strength"].default_value = float(strength)
    else:
        L(tree, strength, bump.inputs["Strength"])
    return bump.outputs["Normal"]


def ensure_dirs():
    for folder in (OUT, PREVIEWS, REPORTS, RECOVERY):
        folder.mkdir(parents=True, exist_ok=True)
    if BLEND_PATH.exists():
        import datetime
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = RECOVERY / f"{BLEND_PATH.stem}-previous-{stamp}.blend"
        shutil_copy(BLEND_PATH, backup)
        print("BACKUP", backup, flush=True)


def apply_uv(tree, inp):
    _, mapping = uv_mapping(tree)
    scale_xyz = N(tree, "ShaderNodeCombineXYZ", (-2200, 260))
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["X"])
    L(tree, inp.outputs["Scale"], scale_xyz.inputs["Y"])
    scale_xyz.inputs["Z"].default_value = 1.0
    L(tree, scale_xyz.outputs["Vector"], mapping.inputs["Scale"])
    rot_xyz = N(tree, "ShaderNodeCombineXYZ", (-2200, 100))
    L(tree, inp.outputs["Rotation"], rot_xyz.inputs["Z"])
    L(tree, rot_xyz.outputs["Vector"], mapping.inputs["Rotation"])
    return mapping.outputs["Vector"]


def white_noise(tree, vector, loc=(0, 0), label=None, w=0.0):
    node = N(tree, "ShaderNodeTexWhiteNoise", loc, label)
    node.noise_dimensions = "4D"
    L(tree, vector, node.inputs["Vector"])
    node.inputs["W"].default_value = float(w)
    return node.outputs["Value"]


def cell_random(tree, col, row, seed, loc=(0, 0), label=None, offset=0.0):
    comb = N(tree, "ShaderNodeCombineXYZ", loc, label)
    L(tree, col, comb.inputs["X"])
    L(tree, row, comb.inputs["Y"])
    L(tree, seed, comb.inputs["Z"])
    return white_noise(tree, comb.outputs["Vector"], (loc[0] + 180, loc[1]), label, w=offset)


def grid_coords(tree, uv, columns, rows, running_bond=False, loc=(0, 0)):
    cells = N(tree, "ShaderNodeCombineXYZ", loc)
    L(tree, columns, cells.inputs["X"])
    L(tree, rows, cells.inputs["Y"])
    cells.inputs["Z"].default_value = 1.0
    coord = VM(tree, "MULTIPLY", uv, cells.outputs["Vector"], (loc[0] + 160, loc[1]), "SDS_Tile_Coord")
    sep = N(tree, "ShaderNodeSeparateXYZ", (loc[0] + 340, loc[1]))
    L(tree, coord, sep.inputs["Vector"])
    row = M(tree, "FLOOR", sep.outputs["Y"], None, (loc[0] + 500, loc[1] - 60), label="Row")
    x = sep.outputs["X"]
    if running_bond:
        parity = M(tree, "MODULO", row, 2.0, (loc[0] + 640, loc[1] - 160))
        half = M(tree, "MULTIPLY", parity, 0.5, (loc[0] + 780, loc[1] - 160))
        x = M(tree, "ADD", x, half, (loc[0] + 920, loc[1] - 60))
    col = M(tree, "FLOOR", x, None, (loc[0] + 1060, loc[1] + 40), label="Column")
    fx = M(tree, "FRACT", x, None, (loc[0] + 1060, loc[1] - 60))
    fy = M(tree, "FRACT", sep.outputs["Y"], None, (loc[0] + 1060, loc[1] - 180))
    ex = M(tree, "MINIMUM", fx, M(tree, "SUBTRACT", 1.0, fx, (loc[0] + 1060, loc[1] - 300)), (loc[0] + 1220, loc[1] + 40))
    ey = M(tree, "MINIMUM", fy, M(tree, "SUBTRACT", 1.0, fy, (loc[0] + 1060, loc[1] - 420)), (loc[0] + 1220, loc[1] - 120))
    edge = M(tree, "MINIMUM", ex, ey, (loc[0] + 1380, loc[1] - 40), label="Cell_Edge")
    return dict(col=col, row=row, fx=fx, fy=fy, edge=edge)


def edge_band(tree, edge, gap, bevel, loc=(0, 0)):
    face = map_range_node(tree, edge, gap, bevel, loc, "SDS_Bevel")
    if isinstance(bevel, (int, float)):
        quarter = max(0.004, bevel * 0.25)
    else:
        scaled = M(tree, "MULTIPLY", bevel, 0.25, (loc[0] + 60, loc[1] - 220))
        quarter = M(tree, "MAXIMUM", scaled, 0.004, (loc[0] + 200, loc[1] - 220))
    if isinstance(gap, (int, float)) and isinstance(quarter, (int, float)):
        high = gap + quarter
    else:
        high = M(tree, "ADD", gap, quarter, (loc[0] + 340, loc[1] - 280))
    seam = map_range_node(tree, edge, gap, high, (loc[0] + 200, loc[1] - 160), "SDS_Gap")
    return face.outputs["Result"], seam.outputs["Result"]


def build_brick():
    tree=generator_shell('SDS_Gen_Brick', 'BlueBrick: wavy running-bond tile, rounded bevel, per-brick variation, weathering and white AO.')
    af=v1.add_float; ac=v1.add_color
    af(tree,'Columns',9.0,1.0,64.0); af(tree,'Rows',30.0,1.0,128.0); af(tree,'Mortar Width',0.0018,0.0,0.02); af(tree,'Bevel Width',0.060,0.0,0.2)
    ac(tree,'Color A',(0.3013,0.2597,0.2215,1.0)); ac(tree,'Color B',(0.2736,0.2356,0.2011,1.0)); ac(tree,'Color C',(0.2438,0.2087,0.1778,1.0)); ac(tree,'Color D',(0.4800,0.4200,0.3600,1.0)); ac(tree,'Mortar Color',(0.1600,0.1450,0.1250,1.0))
    inp=N(tree,'NodeGroupInput',(-3400,0)); uv=apply_uv(tree,inp); sep=N(tree,'ShaderNodeSeparateXYZ',(-3000,300)); L(tree,uv,sep.inputs['Vector'])
    # Wavy, hand-laid cell boundaries.
    wx=noise_fac(tree,VM(tree,'MULTIPLY',uv,(2.8,6.0,1.0),(-3000,700),'Warp_Coords_X'),1.0,3.0,0.55,0.0,(-2800,700),'Warp_X'); wx=M(tree,'MULTIPLY',M(tree,'SUBTRACT',wx,0.5,(-2600,700)),0.0220,(-2450,700))
    wy=noise_fac(tree,VM(tree,'MULTIPLY',uv,(5.0,2.8,1.0),(-3000,900),'Warp_Coords_Y'),1.0,3.0,0.55,0.0,(-2800,900),'Warp_Y'); wy=M(tree,'MULTIPLY',M(tree,'SUBTRACT',wy,0.5,(-2600,900)),0.0170,(-2450,900))
    wv=N(tree,'ShaderNodeCombineXYZ',(-2300,780)); L(tree,wx,wv.inputs['X']); L(tree,wy,wv.inputs['Y']); wv.inputs['Z'].default_value=0.0
    warped=VM(tree,'ADD',uv,wv.outputs['Vector'],(-2150,500),'Warped_UV')
    g=grid_coords(tree,warped,inp.outputs['Columns'],inp.outputs['Rows'],True,(-1950,200))
    chip=noise_fac(tree,warped,28.0,2.0,0.55,0.0,(-1900,620),'Edge_Chips')
    edge=M(tree,'ADD',g['edge'],M(tree,'MULTIPLY',M(tree,'SUBTRACT',chip,0.5,(-1720,620)),0.0300,(-1570,620)),(-1400,600),label='Brick_Edge_Irregular')
    face,seam=edge_band(tree,edge,inp.outputs['Mortar Width'],inp.outputs['Bevel Width'],(-1200,520))
    gap=M(tree,'SUBTRACT',1.0,seam,(-1000,420),False,'Mortar_Mask')
    # Per-brick colour, broad stains and vertical weathering.
    r1=cell_random(tree,g['col'],g['row'],inp.outputs['Seed'],(-1800,1080),'Brick_Random_A'); r2=cell_random(tree,g['col'],g['row'],inp.outputs['Seed'],(-1800,960),'Brick_Random_B',offset=13.7); r3=cell_random(tree,g['col'],g['row'],inp.outputs['Seed'],(-1800,840),'Brick_Random_C',offset=27.1)
    coarse=noise_fac(tree,VM(tree,'MULTIPLY',uv,(1.8,5.0,1.0),(-1750,1320)),1.0,4.0,0.58,0.2,(-1550,1320),'Broad_Grime')
    mid=noise_fac(tree,VM(tree,'MULTIPLY',uv,(3.2,15.0,1.0),(-1750,1500)),1.0,4.0,0.55,0.2,(-1550,1500),'Vertical_Grime')
    fine=noise_fac(tree,warped,54.0,4.0,0.55,0.0,(-1550,1180),'Fine_Grime')
    mott=noise_fac(tree,warped,12.0,5.0,0.55,0.2,(-1550,1660),'Mottle')
    blotch=noise_fac(tree,VM(tree,'MULTIPLY',uv,(1.35,3.2,1.0),(-1750,1780),'Stain_Coords'),1.0,5.0,0.60,0.30,(-1550,1780),'Broad_Blotch')
    blotch_c=smooth(tree,blotch,0.36,0.68,(-1350,1780),'Blotch_Select')
    chalk_c=smooth(tree,blotch,0.62,0.86,(-1350,1860),'Chalk_Select')
    c_ab=mix_color(tree,M3(tree,'MULTIPLY_ADD',r1,0.78,0.11,(-1300,1460),'Plane_Random'),inp.outputs['Color A'],inp.outputs['Color B'],'MIX',(-1050,1420),'Plane_Mix')
    c2=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,coarse,0.42,0.78,(-1320,1280),'Coarse_Select'),0.38,(-1120,1280)),c_ab,inp.outputs['Color C'],'MIX',(-850,1420),'Grime_Color')
    c3=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,mid,0.38,0.76,(-1320,1500),'Mid_Select'),0.27,(-1120,1500)),c2,inp.outputs['Color D'],'MIX',(-650,1420),'Weather_Color')
    c3=mix_color(tree,M(tree,'MULTIPLY',blotch_c,0.24,(-820,1760)),c3,inp.outputs['Mortar Color'],'MIX',(-760,1420),'Blotch_Grime')
    c3=mix_color(tree,M(tree,'MULTIPLY',chalk_c,0.12,(-780,1860)),c3,inp.outputs['Color D'],'MIX',(-520,1420),'Chalk_Wash')
    bright=M3(tree,'MULTIPLY_ADD',r2,0.28,0.85,(-1050,1700),'Brick_Brightness')
    c4=vscale(tree,c3,bright,(-430,1420),'Per_Brick_Brightness')
    c5=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,mott,0.36,0.72,(-900,1660),'Mottle_Select'),0.24,(-700,1660)),c4,inp.outputs['Color D'],'MIX',(-220,1420),'Mottle_Color')
    c6=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,fine,0.10,0.32,(-900,1180),'Fine_Dark'),0.12,(-700,1180)),c5,inp.outputs['Color C'],'MIX',(0,1420),'Fine_Grain')
    # Rounded bevel: bright inner lip plus soft dark edge.
    lip1=smooth(tree,edge,M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.15,(0,1700)),(-50,1760)),M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.38,(0,1820)),(50,1760)),(200,1760),'Lip_Up')
    lip2=M(tree,'SUBTRACT',1.0,smooth(tree,edge,M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.46,(0,1880)),(50,1880)),M(tree,'ADD',inp.outputs['Mortar Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.90,(0,1940)),(100,1880)),(250,1880),'Lip_Down'),(200,1800))
    lip=M(tree,'MULTIPLY',lip1,lip2,(400,1800),False,'Bevel_Lip')
    c7=mix_color(tree,M(tree,'MULTIPLY',lip,1.0,(450,1800)),c6,inp.outputs['Color D'],'MIX',(650,1420),'Bevel_Highlight')
    shade=M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,face,(500,1300)),M(tree,'SUBTRACT',1.0,gap,(500,1240)),(650,1280))
    c8=mix_color(tree,M(tree,'MULTIPLY',shade,0.55,(750,1400)),c7,inp.outputs['Mortar Color'],'MIX',(850,1420),'Mortar_Shadow')
    c9=mix_color(tree,M(tree,'MULTIPLY',gap,0.78,(900,1420)),c8,inp.outputs['Mortar Color'],'MIX',(1050,1420),'Mortar_Color')
    c10=mix_color(tree,1.0,c9,inp.outputs['Tint'],'MULTIPLY',(1250,1420),'Tint')
    # Rounded height profile and white AO like the SDS export.
    height=M(tree,'ADD',0.297,M(tree,'MULTIPLY',face,M3(tree,'MULTIPLY_ADD',r1,0.19,0.09,(900,760)),(1050,900)),(1200,900),False,'Brick_Height')
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',coarse,0.5,(1150,800)),0.180,(1300,820)),(1420,820))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',blotch,0.5,(1200,760)),0.190,(1350,760)),(1500,820))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',mott,0.5,(1300,700)),0.045,(1450,700)),(1600,780))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',fine,0.010,(1250,760)),(1400,780),True)
    rough=M(tree,'ADD',0.801,M(tree,'MULTIPLY',mid,0.075,(900,520)),(1080,520),False,'Roughness')
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',fine,0.025,(1000,440)),(1180,480))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',blotch,0.5,(1080,400)),0.120,(1260,400)),(1440,440))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',mott,0.5,(1180,360)),0.018,(1360,360)),(1540,420))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',r1,0.5,(1000,360)),0.025,(1180,400)),(1360,460))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',coarse,0.5,(1000,280)),0.070,(1180,320)),(1360,380),True)
    rough=M(tree,'ADD',M(tree,'MULTIPLY',M(tree,'SUBTRACT',rough,0.849,(1300,540)),2.55,(1450,540)),0.849,(1600,540),True)
    normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.012,(1250,250))
    h_ao=M(tree,'MAXIMUM',height,0.350,(950,120),'AO_Cavity_Height')
    ao=M3(tree,'MULTIPLY_ADD',h_ao,-3.914,4.244,(1050,100),'AO_Curve_A')
    ao=M3(tree,'MULTIPLY_ADD',h_ao,ao,-0.146,(1200,120),'Brick_AO')
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,face,(1180,-120)),-0.015,(1300,-120)),(1450,20))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,face,(1160,-160)),M(tree,'SUBTRACT',1.0,gap,(1160,-240)),(1260,-160)),-0.016,(1360,-160)),(1510,-120))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',coarse,0.5,(1200,-200)),-0.015,(1350,-200)),(1500,-60))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',blotch,0.5,(1250,-260)),-0.020,(1400,-260)),(1550,-100))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',r1,-0.006,(1350,-260)),(1500,-200))
    ao=M(tree,'MINIMUM',ao,0.998,(1700,-160),True)
    finish_group(tree,c10,height,rough,inp.outputs['Metallic'],normal,ao)
    return tree

def build_wood():
    tree=generator_shell('SDS_Gen_WoodPlanks', 'WoodSquareFloor: full-diamond mitred parquet, ten central rows, diagonal corner planks and oriented grain.')
    add_float=v1.add_float; add_color=v1.add_color
    add_float(tree,'Plank Rows',10.0,2.0,20.0)
    add_float(tree,'Gap Width',0.0018,0.0,0.02)
    add_float(tree,'Bevel Width',0.006,0.0,0.05)
    add_float(tree,'Grain Scale',1.0,0.1,4.0)
    add_color(tree,'Color A',(0.1870,0.0950,0.0520,1.0))
    add_color(tree,'Color B',(0.2240,0.1200,0.0700,1.0))
    add_color(tree,'Color C',(0.1640,0.0830,0.0440,1.0))
    add_color(tree,'Highlight Color',(0.4350,0.2650,0.1680,1.0))
    add_color(tree,'Seam Color',(0.0550,0.0310,0.0180,1.0))
    inp=N(tree,'NodeGroupInput',(-3600,0)); uv=apply_uv(tree,inp)
    sep=N(tree,'ShaderNodeSeparateXYZ',(-3200,300)); L(tree,uv,sep.inputs['Vector'])
    u=sep.outputs['X']; v=sep.outputs['Y']
    # diamond mask / edge
    au=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',u,0.5,(-3000,500)),None,(-2900,500))
    av=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',v,0.5,(-3000,420)),None,(-2900,420))
    mdist=M(tree,'ADD',au,av,(-2780,460),label='Diamond_L1')
    cmask=M(tree,'SUBTRACT',1.0,smooth(tree,mdist,0.494,0.506,(-2650,460),'Inside_Diamond'),(-2500,460),label='Central_Mask')
    dedge=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',mdist,0.5,(-2650,600)),None,(-2500,600),label='Diamond_Edge_Dist')
    # horizontal planks
    rows=inp.outputs['Plank Rows']
    pv=M(tree,'MULTIPLY',v,rows,(-3000,760))
    vf=M(tree,'FRACT',pv,None,(-2850,760)); vrow=M(tree,'FLOOR',pv,None,(-2850,650))
    vdist=M(tree,'MINIMUM',vf,M(tree,'SUBTRACT',1.0,vf,(-2700,700)),(-2550,760))
    vdist=M(tree,'DIVIDE',vdist,rows,(-2400,760),label='Horizontal_Seam_Dist')
    # quadrant masks
    ugt=smooth(tree,u,0.494,0.506,(-3000,980),'U_Right')
    vgt=smooth(tree,v,0.494,0.506,(-3000,1080),'V_Top')
    one=1.0
    mtl=M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,ugt,(-2850,980)),M(tree,'SUBTRACT',1.0,vgt,(-2850,1080)),(-2700,1020),label='Q_TL')
    mtr=M(tree,'MULTIPLY',ugt,M(tree,'SUBTRACT',1.0,vgt,(-2850,1160)),(-2700,1100),label='Q_TR')
    mbl=M(tree,'MULTIPLY',M(tree,'SUBTRACT',1.0,ugt,(-2850,1240)),vgt,(-2700,1180),label='Q_BL')
    mbr=M(tree,'MULTIPLY',ugt,vgt,(-2700,1260),label='Q_BR')
    # diagonal coordinate
    da=M(tree,'SUBTRACT',M(tree,'SUBTRACT',1.0,u,(-2850,1400)),v,(-2700,1400))
    db=M(tree,'SUBTRACT',u,v,(-2850,1460))
    dc=M(tree,'SUBTRACT',v,u,(-2850,1520))
    dd=M(tree,'SUBTRACT',M(tree,'SUBTRACT',2.0,u,(-2850,1580)),v,(-2700,1580))
    dcoord=M(tree,'ADD',M(tree,'ADD',M(tree,'MULTIPLY',da,mtl,(-2550,1380)),M(tree,'MULTIPLY',db,mtr,(-2550,1440)),(-2400,1400)),M(tree,'ADD',M(tree,'MULTIPLY',dc,mbl,(-2550,1500)),M(tree,'MULTIPLY',dd,mbr,(-2550,1560)),(-2400,1520)),(-2250,1460),label='Diagonal_Coord')
    spacing=M(tree,'DIVIDE',1.41421356237,rows,(-2400,1660))
    q=M(tree,'DIVIDE',M(tree,'SUBTRACT',dcoord,0.5,(-2250,1640)),spacing,(-2100,1640),label='Diagonal_Index')
    qf=M(tree,'FRACT',q,None,(-1950,1640)); qrow=M(tree,'FLOOR',q,None,(-1950,1540))
    ddist=M(tree,'MULTIPLY',M(tree,'MINIMUM',qf,M(tree,'SUBTRACT',1.0,qf,(-1800,1600)),(-1650,1640)),spacing,(-1500,1640),label='Diagonal_Seam_Dist')
    # combine seam distances
    edge0=M(tree,'ADD',M(tree,'MULTIPLY',vdist,cmask,(-1800,1800)),M(tree,'MULTIPLY',ddist,M(tree,'SUBTRACT',1.0,cmask,(-1800,1720)),(-1650,1760)),(-1500,1760),label='Board_Seam_Dist')
    border=M(tree,'MINIMUM',M(tree,'MINIMUM',u,M(tree,'SUBTRACT',1.0,u,(-1650,1880)),(-1500,1880)),M(tree,'MINIMUM',v,M(tree,'SUBTRACT',1.0,v,(-1650,1940)),(-1500,1940)),(-1350,1900),label='Tile_Border_Dist')
    edge=M(tree,'MINIMUM',M(tree,'MINIMUM',edge0,dedge,(-1350,1760)),border,(-1200,1760),label='Seam_Distance')
    wob=noise_fac(tree,uv,7.0,2.0,0.5,0.0,(-1350,2020),'Seam_Wobble')
    edge=M(tree,'MAXIMUM',M(tree,'ADD',edge,M(tree,'MULTIPLY',M(tree,'SUBTRACT',wob,0.5,(-1200,2020)),0.0025,(-1050,2020)),(-900,1900)),0.0,(-750,1900),label='Seam_Distance_Wobble')
    face,seam=edge_band(tree,edge,inp.outputs['Gap Width'],inp.outputs['Bevel Width'],(-600,1900))
    # board ids
    cid=M(tree,'ADD',M(tree,'MULTIPLY',M(tree,'ADD',M(tree,'MULTIPLY',mtr,1.0,(-1800,2100)),M(tree,'MULTIPLY',mbl,2.0,(-1800,2160)),(-1650,2120)),4.0,(-1500,2120)),M(tree,'ADD',M(tree,'MULTIPLY',mbr,8.0,(-1650,2180)),qrow,(-1500,2180)),(-1350,2140))
    rowc=N(tree,'ShaderNodeCombineXYZ',(-2700,2300)); L(tree,vrow,rowc.inputs['X']); L(tree,inp.outputs['Seed'],rowc.inputs['Y'])
    rowr=white_noise(tree,rowc.outputs['Vector'],(-2500,2300),'Row_Random')
    rowr2=white_noise(tree,rowc.outputs['Vector'],(-2500,2200),'Row_Random_B',w=13.7)
    cc=N(tree,'ShaderNodeCombineXYZ',(-1150,2300)); L(tree,cid,cc.inputs['X']); L(tree,inp.outputs['Seed'],cc.inputs['Y'])
    corr=white_noise(tree,cc.outputs['Vector'],(-950,2300),'Corner_Random')
    corr2=white_noise(tree,cc.outputs['Vector'],(-950,2200),'Corner_Random_B',w=17.3)
    invc=M(tree,'SUBTRACT',1.0,cmask,(-750,2300))
    rnd=M(tree,'ADD',M(tree,'MULTIPLY',rowr,cmask,(-600,2300)),M(tree,'MULTIPLY',corr,invc,(-600,2200)),(-450,2260),label='Board_Random')
    rnd2=M(tree,'ADD',M(tree,'MULTIPLY',rowr2,cmask,(-600,2100)),M(tree,'MULTIPLY',corr2,invc,(-600,2000)),(-450,2060),label='Board_Random_B')
    # grain coords: broad tone, mid bands and fine fibres, all following the plank axis.
    warp=noise_fac(tree,uv,3.2,3.0,0.55,0.25,(-3000,2500),'Grain_Warp')
    wc=M(tree,'SUBTRACT',warp,0.5,(-2800,2500))
    gx=M3(tree,'MULTIPLY_ADD',u,2.2,M(tree,'MULTIPLY',wc,0.55,(-2650,2600)),(-2500,2520))
    gy=M3(tree,'MULTIPLY_ADD',v,22.0,M(tree,'MULTIPLY',wc,2.2,(-2650,2500)),(-2500,2440))
    gvec=N(tree,'ShaderNodeCombineXYZ',(-2350,2480)); L(tree,gx,gvec.inputs['X']); L(tree,gy,gvec.inputs['Y']); gvec.inputs['Z'].default_value=0.0
    grain=noise_fac(tree,gvec.outputs['Vector'],1.0,1.2,0.5,0.0,(-2200,2480),'Central_Grain')
    mx=M3(tree,'MULTIPLY_ADD',u,4.0,M(tree,'MULTIPLY',wc,0.45,(-2650,2420)),(-2500,2380))
    my=M3(tree,'MULTIPLY_ADD',v,58.0,M(tree,'MULTIPLY',wc,1.5,(-2650,2340)),(-2500,2300))
    mvec=N(tree,'ShaderNodeCombineXYZ',(-2350,2340)); L(tree,mx,mvec.inputs['X']); L(tree,my,mvec.inputs['Y']); mvec.inputs['Z'].default_value=0.0
    midgrain=noise_fac(tree,mvec.outputs['Vector'],1.0,2.0,0.55,0.0,(-2200,2340),'Central_Grain_Mid')
    finex=M3(tree,'MULTIPLY_ADD',u,8.0,M(tree,'MULTIPLY',wc,0.25,(-2500,2780)),(-2350,2780))
    finey=M3(tree,'MULTIPLY_ADD',v,170.0,M(tree,'MULTIPLY',wc,0.9,(-2500,2700)),(-2350,2700))
    fvec=N(tree,'ShaderNodeCombineXYZ',(-2200,2740)); L(tree,finex,fvec.inputs['X']); L(tree,finey,fvec.inputs['Y']); fvec.inputs['Z'].default_value=0.0
    fine=noise_fac(tree,fvec.outputs['Vector'],1.0,2.0,0.50,0.0,(-2050,2740),'Fine_Grain')
    along=M(tree,'ADD',M(tree,'MULTIPLY',M(tree,'SUBTRACT',u,v,(-2700,2820)),M(tree,'ADD',mtl,mbr,(-2700,2900)),(-2550,2820)),M(tree,'MULTIPLY',M(tree,'ADD',u,v,(-2700,2980)),M(tree,'ADD',mtr,mbl,(-2700,3060)),(-2550,2980)),(-2400,2900),label='Corner_Along')
    cgx=M3(tree,'MULTIPLY_ADD',along,2.2,M(tree,'MULTIPLY',wc,0.55,(-2250,2960)),(-2100,2900))
    cgy=M3(tree,'MULTIPLY_ADD',dcoord,22.0,M(tree,'MULTIPLY',wc,2.2,(-2250,2840)),(-2100,2820))
    cvec=N(tree,'ShaderNodeCombineXYZ',(-1950,2860)); L(tree,cgx,cvec.inputs['X']); L(tree,cgy,cvec.inputs['Y']); cvec.inputs['Z'].default_value=0.0
    cgrain=noise_fac(tree,cvec.outputs['Vector'],1.0,1.2,0.5,0.0,(-1800,2860),'Corner_Grain')
    cmx=M3(tree,'MULTIPLY_ADD',along,4.0,M(tree,'MULTIPLY',wc,0.45,(-2250,2760)),(-2100,2720))
    cmy=M3(tree,'MULTIPLY_ADD',dcoord,58.0,M(tree,'MULTIPLY',wc,1.5,(-2250,2660)),(-2100,2640))
    cmvec=N(tree,'ShaderNodeCombineXYZ',(-1950,2680)); L(tree,cmx,cmvec.inputs['X']); L(tree,cmy,cmvec.inputs['Y']); cmvec.inputs['Z'].default_value=0.0
    cmgrain=noise_fac(tree,cmvec.outputs['Vector'],1.0,2.0,0.55,0.0,(-1800,2680),'Corner_Grain_Mid')
    cfx=M3(tree,'MULTIPLY_ADD',along,8.0,M(tree,'MULTIPLY',wc,0.25,(-2250,2560)),(-2100,2520))
    cfy=M3(tree,'MULTIPLY_ADD',dcoord,170.0,M(tree,'MULTIPLY',wc,0.9,(-2250,2460)),(-2100,2440))
    cfvec=N(tree,'ShaderNodeCombineXYZ',(-1950,2480)); L(tree,cfx,cfvec.inputs['X']); L(tree,cfy,cfvec.inputs['Y']); cfvec.inputs['Z'].default_value=0.0
    cfine=noise_fac(tree,cfvec.outputs['Vector'],1.0,2.0,0.50,0.0,(-1800,2480),'Corner_Grain_Fine')
    grain=M(tree,'ADD',M(tree,'MULTIPLY',grain,cmask,(-1550,2480)),M(tree,'MULTIPLY',cgrain,invc,(-1550,2600)),(-1400,2520),label='Grain_Oriented')
    midgrain=M(tree,'ADD',M(tree,'MULTIPLY',midgrain,cmask,(-1550,2340)),M(tree,'MULTIPLY',cmgrain,invc,(-1550,2420)),(-1400,2380),label='Mid_Grain_Oriented')
    fine=M(tree,'ADD',M(tree,'MULTIPLY',fine,cmask,(-1550,2740)),M(tree,'MULTIPLY',cfine,invc,(-1550,2640)),(-1400,2700),label='Fine_Oriented')
    grain_c=smooth(tree,grain,0.32,0.68,(-1200,2550),'Grain_Contrast')
    mid_c=smooth(tree,midgrain,0.34,0.66,(-1200,2380),'Mid_Grain_Contrast')
    fine_c=smooth(tree,fine,0.34,0.66,(-1200,2720),'Fine_Grain_Contrast')
    fine_w=M(tree,'ADD',M(tree,'MULTIPLY',cmask,1.0,(-1050,2800)),M(tree,'MULTIPLY',invc,0.55,(-1050,2720)),(-900,2760),'Fine_Weight')
    fine_c=M(tree,'ADD',0.5,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fine_c,0.5,(-850,2760)),fine_w,(-700,2760)),(-550,2760),'Fine_Corner_Soften')
    # tone
    tvec=VM(tree,'MULTIPLY',uv,(2.4,5.0,1.0),(-2600,3200),'Tone_Coords')
    tone=noise_fac(tree,tvec,1.0,3.0,0.6,0.0,(-2400,3200),'Broad_Tone')
    # Broad colour layers from the SD BaseColor mask chain.
    cloud=noise_fac(tree,VM(tree,'MULTIPLY',uv,(1.35,2.8,1.0),(-2600,3400),'Cloud_Coords'),1.0,2.0,0.55,0.0,(-2400,3400),'Broad_Cloud')
    tone_c=smooth(tree,tone,0.30,0.70,(-2200,3200),'Tone_Select')
    cloud_c=smooth(tree,cloud,0.32,0.68,(-2200,3400),'Cloud_Select')
    c_ab=mix_color(tree,M3(tree,'MULTIPLY_ADD',rnd,0.62,0.19,(-600,2450),'Board_Mix'),inp.outputs['Color A'],inp.outputs['Color B'],'MIX',(-300,2500),'Plane_Mix')
    c=vscale(tree,c_ab,M3(tree,'MULTIPLY_ADD',rnd2,0.42,0.78,(-300,2380),'Brightness'),(-100,2500),'Plane_Brightness')
    c=mix_color(tree,M(tree,'MULTIPLY',tone_c,0.50,(-350,2700)),c,inp.outputs['Color C'],'MIX',(100,2500),'Broad_Stain')
    c=mix_color(tree,M(tree,'MULTIPLY',cloud_c,0.16,(-350,3400)),c,inp.outputs['Highlight Color'],'MIX',(250,2500),'Cloud_Light')
    # Low amplitude grain retained from the directional-noise chain.
    gdark=smooth(tree,grain_c,0.35,0.72,(0,2800),'Grain_Dark')
    c=mix_color(tree,M(tree,'MULTIPLY',gdark,0.26,(-100,2860)),c,inp.outputs['Color C'],'MIX',(150,2500),'Soft_Grain')
    glight=smooth(tree,grain_c,0.66,0.86,(0,2860),'Grain_Light')
    c=mix_color(tree,M(tree,'MULTIPLY',glight,0.48,(-100,2920)),c,inp.outputs['Highlight Color'],'MIX',(200,2500),'Grain_Highlight')
    midlight=smooth(tree,mid_c,0.64,0.84,(0,3040),'Mid_Grain_Light')
    c=mix_color(tree,M(tree,'MULTIPLY',midlight,0.16,(-100,3040)),c,inp.outputs['Highlight Color'],'MIX',(300,2500),'Mid_Grain_Highlight')
    finelight=smooth(tree,fine_c,0.66,0.86,(0,3120),'Fine_Grain_Light')
    c=mix_color(tree,M(tree,'MULTIPLY',finelight,0.08,(-100,3120)),c,inp.outputs['Highlight Color'],'MIX',(400,2500),'Fine_Grain_Highlight')
    mdark=smooth(tree,mid_c,0.35,0.65,(0,2920),'Mid_Dark')
    c=mix_color(tree,M(tree,'MULTIPLY',mdark,0.20,(-100,2920)),c,inp.outputs['Color C'],'MIX',(250,2500),'Mid_Grain')
    fdark=smooth(tree,fine_c,0.48,0.64,(0,2980),'Fine_Dark_Line')
    c=mix_color(tree,M(tree,'MULTIPLY',fdark,0.12,(-100,2980)),c,inp.outputs['Color C'],'MIX',(350,2500),'Fine_Grain')
    # rim band
    r1=smooth(tree,edge,M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.20,(-150,3300)),(-100,3360)),M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.45,(-100,3420)),(0,3300)),(150,3300),'Rim_Up')
    r2=M(tree,'SUBTRACT',1.0,smooth(tree,edge,M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.55,(-100,3480)),(0,3480)),M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.95,(-100,3540)),(100,3480)),(250,3480),'Rim_Down'),(150,3400))
    rim=M(tree,'MULTIPLY',r1,r2,(350,3400),False,'Rim_Band')
    c=mix_color(tree,M(tree,'MULTIPLY',rim,0.18,(400,3400)),c,inp.outputs['Highlight Color'],'MIX',(600,2500),'Bevel_Light')
    gapf=M(tree,'SUBTRACT',1.0,seam,(-600,2200),False,'Gap_Factor')
    c=mix_color(tree,gapf,c,inp.outputs['Seam Color'],'MIX',(800,2500),'Seam_Color')
    c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(1000,2500),'Tint')
    # Height follows the SD parquet face plus broad drift, with grain kept low.
    height=M(tree,'ADD',0.34,M(tree,'MULTIPLY',face,0.445,(800,1600)),(1000,1600),False,'Height')
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',tone,0.5,(950,1460)),0.120,(1100,1460)),(1250,1520))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',cloud,0.5,(950,1400)),0.065,(1100,1400)),(1250,1460))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',grain_c,0.5,(1050,1540)),0.075,(1200,1540)),(1350,1580))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rnd,0.5,(1200,1480)),0.270,(1350,1480)),(1500,1540))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rnd2,0.5,(1300,1420)),0.100,(1450,1420)),(1600,1480))
    height=M(tree,'ADD',height,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rim,0.5,(1400,1360)),0.012,(1550,1360)),(1700,1400))
    height=M(tree,'MINIMUM',height,1.0,(1800,1400),True)
    # Roughness follows the SD gray base with broad masks instead of a fine stack.
    rough=M(tree,'ADD',0.360,M(tree,'MULTIPLY',M(tree,'SUBTRACT',tone,0.5,(900,1340)),0.080,(1050,1340)),(1200,1340),'Rough_Cloud')
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',cloud,0.5,(900,1260)),0.050,(1050,1260)),(1200,1300))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rnd,0.5,(1000,1180)),0.130,(1150,1180)),(1300,1220))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rnd2,0.5,(1100,1100)),0.060,(1250,1100)),(1400,1160))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',grain_c,0.5,(1200,1020)),0.040,(1350,1020)),(1500,1100))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',mid_c,0.5,(1250,980)),0.050,(1400,980)),(1550,1040))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fine_c,0.5,(1300,940)),0.035,(1450,940)),(1600,1000))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',gapf,-0.220,(1350,900)),(1550,960))
    darkpatch=smooth(tree,midgrain,0.62,0.82,(1400,860),'Rough_Dark_Patch')
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',darkpatch,-0.120,(1550,860)),(1700,940))
    rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',rim,0.100,(1750,900)),(1900,940),True)
    normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.018,(1350,1000))
    # HBAO approximation: narrow contact core, soft shoulder and broad height variation.
    seam_core=M(tree,'SUBTRACT',1.0,smooth(tree,edge,inp.outputs['Gap Width'],M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.20,(1050,760)),(1100,800)),(1150,760)),(1300,760),False,'Seam_Core')
    seam_soft=M(tree,'SUBTRACT',1.0,smooth(tree,edge,inp.outputs['Gap Width'],M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.65,(1050,680)),(1100,720)),(1150,680)),(1300,680),False,'Seam_Soft')
    cavity=M(tree,'SUBTRACT',1.0,smooth(tree,height,0.42,0.62,(1100,580),'Height_Cavity'),(1300,580))
    ao=M(tree,'ADD',0.965,M(tree,'MULTIPLY',height,0.012,(1200,820)),(1350,820),False,'Wood_AO')
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',seam_core,-0.760,(1500,760)),(1650,820))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',seam_soft,-0.130,(1500,680)),(1650,760))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',cavity,-0.015,(1500,600)),(1650,680))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',tone,0.5,(1600,520)),0.022,(1750,520)),(1800,640))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rnd,0.5,(1600,440)),0.040,(1750,440)),(1800,580))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',grain_c,0.5,(1650,360)),0.015,(1800,360)),(1950,540))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',mid_c,0.5,(1750,300)),0.055,(1900,300)),(2050,500))
    ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fine_c,0.5,(1850,240)),0.030,(2000,240)),(2150,460))
    ao=M(tree,'MINIMUM',ao,1.0,(2300,460),True)
    finish_group(tree,c,height,rough,inp.outputs['Metallic'],normal,ao)
    return tree

def build_blanks():
 tree=generator_shell('SDS_Gen_Blanks', 'BlanksInRow: ten horizontal blanks, soft broad bands, fine brush streaks and bevel highlights.')
 af=v1.add_float; ac=v1.add_color
 af(tree,'Panel Rows',10.0,1.0,40.0); af(tree,'Gap Width',0.002,0.0,0.02); af(tree,'Bevel Width',0.008,0.0,0.05); af(tree,'Cloud Scale',2.1,0.2,20.0)
 ac(tree,'Color A',(0.6409,0.3333,0.2490,1.0)); ac(tree,'Color B',(0.8493,0.4736,0.3693,1.0)); ac(tree,'Color C',(0.9941,0.7371,0.6032,1.0)); ac(tree,'Stain Color',(0.2153,0.1031,0.0748,1.0))
 inp=N(tree,'NodeGroupInput',(-3200,0)); uv=apply_uv(tree,inp); sep=N(tree,'ShaderNodeSeparateXYZ',(-2850,300)); L(tree,uv,sep.inputs['Vector']); u=sep.outputs['X']; v=sep.outputs['Y']
 rows=inp.outputs['Panel Rows']; pv=M(tree,'MULTIPLY',v,rows,(-2600,500)); vf=M(tree,'FRACT',pv,None,(-2450,500)); vr=M(tree,'FLOOR',pv,None,(-2450,380))
 edge=M(tree,'MINIMUM',vf,M(tree,'SUBTRACT',1.0,vf,(-2300,440)),(-2150,500)); edge=M(tree,'DIVIDE',edge,rows,(-2000,500),label='Panel_Seam_Dist')
 wob=noise_fac(tree,uv,10.0,2.0,0.5,0.0,(-2100,650),'Seam_Wobble'); edge=M(tree,'MAXIMUM',M(tree,'ADD',edge,M(tree,'MULTIPLY',M(tree,'SUBTRACT',wob,0.5,(-1950,650)),0.0015,(-1800,650)),(-1650,580)),0.0,(-1500,580))
 face,seam=edge_band(tree,edge,inp.outputs['Gap Width'],inp.outputs['Bevel Width'],(-1350,500)); gapf=M(tree,'SUBTRACT',1.0,face,(-1100,400),False,'Gap_Factor')
 rc=N(tree,'ShaderNodeCombineXYZ',(-2200,800)); L(tree,vr,rc.inputs['X']); L(tree,inp.outputs['Seed'],rc.inputs['Y'])
 rr=white_noise(tree,rc.outputs['Vector'],(-2000,800),'Row_Random'); rr2=white_noise(tree,rc.outputs['Vector'],(-2000,700),'Row_Random_B',w=9.1)
 warp=noise_fac(tree,uv,2.6,3.0,0.55,0.25,(-2500,950),'Surface_Warp'); wc=M(tree,'SUBTRACT',warp,0.5,(-2300,950))
 # broad horizontal smears
 bx=M3(tree,'MULTIPLY_ADD',u,1.6,M(tree,'MULTIPLY',wc,0.30,(-2150,1080)),(-2000,1020))
 by=M3(tree,'MULTIPLY_ADD',v,32.0,M(tree,'MULTIPLY',wc,0.9,(-2150,960)),(-2000,900))
 bv=N(tree,'ShaderNodeCombineXYZ',(-1850,980)); L(tree,bx,bv.inputs['X']); L(tree,by,bv.inputs['Y']); bv.inputs['Z'].default_value=0.0
 broad=noise_fac(tree,bv.outputs['Vector'],1.0,1.3,0.5,0.0,(-1700,980),'Broad_Streak')
 # fine brushed lines
 fx=M3(tree,'MULTIPLY_ADD',u,5.0,M(tree,'MULTIPLY',wc,0.18,(-2150,1240)),(-2000,1240))
 fy=M3(tree,'MULTIPLY_ADD',v,150.0,M(tree,'MULTIPLY',wc,0.7,(-2150,1120)),(-2000,1120))
 fv=N(tree,'ShaderNodeCombineXYZ',(-1850,1180)); L(tree,fx,fv.inputs['X']); L(tree,fy,fv.inputs['Y']); fv.inputs['Z'].default_value=0.0
 fine=noise_fac(tree,fv.outputs['Vector'],1.0,2.0,0.5,0.0,(-1700,1180),'Fine_Brush')
 cloud=noise_fac(tree,uv,inp.outputs['Cloud Scale'],4.0,0.6,0.3,(-2000,1380),'Soft_Mottle')
 tone=noise_fac(tree,VM(tree,'MULTIPLY',uv,(2.0,4.5,1.0),(-2150,1520)),1.0,2.0,0.55,0.0,(-1950,1520),'Tone_Cloud')
 bc=smooth(tree,broad,0.32,0.68,(-1500,980),'Broad_Contrast'); fc=smooth(tree,fine,0.30,0.70,(-1500,1180),'Fine_Contrast'); tc=smooth(tree,tone,0.30,0.70,(-1700,1520),'Tone_Contrast'); cc=smooth(tree,cloud,0.30,0.72,(-1700,1380),'Cloud_Contrast')
 cab=mix_color(tree,rr,inp.outputs['Color A'],inp.outputs['Color B'],'MIX',(-1100,1300),'Plane_Mix')
 c=vscale(tree,cab,M3(tree,'MULTIPLY_ADD',rr2,0.22,0.93,(-1000,1420),'Row_Brightness'),(-900,1300),'Row_Tone')
 c=mix_color(tree,M(tree,'MULTIPLY',tc,0.36,(-1000,1520)),c,inp.outputs['Color C'],'MIX',(-750,1300),'Broad_Tone')
 c=mix_color(tree,M(tree,'MULTIPLY',cc,0.20,(-900,1380)),c,inp.outputs['Stain Color'],'MIX',(-600,1300),'Cloud_Stain')
 c=vscale(tree,c,M3(tree,'MULTIPLY_ADD',bc,0.18,0.90,(-700,1450),'Broad_Scale'),(-450,1300),'Broad_Brush')
 c=vscale(tree,c,M3(tree,'MULTIPLY_ADD',fc,0.10,0.95,(-650,1550),'Fine_Scale'),(-300,1300),'Fine_Brush')
 c=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,fine,0.62,0.88,(-500,1200)),0.28,(-350,1200)),c,inp.outputs['Color C'],'MIX',(-100,1300),'Highlights')
 c=mix_color(tree,M(tree,'MULTIPLY',smooth(tree,fine,0.08,0.30,(-500,1080)),0.02,(-350,1080)),c,inp.outputs['Stain Color'],'MIX',(100,1300),'Dark_Brush')
 # bevel highlight and seam
 g=inp.outputs['Gap Width']; b=inp.outputs['Bevel Width']
 r1=smooth(tree,edge,M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.10,(-200,1650)),(-150,1700)),M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.45,(-150,1760)),(-50,1700)),(50,1700),'Rim_Up')
 r2=M(tree,'SUBTRACT',1.0,smooth(tree,edge,M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.55,(-150,1820)),(0,1820)),M(tree,'ADD',g,M(tree,'MULTIPLY',b,0.95,(-150,1880)),(50,1820)),(200,1820),'Rim_Down'),(100,1760))
 rim=M(tree,'MULTIPLY',r1,r2,(300,1750),False,'Rim')
 c=mix_color(tree,M(tree,'MULTIPLY',rim,0.70,(350,1750)),c,inp.outputs['Color C'],'MIX',(550,1300),'Bevel_Highlight')
 gcore=M(tree,'SUBTRACT',1.0,smooth(tree,edge,inp.outputs['Gap Width'],M(tree,'ADD',inp.outputs['Gap Width'],M(tree,'MULTIPLY',inp.outputs['Bevel Width'],0.35,(700,1180)),(750,1240)),(850,1180)),(1000,1240),False,'Gap_Core')
 c=mix_color(tree,gcore,c,inp.outputs['Stain Color'],'MIX',(750,1300),'Seam_Color')
 c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(950,1300),'Tint')
 height=M(tree,'ADD',0.35,M(tree,'MULTIPLY',face,0.47,(700,900)),(900,900),False,'Height')
 height=M(tree,'ADD',height,M(tree,'MULTIPLY',cloud,0.03,(950,800)),(1100,850)); height=M(tree,'ADD',height,M(tree,'MULTIPLY',fc,0.02,(1100,740)),(1250,800))
 height=M(tree,'MINIMUM',height,1.0,(1250,850))
 rough=M3(tree,'MULTIPLY_ADD',fc,0.10,0.28,(900,650),'Rough_Base'); rough=M(tree,'ADD',rough,M(tree,'MULTIPLY',M(tree,'SUBTRACT',rr,0.5,(900,550)),0.05,(1050,600)),(1200,650),True)
 normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.010,(1250,400))
 ao=M(tree,'ADD',0.81,M(tree,'MULTIPLY',face,0.10,(1100,250)),(1250,270),False,'Blank_AO'); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',cloud,0.02,(1250,160)),(1400,250),True)
 finish_group(tree,c,height,rough,inp.outputs['Metallic'],normal,ao)
 return tree

def build_fur():
 tree=generator_shell('SDS_Gen_Fur', 'Fur: broad warped fibre ribbons, clumped shading, sharp ridges and white AO.')
 af=v1.add_float; ac=v1.add_color
 af(tree,'Strands',15.0,6.0,60.0); af(tree,'Strand Width',0.88,0.3,1.2); af(tree,'Clump Scale',4.0,1.0,40.0); af(tree,'Distortion',0.45,0.0,1.0)
 ac(tree,'Root Color',(0.2050,0.0370,0.0200,1.0)); ac(tree,'Tip Color',(0.9200,0.3800,0.2000,1.0)); ac(tree,'Clump Color',(0.2100,0.0410,0.0220,1.0)); ac(tree,'Highlight Color',(1.0000,0.7200,0.4700,1.0))
 inp=N(tree,'NodeGroupInput',(-3400,0)); uv=apply_uv(tree,inp); sep=N(tree,'ShaderNodeSeparateXYZ',(-3000,260)); L(tree,uv,sep.inputs['Vector']); u=sep.outputs['X']; v=sep.outputs['Y']
 # flow frame: across n=(0.84,0.55), along a=(0.55,-0.84)
 across=M3(tree,'MULTIPLY_ADD',u,0.84,M(tree,'MULTIPLY',v,0.55,(-2750,360)),(-2550,300),'Across_Base')
 along=M3(tree,'MULTIPLY_ADD',u,0.55,M(tree,'MULTIPLY',v,-0.84,(-2750,500)),(-2550,440),'Along_Base')
 w1=noise_fac(tree,uv,1.8,2.0,0.55,0.0,(-2950,700),'Flow_Warp_Low'); w2=noise_fac(tree,uv,5.0,2.0,0.5,0.0,(-2950,860),'Flow_Warp_Fine')
 wc1=M(tree,'SUBTRACT',w1,0.5,(-2750,700)); wc2=M(tree,'SUBTRACT',w2,0.5,(-2750,860))
 dist_amt=inp.outputs['Distortion']
 across=M(tree,'ADD',across,M(tree,'ADD',M(tree,'MULTIPLY',wc1,M(tree,'MULTIPLY',dist_amt,0.55,(-2550,700)),(-2350,700)),M(tree,'MULTIPLY',wc2,M(tree,'MULTIPLY',dist_amt,0.10,(-2550,860)),(-2350,860)),(-2150,760)),(-1950,300),label='Across_Warped')
 along=M(tree,'ADD',along,M(tree,'MULTIPLY',wc2,M(tree,'MULTIPLY',dist_amt,0.18,(-2350,900)),(-2150,900)),(-1950,440),label='Along_Warped')
 s=M(tree,'MULTIPLY',across,inp.outputs['Strands'],(-1750,320),'Strand_Index_Coord'); sf=M(tree,'FRACT',s,None,(-1550,600)); sid=M(tree,'FLOOR',s,None,(-1550,500))
 sc=N(tree,'ShaderNodeCombineXYZ',(-1350,500)); L(tree,sid,sc.inputs['X']); L(tree,inp.outputs['Seed'],sc.inputs['Y'])
 sr=white_noise(tree,sc.outputs['Vector'],(-1150,500),'Strand_Random'); sr2=white_noise(tree,sc.outputs['Vector'],(-1150,380),'Strand_Random_B',w=11.3); sr3=white_noise(tree,sc.outputs['Vector'],(-1150,260),'Strand_Random_C',w=23.7)
 center=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sr,0.5,(-950,500)),0.30,0.5,(-750,500),'Strand_Center')
 width=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sr2,0.5,(-950,380)),0.22,inp.outputs['Strand Width'],(-750,380),'Strand_Width')
 dd=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',sf,center,(-550,600)),None,(-400,600),'Across_Dist')
 ribbon=M(tree,'SUBTRACT',1.0,smooth(tree,dd,M(tree,'MULTIPLY',width,0.30,(-400,500)),M(tree,'MULTIPLY',width,0.98,(-400,380)),(-250,600),'Ribbon_Soft'),(-50,600),'Ribbon')
 grad=smooth(tree,M(tree,'SUBTRACT',sf,center,(-550,760)),M(tree,'MULTIPLY',width,-0.95,(-400,820)),M(tree,'MULTIPLY',width,0.95,(-400,880)),(-250,800),'Ribbon_Gradient')
 saw=M(tree,'FRACT',M(tree,'SUBTRACT',sf,center,(-500,680),'Saw_Phase'),None,(-300,680),'Saw_Profile')
 wave=M3(tree,'MULTIPLY_ADD',saw,0.82,0.08,(-100,680),'Saw_Body')
 wave_hi=smooth(tree,saw,0.52,0.98,(-50,780),'Saw_Ridge'); ridge_sharp=M(tree,'POWER',saw,11.0,(-50,860),'Ridge_Sharp'); valley_sharp=M(tree,'POWER',M(tree,'SUBTRACT',1.0,saw,(-250,920)),11.0,(50,900),'Valley_Sharp')
 # clump and taper
 clump=noise_fac(tree,uv,inp.outputs['Clump Scale'],2.0,0.55,0.0,(-1750,900),'Clump_Noise'); cs=smooth(tree,clump,0.28,0.72,(-1550,900),'Clump_Select')
 taper=noise_fac(tree,VM(tree,'MULTIPLY',uv,(2.5,1.4,1.0),(-1550,1080)),1.0,2.0,0.5,0.0,(-1350,1080),'Taper_Noise'); ts=smooth(tree,taper,0.30,0.55,(-1150,1080),'Taper_Select')
 # fine fiber along flow
 fv=N(tree,'ShaderNodeCombineXYZ',(-1150,1240)); L(tree,M(tree,'MULTIPLY',along,26.0,(-1350,1300)),fv.inputs['X']); L(tree,M3(tree,'MULTIPLY_ADD',s,2.4,M(tree,'MULTIPLY',wc2,0.4,(-1350,1360)),(-1200,1360)),fv.inputs['Y']); fv.inputs['Z'].default_value=0.0
 fiber=noise_fac(tree,fv.outputs['Vector'],1.0,2.0,0.5,0.0,(-1000,1300),'Fibre')
 shape=M(tree,'MULTIPLY',ribbon,M3(tree,'MULTIPLY_ADD',cs,0.16,0.84,(-750,900),'Clump_Shape'),(50,700),'Strand_Shape'); shape=M(tree,'MULTIPLY',shape,M3(tree,'MULTIPLY_ADD',ts,0.22,0.78,(-250,900),'Taper_Shape'),(250,700))
 cfac=M3(tree,'MULTIPLY_ADD',M(tree,'POWER',wave,1.35,(-50,1000),'Wave_Color'),0.84,0.06,(250,1000),'Base_Tone'); cfac=M(tree,'MULTIPLY',cfac,M3(tree,'MULTIPLY_ADD',cs,0.24,0.88,(400,1120),'Clump_Tone'),(550,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',cs,0.5,(250,1240)),0.10,(450,1240)),(650,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',sr,0.5,(250,1360)),0.10,(450,1360)),(850,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fiber,0.5,(450,1480)),0.05,(650,1480)),(1000,1000),True)
 c=mix_color(tree,cfac,inp.outputs['Root Color'],inp.outputs['Tip Color'],'MIX',(1200,1000),'Root_Tip')
 c=mix_color(tree,M(tree,'MULTIPLY',wave_hi,0.58,(1300,840)),c,inp.outputs['Highlight Color'],'MIX',(1450,1000),'Ridge_Highlight'); c=mix_color(tree,M(tree,'MULTIPLY',ridge_sharp,0.64,(1450,900)),c,inp.outputs['Highlight Color'],'MIX',(1550,1080),'Sharp_Ridge'); c=mix_color(tree,M(tree,'MULTIPLY',valley_sharp,0.42,(1450,1160)),c,inp.outputs['Root Color'],'MIX',(1650,1160),'Sharp_Shadow')
 c=mix_color(tree,M(tree,'MULTIPLY',cs,0.18,(1050,840)),c,inp.outputs['Clump Color'],'MIX',(1400,1000),'Clump_Tint')
 sheen_up=smooth(tree,dd,M(tree,'MULTIPLY',width,0.62,(-100,460)),M(tree,'MULTIPLY',width,0.95,(-100,400)),(50,460),'Sheen_Edge')
 sheen_dn=M(tree,'SUBTRACT',1.0,smooth(tree,dd,M(tree,'MULTIPLY',width,0.98,(-100,340)),M(tree,'MULTIPLY',width,1.10,(-100,280)),(50,340),'Sheen_Fade'),(200,380))
 edge_hi=M(tree,'MULTIPLY',sheen_up,sheen_dn,(200,380),'Sheen_Band')
 c=mix_color(tree,M(tree,'MULTIPLY',edge_hi,0.30,(1200,840)),c,inp.outputs['Highlight Color'],'MIX',(1600,1000),'Sheen_Tint')
 c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(1800,1000),'Tint')
 height=M(tree,'ADD',0.14,M(tree,'MULTIPLY',wave,0.50,(1200,700)),(1400,700),False,'Fur_Height'); height=M(tree,'ADD',height,M(tree,'MULTIPLY',cs,0.10,(1300,600)),(1500,650)); height=M(tree,'ADD',height,M(tree,'MULTIPLY',fiber,0.06,(1400,540)),(1600,620))
 normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.020,(1700,400))
 ao=M(tree,'ADD',0.48,M(tree,'MULTIPLY',wave,0.32,(1300,220)),(1450,240),False,'Fur_AO'); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',cs,0.10,(1450,130)),(1600,220),True); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',fiber,0.04,(1600,100)),(1750,220),True)
 finish_group(tree,c,height,inp.outputs['Roughness'],inp.outputs['Metallic'],normal,ao)
 return tree

def build_feather():
 tree=generator_shell('SDS_Gen_Feather', 'Bird plumage: broken directional barbs, crossed fibre flow and three SDS palettes.')
 af=v1.add_float; ac=v1.add_color
 af(tree,'Strands',40.0,10.0,100.0); af(tree,'Strand Width',0.54,0.2,1.1); af(tree,'Clump Scale',8.0,1.0,40.0); af(tree,'Distortion',0.62,0.0,1.0)
 ac(tree,'Root Color',(0.0260,0.0360,0.2100,1.0)); ac(tree,'Tip Color',(0.2000,0.3000,0.9000,1.0)); ac(tree,'Clump Color',(0.0400,0.0550,0.3000,1.0)); ac(tree,'Highlight Color',(0.5000,0.6000,1.0000,1.0))
 inp=N(tree,'NodeGroupInput',(-3400,0)); uv=apply_uv(tree,inp); sep=N(tree,'ShaderNodeSeparateXYZ',(-3000,260)); L(tree,uv,sep.inputs['Vector']); u=sep.outputs['X']; v=sep.outputs['Y']
 # flow frame: across n=(0.84,0.55), along a=(0.55,-0.84)
 across=M3(tree,'MULTIPLY_ADD',u,0.84,M(tree,'MULTIPLY',v,0.55,(-2750,360)),(-2550,300),'Across_Base')
 along=M3(tree,'MULTIPLY_ADD',u,0.55,M(tree,'MULTIPLY',v,-0.84,(-2750,500)),(-2550,440),'Along_Base')
 w1=noise_fac(tree,uv,1.8,2.0,0.55,0.0,(-2950,700),'Flow_Warp_Low'); w2=noise_fac(tree,uv,5.0,2.0,0.5,0.0,(-2950,860),'Flow_Warp_Fine')
 wc1=M(tree,'SUBTRACT',w1,0.5,(-2750,700)); wc2=M(tree,'SUBTRACT',w2,0.5,(-2750,860))
 dist_amt=inp.outputs['Distortion']
 across=M(tree,'ADD',across,M(tree,'ADD',M(tree,'MULTIPLY',wc1,M(tree,'MULTIPLY',dist_amt,0.55,(-2550,700)),(-2350,700)),M(tree,'MULTIPLY',wc2,M(tree,'MULTIPLY',dist_amt,0.10,(-2550,860)),(-2350,860)),(-2150,760)),(-1950,300),label='Across_Warped')
 along=M(tree,'ADD',along,M(tree,'MULTIPLY',wc2,M(tree,'MULTIPLY',dist_amt,0.18,(-2350,900)),(-2150,900)),(-1950,440),label='Along_Warped')
 s=M(tree,'MULTIPLY',across,inp.outputs['Strands'],(-1750,320),'Strand_Index_Coord'); sf=M(tree,'FRACT',s,None,(-1550,600)); sid=M(tree,'FLOOR',s,None,(-1550,500))
 sc=N(tree,'ShaderNodeCombineXYZ',(-1350,500)); L(tree,sid,sc.inputs['X']); L(tree,inp.outputs['Seed'],sc.inputs['Y'])
 sr=white_noise(tree,sc.outputs['Vector'],(-1150,500),'Strand_Random'); sr2=white_noise(tree,sc.outputs['Vector'],(-1150,380),'Strand_Random_B',w=11.3); sr3=white_noise(tree,sc.outputs['Vector'],(-1150,260),'Strand_Random_C',w=23.7)
 center=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sr,0.5,(-950,500)),0.30,0.5,(-750,500),'Strand_Center')
 width=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sr2,0.5,(-950,380)),0.22,inp.outputs['Strand Width'],(-750,380),'Strand_Width')
 dd=M(tree,'ABSOLUTE',M(tree,'SUBTRACT',sf,center,(-550,600)),None,(-400,600),'Across_Dist')
 ribbon=M(tree,'SUBTRACT',1.0,smooth(tree,dd,M(tree,'MULTIPLY',width,0.30,(-400,500)),M(tree,'MULTIPLY',width,0.98,(-400,380)),(-250,600),'Ribbon_Soft'),(-50,600),'Ribbon')
 grad=smooth(tree,M(tree,'SUBTRACT',sf,center,(-550,760)),M(tree,'MULTIPLY',width,-0.95,(-400,820)),M(tree,'MULTIPLY',width,0.95,(-400,880)),(-250,800),'Ribbon_Gradient')
 wave_angle=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',sf,center,(-700,680)),2.0*math.pi,math.pi*0.5,(-500,680),'Wave_Angle')
 wave=M3(tree,'MULTIPLY_ADD',M(tree,'SINE',wave_angle,None,(-350,680)),0.5,0.5,(-200,680),'Wave_Profile')
 wave_hi=M(tree,'POWER',wave,9.0,(-50,780),'Wave_Ridge')
 # clump and taper
 clump=noise_fac(tree,uv,inp.outputs['Clump Scale'],2.0,0.55,0.0,(-1750,900),'Clump_Noise'); cs=smooth(tree,clump,0.28,0.72,(-1550,900),'Clump_Select')
 taper=noise_fac(tree,VM(tree,'MULTIPLY',uv,(2.5,1.4,1.0),(-1550,1080)),1.0,2.0,0.5,0.0,(-1350,1080),'Taper_Noise'); ts=smooth(tree,taper,0.30,0.55,(-1150,1080),'Taper_Select')
 break_field=noise_fac(tree,VM(tree,'MULTIPLY',uv,(7.0,19.0,1.0),(-1800,1220)),1.0,4.0,0.58,0.20,(-1600,1220),'Feather_Breaks')
 break_mask=smooth(tree,break_field,0.32,0.64,(-1400,1220),'Feather_Break_Mask')
 # fine fiber along flow
 fv=N(tree,'ShaderNodeCombineXYZ',(-1150,1240)); L(tree,M(tree,'MULTIPLY',along,26.0,(-1350,1300)),fv.inputs['X']); L(tree,M3(tree,'MULTIPLY_ADD',s,2.4,M(tree,'MULTIPLY',wc2,0.4,(-1350,1360)),(-1200,1360)),fv.inputs['Y']); fv.inputs['Z'].default_value=0.0
 fiber=noise_fac(tree,fv.outputs['Vector'],1.0,2.0,0.5,0.0,(-1000,1300),'Fibre')
 shape=M(tree,'MULTIPLY',ribbon,M3(tree,'MULTIPLY_ADD',cs,0.16,0.84,(-750,900),'Clump_Shape'),(50,700),'Strand_Shape'); shape=M(tree,'MULTIPLY',shape,M3(tree,'MULTIPLY_ADD',ts,0.22,0.78,(-250,900),'Taper_Shape'),(250,700))
 cfac=M3(tree,'MULTIPLY_ADD',M(tree,'POWER',wave,1.35,(-50,1000),'Wave_Color'),0.84,0.06,(250,1000),'Base_Tone'); cfac=M(tree,'MULTIPLY',cfac,M3(tree,'MULTIPLY_ADD',cs,0.24,0.88,(400,1120),'Clump_Tone'),(550,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',cs,0.5,(250,1240)),0.10,(450,1240)),(650,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',sr,0.5,(250,1360)),0.10,(450,1360)),(850,1000),True); cfac=M(tree,'ADD',cfac,M(tree,'MULTIPLY',M(tree,'SUBTRACT',fiber,0.5,(450,1480)),0.05,(650,1480)),(1000,1000),True)
 cfac=M3(tree,'MULTIPLY_ADD',M(tree,'SUBTRACT',cfac,0.52,(450,1200),'Break_Delta'),M3(tree,'MULTIPLY_ADD',break_mask,0.72,0.28,(450,1280),'Break_Amount'),0.52,(700,1040),'Broken_Fibres')
 c=mix_color(tree,cfac,inp.outputs['Root Color'],inp.outputs['Tip Color'],'MIX',(1200,1000),'Root_Tip')
 c=mix_color(tree,M(tree,'MULTIPLY',wave_hi,0.38,(1300,840)),c,inp.outputs['Highlight Color'],'MIX',(1450,1000),'Ridge_Highlight')
 c=mix_color(tree,M(tree,'MULTIPLY',cs,0.18,(1050,840)),c,inp.outputs['Clump Color'],'MIX',(1400,1000),'Clump_Tint')
 sheen_up=smooth(tree,dd,M(tree,'MULTIPLY',width,0.62,(-100,460)),M(tree,'MULTIPLY',width,0.95,(-100,400)),(50,460),'Sheen_Edge')
 sheen_dn=M(tree,'SUBTRACT',1.0,smooth(tree,dd,M(tree,'MULTIPLY',width,0.98,(-100,340)),M(tree,'MULTIPLY',width,1.10,(-100,280)),(50,340),'Sheen_Fade'),(200,380))
 edge_hi=M(tree,'MULTIPLY',sheen_up,sheen_dn,(200,380),'Sheen_Band')
 c=mix_color(tree,M(tree,'MULTIPLY',edge_hi,0.30,(1200,840)),c,inp.outputs['Highlight Color'],'MIX',(1600,1000),'Sheen_Tint')
 c=mix_color(tree,1.0,c,inp.outputs['Tint'],'MULTIPLY',(1800,1000),'Tint')
 height=M(tree,'ADD',0.14,M(tree,'MULTIPLY',wave,0.50,(1200,700)),(1400,700),False,'Fur_Height'); height=M(tree,'ADD',height,M(tree,'MULTIPLY',cs,0.10,(1300,600)),(1500,650)); height=M(tree,'ADD',height,M(tree,'MULTIPLY',fiber,0.06,(1400,540)),(1600,620))
 normal=bump_from_height(tree,height,inp.outputs['Normal Strength'],0.020,(1700,400))
 ao=M(tree,'ADD',0.48,M(tree,'MULTIPLY',wave,0.32,(1300,220)),(1450,240),False,'Fur_AO'); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',cs,0.10,(1450,130)),(1600,220),True); ao=M(tree,'ADD',ao,M(tree,'MULTIPLY',fiber,0.04,(1600,100)),(1750,220),True)
 finish_group(tree,c,height,inp.outputs['Roughness'],inp.outputs['Metallic'],normal,ao)
 return tree

MATERIALS = [
    {
        "name": "SDS_P_BlueBrick",
        "label": "BlueBrick",
        "group": "SDS_Gen_Brick",
        "source": "C:/Programs/Adobe/SDS/BlueBrick/BlueBrick.sbs",
        "params": {
            "Columns": 9.0, "Rows": 30.0, "Mortar Width": 0.0018, "Bevel Width": 0.060,
            "Variation": 0.60, "Seed": 7.0, "Roughness": 1.0, "Metallic": 0.0,
            "Normal Strength": 0.45, "AO Strength": 1.0,
            "Color A": (0.3013, 0.2597, 0.2215, 1.0),
            "Color B": (0.2736, 0.2356, 0.2011, 1.0),
            "Color C": (0.2438, 0.2087, 0.1778, 1.0),
            "Color D": (0.4800, 0.4200, 0.3600, 1.0),
            "Mortar Color": (0.1600, 0.1450, 0.1250, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.3013, 0.2597, 0.2215, 1.0),
    },
    {
        "name": "SDS_P_WoodSquareFloor",
        "label": "WoodSquareFloor",
        "group": "SDS_Gen_WoodPlanks",
        "source": "C:/Programs/Adobe/SDS/WoodSquareFloor/WoodSquareFloor.sbs",
        "params": {
            "Plank Rows": 10.0, "Gap Width": 0.0018, "Bevel Width": 0.006,
            "Grain Scale": 1.0, "Variation": 0.50, "Seed": 3.0,
            "Roughness": 0.35, "Metallic": 0.0, "Normal Strength": 0.40, "AO Strength": 1.0,
            "Color A": (0.1870, 0.0950, 0.0520, 1.0),
            "Color B": (0.2240, 0.1200, 0.0700, 1.0),
            "Color C": (0.1640, 0.0830, 0.0440, 1.0),
            "Highlight Color": (0.4350, 0.2650, 0.1680, 1.0),
            "Seam Color": (0.0550, 0.0310, 0.0180, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.1870, 0.0950, 0.0520, 1.0),
    },
    {
        "name": "SDS_P_BlanksInRow_A",
        "label": "BlanksInRow A",
        "group": "SDS_Gen_Blanks",
        "source": "C:/Programs/Adobe/SDS/BlanksInRow/BlanksInRow.sbs (basecolor)",
        "params": {
            "Panel Rows": 10.0, "Gap Width": 0.0015, "Bevel Width": 0.007, "Cloud Scale": 2.1,
            "Variation": 0.75, "Seed": 1.0, "Roughness": 0.35, "Metallic": 0.0,
            "Normal Strength": 0.10, "AO Strength": 1.0,
            "Color A": (0.6409, 0.3333, 0.2490, 1.0),
            "Color B": (0.8493, 0.4736, 0.3693, 1.0),
            "Color C": (0.9941, 0.7371, 0.6032, 1.0),
            "Stain Color": (0.2153, 0.1031, 0.0748, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.8493, 0.4736, 0.3693, 1.0),
    },
    {
        "name": "SDS_P_BlanksInRow_B",
        "label": "BlanksInRow B",
        "group": "SDS_Gen_Blanks",
        "source": "C:/Programs/Adobe/SDS/BlanksInRow/BlanksInRow.sbs (basecolor2)",
        "params": {
            "Panel Rows": 10.0, "Gap Width": 0.0015, "Bevel Width": 0.007, "Cloud Scale": 2.1,
            "Variation": 0.70, "Seed": 2.0, "Roughness": 0.35, "Metallic": 0.0,
            "Normal Strength": 0.10, "AO Strength": 1.0,
            "Color A": (0.7326, 0.6071, 0.3586, 1.0),
            "Color B": (0.9248, 0.7843, 0.4972, 1.0),
            "Color C": (0.9939, 0.8998, 0.6050, 1.0),
            "Stain Color": (0.2275, 0.1826, 0.0996, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.9248, 0.7843, 0.4972, 1.0),
    },
    {
        "name": "SDS_P_Fur",
        "label": "Fur",
        "group": "SDS_Gen_Fur",
        "source": "C:/Programs/Adobe/SDS/Fur/Fur.sbs",
        "params": {
            "Strands": 15.0, "Strand Width": 0.88,
            "Clump Scale": 4.0, "Distortion": 0.45, "Variation": 0.50, "Seed": 5.0,
            "Roughness": 0.612, "Metallic": 0.0, "Normal Strength": 0.18, "AO Strength": 1.0,
            "Root Color": (0.2050, 0.0370, 0.0200, 1.0),
            "Tip Color": (0.9200, 0.3800, 0.2000, 1.0),
            "Clump Color": (0.2100, 0.0410, 0.0220, 1.0),
            "Highlight Color": (1.0000, 0.7200, 0.4700, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.6008, 0.2052, 0.1194, 1.0),
    },
    {
        "name": "SDS_P_Bird_Blue",
        "label": "Bird Blue",
        "group": "SDS_Gen_Feather",
        "source": "C:/Programs/Adobe/SDS/Bird/Blue/Blue_basecolor.png",
        "params": {
            "Strands": 40.0, "Strand Width": 0.54, "Clump Scale": 8.0, "Distortion": 0.62,
            "Variation": 0.55, "Seed": 2.0, "Roughness": 0.48, "Metallic": 0.0,
            "Normal Strength": 0.20, "AO Strength": 0.9,
            "Root Color": (0.0260, 0.0360, 0.2100, 1.0),
            "Tip Color": (0.2000, 0.3000, 0.9000, 1.0),
            "Clump Color": (0.5000, 0.6000, 1.0000, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.1276, 0.1767, 0.6311, 1.0),
    },
    {
        "name": "SDS_P_Bird_Orange",
        "label": "Bird Orange",
        "group": "SDS_Gen_Feather",
        "source": "C:/Programs/Adobe/SDS/Bird/Orange/Orange_basecolor.png",
        "params": {
            "Strands": 40.0, "Strand Width": 0.54, "Clump Scale": 8.0, "Distortion": 0.62,
            "Variation": 0.55, "Seed": 2.0, "Roughness": 0.48, "Metallic": 0.0,
            "Normal Strength": 0.20, "AO Strength": 0.9,
            "Root Color": (0.2550, 0.0850, 0.0200, 1.0),
            "Tip Color": (0.9600, 0.5200, 0.2100, 1.0),
            "Clump Color": (1.0000, 0.8000, 0.5200, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.6339, 0.3168, 0.1286, 1.0),
    },
    {
        "name": "SDS_P_Bird_White",
        "label": "Bird White",
        "group": "SDS_Gen_Feather",
        "source": "C:/Programs/Adobe/SDS/Bird/White/White_basecolor.png",
        "params": {
            "Strands": 40.0, "Strand Width": 0.54, "Clump Scale": 8.0, "Distortion": 0.62,
            "Variation": 0.55, "Seed": 2.0, "Roughness": 0.48, "Metallic": 0.0,
            "Normal Strength": 0.20, "AO Strength": 0.9,
            "Root Color": (0.3800, 0.3400, 0.2100, 1.0),
            "Tip Color": (0.9900, 0.9300, 0.7000, 1.0),
            "Clump Color": (1.0000, 0.9800, 0.8600, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),
        },
        "swatch": (0.6297, 0.6048, 0.4185, 1.0),
    },
]


# --------------------------------------------------------------------------
# materials, preview, report
# --------------------------------------------------------------------------

make_material = v1.make_material


def make_preview(materials):
    scene = bpy.context.scene
    scene.name = "SDS_Procedural_Preview"
    for ob in list(scene.objects):
        bpy.data.objects.remove(ob, do_unlink=True)

    world = bpy.data.worlds.new("SDS_Procedural_World")
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = (0.018, 0.020, 0.024, 1.0)
    background.inputs["Strength"].default_value = 0.30
    scene.world = world

    backdrop_mesh = bpy.data.meshes.new("SDS_Procedural_Backdrop_Mesh")
    backdrop_mesh.from_pydata([(-9, 0.45, -5.2), (9, 0.45, -5.2), (9, 0.45, 5.2), (-9, 0.45, 5.2)], [], [(0, 1, 2, 3)])
    backdrop = bpy.data.objects.new("SDS_Procedural_Backdrop", backdrop_mesh)
    scene.collection.objects.link(backdrop)
    backdrop_mat = bpy.data.materials.new("SDS_Procedural_Backdrop_Material")
    backdrop_mat.use_nodes = True
    bp = backdrop_mat.node_tree.nodes.get("Principled BSDF")
    bp.inputs["Base Color"].default_value = (0.012, 0.013, 0.016, 1.0)
    bp.inputs["Roughness"].default_value = 0.92
    backdrop_mesh.materials.append(backdrop_mat)

    frame_mat = bpy.data.materials.new("SDS_Procedural_Frame_Material")
    frame_mat.use_nodes = True
    fp = frame_mat.node_tree.nodes.get("Principled BSDF")
    fp.inputs["Base Color"].default_value = (0.028, 0.030, 0.034, 1.0)
    fp.inputs["Roughness"].default_value = 0.80

    label_mat = bpy.data.materials.new("SDS_Procedural_Label_Material")
    label_mat.use_nodes = True
    label_mat.node_tree.nodes.clear()
    emission = N(label_mat.node_tree, "ShaderNodeEmission", (0, 0))
    emission.inputs["Color"].default_value = (0.86, 0.89, 0.94, 1.0)
    emission.inputs["Strength"].default_value = 1.25
    label_out = N(label_mat.node_tree, "ShaderNodeOutputMaterial", (250, 0))
    L(label_mat.node_tree, emission.outputs[0], label_out.inputs["Surface"])

    tile = 2.44
    gap_x = 0.18
    gap_y = 0.48
    step_x = tile + gap_x
    step_y = tile + gap_y
    for index, (definition, material) in enumerate(materials):
        column = index % 4
        row = index // 4
        x = (column - 1.5) * step_x
        z = (0.5 - row) * step_y + 0.10

        frame_mesh = bpy.data.meshes.new("FRAME_MESH_" + definition["name"])
        pad = tile * 0.5 + 0.035
        frame_mesh.from_pydata([(x - pad, 0.06, z - pad), (x + pad, 0.06, z - pad), (x + pad, 0.06, z + pad), (x - pad, 0.06, z + pad)], [], [(0, 1, 2, 3)])
        frame_obj = bpy.data.objects.new("FRAME_PLANE_" + definition["name"], frame_mesh)
        scene.collection.objects.link(frame_obj)
        frame_mesh.materials.append(frame_mat)

        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(x, 0.0, z), rotation=(math.pi / 2, 0.0, 0.0))
        panel = bpy.context.object
        panel.name = "PROC_" + definition["name"]
        panel.scale = (tile, tile, 1.0)
        panel.data.materials.append(material)

        curve = bpy.data.curves.new("LABEL_" + definition["name"], type="FONT")
        curve.body = definition["label"]
        curve.align_x = "CENTER"
        curve.align_y = "CENTER"
        curve.size = 0.145
        label = bpy.data.objects.new("LABEL_" + definition["name"], curve)
        label.location = (x, -0.02, z - tile * 0.5 - 0.20)
        label.rotation_euler = (math.pi / 2, 0.0, 0.0)
        label.data.materials.append(label_mat)
        scene.collection.objects.link(label)

    camera_data = bpy.data.cameras.new("SDS_Procedural_Camera")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 11.55
    camera = bpy.data.objects.new("SDS_Procedural_Camera", camera_data)
    camera.location = (0.0, -12.0, 0.10)
    camera.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(camera)
    scene.camera = camera

    for name, location, energy, size in (
        ("SDS_Procedural_Key", (-4.2, -6.4, 4.6), 430.0, 5.0),
        ("SDS_Procedural_Fill", (4.4, -6.4, 3.2), 320.0, 5.0),
        ("SDS_Procedural_Low", (0.0, -6.6, -3.8), 210.0, 4.0),
    ):
        light_data = bpy.data.lights.new(name, "AREA")
        light_data.energy = energy
        light_data.shape = "DISK"
        light_data.size = size
        light = bpy.data.objects.new(name, light_data)
        light.location = location
        light.rotation_euler = (Vector((0.0, 0.0, 0.0)) - light.location).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)

    try:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 2000
    scene.render.resolution_y = 1200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0
    scene.render.filepath = str(PREVIEWS / "SDS-Procedural-v2.png")


def write_readme(manifest):
    lines = [
        "# SDS-Procedural-v2",
        "",
        "仿照 `C:\\Programs\\Adobe\\SDS` 中 Substance Designer 节点组的输出流程，重建的 Blender 程序化材质库。",
        "这里复刻的是**节点组生成六通道材质的过程**：图案生成或平铺 -> 倒角与模糊 -> 色层与磨损 -> 高度、法线、粗糙度、AO。SDS 导出的贴图只作为对照参考。",
        "",
        "## 流程",
        "",
        "每个 `SDS_Gen_*` 节点组都输出六条通道：",
        "",
        "- `BaseColor`：图案底色 + 分层颜色变化 + 污渍或磨损。",
        "- `Height`：图案高度、倒角、缝隙和细噪声。",
        "- `Roughness`：基础粗糙度叠加图案与污渍变化。",
        "- `Metallic`：来自 SDS 图的常量为 0。",
        "- `Normal`：由 `Height` 经 Bump 生成。",
        "- `AO`：由缝隙、倒角和凹陷生成的腔体遮罩。",
        "",
        "材质外壳把 `BaseColor x AO` 接到 Principled BSDF，并接上 `Roughness`、`Metallic`、`Normal`。",
        "",
        "## 对应关系",
        "",
        "| Blender 节点组 | SDS 图 | 主要阶段 |",
        "|---|---|---|",
        "| `SDS_Gen_Brick` | BlueBrick.sbs | 9x30 错缝砖 tile_generator -> 缝隙与倒角 -> 砖面色层 -> 粗中细噪声 -> 高度/AO/法线 |",
        "| `SDS_Gen_WoodPlanks` | WoodSquareFloor.sbs | 1x4 板条 tile_generator -> 缝隙与倒角 -> 拉伸木纹与年轮 -> 木材色层 -> 高度/AO/法线 |",
        "| `SDS_Gen_Blanks` | BlanksInRow.sbs | 单张面板（tile_generator x=1）-> 边框倒角 -> 横向色带 -> 污渍 -> 高度/AO/法线 |",
        "| `SDS_Gen_Fur` | Fur.sbs | 毛束波形 -> 倒角 -> 方向扰动 -> 20x40 tile_sampler -> 根部/梢部/毛簇色 -> HBAO 语义的 AO |",
        "| `SDS_Gen_Feather` | Bird/*_basecolor | 羽片 cell -> 羽枝波形与羽轴阴影 -> 三套配色 -> 高度/AO/法线 |",
        "",
        "## 使用",
        "",
        "八个材质共享五个生成器。生成器暴露 `Scale`、`Rotation`、`Variation`、`Seed`、`Roughness`、`Metallic`、`Normal Strength`、`AO Strength`、`Tint`，以及各自的图案参数。",
        "`Seed` 控制每块砖、每块板或每个毛束单元的随机差异；`Variation` 控制污渍和颜色层的强度。",
        "",
        "## 与 SDS 的差异",
        "",
        "SDS 图使用了 Bevel、Blur HQ、Slope Blur、HBAO、Curvature Smooth 等库节点，其中 HBAO、Curvature 和 Slope Blur 依赖多点邻域采样。",
        "本版用 Blender 的图案边距、腔体遮罩和 Bump 复现同一段输出语义。它是可编辑的程序化重建，不是逐像素克隆；原始导出的贴图基准仍在 `SDS-Restoration-v1`。",
        "",
        "## 文件",
        "",
        "- `SDS-Procedural-v2.blend`：材质库、五个生成器和 4x2 预览场景。",
        "- `previews/SDS-Procedural-v2.png`：预览渲染。",
        "- `reports/build.json`：材质、参数和节点组统计。",
        "- `reports/graphs/`：从 `.sbs` 解析出的原始节点图。",
        "- `reports/palette.json`：从 SDS 导出图提取的线性色板。",
        "- `recovery/`：与正式文件哈希一致的恢复副本。",
        "",
        "## 来源",
        "",
        f"- SDS 根目录：`{manifest['source_root']}`",
        f"- 构建时间：`{manifest['created']}`",
        f"- Blender：`{manifest['blender']}`",
        "",
        "SDS 源目录只读；未使用 `261018-PCG-Plants` 或 `261006-PCG` 的材质与 PCG 资源。",
    ]
    (OUT / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    ensure_dirs()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0

    build_brick()
    build_wood()
    build_blanks()
    build_fur()
    build_feather()

    materials = [(definition, make_material(definition)) for definition in MATERIALS]
    make_preview(materials)

    probe = "\n".join([
        "SDS-Procedural-v2",
        "Procedural reconstruction of the SDS node-group output flow.",
        "Generators: " + ", ".join(sorted(g.name for g in bpy.data.node_groups)),
        "Materials: " + ", ".join(d["name"] for d, _ in materials),
    ])
    bpy.data.texts.new("SDS_Procedural_README").write(probe)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH), compress=True)

    main_hash = hashlib_sha256(BLEND_PATH)
    recovery_blend = RECOVERY / BLEND_PATH.name
    shutil_copy(BLEND_PATH, recovery_blend)
    if hashlib_sha256(recovery_blend) != main_hash:
        raise RuntimeError("Recovery copy hash mismatch")

    manifest = {
        "schema": "lab-b.sds-procedural.v2",
        "created": _now(),
        "source_root": "C:\\Programs\\Adobe\\SDS",
        "output_blend": str(BLEND_PATH),
        "blender": bpy.app.version_string,
        "materials": [
            {
                "name": definition["name"],
                "generator": definition["group"],
                "source": definition["source"],
                "params": definition["params"],
                "node_count": len(bpy.data.node_groups[definition["group"]].nodes),
            }
            for definition, _ in materials
        ],
        "generators": {
            group.name: {
                "nodes": len(group.nodes),
                "inputs": [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "INPUT"],
                "outputs": [s.name for s in group.interface.items_tree if s.item_type == "SOCKET" and s.in_out == "OUTPUT"],
            }
            for group in bpy.data.node_groups
            if group.name.startswith("SDS_Gen_")
        },
        "recovery": {"path": str(recovery_blend), "sha256": hashlib_sha256(recovery_blend)},
        "notes": [
            "Procedural reconstruction of the SDS node-graph output flow.",
            "No image textures are used by the procedural generators.",
            "SDS-Restoration-v1 remains the baked reference for A/B.",
        ],
    }
    (REPORTS / "build.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    v1_reports = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v1" / "reports"
    v1_graphs = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Restoration-v1" / "reports" / "graphs"
    graphs = REPORTS / "graphs"
    graphs.mkdir(parents=True, exist_ok=True)
    if v1_graphs.is_dir():
        for source in v1_graphs.glob("*.json"):
            shutil_copy(source, graphs / source.name)
    for name in ("palette.json", "ab_compare.json"):
        source = v1_reports / name
        if source.is_file():
            shutil_copy(source, REPORTS / name)

    write_readme(manifest)
    print("__SDS_PROCEDURAL_V2_BUILT__", BLEND_PATH, flush=True)


def hashlib_sha256(path: Path) -> str:
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def shutil_copy(source: Path, target: Path) -> None:
    import shutil
    shutil.copy2(source, target)


def _now() -> str:
    import datetime
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


if __name__ == "__main__":
    main()

