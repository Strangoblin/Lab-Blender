"""Read-only concise entrance/host/topology diagnosis on a saved frame file."""
import sys,json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from validate_pcg_frames import Router,opening_rays,host_surface_records
from validate_pcg_structures import read_mesh,point_records,topology
scene=bpy.data.scenes['PCG_Frame_Lab'];bpy.context.window.scene=scene
catalog=json.loads(scene['pcgf_manifest_json']);tree=bpy.data.node_groups[catalog['master']];router=Router(tree)
ids=[int(v) for v in sys.argv[-1].split(',')] if sys.argv[-1][0].isdigit() else range(8)
for profile in catalog['profiles']:
    if profile['id'] not in ids:continue
    case=int(sys.argv[sys.argv.index('--case')+1]) if '--case' in sys.argv else 0
    obj=scene.objects[profile['object']];mod=obj.modifiers['PCG Frames'];params=dict(profile['preset'],**profile['candidates'][case]['parameters'])
    with router.use(obj,mod,'Hosts',params):mesh=read_mesh(obj)
    hosts=point_records(mesh);bpy.data.meshes.remove(mesh)
    with router.use(obj,mod,'Geometry',params):mesh=read_mesh(obj)
    print(profile['label'],opening_rays(mesh,hosts),[h for h in hosts if h['host_role']==2],flush=True)
    bpy.data.meshes.remove(mesh)
    with router.use(obj,mod,'Body Shell',params):mesh=read_mesh(obj)
    print('BODY',topology(mesh,True),flush=True)
    import bmesh
    bm=bmesh.new();bm.from_mesh(mesh)
    print('BAD EDGES',[[list(v.co) for v in e.verts] for e in bm.edges if not e.is_manifold][:20],flush=True)
    bm.free();bpy.data.meshes.remove(mesh)
router.close()
