"""RAM-only surface sampling experiment and original leaf-distribution baseline."""
from pathlib import Path
import argparse
import json
import sys

import bpy
import numpy as np
from mathutils import Matrix,Vector

HERE=Path(__file__).resolve()
sys.path.insert(0,str(HERE.parents[2]));sys.dont_write_bytecode=True
from pcg_plants.formal.fit_metrics import measure_pair
from pcg_plants.formal.preview import inputs,sha,plain
from pcg_plants.formal.qa_helpers import parameters,update
from pcg_plants.compare_reverse import evaluated_mesh,silhouette_metrics,opacity_image,foliage_corner_equivalence


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--report',required=True)
    parser.add_argument('--overlays',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    path,report,overlays=Path(bpy.data.filepath),Path(args.report).resolve(),Path(args.overlays).resolve()
    if not bpy.app.background or report.exists() or overlays.exists():raise ValueError('Fresh outputs required')
    identity=sha(path);overlays.mkdir(parents=True)
    manifest=json.loads(bpy.data.texts['PCGP_Manifest.json'].as_string());result={}
    for key,row in manifest['recipes'].items():
        bpy.context.window.scene=bpy.data.scenes[row['scene']]
        pair=manifest['comparisons'][key]
        wood,leaf=(bpy.data.objects[row[r+'_object']] for r in ('surface','foliage'))
        rw,rl=(bpy.data.objects[pair[r+'_object']] for r in ('wood','foliage'))
        curve=bpy.data.objects[row['curve_object']]
        cm,sm=curve.modifiers[row['curve_modifier']],wood.modifiers[row['surface_modifier']]
        fm=leaf.modifiers[row['foliage_modifier']]
        update(curve,wood,leaf,rw,rl)
        baseline=measure_pair(wood,leaf,rw,rl,pair['placement_delta'])
        baseline['external_state']={'program_case':key,'candidate_sha256':identity,'original_sha256':pair['source_sha256'],
            'parameters':{r:plain(parameters(m)) for r,m in (('curve',cm),('surface',sm),('foliage',fm))}}
        unplace=Matrix.Translation(-Vector(pair['placement_delta']))
        rwmesh=evaluated_mesh(rw,unplace@rw.matrix_world)
        rlmesh=evaluated_mesh(rl,unplace@rl.matrix_world)
        wmesh=evaluated_mesh(wood,wood.matrix_world);lmesh=evaluated_mesh(leaf,leaf.matrix_world)
        prototypes=parameters(fm)['Prototypes']
        proto=next(o for o in prototypes.all_objects if o.type=='MESH')
        mask=opacity_image(bpy.data.images[proto['pcgp_atlas']])
        image_dir=overlays/key;image_dir.mkdir()
        silhouettes=silhouette_metrics(rwmesh,rlmesh,wmesh,lmesh,mask,size=192,output_dir=image_dir)
        corners=foliage_corner_equivalence(rlmesh,lmesh,coordinate_tolerance=2e-5)
        variants={}
        for label,cv,sv in (('curve12_surface4',12,4),('curve4_surface12',4,12),('curve12_surface12',12,12)):
            with inputs(cm,{'Curve Segments per Unit':cv}),inputs(sm,{'Curve Segments':sv}):
                update(curve,wood,leaf)
                value=measure_pair(wood,leaf,rw,rl,pair['placement_delta'])
                variants[label]={'parameters':{'curve_segments_per_unit':cv,'surface_segments_per_unit':sv},
                    'wood':value['wood'],'leaf':value['leaf'],
                    'topology_and_vertexcount':value['topology_and_vertexcount']}
        update(curve,wood,leaf)
        result[key]={'baseline':baseline,'silhouettes':silhouettes,'foliage_corner_equivalence':corners,
            'sampling_study':variants}
        print(json.dumps({'case':key,'wood_mean_iou':silhouettes['mean_wood_iou'],
            'leaf_mean_iou':silhouettes['mean_foliage_iou'],'leaf_corners_equal':corners['equivalent_within_tolerance']}),flush=True)
    assert sha(path)==identity
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps({'schema':'pcgp-original-fitting-baseline.v5','candidate':str(path),'candidate_sha256':identity,
        'cases':result,'blend_saved':False,'profile_changes_published':False,
        'sampling_experiment':'RAM only; current saved parameters preserved',
        'limits':['Surface samples are finite; neither Hausdorff nor artistic approval.',
                  '192px B-mask silhouettes are finite raster observations; normals/shading are not measured.',
                  'Sampling experiments change approximation only; no new shape model or fork fusion is claimed.']},indent=2),encoding='utf8')


if __name__=='__main__':main()
