"""PCG development entry with the cross-batch terrace pilot added.

Existing commands forward to their frozen launcher. Only new step4 candidates
can be built; this entry has no production promotion command.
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
TARGET='Data/261006-PCG/candidates/refactor-step4/PCG-Terrace-v2.blend'
PREVIOUS=('build-semi','validate-semi','preview-semi','validate-flow',
          'build-contract-lab','validate-contract-lab')


def main(argv=None):
    values=list(sys.argv[1:] if argv is None else argv)
    if any(value in PREVIOUS for value in values):
        from pcg.pipeline.develop import main as previous
        return previous(values)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender-exe')
    sub=parser.add_subparsers(dest='action',required=True)
    build=sub.add_parser('build-terrace',help='Build a new eight-stage terrace and exact trial')
    build.add_argument('--target',default=TARGET)
    build.add_argument('--report',required=True)
    build.add_argument('--trial-only',action='store_true')
    validate=sub.add_parser('validate-terrace',help='Independent saved-file equivalence, geometry and contract QA')
    validate.add_argument('--candidate',default=TARGET)
    validate.add_argument('--source',default='Data/261006-PCG/261006-PCG.blend')
    validate.add_argument('--report',required=True)
    preview=sub.add_parser('preview-terrace',help='Saved-file matched views, no blend writes')
    preview.add_argument('--candidate',default=TARGET)
    preview.add_argument('--source',default='Data/261006-PCG/261006-PCG.blend')
    preview.add_argument('--report',required=True)
    preview.add_argument('--output-dir',required=True)
    args=parser.parse_args(values)
    pipeline=SCRIPTS/'pcg/pipeline'
    if args.action=='build-terrace':
        if not args.trial_only:
            status=subprocess.call([sys.executable,str(SCRIPTS/'pre_op_save.py'),args.target],cwd=ROOT)
            if status:return status
        return run_worker(pipeline/'build_terrace_pilot.py',
            ['--target',args.target,'--report',args.report]+([] if args.trial_only else ['--save']),args.blender_exe)
    if args.action=='validate-terrace':
        return run_worker(SCRIPTS/'pcg/qa/validate_terrace_pilot.py',
            ['--baseline-source',args.source,'--candidate',args.candidate,'--report',args.report],args.blender_exe)
    return run_worker(pipeline/'preview_terrace_pilot.py',
        ['--source',args.source,'--candidate',args.candidate,'--report',args.report,
         '--output-dir',args.output_dir],args.blender_exe)


if __name__=='__main__':raise SystemExit(main())
