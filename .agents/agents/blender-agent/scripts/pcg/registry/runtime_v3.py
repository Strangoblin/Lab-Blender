"""Current runtime bindings with immutable, physically relocated legacy inputs.

The research registry and logical source retain their accepted provenance.
Only source_paths resolves the preserved physical files; production filenames
are never opened while resolving current compiler inputs.
"""
from pcg.core.io import read_json, verify_file
from pcg.core.paths import project_root, repository_path
from pcg.registry import runtime_v2

ROOT = project_root()
DEFAULT = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v3.json'
SOURCE_DIRECTORY = 'Data/261006-PCG/sources/legacy-v1'
ROLES = ('release', 'batch1-study', 'batch2-study')
DAILY, OUTPUTS, resolve_recipe = runtime_v2.DAILY, runtime_v2.OUTPUTS, runtime_v2.resolve_recipe


def validate_source_package(package, originals, *, root=None, verify=True):
    root = ROOT if root is None else root
    if package.get('schema') != 'pcg.legacy-source-package/v1':
        raise ValueError('Unsupported immutable source package')
    entries = package.get('sources', [])
    expected = {row['role']: row for row in originals[:3]}
    if set(expected) != set(ROLES) or len(entries) != 3 or {r['role'] for r in entries} != set(ROLES):
        raise ValueError('Exactly three original source roles are required')
    paths = {}
    for row in entries:
        role = row['role']; original = expected[role]
        if any(row['original'].get(key) != original.get(key) for key in ('path', 'sha256')):
            raise ValueError('Original source identity differs: ' + role)
        frozen = row['frozen']
        if frozen['path'] != SOURCE_DIRECTORY + '/' + role + '.blend':
            raise ValueError('Immutable source destination differs: ' + role)
        if (frozen['sha256'] != original['sha256']
                or frozen.get('bytes') != row['original'].get('bytes')
                or type(frozen.get('bytes')) is not int or frozen['bytes'] < 0
                or (verify and not verify_file(frozen, root=root))):
            raise ValueError('Immutable source bytes differ: ' + role)
        paths[role] = repository_path(root, frozen['path'])
    if len(set(paths.values())) != 3:
        raise ValueError('Immutable source paths collide')
    return paths


def validate_registry(registry, *, verify=True):
    if registry.get('schema') != 'pcg.runtime-registry/v3':
        raise ValueError('Unsupported current runtime registry')
    research = runtime_v2.validate_registry({**registry, 'schema': 'pcg.runtime-registry/v2'}, verify=verify)
    if registry['source'] != research['artifacts'][0]:
        raise ValueError('Logical source provenance changed')
    if verify and not verify_file(registry['source_package']):
        raise ValueError('Stale immutable source package manifest')
    package = read_json(repository_path(ROOT, registry['source_package']['path']))
    validate_source_package(package, research['artifacts'], verify=verify)
    return research


def load_registry(path=DEFAULT, *, verify=True):
    registry = read_json(repository_path(ROOT, path))
    validate_registry(registry, verify=verify)
    return registry


def source_paths(registry):
    research = validate_registry(registry)
    package = read_json(repository_path(ROOT, registry['source_package']['path']))
    return validate_source_package(package, research['artifacts'])
