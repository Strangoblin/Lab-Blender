"""Temporary-source controls for bounded imports and reader independence."""
from pathlib import Path
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'agents/blender-agent/scripts'
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, write_json
from pcg.qa.tool_inventory import PREFIX, inventory


class ToolInventoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.reader = self.source('pcg/qa/reader.py', '')

    def source(self, name, body):
        path = self.root / PREFIX / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding='utf-8')
        return PREFIX + name

    def collect(self, **kwargs):
        return inventory(self.root, roots=(self.reader,), readers=(self.reader,), registry=None, **kwargs)

    def test_relative_import_package_child_and_cycle(self):
        self.source('pcg/qa/reader.py', 'from ..core import a\n')
        self.source('pcg/core/__init__.py', '')
        a = self.source('pcg/core/a.py', 'from .b import value\n')
        b = self.source('pcg/core/b.py', 'from . import a\nvalue = 1\n')
        result = self.collect()
        self.assertTrue(result['passed'], result['violations'])
        self.assertTrue({a, b} <= {row['path'] for row in result['active_file_records']})
        self.assertTrue({a, b} <= set(result['reader_import_closures'][self.reader]))

    def test_reject_direct_and_transitive_builder_imports(self):
        self.source('pcg/qa/reader.py', 'from pcg.core.bridge import value\n')
        bridge = self.source('pcg/core/bridge.py', 'import pcg.gn.generator\nvalue = 1\n')
        generator = self.source('pcg/gn/generator.py', '')
        result = self.collect()
        violation = next(row for row in result['violations'] if row['rule'] == 'reader_reaches_builder')
        self.assertEqual(violation['import_chain'], [self.reader, bridge, generator])
        self.source('pcg/qa/reader.py', 'import pcg.pipeline.build_package\n')
        self.source('pcg/pipeline/build_package.py', '')
        self.assertFalse(self.collect()['passed'])

    def test_process_orchestration_string_is_not_a_generator_import(self):
        self.source('pcg/qa/reader.py', "import subprocess\ncommand = ['python', 'pcg/pipeline/build_package.py']\n")
        self.source('pcg/pipeline/build_package.py', '')
        result = self.collect()
        self.assertTrue(result['passed'])
        self.assertEqual(len(result['active_file_records']), 1)

    def test_study_generator_is_forbidden_to_reader(self):
        self.source('pcg/qa/reader.py','from pcg.studies.ground_floor import houses\n')
        self.source('pcg/studies/ground_floor/houses.py','')
        result=self.collect()
        self.assertFalse(result['passed'])
        self.assertIn('reader_reaches_builder',{row['rule'] for row in result['violations']})

    def test_named_historical_pipeline_writer_is_forbidden_but_launcher_is_allowed(self):
        self.source('pcg/qa/reader.py', 'import pcg.pipeline.houses_build\n')
        self.source('pcg/pipeline/houses_build.py', '')
        self.assertFalse(self.collect()['passed'])
        self.source('pcg/qa/reader.py', 'import pcg.pipeline.runtime\n')
        self.source('pcg/pipeline/runtime.py', 'import subprocess\n')
        self.assertTrue(self.collect()['passed'])

    def test_reject_missing_local_import_and_invalid_syntax(self):
        self.source('pcg/qa/reader.py', 'from pcg.core.missing import value\n')
        self.assertIn('missing_local_import', {row['rule'] for row in self.collect()['violations']})
        self.source('pcg/qa/reader.py', 'from ..core import\n')
        self.assertIn('syntax_error', {row['rule'] for row in self.collect()['violations']})

    def test_registry_previous_chain_and_tampered_binding(self):
        registrar = self.source('pcg/pipeline/register.py', 'identity = 1\n')
        expected = file_record(self.root / registrar, root=self.root)
        previous = PREFIX + 'pcg/registry/previous.json'
        current = PREFIX + 'pcg/registry/current.json'
        write_json(self.root / previous, {'registrar': expected})
        write_json(self.root / current, {'previous_registry': {'path': previous}})
        result = inventory(self.root, roots=(self.reader,), readers=(self.reader,), registry=current)
        self.assertTrue(result['passed'])
        self.assertIn(registrar, result['registry_python_roots'])
        self.assertEqual(set(result['registry_documents']), {current, previous})
        self.source('pcg/pipeline/register.py', 'identity = 2\n')
        changed = inventory(self.root, roots=(self.reader,), readers=(self.reader,), registry=current)
        self.assertIn('stale_registry_python_binding', {row['rule'] for row in changed['violations']})

    def test_explicit_missing_worker_and_relative_import_escape(self):
        missing = PREFIX + 'pcg/qa/missing.py'
        result = inventory(self.root, roots=(missing,), readers=(), registry=None)
        self.assertEqual(result['violations'][0]['rule'], 'missing_or_outside_python_root')
        self.source('pcg/qa/reader.py', 'from ....outside import value\n')
        self.assertIn('missing_local_import', {row['rule'] for row in self.collect()['violations']})


if __name__ == '__main__':
    unittest.main()
