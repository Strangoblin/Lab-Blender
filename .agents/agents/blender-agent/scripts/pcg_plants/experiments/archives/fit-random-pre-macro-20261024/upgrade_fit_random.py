"""Migrate the accepted experiment in memory; stage fitted/random native GN.

Existing scenes, objects, source curves, frame positions and saved parameters
are retained. This script never overwrites the delivery target or its recovery.
"""
from __future__ import annotations

from array import array
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if(p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[2]))
from pcg.core.rna import parameters,assign_parameters
from pcg_plants.experiments.fit_bezier_trunk_data import fit_curve,read_fit_library
from pcg_plants.experiments.fit_random_nodes import (NEW_CONTROLS,control_random_group,surface_random_group,
                                                    fit_random_axis,augment_hierarchy,augment_root)

BASE=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE=BASE/'sources/accepted-experiment-fit-random-20261024.blend'
SOURCE_SHA='6446eb5ec2648b73687f3376633bf3e060d8c47aa4df31a758828965a10c9704'
OUTPUT=BASE/'working/PCG-Bezier-Fit-Random-Working.blend'
REPORT=BASE/'reports/fit-random-v1/build-working.json'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def persistent_id(key,identity):
    return int.from_bytes(hashlib.sha256(('pcfr/'+key+'/'+str(identity)).encode('utf-8')).digest()[:4],'little')&0x7fffffff


def mesh_probe(obj,scene):
    bpy.context.window.scene=scene;obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
    dep=bpy.context.evaluated_depsgraph_get();dep.update();ev=obj.evaluated_get(dep);mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=dep)
    try:
        digest=hashlib.sha256()
        for collection,prop,count,kind in((mesh.vertices,'co',len(mesh.vertices)*3,'f'),(mesh.loops,'vertex_index',len(mesh.loops),'i'),
                                           (mesh.polygons,'loop_start',len(mesh.polygons),'i'),(mesh.polygons,'loop_total',len(mesh.polygons),'i')):
            data=array(kind,[0])*count;collection.foreach_get(prop,data);digest.update(data.tobytes())
        return {'vertices':len(mesh.vertices),'polygons':len(mesh.polygons),'geometry_sha256':digest.hexdigest()}
    finally:ev.to_mesh_clear()


def baseline_meshes(manifest):
    records={}
    scenes=[name for recipe in manifest['recipes'].values()for name in(recipe['scene'],recipe['comparison_scene'])]+[manifest['bench']['scene']]
    for name in scenes:
        scene=bpy.data.scenes[name]
        for obj in scene.objects:
            if obj.type=='MESH':records[obj.name]=dict(mesh_probe(obj,scene),scene=name)
    return records


def retarget(prototype,target):
    """One proper rigid rotation and uniform endpoint-chord scale; fixed ends."""
    raw=[Vector(p)for p in prototype['controls']];dest=[Vector(p)for p in target]
    source_chord=raw[3]-raw[0];target_chord=dest[3]-dest[0]
    if source_chord.length<=1e-8 or target_chord.length<=1e-8:raise ValueError('Degenerate prototype endpoint chord')
    rotation=source_chord.normalized().rotation_difference(target_chord.normalized())
    factor=target_chord.length/source_chord.length
    controls=[list(dest[0]+(rotation@(p-raw[0]))*factor)for p in raw]
    controls[0],controls[3]=list(dest[0]),list(dest[3])
    return {'id':prototype['id'],'label':prototype['label'],'kind':prototype['kind'],'raw_controls':prototype['controls'],
            'retargeted_controls':controls,'normalization':prototype['normalization'],'source':prototype['source'],
            'physical_error_m':prototype['physical_error_m'],'limitations':prototype['limitations'],
            'retarget':{'method':'shortest proper rotation and uniform endpoint-chord scale; endpoint positions fixed',
                        'source_endpoints':[list(raw[0]),list(raw[3])],'target_endpoints':[list(dest[0]),list(dest[3])],
                        'scale':factor,'rotation_matrix':[list(row)for row in rotation.to_matrix()],
                        'not_whole_tree_height':True}}


