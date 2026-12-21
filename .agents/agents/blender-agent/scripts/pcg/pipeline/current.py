"""Current PCG commands, without historical entry forwarding.

Use ACTION --help for a worker's arguments. Build/slim coordinate fresh writes
when the requested preflight does not yet exist. Explicit existing receipts
are validated by the worker. All targets and report names must be fresh.
"""
import argparse
from pathlib import Path
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.paths import project_root, resolve_project_path
from pcg.pipeline.runtime import run_worker

ROOT = project_root()
WORKERS = {
    'freeze': ('pipeline/freeze_sources.py', 'python', ()),
    'build': ('pipeline/build_package.py', 'blender', ()),
    'slim': ('pipeline/slim_release.py', 'blender', ()),
    'validate': ('qa/release_validate.py', 'blender', ()),
    'profile': ('qa/profile_release.py', 'python', ()),
    'preflight': ('pipeline/finalize_release.py', 'python', ('preflight',)),
    'promote': ('pipeline/finalize_release.py', 'python', ('promote',)),
    'confirm': ('pipeline/finalize_release.py', 'python', ('confirm',)),
    'study': ('studies/ground_floor/build.py', 'blender', ()),
    'study-validate': ('qa/study_validate.py', 'blender', ()),
    'study-preview': ('qa/study_preview.py', 'blender', ()),
    'ground-pilot': ('studies/ground_floor/pilot.py', 'blender', ()),
    'ground-validate': ('qa/ground_pilot_validate.py', 'blender', ()),
    'tower-pilot': ('studies/ground_floor/tower_pilot.py', 'blender', ()),
    'tower-validate': ('qa/tower_pilot_validate.py', 'blender', ()),
    'families-pilot': ('studies/ground_floor/families_pilot.py', 'blender', ()),
    'families-validate': ('qa/family_pilot_validate.py', 'blender', ()),
    'seed-pilot': ('studies/ground_floor/seed_pilot.py', 'blender', ()),
    'seed-validate': ('qa/seed_pilot_validate.py', 'blender', ()),
    'surface-pilot': ('studies/ground_floor/surface_pilot.py', 'blender', ()),
    'surface-validate': ('qa/surface_pilot_validate.py', 'blender', ()),
    'integrate': ('pipeline/integrate_release.py', 'blender', ()),
    'integration-validate': ('qa/integration_validate.py', 'blender', ()),
    'integration-promote': ('pipeline/integration_publish.py', 'python', ()),
    'release-preview': ('qa/release_preview.py', 'blender', ()),
    'showcase-normalize': ('pipeline/normalize_showcase.py', 'blender', ()),
    'showcase-validate': ('qa/showcase_validate.py', 'blender', ()),
}


def prepare_build(arguments):
    from pcg.pipeline.build_package import package_paths
    from pcg.pipeline.preflight_native import preflight
    from pcg.registry.runtime_v3 import DEFAULT
    parser = argparse.ArgumentParser(description='Build fresh selected native packages')
    parser.add_argument('--scope', choices=('release', 'batch1-study', 'batch2-study', 'all'), default='all')
    parser.add_argument('--version', required=True)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--registry', default=DEFAULT)
    parser.add_argument('--reuse-accepted', action='store_true')
    options = parser.parse_args(arguments)
    targets, _ = package_paths(options.scope, options.version)
    receipt = resolve_project_path(options.preflight, ROOT)
    if not receipt.exists():
        preflight([path.relative_to(ROOT).as_posix() for path in targets.values()], receipt)


def prepare_slim(arguments):
    from pcg.pipeline.preflight_native import preflight
    parser = argparse.ArgumentParser(description='Coordinate the exact fresh slim target', add_help=False)
    parser.add_argument('--target', default='Data/261006-PCG/candidates/refactor-step6/PCG-Release-Final-v1.blend')
    parser.add_argument('--preflight', required=True)
    options, _ = parser.parse_known_args(arguments)
    receipt = resolve_project_path(options.preflight, ROOT)
    if not receipt.exists():
        preflight([options.target], receipt)


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    # Preserve action-local --help instead of swallowing it in the launcher.
    parser = argparse.ArgumentParser(description=__doc__, add_help=False, allow_abbrev=False)
    parser.add_argument('--blender-exe', help='Blender for build, slim, validate, profile or confirm')
    parser.add_argument('action', choices=tuple(WORKERS))
    if not arguments or arguments in (['-h'], ['--help']):
        parser.print_help()
        return 0
    args, forwarded = parser.parse_known_args(arguments)
    relative, mode, prefix = WORKERS[args.action]
    worker = SCRIPTS / 'pcg' / relative
    if not worker.is_file():
        raise FileNotFoundError('Current worker is missing: ' + relative)
    show_help = any(value in ('-h', '--help') for value in forwarded)
    if not show_help:
        if args.action == 'build':
            prepare_build(forwarded)
        elif args.action == 'slim':
            prepare_slim(forwarded)
        elif args.action in ('study','ground-pilot','tower-pilot','families-pilot','seed-pilot','surface-pilot','integrate','showcase-normalize'):
            from pcg.pipeline.preflight_native import preflight
            study_parser = argparse.ArgumentParser(add_help=False)
            study_parser.add_argument('--target',required=True)
            study_parser.add_argument('--preflight',required=True)
            study_options,_ = study_parser.parse_known_args(forwarded)
            receipt = resolve_project_path(study_options.preflight,ROOT)
            if not receipt.exists():
                preflight([study_options.target],receipt)
    if args.blender_exe and args.action == 'profile':
        forwarded = [*forwarded, '--blender', args.blender_exe]
    elif args.blender_exe and args.action == 'confirm':
        forwarded = [*forwarded, '--blender-exe', args.blender_exe]
    elif args.blender_exe and mode == 'python':
        parser.error('--blender-exe does not apply to ' + args.action)
    if mode == 'python':
        return subprocess.call([sys.executable, str(worker), *prefix, *forwarded], cwd=ROOT)
    return run_worker(worker, [*prefix, *forwarded], args.blender_exe)


if __name__ == '__main__':
    raise SystemExit(main())
