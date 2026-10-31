"""Append accepted batch 2 and add a classified entry; write a fresh review only."""
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import pcg_type_style as C
import build_building_pcg as B
from compact_pcg_parameters import preservation_signature, tree_signature
from build_batch2_references import new_scene,label
from integrate_pcg_batch2 import local_bounds
from validate_building_pcg import interface_sockets


def describe(obj,mod,scene,recipe,source):
    return dict(object=obj.name,modifier=mod.name,scene=scene.name,recipe_id=recipe['id'],
                source_parameters=source,parameters=C.values(mod),location=list(obj.location),
                rotation=list(obj.rotation_euler),scale=list(obj.scale))


def holder(scene,tree,recipe,params,name,location=(0,0,0)):
    obj=bpy.data.objects.new(name,bpy.data.meshes.new(name+'_Holder'));scene.collection.objects.link(obj)
    mod=obj.modifiers.new('PCG Building','NODES');mod.node_group=tree
    C.setparams(obj,mod,params);obj.location=location
    obj['pcg_catalog_recipe_id']=recipe['id'];obj['pcg_catalog_parameters_json']=json.dumps(C.values(mod),ensure_ascii=False)
    obj['pcg_catalog_scope']='Native metre-scale sample; classification selects an intact compatible recipe'
    return obj,mod


