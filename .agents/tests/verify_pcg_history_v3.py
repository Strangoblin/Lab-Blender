"""Verify all four accepted native pilots at their exact historical commits.

Step2/semi, terrace and dogleg/slab retain separate immutable Git anchors. Old
current-inventory validators are never rerun. Only seven explicitly listed
documentation paths may evolve; their historical blobs are still checked.
"""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from verify_pcg_history import (ROOT,ACCEPTED_COMMIT,EVOLVING_DOCS,EvidenceError,
    HistoricalEvidence,byte_record,relative_path,require)

TERRACE_COMMIT='4c5f053304095ad324af554817899baa2ab7171d'
REAL_PILOTS_COMMIT='70a2a894aa89febd83c4040e0a2756c76df1bd02'
PCG_README='.agents/agents/blender-agent/scripts/pcg/README.md'
EVOLVING_DOCS_V3=EVOLVING_DOCS|frozenset((PCG_README,))
MILESTONES=(
    ('terrace',TERRACE_COMMIT,'Data/261006-PCG/reports/refactor-step4/step4-terrace-evidence.json',
        'pcg.refactor.step4-terrace-evidence/v1',None),
    ('dogleg',REAL_PILOTS_COMMIT,'Data/261006-PCG/reports/refactor-step4b/dogleg-evidence.json',
        'pcg.remaining-native-pilot-evidence/v1','dogleg'),
    ('slab',REAL_PILOTS_COMMIT,'Data/261006-PCG/reports/refactor-step4c/slab-evidence.json',
        'pcg.remaining-native-pilot-evidence/v1','slab'),
)


class MilestoneHistory(HistoricalEvidence):
    """Direct receipt records preserve the exact scope accepted at that commit."""
    def __init__(self,root,commit,*,accepted_commit):
        super().__init__(root,commit,accepted_commit=accepted_commit,evolving_docs=EVOLVING_DOCS_V3)

    def verify_receipt(self,path,schema,*,pilot=None):
        path=relative_path(path)
        receipt=json.loads(self.verify_current_anchor(path).decode('utf-8'))
        require(receipt.get('schema')==schema and receipt.get('passed') is True,
                'Invalid accepted milestone receipt schema/status: '+path)
        if pilot is not None:
            require(receipt.get('pilot')==pilot,'Receipt pilot identity differs: '+path)
        rows=receipt.get('records')
        require(isinstance(rows,list) and bool(rows),'Empty/non-list milestone records: '+path)
        names=[relative_path(row.get('path')) for row in rows]
        require(len(names)==len(set(names)),'Duplicate milestone record paths: '+path)
        for row in rows:
            self.verify_record(row)
        results=receipt.get('results')
        require(isinstance(results,dict) and bool(results) and
                all(type(value) is int and value>0 for value in results.values()),
                'Invalid historical milestone counters: '+path)
        return {'accepted_commit':self.commit,'receipt':byte_record(path,self.blob(path)),
            'pilot':pilot,'record_count':len(rows),'results':results,
            'historical_records':[self._historical[p] for p in sorted(self._historical)],
            'protected_current_count':sum(p not in self.evolving_docs for p in self._current),
            'evolving_current_docs':[self._current[p]|{'historical_sha256':self._historical[p]['sha256']}
                for p in sorted(self._current) if p in self.evolving_docs]}


def verify_all(root=ROOT):
    old=HistoricalEvidence(root,ACCEPTED_COMMIT,accepted_commit=ACCEPTED_COMMIT,
        evolving_docs=EVOLVING_DOCS_V3).verify()
    milestones={name:MilestoneHistory(root,commit,accepted_commit=commit).verify_receipt(path,schema,pilot=pilot)
        for name,commit,path,schema,pilot in MILESTONES}
    all_reports=[old,*milestones.values()]
    unique={row['path'] for report in all_reports for row in report['historical_records']}
    return {'schema':'pcg.history.milestones/v3','passed':True,
        'verified_utc':datetime.now(timezone.utc).isoformat(),
        'accepted_commits':{'step2_and_semi':ACCEPTED_COMMIT,'terrace':TERRACE_COMMIT,
            'dogleg_and_slab':REAL_PILOTS_COMMIT},
        'step2_and_semi':old,**milestones,
        'frozen_business_sources':old['frozen_business_sources'],
        'historical_bindings_by_commit':sum(len(report['historical_records']) for report in all_reports),
        'unique_historical_paths':len(unique),
        'evolving_document_allowlist':sorted(EVOLVING_DOCS_V3),
        'scope':'Direct immutable receipt records and exact Git blobs at each original accepted milestone. Current old code/assets/reports remain protected. Only five activity docs, the existing step3 handoff and scripts/pcg/README.md may evolve; their historical blob hashes remain exact. No Blender process, old inventory validator, builder or generator executes.'}


