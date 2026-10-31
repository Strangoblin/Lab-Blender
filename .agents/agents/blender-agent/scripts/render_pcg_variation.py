"""Read-only saved-file renders: same-size Seed triplets in material and gray."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as base
from integrate_pcg_variation import LABELS
from validate_building_pcg import interface_sockets,modifier_value,set_modifier_value,refresh
from render_modular_pcg import _gray,_lighting,_camera,_render,_text

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output-dir',default='Data/261006-PCG/previews/variation')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:raise RuntimeError('Saved-file background required')
    path=Path(bpy.data.filepath);before=hashlib.sha256(path.read_bytes()).hexdigest()
    dest=(base.ROOT/a.output_dir).resolve();dest.mkdir(parents=True,exist_ok=True)
    source=bpy.data.scenes['PCG_Variation_Lab'];records=[]
    for i,name in enumerate(LABELS):
        bpy.context.window.scene=source;obj=source.objects['PCGV_'+name]
        mod=obj.modifiers['PCG Variants'];sockets=interface_sockets(mod.node_group)
        saved=modifier_value(mod,sockets['Seed']);meshes=[]
        for seed in (1,7,19):
            set_modifier_value(mod,sockets['Seed'],seed);deps=refresh(obj)
            mesh=bpy.data.meshes.new_from_object(obj.evaluated_get(deps),preserve_all_data_layers=True,depsgraph=deps)
            meshes.append(mesh)
        set_modifier_value(mod,sockets['Seed'],saved);refresh(obj)
        scene=bpy.data.scenes.new('PCGV_Render_'+name);bpy.context.window.scene=scene;models=[];props=[]
        # Same uniform scale across the entire type row, same camera, same lighting.
        lows=[Vector([min(v.co[k] for v in m.vertices) for k in range(3)]) for m in meshes]
        highs=[Vector([max(v.co[k] for v in m.vertices) for k in range(3)]) for m in meshes]
        scale=12/max(hi.z-lo.z for hi,lo in zip(highs,lows))
        spacing=max((hi.x-lo.x)*scale for hi,lo in zip(highs,lows))+9
        for j,(mesh,lo,hi,seed) in enumerate(zip(meshes,lows,highs,(1,7,19))):
            model=bpy.data.objects.new('PCGV_Render_Seed_'+str(seed),mesh);scene.collection.objects.link(model)
            model.scale=(scale,)*3;model.location=Vector((j*spacing,0,0))-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
            models.append(model);props.append(_text(scene,'Seed '+str(seed),(j*spacing,-max(4,(hi.y-lo.y)*scale*.7),.01),.75))
        _lighting(scene,models);_camera(scene,models,'SeedRow_'+name,(.25,-2.5,1.2))
        for gray in (False,True):
            target=dest/(str(i)+'_'+name+'_'+('gray' if gray else 'material')+'.png')
            if gray:
                with _gray():_render(scene,target,(2000,950))
            else:_render(scene,target,(2000,950))
            records.append(dict(profile=name,seeds=[1,7,19],file=str(target),gray=gray,scale_policy='Identical scale across this type; structural parameters fixed.'))
    for scene_name,prefix,size in [('PCG_Seed_Comparison','seed_matrix',(2100,2500)),('PCG_StandardParts_Library','standard_parts',(2100,2000))]:
        scene=bpy.data.scenes[scene_name];bpy.context.window.scene=scene
        for gray in (False,True):
            target=dest/(prefix+'_'+('gray' if gray else 'material')+'.png')
            if gray:
                with _gray():_render(scene,target,size)
            else:_render(scene,target,size)
            records.append(dict(scene=scene_name,file=str(target),gray=gray))
    after=hashlib.sha256(path.read_bytes()).hexdigest()
    result=dict(source=str(path),source_sha256=before,file_unchanged=before==after,views=records)
    (dest/'views.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if before!=after:raise RuntimeError('Input changed during read-only rendering')
    print('__PCGV_RENDER__'+json.dumps(dict(views=len(records),file_unchanged=True)))

if __name__=='__main__':main()
