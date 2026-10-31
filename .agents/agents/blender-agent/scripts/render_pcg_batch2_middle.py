"""Render isolated second-batch seed rows from saved candidate bytes only."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT=next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
sys.path.insert(0,str(Path(__file__).resolve().parent))
import validate_pcg_batch2 as V
from render_pcg_two_layers import render_row
from validate_pcg_variation import _geometry_hash


def mesh_for(obj,mod,probe,values):
    V.setparams(obj,mod,values);original=mod.node_group;mod.node_group=probe
    obj.update_tag();bpy.context.view_layer.update()
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    try:return bpy.data.meshes.new_from_object(ev,preserve_all_data_layers=True,depsgraph=bpy.context.evaluated_depsgraph_get())
    finally:mod.node_group=original;obj.update_tag();bpy.context.view_layer.update()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',required=True);parser.add_argument('--output-dir',required=True);parser.add_argument('--profiles',default='0,1,2,3,4,5')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source=Path(bpy.data.filepath).resolve();digest=hashlib.sha256(source.read_bytes()).hexdigest()
    catalog=json.loads((ROOT/args.catalog).read_text(encoding='utf-8'))
    if digest!=catalog['candidate_sha256']:raise RuntimeError('Wrong exact candidate')
    dest=(ROOT/args.output_dir).resolve();dest.mkdir(parents=True,exist_ok=True)
    if (dest/'views.json').exists():raise RuntimeError('New preview directory required')
    tree=bpy.data.node_groups['PCG_Building_Batch2'];probes={out:V.probe_tree(tree,out) for out in ('Geometry','Surface','Resolved State')}
    views=[];selections=[]
    for pid in (int(x) for x in args.profiles.split(',')):
        rec=next(r for r in catalog['samples'] if r['id']==pid)
        bpy.context.window.scene=bpy.data.scenes[rec['scene']];obj=bpy.data.objects[rec['object']];mod=obj.modifiers['PCG Batch2'];fixed=rec['parameters']
        rows={};seen=set();surface=[]
        for seed in (7,)+tuple(x for x in range(32) if x!=7):
            values=dict(fixed,**{'Surface Seed':seed,'Structure Seed':7})
            mesh=mesh_for(obj,mod,probes['Surface'],values)
            fingerprint=_geometry_hash(mesh);bpy.data.meshes.remove(mesh)
            if fingerprint not in seen:
                seen.add(fingerprint);surface.append(dict(seed=seed))
            if len(surface)==3:break
        if len(surface)<2:raise RuntimeError('Surface has fewer than two actual geometries '+str(pid))
        for layer,choices in (('surface',surface),('structure',rec['representatives'])):
            entries=[]
            for choice in choices:
                seed=choice['seed'];values=dict(fixed,**{'Surface Seed':seed if layer=='surface' else 7,'Structure Seed':seed if layer=='structure' else 7})
                V.setparams(obj,mod,values);state=V.capture(obj,mod,probes['Resolved State'],'Resolved State')['state']
                mesh=mesh_for(obj,mod,probes['Geometry'],values)
                lo=Vector([min(v.co[k] for v in mesh.vertices) for k in range(3)])
                hi=Vector([max(v.co[k] for v in mesh.vertices) for k in range(3)])
                entries.append(dict(seed=seed,parameters=values,resolved_state=state,mesh=mesh,low=lo,high=hi))
            rows[layer]=entries
        allentries=rows['surface']+rows['structure'];lo=Vector([min(e['low'][k] for e in allentries) for k in range(3)]);hi=Vector([max(e['high'][k] for e in allentries) for k in range(3)])
        for layer,entries in rows.items():
            render_row(pid,rec['recipe'],layer,entries,(lo,hi),dest,digest,views)
        V.setparams(obj,mod,fixed)
        selections.append(dict(id=pid,structure=rec['representatives'],surface=surface))
    if hashlib.sha256(source.read_bytes()).hexdigest()!=digest:raise RuntimeError('Read-only source changed')
    (dest/'views.json').write_text(json.dumps(dict(source=source.relative_to(ROOT).as_posix(),source_sha256=digest,views=views,selections=selections,saved_blend=False),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__MIDDLE_V2_RENDER__'+json.dumps(dict(views=len(views),source_sha256=digest)),flush=True)


if __name__=='__main__':main()
