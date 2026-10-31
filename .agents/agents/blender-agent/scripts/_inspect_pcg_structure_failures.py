"""Temporary read-only diagnostic: coordinate duplicates and normals."""
import sys
import json
from pathlib import Path
from collections import defaultdict
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate_pcg_structures import Router,read_mesh,topology,locks
import pcg_structure_core as core
from validate_building_pcg import interface_sockets
scene=bpy.data.scenes['PCG_Structure_Lab'];bpy.context.window.scene=scene
tree=bpy.data.node_groups['PCG_Building_Structures'];router=Router(tree)
for pid,out,rowid in ((0,'Surface',0),(1,'Essential Structure',1),(1,'Essential Structure',2)):
    recipe=bpy.data.node_groups['PCGS_Profile_0'+str(pid)+'_'+core.LABELS[pid]]
    params={k:s.default_value for k,s in interface_sockets(recipe).items()}
    row=next(r for r in json.loads(recipe['pcgs_grammar_json']) if r['id']==rowid)
    params.update(locks(row));params['Profile']=pid
    obj=scene.objects['PCGS_'+core.LABELS[pid]];mod=obj.modifiers['PCG Structures']
    with router.use(obj,mod,out,params):mesh=read_mesh(obj)
    dup=defaultdict(list)
    for f in mesh.polygons:
        key=tuple(sorted(tuple(round(float(c),6) for c in mesh.vertices[i].co) for i in f.vertices))
        dup[key].append(f)
    duplicates=[dict(faces=[f.index for f in fs],normals=[list(f.normal) for f in fs],coords=key) for key,fs in dup.items() if len(fs)>1]
    result=topology(mesh)
    print('__INSPECT__'+json.dumps(dict(profile=pid,output=out,row=rowid,errors=result['errors'],duplicates=duplicates)),flush=True)
    bpy.data.meshes.remove(mesh)
router.close()
