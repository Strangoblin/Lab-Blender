"""Correct four cosmetic labels in a new staging file; prove geometry unchanged."""
from array import array
import hashlib
import json
from pathlib import Path

import bpy

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if(p/'AGENTS.md').is_file())
BASE=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE=BASE/'working/PCG-Bezier-Cone-Cubic-Radii-Working.blend'
SOURCE_SHA='8a7c144b34845d868011c70728e9f08d2319265df18087f9c81d0b18672f830a'
OUTPUT=BASE/'working/PCG-Bezier-Cone-Cubic-Radii-Final.blend'
REPORT=BASE/'reports/cubic-radii-v3/label-only-finalization.json'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def geometry(manifest):
    scenes=[name for recipe in manifest['recipes'].values()for name in(recipe['scene'],recipe['comparison_scene'])]
    scenes.append(manifest['bench']['scene']);records={}
    for name in scenes:
        scene=bpy.data.scenes[name];bpy.context.window.scene=scene;bpy.context.view_layer.update()
        dep=bpy.context.evaluated_depsgraph_get();dep.update()
        for obj in scene.objects:
            if obj.type!='MESH':continue
            ev=obj.evaluated_get(dep);mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=dep)
            try:
                digest=hashlib.sha256()
                for collection,prop,count,kind in((mesh.vertices,'co',len(mesh.vertices)*3,'f'),
                                                   (mesh.loops,'vertex_index',len(mesh.loops),'i'),
                                                   (mesh.polygons,'loop_start',len(mesh.polygons),'i'),
                                                   (mesh.polygons,'loop_total',len(mesh.polygons),'i')):
                    data=array(kind,[0])*count;collection.foreach_get(prop,data);digest.update(data.tobytes())
                records[obj.name]={'scene':name,'vertices':len(mesh.vertices),'polygons':len(mesh.polygons),
                                   'geometry_sha256':digest.hexdigest(),'matrix_world':[list(row)for row in ev.matrix_world]}
            finally:ev.to_mesh_clear()
    return records


def main():
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Factory background --disable-autoexec required')
    if sha(SOURCE)!=SOURCE_SHA or OUTPUT.exists()or REPORT.exists():raise RuntimeError('Fresh final staging and exact source identity required')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False)
    manifest=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());default_scene=bpy.context.window.scene.name
    before=geometry(manifest);changed=[]
    for recipe in manifest['recipes'].values():
        group=bpy.data.node_groups[recipe['root_group']]
        found=[node for node in group.nodes if node.label=='Visible three controls per axis']
        if len(found)!=1:raise RuntimeError('Exactly one obsolete control label expected: '+group.name)
        node=found[0];changed.append({'group':group.name,'node':node.name,'before':node.label,'after':'Visible four controls per axis'})
        node.label='Visible four controls per axis'
    after=geometry(manifest)
    if before!=after:raise RuntimeError('Cosmetic label patch unexpectedly changed geometry')
    bpy.context.window.scene=bpy.data.scenes[default_scene]
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Working evidence changed')
    with REPORT.open('x',encoding='utf-8')as stream:
        json.dump({'schema':'pcg-plants.cubic-label-finalization.v1','source':SOURCE.relative_to(ROOT).as_posix(),
                   'source_sha256':SOURCE_SHA,'output':OUTPUT.relative_to(ROOT).as_posix(),'output_sha256':sha(OUTPUT),
                   'script_sha256':sha(SCRIPT),'changes':changed,'before':before,'after':after,
                   'all_geometry_identical':True,'objects_compared':len(before)},stream,indent=2)
    print('__FINAL_STAGING__',str(OUTPUT),sha(OUTPUT),'geometry-identical objects',len(before),flush=True)


if __name__=='__main__':main()
