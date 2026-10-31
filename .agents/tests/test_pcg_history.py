"""Offline positive/negative provenance controls in disposable local Git repos."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from verify_pcg_history import EvidenceError, HistoricalEvidence, byte_record, relative_path

RECEIPT='Data/261006-PCG/reports/refactor-step3/step3-evidence.json'
REPORT='Data/261006-PCG/reports/refactor-step3/sample-report.json'
SOURCE='.agents/agents/blender-agent/scripts/frozen sample.py'
ARTIFACT='Data/261006-PCG/candidates/refactor-step3/sample.blend'
DOC='.agents/agents/blender-agent/workflows/building-pcg-development.md'
SNAPSHOT='Data/261006-PCG/manifests/source-snapshot.json'


class HistoryControls(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory(prefix='pcg history fixture ')
        self.root=Path(self.temporary.name)
        self.git('init','--quiet')
        source=b'raise RuntimeError("source must never execute")\n'
        artifact=b'independent saved candidate fixture\x00\xff'
        doc=b'Historical workflow\n'
        report=json.dumps({'passed':True,'source':byte_record(SOURCE,source)}).encode()
        self.payload={SOURCE:source,ARTIFACT:artifact,DOC:doc,REPORT:report}
        self.receipt={'schema':'pcg.refactor.step3-evidence/v1','passed':True,
                      'records':[byte_record(path,data) for path,data in self.payload.items()],
                      'results':{'fixtures':1,'recipe_qa':1}}
        self.snapshot={'scripts':{SOURCE:hashlib.sha256(source).hexdigest()}}

    def tearDown(self):
        self.temporary.cleanup()

    def git(self,*args):
        result=subprocess.run(['git',*args],cwd=self.root,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,check=False)
        self.assertEqual(result.returncode,0,result.stderr)
        return result.stdout

    def write(self,path,data):
        target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)

    def anchor(self):
        for path,data in self.payload.items():self.write(path,data)
        self.write(RECEIPT,json.dumps(self.receipt).encode())
        self.write(SNAPSHOT,json.dumps(self.snapshot).encode())
        self.git('add','--all')
        self.git('-c','user.name=PCG fixture','-c','user.email=fixture@example.invalid',
                 'commit','--quiet','--message','disposable byte fixture')
        self.commit=self.git('rev-parse','HEAD').decode().strip()
        return HistoricalEvidence(self.root,self.commit,accepted_commit=self.commit,evolving_docs={DOC})

    def verified(self,verifier):
        return verifier.verify(receipts=(RECEIPT,),snapshot=SNAPSHOT)

    def test_exact_commit_and_current_bytes_pass_without_execution(self):
        report=self.verified(self.anchor())
        self.assertTrue(report['passed'])
        self.assertEqual(report['frozen_business_sources'],1)
        self.assertEqual(report['protected_current_count'],5)

    def test_active_document_can_evolve_with_historical_hash_preserved(self):
        verifier=self.anchor();self.write(DOC,b'New active workflow\n')
        report=self.verified(verifier)
        row=report['evolving_current_docs'][0]
        self.assertNotEqual(row['sha256'],row['historical_sha256'])

    def test_new_modules_do_not_rewrite_historical_coverage(self):
        verifier=self.anchor();self.write('.agents/new_module.py',b'new content\n')
        report=self.verified(verifier)
        self.assertNotIn('.agents/new_module.py',{r['path'] for r in report['historical_records']})

    def test_current_source_tamper_rejected(self):
        verifier=self.anchor();self.write(SOURCE,b'modified source\n')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_current_report_tamper_rejected(self):
        verifier=self.anchor();self.write(REPORT,b'{"passed":true,"new":1}')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_current_candidate_tamper_rejected(self):
        verifier=self.anchor();self.write(ARTIFACT,b'changed candidate')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_current_receipt_tamper_rejected(self):
        verifier=self.anchor();self.write(RECEIPT,b'{"passed":true}')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_active_document_must_still_exist(self):
        verifier=self.anchor();(self.root/DOC).unlink()
        with self.assertRaisesRegex(EvidenceError,'file missing'):
            self.verified(verifier)

    def test_missing_commit_rejected(self):
        self.anchor()
        with self.assertRaisesRegex(EvidenceError,'Git evidence object unavailable'):
            HistoricalEvidence(self.root,'f'*40,accepted_commit='f'*40)

    def test_existing_wrong_anchor_rejected(self):
        self.anchor()
        with self.assertRaisesRegex(EvidenceError,'accepted evidence anchor'):
            HistoricalEvidence(self.root,self.commit,accepted_commit='0'*40)

    def test_ref_or_command_text_cannot_replace_commit_identity(self):
        self.anchor()
        for commit in ('HEAD','main','--help','64adf82; echo exposed','$(anything)'):
            with self.subTest(commit=commit),self.assertRaises(EvidenceError):
                HistoricalEvidence(self.root,commit,accepted_commit=self.commit)

    def test_missing_blob_rejected(self):
        verifier=self.anchor()
        with self.assertRaisesRegex(EvidenceError,'Git evidence object unavailable'):
            verifier.verify_record({'path':'missing.py','sha256':'0'*64})

    def test_path_escape_and_noncanonical_records_rejected(self):
        verifier=self.anchor()
        for path in ('../outside','/outside','C:/outside','C:\\outside','a\\b',
                     'a//b','a/./b','a/../b','a:', 'a\0b',''):
            with self.subTest(path=path),self.assertRaises(EvidenceError):
                verifier.verify_record({'path':path,'sha256':'0'*64})

    def test_historical_source_digest_mismatch_rejected(self):
        self.receipt['records'][0]['sha256']='0'*64
        verifier=self.anchor()
        with self.assertRaisesRegex(EvidenceError,'Historical Git blob differs'):
            self.verified(verifier)

    def test_historical_byte_count_mismatch_rejected(self):
        self.receipt['records'][0]['bytes']+=1
        verifier=self.anchor()
        with self.assertRaisesRegex(EvidenceError,'Historical Git blob differs'):
            self.verified(verifier)

    def test_duplicate_receipt_paths_rejected(self):
        self.receipt['records'].append(self.receipt['records'][0].copy())
        verifier=self.anchor()
        with self.assertRaisesRegex(EvidenceError,'Duplicate historical record'):
            self.verified(verifier)

    def test_nested_report_binding_tamper_rejected(self):
        altered=json.dumps({'passed':True,'source':{'path':SOURCE,'sha256':'0'*64}}).encode()
        self.payload[REPORT]=altered
        self.receipt['records']=[byte_record(path,data) for path,data in self.payload.items()]
        verifier=self.anchor()
        with self.assertRaisesRegex(EvidenceError,'Historical Git blob differs'):
            self.verified(verifier)

    def test_frozen_snapshot_digest_tamper_rejected(self):
        self.snapshot['scripts'][SOURCE]='0'*64
        verifier=self.anchor()
        with self.assertRaisesRegex(EvidenceError,'Historical Git blob differs'):
            self.verified(verifier)

    def test_empty_frozen_snapshot_rejected(self):
        self.snapshot['scripts']={}
        verifier=self.anchor()
        with self.assertRaisesRegex(EvidenceError,'snapshot is empty'):
            self.verified(verifier)

    def test_shell_metacharacters_in_blob_path_remain_literal(self):
        path='.agents/a;$(literal).py'
        data=b'literal shell-looking filename\n'
        self.payload[path]=data;self.receipt['records'].append(byte_record(path,data))
        verifier=self.anchor()
        self.assertEqual(verifier.blob(path),data)
        self.assertTrue(self.verified(verifier)['passed'])

    def test_record_shape_sha_and_bool_byte_count_rejected(self):
        verifier=self.anchor()
        for record in (None,{'path':SOURCE,'sha256':'invalid'},
                       {'path':SOURCE,'sha256':'0'*64,'bytes':True}):
            with self.subTest(record=record),self.assertRaises(EvidenceError):
                verifier.verify_record(record)

    def test_symlink_current_target_cannot_escape_root(self):
        verifier=self.anchor()
        outside=Path(self.temporary.name).with_name(Path(self.temporary.name).name+'-outside')
        outside.write_bytes(self.payload[SOURCE])
        target=self.root/SOURCE;target.unlink()
        try:
            try:target.symlink_to(outside)
            except OSError as error:self.skipTest('Host does not permit symlink fixture: '+str(error))
            with self.assertRaisesRegex(EvidenceError,'escapes repository'):
                self.verified(verifier)
        finally:
            outside.unlink(missing_ok=True)


if __name__=='__main__':
    unittest.main(verbosity=2)
