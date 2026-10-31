"""Current registered twelve-recipe package entry; historical pilots forward."""
import argparse
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.paths import project_root
from pcg.pipeline.runtime import run_worker
from pcg.pipeline.preflight_native import preflight

ROOT = project_root()
REGISTRY = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v2.json'
FILENAMES = ('PCG-Release-Modular-v1.blend', 'PCG-Study-Batch1-Modular-v1.blend', 'PCG-Study-Batch2-Modular-v1.blend')
CURRENT = {'register-native', 'build-package', 'validate-package', 'preview-package'}


def main(argv=None):
    values = list(sys.argv[1:] if argv is None else argv)
    if not any(value in CURRENT for value in values) and not any(value in ('-h','--help') for value in values):
        from pcg.pipeline.develop_v3 import main as previous
        return previous(values)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--blender-exe')
    actions = parser.add_subparsers(dest='action', required=True)
    register = actions.add_parser('register-native')
    register.add_argument('--delivery', action='append', required=True)
    register.add_argument('--output', default=REGISTRY)
    build = actions.add_parser('build-package')
    build.add_argument('--registry', default=REGISTRY)
    build.add_argument('--report', required=True)
    build.add_argument('--preflight', required=True)
    validate = actions.add_parser('validate-package')
    validate.add_argument('--registry', default=REGISTRY)
    validate.add_argument('--build-report', required=True)
    validate.add_argument('--report', required=True)
    preview = actions.add_parser('preview-package')
    preview.add_argument('--build-report', required=True)
    preview.add_argument('--report', required=True)
    args = parser.parse_args(values)
    pipeline = SCRIPTS / 'pcg/pipeline'
    if args.action == 'register-native':
        forwarded = [item for path in args.delivery for item in ('--delivery',path)] + ['--output',args.output]
        return subprocess.call([sys.executable,str(pipeline/'register_runtime_v2.py'),*forwarded],cwd=ROOT)
    if args.action == 'build-package':
        preflight(['Data/261006-PCG/candidates/refactor-step5/' + name for name in FILENAMES], args.preflight)
        worker = pipeline / 'build_modular_package.py'
        forwarded = ['--registry',args.registry,'--report',args.report,'--preflight',args.preflight]
    elif args.action == 'validate-package':
        worker = SCRIPTS / 'pcg/qa/modular_validate.py'
        forwarded = ['--registry',args.registry,'--build-report',args.build_report,'--report',args.report]
    else:
        worker = pipeline / 'modular_preview.py'
        forwarded = ['--build-report',args.build_report,'--report',args.report]
    return run_worker(worker,forwarded,args.blender_exe)


if __name__ == '__main__': raise SystemExit(main())
