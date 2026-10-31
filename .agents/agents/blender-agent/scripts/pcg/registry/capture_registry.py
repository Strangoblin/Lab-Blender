"""Capture a draft registry from the accepted file, without evaluating or saving it.

Run with Blender --background <accepted.blend> --python this_file -- --out <json>.
The draft records observed legacy contracts; it does not build or replace nodes.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import sys

import bpy

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
SCRIPTS = ROOT / '.agents/agents/blender-agent/scripts'
PACKAGE = ROOT / 'Data/261006-PCG'
CATALOG = PACKAGE / 'catalogs/261006-PCG.type-style.catalog.json'
TWO_LAYERS = PACKAGE / 'catalogs/261006-PCG.two-layers.catalog.json'
MIDDLE = PACKAGE / 'catalogs/261011-PCG.middle-v2.catalog.json'


def relative(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def literal_constant(filename, name):
    tree = ast.parse((SCRIPTS / filename).read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError((filename, name))


def simple(value):
    if isinstance(value, bpy.types.ID):
        return {'datablock': value.name, 'type': value.bl_rna.identifier}
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if hasattr(value, 'to_dict'):
        return {str(k): simple(v) for k, v in value.to_dict().items()}
    try:
        return [simple(v) for v in value]
    except TypeError:
        return str(value)


def custom(data):
    result = {}
    for key in sorted(data.keys()):
        if key == '_RNA_UI':
            continue
        value = simple(data[key])
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (ValueError, TypeError):
                pass
        result[key] = value
    return result


def interface(tree):
    result = []
    for sock in tree.interface.items_tree:
        if sock.item_type != 'SOCKET':
            continue
        record = {'name': sock.name, 'direction': sock.in_out, 'type': sock.socket_type,
                  'identifier': sock.identifier, 'description': sock.description}
        for key in ('default_value', 'min_value', 'max_value', 'force_non_field'):
            if hasattr(sock, key):
                record[key] = simple(getattr(sock, key))
        result.append(record)
    return result


def socket_source(sock):
    if not sock.is_linked:
        return {'default': simple(getattr(sock, 'default_value', None))}
    result = []
    for link in sock.links:
        node = link.from_node
        item = {'node': node.name, 'node_type': node.bl_idname,
                'label': node.label, 'socket': link.from_socket.name}
        if node.bl_idname == 'FunctionNodeInputInt':
            item['constant_int'] = node.integer
        result.append(item)
    return {'links': result}


def random_nodes(tree):
    result = []
    for node in tree.nodes:
        if node.bl_idname != 'FunctionNodeRandomValue':
            continue
        result.append({'node': node.name, 'label': node.label, 'type': node.data_type,
                       'inputs': {sock.name: socket_source(sock) for sock in node.inputs
                                  if sock.enabled and sock.name in ('Min', 'Max', 'ID', 'Seed', 'Probability')}})
    return result


def host_role_nodes(tree):
    result = {}
    for node in tree.nodes:
        if node.bl_idname != 'GeometryNodeStoreNamedAttribute':
            continue
        name = node.inputs['Name']
        if name.is_linked or name.default_value not in ('host_role', 'pcg2_host_role'):
            continue
        values = [sock for sock in node.inputs if sock.name == 'Value' and sock.enabled]
        value = socket_source(values[0]) if len(values) == 1 else None
        signature = json.dumps([name.default_value, value], sort_keys=True)
        record = result.setdefault(signature, {'attribute': name.default_value, 'value': value,
                                                'occurrences': 0, 'sample_nodes': []})
        record['occurrences'] += 1
        if len(record['sample_nodes']) < 3:
            record['sample_nodes'].append({'node': node.name, 'label': node.label})
    return list(result.values())


def source_callsites(filename, function_name):
    source = (SCRIPTS / filename).read_text(encoding='utf-8')
    tree = ast.parse(source)
    records = []
    for definition in tree.body:
        if not isinstance(definition, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for node in ast.walk(definition):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == function_name:
                records.append({'function': definition.name, 'line': node.lineno,
                                'expression': ast.get_source_segment(source, node)})
    return records


def source_reference(filename, symbols):
    return {'path': relative(SCRIPTS / filename), 'sha256': sha(SCRIPTS / filename),
            'symbols': symbols}


def research_reference(filename, sections=None):
    path = ROOT / '.agents/agents/blender-agent/references' / filename
    text = path.read_text(encoding='utf-8')
    return {'path': relative(path), 'sha256': sha(path), 'sections': sections or [],
            'urls_recorded_in_document': sorted(set(re.findall(r'https?://[^\s)]+', text))),
            'scope': 'Existing research text; not a new web/model verification.'}


def asset_record(obj):
    record = {'object': obj.name, 'object_type': obj.type, 'metadata': custom(obj),
              'library': simple(obj.library), 'collections': sorted(c.name for c in obj.users_collection)}
    if obj.type == 'MESH':
        mesh = obj.data
        content = {'positions': [list(v.co) for v in mesh.vertices],
                   'faces': [list(p.vertices) for p in mesh.polygons],
                   'material_indices': [p.material_index for p in mesh.polygons],
                   'materials': [m.name if m else None for m in mesh.materials]}
        record.update(mesh=mesh.name, vertices=len(mesh.vertices), faces=len(mesh.polygons),
                      materials=content['materials'],
                      stored_mesh_sha256=hashlib.sha256(json.dumps(content, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
                      stored_mesh_hash_scope='Ordered raw positions/faces/material indices/material names; excludes evaluated geometry and attributes.',
                      attributes=[{'name': a.name, 'type': a.data_type, 'domain': a.domain} for a in mesh.attributes])
    return record


def effective_contract(batch, pid):
    if batch == 1 and pid < 4:
        limits = {
            'Units': {'clamp': [1, [8, 1, 6, 1][pid]]},
            'Floors': {'clamp': [1, [4, 1, 2, 3][pid]]},
            'Width': {'clamp_expression': ['effective Units * ' + str([4.3, 6.5, 4.6, 5.4][pid]),
                                          'effective Units * ' + str([7., 13., 8., 10.][pid])]},
            'Depth': {'clamp': [[6., 4.5, 8., 5.4][pid], [14., 8., 18., 10.][pid]]},
            'Floor Height': {'clamp': [[2.6, 2.8, 2.5, 2.6][pid], [3.6, 3.8, 3.2, 3.6][pid]]},
            'Roof Height': {'clamp': [[.9, 2., .8, 1.1][pid], [3., 4., 2., 2.8][pid]]}}
        return {'parameters': limits, 'source': source_reference('pcg_lowrise_profiles.py', ['_parameters']),
                'derived': {'unit_frontage': 'effective Width / effective Units'},
                'scope': 'Current clamp rules, transcribed from source; raw requests remain unchanged.'}
    if batch == 1:
        return {'parameters': {'Width': {'clamp': [8., 120.]}, 'Depth': {'clamp': [6., 100.]},
                               'Floors': {'clamp': [2, 100]}, 'Floor Height': {'clamp': [2.5, 6.]},
                               'Units': {'effective_constant': 1},
                               'Roof Height': {'usage': 'Reported in frame_rise; tower geometry derives necessary roof edges and service heights from Floor Height.'}},
                'source': source_reference('pcg_structures_towers.py', ['_parameters', '_build', '_essential']),
                'scope': 'Whole-building tower clamp rules; dimensions of top setback/mechanical room are derived.'}
    base = {0: (9., 16., 9., 16., 2, 3, 2.65, 3.2, .4, 1.6),
            1: (22., 42., 20., 36., 3, 6, 2.9, 3.6, 1.8, 3.6),
            2: (26., 48., 20., 36., 8, 30, 3., 3.8, .6, 2.),
            3: (11.5, 18., 8., 13., 1, 3, 2.65, 3.2, 1.5, 3.),
            4: (20., 38., 15., 27., 3, 7, 2.8, 3.4, .4, 1.2),
            5: (24., 42., 9., 14., 9, 30, 2.8, 3.4, .6, 1.8)}[pid]
    names = ('Width', 'Depth', 'Floors', 'Floor Height', 'Roof Height')
    parameters = {name: {'clamp': list(base[i * 2:i * 2 + 2])} for i, name in enumerate(names)}
    parameters['Units'] = {'clamp': [1, 12]}
    overrides = {
        0: {'Floors': 'clamp(core Floors, 2, 3)', 'Units': 'Garden opening group hint clamp(core Units,2,5); capacity also constrains bay count.',
            'Roof Height': 'State-dependent shed rises: clamp(core rise,.65,1.05) or clamp(core rise*1.45,1.2,1.65); true flat variant uses its own roof/parapet geometry.'},
        1: {'Roof Height': 'min(core rise, viable wing roof run * 1.18)',
            'Units': 'Facade bay-density hint, not household count; length/pitch/capacity determine actual bays.'},
        2: {'Width': 'clamp(core Width,22,70)', 'Depth': 'clamp(core Depth,17,46)',
            'Floor Height': 'clamp(core Floor Height,2.8,4.2)', 'Floors': 'clamp(core Floors,6,60)',
            'Roof Height': 'Crown scale clamp(core rise,.6,1.4)',
            'Units': 'Tower bay-density hint: tower pitch clamp(tower_width/core Units,2.5,3.7).'},
        3: {'Depth': 'clamp(core Depth,7,core Width*.80)', 'Floors': 'clamp(core Floors,2,3)',
            'Roof Height': 'clamp(core rise,1.65,2.65)', 'Units': 'Fixed households=2; requested Units does not change household count.'},
        4: {'Roof Height': 'Flat parapet clamp(core rise,.45,.95); pitched state clamp(core rise*2.1,1.25,2.0); deep-eave state has its own necessary structure.',
            'Units': 'Facade bay-density hint; actual living bays derived from main and return lengths.'},
        5: {'Width': 'clamp(core Width,19,65)', 'Depth': 'clamp(core Depth,7.2,effective Width*.39)',
            'Floor Height': 'clamp(core Floor Height,2.7,3.6)', 'Floors': 'clamp(core Floors,6,45)',
            'Roof Height': 'Crown height multiplier clamp(core rise,.6,1.4)',
            'Units': 'Dwelling-pair density hint clamp(core Units*.4,3,8), not exact household count.'}}[pid]
    module = 'pcg_batch2_' + ('houses_v2.py' if pid in (0, 3) else 'apartments_v2.py' if pid in (1, 4) else 'towers_v2.py')
    return {'parameters': parameters, 'core_source': source_reference('pcg_batch2_core_v2.py', ['parameters']),
            'recipe_post_core_rules': overrides, 'recipe_source': source_reference(module, []),
            'scope': 'Core clamps occur first. Later recipe clamps cannot widen already clamped input. Derived geometry has further local bounds, recorded in node metadata/source.'}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', default=relative(Path(__file__).with_name('recipes.v1.json')))
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    blend = Path(bpy.data.filepath).resolve()
    expected = PACKAGE / '261006-PCG.blend'
    if blend != expected.resolve():
        raise RuntimeError('Registry snapshot requires the current accepted main file: ' + str(expected))
    out = (ROOT / args.out).resolve()
    out.relative_to(ROOT)
    if out.suffix != '.json':
        raise ValueError('Only a JSON report may be written.')
    catalog = read(CATALOG)
    before_hash = sha(blend)
    if before_hash != catalog['candidate_sha256']:
        raise RuntimeError('Accepted artifact hash differs from the classification catalog; inspect the changed release before capturing.')
    source_rows = literal_constant('pcg_type_style.py', 'ROWS')
    actual_rows = [(r['type'], r['style'], r['typology'], r['batch'], r['source_id'], r['label']) for r in catalog['recipes']]
    if actual_rows != list(source_rows):
        raise RuntimeError('Classification catalog identities differ from frozen source ROWS.')
    two = read(TWO_LAYERS)
    middle = read(MIDDLE)
    family_keys = literal_constant('pcg_lowrise_variation.py', 'FAMILY_KEYS')
    profile_families = literal_constant('pcg_lowrise_variation.py', 'PROFILE_FAMILIES')
    first_roles = literal_constant('pcg_structure_core.py', 'ROLE_IDS')
    first_families = literal_constant('pcg_structure_core.py', 'FAMILY_IDS')
    first_labels = literal_constant('pcg_structure_core.py', 'LABELS')
    second_ids = literal_constant('pcg_batch2_core_v2.py', 'IDS')
    templates = {0: 'reference-br-terrace-research.md', 1: 'reference-br-cottage-research.md',
                 2: 'reference-ea-houses-research.md', 3: 'reference-ea-houses-research.md',
                 4: 'reference-br-tower-research.md', 5: 'building-pcg-standardization.md'}
    second_research = {0: 'reference-batch2-houses-research.md', 3: 'reference-batch2-houses-research.md',
                       1: 'reference-batch2-apartments-research.md', 4: 'reference-batch2-apartments-research.md',
                       2: 'reference-batch2-towers-research.md', 5: 'reference-batch2-towers-research.md'}
    assets = {}
    recipes = []
    for row in catalog['recipes']:
        record = {k: v for k, v in row.items() if k != 'parameters'}
        batch, pid = row['batch'], row['source_id']
        name = ('PCGS_Profile_0' + str(pid) + '_' + first_labels[pid]) if batch == 1 else 'PCG2V2_' + second_ids[pid]
        tree = bpy.data.node_groups[name]
        metadata = custom(tree)
        record['key'] = ('batch1_' + first_labels[pid] if batch == 1 else second_ids[pid]).lower()
        record['source'] = {'artifact': relative(blend), 'source_engine': 'PCG_Building_TwoLayers' if batch == 1 else 'PCG_Building_Batch2',
                            'inner_engine': 'PCG_Building_Structures' if batch == 1 else None,
                            'leaf_group': name, 'observed_nodes': len(tree.nodes), 'observed_links': len(tree.links),
                            'subgroups': sorted({n.node_tree.name for n in tree.nodes if n.bl_idname == 'GeometryNodeGroup' and n.node_tree})}
        module = ('pcg_structures_terrace_suburban.py' if pid in (0, 3) else 'pcg_structures_cottage_machiya.py' if pid in (1, 2) else 'pcg_structures_towers.py') if batch == 1 else (
                  'pcg_batch2_houses_v2.py' if pid in (0, 3) else 'pcg_batch2_apartments_v2.py' if pid in (1, 4) else 'pcg_batch2_towers_v2.py')
        record['rule_sources'] = [source_reference(module, ['build_profiles']),
                                   source_reference('pcg_structure_core.py' if batch == 1 else 'pcg_batch2_core_v2.py',
                                                    ['parameters', 'resolve', 'surface_category', 'finish'] if batch == 1 else ['parameters', 'structure_choice', 'random', 'facade', 'host', 'finish'])]
        record['accepted_sample_requested_parameters'] = row['parameters']
        record['accepted_sample_parameter_source'] = relative(CATALOG)
        record['parameter_contract'] = effective_contract(batch, pid)
        record['leaf_interface'] = interface(tree)
        record['observed_group_metadata'] = metadata
        if batch == 1:
            states = metadata['pcgs_grammar_json']
            record['middle_states'] = {'declaration_source': name + '[pcgs_grammar_json]', 'states': states,
                                       'baseline_id': metadata.get('pcgs_baseline_id'),
                                       'availability': 'Candidates are filtered by locks and per-state min/max capacity fields before weighted selection.',
                                       'hidden_public_defaults': two['hidden_defaults'],
                                       'coverage_note': 'All declared grammar rows are legal-state declarations, not proof that every row is reachable at all dimensions or with each public seed.'}
            record['surface_families'] = ({key: list(family_keys[key]) for key in profile_families[pid]} if pid < 4 else
                                         {'BR_Concrete' if pid == 4 else 'Common_Curtain': metadata.get('pcgs_tower_parts_json', [])})
            if pid == 1:
                record['surface_families']['BR_StoneHoodmould'] = list(family_keys['BR_StoneHoodmould'])
            record['compatibility'] = {'family_codes': metadata.get('pcg_host_family_codes_json', first_families),
                                        'policy': 'Resolved structure publishes actual openings/roof/support hosts; standard assemblies use nominal installation dimensions, not full bounding boxes.',
                                        'details': metadata.get('limitations', [])}
        else:
            sample = next(s for s in middle['samples'] if s['id'] == pid)
            options = metadata['pcg2_structure_options']
            record['middle_states'] = {'declaration_source': name + '[pcg2_structure_options]',
                                       'states': [{'id': i, 'description': label} for i, label in enumerate(options)],
                                       'representatives': sample['representatives'], 'representatives_source': relative(MIDDLE),
                                       'availability': 'One structure draw chooses an entire compatible state after core dimensions are constrained.',
                                       'coverage_note': 'Representative state values are accepted catalog measurements at its stated parameters, not continuous-range certification.'}
            record['surface_families'] = {'policy': 'Native recipe-defined compatible frames, grille/transom, screens, trim and coordinated material expression.',
                                          'registered_asset_family_ids': None,
                                          'scope': 'Second batch has no complete shared family registry; observed dependencies and random nodes below are the baseline.'}
            record['compatibility'] = {'fixed_relationships': metadata.get('pcg2_relationships', []),
                                        'characteristic_constraints': metadata.get('pcg2_characteristic_constraints', []),
                                        'policy': metadata.get('pcg2_fixed_frame_policy'),
                                        'scope': 'Existing rule metadata; further local constraints remain in the recipe source.'}
        record['random_contract'] = {'nodes': random_nodes(tree),
                                     'structure_id_formula': '200000 + source_id*1000 + 17' if batch == 1 else '8100 + source_id',
                                     'structure_algorithm': 'Conditional weighted float draw; preserve candidate order and weights.' if batch == 1 else 'floor(RandomValue(0,count-.00001)); preserve original source_id salt.',
                                     'surface_id_formula': '10000 + source_id*1000 + channel*37' if batch == 1 else 'Per-recipe explicit IDs; see observed linked constants.',
                                     'seed_mapping': {'Surface Seed': 'Seed' if batch == 1 else 'Surface Seed', 'Structure Seed': 'Structure Seed'},
                                     'migration_policy': 'Preserve these original source_id/channel/salt mappings; stable classified recipe_id must not replace their numeric identities.'}
        asset_names = set()
        for node in tree.nodes:
            if node.bl_idname == 'GeometryNodeObjectInfo':
                obj = node.inputs['Object'].default_value
                if obj:
                    asset_names.add(obj.name)
                    if obj.name not in assets:
                        assets[obj.name] = asset_record(obj)
        record['asset_dependencies'] = sorted(asset_names)
        record['host_contract'] = {'schema': 'pcg' if batch == 1 else 'pcg2',
                                    'fields': metadata.get('pcgs_host_contract_json') if batch == 1 else ['pcg2_host_role', 'pcg2_host_id', 'pcg2_nominal_size', 'pcg2_orientation', 'pcg2_position'],
                                    'identity_policy': 'Profile/facade/floor/semantic-column encoding for towers; explicit unit/slot identities for low rise.' if batch == 1 else 'finish() overwrites pcg2_host_id with final assembled Index; stable semantic addressing is future work.',
                                    'role_codes': first_roles if batch == 1 else None,
                                    'role_code_scope': 'First-batch shared codes.' if batch == 1 else 'Recipe-local meanings; do not infer equivalence with first-batch numeric roles.'}
        record['host_contract']['observed_role_attribute_nodes'] = host_role_nodes(tree)
        if batch == 2:
            record['host_contract']['core_role_interpretations'] = {'0': 'Blank facade/diagnostic carrier', '1': 'Window opening', '2': 'Door opening'}
            record['host_contract']['recipe_role_callsites'] = source_callsites(module, 'host')
            record['host_contract']['callsites_scope'] = 'Literal original host calls in this shared recipe module; function name distinguishes which recipe/helper uses a role. Final IDs are overwritten in finish().'
        record['research'] = [research_reference(templates[pid] if batch == 1 else second_research[pid]),
                              research_reference('building-pcg-standardization.md' if batch == 1 else 'building-pcg-batch2-middle-v2.md')]
        record['provenance_scope'] = 'Locally created/stylized geometry with nominal typological dimensions. Research sources support characteristic relationships; no survey accuracy or new external-model verification is claimed.'
        if batch == 1 and pid == 5:
            record['provenance_exclusion'] = 'Shanghai World Financial Center is historical research only; its landmark body/crown must not supply the active generic curtain-tower grammar or parts.'
        recipes.append(record)
    artifact_roles = [(PACKAGE / '261006-PCG.blend', 'release', '12 complete recipes; batch1 middle baseline is here.'),
                      (PACKAGE / 'references/261006-PCG-References.blend', 'batch1-study', 'Earlier prototype/standard-parts/surface study; not batch1 middle behavior baseline.'),
                      (PACKAGE / 'references/261011-PCG-References.blend', 'batch2-study', 'Fixed second-batch prototypes and six complete recipes with three middle states each.'),
                      (PACKAGE / 'backups/261006-PCG_before-type-style_29028bfa.blend', 'batch1-middle-recovery', 'Exact accepted standalone two-layer baseline before classified integration.')]
    code_snapshot = PACKAGE / 'manifests/261006-PCG.type-style.source-snapshot.json'
    report = {'schema': 'lab-b.pcg.recipe-registry-draft', 'schema_version': 1, 'status': 'step1 observed draft; not runtime authority',
              'capture_blender_version': bpy.app.version_string, 'capture_factory_startup': '--factory-startup' in sys.argv,
              'capture_action': 'Read raw datablocks only; no geometry evaluation, node mutation or blend save.',
              'authority': {'classification': relative(SCRIPTS / 'pcg_type_style.py'), 'classification_sha256': sha(SCRIPTS / 'pcg_type_style.py'),
                            'recipe_fixture_catalog': relative(CATALOG), 'recipe_fixture_catalog_sha256': sha(CATALOG)},
              'public_contract': {'master': 'PCG_Building_Typologies', 'interface': interface(bpy.data.node_groups['PCG_Building_Typologies']),
                                  'classification_policy': 'Type -> Style -> explicit local Typology; clamp within available family; switching classification does not reset dimensions.',
                                  'dimension_semantics': 'Width/Depth describe the principal source domain, not complete eave/wing/attachment bounding box.',
                                  'source_parameter_mapping': {'batch1': {'Width': 'Width', 'Depth': 'Depth', 'Surface Seed': 'Surface Seed', 'Structure Seed': 'Structure Seed', 'Building Type': 'source_id'},
                                                               'batch2': {'Width': 'Footprint Width', 'Depth': 'Footprint Depth', 'Surface Seed': 'Surface Seed', 'Structure Seed': 'Structure Seed', 'Building Type': 'source_id'}},
                                  'batch1_source_engine_to_leaf_mapping': two['public_mapping'],
                                  'stable_id_policy': 'Keep recipe_id 0..11 and local indices; append new identities without reassigning.'},
              'artifacts': [{'path': relative(path), 'sha256': sha(path), 'role': role, 'scope': scope} for path, role, scope in artifact_roles],
              'source_snapshot': {'path': relative(code_snapshot), 'sha256': sha(code_snapshot)},
              'material_contract': {'legacy_roles_in_order': ['wall', 'roof', 'trim', 'wood', 'metal', 'glass', 'door', 'base', 'secondarywall'],
                                    'scope': 'Asset conventions; current palette/cap implementations still infer some dependencies from node trees and slots.'},
              'recipes': recipes, 'assets': assets,
              'coverage': {'recipes': len(recipes), 'batch1_declared_states': sum(len(r['middle_states']['states']) for r in recipes if r['batch'] == 1),
                           'batch2_declared_states': sum(len(r['middle_states']['states']) for r in recipes if r['batch'] == 2)},
              'limitations': ['This registry is a frozen observation/draft. It does not yet generate menus/catalogs/graphs.',
                              'Parameter formulas are source transcriptions; node metadata and accepted measured state fixtures are retained separately.',
                              'First-batch full legal grammar fixtures may use hidden locks; public seed coverage must be distinguished from forced-state coverage.',
                              'Host schema differences and missing second-batch semantic addressing are recorded as debt, not silently normalized.',
                              'No performance, evaluated geometry, contacts, or new visual acceptance is claimed by this raw inventory.']}
    behavior_path = PACKAGE / 'baselines/refactor-step1/behavior.json'
    if behavior_path.is_file():
        report['measured_behavior_notes'] = {
            'source': {'path': relative(behavior_path), 'sha256': sha(behavior_path)},
            'surface_isolation': '24 public surface changes preserve Body/Essential/Hosts nonmaterial geometry and Hosts semantics. First-batch Body/Essential inherited appearance metadata can change (13 comparisons); preserve that legacy behavior during extraction.',
            'quality_debt': 'Japanese Suburban hidden forced grammar 8 (flat roof, no balcony or wing) has a referenced empty material slot in Geometry/Details/Essential Structure. This is recorded behavior, not quality certification or a repaired source.',
            'scope': 'Prior read-only behavior capture; this raw registry collector does not evaluate geometry.'}
    report['inventory_tool'] = {'path': relative(__file__), 'sha256': sha(__file__)}
    assert report['coverage'] == {'recipes': 12, 'batch1_declared_states': 50, 'batch2_declared_states': 18}, report['coverage']
    if sha(blend) != before_hash:
        raise RuntimeError('Source file changed during capture; no registry written.')
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'out': relative(out), 'coverage': report['coverage'], 'assets': len(assets), 'file_unchanged_sha256': sha(blend)}))


if __name__ == '__main__':
    main()
