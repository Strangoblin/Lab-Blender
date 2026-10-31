"""Rebuild only the repaired paired-house recipe in a NEW review candidate.

No formal file writes. Other five recipes and fixed prototype data stay intact.
"""
import argparse
import json
from pathlib import Path
import sys

import bpy

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(Path(__file__).resolve().parent))
import pcg_batch2_core_v2 as C
import pcg_batch2_houses_v2 as H
from update_pcg_batch2_middle import sha,selected_states,display_rows,PACKAGE
from integrate_pcg_batch2 import accepted_signature
from validate_building_pcg import interface_sockets,modifier_value
import build_building_pcg as B


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    previous=json.loads((ROOT/args.catalog).read_text(encoding='utf-8'))
    source=Path(bpy.data.filepath).resolve();target=(ROOT/args.output).resolve()
    if not bpy.app.background or source!=ROOT/previous['candidate'] or sha(source)!=previous['candidate_sha256']:
        raise RuntimeError('Wrong exact previous candidate')
    if target.exists() or target.parent!=PACKAGE/'reviews':raise RuntimeError('New review required')
    if sha(ROOT/previous['source'])!=previous['source_sha256'] or sha(ROOT/previous['recovery'])!=previous['source_sha256']:
        raise RuntimeError('Formal source or recovery changed')
    fixed=accepted_signature();tree=bpy.data.node_groups[previous['master']]
    groupnode=next(n for n in tree.nodes if n.type=='GROUP' and n.node_tree.get('pcg2_id',-1)==3)
    old=groupnode.node_tree
    template=next(n.inputs['Object'].default_value for n in old.nodes if n.bl_idname=='GeometryNodeObjectInfo' and n.inputs['Object'].default_value and len(n.inputs['Object'].default_value.data.materials)==len(C.KEYS))
    mats={key:template.data.materials[i] for i,key in enumerate(C.KEYS)}
    old.name='__Previous_Paired_House_V2'
    assets=bpy.data.scenes['PCG_Batch2_Recipe_Assets'];bpy.context.window.scene=assets
    collection=bpy.data.collections.new('PCG2V2_Repaired_Paired_Boundaries');assets.collection.children.link(collection)
    print('__MIDDLE_V2_REPAIR_BUILD__paired_house',flush=True)
    new=H.build_semi_detached(collection,mats);groupnode.node_tree=new
    old.use_fake_user=False
    if old.users==0:bpy.data.node_groups.remove(old)
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type=='NODES' and mod.node_group==tree:
                obj['pcg2_parameters_json']=json.dumps({name:modifier_value(mod,sock) for name,sock in interface_sockets(tree).items()})
    rec=next(r for r in previous['samples'] if r['id']==3)
    scene=bpy.data.scenes[rec['scene']];bpy.context.window.scene=scene
    obj=bpy.data.objects[rec['object']];mod=obj.modifiers['PCG Batch2']
    rec['parameters']=json.loads(obj['pcg2_parameters_json'])
    rec['representatives'],rec['scanned']=selected_states(obj,mod,tree,rec['parameters'])
    selection={r['id']:r['representatives'] for r in previous['samples']}
    for name,layer in (('PCG_Batch2_Structure_Comparison','structure'),('PCG_Batch2_Surface_Comparison','surface')):
        display=bpy.data.scenes[name];bpy.context.window.scene=display
        display_rows(display,tree,selection,layer)
    bpy.context.window.scene=bpy.data.scenes[previous['default_scene']]
    previous['structure_options']['3']=json.loads(new['pcg2_structure_options'])
    for txt in bpy.data.texts:
        if txt.name=='README_261011_PCG中层更新.txt':
            txt.clear();txt.write('固定框架；七项基本参数＋表层/中层种子。\n中层对照固定表层7，三态按真实解析类别选种；表层对照固定中层7。\n复制Live米制样例使用；固定原型保留。\n\n'+json.dumps(previous['samples'],ensure_ascii=False,indent=2))
    if accepted_signature()!=fixed or fixed!=previous['accepted_mesh_signature']:raise RuntimeError('Fixed prototypes changed')
    for path,digest in previous['protected_hashes'].items():
        if sha(ROOT/path)!=digest:raise RuntimeError('Protected asset changed')
    bpy.ops.wm.save_as_mainfile(filepath=str(target),check_existing=False)
    manifest=dict(previous,predecessor_candidate=source.relative_to(ROOT).as_posix(),predecessor_sha256=sha(source),candidate=target.relative_to(ROOT).as_posix(),candidate_sha256=sha(target))
    for folder,suffix in (('catalogs','.catalog.json'),('manifests','.build.json')):
        (PACKAGE/folder/(target.stem+suffix)).write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__MIDDLE_V2_REPAIR__'+json.dumps(dict(candidate=str(target),sha256=sha(target))),flush=True)


if __name__=='__main__':main()
