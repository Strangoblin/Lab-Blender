"""Add dedicated native batch-2 recipes to a synchronized reference candidate.

Writes only a new review and its catalog/manifest. Accepted fixed mesh data and
the first batch stay protected; display instance transforms are intentionally
spread apart. Reopen/audit/render before promoting the review.
"""
import argparse
from array import array
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build_building_pcg as B
import pcg_batch2_core as C
from build_architecture_references import palette
from build_batch2_references import COLORS_BR,COLORS_EA,COLORS_BR_TOWER,new_scene,label,fit_points,protected_hashes

PACKAGE=ROOT/'Data/261006-PCG'
MASTER='PCG_Building_Batch2'
TITLES=('JP L COURT HOUSE','BR COURTYARD APARTMENT','EA PODIUM TOWER',
        'BR SEMI DETACHED','JP L GALLERY APARTMENT','BR SLAB TOWER')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def accepted_signature():
    records=[]
    for obj in sorted(bpy.data.objects,key=lambda o:o.name):
        if obj.type!='MESH' or not obj.get('prototype_id'):continue
        m=obj.data;digest=hashlib.sha256()
        for coll,attr,kind,count in ((m.vertices,'co','f',len(m.vertices)*3),
                (m.loops,'vertex_index','i',len(m.loops)),
                (m.polygons,'loop_total','i',len(m.polygons)),
                (m.polygons,'material_index','i',len(m.polygons))):
            values=array(kind,[0])*count;coll.foreach_get(attr,values);digest.update(values.tobytes())
        records.append(dict(name=obj.name,mesh_sha256=digest.hexdigest(),
                            parent=obj.parent.name if obj.parent else None,
                            materials=[(x.name,list(x.diffuse_color)) for x in m.materials]))
    return hashlib.sha256(json.dumps(records,sort_keys=True).encode()).hexdigest()


def master(profiles):
    g=B.Graph(MASTER,C.INPUTS,[(o,'Geometry') for o in C.OUTPUTS]);values={o:None for o in C.OUTPUTS}
    for i in range(6):
        n=g.node('GeometryNodeGroup',str(i)+' / '+TITLES[i],node_tree=profiles[i])
        for name,*_ in C.INPUTS:g.put(n,name,g.inp.outputs[name])
        selected=g.math('COMPARE',g.inp.outputs['Building Type'],i,'Dedicated type '+str(i))
        for out in C.OUTPUTS:values[out]=g.switch('GEOMETRY',selected,values[out],n.outputs[out],out+' type '+str(i))
    tree=g.finish(values);tree.is_modifier=True
    tree['pcg2_type_map_json']=json.dumps(dict(enumerate(C.IDS)))
    tree['pcg2_public_policy']='Seven basics and three independent seeds. Copy corresponding sample for legal defaults.'
    basics=tree.interface.new_panel(name='Basic Parameters')
    seeds=tree.interface.new_panel(name='Random Seeds')
    for sock in list(tree.interface.items_tree):
        if sock.item_type=='SOCKET' and sock.in_out=='INPUT':
            sock.force_non_field=True;tree.interface.move_to_parent(sock,seeds if sock.name.endswith('Seed') else basics,100)
    return tree


def parameters(pid,seed=7,reference_default=False):
    values=dict(zip(('Footprint Width','Footprint Depth','Floors','Floor Height','Roof Height','Units'),C.PRESETS[pid]))
    return dict(values,**{'Building Type':pid,'Surface Seed':seed,
                          'Structure Seed':19 if reference_default and pid==0 else seed,'Frame Seed':seed})


