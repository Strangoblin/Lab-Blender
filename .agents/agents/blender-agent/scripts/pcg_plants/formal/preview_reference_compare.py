"""True raw original / PCG pairs with one shared view and optional clay wood."""
import argparse
import html
import json
from pathlib import Path
import sys
import bpy

HERE=Path(__file__).resolve()
sys.path.insert(0,str(HERE.parents[2]));sys.dont_write_bytecode=True
from pcg_plants.formal.preview import configure,sha


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    path,directory=Path(bpy.data.filepath),Path(args.output_dir).resolve()
    if not bpy.app.background or directory.exists():raise ValueError('Fresh preview directory required')
    directory.mkdir(parents=True);identity=sha(path)
    manifest=json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string());records=[]
    clay=bpy.data.materials.new('RAM_Comparison_Clay');clay.use_nodes=True
    bsdf=clay.node_tree.nodes.get('Principled BSDF');bsdf.inputs['Base Color'].default_value=(.42,.27,.15,1.)
    bsdf.inputs['Roughness'].default_value=.85
    for key,row in manifest['recipes'].items():
        scene=bpy.data.scenes[row['scene']];bpy.context.window.scene=scene
        configure(scene,32,1440,960)
        pair=manifest['comparisons'][key]
        leaves=[bpy.data.objects[row['foliage_object']],bpy.data.objects[pair['foliage_object']]]
        for mode in ('native-pair','wood-clay-pair'):
            hidden=[o.hide_render for o in leaves]
            before=bpy.context.view_layer.material_override
            try:
                if mode=='wood-clay-pair':
                    for obj in leaves:obj.hide_render=True
                    bpy.context.view_layer.material_override=clay
                bpy.context.view_layer.update()
                output=directory/(key+'-'+mode+'.png');scene.render.filepath=str(output)
                bpy.ops.render.render(write_still=True)
                records.append({'case':key,'mode':mode,'file':output.name,'sha256':sha(output),
                    'left':'current PCG','right':'genuine raw original RARA assets','frame':scene.frame_current,
                    'same_scale_orientation':True,'source_sha256':pair['source_sha256'],'pixels':[1440,960],
                    'colour_depth':'8','camera':scene.camera.name})
                print(json.dumps({'image':output.name}),flush=True)
            finally:
                for obj,flag in zip(leaves,hidden):obj.hide_render=flag
                bpy.context.view_layer.material_override=before
    assert sha(path)==identity
    (directory/'manifest.json').write_text(json.dumps({'schema':'pcgp-true-reference-comparison-preview.v5',
        'candidate':str(path),'candidate_sha256':identity,'records':records,'blend_saved':False,
        'limits':['Original native materials are retained under Blender 5.2 conversion; no Blender4.1 pixel equivalence claim.',
                  'Clay view uses only a disposable scene material override; original material assets are not changed.']},indent=2),encoding='utf8')
    cards=''.join('<figure><figcaption>'+html.escape(r['case']+' / '+r['mode'])+'</figcaption><img src="'+r['file']+'"></figure>' for r in records)
    (directory/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>PCG / Genuine original</title>'
        '<style>body{background:#20272d;color:#eee;font:16px system-ui;margin:24px}main{display:grid;grid-template-columns:1fr;gap:20px}figure{margin:0}img{max-width:100%}</style>'
        '<h1>PCG left / Genuine original right</h1><p>Same scale and orientation; shared measured-root alignment. '
        'Native materials and clay wood views. Handdrawn is unchanged.</p><main>'+cards+'</main>',encoding='utf8')


if __name__=='__main__':main()
