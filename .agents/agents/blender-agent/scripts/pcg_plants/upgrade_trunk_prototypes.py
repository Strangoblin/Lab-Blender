"""Fresh prototype-random revision of the accepted semantic-module snapshot.

Read the accepted file and data library; compile native tables, preserve source
meshes/materials and all existing values, add one prototype debug menu. No GUI
file or protected .blend is overwritten.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sys
from math import pi

import bpy

SCRIPT=Path(__file__).resolve()
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parent.parent))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import parameters,assign_parameters,interface_inventory
from pcg_plants.growth_modules import build_modular_tree,CONTRACTS
from pcg_plants.trunk_prototypes import read_library,metadata,LIBRARY
from pcg_plants.migrate_trunk_lab_cameras import mesh_hash,compatible_tree_signature,file_sha
from pcg_plants.upgrade_growth_modules import _protected,_hash_record
from pcg_plants.build_growth import frame_trunk_lab

SOURCE='Data/261018-PCG-Plants/candidates/module-refactor-v1/PCG-Plants-Modules-v1.blend'
SOURCE_SHA='ce65ec112a369f2d499a1424f4df0a65623834f47dd0cbb5b236ac187244fdce'


def _prototype_lab(key,recipe,record):
    """Editable fixed-source bare-wood specimens; all lower-layer noise off."""
    template=bpy.data.scenes['PG_'+key+'_TrunkLab']
    scene=template.copy();scene.name='PG_'+key+'_PrototypeLab';scene.use_fake_user=True
    for obj in list(scene.objects):
        if obj.type in {'MESH','FONT','CAMERA'}: scene.collection.objects.unlink(obj)
    camera=template.camera.copy();camera.data=template.camera.data.copy()
    camera.name=scene.name+'_Camera';scene.collection.objects.link(camera);scene.camera=camera
    prototypes=record['prototype']['prototypes'];count=len(prototypes)
    bounds=recipe['studio']['bounds'];height=float(recipe['height'])
    spacing=max(bounds[1][0]-bounds[0][0],bounds[1][1]-bounds[0][1],height*.6)*1.5
    specimens=[]
    for index,prototype in enumerate(prototypes):
        obj=bpy.data.objects[recipe['object']].copy()
        obj.name='PGP_'+key+'_'+prototype['id']
        obj.location=( (index-(count-1)*.5)*spacing,0.,0.)
        scene.collection.objects.link(obj)
        values={'Growth':1.,'Height Scale':1.,'Width Scale':1.,'Trunk Scale':1.,
                'Trunk Seed':7,'Trunk Variation':1.,'Trunk Form':'Auto','Trunk Prototype':prototype['label'],
                'Branch Seed':7,'Branch Variation':0.,'Branch Density':1.,
                'Foliage Seed':7,'Foliage Variation':0.,'Foliage Density':1.,'Foliage Scale':1.,
                'Source Profile':1.,'Source Shape':1.,'Smooth Normal':False,
                'Show Trunk':True,'Show Boughs':True,'Show Twigs':True,'Show Foliage':False,
                'Structure View':'All','Debug View':'Shaded'}
        assign_parameters(obj.modifiers['Growth Tree'],values,defaults=False)
        text=bpy.data.curves.new(obj.name+'_Label','FONT')
        text.body=prototype['id']+' / Seed 7';text.align_x='CENTER';text.size=height*.038
        label=bpy.data.objects.new(text.name,text);label.location=(obj.location.x,-.15,-height*.13)
        label.rotation_euler.x=pi*.5;scene.collection.objects.link(label)
        specimens.append({'object':obj.name,'prototype_id':prototype['id'],'menu_label':prototype['label'],
                          'seed':7,'variation':1.,'foliage':False})
    scene.render.resolution_x=1920 if count>1 else 900
    scene.render.resolution_y=700 if count>1 else 1000
    return {'scene':scene.name,'specimens':specimens,'framing':frame_trunk_lab(scene)}


def _mesh_probe(obj,scene):
    bpy.context.window.scene=scene
    obj.update_tag(refresh={'OBJECT','DATA'})
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get();graph.update()
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=graph)
    try:
        return {'vertices':len(mesh.vertices),'polygons':len(mesh.polygons),
                'co_sha256':hashlib.sha256(b''.join(__import__('struct').pack('3f',*v.co) for v in mesh.vertices)).hexdigest(),
                'mesh_sha256':mesh_hash(mesh)}
    finally:
        evaluated.to_mesh_clear()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True)
    parser.add_argument('--receipt',required=True)
    parser.add_argument('--diagnostic-key',help='Construct one recipe in memory only; never save a blend')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Factory background with --disable-autoexec required')
    output,receipt=[(PROJECT_ROOT/value).resolve() for value in (args.output,args.receipt)]
    recovery=output.parent/'recovery'/output.name
    if not output.is_relative_to(PROJECT_ROOT/'Data/261018-PCG-Plants/candidates/prototype-random-v1'):
        raise ValueError('Fresh prototype candidate directory required')
    if not receipt.is_relative_to(PROJECT_ROOT/'Data/261018-PCG-Plants/reports/prototype-random-v1'):
        raise ValueError('Fresh prototype report directory required')
    if any(path.exists() for path in (output,recovery,receipt)):
        raise FileExistsError('Fresh output, recovery and receipt paths required')
    source=PROJECT_ROOT/SOURCE
    if file_sha(source)!=SOURCE_SHA: raise RuntimeError('Accepted module source identity changed')
    library=read_library()
    bpy.ops.wm.open_mainfile(filepath=str(source),use_scripts=False)
    registry=json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    recipes=registry['recipes']
    changed={r['group'] for r in recipes.values()}
    for recipe in recipes.values():
        changed.update(json.loads(bpy.data.node_groups[recipe['group']]['pg_modules']).values())
    source_groups={g.name for g in bpy.data.node_groups}
    before=_protected(changed,source_groups)
    lab_cameras={bpy.data.scenes['PG_'+key+'_TrunkLab'].camera.name for key in recipes}
    records={}
    for key,recipe in recipes.items():
        if args.diagnostic_key and key!=args.diagnostic_key: continue
        original=bpy.data.node_groups[recipe['group']]
        old_modules={stage:bpy.data.node_groups[name] for stage,name in json.loads(original['pg_modules']).items()}
        surface_signatures={stage:compatible_tree_signature(old_modules[stage]) for stage in ('Sources','WoodSurface','FoliageSurface','Assembly')}
        users=[(obj,mod,parameters(mod)) for obj in bpy.data.objects for mod in obj.modifiers
               if mod.type=='NODES' and mod.node_group==original]
        interface_before=interface_inventory(original)
        # Compare exact coordinates at the zero-variation mature baseline.
        subject=bpy.data.objects[recipe['object']];subject_mod=subject.modifiers.get('Growth Tree')
        saved=parameters(subject_mod)
        assign_parameters(subject_mod,{'Trunk Variation':0.,'Branch Variation':0.,'Foliage Variation':0.,'Growth':1.},defaults=False)
        baseline=_mesh_probe(subject,bpy.data.scenes[recipe['scene']])
        assign_parameters(subject_mod,saved,defaults=False)
        for stage,group in old_modules.items(): group.name='.PGP_PrePrototype_'+key+'_'+stage
        hosts=bpy.data.objects[recipe['hosts_object']]
        prototypes=[bpy.data.objects[name] for name in recipe['family_objects']]
        bark,leaf=[bpy.data.objects[name].active_material for name in recipe['reference_objects']]
        tree=build_modular_tree(key,recipe,hosts,prototypes,bpy.data.node_groups[registry['smooth_group']],leaf,bark,interface_template=original)
        name=original.name;original.name='.PGP_PrePrototype_'+key;tree.name=name
        for obj,mod,values in users:
            mod.node_group=tree
            assign_parameters(mod,values,defaults=False)
            assign_parameters(mod,{'Trunk Prototype':'Auto'},defaults=False)
            obj.update_tag(refresh={'OBJECT','DATA'})
        original.user_remap(tree)
        if original.users: raise RuntimeError('Unexpected old root users: '+str(original.users))
        bpy.data.node_groups.remove(original)
        for group in old_modules.values(): bpy.data.node_groups.remove(group)
        stages=json.loads(tree['pg_modules'])
        unchanged_surfaces={stage:compatible_tree_signature(bpy.data.node_groups[stages[stage]])==signature
                            for stage,signature in surface_signatures.items()}
        if not all(unchanged_surfaces.values()): raise RuntimeError('Surface/source stage changed: '+str(unchanged_surfaces))
        interface_after=interface_inventory(tree)
        prior=[row for row in interface_after if row['name']!='Trunk Prototype']
        # Only the legacy menu description intentionally changes in old rows.
        for rows in (interface_before,prior):
            for row in rows:
                if row.get('name')=='Trunk Form': row.pop('description',None)
        if prior!=interface_before: raise RuntimeError('Old interface contract changed: '+key)
        assign_parameters(subject_mod,{'Trunk Variation':0.,'Branch Variation':0.,'Foliage Variation':0.,'Growth':1.},defaults=False)
        zero=_mesh_probe(subject,bpy.data.scenes[recipe['scene']])
        if any(zero[n]!=baseline[n] for n in ('vertices','polygons','co_sha256')):
            raise RuntimeError('Zero-variation coordinates changed: '+key+' '+str((baseline,zero)))
        assign_parameters(subject_mod,saved,defaults=False)
        # A first nonzero native evaluation catches graph type/table failures.
        assign_parameters(subject_mod,{'Trunk Variation':.75,'Branch Variation':0.,'Foliage Variation':0.,'Trunk Form':'Auto','Trunk Prototype':'Auto'},defaults=False)
        nonzero=_mesh_probe(subject,bpy.data.scenes[recipe['scene']])
        assign_parameters(subject_mod,saved,defaults=False)
        records[key]={'root':tree.name,'root_nodes':len(tree.nodes),'stages':stages,
                      'stage_nodes':{stage:len(bpy.data.node_groups[name].nodes) for stage,name in stages.items()},
                      'unchanged_stage_signatures':surface_signatures,'unchanged_stages':unchanged_surfaces,
                      'zero_before':baseline,'zero_after':zero,'nonzero_probe':nonzero,
                      'prototype':metadata(recipe),'modifier_count':len(users)}
        print('__PROTOTYPE_TREE__ '+key+' native nodes='+str(records[key]['stage_nodes']['Deform']),flush=True)
    if args.diagnostic_key:
        receipt.parent.mkdir(parents=True,exist_ok=True)
        receipt.write_text(json.dumps({'schema':'pcg-plants.prototype-diagnostic.v1','recipes':records},indent=2),encoding='utf-8')
        print('__DIAGNOSTIC_ONLY__ '+str(receipt),flush=True)
        return
    if read_library()['_sha256']!=library['_sha256']:
        raise RuntimeError('Prototype library changed during graph construction; no candidate saved')
    labs={}
    for key,recipe in recipes.items():
        seed_lab=bpy.data.scenes['PG_'+key+'_TrunkLab']
        labs[key]={'auto_seed_lab':frame_trunk_lab(seed_lab),
                   'fixed_prototype_lab':_prototype_lab(key,recipe,records[key])}
    after=_protected(changed,source_groups)
    # Public prototype values are additive; preexisting values remain exact.
    for value in after['modifier_values'].values():
        for mod in value.values(): mod['parameters'].pop('Trunk Prototype',None)
    # Four original Lab cameras intentionally refit the changed geometry;
    # added fixed-prototype scenes/objects are separately described below.
    for value in (before,after):
        for name in lab_cameras: value['objects'].pop(name,None)
    for name in after:
        after[name]={key:value for key,value in after[name].items() if key in before[name]}
    if before!=after: raise RuntimeError('Protected data changed: '+', '.join(n for n in before if before[n]!=after[n]))
    prototype_record={'schema':'pcg-plants.trunk-prototypes.v1',
        'library':{'path':LIBRARY,'sha256':library['_sha256']},'prototypes':library['prototypes'],
        'recipes':{key:{'prototype_ids':[p['id'] for p in record['prototype']['prototypes']],
                         'menu_labels':record['prototype']['menu'],'selection_attribute':'pg_trunk_prototype',
                         'local_indices':'1..n in prototype_ids order; 0 = legacy or Reference',
                         **record['prototype']} for key,record in records.items()},
        'source':SOURCE,'source_sha256':SOURCE_SHA,'controls':{'Trunk Prototype':'Auto'},
        'zero_variation':'Chosen prototype ID is observable; mix 0 restores source exactly.',
        'latent_attributes':['pg_trunk_vigor','pg_trunk_balance','pg_trunk_lean'],'inspection_labs':labs}
    bpy.data.texts.new('PGP_Prototypes.json').write(json.dumps(prototype_record,ensure_ascii=False,indent=2))
    bpy.context.window.scene=bpy.data.scenes['PG_Mondstadt_PrototypeLab']
    output.parent.mkdir(parents=True,exist_ok=True);recovery.parent.mkdir(parents=True,exist_ok=True);receipt.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),check_existing=False,compress=True)
    shutil.copyfile(output,recovery)
    if file_sha(source)!=SOURCE_SHA or file_sha(recovery)!=file_sha(output): raise RuntimeError('Protected/recovery identity mismatch')
    scripts=('upgrade_trunk_prototypes.py','growth_modules.py','growth_native_wood.py','growth_native_foliage.py','trunk_forms.py','trunk_prototypes.py')
    record={'schema':'pcg-plants.prototype-upgrade-receipt.v1','source':SOURCE,'source_sha256':SOURCE_SHA,
            'output':str(output),'output_sha256':file_sha(output),'recovery':str(recovery),'recovery_sha256':file_sha(recovery),
            'library':LIBRARY,'library_sha256':library['_sha256'],
            'protected_before_sha256':_hash_record(before),'protected_after_sha256':_hash_record(after),
            'scripts_sha256':{name:file_sha(SCRIPT.parent/name) for name in scripts},'recipes':records,
            'inspection_labs':labs,
            'pre_op_resolution':'Root ran pre_op_save for this fresh target: no Blender GUI; proceed_background.',
            'blender':bpy.app.version_string}
    receipt.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print('__PROTOTYPE_SAVED__ '+str(output),flush=True)


if __name__=='__main__': main()
