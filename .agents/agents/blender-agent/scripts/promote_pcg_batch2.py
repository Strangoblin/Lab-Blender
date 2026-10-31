"""Promote the accepted batch-2 candidate bytes after preflight and review.

Host Python only. Requires the exact original, independent recovery, frozen
sources, passing saved-file audit, and completed observation of every preview.
"""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
PACKAGE = ROOT / 'Data/261006-PCG'
MANIFEST = PACKAGE / 'manifests/261011-PCG-nodes-r3.build.json'
RECEIPT = PACKAGE / 'manifests/261011-PCG.nodes.delivery.json'
CATALOG = PACKAGE / 'catalogs/261011-PCG.nodes.catalog.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    require(not RECEIPT.exists() and not CATALOG.exists(), 'Delivery already exists')
    build = read(MANIFEST)
    target = ROOT / build['source']
    candidate = ROOT / build['candidate']
    recovery = ROOT / build['recovery']
    expected = build['candidate_sha256']
    require(target.resolve() == PACKAGE / 'references/261011-PCG-References.blend', 'Wrong formal target')
    require(candidate.resolve() == PACKAGE / 'reviews/261011-PCG-nodes-r3.blend', 'Wrong accepted review')
    require(sha(target) == sha(recovery) == build['source_sha256'], 'Original/recovery mismatch')
    require(sha(candidate) == expected, 'Candidate changed since build')
    audit_path = PACKAGE / 'reports/261011-PCG-nodes.validation.json'
    audit = read(audit_path)
    require(audit['source_sha256'] == expected and audit['passed'] is True
            and audit['total'] == audit['pass_count'] == 570 and audit['fail_count'] == 0
            and len(audit['checks']) == 570 and all(x['passed'] for x in audit['checks']), 'Saved-file audit mismatch')
    views_path = PACKAGE / 'previews/batch2-pcg/views.json'
    views = read(views_path)
    require(views['source_sha256'] == expected and len(views['views']) == 45, 'Wrong preview source/coverage')
    image_paths = [x['file'] for x in views['views']]
    require(len(set(image_paths)) == 45 and all((ROOT / p).is_file() for p in image_paths), 'Missing/duplicate preview')
    require(all(x['source_sha256'] == expected for x in views['views']), 'Mixed preview sources')
    visual_path = PACKAGE / 'previews/batch2-pcg/visual-review.json'
    visual = read(visual_path)
    observed = [p for r in visual['reviews'] for p in r['observed']]
    require(visual['source_sha256'] == expected and visual['passed'] is True
            and all(r['passed'] for r in visual['reviews'])
            and set(observed) == set(image_paths), 'Incomplete actual visual review')
    snapshot_path = PACKAGE / 'manifests/261011-PCG-nodes.source-snapshot.json'
    snapshot = read(snapshot_path)
    require(all(sha(ROOT / p) == h for p, h in snapshot['scripts'].items()), 'Frozen recipe source changed')
    require(all(sha(ROOT / p) == h for p, h in build['protected_hashes'].items()), 'Protected asset changed')
    preflight_path = PACKAGE / 'manifests/261011-PCG.nodes.preflight.json'
    preflight = read(preflight_path)
    require(preflight['status'] == 'ok' and preflight['action'] in ('proceed_background', 'saved_then_proceed'), 'Preflight failed')
    files = [MANIFEST, audit_path, views_path, visual_path, snapshot_path, preflight_path,
             ROOT / '.agents/agents/blender-agent/scripts/promote_pcg_batch2.py',
             ROOT / '.agents/agents/blender-agent/scripts/confirm_pcg_batch2.py']
    files += [ROOT / p for p in image_paths]
    evidence = {p.relative_to(ROOT).as_posix(): sha(p) for p in files}
    temporary = target.with_name(target.name + '.pcg2-promote.tmp')
    require(not temporary.exists(), 'Unexpected staging file')
    shutil.copyfile(candidate, temporary)
    require(sha(temporary) == expected, 'Staged copy mismatch')
    # The checked recovery preserves the old file; replace exact tested bytes.
    os.replace(temporary, target)
    require(sha(target) == expected, 'Formal bytes mismatch')
    require(all(sha(ROOT / p) == h for p, h in build['protected_hashes'].items()), 'Protected asset changed during promotion')
    delivered = dict(build, formal=target.relative_to(ROOT).as_posix(), formal_sha256=expected,
                     promoted_at=datetime.now(timezone.utc).isoformat(), evidence=evidence,
                     validation_pass_count=570, observed_preview_count=45,
                     active_catalog=CATALOG.relative_to(ROOT).as_posix(),
                     scope='Dedicated native batch-2 recipes; first batch unchanged; exact reviewed bytes')
    RECEIPT.write_text(json.dumps(delivered, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    active = dict(delivered, status='active dedicated second-batch generation',
                  type_map={str(i): x for i, x in enumerate((
                      'EA_JP_L_COURT_HOUSE', 'BR_COURTYARD_APARTMENT', 'EA_PODIUM_SINGLE_TOWER',
                      'BR_SEMI_DETACHED', 'EA_JP_DOGLEG_APARTMENT', 'BR_MODERNIST_SLAB_TOWER'))},
                  default_scene='PCG_Batch2_Generation', native_scenes=[
                      'PCG_Batch2_Live_Houses', 'PCG_Batch2_Live_Apartments', 'PCG_Batch2_Live_Towers'],
                  display_policy='Generation and Seed Comparison normalize display scale; copy native samples for metre dimensions')
    CATALOG.write_text(json.dumps(active, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(formal=delivered['formal'], sha256=expected, validation=570, observed=45)))


if __name__ == '__main__':
    main()
