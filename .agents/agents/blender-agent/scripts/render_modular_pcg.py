"""Read-only previews of six live regional PCG profiles and their part library.

Run in a fresh background Blender process, optionally with --blend FILE.  Only
PNG / views.json are written.  Modifier variations and gray shader changes are
restored in memory; the input .blend is never saved.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

SCRIPT_DIR=Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:sys.path.insert(0,str(SCRIPT_DIR))
import build_building_pcg as base
from validate_building_pcg import interface_sockets,modifier_value,set_modifier_value

ROOT=base.ROOT
LABELS=("VictorianTerrace","CotswoldCottage","KyotoMachiya","JapaneseSuburban","CentrePoint","SWFC")
ALIASES=(
    ("PCGR_VictorianTerrace",),("PCGR_CotswoldCottage",),("PCGR_KyotoMachiya",),
    ("PCGR_JapaneseSuburban","PCGR_JPSuburban"),("PCGR_CentrePoint",),
    ("PCGR_SWFC","PCGR_ArcCutTower"),
)


def _path(value):
    p=Path(value)
    return p.resolve() if p.is_absolute() else (ROOT/p).resolve()


def _sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def _bounds(objects):
    bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get()
    points=[o.matrix_world@Vector(c) for o in objects for c in o.evaluated_get(deps).bound_box]
    if not points:raise ValueError("No renderable bounds")
    low=Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high=Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return low,high


def _camera(scene,objects,name,direction=(1.4,-2.2,1.35)):
    low,high=_bounds(objects);center=(low+high)*.5;size=max(high-low)
    size=max(size,1.)
    camera=base.create_camera("PCGR_Render_"+name,center+Vector(direction)*size*2.5,
                              center,size*1.7,scene.collection)
    camera.data.clip_end=max(1000.,size*30.);camera.data.clip_start=.01
    scene.camera=camera;bpy.context.view_layer.update()
    base.fit_camera(scene,camera,objects,.07)
    return camera


def _lighting(scene,objects):
    low,high=_bounds(objects);center=(low+high)*.5;size=max(max(high-low),1.)
    world=bpy.data.worlds.new("PCGR_Render_World");world.use_nodes=True
    bg=world.node_tree.nodes.get("Background");bg.inputs["Color"].default_value=(.23,.28,.35,1.)
    bg.inputs["Strength"].default_value=.55;scene.world=world
    sun_data=bpy.data.lights.new("PCGR_Render_Sun","SUN");sun_data.energy=2.7;sun_data.angle=.13
    sun=bpy.data.objects.new("PCGR_Render_Sun",sun_data);scene.collection.objects.link(sun)
    sun.rotation_euler=(.55,-.4,-.45)
    fill_data=bpy.data.lights.new("PCGR_Render_Fill","AREA");fill_data.energy=size*size*18.
    fill_data.shape="DISK";fill_data.size=size*1.5
    fill=bpy.data.objects.new("PCGR_Render_Fill",fill_data);scene.collection.objects.link(fill)
    fill.location=center+Vector((-1.2,-1.6,1.5))*size
    fill.rotation_euler=(center-fill.location).to_track_quat("-Z","Y").to_euler()
    return [sun,fill],world


@contextmanager
def _gray():
    records=[]
    values={"Base Color":(.58,.58,.58,1.),"Metallic":0.,"Roughness":.72,
            "Emission Color":(0.,0.,0.,1.),"Emission Strength":0.,"Alpha":1.,"Transmission Weight":0.}
    try:
        for material in bpy.data.materials:
            if material.name=="PCGR_Render_LabelMaterial":continue
            old_color=tuple(material.diffuse_color);material.diffuse_color=(.58,.58,.58,1.)
            socket_records=[]
            if material.use_nodes:
                for node in material.node_tree.nodes:
                    if node.type!="BSDF_PRINCIPLED":continue
                    for name,value in values.items():
                        socket=node.inputs.get(name)
                        if socket is None:continue
                        old=tuple(socket.default_value) if hasattr(socket.default_value,"__len__") else socket.default_value
                        links=[link.from_socket for link in socket.links]
                        for link in list(socket.links):material.node_tree.links.remove(link)
                        socket.default_value=value;socket_records.append((socket,old,links))
            records.append((material,old_color,socket_records))
        yield
    finally:
        for material,old_color,sockets in records:
            material.diffuse_color=old_color
            for socket,old,links in sockets:
                socket.default_value=old
                for link in links:material.node_tree.links.new(link,socket)


def _render(scene,path,resolution):
    scene.render.engine="BLENDER_EEVEE"
    scene.render.image_settings.file_format="PNG";scene.render.resolution_percentage=100
    scene.render.resolution_x,scene.render.resolution_y=resolution
    scene.view_settings.view_transform="AgX"
    scene.render.filepath=str(path);bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)


def _holder(scene,index):
    for name in ALIASES[index]:
        obj=scene.objects.get(name)
        if obj is not None:return obj
    # Profile input gives a reliable fallback if a UI label was renamed.
    for obj in scene.objects:
        for mod in obj.modifiers:
            if mod.type!="NODES" or mod.node_group is None:continue
            sockets=interface_sockets(mod.node_group)
            socket=sockets.get("Profile")
            if socket is not None and int(modifier_value(mod,socket))==index:return obj
    raise KeyError("Missing regional profile "+LABELS[index])


def _variation(index,mod):
    sockets=interface_sockets(mod.node_group)
    name=("Units","Wing","Units","Floors","Floors","Crown Opening")[index]
    if name not in sockets:raise KeyError("Missing variation socket "+name)
    socket=sockets[name];old=modifier_value(mod,socket)
    if name in ("Wing","Crown Opening"):new=not old
    elif index==3:new=3 if old!=3 else 1
    elif index==4:new=max(1,int(old*.75)) if int(old)>1 else 8
    else:new=min(int(old)+1,6)
    return socket,old,new


def _remove_objects(objects):
    for obj in objects:
        data=obj.data;bpy.data.objects.remove(obj,do_unlink=True)
        if data is not None and not data.users:
            if isinstance(data,bpy.types.Mesh):bpy.data.meshes.remove(data)
            elif isinstance(data,bpy.types.Camera):bpy.data.cameras.remove(data)
            elif isinstance(data,bpy.types.Light):bpy.data.lights.remove(data)
            elif isinstance(data,bpy.types.Curve):bpy.data.curves.remove(data)


def _text(scene,text,location,size):
    data=bpy.data.curves.new("PCGR_Render_Label","FONT");data.body=text;data.size=size;data.align_x="CENTER"
    obj=bpy.data.objects.new("PCGR_Render_Label",data);scene.collection.objects.link(obj);obj.location=location
    material=bpy.data.materials.get("PCGR_Render_LabelMaterial")
    if material is None:material=base.material("PCGR_Render_LabelMaterial",(.05,.06,.07))
    data.materials.append(material)
    return obj


def _preview_scene(name):
    scene=bpy.data.scenes.new(name);bpy.context.window.scene=scene
    return scene


def _static_clone(source,scene):
    deps=bpy.context.evaluated_depsgraph_get();ev=source.evaluated_get(deps)
    mesh=bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=deps)
    obj=bpy.data.objects.new("PCGR_Render_Copy_"+source.name,mesh);scene.collection.objects.link(obj)
    return obj


def _overview(source_scene,holders,dest,quick,records):
    # Read evaluated meshes while their live source scene is current.  These
    # temporary, static image props do not replace or alter any PCG object.
    bpy.context.window.scene=source_scene
    meshes=[]
    for source in holders:
        ev=source.evaluated_get(bpy.context.evaluated_depsgraph_get())
        meshes.append(bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get()))
    scene=_preview_scene("PCGR_Render_NormalizedOverview");props=[];models=[];world=None
    try:
        for index,(source,mesh) in enumerate(zip(holders,meshes)):
            obj=bpy.data.objects.new("PCGR_Render_Overview_"+source.name,mesh);scene.collection.objects.link(obj)
            lo=Vector(tuple(min(v.co[i] for v in mesh.vertices) for i in range(3)))
            hi=Vector(tuple(max(v.co[i] for v in mesh.vertices) for i in range(3)))
            scale=10./max(hi.z-lo.z,.01)
            obj.scale=(scale,)*3;obj.location=Vector((index%3*24.,index//3*30.,0.))-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
            props.append(obj);models.append(obj)
            props.append(_text(scene,LABELS[index],(index%3*24.,index//3*30.-12.,.02),.7))
        lights,world=_lighting(scene,models);props.extend(lights)
        scene.render.resolution_x,scene.render.resolution_y=(1400,1000) if quick else (1900,1400)
        # Light positions are intentionally far outside the layout.  Their
        # object bounds must never participate in the camera's framing target.
        bpy.context.view_layer.update()
        props.append(_camera(scene,[obj for obj in props if obj.type in ("MESH","FONT")],"NormalizedOverview",(1.2,-1.7,1.8)))
        for gray in (False,True):
            path=dest/("overview_normalized_"+("gray" if gray else "material")+".png")
            if gray:
                with _gray():_render(scene,path,(1400,1000) if quick else (1900,1400))
            else:_render(scene,path,(1400,1000) if quick else (1900,1400))
            records.append({"view":"overview","file":str(path),"scale_policy":"Each evaluated model scaled to exactly 10 display units tall; source metre dimensions unchanged"})
    finally:
        bpy.context.window.scene=source_scene;_remove_objects(props);bpy.data.scenes.remove(scene)
        if world and not world.users:bpy.data.worlds.remove(world)


def _parts(source_scene,dest,quick,records):
    sources=[o for o in bpy.data.objects if o.type=="MESH" and o.name.startswith("PCGR_Part_")]
    if not sources:return
    scene=_preview_scene("PCGR_Render_PartsOverview");props=[];models=[];world=None
    try:
        sources.sort(key=lambda o:o.name)
        for index,source in enumerate(sources):
            obj=bpy.data.objects.new("PCGR_Render_Part_"+source.name,source.data.copy());scene.collection.objects.link(obj)
            lo=Vector(tuple(min(v.co[i] for v in obj.data.vertices) for i in range(3)))
            hi=Vector(tuple(max(v.co[i] for v in obj.data.vertices) for i in range(3)))
            scale=2.6/max(max(hi-lo),.01)
            center=Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))
            obj.scale=(scale,)*3;obj.location=Vector((index%6*4.5,index//6*5.5,0.))-center*scale
            props.append(obj);models.append(obj)
            props.append(_text(scene,source.name.removeprefix("PCGR_Part_"),(index%6*4.5,index//6*5.5-1.7,.02),.26))
        lights,world=_lighting(scene,models);props.extend(lights)
        scene.render.resolution_x,scene.render.resolution_y=(1400,1500) if quick else (2000,2200)
        bpy.context.view_layer.update()
        props.append(_camera(scene,[obj for obj in props if obj.type in ("MESH","FONT")],"PartsOverview",(.35,-1.,1.75)))
        for gray in (False,True):
            path=dest/("parts_library_"+("gray" if gray else "material")+".png")
            if gray:
                with _gray():_render(scene,path,(1400,1500) if quick else (2000,2200))
            else:_render(scene,path,(1400,1500) if quick else (2000,2200))
            records.append({"view":"parts_library","file":str(path),"part_count":len(sources),"scale_policy":"Each display part scaled to max dimension 2.6; source asset metre scale unchanged"})
    finally:
        bpy.context.window.scene=source_scene;_remove_objects(props);bpy.data.scenes.remove(scene)
        if world and not world.users:bpy.data.worlds.remove(world)


def _saved_scene(name,filename,dest,quick,records):
    """Verify the shipped camera and staging exactly, without refitting either."""
    scene=bpy.data.scenes.get(name)
    if scene is None:return
    old_scene=bpy.context.window.scene;bpy.context.window.scene=scene
    snapshot={key:getattr(scene.render,key) for key in ("engine","filepath","resolution_x","resolution_y","resolution_percentage")}
    old_format=scene.render.image_settings.file_format;old_transform=scene.view_settings.view_transform
    try:
        if scene.camera is None:raise RuntimeError("Saved scene has no camera: "+name)
        resolution=(scene.render.resolution_x,scene.render.resolution_y)
        if quick:
            ratio=min(1.,1400./max(resolution));resolution=tuple(max(1,round(v*ratio)) for v in resolution)
        path=dest/filename;_render(scene,path,resolution)
        records.append({"view":"saved_scene","scene":name,"file":str(path),"camera":scene.camera.name,
                        "camera_refit":False,"ortho_scale_m":scene.camera.data.ortho_scale})
    finally:
        for key,value in snapshot.items():setattr(scene.render,key,value)
        scene.render.image_settings.file_format=old_format;scene.view_settings.view_transform=old_transform
        bpy.context.window.scene=old_scene


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blend");parser.add_argument("--output-dir",default="Data/261006-PCG/previews/regional")
    parser.add_argument("--quick",action="store_true");parser.add_argument("--profiles-only",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not bpy.app.background:raise RuntimeError("Fresh background process required")
    if args.blend:
        path=_path(args.blend)
        if not path.is_file():raise FileNotFoundError(path)
        if Path(bpy.data.filepath).resolve()!=path:
            bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    if not bpy.data.filepath:raise RuntimeError("Open a review file or pass --blend")
    source=Path(bpy.data.filepath).resolve();source_hash=_sha(source)
    dest=_path(args.output_dir);dest.mkdir(parents=True,exist_ok=True)
    old_scene=bpy.context.window.scene;scene=bpy.data.scenes["PCG_Regional_Lab"];bpy.context.window.scene=scene
    holders=[_holder(scene,i) for i in range(6)]
    visibility={o:o.hide_render for o in scene.objects};old_world=scene.world;old_camera=scene.camera
    render_snapshot={key:getattr(scene.render,key) for key in ("engine","filepath","resolution_x","resolution_y","resolution_percentage")}
    old_transform=scene.view_settings.view_transform;old_format=scene.render.image_settings.file_format
    lights=[];world=None;records=[]
    try:
        for obj in scene.objects:
            if obj.type=="LIGHT":obj.hide_render=True
        lights,world=_lighting(scene,holders)
        for index,obj in enumerate(holders):
            for other in holders:other.hide_render=other!=obj
            bpy.context.view_layer.update()
            # Reposition our fill for far-separated metre-scale scene objects.
            low,high=_bounds([obj]);center=(low+high)*.5;size=max(max(high-low),1.)
            lights[1].location=center+Vector((-1.2,-1.6,1.5))*size
            lights[1].data.energy=size*size*18.;lights[1].data.size=size*1.5
            lights[1].rotation_euler=(center-lights[1].location).to_track_quat("-Z","Y").to_euler()
            resolution=(900,1000) if args.quick else (1200,1400)
            scene.render.resolution_x,scene.render.resolution_y=resolution
            camera=_camera(scene,[obj],LABELS[index]);
            try:
                for gray in (False,True):
                    path=dest/(LABELS[index]+("_gray" if gray else "_material")+".png")
                    if gray:
                        with _gray():_render(scene,path,resolution)
                    else:_render(scene,path,resolution)
                    records.append({"view":LABELS[index],"file":str(path),"object":obj.name,"gray":gray,"ortho_scale_m":camera.data.ortho_scale})
                mod=next(m for m in obj.modifiers if m.type=="NODES")
                socket,old,new=_variation(index,mod)
                try:
                    set_modifier_value(mod,socket,new);obj.update_tag();scene.camera=None
                    _remove_objects([camera]);camera=None
                    bpy.context.view_layer.update();camera=_camera(scene,[obj],LABELS[index]+"Variation")
                    path=dest/(LABELS[index]+"_variation.png");_render(scene,path,resolution)
                    records.append({"view":LABELS[index]+"_variation","file":str(path),"object":obj.name,
                                    "changed_input":socket.name,"original":old,"variation":new})
                finally:
                    set_modifier_value(mod,socket,old);obj.update_tag();bpy.context.view_layer.update()
            finally:
                scene.camera=None
                if camera:_remove_objects([camera])
        for obj in holders:obj.hide_render=False
        if not args.profiles_only:
            _overview(scene,holders,dest,args.quick,records);_parts(scene,dest,args.quick,records)
    finally:
        bpy.context.window.scene=scene;scene.camera=old_camera;scene.world=old_world
        _remove_objects(lights)
        if world and not world.users:bpy.data.worlds.remove(world)
        for obj,value in visibility.items():obj.hide_render=value
        for key,value in render_snapshot.items():setattr(scene.render,key,value)
        scene.view_settings.view_transform=old_transform;scene.render.image_settings.file_format=old_format
        bpy.context.window.scene=old_scene
    if not args.profiles_only:
        _saved_scene("PCG_Regional_Comparison","saved_scene_comparison.png",dest,args.quick,records)
        _saved_scene("PCG_Parts_Library","saved_scene_library.png",dest,args.quick,records)
    if _sha(source)!=source_hash:raise RuntimeError("Source file changed during read-only preview")
    report={"source":str(source),"source_sha256":source_hash,"blend_saved":False,"views":records}
    (dest/"views.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print("__PCGR_RENDER__"+json.dumps(report,ensure_ascii=False),flush=True)


if __name__=="__main__":main()
