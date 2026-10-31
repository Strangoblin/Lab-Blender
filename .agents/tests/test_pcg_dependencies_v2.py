"""Offline AST audit of the step-3 toolchain, preserving step-2 evidence.

Reuses the historical checker in memory with an extended allowlist/policy;
does not modify its byte-bound source or import any production implementation.
Known dynamic import aliases are resolved, opaque import identities rejected.
This is a dependency lint, not a security sandbox for arbitrary Python.
"""
import argparse
import ast
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
import unittest

import test_pcg_dependencies as historical


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / '.agents/agents/blender-agent/scripts'
PCG = SCRIPTS / 'pcg'
ACTIVE_DIRS = ('core', 'gn', 'adapters', 'pipeline', 'recipes')
QA_NAMES = ('validate_current_flow.py', 'validate_contract_lab.py',
            'quality.py', 'validate_semi_pilot.py')
DYNAMIC_IMPORTS = {'__import__', 'builtins.__import__', 'importlib.import_module',
                   'importlib.util.spec_from_file_location'}


@contextmanager
def extended_policy():
    old_dirs, old_qa, old_forbidden = historical.ACTIVE_DIRS, historical.QA_NAMES, historical._forbidden

    def forbidden(imported, *, qa, old):
        reason = old_forbidden(imported, qa=qa, old=old)
        if reason:
            return reason
        parts = imported.split('.')
        if qa and len(parts) >= 3 and parts[:2] == ['pcg', 'pipeline'] and parts[2].startswith('build_'):
            return 'independent reader imports a generator entry'
        if any(part == 'capture_modules' for part in parts):
            return 'legacy module capture entry'
        return None

    historical.ACTIVE_DIRS, historical.QA_NAMES, historical._forbidden = ACTIVE_DIRS, QA_NAMES, forbidden
    try:
        yield forbidden
    finally:
        historical.ACTIVE_DIRS, historical.QA_NAMES, historical._forbidden = old_dirs, old_qa, old_forbidden


def dependency_violations(source, module, *, reader=False, old=None):
    old = historical.legacy_names() if old is None else set(old)
    with extended_policy() as forbidden:
        issues = historical.dependency_violations(source, module, qa=reader, old=old)
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return issues
        origins = {'__import__': '__import__', '__builtins__': 'builtins'}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    origins[alias.asname or alias.name.split('.')[0]] = alias.name if alias.asname else alias.name.split('.')[0]
            elif isinstance(node, ast.ImportFrom):
                name = node.module or ''
                if node.level:
                    try:
                        name = historical._resolve_relative(module, name, node.level)
                    except ValueError:
                        continue
                for alias in node.names:
                    origins[alias.asname or alias.name] = name + '.' + alias.name

        def identity(node):
            if isinstance(node, ast.Name):
                return origins.get(node.id)
            if isinstance(node, ast.Attribute):
                parent = identity(node.value)
                return parent + '.' + node.attr if parent else None
            if isinstance(node, ast.Subscript):
                parent, attribute = identity(node.value), node.slice
                if parent == 'builtins' and isinstance(attribute, ast.Constant) and isinstance(attribute.value, str):
                    return parent + '.' + attribute.value
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'getattr' and len(node.args) >= 2:
                parent, attribute = identity(node.args[0]), node.args[1]
                if parent and isinstance(attribute, ast.Constant) and isinstance(attribute.value, str):
                    return parent + '.' + attribute.value
            return None

        assignments = [node for node in ast.walk(tree) if isinstance(node, (ast.Assign, ast.AnnAssign, ast.NamedExpr))]
        for _ in range(len(assignments) + 1):
            changed = False
            for node in assignments:
                origin = identity(node.value)
                targets = node.targets if isinstance(node, ast.Assign) else (node.target,)
                for target in targets:
                    if origin and isinstance(target, ast.Name) and origins.get(target.id) != origin:
                        origins[target.id], changed = origin, True
            if not changed:
                break

        def issue(node, reason, imported=None):
            row = {'module': module, 'line': node.lineno, 'reason': reason}
            if imported:
                row['import'] = imported
            if row not in issues:
                issues.append(row)

        for node in ast.walk(tree):
            if reader and isinstance(node, (ast.Name, ast.Attribute)):
                origin = identity(node)
                if origin and origin.startswith('pcg.'):
                    reason = forbidden(origin, qa=True, old=old)
                    if reason:
                        issue(node, reason, origin)
            if not isinstance(node, ast.Call):
                continue
            origin = identity(node.func)
            if isinstance(node.func, ast.Name) and node.func.id == 'getattr' and node.args:
                parent = identity(node.args[0])
                if parent in ('importlib', 'importlib.util', 'builtins') and identity(node) is None:
                    issue(node, 'opaque dynamic import attribute cannot be statically verified')
            if origin not in DYNAMIC_IMPORTS:
                continue
            if origin.endswith('spec_from_file_location'):
                issue(node, 'file-loaded Python bypasses the approved import boundary')
                continue
            if not node.args or not isinstance(node.args[0], ast.Constant) or not isinstance(node.args[0].value, str):
                issue(node, 'dynamic module identity cannot be statically verified')
                continue
            imported = node.args[0].value
            if imported.startswith('.'):
                try:
                    if origin == 'importlib.import_module':
                        package = node.args[1] if len(node.args) >= 2 else next((item.value for item in node.keywords if item.arg == 'package'), None)
                        if not isinstance(package, ast.Constant) or not isinstance(package.value, str):
                            issue(node, 'relative dynamic import requires a known explicit package')
                            continue
                        levels = len(imported) - len(imported.lstrip('.'))
                        parts = package.value.split('.')
                        if levels > len(parts):
                            raise ValueError('Relative dynamic import escapes its package')
                        imported = '.'.join(parts[:len(parts) - levels + 1] + [imported.lstrip('.')])
                    else:
                        imported = historical._resolve_relative(module, imported.lstrip('.'), len(imported) - len(imported.lstrip('.')))
                except ValueError as error:
                    issue(node, str(error))
                    continue
            reason = forbidden(imported, qa=reader, old=old)
            if reason:
                issue(node, reason, imported)
        return issues


