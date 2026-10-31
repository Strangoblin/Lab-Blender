"""Milestone selection and evolving-doc controls in disposable local Git repos."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from verify_pcg_history import EvidenceError, byte_record
from verify_pcg_history_v2 import TerraceHistory, TERRACE_RECEIPT

DOC = '.agents/agents/blender-agent/workflows/building-pcg-development.md'
CODE = '.agents/accepted.py'


class MilestoneControls(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pcg milestone ')
        self.root = Path(self.temp.name)
        self.git('init', '--quiet')
        self.write(CODE, b'raise RuntimeError("must never execute")\n')
        self.write(DOC, b'accepted documentation\n')
        self.receipt = {'schema': 'pcg.refactor.step4-terrace-evidence/v1', 'passed': True,
            'records': [byte_record(p, (self.root / p).read_bytes()) for p in (CODE, DOC)],
            'results': {'fixtures': 1}}

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, stderr=subprocess.PIPE)

    def write(self, path, data):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def anchor(self):
        self.write(TERRACE_RECEIPT, json.dumps(self.receipt).encode())
        self.git('add', '--all')
        self.git('-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '--quiet', '-m', 'fixture')
        commit = self.git('rev-parse', 'HEAD').decode().strip()
        return TerraceHistory(self.root, commit, accepted_commit=commit)

    def test_exact_commit_and_new_unbound_module(self):
        verifier = self.anchor()
        self.write('.agents/new.py', b'new module\n')
        self.assertEqual(verifier.verify()['record_count'], 2)

    def test_active_doc_can_evolve_but_historical_binding_stays_exact(self):
        verifier = self.anchor()
        self.write(DOC, b'new active documentation\n')
        row = verifier.verify()['evolving_current_docs'][0]
        self.assertNotEqual(row['sha256'], row['historical_sha256'])

    def test_code_tamper_is_rejected(self):
        verifier = self.anchor()
        self.write(CODE, b'changed\n')
        with self.assertRaises(EvidenceError):
            verifier.verify()

    def test_receipt_tamper_is_rejected(self):
        verifier = self.anchor()
        self.write(TERRACE_RECEIPT, b'{}')
        with self.assertRaises(EvidenceError):
            verifier.verify()

    def test_wrong_schema_rejected(self):
        self.receipt['schema'] = 'pcg.refactor.step3-evidence/v1'
        with self.assertRaises(EvidenceError):
            self.anchor().verify()

    def test_duplicate_record_rejected(self):
        self.receipt['records'].append(self.receipt['records'][0])
        with self.assertRaises(EvidenceError):
            self.anchor().verify()


if __name__ == '__main__':
    unittest.main(verbosity=2)
