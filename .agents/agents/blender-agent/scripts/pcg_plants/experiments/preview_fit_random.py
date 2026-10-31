"""Three bounded, read-only 8-bit comparison boards for fit/random inspection."""
from __future__ import annotations
import argparse
import html
import json
from pathlib import Path
import sys
import bpy
from mathutils import Matrix

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if (p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[2]))
from pcg.core.rna import assign_parameters,parameters
from pcg_plants.preview_clusters import contact_sheet
from pcg_plants.experiments.preview_bezier_cone import style,bounds,point_camera,sha
from pcg_plants.experiments.validate_bezier_cone import ExperimentProbe
from pcg_plants.experiments.validate_fit_random import BASE,SEEDS
from pcg_plants.validate_reverse import record_mesh

DIRECTORY=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'


def root_bounds(probe,scene,root_id):
    bpy.context.window.scene=scene;probe.obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get();graph.update();obj=probe.obj.evaluated_get(graph);mesh=obj.to_mesh()
    try:
        record=record_mesh(mesh);own=record['attrs']['pgx_axis'];u=record['attrs']['pgx_u']
        return [obj.matrix_world@v.co for i,v in enumerate(mesh.vertices) if own[i]==root_id and u[i]<=.65]
    finally:obj.to_mesh_clear()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',default='previews/fit-random-v1/generated')
    parser.add_argument('--size',type=int,default=320)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved candidate and --disable-autoexec background required')
    output=(DIRECTORY/args.output_dir).resolve()
    if output.exists() or not output.is_relative_to(DIRECTORY/'previews') or not 128<=args.size<=360:
        raise ValueError('Fresh experiment preview path and 128..360 tile size required')
    output.mkdir(parents=True)
    candidate=Path(bpy.data.filepath).resolve();initial_sha=sha(candidate)
    meta=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string())
    recipes=meta['recipes'];probes={};scenes={};framings={}
    for key,recipe in recipes.items():
        scenes[key]=bpy.data.scenes[recipe['scene']]
        probes[key]=ExperimentProbe(bpy.data.objects[recipe['live_object']],recipe['modifier'])
    board_specs=[]
    fit_columns=[{'key':'source','label':'Saved source polyline'}, {'key':'asset','label':'Asset cubic fit / no random'},
                 {'key':'measured','label':'First compatible measured fit / no random; Ginkgo asset fallback'}]
    fit_rows=[];fit_states={}
    for index,(key,recipe) in enumerate(recipes.items()):
        fit_rows.append((key,key,index))
        fit_states[(key,'source')]=(key,dict(BASE,**{'Curve Mode':'Measured Polyline'}))
        fit_states[(key,'asset')]=(key,dict(BASE))
        labels=recipe['trunk_prototype_labels']
        fit_states[(key,'measured')]=(key,dict(BASE,**{'Trunk Prototype':labels[1] if len(labels)>1 else labels[0]}))
    board_specs.append(('source-fit',fit_rows,fit_columns,fit_states))
    columns=[{'key':str(seed),'label':'Seed '+str(seed)} for seed in SEEDS]
    control_rows=[];control_states={};view_for={}
    for view in ('front','side'):
        for key in ('Mondstadt','Fontaine_Pine'):
            row=key+'-'+view;view_for[row]=view
            control_rows.append((row,key+' / control .5 / '+view,len(control_rows)))
            for seed in SEEDS:
                control_states[(row,str(seed))]=(key,dict(BASE,**{'Control Variation':.5,'Control Seed':seed}))
    board_specs.append(('control-seeds',control_rows,columns,control_states))
    surface_rows=[];surface_states={}
    for layer in ('surface','combined'):
        for key in ('Mondstadt','Fontaine_Pine'):
            row=layer+'-'+key
            surface_rows.append((row,key+' / surface .8'+(' root close-up' if layer=='surface' else ' + control .5'),len(surface_rows)))
            for seed in SEEDS:
                surface_states[(row,str(seed))]=(key,dict(BASE,**{'Surface Variation':.8,'Surface Seed':seed,
                    'Control Variation':.5 if layer=='combined' else 0.,'Control Seed':seed}))
    board_specs.append(('surface-combined-seeds',surface_rows,columns,surface_states))
    # One framing per asset covers every state on every board, so seed or fit
    # changes cannot be hidden by refitting a camera to the individual specimen.
    all_states={key:[] for key in recipes}
    for _,_,_,states in board_specs:
        for key,state in states.values():all_states[key].append(state)
    for key in recipes:
        probe,scene=probes[key],scenes[key]
        bpy.context.window.scene=scene;style(scene,args.size)
        for obj in scene.objects:
            if obj.type in {'MESH','FONT'}:obj.hide_render=obj!=probe.obj
        points=[];root_points=[]
        root_id=next(int(axis['id']) for axis in recipes[key]['axes'] if int(axis['parent'])<0)
        for state in all_states[key]:
            assign_parameters(probe.modifier,probe.defaults,defaults=False)
            assign_parameters(probe.modifier,state,defaults=False)
            points.extend(bounds(probe.obj,scene))
            root_points.extend(root_bounds(probe,scene,root_id))
        framings[key+'-front']=point_camera(scene,points,0.)
        framings[key+'-side']=point_camera(scene,points,90.)
        framings[key+'-root']=point_camera(scene,root_points,0.)
    records=[];sheets={};sections=[]
    for board,rows,columns,states in board_specs:
        cells={}
        sections.append('<h2>'+html.escape(board)+'</h2><table><tr><th>Asset / layer</th>'+''.join('<th>'+html.escape(c['label'])+'</th>'for c in columns)+'</tr>')
        for row in rows:
            sections.append('<tr><th>'+html.escape(row[1])+'</th>')
            for column in columns:
                key,state=states[(row[0],column['key'])]
                probe,scene=probes[key],scenes[key]
                bpy.context.window.scene=scene
                framing_key=key+('-root' if row[0].startswith('surface-') else '-'+view_for.get(row[0],'front'))
                framing=framings[framing_key]
                scene.camera.matrix_world=Matrix(framing['matrix_world']);scene.camera.data.ortho_scale=framing['ortho_scale']
                assign_parameters(probe.modifier,probe.defaults,defaults=False)
                assign_parameters(probe.modifier,state,defaults=False)
                probe.obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
                path=output/(board+'-'+row[0]+'-'+column['key']+'.png')
                scene.render.filepath=str(path)
                bpy.ops.render.render(write_still=True,scene=scene.name)
                cells[(row[0],column['key'])]=path
                records.append({'board':board,'row':row[1],'column':column['label'],'asset':key,
                    'parameters':parameters(probe.modifier),'path':path.name,'sha256':sha(path),'framing':framing,'framing_scope':framing_key})
                sections.append('<td><a href="'+path.name+'"><img src="'+path.name+'"></a></td>')
            sections.append('</tr>')
        sections.append('</table>')
        sheet=contact_sheet(output/(board+'.png'),rows,columns,cells,args.size)
        if max(sheet['dimensions'])>1536:raise RuntimeError('Preview board exceeds 1536px')
        sheets[board]=sheet
    for probe in probes.values():assign_parameters(probe.modifier,probe.defaults,defaults=False)
    if sha(candidate)!=initial_sha:raise RuntimeError('Preview modified saved blend')
    text='<!doctype html><meta charset="utf-8"><title>Fitted cubic / random layers</title><style>body{background:#222;color:#eee;font:14px sans-serif;margin:20px}table{border-collapse:collapse}td,th{border:1px solid #555;padding:4px}img{width:300px}</style><h1>Fit and two independent random layers</h1><p>Uniform diagnostic wood; every render uses 65 longitudinal rings and 32 radial segments. One fixed camera per asset covers all states. Source = saved asset polyline; fitted cubic is a bounded approximation. Measured means three Scots pine or three oak stem prototypes, a small sample rather than species probabilities. Ginkgo has only the asset fallback. Control random changes handles; surface random changes radius only. Branch intersections remain separate capped tubes. Workbench Standard sRGB, 8-bit RGB, no textures, cavity or shadows.</p>'+''.join(sections)
    (output/'index.html').write_text(text,encoding='utf8')
    receipt={'schema':'pcg-plants.fit-random-preview.v1','candidate':str(candidate.relative_to(ROOT)).replace('\\','/'),
        'candidate_sha256':initial_sha,'reader_sha256':sha(SCRIPT),'records':records,'sheets':sheets,
        'sampling':'65 longitudinal x 32 radial for every temporary render; saved parameters untouched on disk',
        'image_format':'8-bit RGB PNG, Standard sRGB, longest board edge <=1536',
        'visual_status':'pending actual observation'}
    (output/'receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8')
    print('FIT_PREVIEW '+str(output/'index.html'),flush=True)


if __name__=='__main__':main()
