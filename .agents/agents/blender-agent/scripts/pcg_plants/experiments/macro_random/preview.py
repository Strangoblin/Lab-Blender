"""Read-only, fixed-camera three-seed macro boards for four saved trees."""
from __future__ import annotations
import argparse
import html
import json
from pathlib import Path
import sys

import bpy
from mathutils import Matrix

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if(p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[3]))
from pcg.core.rna import assign_parameters,parameters
from pcg_plants.experiments.validate_bezier_cone import ExperimentProbe
from pcg_plants.experiments.preview_bezier_cone import style,bounds,point_camera,sha
from pcg_plants.preview_clusters import contact_sheet
from pcg_plants.experiments.macro_random.validate import BASE,SEEDS

DIRECTORY=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',default='previews/macro-handdrawn-v1/macro');parser.add_argument('--size',type=int,default=320)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:raise RuntimeError('Saved candidate + --disable-autoexec required')
    output=(DIRECTORY/args.output_dir).resolve()
    if output.exists()or not output.is_relative_to(DIRECTORY/'previews')or not 128<=args.size<=360:raise ValueError('Fresh bounded preview directory required')
    candidate=Path(bpy.data.filepath).resolve();before=sha(candidate);output.mkdir(parents=True)
    meta=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());rows=[(key,key,index)for index,key in enumerate(meta['recipes'])]
    columns=[{'key':str(seed),'label':'Macro Seed '+str(seed)+' / Variation .8'}for seed in SEEDS]
    records=[];sheets={};sections=[];probes={};scenes={};framing={}
    for key,recipe in meta['recipes'].items():
        scene=bpy.data.scenes[recipe['scene']];scenes[key]=scene;bpy.context.window.scene=scene;style(scene,args.size)
        probe=ExperimentProbe(bpy.data.objects[recipe['live_object']],recipe['modifier']);probes[key]=probe
        for obj in scene.objects:
            if obj.type in{'MESH','FONT'}:obj.hide_render=obj!=probe.obj
        points=[]
        for seed in SEEDS:
            assign_parameters(probe.modifier,probe.defaults,defaults=False)
            assign_parameters(probe.modifier,dict(BASE,**{'Macro Variation':.8,'Macro Seed':seed,'Control Variation':0.,'Surface Variation':0.}),defaults=False)
            points.extend(bounds(probe.obj,scene))
        for view,azimuth in(('front',0.),('side',90.)):framing[key+'-'+view]=point_camera(scene,points,azimuth)
    for view in('front','side'):
        cells={};sections.append('<h2>'+view+'</h2><table><tr><th>Asset</th>'+''.join('<th>'+html.escape(c['label'])+'</th>'for c in columns)+'</tr>')
        for row in rows:
            key=row[0];scene=scenes[key];probe=probes[key];bpy.context.window.scene=scene
            frame=framing[key+'-'+view];scene.camera.matrix_world=Matrix(frame['matrix_world']);scene.camera.data.ortho_scale=frame['ortho_scale']
            sections.append('<tr><th>'+key+'</th>')
            for seed in SEEDS:
                state=dict(BASE,**{'Macro Variation':.8,'Macro Seed':seed,'Control Variation':0.,'Surface Variation':0.})
                assign_parameters(probe.modifier,probe.defaults,defaults=False);assign_parameters(probe.modifier,state,defaults=False)
                probe.obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
                path=output/(key+'-'+view+'-seed'+str(seed)+'.png');scene.render.filepath=str(path);bpy.ops.render.render(write_still=True,scene=scene.name)
                cells[(key,str(seed))]=path
                records.append({'asset':key,'view':view,'seed':seed,'path':path.name,'sha256':sha(path),'parameters':parameters(probe.modifier),'framing':frame})
                sections.append('<td><a href="'+path.name+'"><img src="'+path.name+'"></a></td>')
            sections.append('</tr>')
        sections.append('</table>');sheet=contact_sheet(output/(view+'-macro-seeds.png'),rows,columns,cells,args.size)
        if max(sheet['dimensions'])>1536:raise RuntimeError('Board exceeds visual input bound')
        sheets[view]=sheet
    for probe in probes.values():assign_parameters(probe.modifier,probe.defaults,defaults=False)
    if sha(candidate)!=before:raise RuntimeError('Read-only macro preview changed saved candidate')
    page='<!doctype html><meta charset="utf-8"><title>Macro tree seeds</title><style>body{background:#222;color:#eee;font:14px sans-serif}table{border-collapse:collapse}th,td{border:1px solid #555;padding:4px}img{width:300px}</style><h1>Macro leader seed comparison</h1><p>Four named asset structures; three whole-tree macro seeds, Variation=.8. Local control and surface random are zero. Every render uses temporary65 longitudinal rings /32 radial segments; saved Live sampling is untouched. One fixed front/side camera per asset covers all seeds. Uniform diagnostic clay, 8-bit RGB Standard sRGB, no bump, cavity or shadows. Existing branch capacity and separate capped tube joins remain.</p>'+''.join(sections)
    (output/'index.html').write_text(page,encoding='utf-8')
    (output/'receipt.json').write_text(json.dumps({'schema':'pcg-plants.macro-preview.v1','candidate':candidate.relative_to(ROOT).as_posix(),'candidate_sha256':before,
        'reader_sha256':sha(SCRIPT),'records':records,'sheets':sheets,'sampling':'Temporary65/32, saved Live sampling retained',
        'visual_status':'pending actual observation'},ensure_ascii=False,indent=2),encoding='utf-8')
    print('MACRO_PREVIEW',str(output/'index.html'),flush=True)


if __name__=='__main__':main()
