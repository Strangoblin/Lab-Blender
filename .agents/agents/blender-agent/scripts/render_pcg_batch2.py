"""Render saved live batch-2 recipes and their fixed-reference comparisons.

Writes preview PNG/JSON only. Transient cameras, scenes and gray materials are
in-memory review fixtures; the source .blend is never saved.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_building_pcg import create_camera,fit_camera
from build_batch2_references import new_scene,label
from integrate_pcg_batch2 import TITLES,PACKAGE


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--catalog',required=True)
    p.add_argument('--output-dir',default='Data/261006-PCG/previews/batch2-pcg')
    p.add_argument('--resolution',type=int,default=960)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);src=Path(bpy.data.filepath)
    digest=hashlib.sha256(src.read_bytes()).hexdigest();catalog=json.loads((ROOT/args.catalog).read_text(encoding='utf-8'))
    if digest!=catalog['candidate_sha256']:raise RuntimeError('Preview candidate differs from catalog')
    out=(ROOT/args.output_dir).resolve();out.mkdir(parents=True,exist_ok=True);views=[]
    materials={m: (tuple(m.diffuse_color), tuple(m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value) if m.use_nodes and m.node_tree.nodes.get('Principled BSDF') else None)
               for m in bpy.data.materials if m.name.startswith(('PCG2_','Batch2_')) and not m.name.endswith('_Ground')}
    def render(scene,name,mode='material',camera=None):
        bpy.context.window.scene=scene
        if camera:scene.camera=camera
        scene.render.engine='BLENDER_EEVEE';scene.render.resolution_percentage=100
        ratio=scene.render.resolution_x/scene.render.resolution_y if name in ('PCG_Batch2_Generation','PCG_Batch2_Seed_Comparison') else 1.35
        scene.render.resolution_x=round(args.resolution*ratio);scene.render.resolution_y=args.resolution
        # Fit at the final render aspect; the saved overview cameras use
        # portrait framing while single-model and seed-row shots use landscape.
        models=[o for o in scene.objects if 'pcg2_id' in o and not o.hide_render]
        if models and not scene.get('review_pair_points'):
            fit_camera(scene,scene.camera,models,margin=.10)
        if scene.get('review_pair_points'):
            from build_batch2_references import fit_points
            fit_points(scene,scene.camera,[Vector(v) for v in json.loads(scene['review_pair_points'])],.09)
        for m,(color,base) in materials.items():
            rgba=(.54,.54,.54,1.) if mode=='gray' else color;m.diffuse_color=rgba
            if base is not None:m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.54,.54,.54,1.) if mode=='gray' else base
        path=out/f'{name}_{mode}.png';scene.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        views.append(dict(name=name,mode=mode,file=path.relative_to(ROOT).as_posix(),scene=scene.name,camera=scene.camera.name,source_sha256=digest))
        print('__PCG2_VIEW__'+name+'_'+mode,flush=True)
    for rec in catalog['samples']:
        pid=rec['id'];scene=bpy.data.scenes[rec['scene']];obj=bpy.data.objects[rec['object']];bpy.context.window.scene=scene
        others=[o for o in scene.objects if 'pcg2_id' in o and o!=obj];texts=[o for o in scene.objects if o.type=='FONT']
        for o in others+texts:o.hide_render=True
        camera=bpy.data.objects[rec['camera']]
        lo,hi=Vector(rec['bounds_min']),Vector(rec['bounds_max']);center=obj.location+(lo+hi)/2;span=max(hi-lo)
        rear=create_camera('ReviewRear_'+str(pid),center+Vector((-1.1,1.8,1.15))*span,center,span*1.5,scene.collection)
        rear.data.clip_end=5000;fit_camera(scene,rear,[obj],margin=.08)
        lights=[o for o in scene.objects if o.type=='LIGHT' and o.data.type=='SUN']
        for side,cam in (('front',camera),('rear',rear)):
            for light in lights:light.rotation_euler=(center-cam.location+Vector((span*.2,0,-span*.3))).to_track_quat('-Z','Y').to_euler()
            for mode in ('material','gray'):render(scene,str(pid)+'_'+side,mode,cam)
        for o in others+texts:o.hide_render=False
        # Exact fixed type on the left, live default on the right, at matching
        # metre scale rather than each model independently fitted to height.
        pair,stage=new_scene('ReviewPair_'+str(pid),(150,90));pair.render.resolution_x=1600;pair.render.resolution_y=900
        source=next(o for o in bpy.data.objects if o.type=='EMPTY' and o.get('prototype_id')==rec['recipe'] and o.get('reference_metadata_json'))
        coll=next(c for c in source.users_collection if c.name.startswith('Batch2_'))
        for native in source.users_scene:native.view_layers[0].update()
        offset=max(18,(hi.x-lo.x)*.72)
        instance=bpy.data.objects.new('FixedReference_'+str(pid),None);instance.instance_type='COLLECTION';instance.instance_collection=coll;stage.objects.link(instance)
        instance.location=Vector((-offset,0,0))-source.location
        live=obj.copy();live.data=obj.data.copy();stage.objects.link(live);live.location=(offset,0,0);live.scale=(1,1,1);live.hide_render=False
        label(stage,'PairFixed_'+str(pid),'FIXED REFERENCE',(-offset,lo.y-4,0),.9)
        label(stage,'PairLive_'+str(pid),'LIVE PCG',(offset,lo.y-4,0),.9)
        pair.camera=create_camera('PairCamera_'+str(pid),(span*.9,-span*2.3,span*1.4),(0,0,(hi.z-lo.z)*.4),span*2.5,stage)
        pair.camera.data.clip_end=5000
        # Collection-instance bound_box is empty, so fit the known combined
        # local limits with a short-lived closed geometry proxy.
        from build_batch2_references import fit_points
        bpy.context.view_layer.update()
        fixedpoints=[instance.matrix_world @ o.matrix_world @ Vector(c) for o in coll.all_objects if o.type=='MESH' for c in o.bound_box]
        points=fixedpoints+[Vector((offset+x,y,z)) for x in (lo.x,hi.x) for y in (lo.y,hi.y) for z in (lo.z,hi.z)]
        pair['review_pair_points']=json.dumps([list(v) for v in points])
        fit_points(pair,pair.camera,points,.08)
        render(pair,str(pid)+'_reference_compare','material')
    for name in ('PCG_Batch2_Overview','PCG_Batch2_Generation','PCG_Batch2_Seed_Comparison'):
        render(bpy.data.scenes[name],name)
    # Per-row comparisons retain each displayed live modifier and consistent
    # typology scale, allowing roof/wing/glazing differences to be inspected.
    matrix=bpy.data.scenes['PCG_Batch2_Seed_Comparison'];bpy.context.window.scene=matrix
    holders=[o for o in matrix.objects if 'pcg2_id' in o];fonts=[o for o in matrix.objects if o.type=='FONT']
    for rec in catalog['samples']:
        pid=rec['id'];row=[o for o in holders if o['pcg2_id']==pid]
        for o in holders:o.hide_render=o not in row
        for o in fonts:o.hide_render=True
        center=sum((o.location for o in row),Vector())/len(row)+Vector((0,0,8))
        cam=create_camera('RowCamera_'+str(pid),center+Vector((38,-105,72)),center,160,matrix.collection);cam.data.clip_end=5000
        fit_camera(matrix,cam,row,.09)
        for mode in ('material','gray'):render(matrix,str(pid)+'_seed_row',mode,cam)
    if hashlib.sha256(src.read_bytes()).hexdigest()!=digest:raise RuntimeError('Source bytes changed during rendering')
    (out/'views.json').write_text(json.dumps(dict(source=src.relative_to(ROOT).as_posix(),source_sha256=digest,views=views,saved_blend=False),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCG2_RENDER__'+json.dumps(dict(views=len(views),sha256=digest)))


if __name__=='__main__':main()
