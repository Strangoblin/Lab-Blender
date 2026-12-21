"""Bounded current-tool dependencies and independent-reader import boundaries.

The explicit roots include subprocess workers that Python imports cannot find.
Only their local import closure is parsed; no historical directory scan, module
execution, Blender launch, report replay or geometry evaluation is performed.
"""
import argparse
import ast
from datetime import datetime, timezone
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.core.paths import output_path, project_root, repository_path

PREFIX = '.agents/agents/blender-agent/scripts/'
ROOTS = tuple(PREFIX + name for name in (
    'pcg/pipeline/current.py', 'pcg/pipeline/freeze_sources.py',
    'pcg/pipeline/build_package.py', 'pcg/pipeline/slim_release.py',
    'pcg/pipeline/finalize_release.py', 'pcg/qa/release_validate.py',
    'pcg/qa/profile_release.py', 'pcg/qa/release_preview.py', 'pcg/qa/tool_inventory.py',
    'pcg/core/archive.py', 'pre_op_save.py', 'pcg/studies/ground_floor/build.py',
    'pcg/qa/study_validate.py', 'pcg/qa/study_preview.py',
    'pcg/studies/ground_floor/pilot.py','pcg/qa/ground_pilot_validate.py',
    'pcg/studies/ground_floor/tower_pilot.py','pcg/qa/tower_pilot_validate.py',
    'pcg/studies/ground_floor/families_pilot.py','pcg/qa/family_pilot_validate.py',
    'pcg/studies/ground_floor/arcade_apartment.py','pcg/studies/ground_floor/galleria_tower.py',
    'pcg/studies/ground_floor/terrace_house.py','pcg/studies/ground_floor/kyoto_house.py',
    'pcg/studies/ground_floor/seed_pilot.py','pcg/qa/seed_pilot_validate.py',
    'pcg/studies/ground_floor/surface_pilot.py','pcg/qa/surface_pilot_validate.py',
    'pcg/pipeline/integrate_release.py','pcg/pipeline/integration_publish.py',
    'pcg/qa/integration_validate.py', 'pcg/pipeline/normalize_showcase.py',
    'pcg/qa/showcase_validate.py'))
READERS = tuple(PREFIX + 'pcg/qa/' + name for name in
                ('release_validate.py', 'profile_release.py', 'release_preview.py', 'tool_inventory.py',
                 'study_validate.py', 'study_preview.py','ground_pilot_validate.py',
                 'tower_pilot_validate.py','family_pilot_validate.py','seed_pilot_validate.py',
                 'surface_pilot_validate.py','integration_validate.py','showcase_validate.py'))
REGISTRY = PREFIX + 'pcg/registry/recipes.v4.json'


def local_module(scripts, parts):
    """Resolve a repository Python module without importing it."""
    if not parts:
        return None
    base = scripts.joinpath(*parts)
    for candidate in (base.with_suffix('.py'), base / '__init__.py'):
        if candidate.is_file():
            return candidate
    return None


def import_targets(path, scripts):
    """Read absolute/relative imports, including `from package import child`."""
    tree = ast.parse(path.read_bytes(), filename=str(path))
    package = list(path.relative_to(scripts).with_suffix('').parts[:-1])
    found, missing = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name.split('.') for alias in node.names]
            children = ()
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if node.level > len(package):
                    missing.append({'line': node.lineno, 'module': '.' * node.level + (node.module or '')})
                    continue
                base = package[:len(package) - node.level + 1]
            else:
                base = []
            modules = [base + (node.module.split('.') if node.module else [])]
            children = [alias.name for alias in node.names if alias.name != '*']
        else:
            continue
        for parts in modules:
            target = local_module(scripts, parts)
            local_namespace = bool(parts and (parts[0] == 'pcg' or
                                              (scripts / parts[0]).exists()))
            if target is not None:
                found.append((target, node.lineno))
            elif local_namespace and not scripts.joinpath(*parts).is_dir():
                missing.append({'line': node.lineno, 'module': '.'.join(parts)})
            for child in children:
                target = local_module(scripts, [*parts, child])
                if target is not None:
                    found.append((target, node.lineno))
            # Parent package initialization is also executed by Python.
            for size in range(1, len(parts)):
                init = scripts.joinpath(*parts[:size]) / '__init__.py'
                if init.is_file():
                    found.append((init, node.lineno))
    return sorted(set(found), key=lambda item: (str(item[0]), item[1])), missing


