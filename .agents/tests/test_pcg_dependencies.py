"""AST audit of the current PCG dependency boundary; no production imports.

Frozen step-1 capture/registry scripts are intentionally outside the new active
toolchain. The two current QA entries must read independently of GN builders.
This detects direct imports and explicit importlib/__import__ calls; it is not
a security proof for arbitrary runtime code, process invocation or plugins.
"""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / '.agents/agents/blender-agent/scripts'
PCG = SCRIPTS / 'pcg'
ACTIVE_DIRS = ('core', 'gn', 'adapters', 'pipeline')
QA_NAMES = ('validate_current_flow.py', 'validate_contract_lab.py')
FROZEN_MODULES = {'pcg.capture_observations', 'pcg.registry.capture_registry',
                  'pcg.qa.capture_baseline', 'pcg.qa.capture_cold_performance',
                  'pcg.qa.verify_baseline'}


def legacy_names():
    return {path.stem for path in SCRIPTS.glob('*.py')}


def _resolve_relative(module, imported, level):
    parts = module.split('.')[:-1]
    keep = len(parts) - level + 1
    if keep < 1:
        raise ValueError('Relative import escapes the pcg package')
    resolved = '.'.join(parts[:keep] + ([imported] if imported else []))
    if not (resolved == 'pcg' or resolved.startswith('pcg.')):
        raise ValueError('Relative import escapes the pcg package')
    return resolved


def _forbidden(imported, *, qa, old):
    components = imported.split('.')
    if any(component in old for component in components) or any(
            imported == frozen or imported.startswith(frozen + '.') for frozen in FROZEN_MODULES):
        return 'legacy business/capture entry'
    if imported == 'pcg':
        return None
    if imported.startswith('pcg.'):
        layer = components[1]
        if layer not in ACTIVE_DIRS and not (layer == 'qa' and len(components) >= 3
                                             and components[2] + '.py' in QA_NAMES):
            return 'unapproved internal PCG module'
        if qa and (layer in ('gn', 'recipes') or
                   imported == 'pcg.pipeline.build_contract_lab' or
                   imported.startswith('pcg.pipeline.build_contract_lab.')):
            return 'QA imports a GN builder/generator'
    elif components[0] not in sys.stdlib_module_names and components[0] not in ('bpy', 'bmesh', 'mathutils', '__future__'):
        return 'unapproved external or legacy helper'
    return None


def dependency_violations(source, module, *, qa=False, old=None):
    """Inspect source text without importing it or evaluating an expected mesh."""
    old = legacy_names() if old is None else set(old)
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return [{'module': module, 'line': error.lineno, 'reason': 'invalid Python syntax'}]
    issues, dynamic_names = [], {'__import__': '__import__'}

    def check(imported, line):
        reason = _forbidden(imported, qa=qa, old=old)
        if reason:
            issues.append({'module': module, 'line': line, 'import': imported, 'reason': reason})

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                check(alias.name, node.lineno)
        elif isinstance(node, ast.ImportFrom):
            imported = node.module or ''
            if node.level:
                try:
                    imported = _resolve_relative(module, imported, node.level)
                except ValueError as error:
                    issues.append({'module': module, 'line': node.lineno, 'reason': str(error)})
                    continue
            check(imported, node.lineno)
            # `from pcg import frozen_module` and `from .. import builder` carry
            # the module identity in the import alias rather than node.module.
            if imported == 'pcg' or imported in {'pcg.' + layer for layer in (*ACTIVE_DIRS, 'qa', 'registry')} or node.module is None:
                for alias in node.names:
                    if alias.name == '*' and imported.startswith('pcg'):
                        issues.append({'module': module, 'line': node.lineno,
                                       'reason': 'Internal wildcard import hides module identity'})
                    elif alias.name != '*':
                        check(imported + '.' + alias.name, node.lineno)
            if imported == 'importlib':
                dynamic_names.update({alias.asname or alias.name: alias.name for alias in node.names
                                      if alias.name == 'import_module'})
            if imported == 'importlib.util':
                dynamic_names.update({alias.asname or alias.name: alias.name for alias in node.names
                                      if alias.name == 'spec_from_file_location'})

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        function = node.func.id if isinstance(node.func, ast.Name) else (
            node.func.attr if isinstance(node.func, ast.Attribute) else '')
        if function not in set(dynamic_names) | {'import_module', 'spec_from_file_location'}:
            continue
        function = dynamic_names.get(function, function)
        if function == 'spec_from_file_location':
            issues.append({'module': module, 'line': node.lineno,
                           'reason': 'file-loaded Python bypasses the approved import boundary'})
            continue
        if not node.args or not isinstance(node.args[0], ast.Constant) or not isinstance(node.args[0].value, str):
            issues.append({'module': module, 'line': node.lineno,
                           'reason': 'dynamic module identity cannot be statically verified'})
            continue
        imported = node.args[0].value
        if imported.startswith('.'):
            try:
                imported = _resolve_relative(module, imported.lstrip('.'), len(imported) - len(imported.lstrip('.')))
            except ValueError as error:
                issues.append({'module': module, 'line': node.lineno, 'reason': str(error)})
                continue
        check(imported, node.lineno)
    return issues


