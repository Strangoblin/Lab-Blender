"""Frame the saved classified overview in the editor; write a new candidate."""
import argparse
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
import pcg_type_style as C
from compact_pcg_parameters import preservation_signature


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--catalog',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:]);record=C.read(C.ROOT/args.catalog)
    source=Path(bpy.data.filepath).resolve();target=C.ROOT/args.output
    if not bpy.app.background or C.sha(source)!=record['candidate_sha256'] or target.exists() or target.parent!=C.PACKAGE/'reviews':raise RuntimeError('Exact candidate and fresh review required')
    scene=bpy.data.scenes[record['default_scene']];bpy.context.window.scene=scene
    models=[o for o in scene.objects if o.get('pcg_catalog_recipe_id') is not None]
    points=[o.matrix_world@Vector(corner) for o in models for corner in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box]
    center=Vector([(min(p[k] for p in points)+max(p[k] for p in points))/2 for k in range(3)])
    distance=scene.camera.data.ortho_scale*1.2
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active;space.region_3d.view_location=center;space.region_3d.view_distance=distance
                space.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion();space.region_3d.view_perspective='ORTHO'
                space.shading.type='MATERIAL'
            elif area.type=='NODE_EDITOR' and area.spaces.active.tree_type=='GeometryNodeTree':area.spaces.active.pin=False
    for obj in scene.objects:obj.select_set(False)
    chosen=next(o for o in models if o['pcg_catalog_recipe_id']==0);chosen.select_set(True);bpy.context.view_layer.objects.active=chosen
    if preservation_signature(record['preserved_names'])!=record['preservation_signature']:raise RuntimeError('Original data changed')
    if preservation_signature(record['imported_preserved_names'])!=record['imported_preservation_signature']:raise RuntimeError('Imported dependencies changed')
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type=='NODES' and mod.node_group.name==C.MASTER:
                if C.values(mod)!=json.loads(obj['pcg_catalog_parameters_json']):raise RuntimeError('Saved parameters changed')
    bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=str(target),check_existing=False)
    record.update(polished_from=source.relative_to(C.ROOT).as_posix(),candidate=target.relative_to(C.ROOT).as_posix(),candidate_sha256=C.sha(target),ui_overview_center=list(center),ui_view_distance=distance,ui_active_sample=chosen.name)
    for directory,suffix in (('catalogs','.catalog.json'),('manifests','.build.json')):
        (C.PACKAGE/directory/(target.stem+suffix)).write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__TYPE_STYLE_POLISH__'+json.dumps(dict(candidate=record['candidate'],sha256=record['candidate_sha256'],view_distance=distance)),flush=True)


if __name__=='__main__':main()
