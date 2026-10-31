"""Register proven native candidates without duplicating frozen research data."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.paths import project_root, resolve_project_path
from pcg.registry.runtime_v2 import BASE, DAILY, validate_registry

ROOT = project_root()
REPORTS = ROOT / 'Data/261006-PCG/reports'


def previous_bindings():
    definitions = (
        (0, 'refactor-step4', 'terrace-build-v2.json', 'terrace-validation-v2.json', 'PCG_Recipe_BR_Terrace_v1', 'terrace'),
        (2, 'refactor-step3', 'semi-build-r2.json', 'semi-pilot-validation-v1.json', 'PCG_Recipe_BR_Semi_v1', 'semi_detached'),
        (7, 'refactor-step4b', 'dogleg-build-v2.json', 'dogleg-validation-02.json', 'PCG_Recipe_EA_Dogleg_v1', 'dogleg'),
        (9, 'refactor-step4c', 'slab-build-v1.json', 'slab-validation-01.json', 'PCG_Recipe_BR_Slab_v1', 'slab'),
    )
    result = {}
    for recipe_id, folder, build_name, qa_name, group, module in definitions:
        build_path, qa_path = REPORTS / folder / build_name, REPORTS / folder / qa_name
        build, qa = read_json(build_path), read_json(qa_path)
        if not build['saved'] or not qa['passed']:
            raise ValueError('An earlier pilot is not accepted')
        candidate, recovery = build['candidate'], build['recovery']
        if recipe_id == 2:
            layout = read_json(REPORTS / folder / 'semi-layout-v1.json')
            candidate, recovery = layout['candidate'], layout['recovery']
        plan = build['address_plan']
        if recipe_id == 9:
            plan_path = REPORTS / 'refactor-step5' / 'recipe9-registered-plan.json'
            if plan_path.exists():
                if read_json(plan_path) != plan:
                    raise ValueError('Registered immutable slab plan differs')
            else:
                write_json(plan_path, plan)
            plan = file_record(plan_path)
        result[recipe_id] = {'id': recipe_id, 'root_group': group, 'candidate': candidate, 'recovery': recovery,
            'compiler': file_record(SCRIPTS / 'pcg/recipes' / (module + '.py')),
            'capture': build['graph_capture'], 'plan': plan,
            'build_report': file_record(build_path), 'qa_report': file_record(qa_path)}
    return result


def register(deliveries, output):
    base = read_json(ROOT / BASE)
    entries = previous_bindings()
    for path in deliveries:
        delivery = read_json(resolve_project_path(path, ROOT))
        for row in delivery['recipes']:
            if row['id'] in entries:
                raise ValueError('Duplicate native implementation binding')
            entries[row['id']] = row
    rows = []
    for original in base['recipes']:
        row = dict(entries[original['id']])
        # Delivery-local compiler keys cannot replace the stable catalogue key.
        row.update({key: original[key] for key in ('id', 'type', 'style', 'typology', 'batch', 'source_id', 'key')})
        row['input_map'] = {name: ('Footprint ' + name if original['batch'] == 2 and name in ('Width', 'Depth') else name)
                            for name in DAILY}
        row['private_values'] = {'Building Type': original['source_id']}
        if original['batch'] == 1:
            row['private_values'].update({'Profile': original['source_id'], 'Details': True, 'Wing': True,
                'Variation': True, 'Structure Variation': True, 'Wing Mode': 1,
                **{name + ' Mode': 0 for name in ('Roof', 'Bay', 'Balcony', 'Gables', 'Eaves', 'Setback', 'Mechanical', 'Density')}})
        rows.append(row)
    registry = {'schema': 'pcg.runtime-registry/v2', 'created_utc': datetime.now(timezone.utc).isoformat(),
        'status': 'Native implementation bindings; publication is a separate byte-bound assembly action.',
        'research_registry': file_record(ROOT / BASE), 'source': base['artifacts'][0],
        'recipes': rows, 'delivery_records': [file_record(resolve_project_path(p, ROOT)) for p in deliveries],
        'registrar': file_record(__file__)}
    validate_registry(registry)
    write_json(output, registry)
    return registry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--delivery', action='append', required=True)
    parser.add_argument('--output', default='.agents/agents/blender-agent/scripts/pcg/registry/recipes.v2.json')
    args = parser.parse_args()
    output = resolve_project_path(args.output, ROOT)
    if output.parent != SCRIPTS / 'pcg/registry' or output.exists():
        raise ValueError('Use a fresh runtime registry in the shared registry directory')
    registry = register(args.delivery, output)
    print('Registered native recipes:', len(registry['recipes']))


if __name__ == '__main__':
    main()
