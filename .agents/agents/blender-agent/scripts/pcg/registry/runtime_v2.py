"""Minimal runtime registry linked to immutable research facts and proofs.

Classification is pure data. Graph builders and independent readers can share
this parser without importing one another or the historical business code.
"""
from pathlib import Path

from pcg.core.io import read_json, verify_file
from pcg.core.paths import project_root, resolve_project_path

ROOT = project_root()
BASE = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v1.json'
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
DAILY = ('Width', 'Depth', 'Floors', 'Floor Height', 'Roof Height', 'Units', 'Surface Seed', 'Structure Seed')


def validate_registry(registry, *, verify=True):
    if registry.get('schema') != 'pcg.runtime-registry/v2':
        raise ValueError('Unsupported runtime registry')
    base_record = registry['research_registry']
    if base_record['path'] != BASE or (verify and not verify_file(base_record)):
        raise ValueError('Immutable research registry binding differs')
    original = read_json(ROOT / BASE)
    expected = {r['id']: r for r in original['recipes']}
    rows = registry['recipes']
    if len(rows) != len(expected) or {r['id'] for r in rows} != set(expected):
        raise ValueError('Runtime registry must cover every stable recipe exactly once')
    keys = set()
    groups = set()
    for row in rows:
        identity = expected[row['id']]
        for field in ('type', 'style', 'typology', 'batch', 'source_id', 'key'):
            if row[field] != identity[field]:
                raise ValueError('Stable classification identity changed: ' + str(row['id']))
        key = row['type'], row['style'], row['typology']
        if key in keys or row['root_group'] in groups:
            raise ValueError('Duplicate route or native group')
        keys.add(key); groups.add(row['root_group'])
        if set(row['input_map']) != set(DAILY):
            raise ValueError('Incomplete public-to-native parameter map')
        for field in ('candidate', 'recovery', 'compiler', 'capture', 'plan', 'build_report', 'qa_report'):
            if verify and not verify_file(row[field]):
                raise ValueError('Stale runtime binding ' + field + ': ' + str(row['id']))
        if row['candidate']['sha256'] != row['recovery']['sha256']:
            raise ValueError('Candidate recovery mismatch')
    for type_id, style_id in {(r['type'], r['style']) for r in rows}:
        indices = sorted(r['typology'] for r in rows if (r['type'], r['style']) == (type_id, style_id))
        if indices != list(range(len(indices))):
            raise ValueError('Non-contiguous family typology indices')
    return original


def load_registry(path, *, verify=True):
    registry = read_json(resolve_project_path(path, ROOT))
    validate_registry(registry, verify=verify)
    return registry


def resolve_recipe(rows, type_id, style_id, requested):
    family = sorted((r for r in rows if (r['type'], r['style']) == (type_id, style_id)), key=lambda r: r['typology'])
    if not family:
        raise ValueError('Unknown classification family')
    if type(requested) is not int:
        raise TypeError('Typology must use the typed integer input')
    index = max(0, min(len(family) - 1, requested))
    return family[index], index != requested
