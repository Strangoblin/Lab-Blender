"""Stage only interface panels after the independent macro numerical review."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys
import bpy

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if (p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[3]))
from pcg.core.rna import parameters
from pcg_plants.experiments.macro_random.build import mesh_scene_map,mesh_identities,source_curve_identities,code_identities
from pcg_plants.experiments.macro_random.nodes import layout_root_ui,UI_PANELS

BASE=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'
SOURCE=BASE/'working/PCG-Macro-Random-Working.blend'
SOURCE_SHA='4c4b32240a5b83225b2c7eba19d5b53adffe7c274cca10e3dc9080c73a5d5216'
OUTPUT=BASE/'working/PCG-Macro-Random-UI-Working.blend'
REPORT=BASE/'reports/macro-handdrawn-v1/build-ui-working.json'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def socket_identity(tree):
    result=[]
    for item in tree.interface.items_tree:
        if item.item_type!='SOCKET':continue
        value=getattr(item,'default_value',None)
        if isinstance(value,bpy.types.ID):value={'datablock':value.name,'type':value.bl_rna.identifier}
        elif value is not None and not isinstance(value,(bool,str,int,float)):value=list(value)
        result.append({'identifier':item.identifier,'name':item.name,'in_out':item.in_out,'type':item.socket_type,'default':value})
    return sorted(result,key=lambda row:row['identifier'])

def modifiers():
    return {obj.name:{mod.name:parameters(mod) for mod in obj.modifiers if mod.type=='NODES' and mod.node_group}
            for obj in bpy.data.objects if any(mod.type=='NODES' and mod.node_group for mod in obj.modifiers)}

def main():
    if not bpy.app.background or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Safe factory background required')
    if sha(SOURCE)!=SOURCE_SHA or OUTPUT.exists() or REPORT.exists():raise RuntimeError('Exact reviewed source and fresh UI staging required')
    bpy.ops.wm.open_mainfile(filepath=str(SOURCE),use_scripts=False)
    manifest=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());default=bpy.context.window.scene.name
    scene_map=mesh_scene_map();before=mesh_identities(scene_map);old_values=modifiers();old_curves=source_curve_identities(manifest)
    roots=[bpy.data.node_groups[recipe['root_group']] for recipe in manifest['recipes'].values()]
    interfaces={tree.name:socket_identity(tree) for tree in roots}
    links={tree.name:sorted((link.from_node.name,link.from_socket.identifier,link.to_node.name,link.to_socket.identifier) for link in tree.links) for tree in roots}
    for tree in roots:layout_root_ui(tree)
    after=mesh_identities(scene_map)
    if before!=after:raise RuntimeError('UI-only change altered mesh geometry')
    if old_values!=modifiers() or old_curves!=source_curve_identities(manifest):raise RuntimeError('UI-only change altered parameters or source curves')
    for tree in roots:
        if interfaces[tree.name]!=socket_identity(tree):raise RuntimeError('UI-only change altered interface identity/defaults')
        if links[tree.name]!=sorted((link.from_node.name,link.from_socket.identifier,link.to_node.name,link.to_socket.identifier) for link in tree.links):raise RuntimeError('UI-only change altered links')
    panels=[{'name':name,'default_closed':closed,'inputs':list(names)} for name,closed,names in UI_PANELS]
    manifest['macro_random']['ui']={'panels':panels,'identity_policy':'Move existing socket objects only; original identifiers, defaults, parameters and node links remain identical.'}
    text=bpy.data.texts['PCE_Experiment.json'];text.clear();text.write(json.dumps(manifest,ensure_ascii=False,indent=2))
    readme=bpy.data.texts['PCE_README.txt'];readme.write('\nModifier UI: Macro Shape opens by default. Sources / Fit, Branch Controls, Surface, Debug and Advanced Root Handles are collapsed panels. All existing parameters remain editable; raw root handles are advanced.\n')
    bpy.context.window.scene=bpy.data.scenes[default];bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
    if sha(SOURCE)!=SOURCE_SHA:raise RuntimeError('Reviewed Working changed')
    receipt={'schema':'pcg-plants.macro-ui-stage.v1','author':'Codex /root/bezier_cone_engine; macro helper/build by Codex macro_reference; not authored by OpenCode',
      'source':SOURCE.relative_to(ROOT).as_posix(),'source_sha256':SOURCE_SHA,'output':OUTPUT.relative_to(ROOT).as_posix(),'output_sha256':sha(OUTPUT),
      'accepted_source':manifest['macro_random']['source'],'code_sha256':code_identities(),'ui_stage_code_sha256':sha(SCRIPT),
      'panels':panels,'interfaces_before':interfaces,'modifier_parameters_identical':True,'source_curves_identical':True,'node_links_identical':True,
      'mesh_identity_bridge':{'objects':len(before),'identical':True,'before':before,'after':after},
      'prior_independent_review':{'main':'macro-qa-working-independent-v2.json','supplemental':'macro-supplemental-working.json','main_checks':'219/219','supplementary_checks':'48/48','candidate_sha256':SOURCE_SHA},
      'scope':'UI panels only. All72 original+MacroLab meshes exactly identical; prior full matrix remains bound to source Working.'}
    with REPORT.open('x',encoding='utf-8') as stream:json.dump(receipt,stream,ensure_ascii=False,indent=2)
    print('MACRO_UI_STAGE',str(OUTPUT),receipt['output_sha256'],len(before),'identical meshes',flush=True)

if __name__=='__main__':main()
