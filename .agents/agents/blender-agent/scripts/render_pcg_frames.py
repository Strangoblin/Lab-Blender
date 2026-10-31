"""Read saved live frame geometry into temporary material/gray previews.

Does not save the .blend. Each typology has the same envelope, story count,
display scale, camera and downstream locks throughout its frame matrix.
"""
import argparse,hashlib,json,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_frame_core as core
from validate_building_pcg import interface_sockets,modifier_value,set_modifier_value,refresh
from render_modular_pcg import _lighting,_camera,_render,_text


def draw(scene,path,resolution,gray):
    if not gray:return _render(scene,path,resolution)
    scene.render.engine='BLENDER_WORKBENCH';scene.render.image_settings.file_format='PNG'
    scene.render.resolution_x,scene.render.resolution_y=resolution;scene.render.resolution_percentage=100
    s=scene.display.shading;s.light='STUDIO';s.color_type='SINGLE';s.single_color=(.62,.62,.62)
    s.show_shadows=True;s.show_cavity=True;s.cavity_type='BOTH';s.background_type='WORLD'
    scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output-dir',required=True)
    p.add_argument('--profiles',default='0,1,2,3,4,5,6,7');p.add_argument('--overview',action='store_true')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source=Path(bpy.data.filepath);digest=hashlib.sha256(source.read_bytes()).hexdigest()
    dest=(base.ROOT/a.output_dir).resolve();dest.mkdir(parents=True,exist_ok=True);views=[]
    lab=bpy.data.scenes['PCG_Frame_Lab'];catalog=json.loads(lab['pcgf_manifest_json'])
    for profile in catalog['profiles']:
        typ=profile['id']
        if typ not in [int(v) for v in a.profiles.split(',')]:continue
        bpy.context.window.scene=lab;obj=lab.objects[profile['object']];mod=obj.modifiers['PCG Frames']
        sockets=interface_sockets(mod.node_group);saved={k:modifier_value(mod,s) for k,s in sockets.items()};entries=[]
        rows=[];seen=set()
        for row in profile['candidates']:
            if row['frame_candidate_id'] not in seen:rows.append(row);seen.add(row['frame_candidate_id'])
        for row in rows:
            params=dict(profile['preset'],**row['parameters'])
            for key,value in params.items():set_modifier_value(mod,sockets[key],value)
            dg=refresh(obj);mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
            if not mesh.vertices:raise RuntimeError('Empty render frame')
            lo=Vector([min(v.co[k] for v in mesh.vertices) for k in range(3)]);hi=Vector([max(v.co[k] for v in mesh.vertices) for k in range(3)])
            entries.append((row,mesh,lo,hi))
        for key,value in saved.items():set_modifier_value(mod,sockets[key],value)
        refresh(obj)
        scene=bpy.data.scenes.new('PCGF_Render_'+profile['label']);bpy.context.window.scene=scene;models=[];texts=[]
        scale=12/(profile['preset']['Floors']*profile['preset']['Floor Height'])
        dx=max((hi-lo).x*scale for _,_,lo,hi in entries)+9;dy=max((hi-lo).y*scale for _,_,lo,hi in entries)+12
        ncol=min(3,len(entries))
        for i,(row,mesh,lo,hi) in enumerate(entries):
            o=bpy.data.objects.new('PCGF_Render_'+str(i),mesh);scene.collection.objects.link(o);o.scale=(scale,)*3
            origin=Vector(((i%ncol-(ncol-1)*.5)*dx,(i//ncol)*dy,0));o.location=origin-Vector(((lo.x+hi.x)*.5,(lo.y+hi.y)*.5,lo.z))*scale;models.append(o)
            texts.append(_text(scene,core.FRAME_LABELS[row['topology']]+' / '+('low wing' if row['height_mode'] else 'equal'),origin+Vector((0,-dy*.43,.02)),.65))
        resolution=(1800,1100 if len(entries)>3 else 850)
        scene.render.resolution_x,scene.render.resolution_y=resolution
        scene.render.resolution_percentage=100
        _lighting(scene,models);_camera(scene,models+texts,'Frames_'+profile['label'],(.8,-2.7,2.2))
        for gray in (False,True):
            target=dest/(str(typ)+'_'+profile['label']+'_'+('gray' if gray else 'material')+'.png')
            draw(scene,target,resolution,gray);views.append(dict(type=typ,file=str(target.relative_to(base.ROOT)),gray=gray,
                candidates=[r['id'] for r in rows],scale=scale,policy='Same envelope, levels and compatible downstream locks within this type.'))
        print('__PCGF_RENDER_TYPE__'+str(typ),flush=True)
    if a.overview:
        for scenename,prefix in (('PCG_Frame_Comparison','frames_overview'),('PCG_Frame_Cluster','frames_cluster')):
            scene=bpy.data.scenes.get(scenename)
            if not scene:continue
            bpy.context.window.scene=scene
            scene.render.resolution_x,scene.render.resolution_y=2400,1700
            scene.render.resolution_percentage=100
            holders=[o for o in scene.objects if o.type=='MESH' and o.modifiers.get('PCG Frames')]
            base.fit_camera(scene,scene.camera,holders,.10)
            for gray in (False,True):
                target=dest/(prefix+'_'+('gray' if gray else 'material')+'.png')
                draw(scene,target,(2400,1700),gray)
                views.append(dict(scene=scenename,file=str(target.relative_to(base.ROOT)),gray=gray))
    manifest=dest/'views.json';old=json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {}
    if old.get('source_sha256')==digest:
        names={v['file'] for v in views};views=[v for v in old['views'] if v['file'] not in names]+views
    unchanged=digest==hashlib.sha256(source.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(dict(source=str(source),source_sha256=digest,file_unchanged=unchanged,views=views),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if not unchanged:raise RuntimeError('Read-only preview input changed')
    print('__PCGF_RENDER__'+json.dumps(dict(views=len(views),source_sha256=digest)))

if __name__=='__main__':main()
