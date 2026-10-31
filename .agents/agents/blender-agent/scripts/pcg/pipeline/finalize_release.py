"""Coordinate exact-byte promotion; no generation and no implicit publication.

All three former products are preserved as independent recoveries before the
first replacement. A journal records each atomic file replacement. Readers
confirm the published files in independent Blender processes after promotion.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, verify_file, write_json
from pcg.core.paths import output_path, project_root, repository_path
from pcg.pipeline.runtime import run_worker

ROOT = project_root()
REPORTS = 'Data/261006-PCG/reports/refactor-step6'
FORMAL = {
    'release': 'Data/261006-PCG/261006-PCG.blend',
    'batch1-study': 'Data/261006-PCG/references/261006-PCG-References.blend',
    'batch2-study': 'Data/261006-PCG/references/261011-PCG-References.blend',
}
BUILD = 'Data/261006-PCG/reports/refactor-step5/package-build-v1.json'
ACCEPTED = 'Data/261006-PCG/reports/refactor-step5/package-validation-v1.json'
EVIDENCE = 'Data/261006-PCG/reports/refactor-step5/step5-evidence.json'


def processes():
    command = "@(Get-CimInstance Win32_Process -Filter \"Name='blender.exe'\" | Select-Object ProcessId,Name,CommandLine) | ConvertTo-Json -Compress"
    result = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', command],
                            check=True, capture_output=True, text=True, encoding='utf-8')
    parsed = json.loads(result.stdout) if result.stdout.strip() else []
    return [parsed] if isinstance(parsed, dict) else parsed


def preflight(report):
    checks = []
    for target in FORMAL.values():
        result = subprocess.run([sys.executable, str(SCRIPTS / 'pre_op_save.py'), target],
                                cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        checks.append({'target': target, 'exit_code': result.returncode,
                       'stdout': result.stdout, 'stderr': result.stderr})
    owners = processes()
    passed = not owners and all(row['exit_code'] == 0 for row in checks)
    value = {'schema': 'pcg.final-preflight/v1', 'passed': passed,
             'checked_utc': datetime.now(timezone.utc).isoformat(),
             'targets': list(FORMAL.values()), 'checks': checks, 'processes': owners,
             'checker': file_record(SCRIPTS / 'pre_op_save.py')}
    target = output_path(report, root=ROOT, allowed_root=REPORTS)
    write_json(target, value)
    if not passed:
        raise RuntimeError('A Blender owner or unresolved editor state remains')
    return value


def validate_preflight(value, *, now=None):
    if (value.get('schema') != 'pcg.final-preflight/v1' or value.get('passed') is not True
            or len(value.get('targets', ())) != 3
            or set(value.get('targets', ())) != set(FORMAL.values()) or value.get('processes') != []):
        raise ValueError('Exact three-target editor-state confirmation required')
    checks = value.get('checks', [])
    if (len(checks) != 3 or {row.get('target') for row in checks} != set(FORMAL.values())
            or any(type(row.get('exit_code')) is not int or row['exit_code'] != 0 for row in checks)):
        raise ValueError('Each exact target requires a successful pre-operation check')
    age = ((now or datetime.now(timezone.utc)) - datetime.fromisoformat(value['checked_utc'])).total_seconds()
    if age < 0 or age > 600:
        raise ValueError('Repeat the editor-state check immediately before promotion')


def validate_qa(value, candidate):
    if (value.get('schema') != 'pcg.release-qa/v1' or value.get('passed') is not True
            or value.get('mode') != 'full' or value.get('case_count') != 152
            or value.get('candidate') != candidate
            or value.get('material_dependencies_equal') is not True
            or value.get('failures') != [] or value.get('failure_count') != 0):
        raise ValueError('Full saved-candidate output and material acceptance required')


def accepted_inputs():
    evidence = read_json(ROOT / EVIDENCE)
    records = {row['path']: row for row in evidence['records']}
    if evidence.get('passed') is not True:
        raise ValueError('Former acceptance is not passed')
    for name in (BUILD, ACCEPTED):
        if name not in records or not verify_file(records[name]):
            raise ValueError('Former package acceptance changed: ' + name)
    build, accepted = read_json(ROOT / BUILD), read_json(ROOT / ACCEPTED)
    if not build.get('saved') or not accepted.get('passed'):
        raise ValueError('Former package acceptance failed')
    return build, accepted


def promote(args):
    from pcg.registry.runtime_v3 import load_registry, source_paths
    report = output_path(args.report, root=ROOT, allowed_root=REPORTS)
    preflight_path = repository_path(ROOT, args.preflight)
    state = read_json(preflight_path)
    validate_preflight(state)
    if processes():
        raise RuntimeError('Finish all Blender workers before replacing formal paths')
    registry = load_registry()
    frozen = source_paths(registry)
    library = file_record(ROOT / 'Library.blend')
    build, accepted = accepted_inputs()
    release = file_record(repository_path(ROOT, args.release))
    qa_path = repository_path(ROOT, args.release_qa)
    qa = read_json(qa_path)
    validate_qa(qa, release)
    profile_path, visual_path = repository_path(ROOT, args.performance), repository_path(ROOT, args.visual_review)
    profile, visual = read_json(profile_path), read_json(visual_path)
    if (profile.get('schema') != 'pcg.release-profile/v1' or profile.get('passed') is not True
            or profile.get('candidate') != release or profile.get('baseline') != file_record(frozen['release'])
            or profile.get('round_count') != 2 or profile.get('process_count') != 4):
        raise ValueError('Performance measurement must bind this exact candidate')
    if (visual.get('passed') is not True or visual.get('candidate') != release
            or not visual.get('observed_images')):
        raise ValueError('Actual final representative observation must bind this candidate')
    candidates = {role: build['outputs'][role]['candidate'] for role in FORMAL}
    candidates['release'] = release
    recovery = ROOT / 'Data/261006-PCG/backups/refactor-step6'
    rows = {}
    for role, original in FORMAL.items():
        candidate = candidates[role]
        if not verify_file(candidate):
            raise ValueError('Candidate changed: ' + role)
        before = file_record(ROOT / original)
        source = file_record(frozen[role])
        if any(before[key] != source[key] for key in ('sha256', 'bytes')):
            raise ValueError('Formal user edits differ from frozen original: ' + role)
        if role != 'release':
            old_qa = accepted['candidates'][role]
            if old_qa['candidate'] != candidate or old_qa['case_count'] != 152:
                raise ValueError('Study is not the fully accepted exact package')
        backup = recovery / ('Before-Modular-' + role + '.blend')
        temporary = (ROOT / original).with_name(Path(original).name + '.pcg-promoting.tmp')
        if backup.exists() or temporary.exists():
            raise FileExistsError('Promotion backup or journal temporary already exists')
        rows[role] = {'before': before, 'candidate': candidate,
                      'backup_path': backup.relative_to(ROOT).as_posix(),
                      'temporary_path': temporary.relative_to(ROOT).as_posix()}
    journal = {'schema': 'pcg.release-promotion/v1', 'passed': False, 'phase': 'preparing',
               'started_utc': datetime.now(timezone.utc).isoformat(), 'targets': rows,
               'preflight': file_record(preflight_path), 'release_qa': file_record(qa_path),
               'performance': file_record(profile_path), 'visual_review': file_record(visual_path),
               'source_package': registry['source_package'], 'old_acceptance': file_record(ROOT / ACCEPTED),
               'library': library, 'implementation': file_record(__file__)}
    write_json(report, journal)
    replaced = []
    try:
        for role, row in rows.items():
            backup, temporary = ROOT / row['backup_path'], ROOT / row['temporary_path']
            backup.parent.mkdir(parents=True, exist_ok=True)
            with (ROOT / row['before']['path']).open('rb') as current, backup.open('xb') as saved:
                shutil.copyfileobj(current, saved, 1024 * 1024)
            row['backup'] = file_record(backup)
            if any(row['backup'][key] != row['before'][key] for key in ('sha256', 'bytes')):
                raise RuntimeError('Independent formal backup differs')
            with (ROOT / row['candidate']['path']).open('rb') as source, temporary.open('xb') as staging:
                shutil.copyfileobj(source, staging, 1024 * 1024)
                staging.flush(); os.fsync(staging.fileno())
            staging_record = file_record(temporary)
            if any(staging_record[key] != row['candidate'][key] for key in ('sha256', 'bytes')):
                raise RuntimeError('Staged exact candidate differs')
        journal['phase'] = 'recoveries_verified'
        write_json(report, journal, overwrite=True)
        validate_preflight(state)
        if processes() or not all(verify_file(row['before']) for row in rows.values()):
            raise RuntimeError('Concurrent file or editor state changed')
        for role, row in rows.items():
            os.replace(ROOT / row['temporary_path'], ROOT / row['before']['path'])
            replaced.append(role)
            row['formal'] = file_record(ROOT / row['before']['path'])
            if any(row['formal'][key] != row['candidate'][key] for key in ('sha256', 'bytes')):
                raise RuntimeError('Formal exact candidate differs')
            journal['phase'] = 'replaced:' + role
            write_json(report, journal, overwrite=True)
        if not verify_file(library):
            raise RuntimeError('Protected Library changed')
        source_paths(registry)
        journal.update(passed=True, phase='promoted_requires_independent_confirmation',
                       completed_utc=datetime.now(timezone.utc).isoformat())
        write_json(report, journal, overwrite=True)
        return journal
    except BaseException as error:
        # Do not auto-overwrite a possibly concurrent user edit. Every old file
        # has an independently verified recovery and the journal records state.
        journal.update(phase='interrupted', replaced_roles=replaced, error=str(error))
        write_json(report, journal, overwrite=True)
        raise


def confirm(args):
    promotion_path = repository_path(ROOT, args.promotion)
    promotion = read_json(promotion_path)
    if promotion.get('passed') is not True:
        raise ValueError('A completed byte promotion is required')
    report = output_path(args.report, root=ROOT, allowed_root=REPORTS)
    confirmations = {}
    for role, row in promotion['targets'].items():
        if row['formal']['path'] != FORMAL[role] or not verify_file(row['formal']):
            raise ValueError('Published bytes changed: ' + role)
        path = report.with_name(report.stem + '-' + role + '.json')
        if path.exists():
            raise FileExistsError(path)
        code = run_worker(SCRIPTS / 'pcg/qa/release_validate.py',
                          ['--candidate', FORMAL[role], '--report', path.relative_to(ROOT).as_posix(),
                           '--mode', 'smoke', '--expected-scope', role], args.blender_exe)
        if code or not read_json(path)['passed']:
            raise RuntimeError('Independent formal reopen failed: ' + role)
        confirmations[role] = file_record(path)
    from pcg.registry.runtime_v3 import load_registry, source_paths
    physical = source_paths(load_registry())
    result = {'schema': 'pcg.release-confirmation/v1', 'passed': True,
              'checked_utc': datetime.now(timezone.utc).isoformat(),
              'promotion': file_record(promotion_path), 'confirmations': confirmations,
              'frozen_rebuild_sources': {role: file_record(path) for role, path in physical.items()},
              'library_unchanged': verify_file(promotion['library']),
              'scope': 'Each exact published file independently reopened and checked on twelve defaults/eight outputs; full accepted candidate matrices reused.'}
    if not result['library_unchanged']:
        raise RuntimeError('Library changed')
    write_json(report, result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest='action', required=True)
    check = actions.add_parser('preflight'); check.add_argument('--report', required=True)
    publish = actions.add_parser('promote')
    for name in ('release', 'release-qa', 'performance', 'visual-review', 'preflight', 'report'):
        publish.add_argument('--' + name, required=True)
    verify = actions.add_parser('confirm')
    verify.add_argument('--promotion', required=True); verify.add_argument('--report', required=True)
    verify.add_argument('--blender-exe')
    args = parser.parse_args(argv)
    result = preflight(args.report) if args.action == 'preflight' else promote(args) if args.action == 'promote' else confirm(args)
    print(json.dumps({'passed': result.get('passed'), 'phase': result.get('phase'), 'action': args.action}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
