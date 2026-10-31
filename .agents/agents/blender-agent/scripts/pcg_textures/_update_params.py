from pathlib import Path
p=Path(r'C:\Programs\Blender\Blender Project\Lab-B\.agents\agents\blender-agent\scripts\pcg_textures\build_sds_procedural_v2.py')
s=p.read_text(encoding='utf-8')
reps={
'"Columns": 1.0, "Rows": 4.0, "Gap Width": 0.012, "Bevel Width": 0.06,':'"Central Size": 0.30, "Ring Spacing": 0.145, "Plank Rows": 6.0, "Gap Width": 0.012, "Bevel Width": 0.050,',
'"Border": 0.008, "Bevel Width": 0.05, "Band Count": 5.0,':'"Panel Rows": 10.0, "Gap Width": 0.008, "Bevel Width": 0.035, "Cloud Scale": 2.1,',
'"Cells X": 20.0, "Cells Y": 40.0, "Strand Width": 0.55,':'"Strands": 26.0, "Strand Width": 0.55,',
'"Cell Scale": 18.0, "Barb Scale": 34.0, "Distortion": 2.0,':'"Barb Scale": 13.0, "Patch Scale": 5.0, "Distortion": 0.40,',
}
for old,new in reps.items():
    print(old[:40], s.count(old)); s=s.replace(old,new)
p.write_text(s,encoding='utf-8')
