"""Read-only material/gray matrices: locked structures x surface seeds.

Evaluates saved live GN samples into temporary render meshes, never saves the
input .blend. Same frame parameters and display scale throughout each matrix.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_structure_core as core
from integrate_pcg_structures import MATRIX
from validate_building_pcg import interface_sockets,modifier_value,set_modifier_value,refresh
from render_modular_pcg import _gray,_lighting,_camera,_render,_text


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output-dir',default='Data/261006-PCG/previews/structure')
    p.add_argument('--profiles',default='0,1,2,3,4,5')
    p.add_argument('--overview',action='store_true')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    path=Path(bpy.data.filepath);before=hashlib.sha256(path.read_bytes()).hexdigest()
    dest=(base.ROOT/a.output_dir).resolve();dest.mkdir(parents=True,exist_ok=True)
    source=bpy.data.scenes['PCG_Structure_Lab'];catalog=json.loads(source['pcgs_manifest_json']);records=[]
    for pid in [int(x) for x in a.profiles.split(',') if x]:
        label=core.LABELS[pid];bpy.context.window.scene=source
        obj=source.objects['PCGS_'+label];mod=obj.modifiers['PCG Structures'];sockets=interface_sockets(mod.node_group)
        saved={name:modifier_value(mod,s) for name,s in sockets.items()};entries=[]
        for row,(description,controls) in enumerate(MATRIX[pid]):
            for column,seed in enumerate((1,7,19)):
                params=dict(catalog['profiles'][pid]['preset'],**controls,Seed=seed)
                for name,value in params.items():set_modifier_value(mod,sockets[name],value)
                dg=refresh(obj);mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
                if not mesh.vertices:raise RuntimeError('Invalid render sample '+label+' '+description)
                lo=Vector([min(v.co[k] for v in mesh.vertices) for k in range(3)])
                hi=Vector([max(v.co[k] for v in mesh.vertices) for k in range(3)])
                entries.append((row,column,description,seed,mesh,lo,hi))
        for name,value in saved.items():set_modifier_value(mod,sockets[name],value)
        refresh(obj)
        scene=bpy.data.scenes.new('PCGS_Render_'+label);bpy.context.window.scene=scene;models=[];texts=[]
        scale=12/max(hi.z-lo.z for *_,lo,hi in entries)
        dx=max((hi.x-lo.x)*scale for *_,lo,hi in entries)+10
        dy=max((hi.y-lo.y)*scale for *_,lo,hi in entries)+13
        for row,column,description,seed,mesh,lo,hi in entries:
            obj=bpy.data.objects.new('PCGS_Render_'+str(row)+'_'+str(seed),mesh);scene.collection.objects.link(obj)
            obj.scale=(scale,)*3
            origin=Vector(((column-1)*dx,(len(MATRIX[pid])-1-row)*dy,0))
            obj.location=origin-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
            models.append(obj)
            texts.append(_text(scene,description+' / Seed '+str(seed),origin+Vector((0,-dy*.42,.03)),.70))
        resolution=(2100,1150 if pid==0 else 1600 if len(MATRIX[pid])<4 else 1950)
        scene.render.resolution_x,scene.render.resolution_y=resolution
        _lighting(scene,models);_camera(scene,models+texts,'StructureMatrix_'+label,(.55,-2.8,1.9))
        labelmat=bpy.data.materials.get('PCGR_Render_LabelMaterial')
        if labelmat:
            labelmat.diffuse_color=(.8,.86,.9,1.)
            for n in labelmat.node_tree.nodes:
                if n.type=='BSDF_PRINCIPLED':n.inputs['Base Color'].default_value=(.8,.86,.9,1.)
        for gray in (False,True):
            target=dest/(str(pid)+'_'+label+'_'+('gray' if gray else 'material')+'.png')
            if gray:
                with _gray():_render(scene,target,resolution)
            else:_render(scene,target,resolution)
            records.append(dict(profile=pid,label=label,file=str(target.relative_to(base.ROOT)),gray=gray,
                structures=[description for description,_ in MATRIX[pid]],surface_seeds=[1,7,19],
                scale=scale,scale_policy='Identical frame, display scale, lights and camera across this profile; no blend saved.'))
        print('__PCGS_RENDER_PROFILE__'+str(pid),flush=True)
    if a.overview:
        scene=bpy.data.scenes['PCG_Structure_Comparison'];bpy.context.window.scene=scene
        for gray in (False,True):
            target=dest/('structure_matrix_'+('gray' if gray else 'material')+'.png')
            if gray:
                with _gray():_render(scene,target,(2800,2300))
            else:_render(scene,target,(2800,2300))
            records.append(dict(scene=scene.name,file=str(target.relative_to(base.ROOT)),gray=gray))
    unchanged=before==hashlib.sha256(path.read_bytes()).hexdigest()
    if not unchanged:raise RuntimeError('Read-only render input changed')
    # Independent partial renders can be combined only for identical file bytes.
    manifest=dest/'views.json'
    previous=json.loads(manifest.read_text(encoding='utf-8')) if manifest.exists() else {}
    if previous.get('source_sha256')==before:
        generated={r['file'] for r in records}
        records=[r for r in previous['views'] if r['file'] not in generated]+records
    manifest.write_text(json.dumps(dict(source=str(path),source_sha256=before,file_unchanged=True,views=records),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCGS_RENDER__'+json.dumps(dict(views=len(records),file_unchanged=True)))

if __name__=='__main__':main()