class MilestoneHistoryControls(unittest.TestCase):
    """Bounded negative controls use disposable Git blobs, never source assets."""
    RECEIPT='Data/261006-PCG/reports/refactor-step4c/fixture-evidence.json'
    CODE='.agents/frozen-test.py'
    ASSET='Data/261006-PCG/candidates/refactor-step4c/fixture.blend'
    REPORT='Data/261006-PCG/reports/refactor-step4c/fixture-report.json'
    FIXED_DOC='.agents/agents/blender-agent/references/pcg/real-pilots-step4.md'

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix='pcg milestone v3 ')
        self.root=Path(self.temp.name)
        self.git('init','--quiet')
        self.payload={self.CODE:b'raise RuntimeError("must never execute")\n',
            self.ASSET:b'opaque frozen blend fixture\x00\xff',self.REPORT:b'{"passed":true}\n',
            PCG_README:b'accepted runtime README\n',self.FIXED_DOC:b'accepted fixed handoff\n'}
        self.receipt={'schema':'pcg.fixture.milestone/v1','pilot':'fixture','passed':True,
            'records':[byte_record(path,data) for path,data in self.payload.items()],
            'results':{'fixtures':1}}

    def tearDown(self):
        self.temp.cleanup()

    def git(self,*args):
        result=subprocess.run(['git',*args],cwd=self.root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
        self.assertEqual(result.returncode,0,result.stderr)
        return result.stdout

    def write(self,path,data):
        target=self.root/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)

    def anchor(self):
        for path,data in self.payload.items():
            self.write(path,data)
        self.write(self.RECEIPT,json.dumps(self.receipt).encode('utf-8'))
        self.git('add','--all')
        self.git('-c','user.name=PCG fixture','-c','user.email=fixture@example.invalid',
            'commit','--quiet','--message','disposable exact milestone')
        self.commit=self.git('rev-parse','HEAD').decode('ascii').strip()
        return MilestoneHistory(self.root,self.commit,accepted_commit=self.commit)

    def verified(self,verifier):
        return verifier.verify_receipt(self.RECEIPT,'pcg.fixture.milestone/v1',pilot='fixture')

    def test_exact_blobs_and_current_bytes_pass_without_source_execution(self):
        report=self.verified(self.anchor())
        self.assertEqual(report['record_count'],5)
        self.assertEqual(report['protected_current_count'],5)

    def test_runtime_readme_may_evolve_but_old_blob_remains_bound(self):
        verifier=self.anchor();self.write(PCG_README,b'new active runtime documentation\n')
        report=self.verified(verifier)
        doc=next(row for row in report['evolving_current_docs'] if row['path']==PCG_README)
        self.assertNotEqual(doc['sha256'],doc['historical_sha256'])

    def test_fixed_handoff_is_not_broadly_allowlisted(self):
        verifier=self.anchor();self.write(self.FIXED_DOC,b'changed fixed handoff\n')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_old_code_change_rejected(self):
        verifier=self.anchor();self.write(self.CODE,b'changed source\n')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_old_asset_change_rejected(self):
        verifier=self.anchor();self.write(self.ASSET,b'changed candidate')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_old_report_change_rejected(self):
        verifier=self.anchor();self.write(self.REPORT,b'{}')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_receipt_change_rejected(self):
        verifier=self.anchor();self.write(self.RECEIPT,b'{}')
        with self.assertRaisesRegex(EvidenceError,'Protected current file'):
            self.verified(verifier)

    def test_wrong_pilot_rejected(self):
        self.receipt['pilot']='other'
        with self.assertRaisesRegex(EvidenceError,'pilot identity'):
            self.verified(self.anchor())

    def test_wrong_schema_rejected(self):
        self.receipt['schema']='another schema'
        with self.assertRaisesRegex(EvidenceError,'schema/status'):
            self.verified(self.anchor())

    def test_duplicate_record_rejected(self):
        self.receipt['records'].append(dict(self.receipt['records'][0]))
        with self.assertRaisesRegex(EvidenceError,'Duplicate milestone'):
            self.verified(self.anchor())

    def test_nonpositive_or_bool_results_rejected(self):
        self.receipt['results']['fixtures']=True
        with self.assertRaisesRegex(EvidenceError,'counters'):
            self.verified(self.anchor())

    def test_new_unbound_files_do_not_expand_old_record_coverage(self):
        verifier=self.anchor();self.write('.agents/new-unbound.py',b'new development module\n')
        rows=self.verified(verifier)['historical_records']
        self.assertNotIn('.agents/new-unbound.py',{row['path'] for row in rows})

    def test_missing_old_document_is_rejected_even_if_evolving(self):
        verifier=self.anchor();(self.root/PCG_README).unlink()
        with self.assertRaisesRegex(EvidenceError,'file missing'):
            self.verified(verifier)

    def test_only_seven_exact_documents_are_allowed_to_evolve(self):
        self.assertEqual(len(EVOLVING_DOCS_V3),7)
        self.assertEqual(EVOLVING_DOCS_V3,EVOLVING_DOCS|{PCG_README})
        self.assertNotIn(self.FIXED_DOC,EVOLVING_DOCS_V3)
        self.assertTrue(all(path.endswith('.md') for path in EVOLVING_DOCS_V3))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path)
    parser.add_argument('--controls-only',action='store_true')
    args=parser.parse_args()
    if args.controls_only and args.report:
        parser.error('Controls-only execution cannot issue a historical acceptance report')
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(MilestoneHistoryControls))
    if not result.wasSuccessful():
        return 1
    if args.controls_only:
        return 0
    report=verify_all()
    report['controls']={'passed':True,'total':result.testsRun,'failed':[]}
    report['validator_source']=byte_record(Path(__file__).resolve().relative_to(ROOT).as_posix(),Path(__file__).read_bytes())
    if args.report:
        target=args.report.resolve()
        require(target.is_relative_to(ROOT/'Data/261006-PCG/reports') and
            any(part.startswith('refactor-step5') for part in target.relative_to(ROOT/'Data/261006-PCG/reports').parts[:-1]),
            'A new v3 history report must remain under a refactor-step5 PCG reports directory')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x',encoding='utf-8',newline='\n') as stream:
            json.dump(report,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print('Historical milestones passed: '+str(report['historical_bindings_by_commit'])+' bindings across three exact Git commits; '
        +str(report['frozen_business_sources'])+' frozen business sources; '+str(report['unique_historical_paths'])+' unique paths')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
