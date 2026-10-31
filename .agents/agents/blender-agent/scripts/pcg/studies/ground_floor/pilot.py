"""Append deterministic native base pilot to a fresh copy of fixed references."""
import argparse
from pathlib import Path
import shutil
import sys

SCRIPTS=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(SCRIPTS))
from pcg.core.io import file_record,read_json,write_json
from pcg.core.paths import project_root,resolve_project_path,output_path
from pcg.core.rna import assign_parameters
from pcg.studies.ground_floor.build import setup_scene,PROTECTED,COLORS
from pcg.studies.ground_floor.mesh import Study
from pcg.studies.ground_floor.apartment_layout import build_assets,plan
from pcg.gn.ground_apartment import compile_apartment

ROOT=project_root()
SOURCE='Data/261006-PCG/candidates/batch3/References-All-v4.blend'
SOURCE_SHA='8eccd76b4a2319b94e216460351098ada608da123c687f8895dec9de824427cc'


def main():
    import bpy
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target',required=True); parser.add_argument('--preflight',required=True)
    parser.add_argument('--report',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    target=output_path(args.target,root=ROOT,allowed_root='Data/261006-PCG/candidates/batch3-pilot',suffixes=('.blend',))
    report=output_path(args.report,root=ROOT,allowed_root='Data/261006-PCG/reports/batch3-pilot')
    recovery=output_path('Data/261006-PCG/backups/batch3-pilot/'+target.stem+'.initial.blend',
        root=ROOT,allowed_root='Data/261006-PCG/backups/batch3-pilot',suffixes=('.blend',))
    receipt=read_json(resolve_project_path(args.preflight,ROOT))
    if not receipt.get('passed') or receipt.get('targets')!=[target.relative_to(ROOT).as_posix()]:
        raise ValueError('Exact fresh target preflight required')
    source=ROOT/SOURCE
    if file_record(source)['sha256']!=SOURCE_SHA:
        raise ValueError('Fixed reference identity changed')
    protected=[file_record(ROOT/name) for name in (*PROTECTED,'Data/261006-PCG/references/261017-PCG-References.blend')]
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=True)
    palette={key:bpy.data.materials['B3.'+key] for key in COLORS}
    study=Study('B3-BR-A-Assets','Anchored apartment parts','apartments','BR')
    extraction=build_assets(study)
    study.part('fixed_site').box((0,0,-.12),(20,12,.24),'stone')
    objects={}
    collection=bpy.data.collections.new('B3_Pilot_Declared_Assets')
    keys=list(palette)
    for role,part in study.parts.items():
        mesh=bpy.data.meshes.new('B3.Pilot.Asset.'+role)
        mesh.from_pydata(part.vertices,[],part.faces); mesh.update()
        for key in palette:
            mesh.materials.append(palette[key])
        attribute=mesh.attributes.new('b3_material_role','INT','FACE')
        for polygon,key,datum in zip(mesh.polygons,part.materials,attribute.data):
            polygon.material_index=keys.index(key); datum.value=keys.index(key)
        obj=bpy.data.objects.new('B3.Pilot.Asset.'+role,mesh); collection.objects.link(obj)
        obj['b3_asset_group']=role; objects[role]=obj
    group=compile_apartment(objects,palette)
    records=[]
    definitions=bpy.data.scenes.new('B3_Pilot_Definitions')
    bpy.context.window.scene=definitions
    for mode in range(3):
        name='B3_BR_A_Mode'+str(mode)
        coll=bpy.data.collections.new(name)
        definitions.collection.children.link(coll)
        mesh=bpy.data.meshes.new(name+'.Empty'); obj=bpy.data.objects.new(name+'.PCG',mesh); coll.objects.link(obj)
        modifier=obj.modifiers.new('Native deterministic base','NODES'); modifier.node_group=group
        assign_parameters(modifier,{'Base Mode':mode})
        obj['b3_pilot']='BR-A'; obj['b3_base_mode']=mode
        records.append({'id':name,'title':plan(mode)['mode_name'],'style':'BR','bounds':[[-10,-6,-.24],[10,6,19.385]]})
    scene=setup_scene('B3_BR_A_Pilot',records)
    for mode,record in enumerate(records):
        setup_scene('B3_BR_A_Base_'+str(mode),[record],closeup=5.5)
    bpy.context.window.scene=scene
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.data.texts.new('README_B3_BR_A_Pilot.txt').write(
        'THREE DETERMINISTIC GROUND-FLOOR STATES\nBase Mode 0 street shops, 1 recessed arcade, 2 deep residential porch.\n'
        'Fixed 18x10m family; dimensions and seeds are not exposed or certified at this stage.\n'
        'The six fixed reference definitions remain present. No production recipe is replaced.\n')
    target.parent.mkdir(parents=True,exist_ok=True); recovery.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() or recovery.exists():
        raise FileExistsError('Fresh pilot target appeared')
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)
    with target.open('rb') as source_stream,recovery.open('xb') as destination:
        shutil.copyfileobj(source_stream,destination)
    if [file_record(ROOT/r['path']) for r in protected]!=protected:
        raise RuntimeError('Protected product changed during pilot build')
    write_json(report,{'schema':'pcg.batch3-deterministic-apartment-pilot/v1','saved':True,
        'candidate':file_record(target),'recovery':file_record(recovery),'source':file_record(source),
        'protected':protected,'group':group.name,'asset_groups':len(objects),'extraction':extraction,
        'plans':[plan(i) for i in range(3)],'stage_groups':[n.node_tree.name for n in group.nodes if n.type=='GROUP'],
        'implementation':[file_record(Path(__file__)),file_record(SCRIPTS/'pcg/gn/ground_apartment.py'),
            file_record(Path(__file__).with_name('apartment_layout.py'))]})


if __name__=='__main__':
    main()
