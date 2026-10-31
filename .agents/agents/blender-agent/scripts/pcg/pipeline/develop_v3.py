"""Development entry for all four real native-stage pilots.

Existing commands retain their byte-bound launcher. New saves are restricted
by each worker to fresh candidates with independent recovery; no promotion.
"""
import argparse
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.paths import project_root
from pcg.pipeline.runtime import run_worker

ROOT = project_root()
CONFIG = {
    'dogleg': ('refactor-step4b', 'PCG-Dogleg-v2.blend', 'PCG_Recipe_EA_Dogleg_v1'),
    'slab': ('refactor-step4c', 'PCG-Slab-v1.blend', 'PCG_Recipe_BR_Slab_v1'),
}
OLD = {'build-semi', 'validate-semi', 'preview-semi', 'validate-flow',
       'build-contract-lab', 'validate-contract-lab', 'build-terrace',
       'validate-terrace', 'preview-terrace'}


def main(argv=None):
    values = list(sys.argv[1:] if argv is None else argv)
    if any(value in OLD for value in values):
        from pcg.pipeline.develop_v2 import main as previous
        return previous(values)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender-exe')
    actions = parser.add_subparsers(dest='action', required=True)
    for pilot, (step, filename, group) in CONFIG.items():
        for action in ('build', 'validate', 'preview'):
            p = actions.add_parser(action + '-' + pilot)
            p.set_defaults(pilot=pilot, operation=action)
            p.add_argument('--report', required=True)
            default = f'Data/261006-PCG/candidates/{step}/{filename}'
            if action == 'build':
                p.add_argument('--target', default=default)
                p.add_argument('--trial-only', action='store_true')
            else:
                p.add_argument('--candidate', default=default)
                p.add_argument('--source', default='Data/261006-PCG/261006-PCG.blend')
            if action == 'preview':
                p.add_argument('--candidate-group', default=group)
                p.add_argument('--output-dir', required=True)
    args = parser.parse_args(values)
    pipeline = SCRIPTS / 'pcg/pipeline'
    if args.operation == 'build':
        if not args.trial_only:
            status = subprocess.call([sys.executable, str(SCRIPTS / 'pre_op_save.py'), args.target], cwd=ROOT)
            if status:
                return status
        worker = pipeline / f'build_{args.pilot}_pilot.py'
        forwarded = ['--target', args.target, '--report', args.report] + ([] if args.trial_only else ['--save'])
    elif args.operation == 'validate':
        worker = SCRIPTS / 'pcg/qa/validate_remaining_pilots.py'
        forwarded = ['--pilot', args.pilot, '--source', args.source,
                     '--candidate', args.candidate, '--report', args.report]
    else:
        worker = pipeline / 'preview_remaining_pilots.py'
        forwarded = ['--pilot', args.pilot, '--source', args.source, '--candidate', args.candidate,
                     '--candidate-group', args.candidate_group, '--report', args.report,
                     '--output-dir', args.output_dir]
    return run_worker(worker, forwarded, args.blender_exe)


if __name__ == '__main__':
    raise SystemExit(main())
