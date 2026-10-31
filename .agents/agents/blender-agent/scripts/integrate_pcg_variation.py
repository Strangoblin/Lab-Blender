"""Build new constrained exterior grammars without replacing mature datablocks.

Independent background saved input; hash checked; writes a new review only.
--references migrates the reference set and appends the generalized gallery.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
from build_architecture_references import SPECS, palette
from extend_architecture_references import stage
from integrate_modular_pcg import legacy_snapshot

LABELS = ('VictorianTerrace', 'CotswoldCottage', 'KyotoMachiya', 'JapaneseSuburban', 'ConcreteSlab', 'RegularCurtainTower')
INPUTS = [('Profile','Int',0,0,5,'0 terrace; 1 stone cottage; 2 machiya; 3 suburban; 4 concrete slab; 5 regular curtain tower'),
          ('Width','Float',15.,1.,180.), ('Depth','Float',9.,2.,160.),
          ('Floor Height','Float',3.2,2.,8.), ('Roof Height','Float',2.,.1,6.),
          ('Floors','Int',2,1,100), ('Units','Int',3,1,8),
          ('Seed','Int',7,0,100000), ('Details','Bool',True), ('Wing','Bool',True), ('Variation','Bool',True)]

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def master(groups):
    g = base.Graph('PCG_Building_Variants', INPUTS, [(k,'Geometry') for k in ('Geometry','Shell','Details')])
    shell, detail = None, None
    for i in range(6):
        n = g.node('GeometryNodeGroup', str(i)+' / '+LABELS[i], node_tree=groups[i])
        for s in groups[i].interface.items_tree:
            if s.item_type=='SOCKET' and s.in_out=='INPUT' and s.name in g.inp.outputs:
                g.put(n, s.name, g.inp.outputs[s.name])
        selected = g.math('COMPARE', g.inp.outputs['Profile'], i, 'Profile '+str(i))
        shell = g.switch('GEOMETRY',selected,shell,n.outputs['Shell'])
        detail = g.switch('GEOMETRY',selected,detail,n.outputs['Details'])
    def tag(geometry, role):
        n=g.node('GeometryNodeStoreNamedAttribute','Exterior role '+str(role),domain='FACE',data_type='INT')
        g.put(n,'Geometry',geometry);g.put(n,'Name','pcg_role');g.put(n,'Value',role)
        return n.outputs['Geometry']
    shell,detail=tag(shell,1),tag(detail,2)
    g.tree['pcg_profile_map_json']=json.dumps(dict(enumerate(LABELS)))
    g.tree['pcg_seed_policy']='Constrained compatible exterior categories; body coordinates/topology independent of Seed; Variation=False fixes categories.'
    g.tree['pcg_boundary_policy']='Continuous closed body; independent supported exterior assemblies. No interiors and no global weld.'
    return g.finish({'Geometry':g.join([shell,detail]),'Shell':shell,'Details':detail})

def label(coll, text, xyz, size=.32):
    data=bpy.data.curves.new('PCGV_Label','FONT');data.body=text;data.size=size
    obj=bpy.data.objects.new('PCGV_Label_'+text,data);coll.objects.link(obj);obj.location=xyz
    return obj

def parts_display(scene,assets):
    coll=bpy.data.collections.new('PCGV_StandardParts_Display');scene.collection.children.link(coll)
    for i,(key,source) in enumerate(assets.items()):
        lo=Vector([min(v.co[k] for v in source.data.vertices) for k in range(3)])
        hi=Vector([max(v.co[k] for v in source.data.vertices) for k in range(3)])
        scale=min(1.,4.5/max((hi-lo).x,.01),3.2/max((hi-lo).z,.01))
        origin=Vector(((i%6)*7-17.5,(i//6)*7-17.5,.1))
        obj=bpy.data.objects.new('PCGV_View_'+key,source.data);coll.objects.link(obj)
        obj.scale=(scale,)*3;obj.location=origin-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
        obj['display_source']=source.name
        label(coll,key,origin+Vector((-2.5,-1.8,0)),.26)
    return coll

def live_holder(coll,tree,name,params):
    obj=bpy.data.objects.new(name,bpy.data.meshes.new(name+'_Holder'));coll.objects.link(obj)
    mod=obj.modifiers.new('PCG Variants','NODES');mod.node_group=tree
    ids={s.name:s.identifier for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='INPUT'}
    for k,v in params.items():base.set_modifier_input(mod,ids[k],v)
    obj['pcgv_parameters_json']=json.dumps(params)
    return obj

def defaults(group,profile):
    p={s[0]:s[2] for s in INPUTS}
    p.update({s.name:s.default_value for s in group.interface.items_tree
              if s.item_type=='SOCKET' and s.in_out=='INPUT' and hasattr(s,'default_value')})
    p.update(Profile=profile,Seed=7,Variation=True)
    return {k:v for k,v in p.items() if k in {s[0] for s in INPUTS}}

def build(output):
    import pcg_standard_parts as parts
    import pcg_lowrise_variation as low
    import pcg_tower_variation as tower
    before=legacy_snapshot()
    # Scene renaming is intentional archival classification, geometry/rules unchanged.
    baseline=base.PCG_ROOT/'manifests/baselines/261006-PCG.variation.legacy-baseline.json'
    baseline.write_text(json.dumps(before,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    source_hash=sha(bpy.data.filepath)
    scene=bpy.data.scenes.new('PCG_Variation_Lab');bpy.context.window.scene=scene
    library=bpy.data.scenes.new('PCG_StandardParts_Library')
    source=bpy.data.collections.new('PCGV_StandardParts_Source');library.collection.children.link(source)
    colors=[s[4].copy() for s in SPECS]+[
        dict(wall=(.70,.69,.61),roof=(.34,.35,.31),trim=(.82,.79,.70),wood=(.18,.12,.075),metal=(.18,.22,.23),glass=(.065,.13,.17),door=(.07,.13,.16),base=(.22,.24,.23)),
        dict(wall=(.35,.43,.49),roof=(.17,.22,.27),trim=(.56,.66,.71),wood=(.15,.10,.06),metal=(.34,.44,.51),glass=(.105,.25,.34),door=(.08,.14,.17),base=(.31,.35,.36))]
    palettes={}
    for i,c in enumerate(colors):c.setdefault('secondarywall',c['wall']);palettes[i]=palette('PCGV_'+LABELS[i],c)
    standard=parts.build_parts(source,palettes)
    assets={o['pcg_part_key']:o for o in bpy.data.objects if o.type=='MESH' and o.name.startswith('PCGR_Part_') and 'pcg_part_key' in o}
    groups=low.build_profiles(assets,palettes,standard)
    groups.update(tower.build_profiles(assets,palettes,standard['assets']))
    tree=master(groups)
    presets=[defaults(groups[i],i) for i in range(6)]
    st=stage(scene,'PCGV_LabStage',(400,230,.8))
    objects=[]
    for i,p in enumerate(presets):
        coll=bpy.data.collections.new('PCGV_Sample_'+LABELS[i]);scene.collection.children.link(coll)
        obj=live_holder(coll,tree,'PCGV_'+LABELS[i],p)
        obj.location=((i%3-1)*47,(i//3)*85,0);objects.append(obj)
        obj['pcgv_profile_label']=LABELS[i]
        label(coll,LABELS[i],obj.location+Vector((-8,-14,.05)),.75)
        bpy.context.view_layer.update()
        corners=[Vector(c) for c in obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box]
        center=obj.location+sum(corners,Vector())/8;dim=max(max(c[k] for c in corners)-min(c[k] for c in corners) for k in range(3))
        camera=base.create_camera('PCGV_Camera_'+LABELS[i],center+Vector((1.9,-2.5,1.5))*dim,center,dim*1.5,st)
        camera.data.clip_end=5000;base.fit_camera(scene,camera,[obj],margin=.10)
    scene.camera=bpy.data.objects['PCGV_Camera_VictorianTerrace']
    # Each matrix entry remains a live Geometry Nodes object. Display scaling only.
    matrix=bpy.data.scenes.new('PCG_Seed_Comparison');bpy.context.window.scene=matrix
    mst=stage(matrix,'PCGV_SeedStage',(110,170,.8));samples=[]
    for i,p in enumerate(presets):
        for column,seed in enumerate((1,7,19)):
            coll=bpy.data.collections.new('PCGV_Seed_'+str(i)+'_'+str(seed));matrix.collection.children.link(coll)
            obj=live_holder(coll,tree,'PCGV_Seed_'+LABELS[i]+'_'+str(seed),dict(p,Seed=seed))
            bpy.context.view_layer.update()
            bb=[Vector(c) for c in obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box]
            lo=Vector([min(c[k] for c in bb) for k in range(3)]);hi=Vector([max(c[k] for c in bb) for k in range(3)])
            scale=11/max((hi-lo).z,.01);obj.scale=(scale,)*3
            obj.location=Vector(((column-1)*32,(5-i)*24-60,0))-Vector(((lo.x+hi.x)/2,(lo.y+hi.y)/2,lo.z))*scale
            obj['pcgv_display_policy']='Fixed same profile/size parameters in row; normalized preview scaling only; live GN.'
            label(coll,LABELS[i]+' / Seed '+str(seed),((column-1)*32-12,(5-i)*24-73,.03),.65)
            samples.append(obj)
    matrix.camera=base.create_camera('PCGV_SeedCamera',(85,-200,260),(0,0,4),175,mst)
    matrix.camera.data.clip_end=5000;matrix.render.resolution_x=2100;matrix.render.resolution_y=2500
    bpy.context.view_layer.update();base.fit_camera(matrix,matrix.camera,samples,margin=.08)
    bpy.context.window.scene=library
    lst=stage(library,'PCGV_LibraryStage',(70,70,.8));display=parts_display(library,standard['assets'])
    library.camera=base.create_camera('PCGV_LibraryCamera',(22,-60,75),(0,0,1),70,lst)
    library.render.resolution_x=2100;library.render.resolution_y=2000
    bpy.context.view_layer.update();base.fit_camera(library,library.camera,list(display.objects),margin=.08)
    for obj in source.objects:obj.hide_render=True;obj.hide_set(True)
    # Protect mature mesh/material/group functionality before classifying archives.
    if before!=legacy_snapshot(before['names']):raise RuntimeError('Mature datablocks changed before archival classification')
    for name in ('PCG_Regional_Lab','PCG_Regional_Comparison','PCG_Parts_Library'):
        old=bpy.data.scenes.get(name)
        if old:old.name='Archive_'+name;old['pcgv_status']='historical fixed prototypes; excluded from active PCG/reference registry'
    usage={key:[LABELS[i] for i,g in groups.items() if any(n.bl_idname=='GeometryNodeObjectInfo' and n.inputs['Object'].default_value==asset for n in g.nodes)] for key,asset in standard['assets'].items()}
    catalog=dict(schema=2,source_file_sha256=source_hash,active_profiles=[dict(id=i,label=LABELS[i],group=groups[i].name,preset=presets[i],supported_inputs=json.loads(groups[i].get('supported_inputs',groups[i].get('pcg_supported_inputs_json','{}'))),variation_channels=json.loads(groups[i].get('pcg_variation_channels_json',groups[i].get('pcgv_variation_channels_json','[]')))) for i in range(6)],parts=standard['catalog'],source_evidence=standard['source_evidence'],integration_usage=usage,archival_policy='Landmark-specific fixed prototypes are historical only. SWFC excluded; generic curtain rules have independent typological/manufacturer evidence.',seed_policy='Seed selects compatible geometric assemblies and coherent regional palettes; shell coordinates/topology fixed.',required_roof_policy='Details=False preserves necessary low-rise roof assemblies.')
    for s in (scene,matrix,library):s['pcgv_manifest_json']=json.dumps(catalog,ensure_ascii=False);s['pcgv_status']='active'
    text=bpy.data.texts.new('README_PCGV_规范部件与种子外观.txt')
    text.write('2026-10-07 规范化建筑PCG\nPCG_Variation_Lab：六种实时类型，修改器 PCG Variants。\nPCG_Seed_Comparison：各行同尺寸同主体，Seed 1/7/19实时对照。\nPCG_StandardParts_Library：33个部件、13个安装兼容族、132锚点。\nVariation=True时Seed切换真实窗分格/门/栏板/框格/立面节奏并协调材质；False冻结表现。\nShell坐标与拓扑不随Seed改变。开口、门锚点、必要屋面保留；无内部楼板。\n低层在已有四种主体拓扑内变化；高层为通用混凝土板式楼/规则幕墙楼。\n旧固定原型在Archive_*场景，上海环球金融中心不属于活跃参考与生成配方。\n原型研究和新部件皆估计尺寸的原创构造归纳，不是实测工程模型。\n')
    catalog_path=base.PCG_ROOT/'catalogs/261006-PCG.variation.catalog.json'
    catalog_path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    bpy.context.window.scene=scene
    objects[0].select_set(True);bpy.context.view_layer.objects.active=objects[0]
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.shading.type='MATERIAL'
                space.region_3d.view_location=objects[0].location+Vector((0,0,4));space.region_3d.view_distance=29
                space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
    output.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output),check_existing=False)
    print('__PCGV_BUILD__'+json.dumps(dict(file=str(output),parts=len(standard['assets']),profiles=LABELS,used_parts=sum(bool(x) for x in usage.values()),mature_datablocks_preserved=True)))

def references(output, main_review):
    # Entire original file has an independently hash-verified restoration copy.
    removed=[]
    target=bpy.data.collections.get('Reference_EA_Tower')
    if target:
        for obj in list(target.all_objects):removed.append(obj.name);bpy.data.objects.remove(obj,do_unlink=True)
        for obj in list(bpy.data.objects):
            if obj.instance_collection==target:removed.append(obj.name);bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.collections.remove(target)
    for obj in list(bpy.data.objects):
        if obj.name.startswith('Reference_EA_Tower') and obj.type=='CAMERA':
            removed.append(obj.name);bpy.data.objects.remove(obj,do_unlink=True)
    for name in ('PCG_Tower_Reference_Studies','PCG_Reference_Comparison','PCG_Tower_Comparison'):
        old=bpy.data.scenes.get(name)
        if old:old.name='Archive_'+name;old['pcgv_status']='historical specific-form studies; not active recipe source'
    # Gallery consists of original generalized exterior studies, not downloaded models.
    with bpy.data.libraries.load(str(main_review),link=False) as (src,dst):
        dst.collections=[name for name in src.collections if name.startswith('PCGV_Seed_') or name=='PCGV_StandardParts_Source']
    gallery=bpy.data.scenes.new('PCG_Typology_Grammar_Studies');bpy.context.window.scene=gallery
    models=[]
    for coll in dst.collections:
        if coll.name.startswith('PCGV_Seed_'):
            gallery.collection.children.link(coll)
            models.extend(o for o in coll.objects if o.type=='MESH')
        else:
            parts_scene=bpy.data.scenes.new('PCG_Reference_StandardParts');parts_scene.collection.children.link(coll)
            pst=stage(parts_scene,'PCGV_RefPartsStage',(70,70,.8))
            assets={o['pcg_part_key']:o for o in coll.objects if o.type=='MESH'}
            display=parts_display(parts_scene,assets)
            parts_scene.camera=base.create_camera('PCGV_RefPartsCamera',(22,-60,75),(0,0,1),70,pst)
            bpy.context.window.scene=parts_scene;bpy.context.view_layer.update();base.fit_camera(parts_scene,parts_scene.camera,list(display.objects),margin=.08)
    bpy.context.window.scene=gallery
    gst=stage(gallery,'PCGV_RefGalleryStage',(110,170,.8))
    gallery.camera=base.create_camera('PCGV_RefGalleryCamera',(85,-200,260),(0,0,4),175,gst)
    gallery.render.resolution_x=2100;gallery.render.resolution_y=2500
    bpy.context.view_layer.update();base.fit_camera(gallery,gallery.camera,models,margin=.08)
    import pcg_standard_parts
    active=dict(schema=2,source_evidence=pcg_standard_parts.SOURCE_EVIDENCE,active_types=list(LABELS),gallery='18 original generalized live grammar studies; three compatible expressions per type; estimated nominal dimensions',excluded=[dict(name='Shanghai World Financial Center',reason='Singular massing, taper and crown portal do not form interchangeable ordinary-building grammar',restoration='backups/261006-PCG-References_before-variation_efc61f95.blend')],specific_study_policy='Existing low-rise studies retained; Centre Point stored as historical specific study, concrete modules generalized from ordinary post-war types.')
    gallery['pcgv_active_reference_manifest_json']=json.dumps(active,ensure_ascii=False);gallery['pcgv_status']='active'
    # Old JSON/text is explicitly historical, not an active source registry.
    for text in list(bpy.data.texts):
        if not text.name.startswith('Archive_'):text.name='Archive_'+text.name
    text=bpy.data.texts.new('README_Active_Typology_References.txt');text.write(json.dumps(active,ensure_ascii=False,indent=2))
    (base.PCG_ROOT/'catalogs/261006-PCG.references-active.catalog.json').write_text(json.dumps(active,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    output.parent.mkdir(parents=True,exist_ok=True);bpy.ops.wm.save_as_mainfile(filepath=str(output),check_existing=False)
    print('__PCGV_REFERENCES__'+json.dumps(dict(file=str(output),removed_landmark_objects=len(removed),gallery_models=len(models))))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--input-sha256',required=True)
    p.add_argument('--references',action='store_true');p.add_argument('--main-review')
    a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    source=Path(bpy.data.filepath).resolve();out=(base.ROOT/a.output).resolve()
    if not bpy.app.background or not bpy.data.filepath or sha(source)!=a.input_sha256.lower():raise RuntimeError('Synchronized background input hash required')
    if not base.pcg_output_allowed(out) or out==source or out.exists():raise RuntimeError('New review output required')
    if a.references and bpy.data.scenes.get('PCG_Typology_Grammar_Studies'):
        raise RuntimeError('Reference migration already installed; do not reinstall over active user studies')
    if not a.references and bpy.data.node_groups.get('PCG_Building_Variants'):
        raise RuntimeError('Variation grammar already installed; do not reinstall over active user rules')
    if a.references:references(out,(base.ROOT/a.main_review).resolve())
    else:build(out)

if __name__=='__main__':main()
