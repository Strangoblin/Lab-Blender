"""Single current PCG development entry: source regression and contract laboratory.

Step 2 exposes concrete implemented actions only. It does not replace production
recipes or publish into the accepted building files.
"""
import argparse
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.paths import project_root
from pcg.pipeline.runtime import run_worker

ROOT = project_root()
DEFAULT_LAB = 'Data/261006-PCG/candidates/refactor-step2/PCG-Contracts-v1.blend'
DEFAULT_REPORTS = 'Data/261006-PCG/reports/refactor-step2'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender-exe')
    subcommands = parser.add_subparsers(dest='action', required=True)
    flow = subcommands.add_parser('validate-flow', help='Read accepted source and compare all 140 frozen fixtures')
    flow.add_argument('--target', default='Data/261006-PCG/261006-PCG.blend')
    flow.add_argument('--baseline', default='Data/261006-PCG/baselines/refactor-step1/behavior.json')
    flow.add_argument('--report', default=DEFAULT_REPORTS + '/current-flow.json')
    build = subcommands.add_parser('build-contract-lab', help='Create a NEW standalone contract lab; refuse existing target')
    build.add_argument('--target', default=DEFAULT_LAB)
    build.add_argument('--receipt', default=DEFAULT_REPORTS + '/contract-build.json')
    contract = subcommands.add_parser('validate-contract-lab', help='Independent read-only contract/domain/material probes')
    contract.add_argument('--target', default=DEFAULT_LAB)
    contract.add_argument('--report', default=DEFAULT_REPORTS + '/contract-validation.json')
    options = parser.parse_args(argv)
    scripts = ROOT / '.agents/agents/blender-agent/scripts/pcg'
    if options.action == 'validate-flow':
        worker = scripts / 'qa/validate_current_flow.py'
        values = ['--target', options.target, '--baseline', options.baseline, '--report', options.report]
    elif options.action == 'build-contract-lab':
        worker = scripts / 'pipeline/build_contract_lab.py'
        values = ['--root', str(ROOT), '--target', options.target, '--receipt', options.receipt, '--save']
    else:
        worker = scripts / 'qa/validate_contract_lab.py'
        values = ['--target', options.target, '--report', options.report]
    return run_worker(worker, values, options.blender_exe)


if __name__ == '__main__':
    raise SystemExit(main())
