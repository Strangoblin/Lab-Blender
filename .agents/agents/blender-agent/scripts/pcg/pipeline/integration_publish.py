"""Promote one accepted eighteen-recipe candidate by exact byte replacement.

Only the main production blend is replaced.  The previous main receives an
independent exclusive recovery, and every source, Library and References file
is checked for concurrent changes.  No Blender worker is launched, no blend
is generated, and a separate reader must confirm the resulting formal file.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, record_hash, verify_file, write_json
from pcg.core.paths import output_path, project_root, repository_path, resolve_project_path
from pcg.registry.runtime_v4 import DEFAULT, FAMILIES, OUTPUTS, load_registry


ROOT = project_root()
FOLDER = 'Data/261006-PCG/'
FORMAL = FOLDER+'261006-PCG.blend'
REPORTS = FOLDER+'reports/batch3-integration'
BACKUPS = FOLDER+'backups/batch3-integration'
PROTECTED = ('Library.blend',
    FOLDER+'references/261006-PCG-References.blend',
    FOLDER+'references/261011-PCG-References.blend',
    FOLDER+'references/261017-PCG-References.blend')
READER = '.agents/agents/blender-agent/scripts/pcg/qa/integration_validate.py'
BUILD_IMPLEMENTATION = {
    '.agents/agents/blender-agent/scripts/pcg/pipeline/integrate_release.py',
    '.agents/agents/blender-agent/scripts/pcg/gn/catalog_v4.py',
    '.agents/agents/blender-agent/scripts/pcg/gn/catalog_v2.py',
    '.agents/agents/blender-agent/scripts/pcg/registry/runtime_v4.py',
}
READER_DEPENDENCIES = {
    '.agents/agents/blender-agent/scripts/pcg/'+name for name in (
        'core/io.py', 'core/paths.py', 'core/mesh.py', 'core/rna.py',
        'core/signatures.py', 'qa/release_validate.py', 'registry/runtime_v4.py')
}
SCENES = {'PCG_Modular_release': None, 'PCG_Houses': 0,
          'PCG_Apartments': 1, 'PCG_Towers': 2}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _int(value):
    return type(value) is int


def _bound_records(records, required, label):
    """Require distinct, current file records, including every mandatory input."""
    _require(isinstance(records, list) and records, 'Missing file bindings: '+label)
    names = []
    for record in records:
        _require(isinstance(record, dict) and isinstance(record.get('path'), str),
                 'Malformed file binding: '+label)
        _require(type(record.get('bytes')) is int and record['bytes'] > 0,
                 'Missing file-byte length: '+label)
        _require(verify_file(record, root=ROOT), 'Stale file binding: '+record['path'])
        names.append(record['path'])
    _require(len(names) == len(set(names)) and set(required) <= set(names),
             'Incomplete or duplicate file bindings: '+label)
    return {row['path']: row for row in records}


def validate_qa(qa, candidate, registry, registry_record):
    """Match the actual independent reader's full finite acceptance contract."""
    _require(qa.get('receipt_sha256') == record_hash({key: value for key, value in qa.items()
             if key != 'receipt_sha256'}), 'Independent QA receipt integrity differs')
    _require(qa.get('schema') == 'pcg.batch3-integration-independent-qa/v1'
             and qa.get('passed') is True and qa.get('mode') == 'full'
             and qa.get('scope') == 'all' and qa.get('candidate') == candidate
             and qa.get('errors') == [] and qa.get('saved_blend') is False,
             'A full all-family independent QA of this exact candidate is required')
    _require(qa.get('registry') == registry_record and qa.get('sources') == registry['sources'],
             'QA registry or immutable source identity differs')
    _require(qa.get('reader', {}).get('path') == READER,
             'The current independent integration reader is required')
    _bound_records([qa['reader']], {READER}, 'independent reader')
    _bound_records(qa.get('dependencies'), READER_DEPENDENCIES, 'reader dependencies')

    defaults = qa.get('defaults', [])
    _require(len(defaults) == 18 and all(_int(row.get('recipe_id')) for row in defaults)
             and {row['recipe_id'] for row in defaults} == set(range(18)),
             'Expected eighteen distinct classified defaults')
    for row in defaults:
        outputs = row.get('outputs', [])
        _require(row.get('passed') is True and len(outputs) == len(OUTPUTS)
                 and {item.get('output') for item in outputs} == set(OUTPUTS)
                 and all(item.get('passed') is True
                         and item.get('source_mesh_sha256') == item.get('mesh_sha256')
                         and item.get('catalogue_errors') == [] for item in outputs),
                 'Incomplete eight-output default: '+str(row['recipe_id']))

    finite = qa.get('finite_states', [])
    _require(len(finite) == 6 and {row.get('family') for row in finite} == set(FAMILIES),
             'Expected finite-state QA for each of the six new families')
    legal = {(base, surface) for base in range(3) for surface in range(3)}
    for row in finite:
        covered = row.get('covered_states', [])
        valid_pairs = (isinstance(covered, list) and len(covered) == 9
                       and all(isinstance(pair, list) and len(pair) == 2
                               and all(_int(value) for value in pair) for pair in covered))
        _require(valid_pairs and {tuple(pair) for pair in covered} == legal
                 and row.get('passed') is True
                 and row.get('recipe_id') == FAMILIES[row['family']]['id']
                 and type(row.get('combinations')) is int and row['combinations'] == 9
                 and type(row.get('state_surface_comparisons')) is int
                 and row['state_surface_comparisons'] == 18,
                 'Incomplete accepted 3 x 3 state/surface coverage: '+str(row.get('family')))

    dimensions = qa.get('dimension_diagnostics', [])
    _require(len(dimensions) == 6
             and {row.get('recipe_id') for row in dimensions} == set(range(12, 18))
             and all(row.get('passed') is True and row.get('native_state_unchanged') is True
                     and row.get('geometry_unchanged') is True and row.get('errors') == []
                     for row in dimensions), 'Missing fixed-dimension diagnostic acceptance')
    expected_boundaries = {}
    for type_id, style_id in {(row['type'], row['style']) for row in registry['recipes']}:
        family = sorted((row for row in registry['recipes']
                         if (row['type'], row['style']) == (type_id, style_id)),
                        key=lambda row: row['typology'])
        expected_boundaries[type_id, style_id, -1] = family[0]['id']
        expected_boundaries[type_id, style_id, 32] = family[-1]['id']
    fallbacks = qa.get('fallbacks', [])
    actual_boundaries = {(row.get('type'), row.get('style'), row.get('requested')):
                         row.get('expected_recipe_id') for row in fallbacks}
    _require(len(fallbacks) == 12 and actual_boundaries == expected_boundaries
             and all(row.get('passed') is True and row.get('errors') == [] for row in fallbacks),
             'Missing complete classification-boundary acceptance')

    samples = qa.get('saved_samples', {})
    expected_ids = {name: sorted(row['id'] for row in registry['recipes']
                                if category is None or row['type'] == category)
                    for name, category in SCENES.items()}
    _require(samples.get('passed') is True and samples.get('errors') == []
             and type(samples.get('sample_count')) is int and samples['sample_count'] == 36
             and samples.get('scene_recipe_ids') == expected_ids,
             'All thirty-six saved samples in the four production scenes are required')
    dependencies = qa.get('native_dependencies', {})
    _require(set(dependencies) == set(registry['sources'])
             and all(row.get('passed') is True and row.get('differences') == []
                     and isinstance(row.get('source_sha256'), str)
                     and len(row['source_sha256']) == 64
                     and row['source_sha256'] == row.get('candidate_sha256')
                     for row in dependencies.values()),
             'Exact native definitions/assets/materials must preserve both accepted carriers')
    interface = qa.get('interface_contract', {})
    controls = qa.get('reader_controls', {})
    checks = controls.get('checks', {})
    _require(interface.get('passed') is True and interface.get('errors') == []
             and controls.get('passed') is True
             and {'valid_state_accepted', 'missing_route_rejected', 'wrong_route_rejected',
                  'changed_native_tree_detected'} <= set(checks)
             and all(value is True for value in checks.values()),
             'Public interface and focused independent reader controls must pass')
    _require(qa.get('accepted_surface_reuse', {}).get('passed') is True,
             'The accepted Surface evidence chain is required')
    _require(qa.get('protected_bytes_unchanged') is True
             and qa.get('protected_before') == qa.get('protected_after'),
             'Independent QA must preserve its exact input bytes')
    protected = _bound_records(qa.get('protected_before'),
        {candidate['path'], *(row['path'] for row in registry['sources'].values())}, 'QA inputs')
    _require(protected[candidate['path']] == candidate,
             'QA protected candidate differs from exact release input')