def live_scene(name,ground_size):
    scene,stage=new_scene(name,ground_size)
    scene['reference_scope']='Live native classified PCG, two seed layers, no interiors'
    scene.camera=B.create_camera(name+'_Camera',(230,-330,290),(0,30,20),350,stage)
    return scene


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='Data/261006-PCG/reviews/261006-PCG-type-style-r1.blend')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    target=C.ROOT/args.output;source=Path(bpy.data.filepath).resolve()
    preflight=C.read(C.PACKAGE/'manifests/261006-PCG.type-style.preflight.json')
    if not bpy.app.background or C.sha(source)!=preflight['source_sha256'] or source!=C.ROOT/preflight['source']:
        raise RuntimeError('Exact synchronized main PCG required')
    if target.exists() or target.parent!=C.PACKAGE/'reviews' or C.MASTER in bpy.data.node_groups:
        raise RuntimeError('Fresh review and classification entry required')
    if C.sha(C.ROOT/preflight['recovery'])!=C.sha(source):raise RuntimeError('Recovery mismatch')
    for path,digest in preflight['protected_hashes'].items():
        if C.sha(C.ROOT/path)!=digest:raise RuntimeError('Protected asset changed')
    old=bpy.data.node_groups['PCG_Building_TwoLayers']
    originals=[(o,m) for o in bpy.data.scenes['PCG_Structure_Lab'].objects for m in o.modifiers if m.type=='NODES' and m.node_group==old]
    if len(originals)!=6:raise RuntimeError('Expected six existing daily samples')
    preserved={key:[item.name for item in seq] for key,seq in
               (('scenes',bpy.data.scenes),('objects',bpy.data.objects),('groups',bpy.data.node_groups),('materials',bpy.data.materials))}
    preserved['objects']=[n for n in preserved['objects'] if n not in {o.name for o,m in originals}]
    before=preservation_signature(preserved)
    first_parameters={int(C.values(m)['Building Type']):C.values(m) for o,m in originals}
    batch2=C.ROOT/preflight['batch2_source']
    wanted=['PCG_Batch2_Recipe_Assets','PCG_Batch2_Live_Houses','PCG_Batch2_Live_Apartments',
            'PCG_Batch2_Live_Towers','PCG_Batch2_Structure_Comparison','PCG_Batch2_Surface_Comparison']
    if any(n in bpy.data.scenes for n in wanted) or 'PCG_Building_Batch2' in bpy.data.node_groups:
        raise RuntimeError('Batch 2 already present; use a new synchronized update, not repeated initial append')
    print('__TYPE_STYLE_APPEND__',flush=True)
    with bpy.data.libraries.load(str(batch2),link=False) as (available,loaded):
        if not all(n in available.scenes for n in wanted):raise RuntimeError('Accepted batch-2 scenes missing')
        loaded.scenes=list(wanted);loaded.node_groups=['PCG_Building_Batch2']
    newer=bpy.data.node_groups['PCG_Building_Batch2']
    second_parameters={}
    imported=[]
    for scene in (bpy.data.scenes[n] for n in wanted):
        for obj in scene.objects:
            for mod in obj.modifiers:
                if mod.type=='NODES' and mod.node_group==newer:
                    params=C.values(mod);imported.append((obj,mod,scene,params))
                    if '_Live_' in scene.name:second_parameters[int(params['Building Type'])]=params
    if len(imported)!=42 or len(second_parameters)!=6:raise RuntimeError('Expected 42 imported live/comparison objects and six metre defaults')
    recipes=[dict(r,parameters=C.public_params(r,(first_parameters if r['batch']==1 else second_parameters)[r['source_id']])) for r in C.RECIPES]
    engine_signatures={g.name:tree_signature(g) for g in (old,newer)}
    imported_objects={o.name for o,m,s,p in imported}
    imported_preserved={key:[item.name for item in seq if item.name not in preserved[key]] for key,seq in
                        (('scenes',[]),('objects',bpy.data.objects),('groups',bpy.data.node_groups),('materials',bpy.data.materials))}
    imported_preserved['objects']=[n for n in imported_preserved['objects'] if n not in imported_objects and n not in {o.name for o,m in originals}]
    # The first groups/materials and non-migrated original objects were present
    # before append. The new dependency snapshot protects the imported templates.
    dependency_signature=preservation_signature(imported_preserved)
    print('__TYPE_STYLE_ROUTER__',flush=True);tree=C.build_master(recipes)
    for name,value in recipes[0]['parameters'].items():interface_sockets(tree)[name].default_value=value
    migrations=[]
    for obj,mod in originals:
        params=C.values(mod);recipe=next(r for r in recipes if r['batch']==1 and r['source_id']==params['Building Type'])
        mod.node_group=tree;C.setparams(obj,mod,C.public_params(recipe,params))
        obj['pcg_catalog_recipe_id']=recipe['id'];obj['pcg_catalog_parameters_json']=json.dumps(C.values(mod),ensure_ascii=False)
        migrations.append(describe(obj,mod,bpy.data.scenes['PCG_Structure_Lab'],recipe,params))
    imports=[]
    for obj,mod,scene,params in imported:
        recipe=next(r for r in recipes if r['batch']==2 and r['source_id']==params['Building Type'])
        mod.node_group=tree;C.setparams(obj,mod,C.public_params(recipe,params))
        obj['pcg_catalog_recipe_id']=recipe['id'];obj['pcg_catalog_parameters_json']=json.dumps(C.values(mod),ensure_ascii=False)
        # This JSON describes the current modifier, not an obsolete public ID.
        obj['pcg2_parameters_json']=json.dumps(C.values(mod),ensure_ascii=False)
        imports.append(describe(obj,mod,scene,recipe,params))
    samples=[]
    for t,category in enumerate(('Houses','Apartments','Towers')):
        scene=live_scene('PCG_Typology_'+category,(300,340))
        bpy.context.window.scene=scene;models=[]
        for r in [x for x in recipes if x['type']==t]:
            origin=Vector((-48 if r['style']==0 else 48,110-r['typology']*90,0))
            obj,mod=holder(scene,tree,r,r['parameters'],'PCGT_'+str(r['id'])+'_'+r['label'].replace(' ','_'),origin)
            models.append(obj)
            lo,hi=local_bounds(obj)
            label(scene.collection,'PCGT_Label_'+str(r['id']),r['label']+f" / Style {r['style']} / Typology {r['typology']}",tuple(origin+Vector((0,lo.y-4,0))),.65)
            samples.append(dict(r,recipe_id=r['id'],scene=scene.name,object=obj.name,modifier=mod.name,parameters=C.values(mod)))
        B.fit_camera(scene,scene.camera,models,margin=.17)
        scene['pcg_catalog_scope']='Native metre-scale specimens. Copy the desired complete recipe, then change two seeds or dimensions.'
    overview=live_scene('PCG_Typology_Overview',(440,330));bpy.context.window.scene=overview;models=[]
    for r in recipes:
        obj,mod=holder(overview,tree,r,r['parameters'],'PCGT_Overview_'+str(r['id']))
        lo,hi=local_bounds(obj);scale=min(22/max(hi.z-lo.z,.01),42/max(hi.x-lo.x,hi.y-lo.y,.01))
        column=r['style']*3+r['typology'];origin=Vector(((column-2.5)*64,90-r['type']*80,0))
        obj.scale=(scale,)*3;obj.location=origin-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
        obj['pcg_catalog_scope']='Normalized display sample; use category scenes for native metre dimensions'
        label(overview.collection,'PCGT_Overview_Label_'+str(r['id']),r['label']+f" / Style {r['style']} / Typology {r['typology']}",tuple(origin+Vector((0,-26,0))),.72)
        models.append(obj)
    B.fit_camera(overview,overview.camera,models,margin=.13)
    overview['pcg_catalog_scope']='Rows: house/apartment/tower. Left: British. Right: East Asian. Explicit typologies; display scales are not native sizes.'
    if preservation_signature(preserved)!=before:raise RuntimeError('Existing protected scene/object/node/material changed')
    if preservation_signature(imported_preserved)!=dependency_signature:raise RuntimeError('Imported engine/template dependency changed')
    if any(tree_signature(bpy.data.node_groups[n])!=digest for n,digest in engine_signatures.items()):raise RuntimeError('Mature engine changed')
    for path,digest in preflight['protected_hashes'].items():
        if C.sha(C.ROOT/path)!=digest:raise RuntimeError('Protected disk asset changed')
    text=bpy.data.texts.new('README_PCG_Type_Style.txt')
    text.write('统一分类入口：PCG_Building_Typologies\n\n类型下拉：民房、公寓、高楼。风格下拉：英伦、东亚。Typology选择组内完整户型。\n'
               '三种民房／一种公寓／两种高楼，分别对应两种风格，共12个完整配方。\n'
               'Typology超出当前组合数量时约束到最后可用户型，Resolved State记录请求、实际选择和fallback。\n'
               '尺寸不会随分类自动替换；复制PCG_Typology_Houses/Apartments/Towers米制样例开始。\n'
               'Width/Depth是主体域，附翼与檐可越界。只有Surface Seed和Structure Seed两个随机种；无框架随机。\n'
               'PCG_Typology_Overview按类型行、风格列展示；归一化展示不能比较真实尺寸。\n'
               '两批成熟引擎保持原规则，Hosts保留pcg/pcg2原契约，分类元数据仅加到Resolved State。\n'
               '第一批54锁定结构对照保留；第二批两种隔离比较场景已导入并使用新入口。\n')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),check_existing=False)
    record=dict(preflight,candidate=target.relative_to(C.ROOT).as_posix(),candidate_sha256=C.sha(target),
                master=C.MASTER,inputs=list(C.INPUT_NAMES),outputs=list(C.OUTPUTS),recipes=recipes,samples=samples,
                migrations=migrations,imports=imports,preserved_names=preserved,preservation_signature=before,
                imported_preserved_names=imported_preserved,imported_preservation_signature=dependency_signature,
                engine_signatures=engine_signatures,default_scene=overview.name,scenes=sorted(s.name for s in bpy.data.scenes),
                comparison_scenes=['PCG_Batch2_Structure_Comparison','PCG_Batch2_Surface_Comparison'],
                live_count=sum(1 for o in bpy.data.objects for m in o.modifiers if m.type=='NODES' and m.node_group==tree))
    for directory,suffix in (('catalogs','.catalog.json'),('manifests','.build.json')):
        (C.PACKAGE/directory/(target.stem+suffix)).write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__TYPE_STYLE_BUILD__'+json.dumps(dict(candidate=record['candidate'],sha256=record['candidate_sha256'],samples=len(samples),live_count=record['live_count'])),flush=True)


if __name__=='__main__':main()
