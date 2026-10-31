"""Freeze the three exact accepted originals before formal path promotion.

Copying bytes does not invoke Blender or rewrite any original. Existing
destinations are rejected; a failed attempt removes only files it created.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, verify_file, write_json
from pcg.core.paths import project_root, repository_path
from pcg.registry.runtime_v2 import load_registry as load_previous, validate_registry as validate_previous
from pcg.registry.runtime_v3 import DEFAULT, SOURCE_DIRECTORY, validate_registry, validate_source_package

ROOT = project_root()
PREVIOUS = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v2.json'
MANIFEST = SOURCE_DIRECTORY + '/manifest.json'


def freeze(root, originals, preflight, preflight_record):
    root = Path(root).resolve()
    originals = originals[:3]
    targets = {row['path'] for row in originals}
    checks = preflight.get('checks', [])
    if (preflight.get('schema') != 'pcg.final-preflight/v1' or preflight.get('passed') is not True
            or len(originals) != 3 or len(targets) != 3
            or {row['role'] for row in originals} != {'release', 'batch1-study', 'batch2-study'}
            or len(preflight.get('targets', [])) != 3
            or set(preflight.get('targets', [])) != targets or preflight.get('processes') != []
            or len(checks) != 3 or {row.get('target') for row in checks} != targets
            or any(type(row.get('exit_code')) is not int or row['exit_code'] != 0 for row in checks)):
        raise ValueError('Exact three-original preflight with no Blender writers required')
    destinations = [repository_path(root, SOURCE_DIRECTORY + '/' + row['role'] + '.blend') for row in originals]
    manifest_path = repository_path(root, MANIFEST)
    if any(path.exists() for path in (*destinations, manifest_path)):
        raise FileExistsError('Immutable source package must be fresh')
    for original in originals:
        if not verify_file(original, root=root):
            raise ValueError('Accepted original source differs: ' + original['path'])
    created = []
    try:
        records = []
        for original, destination in zip(originals[:3], destinations):
            source = repository_path(root, original['path'])
            before = file_record(source, root=root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as target:
                created.append(destination)
                with source.open('rb') as current:
                    shutil.copyfileobj(current, target, 1024 * 1024)
            after = file_record(source, root=root)
            frozen = file_record(destination, root=root)
            if before != after or any(before[key] != frozen[key] for key in ('sha256', 'bytes')):
                raise RuntimeError('Source changed during exact-byte freezing')
            records.append({'role': original['role'], 'original': before, 'frozen': frozen})
        package = {'schema': 'pcg.legacy-source-package/v1',
            'created_utc': datetime.now(timezone.utc).isoformat(), 'preflight': preflight_record,
            'sources': records,
            'scope': 'Byte-exact legacy compiler leaves and prototype studies; production filenames are provenance only.'}
        validate_source_package(package, originals, root=root)
        write_json(manifest_path, package); created.append(manifest_path)
        return package
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preflight', required=True)
    parser.add_argument('--report', required=True)
    parser.add_argument('--registry', default=DEFAULT)
    args = parser.parse_args(argv)
    registry_path = repository_path(ROOT, args.registry)
    if registry_path.parent != SCRIPTS / 'pcg/registry' or registry_path.exists():
        raise ValueError('Use a fresh registry in the shared registry directory')
    report_path = repository_path(ROOT, args.report)
    report_root = ROOT / 'Data/261006-PCG/reports/refactor-step6'
    if not report_path.is_relative_to(report_root) or report_path.suffix != '.json' or report_path.exists():
        raise ValueError('Use a fresh step6 report')
    previous = load_previous(ROOT / PREVIOUS); research = validate_previous(previous)
    preflight_path = repository_path(ROOT, args.preflight)
    package = freeze(ROOT, research['artifacts'], read_json(preflight_path), file_record(preflight_path))
    registry = {**previous, 'schema': 'pcg.runtime-registry/v3',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'status': 'Current immutable legacy-source inputs; original logical provenance retained.',
        'previous_registry': file_record(ROOT / PREVIOUS),
        'source_package': file_record(ROOT / MANIFEST), 'registrar': file_record(__file__)}
    validate_registry(registry)
    write_json(registry_path, registry)
    write_json(report_path, {'schema': 'pcg.source-freeze/v1', 'passed': True,
        'registry': file_record(registry_path), 'source_package': registry['source_package'],
        'preflight': file_record(preflight_path), 'source_count': len(package['sources']),
        'implementation': file_record(__file__), 'saved_blend': False})
    print('Frozen three legacy sources; registered', len(registry['recipes']), 'native recipes')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
