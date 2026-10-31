"""Promote the exact saved, verified stage-three frame candidate after sync.

Filesystem only; explicit --apply. The caller first runs pre_op_save against
the formal file. This command verifies saved-byte evidence and the independent
recovery, then atomically replaces only the packaged formal PCG file. It never
writes Library, References, a Blender editor, or git. Promotion is a write
operation: read_only applies to the validation / rendering reports, not here.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil


ROOT = next(p for p in Path(__file__).resolve().parents
            if (p / 'AGENTS.md').is_file() and (p / '.agents').is_dir())
PACKAGE = ROOT / 'Data/261006-PCG'
BEFORE_SHA256 = '60a4a8cdcd09b30112ec3cda5b0d6e0f2599c814ab6af6329a242429181414cc'
PROTECTED = {
    'Library': (ROOT / 'Library.blend',
        'd0146b01344f02e32d3d3fdd8381f3525d77a520f38ace09751d2a129fe0f25f'),
    'References': (PACKAGE / 'references/261006-PCG-References.blend',
        '6cde41b1ad74c821e6ab81b3c8c877ec4b082e3a29da619c488a87fa92e9c92f'),
}
CATALOG = '261006-PCG.frames.catalog.json'
REPORTS = {
    'frames': 'reports/261006-PCG.frames.validation.json',
    'legacy_preservation': 'reports/261006-PCG.frames.legacy-preservation.json',
    'structure_regression': 'reports/261006-PCG.frames.structure-regression.json',
    'parts': 'reports/261006-PCG.frames.parts-validation.json',
}
VIEWS = 'previews/frames/views.json'
VISUAL = 'previews/frames/visual-review.json'
DETAIL_VIEWS = 'previews/frames/details/views.json'
DETAIL_VISUAL = 'previews/frames/details/visual-review.json'
RECEIPT = 'manifests/261006-PCG.frames.integration.json'


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise RuntimeError('Object-format evidence required: ' + str(path))
    return value


def package_path(value, area=None, suffix=None, must_exist=True):
    path = Path(value).expanduser()
    path = (ROOT / path).resolve() if not path.is_absolute() else path.resolve()
    limit = (PACKAGE / area).resolve() if area else PACKAGE.resolve()
    if not path.is_relative_to(limit) or path == limit:
        raise RuntimeError('Path must stay inside the named PCG package area: ' + str(path))
    if suffix and path.suffix.lower() != suffix:
        raise RuntimeError('Expected ' + suffix + ' path: ' + str(path))
    if must_exist and not path.is_file():
        raise RuntimeError('Missing required package file: ' + str(path))
    return path


def recorded_hash(report):
    """Accept established source/file keys, reject contradictory evidence."""
    hashes = {str(report[key]).lower() for key in ('source_sha256', 'file_sha256')
              if report.get(key) is not None}
    if len(hashes) != 1:
        raise RuntimeError('One consistent source_sha256/file_sha256 is required')
    return next(iter(hashes))


def protected_assets():
    result = {}
    for name, (path, expected) in PROTECTED.items():
        actual = sha(path)
        if actual != expected:
            raise RuntimeError('Protected task-baseline hash changed: ' + str(path))
        result[name] = actual
    return result


def verify_observed_images(visual, manifest_path, entries, area):
    """Bind actual observation to the exact manifest and saved image bytes."""
    if visual.get('preview_manifest_sha256') != sha(manifest_path):
        raise RuntimeError('Observed preview manifest bytes changed: ' + area)
    observed = visual.get('images')
    if not isinstance(observed, list) or len(observed) != len(entries):
        raise RuntimeError('Every saved preview needs its own observation: ' + area)
    expected = {}
    for entry in entries:
        path = package_path(entry['file'], area=area, suffix='.png')
        if path in expected:
            raise RuntimeError('Duplicate preview path in manifest: ' + str(path))
        expected[path] = entry
    reviewed = set()
    for observation in observed:
        path = package_path(observation['file'], area=area, suffix='.png')
        if path not in expected or path in reviewed:
            raise RuntimeError('Observation must match one distinct manifest image: ' + str(path))
        if observation.get('observed') is not True or observation.get('sha256') != sha(path):
            raise RuntimeError('Actual observed preview bytes required: ' + str(path))
        entry = expected[path]
        if any(observation.get(key) != entry.get(key) for key in ('gray', 'type', 'scene', 'name')):
            raise RuntimeError('Observation identity differs from preview manifest: ' + str(path))
        reviewed.add(path)
    if reviewed != set(expected):
        raise RuntimeError('Preview observation coverage is incomplete: ' + area)


def verify_evidence(review, recovery):
    target = package_path(PACKAGE / '261006-PCG.blend', suffix='.blend')
    before, candidate = sha(recovery), sha(review)
    if before != BEFORE_SHA256 or candidate == before:
        raise RuntimeError('Independent recovery must match this task baseline; candidate must be new')
    if sha(target) not in (before, candidate):
        raise RuntimeError('Formal PCG bytes changed; user state must not be overwritten')
    catalog_path = package_path(PACKAGE / 'catalogs' / CATALOG)
    catalog = read(catalog_path)
    if (catalog.get('input_sha256', '').lower() != before or catalog.get('stage') != 3
            or catalog.get('master') != 'PCG_Building_Frames'
            or {p.get('id') for p in catalog.get('profiles', [])} != set(range(8))):
        raise RuntimeError('Complete stage-three catalog must reference the exact recovery/input bytes')
    evidence_paths = {'catalog': catalog_path}
    reports = {}
    for name, filename in REPORTS.items():
        path = package_path(PACKAGE / filename)
        report = read(path)
        if (report.get('passed') is not True or recorded_hash(report) != candidate
                or report.get('file_unchanged') is not True):
            raise RuntimeError('Passed, unchanged exact saved-file report required: ' + name)
        # Old preservation reports prove file_unchanged without a top-level
        # read_only field. An explicit false claim is never accepted.
        if report.get('read_only', True) is not True:
            raise RuntimeError('Validation report was not read-only: ' + name)
        if name in ('frames', 'structure_regression', 'parts') and report.get('read_only') is not True:
            raise RuntimeError('Explicit read_only validation evidence required: ' + name)
        reports[name] = report
        evidence_paths[name] = path
    frames = reports['frames']
    tested = {t.get('name'): t.get('passed') for t in frames.get('tests', [])}
    if (frames.get('stage') != 3 or not frames.get('total_checks')
            or frames.get('total_checks') != frames.get('passed_checks')
            or tested.get('coverage/all_stage_frame_topologies') is not True
            or tested.get('catalog/stage_types') is not True
            or tested.get('catalog/exact_saved_candidate_matches_sidecar') is not True
            or str(frames.get('catalog_sha256', '')).lower() != sha(catalog_path)):
        raise RuntimeError('Complete stage-three frame coverage required; diagnostic subsets cannot promote')
    if reports['legacy_preservation'].get('mature_functional_state_unchanged') is not True:
        raise RuntimeError('Exact accepted-state preservation required')
    parts = reports['parts']
    parts_tests = {t.get('name'): t.get('passed') for t in parts.get('tests', [])}
    if (parts.get('stage') != 3 or parts.get('diagnostic_subset') is not False
            or not parts.get('total_cases') or not parts.get('total_checks')
            or parts.get('total_checks') != parts.get('passed_checks')
            or parts.get('catalog_content_sha256') != hashlib.sha256(
                json.dumps(catalog, sort_keys=True).encode()).hexdigest()
            or any(parts_tests.get(name) is not True for name in (
                'scope/all_eight_profile_ids', 'scope/full_stage_three',
                'coverage/every_public_source_member_installed_on_real_hosts',
                'legacy/accepted_baseline_exact'))):
        raise RuntimeError('Full saved-candidate real-host public member certification required')
    views_path = package_path(PACKAGE / VIEWS)
    visual_path = package_path(PACKAGE / VISUAL)
    views, visual = read(views_path), read(visual_path)
    entries = views.get('views', [])
    if (recorded_hash(views) != candidate or views.get('file_unchanged') is not True
            or not isinstance(entries, list) or len(entries) != 20):
        raise RuntimeError('Exact twenty-view material/gray preview manifest required')
    type_pairs = {(v.get('type'), v.get('gray')) for v in entries if 'type' in v}
    scene_pairs = {(v.get('scene'), v.get('gray')) for v in entries if 'scene' in v}
    if (type_pairs != {(typ, gray) for typ in range(8) for gray in (False, True)}
            or scene_pairs != {(scene, gray) for scene in ('PCG_Frame_Comparison', 'PCG_Frame_Cluster')
                              for gray in (False, True)}):
        raise RuntimeError('All eight types, overview and fixed/varied cluster need both material and gray views')
    if (recorded_hash(visual) != candidate or visual.get('passed') is not True
            or visual.get('views_reviewed') != 20 or not visual.get('method')):
        raise RuntimeError('Actual observation record of all twenty exact-candidate views required')
    verify_observed_images(visual, views_path, entries, 'previews/frames')
    files = set()
    for index, entry in enumerate(entries):
        image = package_path(entry['file'], area='previews/frames', suffix='.png')
        if image in files:
            raise RuntimeError('Each preview must be a distinct saved image')
        files.add(image)
        with image.open('rb') as stream:
            if stream.read(8) != b'\x89PNG\r\n\x1a\n':
                raise RuntimeError('Valid saved PNG preview required: ' + str(image))
        evidence_paths['preview_' + str(index)] = image
    evidence_paths.update(previews=views_path, visual=visual_path)
    detail_views_path = package_path(PACKAGE / DETAIL_VIEWS)
    detail_visual_path = package_path(PACKAGE / DETAIL_VISUAL)
    detail_views, detail_visual = read(detail_views_path), read(detail_visual_path)
    detail_entries = detail_views.get('views', [])
    if (recorded_hash(detail_views) != candidate
            or detail_views.get('file_unchanged') is not True
            or detail_views.get('read_only') is not True
            or not isinstance(detail_entries, list) or len(detail_entries) != 4
            or {(v.get('name'), v.get('gray')) for v in detail_entries} != {
                ('ring_street_passage', False), ('ring_courtyard', True),
                ('low_wing_balcony', False), ('podium_roof_equipment', False)}):
        raise RuntimeError('Four exact-candidate access, courtyard, balcony and equipment close views required')
    if (recorded_hash(detail_visual) != candidate or detail_visual.get('passed') is not True
            or detail_visual.get('views_reviewed') != 4 or not detail_visual.get('method')):
        raise RuntimeError('Actual observation record of all four close views required')
    verify_observed_images(detail_visual, detail_views_path, detail_entries, 'previews/frames/details')
    for index, entry in enumerate(detail_entries):
        image = package_path(entry['file'], area='previews/frames/details', suffix='.png')
        if image in files:
            raise RuntimeError('Each close view must be a distinct saved image')
        files.add(image)
        with image.open('rb') as stream:
            if stream.read(8) != b'\x89PNG\r\n\x1a\n':
                raise RuntimeError('Valid saved PNG close view required: ' + str(image))
        evidence_paths['detail_preview_' + str(index)] = image
    evidence_paths.update(detail_previews=detail_views_path, detail_visual=detail_visual_path)
    return target, before, candidate, evidence_paths, protected_assets()


def atomic_json(path, value):
    """Retain any unexpected pending file; never silently clean up user state."""
    path = package_path(path, must_exist=False)
    pending = package_path(path.with_name(path.name + '.frames-promotion.tmp'), must_exist=False)
    with pending.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
    os.replace(pending, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review', required=True, help='Saved stage-three candidate inside package reviews/')
    parser.add_argument('--recovery', required=True, help='Independent before-frame copy inside package backups/')
    parser.add_argument('--apply', action='store_true', help='Apply only after caller synchronization and actual visual review')
    args = parser.parse_args()
    if not args.apply:
        raise RuntimeError('Explicit --apply required after synchronization and exact-candidate review')
    review = package_path(args.review, area='reviews', suffix='.blend')
    recovery = package_path(args.recovery, area='backups', suffix='.blend')
    target, before, candidate, evidence, guarded = verify_evidence(review, recovery)
    lifecycle_path = package_path(PACKAGE / 'catalogs/lifecycle.json')
    lifecycle = read(lifecycle_path)
    if not isinstance(lifecycle.get('active'), list):
        raise RuntimeError('Existing lifecycle active list required')
    lifecycle['active'] = list(dict.fromkeys(lifecycle['active'] + [CATALOG]))
    lifecycle['current_generation'] = CATALOG
    lifecycle['policy'] = ('Frame composition is the current generation revision; accepted structure, '
                           'surface-only and reference catalogs remain available.')
    evidence_hashes = {name: sha(path) for name, path in evidence.items()}
    if sha(target) != candidate:
        pending = package_path(PACKAGE / '261006-PCG.frames-promotion.tmp', must_exist=False)
        with pending.open('xb') as dest, review.open('rb') as source:
            shutil.copyfileobj(source, dest, 1024 * 1024)
            dest.flush(); os.fsync(dest.fileno())
        if sha(pending) != candidate or sha(review) != candidate:
            raise RuntimeError('Copied candidate/review hash mismatch; pending copy retained')
        if sha(target) != before or sha(recovery) != before:
            raise RuntimeError('User state/recovery changed during copy; pending copy retained')
        protected_assets()
        if any(sha(path) != evidence_hashes[name] for name, path in evidence.items()):
            raise RuntimeError('Validation/visual evidence changed during copy; pending copy retained')
        os.replace(pending, target)
    if sha(target) != candidate:
        raise RuntimeError('Promoted formal bytes differ from the verified saved candidate')
    if protected_assets() != guarded or sha(recovery) != before:
        raise RuntimeError('Protected assets/recovery changed; inspect independent changes')
    atomic_json(lifecycle_path, lifecycle)
    receipt = dict(schema=1, stage=3, read_only=False,
        promoted_at_utc=datetime.now(timezone.utc).isoformat(),
        review=review.relative_to(ROOT).as_posix(), target=target.relative_to(ROOT).as_posix(),
        before_sha256=before, after_sha256=candidate,
        recovery=recovery.relative_to(ROOT).as_posix(), protected_assets_sha256=guarded,
        evidence={name: path.relative_to(PACKAGE).as_posix() for name, path in evidence.items()},
        evidence_sha256=evidence_hashes,
        policy=('Byte-identical verified stage-three candidate promoted after caller synchronization; '
                'independent recovery retained; accepted catalogs and protected source assets preserved.'))
    atomic_json(PACKAGE / RECEIPT, receipt)
    print(json.dumps(dict(promoted=True, read_only=False, target=str(target),
                          sha256=candidate, receipt=str(PACKAGE / RECEIPT)), ensure_ascii=False))


if __name__ == '__main__':
    main()