def validate_inputs(candidate, build, qa, visual, registry, registry_record):
    """Return current build protection and recovery only after all gates pass."""
    _require(build.get('schema') == 'pcg.release-integration-build/v1'
             and build.get('saved') is True and build.get('candidate') == candidate
             and build.get('registry') == registry_record
             and build.get('sources') == registry['sources']
             and len(build.get('scope', [])) == len(FAMILIES)
             and set(build['scope']) == set(FAMILIES)
             and build.get('native_recipes') == list(range(18)),
             'A saved complete eighteen-recipe build of this exact candidate is required')
    _bound_records(build.get('implementation'), BUILD_IMPLEMENTATION, 'build implementation')
    protected = _bound_records(build.get('protected'), {FORMAL, *PROTECTED}, 'production protection')
    _require(set(protected) == {FORMAL, *PROTECTED},
             'Build protection must cover exactly main, Library and the three References')
    previous = protected[FORMAL]
    _require(all(previous.get(key) == registry['sources']['release'][key]
                 for key in ('sha256', 'bytes')),
             'Current production main differs from the accepted immutable release; preserve user edits')
    recovery = build.get('recovery', {})
    _bound_records([recovery], set(), 'candidate recovery')
    recovery_path = repository_path(ROOT, recovery['path'])
    _require(recovery_path.is_relative_to(repository_path(ROOT, BACKUPS))
             and recovery_path.suffix.lower() == '.blend'
             and recovery['path'] != candidate['path']
             and all(recovery.get(key) == candidate[key] for key in ('sha256', 'bytes')),
             'Candidate recovery must be independent and match the exact candidate bytes')
    validate_qa(qa, candidate, registry, registry_record)
    _require(visual.get('passed') is True and visual.get('candidate') == candidate
             and isinstance(visual.get('observed_images'), list) and visual['observed_images'],
             'Observed final representative images must bind this exact candidate')
    for image in visual['observed_images']:
        if isinstance(image, dict):
            _bound_records([image], set(), 'observed image')
        else:
            _require(isinstance(image, str) and repository_path(ROOT, image).is_file(),
                     'An observed representative image is missing')
    return previous, [protected[name] for name in PROTECTED], recovery


