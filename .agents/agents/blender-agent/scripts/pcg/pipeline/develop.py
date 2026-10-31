"""Current PCG development entry, with frozen step-2 commands kept compatible.

Step 3 implements only the British semi pilot. Build writes fresh candidates,
validate reads independently, preview renders saved bytes. No release/publish
command exists until the remaining recipe migrations are certified.
"""
import argparse
from pathlib import Path
import subprocess
import sys

SCRIPTS=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(SCRIPTS))
from pcg.core.paths import project_root
from pcg.pipeline.runtime import run_worker

ROOT=project_root()
DEFAULT_TARGET='Data/261006-PCG/candidates/refactor-step3/PCG-Semi-v1-flow.blend'
DEFAULT_SOURCE='Data/261006-PCG/261006-PCG.blend'
COMPATIBLE=('validate-flow','build-contract-lab','validate-contract-lab')


def safety(target):
    return subprocess.call([sys.executable,str(SCRIPTS/'pre_op_save.py'),str(target)],cwd=ROOT)


def main(argv=None):
    values=list(sys.argv[1:] if argv is None else argv)
    # The old entry retains its exact evidence identity. Forward its documented
    # actions instead of editing a byte-bound historical launcher.
    if any(value in COMPATIBLE for value in values):
        from pcg.pipeline.pcg import main as previous
        return previous(values)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender-exe')
    sub=parser.add_subparsers(dest='action',required=True)
    build=sub.add_parser('build-semi',help='Build NEW raw+readable native pilot; independent QA is separate')
    build.add_argument('--target',default=DEFAULT_TARGET)
    build.add_argument('--raw-target')
    build.add_argument('--report-prefix',required=True,help='New report path prefix, without .json')
    build.add_argument('--trial-only',action='store_true',help='In-memory 3-state comparison, no blend write')
    validate=sub.add_parser('validate-semi',help='Read accepted source and exact saved pilot in independent Blender')
    validate.add_argument('--source',default=DEFAULT_SOURCE)
    validate.add_argument('--target',default=DEFAULT_TARGET)
    validate.add_argument('--report',required=True)
    preview=sub.add_parser('preview-semi',help='Saved-file fixed views and exploratory native response timings')
    preview.add_argument('--source',default=DEFAULT_SOURCE)
    preview.add_argument('--target',default=DEFAULT_TARGET)
    preview.add_argument('--report',required=True)
    preview.add_argument('--output-dir',required=True)
    args=parser.parse_args(values)
    pipeline=SCRIPTS/'pcg/pipeline'
    if args.action=='build-semi':
        final=Path(args.target)
        raw=args.raw_target or str(final.with_name(final.stem+'-raw.blend'))
        if not args.trial_only:
            status=safety(raw)
            if status:return status
        status=run_worker(pipeline/'build_semi_pilot.py',
            ['--target',raw,'--report',args.report_prefix+'-build.json']+
            ([] if args.trial_only else ['--save']),args.blender_exe)
        if status or args.trial_only:return status
        status=safety(args.target)
        if status:return status
        return run_worker(pipeline/'layout_semi_pilot.py',
            ['--source',raw,'--target',args.target,'--receipt',args.report_prefix+'-layout.json'],args.blender_exe)
    if args.action=='validate-semi':
        return run_worker(SCRIPTS/'pcg/qa/validate_semi_pilot.py',
            ['--baseline-source',args.source,'--candidate',args.target,'--report',args.report],args.blender_exe)
    return run_worker(pipeline/'preview_semi_pilot.py',
        ['--source',args.source,'--candidate',args.target,'--report',args.report,
         '--output-dir',args.output_dir],args.blender_exe)


if __name__=='__main__':raise SystemExit(main())
