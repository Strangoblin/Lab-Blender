from pathlib import Path
p=Path(r'C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py')
s=p.read_text(encoding='utf-8')
reps={
'add_float(tree, "Plank Rows", 6.0, 2.0, 12.0, "Horizontal planks inside the central diamond.")':'add_float(tree, "Plank Rows", 10.0, 2.0, 20.0, "Horizontal planks inside the central diamond.")',
'add_float(tree, "Gap Width", 0.012, 0.0, 0.04, "Recessed seam width.")':'add_float(tree, "Gap Width", 0.0015, 0.0, 0.04, "Recessed seam width.")',
'add_float(tree, "Bevel Width", 0.050, 0.0, 0.12, "Bevel width around every seam.")':'add_float(tree, "Bevel Width", 0.007, 0.0, 0.12, "Bevel width around every seam.")',
'add_float(tree, "Gap Width", 0.008, 0.0, 0.04, "Recessed seam width.")':'add_float(tree, "Gap Width", 0.0015, 0.0, 0.04, "Recessed seam width.")',
'add_float(tree, "Bevel Width", 0.035, 0.0, 0.12, "Bevel width around each blank.")':'add_float(tree, "Bevel Width", 0.007, 0.0, 0.12, "Bevel width around each blank.")',
'add_float(tree, "Strands", 26.0, 4.0, 80.0, "Number of strands across the tile.")':'add_float(tree, "Strands", 16.0, 4.0, 80.0, "Number of strands across the tile.")',
'add_float(tree, "Distortion", 0.30, 0.0, 1.5, "Flow warp strength.")':'add_float(tree, "Distortion", 0.50, 0.0, 1.5, "Flow warp strength.")',
'M(tree, "MULTIPLY", wc, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.42, (-2500, 760)), (-2300, 760))':'M(tree, "MULTIPLY", wc, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.55, (-2500, 760)), (-2300, 760))',
'M(tree, "MULTIPLY", wc2, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.28, (-2500, 900)), (-2300, 900))':'M(tree, "MULTIPLY", wc2, M(tree, "MULTIPLY", inp.outputs["Distortion"], 0.40, (-2500, 900)), (-2300, 900))',
'M(tree, "SUBTRACT", srnd, 0.5, (-1100, 280)), 0.18, 0.5':'M(tree, "SUBTRACT", srnd, 0.5, (-1100, 280)), 0.26, 0.5',
'M(tree, "SUBTRACT", srnd2, 0.5, (-1100, 160)), 0.28, inp.outputs["Strand Width"]':'M(tree, "SUBTRACT", srnd2, 0.5, (-1100, 160)), 0.36, inp.outputs["Strand Width"]',
'M3(tree, "MULTIPLY_ADD", ribbon, 0.50, 0.16, (100, 980))':'M3(tree, "MULTIPLY_ADD", ribbon, 0.42, 0.20, (100, 980))',
'M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.12':'M(tree, "SUBTRACT", srnd, 0.5, (100, 1100)), 0.16',
'M(tree, "MULTIPLY", fiber, 0.06, (900, 840))':'M(tree, "MULTIPLY", fiber, 0.10, (900, 840))',
'M(tree, "ADD", 0.54, M(tree, "MULTIPLY", strand, 0.30, (700, 180))':'M(tree, "ADD", 0.56, M(tree, "MULTIPLY", strand, 0.30, (700, 180))',
'add_float(tree, "Barb Scale", 13.0, 2.0, 60.0, "Barb frequency across the feather flow.")':'add_float(tree, "Barb Scale", 24.0, 2.0, 80.0, "Barb frequency across the feather flow.")',
'M(tree, "MULTIPLY", barb, 0.50, (-550, 980)), 0.10':'M(tree, "MULTIPLY", barb, 0.40, (-550, 980)), 0.16',
'M(tree, "MULTIPLY", ridge, 0.12, (-350, 860))':'M(tree, "MULTIPLY", ridge, 0.16, (-350, 860))',
'M(tree, "SUBTRACT", 1.0, cfac, (350, 840)), 0.16':'M(tree, "SUBTRACT", 1.0, cfac, (350, 840)), 0.10',
}
for old,new in reps.items():
    n=s.count(old)
    if n!=1: print('COUNT',n,old[:80])
    s=s.replace(old,new)
# material params
s=s.replace('"Plank Rows": 6.0, "Gap Width": 0.012, "Bevel Width": 0.050','"Plank Rows": 10.0, "Gap Width": 0.0015, "Bevel Width": 0.007')
s=s.replace('"Panel Rows": 10.0, "Gap Width": 0.008, "Bevel Width": 0.035','"Panel Rows": 10.0, "Gap Width": 0.0015, "Bevel Width": 0.007')
s=s.replace('"Strands": 26.0, "Strand Width": 0.55,','"Strands": 16.0, "Strand Width": 0.60,')
s=s.replace('"Clump Scale": 6.0, "Distortion": 0.25,','"Clump Scale": 5.0, "Distortion": 0.50,')
s=s.replace('"Barb Scale": 13.0, "Patch Scale": 5.0, "Distortion": 0.40,','"Barb Scale": 24.0, "Patch Scale": 5.0, "Distortion": 0.40,')
p.write_text(s,encoding='utf-8')
