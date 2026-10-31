"""Independently verify that measured side tails survive prototype retargeting.

Read saved Deform output only. The test fits each tail against the zero-
variation measured points by proper similarity; collapsing it onto another
prototype leader cannot pass this shape-and-scale invariant.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

SCRIPT=Path(__file__).resolve()
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parent.parent))
from blender_runtime import PROJECT_ROOT
from pcg.core.rna import parameters,assign_parameters


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate, read-only background with --disable-autoexec required')
    source=Path(bpy.data.filepath);before=hashlib.sha256(source.read_bytes()).hexdigest()
    registry=json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    prototypes=json.loads(bpy.data.texts['PGP_Prototypes.json'].as_string())
    records=[]
    for key,recipe in registry['recipes'].items():
        axes=[a for a in recipe['axes'] if float(a['growth'].get('leader_until_u',1.))<.99999]
        if not axes: continue
        scene=bpy.data.scenes[recipe['scene']];bpy.context.window.scene=scene
        obj=bpy.data.objects[recipe['object']];modifier=obj.modifiers['Growth Tree']
        original=modifier.node_group;defaults=parameters(modifier)
        tree=original.copy();out=next(n for n in tree.nodes if n.type=='GROUP_OUTPUT')
        for link in list(out.inputs['Geometry'].links): tree.links.remove(link)
        tree.links.new(tree.nodes['Deform'].outputs['Geometry'],out.inputs['Geometry'])
        modifier.node_group=tree
        def take(variation,label):
            assign_parameters(modifier,defaults,defaults=False)
            assign_parameters(modifier,{'Growth':1.,'Width Scale':1.,'Height Scale':1.,'Trunk Form':'Auto',
                'Trunk Prototype':label,'Trunk Variation':variation,'Branch Variation':0.,'Foliage Variation':0.,
                'Branch Density':1.,'Trunk Seed':7},defaults=False)
            obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
            graph=bpy.context.evaluated_depsgraph_get();graph.update();evaluated=obj.evaluated_get(graph)
            mesh=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=graph)
            try:
                co=np.empty((len(mesh.vertices),3));mesh.vertices.foreach_get('co',co.ravel())
                values={}
                for name in ('pg_axis','pcr_node','pg_sample_u'):
                    array=np.empty(len(mesh.vertices));mesh.attributes[name].data.foreach_get('value',array);values[name]=array
                return co,values
            finally: evaluated.to_mesh_clear()
        try:
            labels=prototypes['recipes'][key]['menu_labels'][1:]
            baseline,attrs=take(0.,labels[0])
            for label in labels:
                co,actual=take(1.,label)
                if not all(np.array_equal(attrs[n],actual[n]) for n in ('pg_axis','pcr_node')):
                    raise RuntimeError('Source point identities/u changed in tail diagnostic')
                for axis in axes:
                    cut=float(axis['growth']['leader_until_u'])
                    mask=(attrs['pg_axis']==int(axis['id']))&(attrs['pg_sample_u']>cut+1e-7)
                    if not np.array_equal(attrs['pg_sample_u'][mask],actual['pg_sample_u'][mask]):
                        raise RuntimeError('Measured side-tail source-u changed')
                    a,b=baseline[mask],co[mask]
                    if len(a)<3: raise RuntimeError('Insufficient measured tail samples')
                    aa,bb=a-a.mean(0),b-b.mean(0)
                    u,s,vh=np.linalg.svd(aa.T@bb)
                    determinant=float(np.linalg.det(u@vh))
                    sign=np.ones(3);sign[-1]=1. if determinant>=0. else -1.
                    rotation=(u*sign)@vh
                    scale=float(np.sum(s*sign)/max(np.sum(aa*aa),1e-12))
                    fit=aa@rotation*scale+b.mean(0)
                    residual=float(np.max(np.linalg.norm(fit-b,axis=1)))
                    if residual>float(recipe['height'])*2e-5 or not .4<scale<2.:
                        raise RuntimeError('Side tail was reshaped/collapsed '+str((key,label,axis['id'],scale,residual)))
                    records.append({'key':key,'prototype_label':label,'axis_id':axis['id'],'cut_u':cut,
                                    'tail_samples':len(a),'proper_similarity_scale':scale,
                                    'maximum_tail_shape_residual':residual,'preserved_source_side_tail':True})
        finally:
            modifier.node_group=original;assign_parameters(modifier,defaults,defaults=False)
            obj.update_tag(refresh={'OBJECT','DATA'});bpy.data.node_groups.remove(tree)
    if hashlib.sha256(source.read_bytes()).hexdigest()!=before: raise RuntimeError('Source candidate changed')
    report=(PROJECT_ROOT/args.report).resolve()
    if report.exists() or not report.is_relative_to(PROJECT_ROOT/'Data/261018-PCG-Plants/reports/prototype-random-v1'):
        raise ValueError('Fresh prototype report required')
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps({'schema':'pcg-plants.prototype-tail-diagnostic.v1','source_sha256':before,
                                  'records':records,'passed':True},indent=2),encoding='utf-8')
    print('__SIDE_TAIL_DIAGNOSTIC_PASSED__ '+str(len(records))+' measured side tails',flush=True)


if __name__=='__main__': main()
