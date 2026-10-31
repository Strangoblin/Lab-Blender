"""Current eighteen-recipe bindings from two immutable native carriers.

The accepted v3 rows remain byte-bound research facts.  This parser validates
their exact preservation without rehashing every historical capture/report;
only the two native carriers are current build inputs.  New recipe data lives
in v4 and never requires rewriting the old v3 registry or its acceptance.
No builder or Blender module is imported here.
"""
import math

from pcg.core.io import read_json, record_hash, verify_file
from pcg.core.paths import project_root, repository_path
from pcg.registry.runtime_v2 import DAILY, OUTPUTS, resolve_recipe


ROOT = project_root()
DEFAULT = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v4.json'
BASE = '.agents/agents/blender-agent/scripts/pcg/registry/recipes.v3.json'
BASE_SHA256 = 'cd6502bb9630f76c9e1f6d156a6c1a75fb228b42756a9b94a5bded466a700008'
SOURCES = {
    'release': {
        'path': 'Data/261006-PCG/candidates/refactor-step6/PCG-Release-Final-v1.blend',
        'sha256': '374cbda596af5230b88075bad43e6c05c3f35371049f04f12e74c15173ba95a5',
    },
    'batch3': {
        'path': 'Data/261006-PCG/candidates/batch3-surfaces/Surface-Seeds-v2.blend',
        'sha256': '83a4079f51dbf1ad7bb39fc70d902b26ffad41fdf320c49115e6697f920a7dc0',
    },
}
TYPE_LABELS = {0: '民房 / House', 1: '公寓 / Apartment', 2: '高楼 / Tower'}
STYLE_LABELS = {0: '英伦 / British', 1: '东亚 / East Asian'}
BASIC = tuple(name for name in DAILY if not name.endswith('Seed'))
FAMILIES = {
    'BR-H': {'id': 12, 'type': 0, 'style': 0, 'typology': 3,
             'root_group': 'PCG_B3_BR_House_Detailed'},
    'EA-H': {'id': 13, 'type': 0, 'style': 1, 'typology': 3,
             'root_group': 'PCG_B3_EA_House_Detailed'},
    'BR-A': {'id': 14, 'type': 1, 'style': 0, 'typology': 1,
             'root_group': 'PCG_B3_BR_Apartment_Detailed'},
    'EA-A': {'id': 15, 'type': 1, 'style': 1, 'typology': 1,
             'root_group': 'PCG_B3_EA_Apartment_Detailed'},
    'BR-T': {'id': 16, 'type': 2, 'style': 0, 'typology': 2,
             'root_group': 'PCG_B3_BR_Tower_Detailed'},
    'EA-T': {'id': 17, 'type': 2, 'style': 1, 'typology': 2,
             'root_group': 'PCG_B3_EA_Tower_Detailed'},
}


def _record(value, expected, label, *, verify):
    if (not isinstance(value, dict)
            or any(value.get(key) != item for key, item in expected.items())
            or type(value.get('bytes')) is not int or value['bytes'] <= 0):
        raise ValueError('Immutable input identity differs: ' + label)
    # Validate the repository boundary even for a metadata-only parse.
    repository_path(ROOT, value['path'])
    if verify and not verify_file(value, root=ROOT):
        raise ValueError('Immutable input bytes differ: ' + label)


def _fixed_parameters(values):
    if not isinstance(values, dict) or set(values) != set(BASIC):
        raise ValueError('Fixed study requires exactly the six basic dimensions')
    for name, value in values.items():
        if (type(value) not in (int, float) or not math.isfinite(value)
                or value < 0 or (name != 'Roof Height' and value == 0)):
            raise ValueError('Invalid fixed study dimension: ' + name)
        if name in ('Floors', 'Units') and type(value) is not int:
            raise TypeError('Fixed floor/unit counts must be typed integers: ' + name)