def registry_python_roots(root, registry_name):
    """Nested Python file records and the explicit previous-registry chain.

    Bound historical QA/build documents are evidence, not current execution
    roots. Opening their entire reference graph would revive every old tool.
    """
    pending, visited, roots, bindings = [registry_name], set(), set(), []
    while pending:
        name = pending.pop()
        if name in visited:
            continue
        visited.add(name)
        document = read_json(repository_path(root, name))
        stack = [document]
        while stack:
            value = stack.pop()
            if isinstance(value, dict):
                if isinstance(value.get('path'), str) and value['path'].endswith('.py'):
                    repository_path(root, value['path'])
                    roots.add(value['path'])
                    bindings.append(value)
                previous = value.get('previous_registry')
                if isinstance(previous, dict) and isinstance(previous.get('path'), str):
                    repository_path(root, previous['path'])
                    pending.append(previous['path'])
                stack.extend(value.values())
            elif isinstance(value, list):
                stack.extend(value)
    return roots, bindings, sorted(visited)


def builder(path):
    relative = path.removeprefix(PREFIX)
    return (relative.startswith(('pcg/gn/', 'pcg/recipes/', 'pcg/studies/')) or
            (relative.startswith('pcg/pipeline/') and
             relative != 'pcg/pipeline/runtime.py'))


def inventory(root, *, roots=ROOTS, readers=READERS, registry=REGISTRY):
    root = Path(root).resolve()
    scripts = root / PREFIX
    explicit = set(roots) | set(readers)
    bound, bindings, registries = registry_python_roots(root, registry) if registry else (set(), [], [])
    pending, records, edges, violations = list(explicit | bound), {}, {}, []
    while pending:
        name = pending.pop()
        if name in records:
            continue
        path = repository_path(root, name)
        if not path.is_file() or not path.is_relative_to(scripts) or path.suffix != '.py':
            violations.append({'rule': 'missing_or_outside_python_root', 'path': name})
            continue
        records[name] = file_record(path, root=root)
        try:
            dependencies, missing = import_targets(path, scripts)
        except SyntaxError as error:
            violations.append({'rule': 'syntax_error', 'path': name, 'error': str(error)})
            continue
        for row in missing:
            violations.append({'rule': 'missing_local_import', 'path': name, **row})
        edges[name] = sorted({target.relative_to(root).as_posix() for target, _ in dependencies})
        pending.extend(edges[name])
    for expected in bindings:
        actual = records.get(expected['path'])
        if actual is None or any(actual.get(key) != expected[key] for key in ('sha256', 'bytes') if key in expected):
            violations.append({'rule': 'stale_registry_python_binding', 'path': expected['path']})
    reader_closures = {}
    for reader in readers:
        queue, seen = [(reader, [reader])], set()
        while queue:
            name, route = queue.pop()
            if name in seen:
                continue
            seen.add(name)
            if builder(name):
                violations.append({'rule': 'reader_reaches_builder', 'reader': reader,
                                   'path': name, 'import_chain': route})
            queue.extend((target, [*route, target]) for target in edges.get(name, ()))
        reader_closures[reader] = sorted(seen)
    return {'schema': 'pcg.current-tool-inventory/v1', 'passed': not violations,
            'checked_utc': datetime.now(timezone.utc).isoformat(),
            'explicit_roots': sorted(explicit), 'registry_python_roots': sorted(bound),
            'registry_documents': registries,
            'active_file_records': [records[name] for name in sorted(records)],
            'imports': [{'path': name, 'dependencies': edges[name]} for name in sorted(edges)],
            'reader_import_closures': reader_closures, 'violations': violations,
            'limits': 'Static local imports and explicit subprocess roots only. No historical report reference crawl, arbitrary dynamic-import proof, graph quality review or performance claim. Profile subprocess orchestration and the pure runtime.py process launcher are allowed; reader imports of GN, recipes, studies or other pipeline modules are forbidden.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', required=True)
    parser.add_argument('--registry', default=REGISTRY)
    args = parser.parse_args(argv)
    root = project_root()
    target = output_path(args.report, root=root, allowed_root='Data/261006-PCG/reports/refactor-step6')
    result = inventory(root, registry=args.registry)
    write_json(target, result)
    print('Current tools:', len(result['active_file_records']), 'files;', len(result['violations']), 'violations')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
