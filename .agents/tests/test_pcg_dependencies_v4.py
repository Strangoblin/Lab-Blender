"""Current dependency audit for the completed real-pilot milestone.

Reuse the immutable AST policy and controls; only add explicit remaining-pilot
controls and new report roots. No old receipts or checkers are rewritten.
"""
import argparse
import json
from pathlib import Path
import sys
import unittest

import test_pcg_dependencies_v3 as previous

ROOT = previous.ROOT


class PilotDependencyControls(previous.DependencyControls):
    def test_remaining_reader_cannot_import_pilot_builder(self):
        self.rejected('from pcg.pipeline.build_slab_pilot import main', reader=True,
                      module='pcg.qa.validate_remaining_pilots')

    def test_new_launcher_can_import_previous_launcher(self):
        self.assertEqual(previous.dependency_violations(
            'from pcg.pipeline.develop_v2 import main', 'pcg.pipeline.develop_v3', old=set()), [])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PilotDependencyControls))
    if not result.wasSuccessful():
        return 1
    report = previous.audit_current()
    report['controls'] = {'passed': True, 'total': result.testsRun, 'failed': []}
    report['validator_source'] = previous.previous.source_record(Path(__file__))
    report['historical_checkers'] = [previous.previous.source_record(ROOT / '.agents/tests' / name)
        for name in ('test_pcg_dependencies.py', 'test_pcg_dependencies_v2.py', 'test_pcg_dependencies_v3.py')]
    report['python'] = list(sys.version_info[:3])
    if args.report:
        target = args.report.resolve()
        if not any(target.is_relative_to(ROOT / 'Data/261006-PCG/reports' / step)
                   for step in ('refactor-step4b', 'refactor-step4c')):
            parser.error('New final report must stay inside remaining-pilot reports')
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    print('Current pilot dependency audit: ' + str(report['total']) + ' modules; '
          + str(len(report['violations'])) + ' violations')
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