def make_lab(key,record):
    source_scene=bpy.data.scenes[record['scene']];source=bpy.data.objects[record['live_object']]
    scene=bpy.data.scenes.new('PCFR_'+key+'_RandomLab');scene.use_fake_user=True
    scene.world=source_scene.world;scene.render.engine=source_scene.render.engine
    scene.render.resolution_x=2400;scene.render.resolution_y=800;scene.render.resolution_percentage=100
    scene.view_settings.view_transform=source_scene.view_settings.view_transform
    for obj in source_scene.objects:
        if obj.type in{'LIGHT','CAMERA'}:
            copied=obj.copy();copied.data=obj.data.copy();scene.collection.objects.link(copied)
            if obj==source_scene.camera:scene.camera=copied
    bounds=record['live_framing'];height=bounds['high'][2]-bounds['low'][2]
    span=max(bounds['high'][0]-bounds['low'][0],height*.6)*1.7
    specimens=[];points=[]
    for index,(mode,cv,sv,seed)in enumerate((mode,cv,sv,seed)for mode,cv,sv in(('Control',.15,0.),('Surface',0.,.1),('Combined',.15,.1))for seed in(7,19,53)):
        obj=source.copy();obj.name='PCFR_'+key+'_'+mode+'_Seed'+str(seed);scene.collection.objects.link(obj)
        obj.location=((index-4)*span,0.,0.)
        assign_parameters(obj.modifiers[record['modifier']],{'Curve Mode':'Fitted Bezier','Trunk Prototype':'Asset Fit',
                          'Control Seed':seed,'Control Variation':cv,'Surface Seed':seed,'Surface Variation':sv,
                          'Longitudinal Samples':65,'Radial Segments':32,'Debug View':'Surface'},defaults=False)
        specimens.append({'object':obj.name,'mode':mode,'control_variation':cv,'surface_variation':sv,'seed':seed,'samples':65,'radial_segments':32})
        bpy.context.window.scene=scene;bpy.context.view_layer.update();dep=bpy.context.evaluated_depsgraph_get();dep.update();ev=obj.evaluated_get(dep);mesh=ev.to_mesh()
        try:points.extend(ev.matrix_world@v.co for v in mesh.vertices)
        finally:ev.to_mesh_clear()
        font=bpy.data.curves.new(obj.name+'_Label','FONT');font.body=mode+' / '+str(seed);font.align_x='CENTER';font.size=height*.03
        label=bpy.data.objects.new(font.name,font);scene.collection.objects.link(label);label.location=(obj.location.x,-.1,-height*.09);label.rotation_euler.x=math.pi*.5
    low=Vector([min(p[k]for p in points)for k in range(3)]);high=Vector([max(p[k]for p in points)for k in range(3)])
    target=(low+high)*.5;scene.camera.data.type='ORTHO';scene.camera.data.sensor_fit='HORIZONTAL'
    scene.camera.data.ortho_scale=max(high.x-low.x,(high.z-low.z+.4)*3)*1.12
    scene.camera.location=target+Vector((0.,-max(20.,(high-low).length*2),.1));scene.camera.rotation_euler=(target-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    return {'scene':scene.name,'specimens':specimens,'purpose':'Editable low-strength native seed comparison, fixed 65x32; existing Live samples retained.'}


def main():
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Factory background --disable-autoexec required')
    if sha(SOURCE)!=SOURCE_SHA or OUTPUT.exists()or REPORT.exists():raise RuntimeError('Exact source and fresh working/report required')
    library=read_fit_library();bpy.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False)
    manifest=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());default_scene=bpy.context.window.scene.name
    before=baseline_meshes(manifest);source_objects={obj.name for obj in bpy.data.objects};source_scenes={scene.name for scene in bpy.data.scenes}
    saved_values={obj.name:{mod.name:parameters(mod)for mod in obj.modifiers if mod.type=='NODES'}for obj in bpy.data.objects if any(mod.type=='NODES'for mod in obj.modifiers)}
    original_axis=bpy.data.node_groups[manifest['modules']['axis']]
    control_random=control_random_group();surface_random=surface_random_group()
    axis=fit_random_axis(original_axis,control_random,surface_random)
    roots=[]
    for key,record in manifest['recipes'].items():
        fits=[];ids={}
        for source_axis in record['axes']:
            identity=int(source_axis['id']);source_obj=bpy.data.objects[source_axis['source_object']]
            points=[list(p.co[:3])for p in source_obj.data.splines[0].points]
            fitted=fit_curve(points)
            fits.append(dict(fitted,axis_id=identity,parent=source_axis['parent'],source_object=source_obj.name,source_points=points))
            ids[identity]=persistent_id(key,identity)
        root_fit=next(row for row in fits if row['parent']<0)
        prototypes=[retarget(row,root_fit['controls'])for row in library['prototypes']if key in row['automatic_keys']and row['kind']!='asset_derived']
        labels=['Asset Fit']+[row['label']for row in prototypes]
        old_hierarchy=bpy.data.node_groups[record['hierarchy_group']];old_root=bpy.data.node_groups[record['root_group']]
        hierarchy=augment_hierarchy(old_hierarchy,axis,fits,prototypes,ids)
        root=augment_root(old_root,hierarchy,labels)
        users=[(obj,mod,parameters(mod))for obj in bpy.data.objects for mod in obj.modifiers if mod.type=='NODES'and mod.node_group==old_root]
        for obj,mod,values in users:
            live_values=dict(values)
            if isinstance(live_values.get('Bark Material'),dict):live_values['Bark Material']=bpy.data.materials[live_values['Bark Material']['datablock']]
            mod.node_group=root;assign_parameters(mod,live_values,defaults=False)
            assign_parameters(mod,dict({row[0]:row[2]for row in NEW_CONTROLS},**{'Trunk Prototype':'Asset Fit','Trunk Fit Blend':1.}),defaults=False)
            obj.update_tag(refresh={'OBJECT','DATA'})
        record.update({'root_group':root.name,'hierarchy_group':hierarchy.name,'asset_fits':fits,'trunk_prototypes':prototypes,
                       'trunk_prototype_labels':labels,'persistent_random_ids':{str(k):v for k,v in ids.items()}})
        roots.append(root)
        print('__FIT_RECIPE__',key,len(fits),'axes',len(prototypes),'measured prototypes',flush=True)
    # Existing bench and any non-recipe legacy callers also get the shared
    # stage with zero defaults; original interface identifiers are unchanged.
    original_axis.user_remap(axis)
    after=baseline_meshes(manifest)
    if before!=after:
        changed={k:{'before':before[k],'after':after.get(k)}for k in before if before[k]!=after.get(k)}
        raise RuntimeError('Zero-strength manual bridge changed geometry: '+json.dumps(changed))
    for key,record in manifest['recipes'].items():
        obj=bpy.data.objects[record['live_object']]
        assign_parameters(obj.modifiers[record['modifier']],{'Curve Mode':'Fitted Bezier','Control Variation':0.,'Surface Variation':0.,'Trunk Prototype':'Asset Fit'},defaults=False)
        record['fit_random_saved_values']=parameters(obj.modifiers[record['modifier']])
        record['fit_random_lab']=make_lab(key,record)
    if not source_objects.issubset({obj.name for obj in bpy.data.objects})or not source_scenes.issubset({scene.name for scene in bpy.data.scenes}):raise RuntimeError('Original object or scene lost')
    manifest.update({'schema':'pcg-plants.bezier-cone-experiment.v3','revision':'fit-random-v1','fit_random_source':SOURCE.relative_to(ROOT).as_posix(),
                     'fit_random_source_sha256':SOURCE_SHA,'fit_library':library['library'],
                     'fit_random_controls':[{ 'name':n,'type':t,'default':v,'minimum':lo,'maximum':hi}for n,t,v,lo,hi in NEW_CONTROLS],
                     'fit_random_policy':{'default_mode':'Fitted Bezier','fitted_s_bend':0.,'manual_s_bend_preserved':True,
                         'control_amplitudes_by_chord':{'handle_transverse':.06,'handle_axial':.03,'tip_transverse':.025,'tip_axial':.015},
                         'surface_factor_range':[.88,1.12],'surface_scope':'Low-frequency radius variation along normalized arc; no circumference detail or skeleton displacement.',
                         'surface_fade':'sin(pi*u)^2; factor exactly one at endpoints to float precision',
                         'radius_order':'base profile -> surface factor -> global Radius Scale once -> existing recursive parent constraint -> unit-circle sweep',
                         'persistent_id':'sha256(pcfr/<recipe>/<axis>)[0:4] little endian & 0x7fffffff'},
                     'zero_strength_manual_bridge':{'objects':len(before),'identical':True,'before':before,'after':after}})
    manifest['modules'].update({'axis':axis.name,'control_random':control_random.name,'surface_radius_random':surface_random.name})
    text=bpy.data.texts['PCE_Experiment.json'];text.clear();text.write(json.dumps(manifest,ensure_ascii=False,indent=2))
    fitted_text=bpy.data.texts.new('PCE_Fit_Library.json');fitted_text.write(json.dumps(library,ensure_ascii=False,indent=2))
    readme=bpy.data.texts.new('PCFR_README.txt');readme.write('FITTED CUBIC + INDEPENDENT RANDOM CONTROLS\nLive default: Fitted Bezier, Asset Fit, both Variation=0. Existing samples retained (Mondstadt6/8).\nFitted mode approximates each observed axis using four controls, fixed source endpoints. Manual Bezier4 retains the separate S Bend.\nTrunk Prototype only blends the two root handles; observed stem length is retargeted by endpoint chord, never interpreted as whole-tree height.\nControl Seed/Variation are stable per recipe/axis. Root and Branch Control Strength are independent.\nSurface Seed/Variation/Scale change smooth along-axis radius, before the existing recursive parent constraint; no skeleton displacement or circumference noise.\nPCFR_<asset>_RandomLab contains editable low-strength seed examples at fixed65/32.\nOne cubic cannot reproduce every oak bend; the embedded fit records report residuals and provenance.\n')
    bpy.context.window.scene=bpy.data.scenes[default_scene];bpy.context.preferences.filepaths.save_version=0
    OUTPUT.parent.mkdir(parents=True,exist_ok=True);REPORT.parent.mkdir(parents=True,exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Read-only accepted snapshot changed')
    code={p.relative_to(ROOT).as_posix():sha(p)for p in(SCRIPT,SCRIPT.with_name('fit_random_nodes.py'),SCRIPT.with_name('fit_bezier_trunk_data.py'))}
    with REPORT.open('x',encoding='utf-8')as stream:json.dump({'schema':'pcg-plants.fit-random-build.v1','source':SOURCE.relative_to(ROOT).as_posix(),
                        'source_sha256':SOURCE_SHA,'output':OUTPUT.relative_to(ROOT).as_posix(),'sha256':sha(OUTPUT),'code':code,
                        'source_saved_parameters':saved_values,'zero_strength_manual_bridge':manifest['zero_strength_manual_bridge'],
                        'modules':manifest['modules'],'manifest':manifest},stream,ensure_ascii=False,indent=2)
    print('__FIT_RANDOM_SAVED__',str(OUTPUT),sha(OUTPUT),flush=True)


if __name__=='__main__':main()