def source_record(path, data=None):
    data = path.read_bytes() if data is None else data
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}


def audit_current():
    paths = [path for directory in ACTIVE_DIRS for path in sorted((PCG / directory).rglob('*.py'))]
    paths.extend(PCG / 'qa' / name for name in QA_NAMES)
    records, issues = [], []
    for path in sorted(set(paths)):
        if not path.is_file():
            issues.append({'path': path.relative_to(ROOT).as_posix(), 'reason': 'required QA entry missing'})
            continue
        reader = path.parent.name == 'qa' or path.name.startswith('preview_')
        module = '.'.join(path.relative_to(SCRIPTS).with_suffix('').parts)
        data = path.read_bytes()
        found = dependency_violations(data.decode('utf-8'), module, reader=reader)
        records.append(dict(source_record(path, data), independent_reader=reader, imports_valid=not found))
        issues.extend(found)
    for item in records:
        if source_record(ROOT / item['path'])['sha256'] != item['sha256']:
            issues.append({'path': item['path'], 'reason': 'audited source changed during inspection'})
    return {'schema': 'pcg.core.dependency-boundary/v2', 'passed': not issues,
            'files': records, 'total': len(records), 'violations': issues,
            'scope': 'Current core, GN, adapters, pipeline, recipes and four QA files. QA and preview entries are independent readers. Frozen capture tools excluded.',
            'limits': 'Static import identity audit; arbitrary runtime code, processes and plugins are not a security sandbox.'}


