"""Render saved fixed-study scenes read-only, without generator imports."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(SCRIPTS))
from pcg.core.io import file_record, write_json
from pcg.core.paths import project_root,resolve_project_path,output_path

ROOT = project_root()
DEFAULT_SCENES = ('B3_Houses','B3_Apartments','B3_Towers','B3_Base_BR','B3_Base_EA')


def main():
    import bpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate',required=True); parser.add_argument('--report',required=True)
    parser.add_argument('--scenes',nargs='+',default=DEFAULT_SCENES)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source = resolve_project_path(args.candidate,ROOT); before = file_record(source)
    report_root = next((path.as_posix() for path in (
        Path('Data/261006-PCG/reports/batch3-surfaces'),
        Path('Data/261006-PCG/reports/batch3-seeds'),
        Path('Data/261006-PCG/reports/batch3-families'),
        Path('Data/261006-PCG/reports/batch3-tower'),
        Path('Data/261006-PCG/reports/batch3-pilot'),
        Path('Data/261006-PCG/reports/batch3'))
        if resolve_project_path(args.report,ROOT).is_relative_to(ROOT/path)), None)
    if report_root is None:
        raise ValueError('Preview report must be under a third-batch report scope')
    report = output_path(args.report,root=ROOT,allowed_root=report_root)
    directory = report.with_suffix('')
    if directory.exists():
        raise FileExistsError(directory)
    bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False)
    if any(name not in bpy.data.scenes for name in args.scenes):
        raise ValueError('Requested scene missing')
    directory.mkdir(parents=True)
    records = []
    for name in args.scenes:
        scene = bpy.data.scenes[name]; bpy.context.window.scene = scene
        if scene.camera is None:
            raise ValueError('Saved scene camera missing')
        scene.render.filepath = str(directory/(name+'.png'))
        scene.render.image_settings.file_format = 'PNG'; scene.render.film_transparent = False
        scene.render.resolution_percentage = 100
        bpy.ops.render.render(write_still=True,scene=name)
        records.append({'scene':name,'image':file_record(scene.render.filepath),
                        'camera':scene.camera.name,'resolution':[scene.render.resolution_x,scene.render.resolution_y]})
        print('__STUDY_PREVIEW__',name,flush=True)
    if file_record(source)!=before:
        raise RuntimeError('Read-only renderer changed input bytes')
    write_json(report,{'schema':'pcg.batch3-study-preview/v1','candidate':before,'saved_blend':False,
        'created_utc':datetime.now(timezone.utc).isoformat(),'images':records,'renderer':file_record(__file__)})


if __name__=='__main__':
    main()