def audit_current():
    paths = [path for directory in ACTIVE_DIRS for path in sorted((PCG / directory).rglob('*.py'))]
    paths.extend(PCG / 'qa' / name for name in QA_NAMES)
    records, issues = [], []
    for path in paths:
        relative = path.relative_to(ROOT).as_posix()
        if not path.is_file():
            issues.append({'path': relative, 'line': 0, 'reason': 'required current QA entry is missing'})
            continue
        module = '.'.join(path.relative_to(SCRIPTS).with_suffix('').parts)
        data = path.read_bytes()
        found = dependency_violations(data.decode('utf-8'), module, qa=path.parent.name == 'qa')
        records.append({'path': relative, 'sha256': hashlib.sha256(data).hexdigest(),
                        'imports_valid': not found})
        issues.extend(found)
    return {'schema': 'pcg.core.dependency-boundary/v1', 'passed': not issues,
            'files': records, 'total': len(records), 'violations': issues,
            'scope': 'Direct imports and explicit dynamic import calls in the new active toolchain; frozen capture tools excluded.'}


class DependencyControls(unittest.TestCase):
    def rejected(self, source, module='pcg.core.fixture', qa=False):
        self.assertTrue(dependency_violations(source, module, qa=qa,
                                              old={'pcg_type_style', 'pcg_structure_core', 'validate_building_pcg'}))

    def test_reject_direct_legacy_helper(self):
        self.rejected('import pcg_type_style as old')

    def test_reject_qualified_legacy_helper(self):
        self.rejected('from scripts.pcg_structure_core import Graph')

    def test_reject_relative_escape_to_legacy_script(self):
        self.rejected('from ...pcg_structure_core import Graph')

    def test_reject_frozen_capture_through_alias(self):
        self.rejected('from pcg import capture_observations')

    def test_reject_qa_imports_generator_or_gn(self):
        self.rejected('from pcg.gn.lab import build', module='pcg.qa.validate_contract_lab', qa=True)
        self.rejected('from ..pipeline.build_contract_lab import build', module='pcg.qa.validate_contract_lab', qa=True)
        self.rejected('from pcg.pipeline import build_contract_lab', module='pcg.qa.validate_contract_lab', qa=True)
        self.rejected('from pcg import *', module='pcg.qa.validate_contract_lab', qa=True)

    def test_reject_explicit_dynamic_legacy_imports(self):
        for source in ('import importlib\nimportlib.import_module("pcg_type_style")',
                       'from importlib import import_module as load\nload("validate_building_pcg")',
                       '__import__("pcg_structure_core")'):
            with self.subTest(source=source):
                self.rejected(source)

    def test_reject_opaque_dynamic_module_and_file_loading(self):
        self.rejected('import importlib\nimportlib.import_module(chosen_module)')
        self.rejected('from importlib.util import spec_from_file_location as load\nload("json", path)')

    def test_allow_internal_relative_and_standard_imports_without_execution(self):
        source = 'from . import paths\nfrom ..adapters.legacy import ContractError\nimport json\nraise RuntimeError("must not execute")'
        self.assertEqual(dependency_violations(source, 'pcg.core.fixture', old={'pcg_type_style'}), [])

    def test_allow_qa_reader_and_datablock_imports(self):
        source = 'from pcg.core.mesh import Probe\nfrom ..core.io import sha256\nimport bpy\nfrom mathutils import Vector'
        self.assertEqual(dependency_violations(source, 'pcg.qa.validate_contract_lab', qa=True,
                                               old={'pcg_type_style'}), [])

    def test_current_toolchain_has_no_forbidden_dependencies(self):
        report = audit_current()
        self.assertTrue(report['passed'], report['violations'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = audit_current()
    report.update(controls={'passed': result.wasSuccessful(), 'total': result.testsRun,
                            'failed': [str(test) for test, _ in result.errors + result.failures]})
    report['validator_source'] = {'path': Path(__file__).relative_to(ROOT).as_posix(),
                                 'sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    report['passed'] = report['passed'] and result.wasSuccessful()
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open('xb') as stream:
            stream.write((json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
