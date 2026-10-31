"""Integrate a new structural GN revision into a synchronized read-only input.

Writes a NEW review file. Accepted scenes, objects, materials, groups and
parameters are snapshotted and preserved exactly, including surface revision.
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
from integrate_modular_pcg import legacy_snapshot
from extend_architecture_references import stage
from integrate_pcg_variation import label

MATRIX = {
    0: [('Flat front',{'Bay Mode':1}),('Canted bay',{'Bay Mode':2})],
    1: [('No front gable',{'Gables Mode':1}),('One front gable',{'Gables Mode':2}),('Two front gables',{'Gables Mode':3})],
    2: [('Equal rear / shallow',{'Wing Mode':2,'Eaves Mode':1}),('Low rear / standard',{'Wing Mode':3,'Eaves Mode':2}),('Low rear / deep',{'Wing Mode':3,'Eaves Mode':3})],
    3: [('Hip / wing / balcony',{'Roof Mode':2,'Wing Mode':3,'Balcony Mode':2}),
        ('Gable / front door',{'Roof Mode':1,'Wing Mode':2,'Balcony Mode':1}),
        ('Flat / front door',{'Roof Mode':3,'Wing Mode':2,'Balcony Mode':1}),
        ('Flat / wing / balcony',{'Roof Mode':3,'Wing Mode':3,'Balcony Mode':2})],
    4: [('Full height',{'Setback Mode':1,'Mechanical Mode':1,'Density Mode':2}),
        ('Top setback',{'Setback Mode':2,'Mechanical Mode':1,'Density Mode':2}),
        ('Setback / roof room',{'Setback Mode':2,'Mechanical Mode':2,'Density Mode':2})],
    5: [('Full height',{'Setback Mode':1,'Mechanical Mode':1,'Density Mode':2}),
        ('Top setback',{'Setback Mode':2,'Mechanical Mode':1,'Density Mode':2}),
        ('Setback / roof room',{'Setback Mode':2,'Mechanical Mode':2,'Density Mode':2})],
}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def inventory():
    source=bpy.data.collections['PCGV_StandardParts_Source']
    standard_assets={o['pcg_part_key']:o for o in source.objects if o.type=='MESH' and 'pcg_part_key' in o}
    families={}
    for o in standard_assets.values():families.setdefault(o['pcgv_legacy_family'],[]).append(o)
    # Ordered stable compatibility members, regardless of bpy datablock order.
    import pcg_lowrise_variation as variation
    for family,keys in variation.FAMILY_KEYS.items():families[family]=[standard_assets[k] for k in keys]
    assets={o['pcg_part_key']:o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('PCGR_Part_') and 'pcg_part_key' in o}
    palettes={i:{k:bpy.data.materials['PCGV_'+name+'_'+k] for k in core.low.KEYS} for i,name in enumerate(core.LABELS)}
    return assets,palettes,dict(assets=standard_assets,families=families)


def master(groups):
    # Copy accepted mature master before extending interfaces and routing.
    g=base.Graph.__new__(base.Graph)
    g.tree=bpy.data.node_groups['PCG_Building_Variants'].copy()
    g.tree.name='PCG_Building_Structures';g.tree.use_fake_user=True;g.tree.is_modifier=True
    g.index=len(g.tree.nodes)
    g.inp=next(n for n in g.tree.nodes if n.bl_idname=='NodeGroupInput')
    g.out=next(n for n in g.tree.nodes if n.bl_idname=='NodeGroupOutput' and n.is_active_output)
    for name,kind,*settings in core.STRUCTURE_INPUTS:
        socket=g.tree.interface.new_socket(name=name,in_out='INPUT',socket_type='NodeSocket'+kind)
        socket.default_value=settings[0]
        if len(settings)>1:socket.min_value,socket.max_value=settings[1:3]
        if len(settings)>3:socket.description=settings[3]
    for name in core.OUTPUTS:
        if name not in g.out.inputs:g.tree.interface.new_socket(name=name,in_out='OUTPUT',socket_type='NodeSocketGeometry')
    routes={name:None for name in core.OUTPUTS}
    for i,tree in groups.items():
        n=g.node('GeometryNodeGroup','Structural grammar '+str(i)+' / '+core.LABELS[i],node_tree=tree)
        for s in tree.interface.items_tree:
            if s.item_type=='SOCKET' and s.in_out=='INPUT':g.put(n,s.name,g.inp.outputs[s.name])
        selection=g.math('COMPARE',g.inp.outputs['Profile'],i,'Select structural type '+str(i))
        for name in core.OUTPUTS:routes[name]=g.switch('GEOMETRY',selection,routes[name],n.outputs[name],'Route '+name)
    g.tree['pcgs_rule_version']=core.VERSION
    g.tree['pcgs_source_group']='PCG_Building_Variants'
    g.tree['pcgs_profile_map_json']=json.dumps(dict(enumerate(core.LABELS)))
    g.tree['pcgs_seed_policy']='Structure Seed: legal grammar and installation domains. Seed: compatible assemblies/palette only. Two independently frozen streams.'
    return g.finish(routes)


def defaults(tree,profile):
    return {s.name:s.default_value for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'} | {'Profile':profile}


def holder(coll,tree,name,params):
    obj=bpy.data.objects.new(name,bpy.data.meshes.new(name+'_Holder'));coll.objects.link(obj)
    mod=obj.modifiers.new('PCG Structures','NODES');mod.node_group=tree
    sockets={s.name:s.identifier for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    for key,value in params.items():base.set_modifier_input(mod,sockets[key],value)
    obj['pcgs_parameters_json']=json.dumps(params)
    return obj


def bounds(obj):
    bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bb=[Vector(c) for c in ev.bound_box]
    return Vector([min(c[k] for c in bb) for k in range(3)]),Vector([max(c[k] for c in bb) for k in range(3)])


def build(output,input_sha):
    before=legacy_snapshot()
    baseline=base.PCG_ROOT/'manifests/baselines/261006-PCG.structure.legacy-baseline.json'
    baseline.write_text(json.dumps(before,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    assets,palettes,standard=inventory()
    scene=bpy.data.scenes.new('PCG_Structure_Lab');bpy.context.window.scene=scene
    carriers=bpy.data.collections.new('PCGS_Structure_Carriers');scene.collection.children.link(carriers)
    import pcg_structures_terrace_suburban as ts
    import pcg_structures_cottage_machiya as cm
    import pcg_structures_towers as tw
    groups=ts.build_profiles(assets,palettes,standard,carriers)
    groups.update(cm.build_profiles(assets,palettes,standard,carriers))
    groups.update(tw.build_profiles(assets,palettes,standard,carriers))
    groups=dict(sorted(groups.items()))
    tree=master(groups)
    presets=[defaults(groups[i],i) for i in range(6)]
    stagecoll=stage(scene,'PCGS_LabStage',(350,300,.8))
    samples=[]
    for i,p in enumerate(presets):
        coll=bpy.data.collections.new('PCGS_Sample_'+core.LABELS[i]);scene.collection.children.link(coll)
        sample=holder(coll,tree,'PCGS_'+core.LABELS[i],dict(p,**{'Structure Variation':True,'Wing Mode':1}))
        sample.location=((i%3-1)*55,(i//3)*95,0);samples.append(sample)
        lo,hi=bounds(sample)
        if (hi-lo).length<.1:raise RuntimeError('Empty structural sample '+sample.name)
        label(coll,core.LABELS[i],sample.location+Vector((-8,-16,.03)),.7)
        center=sample.location+(lo+hi)/2;dim=max(hi-lo)
        cam=base.create_camera('PCGS_Camera_'+core.LABELS[i],center+Vector((1.7,-2.6,1.6))*dim,center,dim*1.4,stagecoll)
        cam.data.clip_end=6000;base.fit_camera(scene,cam,[sample],margin=.1)
    scene.camera=bpy.data.objects['PCGS_Camera_VictorianTerrace']
    comparison=bpy.data.scenes.new('PCG_Structure_Comparison');bpy.context.window.scene=comparison
    matrix_stage=stage(comparison,'PCGS_MatrixStage',(300,280,.8));matrix=[]
    for i,states in MATRIX.items():
        entries=[]
        for row,(description,controls) in enumerate(states):
            for column,seed in enumerate((1,7,19)):
                coll=bpy.data.collections.new(f'PCGS_Matrix_{i}_{row}_{seed}');comparison.collection.children.link(coll)
                params=dict(presets[i],**controls,Seed=seed)
                obj=holder(coll,tree,f'PCGS_Matrix_{i}_{row}_{seed}',params)
                lo,hi=bounds(obj)
                if not obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices:raise RuntimeError('Invalid matrix '+obj.name)
                entries.append((obj,coll,row,column,description,seed,lo,hi))
        scale=9/max(hi.z-lo.z for *_,lo,hi in entries)
        for obj,coll,row,column,desc,seed,lo,hi in entries:
            origin=Vector(((i%3-1)*96+(column-1)*26,(1-i//3)*120-row*26,0))
            obj.scale=(scale,)*3;obj.location=origin-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
            obj['pcgs_matrix_state']=desc
            label(coll,desc+' / Seed '+str(seed),origin+Vector((-11,-11,.03)),.37)
            matrix.append(obj)
    comparison.camera=base.create_camera('PCGS_MatrixCamera',(160,-500,600),(0,45,3),310,matrix_stage)
    comparison.camera.data.clip_end=9000
    comparison.render.resolution_x=2800;comparison.render.resolution_y=2300
    base.fit_camera(comparison,comparison.camera,matrix,margin=.08)
    bpy.context.window.scene=scene
    for obj in carriers.objects:obj.hide_render=True;obj.hide_set(True)
    if before!=legacy_snapshot(before['names']):raise RuntimeError('Accepted datablock state changed while integrating structures')
    catalog=dict(schema=1,rule_version=core.VERSION,input_sha256=input_sha,master=tree.name,
                 profiles=[dict(id=i,label=core.LABELS[i],group=groups[i].name,preset=presets[i],
                    grammar=json.loads(groups[i]['pcgs_grammar_json']),baseline_id=groups[i]['pcgs_baseline_id']) for i in range(6)],
                 outputs=list(core.OUTPUTS),families=core.FAMILY_IDS,roles=core.ROLE_IDS,
                 matrix=dict(samples=len(matrix),surface_seeds=[1,7,19],states=MATRIX),
                 policy='Continuous exposed shell, no interior detail. Conditional compatible structures; independent surface expression; inherited revision preserved.')
    (base.PCG_ROOT/'catalogs/261006-PCG.structure.catalog.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for s in (scene,comparison):s['pcgs_manifest_json']=json.dumps(catalog,ensure_ascii=False)
    text=bpy.data.texts.new('README_PCGS_结构随机与兼容规则.txt')
    text.write('2026-10-07 建筑PCG中层结构\nPCG_Structure_Lab：六类型实时样例，修改器PCG Structures。\nPCG_Structure_Comparison：18个结构状态×Seed1/7/19，同类型使用同一展示比例。\nStructure Seed/Structure Variation控制合法结构；Seed/Variation控制表层部件与协调配色。\n屋顶0自动1切妻2寄栋3平顶；凸窗0自动1无2折角；阳台0自动1关2开。\n侧翼0继承Wing1自动2关3开；Gables/Eaves/Setback/Mechanical/Density均0自动、非0锁定。\n锁定不兼容时Geometry为空，Resolved State点域记录pcg_valid/pcg_error与实际选项。\nDetails关闭仍保留必要屋面、平台/支承与栏护。Body Shell为单连续外壳，无室内楼板。\n旧PCG_Variation_Lab/PCG_Seed_Comparison及所有已接受场景、修改器与源部件保持原样。\n尺寸是类型估计值，候选只限已认证结构；不是任意建筑组合或实测建筑工程模型。\n')
    bpy.context.window.scene=scene
    samples[0].select_set(True);bpy.context.view_layer.objects.active=samples[0]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.shading.type='MATERIAL'
                space.region_3d.view_location=samples[0].location+Vector((0,0,4));space.region_3d.view_distance=30
                space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
    output.parent.mkdir(parents=True,exist_ok=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(output),check_existing=False)
    print('__PCGS_BUILD__'+json.dumps(dict(output=str(output),profiles=6,candidates=sum(len(x['grammar']) for x in catalog['profiles']),matrix_samples=len(matrix),legacy_preserved=True)))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True);parser.add_argument('--input-sha256',required=True)
    a=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source=Path(bpy.data.filepath).resolve();out=(base.ROOT/a.output).resolve()
    if not bpy.app.background or not bpy.data.filepath or sha(source)!=a.input_sha256.lower():raise RuntimeError('Synchronized background input hash required')
    if not base.pcg_output_allowed(out) or source==out or out.exists():raise RuntimeError('New review output required')
    if bpy.data.node_groups.get('PCG_Building_Structures'):raise RuntimeError('Structure revision already installed; do not overwrite user rules')
    build(out,a.input_sha256.lower())

if __name__=='__main__':main()
