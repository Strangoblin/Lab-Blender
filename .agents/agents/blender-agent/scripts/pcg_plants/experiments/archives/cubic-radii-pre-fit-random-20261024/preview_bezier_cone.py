"""Read-only, fixed-camera diagnostic clay renders of the isolated experiment."""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Vector

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if (p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[2]))
from pcg_plants.preview_clusters import contact_sheet

BASE=ROOT/'Data/261018-PCG-Plants/experiments/bezier-cone-v1'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bounds(obj,scene):
    bpy.context.window.scene=scene;obj.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
    dep=bpy.context.evaluated_depsgraph_get();dep.update();ev=obj.evaluated_get(dep);mesh=ev.to_mesh()
    try:return [ev.matrix_world@v.co for v in mesh.vertices]
    finally:ev.to_mesh_clear()


def style(scene,size):
    scene.render.engine='BLENDER_WORKBENCH'
    scene.render.resolution_x=size;scene.render.resolution_y=size;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.render.image_settings.color_depth='8'
    scene.render.film_transparent=False
    scene.display.shading.light='STUDIO';scene.display.shading.studio_light='paint.sl'
    scene.display.shading.color_type='MATERIAL';scene.display.shading.show_cavity=False
    scene.display.shading.show_shadows=False;scene.display.shading.show_specular_highlight=True
    scene.display.shading.background_type='WORLD';scene.world.color=(.075,.075,.075)
    scene.view_settings.view_transform='Standard';scene.view_settings.exposure=0.;scene.view_settings.gamma=1.


def point_camera(scene,points,azimuth):
    az=math.radians(azimuth);back=Vector((math.sin(az),-math.cos(az),.035)).normalized()
    rotation=(-back).to_track_quat('-Z','Y');right=rotation@Vector((1,0,0));up=rotation@Vector((0,1,0))
    limits=[(min(p.dot(v)for p in points),max(p.dot(v)for p in points))for v in(right,up,back)]
    target=sum((v*((lo+hi)*.5)for v,(lo,hi)in zip((right,up,back),limits)),Vector())
    camera=scene.camera;camera.data.type='ORTHO';camera.data.sensor_fit='HORIZONTAL';camera.data.ortho_scale=max(hi-lo for lo,hi in limits[:2])*1.15
    camera.location=target+back*20;camera.rotation_euler=rotation.to_euler();camera.data.clip_end=100
    bpy.context.view_layer.update()
    return {'matrix_world':[list(row)for row in camera.matrix_world],'ortho_scale':camera.data.ortho_scale,'projected_bounds':limits}


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output-dir',default='previews/cubic-radii-v3');parser.add_argument('--size',type=int,default=320)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]if '--'in sys.argv else [])
    output=(BASE/args.output_dir).resolve()
    if not output.is_relative_to(BASE/'previews')or output.exists()or not 128<=args.size<=512:raise ValueError('Fresh bounded experiment preview path and size required')
    if not bpy.app.background or not bpy.data.filepath:raise RuntimeError('Saved experiment in background required')
    output.mkdir(parents=True);candidate=Path(bpy.data.filepath);before=sha(candidate)
    manifest=json.loads(bpy.data.texts['PCE_Experiment.json'].as_string());records=[];sheets={}
    rows=[(key,key,i)for i,key in enumerate(manifest['recipes'])]
    columns=[{'key':str(row['column']),'label':row['label']}for row in next(iter(manifest['recipes'].values()))['comparison']]
    for view,angle in (('front',0.),('side',90.)):
        cells={}
        for key,recipe in manifest['recipes'].items():
            scene=bpy.data.scenes[recipe['comparison_scene']];bpy.context.window.scene=scene;style(scene,args.size)
            objects=[bpy.data.objects[row['object']]for row in recipe['comparison']]
            for obj in list(scene.objects):
                if obj.type in {'MESH','FONT'}:obj.hide_render=True
            for obj in objects:obj.location=(0,0,0)
            points=[]
            for obj in objects:points.extend(bounds(obj,scene))
            framing=point_camera(scene,points,angle)
            for column,obj in zip(recipe['comparison'],objects):
                obj.hide_render=False
                file=output/(key+'-'+view+'-'+str(column['column'])+'.png');scene.render.filepath=str(file)
                bpy.ops.render.render(write_still=True,scene=scene.name)
                obj.hide_render=True;cells[(key,str(column['column']))]=file
                records.append({'asset':key,'view':view,'column':column['column'],'object':obj.name,'path':file.name,'sha256':sha(file),'framing':framing})
        sheets[view]=contact_sheet(output/(view+'-comparison.png'),rows,columns,cells,args.size)
    # The saved single-axis scene remains a directly comparable four-column image.
    scene=bpy.data.scenes[manifest['bench']['scene']];bpy.context.window.scene=scene;style(scene,args.size)
    scene.render.resolution_x=1536;scene.render.resolution_y=864
    file=output/'single-axis-bench.png';scene.render.filepath=str(file)
    bpy.ops.render.render(write_still=True,scene=scene.name)
    records.append({'scene':scene.name,'path':file.name,'sha256':sha(file)})
    sections=[]
    for view in ('front','side'):
        sections.append('<h2>'+view+'</h2><table><tr><th>Asset</th>'+''.join('<th>'+html.escape(c['label'])+'</th>'for c in columns)+'</tr>')
        for key in manifest['recipes']:
            sections.append('<tr><th>'+key+'</th>'+''.join('<td><a href="'+key+'-'+view+'-'+c['key']+'.png"><img src="'+key+'-'+view+'-'+c['key']+'.png"></a></td>'for c in columns)+'</tr>')
        sections.append('</table>')
    page='<!doctype html><meta charset="utf-8"><title>Cubic Bezier / parent-radius experiment</title><style>body{background:#222;color:#eee;font:14px sans-serif;margin:20px}table{border-collapse:collapse}td,th{border:1px solid #555;padding:4px}img{width:280px}th{max-width:280px}</style><h1>Deterministic cubic wood experiment</h1><p>Columns: accepted user v2 quadratic baseline; cubic S=0 + linear radius with parent limit; cubic S=.08 + measured radius with parent limit; cubic S=.08 + linear radius with parent limit. All comparison columns use fixed 65 rings x 32 radial segments, including the temporary accepted-v2 static baseline; Live Mondstadt preserves the saved user 6 x 8 settings. Workbench studio clay, no texture, bump, cavity or shadows. Each asset/view uses identical camera and scale across all columns. Every child root is constrained against its final parent attachment radius. Tips are nonzero truncated cones. Branch joins are separate capped tubes.</p>'+''.join(sections)+'<h2>Single axis: pure cubic S=0 / .08, subdivision 0 / 1 (fixed 65 × 32)</h2><a href="single-axis-bench.png"><img style="width:min(100%,1536px)"src="single-axis-bench.png"></a>'
    (output/'index.html').write_text(page,encoding='utf-8')
    if sha(candidate)!=before:raise RuntimeError('Preview mutated saved candidate')
    (output/'receipt.json').write_text(json.dumps({'schema':'pcg-plants.bezier-cone-preview.v2','revision':'cubic-radii-v3','candidate':str(candidate.relative_to(ROOT)).replace('\\','/'),'candidate_sha256':before,'script_sha256':sha(SCRIPT),'render_style':'8-bit RGB Standard sRGB, Workbench paint studio, uniform material, no bump/cavity/shadows','records':records,'sheets':sheets,'visual_status':'pending observation'},ensure_ascii=False,indent=2),encoding='utf-8')
    print('__EXPERIMENT_PREVIEW__',str(output/'index.html'),flush=True)


if __name__=='__main__':main()
