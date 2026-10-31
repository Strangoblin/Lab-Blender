"""Read-only build probe, no .blend saves, for native frame diagnostics."""
import sys,json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import integrate_pcg_frames as build
import pcg_frame_core as core
from validate_pcg_frames import Router
from validate_pcg_structures import read_mesh,point_records,topology

assets,palettes,standard=build.inventory()
scene=bpy.data.scenes.new('Probe');bpy.context.window.scene=scene
typ=int(sys.argv[-1]) if sys.argv[-1].isdigit() else 0
tree,cases=build.build_type(typ,3,assets,palettes[typ if typ<6 else 3 if typ==6 else 0],standard,scene.collection)
root=build.master({typ:tree},3)
params=core.defaults(typ)
if '--candidate' in sys.argv:params.update(cases[int(sys.argv[sys.argv.index('--candidate')+1])]['parameters'])
obj=build.holder(scene.collection,root,'ProbeObj',params);mod=obj.modifiers['PCG Frames'];router=Router(root)
for output in ('Resolved State','Body Shell','Essential Structure','Surface','Hosts','Geometry'):
    with router.use(obj,mod,output,params):mesh=read_mesh(obj)
    if output in ('Resolved State','Hosts'):print(output,point_records(mesh)[:2],len(mesh.vertices),flush=True)
    else:print(output,len(mesh.vertices),len(mesh.polygons),topology(mesh,output=='Body Shell'),flush=True)
    bpy.data.meshes.remove(mesh)
router.close()
for child in (tree,*[n.node_tree for n in tree.nodes if n.bl_idname=='GeometryNodeGroup']):
    if child is None:continue
    mod.node_group=child
    cp=dict(params)
    dp=core.DEFAULTS[typ]
    for key,val in dict(width=dp['width'],depth=dp['depth'],tx=dp['width']*.3,ty=dp['depth']*.24,floors=dp['floors'],wing_floors=dp['floors'],podium_floors=1,fh=dp['fh'],rise=dp['rise']).items():cp['Frame '+key]=val
    for key,val in dict(roof=core.ROOFS[typ][0],bay=0,balcony=0,mechanical=0,density=1).items():cp['Resolved '+key]=val
    r=Router(child)
    cp={k:v for k,v in cp.items() if k in [s.name for s in child.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT']}
    for output in ('Geometry','Body Shell','Hosts'):
        with r.use(obj,mod,output,cp):mesh=read_mesh(obj)
        print('DIRECT',child.name,output,len(mesh.vertices),len(mesh.polygons),flush=True)
        if output=='Body Shell':print('TOPO',topology(mesh,True),flush=True)
        bpy.data.meshes.remove(mesh)
    r.close()
for node in [n for n in tree.nodes if n.bl_idname=='GeometryNodeGroup']:
    print('CHILD LINK',node.name,node.node_tree.name,[(s.name,s.links[0].from_socket.name if s.links else str(s.default_value)) for s in node.inputs if s.name.startswith('Frame ') or s.name.startswith('Resolved ')],flush=True)
clone=tree.copy();out=next(n for n in clone.nodes if n.type=='GROUP_OUTPUT')
for node in list(clone.nodes):
    if node.label in ('Frame mirror and street orientation','Keep outward winding after frame reflection','Select Geometry'):
        sock=node.outputs[0]
        for link in list(out.inputs['Geometry'].links):clone.links.remove(link)
        clone.links.new(sock,out.inputs['Geometry']);mod.node_group=clone
        from validate_building_pcg import refresh
        refresh(obj);m=read_mesh(obj);print('ROUTE',node.name,len(m.vertices),len(m.polygons),flush=True);bpy.data.meshes.remove(m)
for i,node in enumerate([n for n in list(clone.nodes) if n.label=='Select Geometry']):
    line=clone.nodes.new('GeometryNodeMeshLine');line.inputs['Count'].default_value=1
    st=clone.nodes.new('GeometryNodeStoreNamedAttribute');st.data_type='BOOLEAN';st.inputs['Name'].default_value='proof'
    clone.links.new(line.outputs['Mesh'],st.inputs['Geometry']);clone.links.new(node.inputs['Switch'].links[0].from_socket,st.inputs['Value'])
    for link in list(out.inputs['Geometry'].links):clone.links.remove(link)
    clone.links.new(st.outputs['Geometry'],out.inputs['Geometry']);refresh(obj);m=read_mesh(obj);print('SWITCH',node.name,point_records(m),flush=True);bpy.data.meshes.remove(m)
