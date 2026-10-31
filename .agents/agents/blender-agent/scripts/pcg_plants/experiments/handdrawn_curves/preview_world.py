"""Read-only world source curves / surface / transformed-host comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import bpy
from mathutils import Matrix,Euler

SCRIPT=Path(__file__).resolve()
ROOT=next(p for p in SCRIPT.parents if (p/'AGENTS.md').is_file())
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parents[3]))
from pcg_plants.preview_clusters import contact_sheet
from pcg_plants.experiments.preview_bezier_cone import style,bounds,point_camera
from pcg.core.rna import assign_parameters

BASE=ROOT/'Data/261018-PCG-Plants/experiments/handdrawn-curves-v1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',default='previews/world-levels-v1')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    output=(BASE/args.output_dir).resolve()
    if not output.is_relative_to(BASE/'previews') or output.exists():raise RuntimeError('Fresh preview directory required')
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Saved background candidate with autoexec disabled required')
    candidate=Path(bpy.data.filepath);before=sha(candidate)
    manifest=json.loads(bpy.data.texts['PCH_Manifest.json'].as_string())
    scene=bpy.data.scenes[manifest['scene']];bpy.context.window.scene=scene
    host=bpy.data.objects[manifest['object']];modifier=host.modifiers[manifest['modifier']]
    sources=[bpy.data.objects[row['sourceDefaultName']] for row in manifest['layers']]
    saved=host.matrix_world.copy();render_flags={o.name:o.hide_render for o in scene.objects}
    assign_parameters(modifier,{'Debug View':'Surface','Longitudinal Samples':65,'Radial Segments':32,'Wood Subdivision':0},defaults=False)
    for obj in scene.objects:
        if obj.type in {'MESH','CURVE','FONT'}:obj.hide_render=obj!=host
    style(scene,420);points=bounds(host,scene)
    frames={view:point_camera(scene,points,angle) for view,angle in [('front',0.),('side',90.)]}
    overlay=bpy.data.materials.new('QA_WorldSourceColor');overlay.diffuse_color=(.15,.65,.8,1.)
    originals={obj.name:obj.data for obj in sources};display_curves={}
    for obj in sources:
        obj.data=obj.data.copy();obj.data.bevel_depth=.012;obj.data.bevel_resolution=2
        obj.data.materials.clear();obj.data.materials.append(overlay)
        display_curves[obj.name]=obj.data
    transform=Matrix.Translation((5.,-3.,2.))@Euler((.3,-.4,.5)).to_matrix().to_4x4()@Matrix.Diagonal((1.8,.55,1.3,1.))
    columns=[{'key':'sources','label':'World source splines'},
             {'key':'surface','label':'Generated world surface'},
             {'key':'host-trs','label':'Host TRS changed; same world tree'}]
    rows=[('front','Front',0),('side','Side',1)]
    output.mkdir(parents=True);records=[];cells={}
    try:
        for view,label,index in rows:
            for column in columns:
                key=column['key'];host.matrix_world=transform if key=='host-trs' else saved
                host.hide_render=key=='sources'
                for obj in sources:
                    obj.data=display_curves[obj.name] if key=='sources' else originals[obj.name]
                    obj.hide_render=key!='sources'
                host.update_tag(refresh={'OBJECT','DATA'});bpy.context.view_layer.update()
                frame=frames[view];scene.camera.matrix_world=Matrix(frame['matrix_world']);scene.camera.data.ortho_scale=frame['ortho_scale']
                path=output/(view+'-'+key+'.png');scene.render.filepath=str(path)
                bpy.ops.render.render(write_still=True,scene=scene.name)
                cells[(view,key)]=path
                records.append({'view':view,'mode':key,'path':path.name,'sha256':sha(path),'host_matrix':[list(row)for row in host.matrix_world],'framing':frame})
    finally:
        host.matrix_world=saved
        for obj in sources:obj.data=originals[obj.name]
        for name,flag in render_flags.items():bpy.data.objects[name].hide_render=flag
    sheet=contact_sheet(output/'comparison.png',rows,columns,cells,420)
    if sha(candidate)!=before:raise RuntimeError('Saved candidate changed')
    page='<!doctype html><meta charset="utf-8"><title>Three world curve layers</title><style>body{background:#222;color:#eee;font:15px sans-serif;margin:20px}img{max-width:100%}</style><h1>Three world curve layers</h1><p>Columns: actual source splines (thin cyan), generated wood, same generated wood after host translation/rotation/nonuniform scale. Rows: front/side. Same camera per view. Each source object can contain arbitrary open splines. No template replication, angle placement or root snapping. Workbench Standard sRGB, 8-bit RGB; independent capped joints.</p><a href="comparison.png"><img src="comparison.png"></a>'
    (output/'index.html').write_text(page,encoding='utf8')
    (output/'receipt.json').write_text(json.dumps({'schema':'pcg-plants.world-layers-preview.v1','candidate':str(candidate),'candidate_sha256':before,'reader_sha256':sha(SCRIPT),'records':records,'sheet':sheet,'visual_status':'pending actual observation'},ensure_ascii=False,indent=2),encoding='utf8')
    print('WORLD_PREVIEW',str(output/'index.html'),flush=True)

if __name__=='__main__':main()
