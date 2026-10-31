from pathlib import Path
import bpy,json
s=Path('Data/261018-PCG-Plants/experiments/bezier-cone-v1/sources/session-copy.blend').resolve()
bpy.ops.wm.open_mainfile(filepath=str(s),use_scripts=False)
r=json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
for k,a in r['recipes'].items():print(k,list(a),list(a['axes'][0]),str(a['axes'][0])[:450])
print('smooth',r['smooth_group'])
