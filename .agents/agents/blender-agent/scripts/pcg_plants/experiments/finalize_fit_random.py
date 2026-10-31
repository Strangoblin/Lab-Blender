"""Synchronize current fit/random UI text in a fresh final staging copy.

No functional node, link, transform, source data or explicit modifier value is
changed. All sixty mesh objects and all modifier values are compared exactly.
"""
from array import array
import hashlib
import json
from pathlib import Path
import sys

import bpy

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if(p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[2]))
from pcg.core.rna import parameters

BASE=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE=BASE/'working/PCG-Bezier-Fit-Random-Working.blend'
SOURCE_SHA='a6be325713a3295f0b50a0fa2af3e586a0ba0fadbf74824f6146a3360ed29d6f'
OUTPUT=BASE/'working/PCG-Bezier-Fit-Random-Final.blend'
REPORT=BASE/'reports/fit-random-v1/finalization.json'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def geometry():
    records={}
    for scene in sorted(bpy.data.scenes,key=lambda s:s.name):
        bpy.context.window.scene=scene;bpy.context.view_layer.update();dep=bpy.context.evaluated_depsgraph_get();dep.update()
        for obj in scene.objects:
            if obj.type!='MESH'or obj.name in records:continue
            ev=obj.evaluated_get(dep);mesh=ev.to_mesh(preserve_all_data_layers=True,depsgraph=dep)
            try:
                digest=hashlib.sha256()
                for collection,prop,count,kind in((mesh.vertices,'co',len(mesh.vertices)*3,'f'),(mesh.loops,'vertex_index',len(mesh.loops),'i'),
                                                   (mesh.polygons,'loop_start',len(mesh.polygons),'i'),(mesh.polygons,'loop_total',len(mesh.polygons),'i')):
                    data=array(kind,[0])*count;collection.foreach_get(prop,data);digest.update(data.tobytes())
                records[obj.name]={'scene':scene.name,'vertices':len(mesh.vertices),'polygons':len(mesh.polygons),
                                   'geometry_sha256':digest.hexdigest(),'matrix_world':[list(row)for row in ev.matrix_world]}
            finally:ev.to_mesh_clear()
    return records


def modifiers():
    return {obj.name:{mod.name:parameters(mod)for mod in obj.modifiers if mod.type=='NODES'}
            for obj in bpy.data.objects if any(mod.type=='NODES'for mod in obj.modifiers)}


def main():
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Factory background --disable-autoexec required')
    if sha(SOURCE)!=SOURCE_SHA or OUTPUT.exists()or REPORT.exists():raise RuntimeError('Exact source and fresh final staging/report required')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False)
    manifest=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());default_scene=bpy.context.window.scene.name
    before_geometry=geometry();before_modifiers=modifiers();changes=[]
    for key,recipe in manifest['recipes'].items():
        for kind in('root_group','hierarchy_group'):
            tree=bpy.data.node_groups[recipe[kind]];old=tree.description
            tree.description=('Four-control asset/prototype fitting, stable recipe/axis control random and low-frequency along-axis radius random; shared parent attachment/radius bounds retained.'
                              if kind=='root_group'else'Preserved axis hierarchy and frames. Shared fitted/manual cubic, independent control/radius random, then recursively constrained parent attachment.')
            changes.append({'kind':'description','group':tree.name,'before':old,'after':tree.description})
        root=bpy.data.node_groups[recipe['root_group']]
        for socket in root.interface.items_tree:
            if socket.item_type!='SOCKET'or socket.in_out!='INPUT':continue
            if socket.name=='Curve Mode':
                changes.append({'kind':'interface_default','group':root.name,'socket':socket.name,'before':socket.default_value,'after':'Fitted Bezier'})
                socket.default_value='Fitted Bezier'
                socket.description='Measured polyline, manual cubic with S Bend, straight diagnostic, or bounded four-control fitted approximation. A fit has documented residuals.'
            descriptions={'Trunk Prototype':'Root-axis handle shape only; Asset Fit or compatible measured stem cubic. Fixed endpoints and original radius profile.',
                          'Trunk Fit Blend':'Blend the two root fitted handles toward the selected compatible prototype; no effect for Asset Fit or manual curve modes.',
                          'Root Control Strength':'Control random multiplier for root axes (parent=-1). Root start stays fixed.',
                          'Branch Control Strength':'Control random multiplier for every non-root axis, including leader continuations. Attach keeps its root on the parent.'}
            if socket.name in descriptions:socket.description=descriptions[socket.name]
    old_readme=bpy.data.texts['PCE_README.txt'];old_readme.name='PCE_PreFit_README_Historical.txt'
    current=bpy.data.texts.new('PCE_README.txt');current.write(bpy.data.texts['PCFR_README.txt'].as_string())
    changes.append({'kind':'text','historical':old_readme.name,'current':current.name,'source':'PCFR_README.txt'})
    after_geometry=geometry();after_modifiers=modifiers()
    if before_geometry!=after_geometry or before_modifiers!=after_modifiers:raise RuntimeError('UI text/default synchronization changed geometry or explicit modifier values')
    bpy.context.window.scene=bpy.data.scenes[default_scene];bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Original working evidence changed')
    data_report=BASE/'reports/fit-random-v1/data-fit.json'
    with REPORT.open('x',encoding='utf-8')as stream:
        json.dump({'schema':'pcg-plants.fit-random-finalization.v1','source':SOURCE.relative_to(ROOT).as_posix(),'source_sha256':SOURCE_SHA,
                   'output':OUTPUT.relative_to(ROOT).as_posix(),'output_sha256':sha(OUTPUT),'script_sha256':sha(SCRIPT),
                   'data_fit_report_sha256':sha(data_report),'default_scene':default_scene,'changes':changes,
                   'objects_compared':len(before_geometry),'geometry_and_transforms_identical':True,'modifier_values_identical':True,
                   'before_geometry':before_geometry,'after_geometry':after_geometry,
                   'before_modifiers':before_modifiers,'after_modifiers':after_modifiers},stream,ensure_ascii=False,indent=2)
    print('__FIT_RANDOM_FINAL__',str(OUTPUT),sha(OUTPUT),'identical mesh objects',len(before_geometry),flush=True)


if __name__=='__main__':main()
