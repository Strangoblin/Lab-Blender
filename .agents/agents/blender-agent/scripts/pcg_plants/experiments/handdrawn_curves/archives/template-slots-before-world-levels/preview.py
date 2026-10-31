"""Read-only, fixed-camera native-curve editing comparison board."""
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
sys.path.insert(0,str(SCRIPT.parents[3]))
from pcg.core.rna import assign_parameters,parameters,interface_sockets
from pcg_plants.preview_clusters import contact_sheet
from pcg_plants.experiments.preview_bezier_cone import style,bounds,point_camera,sha

BASE=ROOT/'Data/261018-PCG-Plants/experiments/handdrawn-curves-v1'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',default='previews/live-edit-v1')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    output=(BASE/args.output_dir).resolve()
    if (output.exists() and any(output.iterdir())) or not output.is_relative_to(BASE/'previews'):
        raise ValueError('Fresh bounded preview directory required')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved background candidate with disabled autoexec required')
    candidate=Path(bpy.data.filepath).resolve();before=sha(candidate)
    manifest=json.loads(bpy.data.texts['PCH_Manifest.json'].as_string())
    scene=bpy.data.scenes[manifest['scene']];bpy.context.window.scene=scene
    obj=bpy.data.objects[manifest['object']];modifier=obj.modifiers[manifest['modifier']]
    defaults=parameters(modifier)
    ids={'NodeSocketObject':bpy.data.objects,'NodeSocketMaterial':bpy.data.materials}
    for name,socket in interface_sockets(modifier.node_group).items():
        if socket.socket_type in ids and isinstance(defaults[name],dict):
            defaults[name]=ids[socket.socket_type][defaults[name]['datablock']]
    swap=bpy.data.objects[manifest['swapSourceName']]
    variants=[('default','Authored templates',{}),
              ('template-swap','POLY template swap',{'Branch Curve':swap}),
              ('attachment','Branch 1 U=.68 / angle=100',{'Branch 1 U':.68,'Branch 1 Angle':100.})]
    style(scene,420)
    for other in scene.objects:
        if other.type in {'MESH','CURVE','FONT'}:other.hide_render=other!=obj
    if scene.camera is None:
        data=bpy.data.cameras.new('QA_PreviewCamera')
        camera=bpy.data.objects.new(data.name,data);scene.collection.objects.link(camera);scene.camera=camera
    output.mkdir(parents=True,exist_ok=True)
    all_points=[]
    for key,label,state in variants:
        assign_parameters(modifier,defaults,defaults=False)
        assign_parameters(modifier,dict(state,**{'Debug View':'Surface'}),defaults=False)
        all_points.extend(bounds(obj,scene))
    frames={view:point_camera(scene,all_points,angle) for view,angle in [('front',0.),('side',90.)]}
    cells={};records=[];rows=[('front','Front',0),('side','Side',1)]
    columns=[{'key':key,'label':label} for key,label,state in variants]
    for view,label,index in rows:
        for key,title,state in variants:
            assign_parameters(modifier,defaults,defaults=False)
            assign_parameters(modifier,dict(state,**{'Debug View':'Surface'}),defaults=False)
            obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
            frame=frames[view];scene.camera.matrix_world=Matrix(frame['matrix_world'])
            scene.camera.data.ortho_scale=frame['ortho_scale']
            path=output/(view+'-'+key+'.png');scene.render.filepath=str(path)
            bpy.ops.render.render(write_still=True,scene=scene.name)
            cells[(view,key)]=path
            records.append({'view':view,'state':key,'parameters':parameters(modifier),'path':path.name,'sha256':sha(path),'framing':frame})
    sheet=contact_sheet(output/'comparison.png',rows,columns,cells,420)
    assign_parameters(modifier,defaults,defaults=False)
    if sha(candidate)!=before:raise RuntimeError('Preview modified candidate on disk')
    page='<!doctype html><meta charset="utf-8"><title>Handdrawn curve tree</title><style>body{background:#222;color:#eee;font:15px sans-serif;margin:20px}img{max-width:100%}table{border-collapse:collapse}td,th{border:1px solid #555;padding:5px}</style><h1>Handdrawn source curves / live native GN</h1><p>Columns: authored Bezier templates; shared template swapped to POLY; first branch attachment/angle changed. Rows: front and side. One fixed framing per view across all states. Uniform wood, 65 x 32, Workbench Standard sRGB, 8-bit RGB. Independent capped joints; no leaves.</p><a href="comparison.png"><img src="comparison.png"></a><table><tr><th>View</th>'+''.join('<th>'+html.escape(c['label'])+'</th>' for c in columns)+'</tr>'
    for view,label,index in rows:
        page+='<tr><th>'+label+'</th>'+''.join('<td><a href="'+view+'-'+c['key']+'.png">'+c['key']+'</a></td>' for c in columns)+'</tr>'
    page+='</table>'
    (output/'index.html').write_text(page,encoding='utf8')
    (output/'receipt.json').write_text(json.dumps({'schema':'pcg-plants.handdrawn-preview.v1','candidate':str(candidate),'candidate_sha256':before,'script_sha256':sha(SCRIPT),'records':records,'sheet':sheet,'visual_status':'pending actual observation'},ensure_ascii=False,indent=2),encoding='utf8')
    print('HANDDRAWN_PREVIEW',str(output/'index.html'),flush=True)


if __name__=='__main__':main()