def processes():
    command = ('[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)\n'
        '@(Get-CimInstance Win32_Process -Filter "Name=\'blender.exe\'" | '
        'Select-Object ProcessId,Name,CommandLine) | ConvertTo-Json -Compress')
    result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', command],
                            cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8')
    value = json.loads(result.stdout) if result.stdout.strip() else []
    return [value] if isinstance(value, dict) else value


def pre_operation():
    """Save/inspect exactly the main target, then require no Blender processes."""
    checker = SCRIPTS/'pre_op_save.py'
    result = subprocess.run([sys.executable, str(checker), str(ROOT/FORMAL)],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    owners = processes()
    return {'target': FORMAL, 'checked_utc': datetime.now(timezone.utc).isoformat(),
        'checker': file_record(checker), 'exit_code': result.returncode,
        'stdout': result.stdout, 'stderr': result.stderr, 'processes': owners,
        'passed': result.returncode == 0 and owners == []}


def _same_records(records):
    return all(verify_file(record, root=ROOT) for record in records)


def publish(args):
    _require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', args.version) is not None,
             'Version must be a fresh portable token, at most 64 characters')
    candidate_path = resolve_project_path(args.candidate, ROOT)
    _require(candidate_path.is_relative_to(repository_path(ROOT, FOLDER+'candidates/batch3-integration'))
             and candidate_path.suffix.lower() == '.blend' and candidate_path.is_file(),
             'Use an existing separate batch3-integration candidate blend')
    inputs = {name: resolve_project_path(getattr(args, name), ROOT)
              for name in ('build', 'qa', 'visual_review')}
    formal = repository_path(ROOT, FORMAL)
    temporary = formal.with_suffix(formal.suffix+'.integrating.tmp')
    recovery = output_path(BACKUPS+'/Before-Integration-'+args.version+'.blend',
        root=ROOT, allowed_root=BACKUPS, suffixes=('.blend',))
    report_path = output_path(args.report, root=ROOT, allowed_root=REPORTS,
        protected=(candidate_path, recovery, formal, temporary, *inputs.values()))
    if temporary.exists():
        raise FileExistsError('A previous integration staging file exists: '+str(temporary))
    journal = {'schema': 'pcg.release-integration-publication/v1', 'passed': False,
        'phase': 'validating', 'started_utc': datetime.now(timezone.utc).isoformat(),
        'version': args.version, 'previous_formal': None, 'recovery': None,
        'candidate': file_record(candidate_path), 'candidate_recovery': None,
        'formal': None, 'protected': [], 'pre_operation': None, 'processes': None,
        'temporary_path': temporary.relative_to(ROOT).as_posix(),
        'implementation': file_record(__file__),
        'scope': 'Main-file-only exact-byte promotion; requires separate formal reopen confirmation.'}
    write_json(report_path, journal)
    try:
        registry = load_registry()
        registry_record = file_record(ROOT/DEFAULT)
        records = {name: file_record(path) for name, path in inputs.items()}
        build, qa, visual = (read_json(inputs[name]) for name in ('build', 'qa', 'visual_review'))
        previous, protected, candidate_recovery = validate_inputs(
            journal['candidate'], build, qa, visual, registry, registry_record)
        journal.update(previous_formal=previous, candidate_recovery=candidate_recovery,
            protected=protected, registry=registry_record, build=records['build'],
            qa=records['qa'], visual_review=records['visual_review'], sources=registry['sources'])
        state = pre_operation()
        journal.update(pre_operation=state, processes=state['processes'])
        write_json(report_path, journal, overwrite=True)
        _require(state['passed'], 'Main-file pre-operation save or Blender-process ownership is unresolved')
        watched = [previous, *protected, journal['candidate'], candidate_recovery,
                   registry_record, *registry['sources'].values(), *records.values(),
                   *build['implementation'], qa['reader'], *qa['dependencies']]
        _require(_same_records(watched), 'An input or protected file changed after pre-operation save')
        recovery.parent.mkdir(parents=True, exist_ok=True)
        with formal.open('rb') as source, recovery.open('xb') as saved:
            shutil.copyfileobj(source, saved, 1024*1024)
            saved.flush(); os.fsync(saved.fileno())
        recovery_record = file_record(recovery)
        _require(all(recovery_record[key] == previous[key] for key in ('sha256', 'bytes')),
                 'Independent previous-main recovery differs')
        journal.update(recovery=recovery_record, phase='recovery_verified')
        write_json(report_path, journal, overwrite=True)
        with candidate_path.open('rb') as source, temporary.open('xb') as staging:
            shutil.copyfileobj(source, staging, 1024*1024)
            staging.flush(); os.fsync(staging.fileno())
        staged = file_record(temporary)
        _require(all(staged[key] == journal['candidate'][key] for key in ('sha256', 'bytes')),
                 'Staged candidate bytes differ')
        journal.update(phase='staged', staged=staged)
        write_json(report_path, journal, overwrite=True)
        owners = processes()
        journal['processes_before_replace'] = owners
        _require(owners == [] and _same_records([*watched, recovery_record, staged]),
                 'A Blender process, input or protected file changed before formal replacement')
        os.replace(temporary, formal)
        journal.update(phase='replaced_requires_independent_confirmation', formal=file_record(formal))
        write_json(report_path, journal, overwrite=True)
        _require(all(journal['formal'][key] == journal['candidate'][key] for key in ('sha256', 'bytes')),
                 'Formal main differs from the accepted candidate')
        _require(_same_records([*protected, registry_record, *registry['sources'].values(),
                               journal['candidate'], candidate_recovery, recovery_record, *records.values()]),
                 'A protected file or accepted input changed during formal replacement')
        journal.update(passed=True, completed_utc=datetime.now(timezone.utc).isoformat())
        write_json(report_path, journal, overwrite=True)
        return journal
    except BaseException as error:
        journal.update(passed=False, phase='interrupted', error=type(error).__name__+': '+str(error),
                       failed_utc=datetime.now(timezone.utc).isoformat())
        # Keep every recovery and any staged file.  Automatic rollback could
        # overwrite a concurrent user edit; the journal tells the exact state.
        write_json(report_path, journal, overwrite=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('candidate', 'build', 'qa', 'visual-review', 'version', 'report'):
        parser.add_argument('--'+name, required=True)
    args = parser.parse_args(argv)
    value = publish(args)
    print(json.dumps({'passed': value['passed'], 'phase': value['phase'], 'formal': value['formal']}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
