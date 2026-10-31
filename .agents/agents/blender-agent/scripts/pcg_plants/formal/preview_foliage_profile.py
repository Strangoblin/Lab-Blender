"""Read-only comparison of octa cards, increased density and artist taper."""
from pathlib import Path
import argparse
import json
import sys
import types
import bpy

HERE = Path(__file__).resolve()
sys.path.insert(0,str(HERE.parents[2]))
sys.dont_write_bytecode = True
from pcg_plants.formal.preview import Preview, inputs, objects, sha, write_index


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source, directory=Path(bpy.data.filepath),Path(args.output_dir).resolve()
    if not bpy.app.background or directory.exists(): raise ValueError('Fresh preview directory required')
    directory.mkdir(parents=True)
    identity=sha(source)
    manifest=json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string())
    preview=Preview(manifest,directory,types.SimpleNamespace(samples=24,width=900,height=1000))
    for key,row in manifest['recipes'].items():
        preview.render(key,row,key+'-octa-default')
    key,row='Handdrawn',manifest['handdrawn']
    bpy.context.window.scene=bpy.data.scenes[row['scene']]
    obs=objects(row)
    fm=obs['foliage'].modifiers[row['foliage_modifier']]
    for density in (1.,3.):
        with inputs(fm,{'Density':density}):
            preview.render(key,row,'Handdrawn-density'+str(int(density)))
    with inputs(fm,{'Density':3.}):
        preview.render(key,row,'Handdrawn-density3-side',view='side')
    row=manifest['recipes']['Mondstadt']
    bpy.context.window.scene=bpy.data.scenes[row['scene']]
    obs=objects(row)
    fm=obs['foliage'].modifiers[row['foliage_modifier']]
    with inputs(fm,{'Debug View':3}):
        preview.render('Mondstadt',row,'Octa-three-cards-mask',visible=('foliage',),view='side')
    with inputs(fm,{'Density':2.,'Debug View':2}):
        preview.render('Mondstadt',row,'Mondstadt-density2-carriers',visible=('foliage',))
    row=manifest['handdrawn']
    bpy.context.window.scene=bpy.data.scenes[row['scene']]
    preview.render('Handdrawn',row,'Radius-linear-default',visible=('surface',))
    stage=bpy.data.node_groups[manifest['radius_profile']['group']]
    profile=stage.nodes['Radius Profile']
    curve=profile.mapping.curves[0]
    curve.points.new(.5,.18).handle_type='VECTOR'
    curve.points.new(.75,.32).handle_type='VECTOR'
    profile.mapping.update(); stage.update_tag()
    preview.render('Handdrawn',row,'Radius-custom-profile',visible=('surface',))
    assert sha(source)==identity
    (directory/'manifest.json').write_text(json.dumps({'schema':'pcgp-foliage-profile-preview.v3',
        'candidate':str(source),'candidate_sha256':identity,'blend_saved':False,'status':'complete',
        'records':preview.records},indent=2),encoding='utf8')
    write_index(directory,preview.records)


if __name__=='__main__': main()
