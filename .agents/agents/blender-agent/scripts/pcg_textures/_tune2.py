from pathlib import Path
p=Path(r'C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py')
s=p.read_text(encoding='utf-8')
reps={
# Wood contrast and depth
'M(tree, "MULTIPLY", gdark, 0.34, (-1100, 2380))':'M(tree, "MULTIPLY", gdark, 0.55, (-1100, 2380))',
'M(tree, "MULTIPLY", glight, 0.30, (-1100, 2500))':'M(tree, "MULTIPLY", glight, 0.50, (-1100, 2500))',
'smooth(tree, grain, 0.38, 0.68, (-1300, 2380), "Grain_Dark")':'smooth(tree, grain, 0.40, 0.62, (-1300, 2380), "Grain_Dark")',
'smooth(tree, grain, 0.62, 0.90, (-1300, 2500), "Grain_Light")':'smooth(tree, grain, 0.58, 0.84, (-1300, 2500), "Grain_Light")',
'M(tree, "MULTIPLY", rim, 0.22, (-300, 2650))':'M(tree, "MULTIPLY", rim, 0.35, (-300, 2650))',
'M(tree, "ADD", 0.48, M(tree, "MULTIPLY", face, 0.27, (100, 1300)), (300, 1300), label="Parquet_Height")':'M(tree, "ADD", 0.26, M(tree, "MULTIPLY", face, 0.50, (100, 1300)), (300, 1300), label="Parquet_Height")',
'M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.07, (300, 1180)), (500, 1250))':'M(tree, "ADD", height, M(tree, "MULTIPLY", grain, 0.06, (300, 1180)), (500, 1250))',
'M(tree, "ADD", 0.66, M(tree, "MULTIPLY", face, 0.30, (500, 760)), (700, 760))':'M(tree, "ADD", 0.34, M(tree, "MULTIPLY", face, 0.64, (500, 760)), (700, 760))',
# Blanks contrast, seams and height
'M(tree, "MULTIPLY", cloud_sel, 0.55, (-1000, 1040))':'M(tree, "MULTIPLY", cloud_sel, 0.70, (-1000, 1040))',
'M(tree, "MULTIPLY", fine_sel, 0.10, (-900, 900))':'M(tree, "MULTIPLY", fine_sel, 0.14, (-900, 900))',
'smooth(tree, fine, 0.08, 0.38, (-900, 780)), 0.055':'smooth(tree, fine, 0.08, 0.38, (-900, 780)), 0.020',
'mix_color(tree, gap_fac, c_dark, inp.outputs["Stain Color"], "MIX", (100, 1180), "Seam_Color")':'mix_color(tree, M(tree, "MULTIPLY", gap_fac, 0.55, (0, 1180)), c_dark, inp.outputs["Stain Color"], "MIX", (100, 1180), "Seam_Color")',
'M(tree, "MULTIPLY", rim, 0.15, (250, 1500))':'M(tree, "MULTIPLY", rim, 0.25, (250, 1500))',
'M(tree, "ADD", 0.70, M(tree, "MULTIPLY", face, 0.21, (250, 700)), (450, 700), label="Blank_Height")':'M(tree, "ADD", 0.61, M(tree, "MULTIPLY", face, 0.20, (250, 700)), (450, 700), label="Blank_Height")',
'M(tree, "SUBTRACT", cloud, 0.5, (250, 580)), 0.055':'M(tree, "SUBTRACT", cloud, 0.5, (250, 580)), 0.120',
'M(tree, "SUBTRACT", fine, 0.5, (450, 460)), 0.025':'M(tree, "SUBTRACT", fine, 0.5, (450, 460)), 0.050',
'M(tree, "ADD", 0.74, M(tree, "MULTIPLY", face, 0.20, (650, 100)), (850, 100))':'M(tree, "ADD", 0.55, M(tree, "MULTIPLY", face, 0.39, (650, 100)), (850, 100))',
# Fur depth and sheen
'M3(tree, "MULTIPLY_ADD", ribbon, 0.42, 0.20, (100, 980))':'M3(tree, "MULTIPLY_ADD", ribbon, 0.55, 0.12, (100, 980))',
'M(tree, "SUBTRACT", clump_s, 0.5, (100, 860)), 0.20':'M(tree, "SUBTRACT", clump_s, 0.5, (100, 860)), 0.25',
'M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.16':'M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.20',
'M(tree, "MULTIPLY", fiber, 0.10, (900, 840))':'M(tree, "MULTIPLY", fiber, 0.12, (900, 840))',
'M(tree, "ADD", 0.36, M(tree, "MULTIPLY", strand, 0.18, (700, 520)), (900, 520), label="Fur_Height")':'M(tree, "ADD", 0.30, M(tree, "MULTIPLY", strand, 0.28, (700, 520)), (900, 520), label="Fur_Height")',
'M(tree, "MULTIPLY", clump_s, 0.04, (900, 400))':'M(tree, "MULTIPLY", clump_s, 0.06, (900, 400))',
'M(tree, "MULTIPLY", fiber, 0.03, (1100, 360))':'M(tree, "MULTIPLY", fiber, 0.04, (1100, 360))',
'M(tree, "ADD", 0.56, M(tree, "MULTIPLY", strand, 0.30, (700, 180)), (900, 180))':'M(tree, "ADD", 0.46, M(tree, "MULTIPLY", strand, 0.40, (700, 180)), (900, 180))',
'M(tree, "MULTIPLY", clump_s, 0.04, (900, 60))':'M(tree, "MULTIPLY", clump_s, 0.04, (900, 60))',
# Feather frequency and softer amplitude
'add_float(tree, "Barb Scale", 24.0, 2.0, 80.0, "Barb frequency across the feather flow.")':'add_float(tree, "Barb Scale", 38.0, 2.0, 120.0, "Barb frequency across the feather flow.")',
'M(tree, "MULTIPLY", barb, 0.40, (-550, 980)), 0.16':'M(tree, "MULTIPLY", barb, 0.30, (-550, 980)), 0.18',
'M(tree, "MULTIPLY", ridge, 0.16, (-350, 860))':'M(tree, "MULTIPLY", ridge, 0.20, (-350, 860))',
'M(tree, "MULTIPLY", ridge, 0.10, (550, 1120))':'M(tree, "MULTIPLY", ridge, 0.16, (550, 1120))',
}
for old,new in reps.items():
    n=s.count(old)
    if n!=1: print('COUNT',n,old[:90])
    s=s.replace(old,new)
