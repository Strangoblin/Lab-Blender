"""Verify immutable step-2/3 evidence against the accepted step-3 Git commit.

Historical records are checked against exact Git blobs, never rewritten or
expanded to contain newer modules. Current blend, report, image and Python
bytes remain protected. Only six explicit active documentation entries may
evolve; their historical bytes are still checked against the same commit.
This is an offline provenance check, not a new Blender/visual certification.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
ACCEPTED_COMMIT = '64adf82f41a2e90ba9bb527266e17f1bb333f282'
RECEIPTS = ('Data/261006-PCG/reports/refactor-step2/step2-evidence.json',
            'Data/261006-PCG/reports/refactor-step3/step3-evidence.json')
SNAPSHOT = 'Data/261006-PCG/manifests/261006-PCG.type-style.source-snapshot.json'
EVOLVING_DOCS = frozenset((
    '.agents/agents/blender-agent/workflows/building-pcg-development.md',
    '.agents/agents/blender-agent/references/building-pcg-refactor-plan.md',
    '.agents/agents/blender-agent/memory/building-pcg.md',
    '.agents/agents/blender-agent/memory/MEMORY.md',
    '.agents/knowledge/blender/README.md',
    '.agents/agents/blender-agent/references/pcg/semi-pilot-step3.md',
))


class EvidenceError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise EvidenceError(message)


def relative_path(value):
    require(isinstance(value,str) and bool(value), 'Invalid empty/non-string record path')
    require('\\' not in value and ':' not in value and '\0' not in value,
            'Record path is not a normalized repository-relative POSIX path: '+repr(value))
    path = PurePosixPath(value)
    require(not path.is_absolute() and all(part not in ('','.', '..') for part in value.split('/'))
            and path.as_posix()==value, 'Record path escapes or is not canonical: '+repr(value))
    return value


def digest(data):
    return hashlib.sha256(data).hexdigest()


def byte_record(path,data):
    return {'path':relative_path(path),'sha256':digest(data),'bytes':len(data)}


class HistoricalEvidence:
    def __init__(self,root=ROOT,commit=ACCEPTED_COMMIT,*,accepted_commit=ACCEPTED_COMMIT,
                 evolving_docs=EVOLVING_DOCS):
        self.root=Path(root).resolve()
        require(isinstance(commit,str) and bool(re.fullmatch(r'[0-9a-f]{7,40}',commit)),
                'Commit must be an explicit hexadecimal Git object identity')
        result=self.git(['rev-parse','--verify',commit+'^{commit}'])
        self.commit=result.decode('ascii').strip()
        require(self.commit==accepted_commit,'Commit differs from the accepted evidence anchor')
        self.evolving_docs=frozenset(relative_path(p) for p in evolving_docs)
        self._blobs={};self._historical={};self._current={}

    def git(self,args):
        # No shell text or string-built command. commit:path is one opaque
        # Git argument; paths are canonical and cannot escape the repository.
        result=subprocess.run(['git',*args],cwd=self.root,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,check=False)
        if result.returncode:
            raise EvidenceError('Git evidence object unavailable: '+repr(args))
        return result.stdout

    def blob(self,path):
        path=relative_path(path)
        if path not in self._blobs:
            self._blobs[path]=self.git(['show',self.commit+':'+path])
        return self._blobs[path]

    def current(self,path):
        path=relative_path(path)
        target=(self.root/path).resolve()
        require(target.is_relative_to(self.root),'Current record target escapes repository: '+path)
        require(target.is_file(),'Current evidence file missing: '+path)
        return target.read_bytes()

    def verify_record(self,record):
        require(isinstance(record,dict),'Record is not an object')
        path=relative_path(record.get('path'))
        expected=record.get('sha256')
        require(isinstance(expected,str) and bool(re.fullmatch(r'[0-9a-f]{64}',expected)),
                'Invalid SHA-256 binding: '+path)
        size=record.get('bytes')
        require(size is None or type(size) is int and size>=0,'Invalid byte count: '+path)
        data=self.blob(path)
        require(digest(data)==expected and (size is None or len(data)==size),
                'Historical Git blob differs from recorded evidence: '+path)
        observed=byte_record(path,data)
        prior=self._historical.get(path)
        require(prior is None or prior==observed,'Conflicting historical bindings: '+path)
        self._historical[path]=observed
        current=byte_record(path,self.current(path))
        if path not in self.evolving_docs:
            require(current==observed,'Protected current file differs from historical evidence: '+path)
        self._current[path]=current
        return data

    def verify_current_anchor(self,path):
        """Receipts and frozen snapshots also bind their own current bytes."""
        path=relative_path(path)
        return self.verify_record(byte_record(path,self.blob(path)))

    def nested_bindings(self,value):
        """Walk report record dictionaries without executing reader/generator code."""
        if isinstance(value,dict):
            if isinstance(value.get('path'),str) and 'sha256' in value:
                self.verify_record(value)
            for child in value.values():self.nested_bindings(child)
        elif isinstance(value,list):
            for child in value:self.nested_bindings(child)

    def verify_receipt(self,path):
        receipt=json.loads(self.verify_current_anchor(path).decode('utf-8'))
        step=2 if '/refactor-step2/' in path else 3
        require(receipt.get('schema')==f'pcg.refactor.step{step}-evidence/v1' and receipt.get('passed') is True,
                'Invalid historical step receipt: '+path)
        records=receipt.get('records')
        require(isinstance(records,list) and bool(records),'Empty/non-list receipt records: '+path)
        names=[relative_path(row.get('path')) for row in records]
        require(len(names)==len(set(names)),'Duplicate historical record paths: '+path)
        json_records=[]
        for row in records:
            data=self.verify_record(row)
            if row['path'].endswith('.json'):
                json_records.append(json.loads(data.decode('utf-8')))
        for value in json_records:self.nested_bindings(value)
        results=receipt.get('results')
        require(isinstance(results,dict) and all(type(v) is int and v>0 for v in results.values()),
                'Invalid historical result counters: '+path)
        return {'path':path,'records':len(records),'results':results}

    def verify(self,receipts=RECEIPTS,snapshot=SNAPSHOT):
        steps=[self.verify_receipt(relative_path(path)) for path in receipts]
        frozen=json.loads(self.verify_current_anchor(snapshot).decode('utf-8'))
        scripts=frozen.get('scripts')
        require(isinstance(scripts,dict) and bool(scripts),'Frozen source snapshot is empty')
        for path,expected in scripts.items():
            require(path.endswith('.py'),'Frozen source is not a Python file: '+path)
            self.verify_record({'path':path,'sha256':expected})
        return {'schema':'pcg.history.commit-evidence/v1','verified_utc':datetime.now(timezone.utc).isoformat(),
                'passed':True,'accepted_commit':self.commit,'steps':steps,
                'frozen_business_sources':len(scripts),
                'historical_records':[self._historical[p] for p in sorted(self._historical)],
                'protected_current_count':sum(p not in self.evolving_docs for p in self._current),
                'evolving_current_docs':[self._current[p]|{'historical_sha256':self._historical[p]['sha256']}
                                        for p in sorted(self._current) if p in self.evolving_docs],
                'scope':'Exact accepted Git blobs and immutable current assets/evidence/code. Active documentation may evolve; historical receipts and report bytes are never rewritten. New modules require a separate current dependency audit.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--commit',default=ACCEPTED_COMMIT)
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    report=HistoricalEvidence(commit=args.commit).verify()
    report['validator_source']=byte_record(Path(__file__).resolve().relative_to(ROOT).as_posix(),Path(__file__).read_bytes())
    if args.report:
        target=args.report.resolve()
        require(target.is_relative_to(ROOT/'Data/261006-PCG/reports/refactor-step4'),
                'New report must remain under refactor-step4 reports')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream:
            stream.write((json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    print('PCG historical evidence passed: '+str(len(report['historical_records']))
          +' unique byte bindings; '+str(report['frozen_business_sources'])+' frozen business sources; commit '+report['accepted_commit'])
    return 0


if __name__=='__main__':
    raise SystemExit(main())
