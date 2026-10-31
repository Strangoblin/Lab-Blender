"""Preserve accepted semi/terrace milestones while current modules evolve.

Each receipt is checked at its own exact Git commit. Its byte-bound code and
assets remain immutable; only the existing explicit activity docs may evolve.
Historical executable checkers are not rerun against a newer module inventory.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from verify_pcg_history import (ROOT, HistoricalEvidence, EVOLVING_DOCS,
                                byte_record, relative_path, require)

TERRACE_COMMIT = '4c5f053304095ad324af554817899baa2ab7171d'
TERRACE_RECEIPT = 'Data/261006-PCG/reports/refactor-step4/step4-terrace-evidence.json'


class TerraceHistory(HistoricalEvidence):
    def __init__(self, root=ROOT, commit=TERRACE_COMMIT, *, accepted_commit=TERRACE_COMMIT):
        super().__init__(root, commit, accepted_commit=accepted_commit, evolving_docs=EVOLVING_DOCS)

    def verify(self, receipt_path=TERRACE_RECEIPT):
        receipt = json.loads(self.verify_current_anchor(receipt_path).decode('utf-8'))
        require(receipt.get('schema') == 'pcg.refactor.step4-terrace-evidence/v1'
                and receipt.get('passed') is True, 'Invalid accepted terrace receipt')
        rows = receipt.get('records')
        require(isinstance(rows, list) and bool(rows), 'Empty terrace records')
        paths = [relative_path(row.get('path')) for row in rows]
        require(len(paths) == len(set(paths)), 'Duplicate terrace paths')
        for row in rows:
            self.verify_record(row)
        results = receipt.get('results')
        require(isinstance(results, dict) and bool(results)
                and all(type(v) is int and v > 0 for v in results.values()), 'Invalid terrace counters')
        return {'accepted_commit': self.commit, 'receipt': byte_record(receipt_path, self.blob(receipt_path)),
                'record_count': len(rows), 'results': results,
                'historical_records': [self._historical[p] for p in sorted(self._historical)],
                'evolving_current_docs': [self._current[p] | {'historical_sha256': self._historical[p]['sha256']}
                    for p in sorted(self._current) if p in self.evolving_docs]}


def verify_all():
    return {'schema': 'pcg.history.milestones/v2', 'passed': True,
            'verified_utc': datetime.now(timezone.utc).isoformat(),
            'step2_and_semi': HistoricalEvidence().verify(), 'terrace': TerraceHistory().verify(),
            'scope': 'Exact accepted Git blobs plus protected current bytes. Historical records keep their original commit and file coverage. New pilots require their own current validation.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    report = verify_all()
    report['validator_source'] = byte_record(Path(__file__).resolve().relative_to(ROOT).as_posix(), Path(__file__).read_bytes())
    if args.report:
        target = args.report.resolve()
        require(target.is_relative_to(ROOT / 'Data/261006-PCG/reports'), 'Report must stay in PCG reports')
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    print('Historical milestones passed: step2/semi146 bindings, terrace'
          + str(report['terrace']['record_count']) + ' receipt records')


if __name__ == '__main__':
    main()