# Material defaults
s=s.replace('"Barb Scale": 24.0, "Patch Scale": 5.0, "Distortion": 0.40,','"Barb Scale": 38.0, "Patch Scale": 5.0, "Distortion": 0.40,')
# Add Fur highlight input after Clump Color
old='''    add_color(tree, "Clump Color", (0.6008, 0.2052, 0.1194, 1.0), "Clump tint.")

    inp = N(tree, "NodeGroupInput", (-3400, 0))'''
new='''    add_color(tree, "Clump Color", (0.6008, 0.2052, 0.1194, 1.0), "Clump tint.")
    add_color(tree, "Highlight Color", (0.9939, 0.4567, 0.2646, 1.0), "Fine sheen highlight.")

    inp = N(tree, "NodeGroupInput", (-3400, 0))'''
if s.count(old)!=1: print('fur highlight input count',s.count(old))
s=s.replace(old,new)
# Add sheen mix before base tint
old='''    c_fiber = mix_color(tree, M(tree, "MULTIPLY", fiber, 0.12, (900, 840)), c_clump, inp.outputs["Tip Color"], "MIX", (1100, 1000), "Fibre_Tint")
    base = mix_color(tree, 1.0, c_fiber, inp.outputs["Tint"], "MULTIPLY", (1300, 1000), "Tint")'''
new='''    c_fiber = mix_color(tree, M(tree, "MULTIPLY", fiber, 0.12, (900, 840)), c_clump, inp.outputs["Tip Color"], "MIX", (1100, 1000), "Fibre_Tint")
    sheen = smooth(tree, ribbon, 0.72, 1.0, (900, 1160), "Ribbon_Sheen")
    c_sheen = mix_color(tree, M(tree, "MULTIPLY", sheen, 0.24, (1100, 1160)), c_fiber, inp.outputs["Highlight Color"], "MIX", (1250, 1000), "Sheen_Tint")
    base = mix_color(tree, 1.0, c_sheen, inp.outputs["Tint"], "MULTIPLY", (1450, 1000), "Tint")'''
if s.count(old)!=1: print('fur sheen count',s.count(old))
s=s.replace(old,new)
# Material fur add highlight param
old='''            "Clump Color": (0.6008, 0.2052, 0.1194, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),'''
new='''            "Clump Color": (0.6008, 0.2052, 0.1194, 1.0),
            "Highlight Color": (0.9939, 0.4567, 0.2646, 1.0),
            "Tint": (1.0, 1.0, 1.0, 1.0),'''
if s.count(old)!=1: print('fur param highlight count',s.count(old))
s=s.replace(old,new)
# lower fur normal
s=s.replace('"Roughness": 0.612, "Metallic": 0.0, "Normal Strength": 0.32, "AO Strength": 1.0,','"Roughness": 0.612, "Metallic": 0.0, "Normal Strength": 0.18, "AO Strength": 1.0,')
p.write_text(s,encoding='utf-8')