def _new_row(row):
    identity = FAMILIES.get(row.get('family'))
    if identity is None or any(type(row.get(key)) is not type(value)
                               or row[key] != value for key, value in identity.items()):
        raise ValueError('Third-batch stable classification or native group differs')
    if (row.get('batch') != 3 or type(row.get('batch')) is not int
            or row.get('source_role') != 'batch3'
            or row.get('dimension_policy') != 'fixed-study-v1'
            or row.get('private_values') != {}
            or row.get('input_map') != {'Structure Seed': 'Structure Seed',
                                        'Surface Seed': 'Surface Seed'}):
        raise ValueError('Third-batch fixed-dimension/two-seed policy differs')
    fixed = row.get('fixed_parameters')
    _fixed_parameters(fixed)
    sample = row.get('sample_parameters')
    if (not isinstance(sample, dict)
            or set(sample) != {*DAILY, 'Building Type', 'Style', 'Typology'}
            or sample.get('Building Type') != TYPE_LABELS[row['type']]
            or sample.get('Style') != STYLE_LABELS[row['style']]
            or type(sample.get('Typology')) is not int
            or sample['Typology'] != row['typology']):
        raise ValueError('Third-batch sample must match the complete public classification')
    if any(type(sample[name]) is not type(value) or sample[name] != value
           for name, value in fixed.items()):
        raise ValueError('Third-batch sample dimensions differ from the fixed study')
    for name in ('Structure Seed', 'Surface Seed'):
        if type(sample[name]) is not int or not -2147483648 <= sample[name] <= 2147483647:
            raise ValueError('Third-batch seeds must be signed-int32 building constants')
    for field, labels in (('type_label', TYPE_LABELS), ('style_label', STYLE_LABELS)):
        classification = 'type' if field == 'type_label' else 'style'
        if field in row and row[field] != labels[row[classification]]:
            raise ValueError('Third-batch menu label differs: ' + field)


def validate_registry(registry, *, verify=True):
    """Validate current input identities and preserve every accepted v3 row.

    ``verify=False`` skips physical byte hashing only; structural identities,
    stable routes and the base JSON comparison remain mandatory.
    """
    if not isinstance(registry, dict) or registry.get('schema') != 'pcg.runtime-registry/v4':
        raise ValueError('Unsupported current runtime registry')
    _record(registry.get('base_registry'), {'path': BASE, 'sha256': BASE_SHA256},
            'accepted v3 registry', verify=verify)
    base = read_json(repository_path(ROOT, BASE))
    if base.get('schema') != 'pcg.runtime-registry/v3' or len(base.get('recipes', [])) != 12:
        raise ValueError('Expected the accepted twelve-row v3 registry')
    if ('source_package' in registry
            and registry['source_package'] != base.get('source_package')):
        raise ValueError('Historical source-package provenance differs')
    sources = registry.get('sources')
    if not isinstance(sources, dict) or set(sources) != set(SOURCES):
        raise ValueError('Exactly the accepted release and batch3 native carriers are required')
    for role, expected in SOURCES.items():
        _record(sources[role], expected, role, verify=verify)
    rows = registry.get('recipes')
    if (not isinstance(rows, list) or len(rows) != 18
            or record_hash(rows[:12]) != record_hash(base['recipes'])):
        raise ValueError('Preserve the complete twelve accepted rows and append six new recipes')
    ids, keys, groups, routes, families = set(), set(), set(), set(), set()
    for row in rows:
        if not isinstance(row, dict):
            raise TypeError('Recipe rows must be mappings')
        if any(type(row.get(name)) is not int for name in ('id', 'type', 'style', 'typology')):
            raise TypeError('Stable recipe classification must use typed integers')
        if row['type'] not in TYPE_LABELS or row['style'] not in STYLE_LABELS or row['typology'] < 0:
            raise ValueError('Unknown classification or negative typology')
        key, group = row.get('key'), row.get('root_group')
        route = row['type'], row['style'], row['typology']
        if (not isinstance(key, str) or not key or not isinstance(group, str) or not group
                or row['id'] in ids or key in keys or group in groups or route in routes):
            raise ValueError('Duplicate or empty stable recipe identity, native group or route')
        ids.add(row['id']); keys.add(key); groups.add(group); routes.add(route)
        if row['id'] >= 12:
            _new_row(row)
            if row['family'] in families:
                raise ValueError('Duplicate third-batch family')
            families.add(row['family'])
        elif row.get('source_role', 'release') != 'release':
            raise ValueError('Accepted recipes must use their release native carrier')
    if ids != set(range(18)) or families != set(FAMILIES):
        raise ValueError('Expected all eighteen stable identities and six new families')
    for type_id, style_id in {(r['type'], r['style']) for r in rows}:
        indices = sorted(r['typology'] for r in rows
                         if (r['type'], r['style']) == (type_id, style_id))
        if indices != list(range(len(indices))):
            raise ValueError('Non-contiguous family typology indices')
    return registry


def load_registry(path=DEFAULT, *, verify=True):
    registry = read_json(repository_path(ROOT, path))
    return validate_registry(registry, verify=verify)


def source_paths(registry, *, verify=True):
    validate_registry(registry, verify=verify)
    return {role: repository_path(ROOT, row['path']) for role, row in registry['sources'].items()}
