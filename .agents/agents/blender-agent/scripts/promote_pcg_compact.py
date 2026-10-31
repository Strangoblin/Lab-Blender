"""Promote exact verified compact-PCG bytes using filesystem operations only.

The caller synchronizes the formal file with pre_op_save and finishes its own
background Blender processes before invoking --apply. Without --apply this
script performs all evidence checks and reports readiness without writing.
Independent recovery and all former frame catalogs/reports are retained.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil


ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir()).resolve()
PACKAGE = (ROOT / 'Data/261006-PCG').resolve()
CATALOG = '261006-PCG.compact.catalog.json'
INTEGRATION = '261006-PCG.compact.integration.json'
BASIC = ('Building Type', 'Footprint Width', 'Footprint Depth', 'Floors',
         'Floor Height', 'Roof Height', 'Units')
MAPPING = {name: name for name in BASIC} | {
    'Surface Seed': 'Seed', 'Structure Seed': 'Structure Seed', 'Frame Seed': 'Frame Seed'}
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State', 'Frame Specification',
           'Facade Segments', 'Junctions', 'Access', 'Access Responsibilities')
HIDDEN = ('Frame Variation', 'Frame Mode', 'Height Mode', 'Wing Ratio',
          'Mirror Mode', 'Street Rotation', 'Structure Variation', 'Roof Mode',
          'Bay Mode', 'Balcony Mode', 'Setback Mode', 'Mechanical Mode',
          'Density Mode', 'Variation', 'Details')
AUTO = {name: name in ('Frame Variation', 'Structure Variation', 'Variation', 'Details')
        for name in HIDDEN}
AUTO.update({name: 0 for name in HIDDEN if not AUTO[name]})
PROTECTED = {
    'Library': (ROOT / 'Library.blend',
                'd0146b01344f02e32d3d3fdd8381f3525d77a520f38ace09751d2a129fe0f25f'),
    'References': (PACKAGE / 'references/261006-PCG-References.blend',
                   '6cde41b1ad74c821e6ab81b3c8c877ec4b082e3a29da619c488a87fa92e9c92f'),
}


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    value = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise RuntimeError('Object-format JSON required: ' + str(path))
    return value


def package_path(value, area=None, suffix=None, must_exist=True):
    raw = Path(value)
    path = (raw if raw.is_absolute() else ROOT / raw).resolve()
    parent = (PACKAGE / area).resolve() if area else PACKAGE
    if path.parent != parent:
        raise RuntimeError('Path must be directly inside the expected PCG directory: ' + str(path))
    if suffix and path.suffix.lower() != suffix:
        raise RuntimeError('Unexpected file extension: ' + str(path))
    if must_exist and not path.is_file():
        raise RuntimeError('Missing required PCG file: ' + str(path))
    return path


def protected_assets():
    actual = {name: sha(path) for name, (path, _) in PROTECTED.items()}
    if any(actual[name] != expected for name, (_, expected) in PROTECTED.items()):
        raise RuntimeError('Protected Library or References differs from the task baseline')
    return actual


def verify(build_path, report_path):
    build, report = read(build_path), read(report_path)
    formal = package_path(build['source_path'], suffix='.blend')
    if formal != PACKAGE / '261006-PCG.blend':
        raise RuntimeError('Only the exact packaged formal PCG target may be replaced')
    candidate = package_path(build['candidate_path'], 'reviews', '.blend')
    recovery = package_path(build['recovery_path'], 'backups', '.blend')
    before, after = build['source_sha256'], build['candidate_sha256']
    if (build.get('passed') is not True or sha(formal) != before
            or sha(recovery) != before or build.get('recovery_sha256') != before
            or sha(candidate) != after):
        raise RuntimeError('Formal source, independent recovery or verified candidate bytes do not match')
    if (report.get('passed') is not True or report.get('file_unchanged') is not True
            or report.get('read_only') is not True or report.get('source_sha256') != after
            or package_path(report.get('source', ''), 'reviews', '.blend') != candidate
            or report.get('build_receipt_sha256') != sha(build_path)
            or package_path(report.get('build_receipt', ''), 'manifests', '.json') != build_path
            or not isinstance(report.get('total_checks'), int) or report['total_checks'] < 1
            or report.get('passed_checks') != report['total_checks']):
        raise RuntimeError('Passed read-only validation must bind this exact candidate and build receipt')
    if (report.get('seed_probes_skipped') is not False
            or report.get('geometry_probes_skipped', False) is not False
            or not isinstance(report.get('seed_probes'), list) or len(report['seed_probes']) != 3):
        raise RuntimeError('Full candidate validation with all three seed probes is required for promotion')
    if (build.get('master') != 'PCG_Building_Frames'
            or build.get('engine') != 'PCG_Building_Frames_Internal'
            or build.get('archive') != 'Archive_PCG_Building_Frames_Advanced'
            or build.get('public_inputs') != list(MAPPING)
            or build.get('outputs') != list(OUTPUTS)
            or build.get('hidden_defaults') != AUTO):
        raise RuntimeError('Build receipt does not describe the agreed compact interface and automatic policy')
    migrations = build.get('migrations', [])
    autos = [r for r in migrations if r.get('policy') == 'auto']
    fixtures = [r for r in migrations if r.get('policy') == 'fixture']
    if (len(migrations) != 62 or len(autos) != 8 or len(fixtures) != 54
            or sorted(r['public_parameters']['Building Type'] for r in autos) != list(range(8))):
        raise RuntimeError('Complete eight-type Lab and fifty-four preserved display fixtures are required')
    for row in migrations:
        if set(row['public_parameters']) != set(MAPPING):
            raise RuntimeError('Migration contains an unexpected public interface: ' + row['object'])
    catalog_path = package_path(PACKAGE / 'catalogs' / CATALOG, 'catalogs', '.json', False)
    integration_path = package_path(PACKAGE / 'manifests' / INTEGRATION, 'manifests', '.json', False)
    if catalog_path.exists() or integration_path.exists():
        raise RuntimeError('Compact catalog/integration already exists; never overwrite a previous delivery')
    lifecycle_path = package_path(PACKAGE / 'catalogs/lifecycle.json', 'catalogs', '.json')
    lifecycle = read(lifecycle_path)
    if not isinstance(lifecycle.get('active'), list) or not isinstance(lifecycle.get('historical'), list):
        raise RuntimeError('Existing lifecycle lists are required')
    old_catalog = package_path(PACKAGE / 'catalogs/261006-PCG.frames.catalog.json', 'catalogs', '.json')
    evidence = {'build_receipt': build_path, 'validation': report_path,
                'preserved_frame_catalog': old_catalog}
    return dict(build=build, report=report, formal=formal, candidate=candidate, recovery=recovery,
                before=before, after=after, autos=autos, fixtures=fixtures,
                catalog_path=catalog_path, integration_path=integration_path,
                lifecycle_path=lifecycle_path, lifecycle=lifecycle,
                lifecycle_before_sha256=sha(lifecycle_path),
                evidence=evidence, evidence_sha256={name: sha(path) for name, path in evidence.items()},
                protected_sha256=protected_assets())


def pending(path):
    return path.with_name(path.name + '.compact-promotion.tmp')


def stage_json(path, value):
    temp = pending(path)
    with temp.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    return temp


def relative(path):
    return Path(path).relative_to(ROOT).as_posix()


def apply(evidence):
    e = evidence
    timestamp = datetime.now(timezone.utc).isoformat()
    catalog = dict(schema=1, revision='compact-parameters-v1', created_at_utc=timestamp,
                   master='PCG_Building_Frames', engine='PCG_Building_Frames_Internal',
                   archive='Archive_PCG_Building_Frames_Advanced',
                   inputs=list(MAPPING), outputs=list(OUTPUTS), public_mapping=MAPPING,
                   hidden_defaults=e['build']['hidden_defaults'],
                   profiles=[dict(building_type=r['public_parameters']['Building Type'],
                                  object=r['object'], modifier=r['modifier'],
                                  public_parameters=r['public_parameters']) for r in e['autos']],
                   fixture_count=len(e['fixtures']), before_sha256=e['before'],
                   candidate_sha256=e['after'], formal_sha256=e['after'],
                   former_frame_catalog='261006-PCG.frames.catalog.json',
                   fixture_policy='Comparison and Cluster retain their internal display locks.',
                   evidence={name: relative(path) for name, path in e['evidence'].items()},
                   evidence_sha256=e['evidence_sha256'])
    lifecycle = e['lifecycle'].copy()
    lifecycle['active'] = list(dict.fromkeys(lifecycle['active'] + [CATALOG]))
    lifecycle['current_generation'] = CATALOG
    lifecycle['policy'] = ('Compact parameters are the current generation interface. Frame-rule, '
                           'structure, surface and reference catalogs remain available with their historical evidence.')
    receipt = dict(schema=1, revision='compact-parameters-v1', read_only=False,
                   status='complete', promoted_at_utc=timestamp,
                   source=relative(e['formal']), candidate=relative(e['candidate']),
                   recovery=relative(e['recovery']), before_sha256=e['before'],
                   after_sha256=e['after'], formal_sha256=e['after'], recovery_sha256=e['before'],
                   catalog=relative(e['catalog_path']),
                   evidence={name: relative(path) for name, path in e['evidence'].items()},
                   evidence_sha256=e['evidence_sha256'],
                   protected_assets_sha256=e['protected_sha256'],
                   rule_graph_sha256=e['build']['rule_graph_sha256'],
                   preservation_sha256=e['build']['preservation_sha256'],
                   migrated_count=len(e['build']['migrations']), auto_count=8, fixture_count=54,
                   formal_fresh_process_confirmation='Required separately by the caller after promotion.')
    # Prepare every metadata file before replacing the formal file. Pending
    # files are exclusive and retained on any failure for explicit recovery.
    staged = [(e['catalog_path'], stage_json(e['catalog_path'], catalog)),
              (e['lifecycle_path'], stage_json(e['lifecycle_path'], lifecycle)),
              (e['integration_path'], stage_json(e['integration_path'], receipt))]
    copied = pending(e['formal'])
    with copied.open('xb') as target, e['candidate'].open('rb') as source:
        shutil.copyfileobj(source, target, 1024 * 1024)
        target.flush()
        os.fsync(target.fileno())
    if (sha(copied) != e['after'] or sha(e['candidate']) != e['after']
            or sha(e['formal']) != e['before'] or sha(e['recovery']) != e['before']
            or sha(e['lifecycle_path']) != e['lifecycle_before_sha256']
            or protected_assets() != e['protected_sha256']
            or any(sha(path) != e['evidence_sha256'][name] for name, path in e['evidence'].items())
            or e['catalog_path'].exists() or e['integration_path'].exists()):
        raise RuntimeError('State/evidence changed during staging; pending files retained and formal not replaced')
    os.replace(copied, e['formal'])
    if (sha(e['formal']) != e['after'] or sha(e['recovery']) != e['before']
            or protected_assets() != e['protected_sha256']):
        raise RuntimeError('Post-replacement hash/protected-asset mismatch; inspect recovery and pending metadata')
    for target, temp in staged:
        if target != e['lifecycle_path'] and target.exists():
            raise RuntimeError('Unexpected new delivery metadata appeared; pending metadata retained')
        os.replace(temp, target)
    if sha(e['evidence']['preserved_frame_catalog']) != e['evidence_sha256']['preserved_frame_catalog']:
        raise RuntimeError('Historical frame catalog changed independently during promotion')
    return dict(promoted=True, read_only=False, formal=str(e['formal']),
                formal_sha256=sha(e['formal']), catalog=str(e['catalog_path']),
                integration=str(e['integration_path']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-receipt', default='Data/261006-PCG/manifests/261006-PCG.compact.build.json')
    parser.add_argument('--report', '--validation-report', dest='report',
                        default='Data/261006-PCG/reports/261006-PCG.compact.validation.json')
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    build_path = package_path(args.build_receipt, 'manifests', '.json')
    report_path = package_path(args.report, 'reports', '.json')
    evidence = verify(build_path, report_path)
    result = apply(evidence) if args.apply else dict(ready=True, read_only=True,
        formal=str(evidence['formal']), candidate=str(evidence['candidate']),
        before_sha256=evidence['before'], candidate_sha256=evidence['after'],
        auto_count=len(evidence['autos']), fixture_count=len(evidence['fixtures']))
    print('__PCGF_COMPACT_PROMOTION__' + json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    main()