class DependencyControls(unittest.TestCase):
    def rejected(self, source, *, reader=False, module='pcg.core.fixture'):
        self.assertTrue(dependency_violations(source, module, reader=reader,
                                             old={'pcg_type_style', 'pcg_structure_core', 'validate_building_pcg'}), source)

    def test_direct_and_relative_legacy_helpers(self):
        for source in ('import pcg_structure_core', 'from scripts.pcg_type_style import Graph',
                       'from ...pcg_structure_core import Graph'):
            self.rejected(source)

    def test_no_legacy_capture_modules(self):
        for source in ('from pcg import capture_observations', 'from pcg.registry.capture_modules import main',
                       'import capture_modules', 'from pcg.qa.capture_baseline import main'):
            self.rejected(source)

    def test_reader_no_gn_or_recipe(self):
        for source in ('import pcg.gn.graph as helper', 'from pcg.recipes.semi_plan import Plan',
                       'from ..gn.extract import extract_stage', 'from pcg import gn'):
            self.rejected(source, reader=True, module='pcg.qa.validate_semi_pilot')

    def test_reader_no_new_or_old_builder(self):
        for source in ('from pcg.pipeline.build_semi_pilot import main',
                       'from ..pipeline import build_semi_pilot as helper',
                       'import pcg.pipeline.build_contract_lab',
                       'from pcg import pipeline as p\np.build_semi_pilot.main()'):
            self.rejected(source, reader=True, module='pcg.qa.validate_semi_pilot')

    def test_preview_has_same_reader_policy(self):
        self.rejected('from pcg.pipeline.build_semi_pilot import main', reader=True,
                      module='pcg.pipeline.preview_semi_pilot')

    def test_dynamic_import_aliases_and_assignment_chains(self):
        for source in ('import importlib as il\nil.import_module("pcg_structure_core")',
                       'from importlib import import_module as load\nload("pcg_structure_core")',
                       'import importlib as il\nload=il.import_module\nload2=load\nload2("pcg_structure_core")',
                       'import builtins as bi\nload=bi.__import__\nload("pcg_structure_core")',
                       'import importlib as il\nload=getattr(il,"import_module")\nload("pcg_structure_core")',
                       'load=__builtins__["__import__"]\nload("pcg_structure_core")'):
            self.rejected(source)

    def test_dynamic_reader_builder_import(self):
        for source in ('import importlib as il\nload=il.import_module\nload("pcg.pipeline.build_semi_pilot")',
                       '__import__("pcg.recipes.semi_detached")',
                       'from importlib import import_module as load\nload("..gn.extract")',
                       'from importlib import import_module as load\nload(".quality", package="pcg.recipes")'):
            self.rejected(source, reader=True, module='pcg.qa.validate_semi_pilot')

    def test_opaque_dynamic_imports_rejected(self):
        for source in ('import importlib as il\nload=il.import_module\nload(module_name)',
                       'import importlib as il\nload=getattr(il, attr_name)\nload(module_name)',
                       'import importlib as il\nil.import_module(".quality", package=chosen_package)',
                       'from importlib.util import spec_from_file_location as load\nload("json", path)',
                       'import importlib.util as util\nload=util.spec_from_file_location\nload("json", path)'):
            self.rejected(source)

    def test_wildcard_and_unknown_external_rejected(self):
        self.rejected('from pcg import *', reader=True)
        self.rejected('import unregistered_dependency')

    def test_valid_stdlib_blender_and_internal_reader_imports(self):
        source = 'import json\nimport bpy\nimport bmesh\nfrom mathutils import Vector\nfrom pcg.core.mesh import Probe\nfrom ..qa.quality import close\nraise RuntimeError("never execute")'
        self.assertEqual(dependency_violations(source, 'pcg.qa.validate_semi_pilot', reader=True, old=set()), [])

    def test_valid_builder_dependency_and_stdlib_dynamic_import(self):
        source = 'from pcg.recipes.semi_detached import compile_recipe\nfrom pcg.gn.extract import InputCut\nimport importlib as il\nload=il.import_module\nload("json")'
        self.assertEqual(dependency_violations(source, 'pcg.pipeline.build_semi_pilot', old=set()), [])

    def test_historical_configuration_is_restored(self):
        before = historical.ACTIVE_DIRS, historical.QA_NAMES, historical._forbidden
        dependency_violations('import json', 'pcg.core.fixture')
        self.assertEqual(before, (historical.ACTIVE_DIRS, historical.QA_NAMES, historical._forbidden))

    def test_current_toolchain(self):
        report = audit_current()
        self.assertTrue(report['passed'], report['violations'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = audit_current()
    report['controls'] = {'passed': result.wasSuccessful(), 'total': result.testsRun,
                          'failed': [str(test) for test, _ in result.errors + result.failures]}
    report['validator_source'] = source_record(Path(__file__).resolve())
    report['historical_checker'] = source_record(Path(historical.__file__).resolve())
    report['python'] = list(sys.version_info[:3])
    report['passed'] = report['passed'] and result.wasSuccessful()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('xb') as stream:
            stream.write((json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