def holder(scene,tree,pid,name,seed=7,reference_default=False):
    coll=bpy.data.collections.new(name+'_Collection');scene.collection.children.link(coll)
    obj=bpy.data.objects.new(name,bpy.data.meshes.new(name+'_Holder'));coll.objects.link(obj)
    mod=obj.modifiers.new('PCG Batch2','NODES');mod.node_group=tree
    ids={s.name:s.identifier for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    params=parameters(pid,seed,reference_default)
    for key,value in params.items():B.set_modifier_input(mod,ids[key],value)
    obj['pcg2_id']=pid;obj['pcg2_parameters_json']=json.dumps(params)
    obj['pcg2_scope']='Live native Geometry Nodes; display transform excluded from recipe dimensions'
    return obj,coll


def local_bounds(obj):
    bpy.context.view_layer.update();ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=ev.to_mesh()
    try:
        if not mesh.vertices:raise RuntimeError('Empty evaluated recipe: '+obj.name)
        lo=Vector([min(v.co[k] for v in mesh.vertices) for k in range(3)])
        hi=Vector([max(v.co[k] for v in mesh.vertices) for k in range(3)])
        return lo,hi
    finally:ev.to_mesh_clear()


def spread_references():
    scene=bpy.data.scenes['PCG_Batch2_Overview'];bpy.context.window.scene=scene
    instances=sorted([o for o in scene.objects if o.instance_type=='COLLECTION'],key=lambda o:C.IDS.index(o['source_prototype']))
    arranged=[C.IDS[i] for i in (0,3,1,4,2,5)]
    points=[]
    for obj in instances:
        index=arranged.index(obj['source_prototype']);row,col=divmod(index,2)
        destination=Vector((-32 if col==0 else 32,52-row*52,0))
        old=Vector((-24 if col==0 else 24,25-row*25,0))
        delta=destination-old;obj.location+=delta
        text=bpy.data.objects.get(obj.name+'_Label')
        if text:text.location+=delta; text.location.y=destination.y-18
        for x in (-17,17):
            for y in (-18,17):
                for z in (0,18):points.append(destination+Vector((x,y,z)))
    stage=bpy.data.collections[scene['reference_stage_collection']]
    ground=bpy.data.objects.get(scene.name+'_Ground')
    if ground:ground.scale=(1.55,2.05,1)
    camera=bpy.data.objects[scene['reference_overview_camera']]
    camera.location=(86,-167,190);camera.rotation_euler=(Vector((0,0,7))-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale=190;fit_points(scene,camera,points,.10)
    scene['display_spacing']='64 m column centres; 52 m row centres; fixed source prototypes unchanged'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target',default='Data/261006-PCG/reviews/261011-PCG-nodes-r1.blend')
    parser.add_argument('--recovery',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source=Path(bpy.data.filepath).resolve();target=(ROOT/args.target).resolve();recovery=(ROOT/args.recovery).resolve()
    if not bpy.app.background or source!=PACKAGE/'references/261011-PCG-References.blend':raise RuntimeError('Confirmed synchronized second-reference source required')
    if target.parent!=PACKAGE/'reviews' or target.exists() or not recovery.is_file() or sha(source)!=sha(recovery):raise RuntimeError('New review and accurate independent recovery required')
    catalog=PACKAGE/'catalogs'/f'{target.stem}.catalog.json';receipt=PACKAGE/'manifests'/f'{target.stem}.build.json'
    if catalog.exists() or receipt.exists() or MASTER in bpy.data.node_groups:raise RuntimeError('Refusing repeated installation/output replacement')
    protected=protected_hashes();source_sha=sha(source);fixed=accepted_signature();spread_references()
    assets=bpy.data.scenes.new('PCG_Batch2_Recipe_Assets');bpy.context.window.scene=assets
    col=bpy.data.collections.new('PCG2_Recipe_Boundary_Templates');assets.collection.children.link(col)
    palettes={i:palette('PCG2_'+C.IDS[i],COLORS_BR if i in (1,3) else COLORS_BR_TOWER if i==5 else COLORS_EA) for i in range(6)}
    import pcg_batch2_houses as houses
    import pcg_batch2_apartments as apartments
    import pcg_batch2_towers as towers
    profiles={}
    # Independent modules retain the accepted type registry in the dispatcher.
    for module in (houses,apartments,towers):profiles.update(module.build_profiles(col,palettes))
    tree=master(profiles);records=[]
    for category,pids,ground in (('Houses',(0,3),(100,55)),('Apartments',(1,4),(160,85)),('Towers',(2,5),(180,120))):
        scene,stage=new_scene('PCG_Batch2_Live_'+category,ground);objects=[]
        for column,pid in enumerate(pids):
            obj,coll=holder(scene,tree,pid,'PCG2_'+C.IDS[pid],reference_default=True);obj.location.x=(-25 if category=='Houses' else -40) if column==0 else (25 if category=='Houses' else 40)
            lo,hi=local_bounds(obj);center=obj.location+(lo+hi)/2;span=max(hi-lo)
            cam=B.create_camera('PCG2_'+str(pid)+'_Camera',center+Vector((1.15,-1.85,1.15))*span,center,span*1.6,stage)
            cam.data.clip_end=5000;B.fit_camera(scene,cam,[obj],margin=.09)
            label(stage,obj.name+'_Label',TITLES[pid],obj.location+Vector((0,lo.y-4,-.04)),.7 if pid in (0,3) else 1.)
            records.append(dict(id=pid,recipe=C.IDS[pid],object=obj.name,scene=scene.name,camera=cam.name,
                                parameters=parameters(pid,reference_default=True),bounds_min=list(lo),bounds_max=list(hi),native_scale=True))
            objects.append(obj)
        scene.camera=B.create_camera(scene.name+'_Camera',(68,-110,85 if category!='Towers' else 115),(0,0,12),160,stage)
        scene.camera.data.clip_end=5000;B.fit_camera(scene,scene.camera,objects,margin=.12)
        scene['reference_scope']='Live native metre-scale PCG recipes'
    for name,seeds in (('PCG_Batch2_Generation',(7,)),('PCG_Batch2_Seed_Comparison',(1,7,19))):
        scene,stage=new_scene(name,(165,195) if len(seeds)==1 else (225,320));objects=[]
        for row,pid in enumerate((0,3,1,4,2,5)):
            for column,seed in enumerate(seeds):
                obj,coll=holder(scene,tree,pid,'PCG2_Display_'+str(pid)+'_'+str(seed),seed,reference_default=len(seeds)==1)
                lo,hi=local_bounds(obj);scale=min(20/(hi.z-lo.z),35/max(hi.x-lo.x,hi.y-lo.y));obj.scale=(scale,)*3
                position=(Vector((-32 if row%2==0 else 32,54-(row//2)*54,0)) if len(seeds)==1
                          else Vector(((column-(len(seeds)-1)/2)*64,135-row*54,0)))
                obj.location=position-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
                obj['pcg2_display_only_scale']=scale
                label(stage,obj.name+'_Label',TITLES[pid]+(' / '+str(seed) if len(seeds)>1 else ''),position+Vector((0,-21,-.04)),.9)
                objects.append(obj)
        scene.render.resolution_x=1800 if len(seeds)>1 else 1500;scene.render.resolution_y=2300 if len(seeds)>1 else 1100
        scene.camera=B.create_camera(name+'_Camera',(85,-240,330) if len(seeds)>1 else (75,-160,185),(0,0,10),330 if len(seeds)>1 else 180,stage);scene.camera.data.clip_end=5000
        B.fit_camera(scene,scene.camera,objects,margin=.12)
        scene['reference_scope']='Live recipes; normalized display scaling only; 64m column /54m row spacing'
    text=bpy.data.texts.new('README_261011_PCG节点.txt')
    text.write('第二批实时PCG / PCG_Building_Batch2\n\n复制Live_Houses/Apartments/Towers中的对应米制样例，修改PCG Batch2修改器。\n'
               '外部仅七个基本参数及Surface Seed / Structure Seed / Frame Seed。类型切换不会自动切换尺寸，请从相应样例开始。\n'
               'Generation与Seed_Comparison为归一化展示；固定References场景保留，Overview已扩大间距。\n'
               '六种完整类型各有自己的框架、兼容结构、立面角色与部位规则，无Python运行时回调，无室内细节。\n\n'+json.dumps(records,ensure_ascii=False,indent=2))
    if accepted_signature()!=fixed or protected_hashes()!=protected or sha(source)!=source_sha:raise RuntimeError('Protected source or accepted fixed geometry changed')
    bpy.context.window.scene=bpy.data.scenes['PCG_Batch2_Generation']
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.ops.wm.save_as_mainfile(filepath=str(target),check_existing=False)
    data=dict(source=source.relative_to(ROOT).as_posix(),source_sha256=source_sha,
              candidate=target.relative_to(ROOT).as_posix(),candidate_sha256=sha(target),
              recovery=recovery.relative_to(ROOT).as_posix(),accepted_mesh_signature=fixed,
              master=MASTER,inputs=[s[0] for s in C.INPUTS],outputs=list(C.OUTPUTS),samples=records,
              protected_hashes=protected,scenes=[s.name for s in bpy.data.scenes])
    catalog.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    receipt.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__PCG2_BUILD__'+json.dumps(dict(file=str(target),sha256=sha(target),recipes=len(profiles))))


if __name__=='__main__':main()
