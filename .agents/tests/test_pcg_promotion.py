"""Temporary-file controls for byte-exact product promotion and recovery.

No Blender is launched and no repository asset is opened for writing. Native
generation and numerical equivalence are covered by their accepted readers;
these controls exercise only promotion gates and filesystem transaction state.
"""
import copy
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'agents/blender-agent/scripts'
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, verify_file, write_json
from pcg.pipeline import finalize_release as final
from pcg.registry import runtime_v3


class PromotionGateTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 10, 17, 8, tzinfo=timezone.utc)
        self.receipt = {'schema': 'pcg.final-preflight/v1', 'passed': True,
            'checked_utc': self.now.isoformat(), 'targets': list(final.FORMAL.values()),
            'processes': [], 'checks': [{'target': path, 'exit_code': 0}
                                      for path in final.FORMAL.values()]}
        self.candidate = {'path': 'Data/261006-PCG/candidates/release.blend', 'sha256': 'a' * 64, 'bytes': 12}
        self.qa = {'schema': 'pcg.release-qa/v1', 'passed': True, 'mode': 'full',
            'case_count': 152, 'candidate': self.candidate, 'material_dependencies_equal': True,
            'failures': [], 'failure_count': 0, 'output_comparisons': 1216}

    def test_exact_preflight_and_ten_minute_window(self):
        final.validate_preflight(self.receipt, now=self.now)
        final.validate_preflight(self.receipt, now=self.now + timedelta(minutes=10))
        for delta in (timedelta(microseconds=-1), timedelta(minutes=10, microseconds=1)):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                final.validate_preflight(self.receipt, now=self.now + delta)

    def test_preflight_requires_every_target_success_and_no_owner(self):
        for change in ('missing-target', 'wrong-target', 'duplicate-target', 'missing-check', 'duplicate-check',
                       'failed-check', 'boolean-exit', 'owner', 'not-passed', 'wrong-schema'):
            value = copy.deepcopy(self.receipt)
            if change == 'missing-target': value['targets'].pop()
            elif change == 'wrong-target': value['targets'][0] = 'other.blend'
            elif change == 'duplicate-target': value['targets'].append(value['targets'][0])
            elif change == 'missing-check': value['checks'].pop()
            elif change == 'duplicate-check': value['checks'][0] = value['checks'][1]
            elif change == 'failed-check': value['checks'][0]['exit_code'] = 1
            elif change == 'boolean-exit': value['checks'][0]['exit_code'] = False
            elif change == 'owner': value['processes'] = [{'ProcessId': 77}]
            elif change == 'not-passed': value['passed'] = False
            elif change == 'wrong-schema': value['schema'] = 'different'
            with self.subTest(change=change), self.assertRaises(ValueError):
                final.validate_preflight(value, now=self.now)

    def test_full_qa_requires_exact_candidate_complete_matrix_and_materials(self):
        final.validate_qa(self.qa, self.candidate)
        for field, value in (('schema', 'different'), ('passed', False), ('mode', 'smoke'),
                             ('case_count', 151), ('material_dependencies_equal', False),
                             ('failures', [{'case': 'failed'}]), ('failure_count', 1)):
            changed = {**self.qa, field: value}
            with self.subTest(field=field), self.assertRaises(ValueError):
                final.validate_qa(changed, self.candidate)
        for field, value in (('path', 'different.blend'), ('sha256', 'b' * 64), ('bytes', 13)):
            changed = {**self.candidate, field: value}
            with self.subTest(candidate_field=field), self.assertRaises(ValueError):
                final.validate_qa(self.qa, changed)


class PromotionTransactionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.original_bytes, self.candidate_bytes, self.frozen = {}, {}, {}
        self.candidates = {}
        for role, original in final.FORMAL.items():
            before = ('original:' + role).encode()
            candidate = ('candidate:' + role).encode()
            self.original_bytes[role], self.candidate_bytes[role] = before, candidate
            self.put(original, before)
            self.frozen[role] = self.put('Data/261006-PCG/sources/legacy-v1/' + role + '.blend', before)
            path = self.put('Data/261006-PCG/candidates/testing/' + role + '.blend', candidate)
            self.candidates[role] = file_record(path, root=self.root)
        self.put('Library.blend', b'protected-library')
        self.put(final.ACCEPTED, b'{"accepted":true}\n')
        manifest = self.put('Data/261006-PCG/sources/legacy-v1/manifest.json', b'{"frozen":true}\n')
        self.registry = {'source_package': file_record(manifest, root=self.root)}
        self.build = {'outputs': {role: {'candidate': row} for role, row in self.candidates.items()}}
        self.accepted = {'candidates': {role: {'candidate': row, 'case_count': 152}
                                       for role, row in self.candidates.items()}}
        self.args = SimpleNamespace(release=self.candidates['release']['path'],
            release_qa=final.REPORTS + '/qa.json', performance=final.REPORTS + '/perf.json',
            visual_review=final.REPORTS + '/visual.json', preflight=final.REPORTS + '/preflight.json',
            report=final.REPORTS + '/promotion.json')
        receipt = {'schema': 'pcg.final-preflight/v1', 'passed': True,
            'checked_utc': datetime.now(timezone.utc).isoformat(),
            'targets': list(final.FORMAL.values()), 'processes': [],
            'checks': [{'target': name, 'exit_code': 0} for name in final.FORMAL.values()]}
        write_json(self.root / self.args.preflight, receipt)
        write_json(self.root / self.args.release_qa, {'schema': 'pcg.release-qa/v1', 'passed': True,
            'mode': 'full', 'case_count': 152, 'candidate': self.candidates['release'],
            'material_dependencies_equal': True, 'failures': [], 'failure_count': 0,
            'output_comparisons': 1216})
        write_json(self.root / self.args.performance, {'schema': 'pcg.release-profile/v1', 'passed': True,
            'candidate': self.candidates['release'], 'baseline': file_record(self.frozen['release'], root=self.root),
            'round_count': 2, 'process_count': 4})
        write_json(self.root / self.args.visual_review, {'passed': True,
            'candidate': self.candidates['release'], 'observed_images': ['observed-fixture.png']})

    def put(self, name, data):
        path = self.root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
        return path

    def bindings(self):
        stack = ExitStack()
        stack.enter_context(patch.object(final, 'ROOT', self.root))
        def record(path, **kwargs):
            resolved = Path(path).resolve()
            # The implementation's own source is observed read-only in the
            # real repository; every asset/evidence record belongs to temp.
            return file_record(resolved, root=self.root if resolved.is_relative_to(self.root) else None)
        stack.enter_context(patch.object(final, 'file_record', side_effect=record))
        stack.enter_context(patch.object(final, 'verify_file', side_effect=lambda row: verify_file(row, root=self.root)))
        stack.enter_context(patch.object(final, 'processes', return_value=[]))
        stack.enter_context(patch.object(final, 'accepted_inputs', return_value=(self.build, self.accepted)))
        stack.enter_context(patch.object(runtime_v3, 'load_registry', return_value=self.registry))
        stack.enter_context(patch.object(runtime_v3, 'source_paths', return_value=self.frozen))
        return stack

    def assert_recoveries(self):
        for role, expected in self.original_bytes.items():
            path = self.root / 'Data/261006-PCG/backups/refactor-step6' / ('Before-Modular-' + role + '.blend')
            self.assertEqual(path.read_bytes(), expected)

    def test_all_three_products_and_journal_bind_exact_bytes(self):
        with self.bindings():
            result = final.promote(self.args)
        self.assertTrue(result['passed'])
        self.assertEqual(result['phase'], 'promoted_requires_independent_confirmation')
        self.assertEqual(read_json(self.root / self.args.report), result)
        self.assert_recoveries()
        for role, name in final.FORMAL.items():
            self.assertEqual((self.root / name).read_bytes(), self.candidate_bytes[role])
            row = result['targets'][role]
            self.assertEqual(row['formal']['sha256'], self.candidates[role]['sha256'])
            self.assertFalse((self.root / row['temporary_path']).exists())
            self.assertEqual(self.frozen[role].read_bytes(), self.original_bytes[role])
        self.assertEqual((self.root / 'Library.blend').read_bytes(), b'protected-library')

    def test_interrupted_second_replace_retains_every_old_recovery(self):
        replace = os.replace
        replaced = []
        def fail_second(source, target):
            if str(source).endswith('.pcg-promoting.tmp'):
                self.assert_recoveries()  # All three precede the first replacement.
                if len(replaced) == 1:
                    raise OSError('simulated second replacement failure')
                replaced.append(Path(target))
            return replace(source, target)
        with self.bindings(), patch.object(final.os, 'replace', side_effect=fail_second):
            with self.assertRaisesRegex(OSError, 'simulated second'):
                final.promote(self.args)
        result = read_json(self.root / self.args.report)
        self.assertFalse(result['passed'])
        self.assertEqual(result['phase'], 'interrupted')
        self.assertEqual(result['replaced_roles'], ['release'])
        self.assert_recoveries()
        for role, name in final.FORMAL.items():
            expected = self.candidate_bytes[role] if role == 'release' else self.original_bytes[role]
            self.assertEqual((self.root / name).read_bytes(), expected)
        self.assertEqual((self.root / 'Library.blend').read_bytes(), b'protected-library')

    def test_changed_original_rejected_before_journal_or_backups(self):
        self.put(final.FORMAL['batch1-study'], b'new user edit')
        with self.bindings(), self.assertRaisesRegex(ValueError, 'Formal user edits differ'):
            final.promote(self.args)
        self.assertFalse((self.root / self.args.report).exists())
        self.assertFalse((self.root / 'Data/261006-PCG/backups').exists())

    def test_changed_study_candidate_rejected_before_any_replacement(self):
        self.put(self.candidates['batch2-study']['path'], b'changed after acceptance')
        with self.bindings(), self.assertRaisesRegex(ValueError, 'Candidate changed'):
            final.promote(self.args)
        self.assertFalse((self.root / self.args.report).exists())
        for role, name in final.FORMAL.items():
            self.assertEqual((self.root / name).read_bytes(), self.original_bytes[role])

    def test_performance_requires_frozen_baseline_and_complete_processes(self):
        path = self.root / self.args.performance
        original = read_json(path)
        for field, value in (('schema', 'other'), ('passed', False), ('baseline', self.candidates['release']),
                             ('round_count', 1), ('process_count', 3)):
            write_json(path, {**original, field: value}, overwrite=True)
            with self.subTest(field=field), self.bindings(), self.assertRaisesRegex(ValueError, 'Performance measurement'):
                final.promote(self.args)
            self.assertFalse((self.root / self.args.report).exists())

    def test_visual_receipt_requires_actual_observation_of_this_candidate(self):
        path = self.root / self.args.visual_review
        value = read_json(path); value['observed_images'] = []
        write_json(path, value, overwrite=True)
        with self.bindings(), self.assertRaisesRegex(ValueError, 'Actual final representative'):
            final.promote(self.args)
        self.assertFalse((self.root / self.args.report).exists())


if __name__ == '__main__':
    unittest.main()
