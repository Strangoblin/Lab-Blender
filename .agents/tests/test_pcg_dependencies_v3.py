"""Current AST dependency audit, preserving byte-bound v1/v2 checkers.

Scans all active QA readers plus new native stages/recipes/pipeline entries.
Frozen baseline capture tools remain historical and are excluded. QA and
preview readers cannot import GN, recipes, builder or orchestration entries,
including static transitive imports through a helper. No business code runs.
"""
import argparse
import ast
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import unittest

import test_pcg_dependencies_v2 as previous

ROOT=previous.ROOT
SCRIPTS=previous.SCRIPTS
PCG=previous.PCG
ACTIVE_DIRS=previous.ACTIVE_DIRS
REQUIRED_QA=('validate_current_flow.py','validate_contract_lab.py','quality.py',
             'validate_semi_pilot.py','validate_terrace_pilot.py')
FROZEN_QA=frozenset(name.rsplit('.',1)[1]+'.py' for name in previous.historical.FROZEN_MODULES
                    if name.startswith('pcg.qa.'))


def qa_paths():
    return sorted({*(PCG/'qa'/name for name in REQUIRED_QA),
                   *(p for p in (PCG/'qa').rglob('*.py') if p.name not in FROZEN_QA)})


def builder_entry(imported):
    parts=imported.split('.')
    if len(parts)>=3 and parts[:2]==['pcg','pipeline']:
        name=parts[2]
        return name.startswith(('build_','compile_','generate_','develop')) or name in ('pcg','runtime')
    return False


@contextmanager
def current_policy():
    old_dirs,old_qa=previous.ACTIVE_DIRS,previous.QA_NAMES
    old_forbidden=previous.historical._forbidden

    def forbidden(imported,*,qa,old):
        reason=old_forbidden(imported,qa=qa,old=old)
        if reason:return reason
        if qa and builder_entry(imported):
            return 'independent reader imports a builder/orchestrator entry'
        return None

    previous.ACTIVE_DIRS=ACTIVE_DIRS
    previous.QA_NAMES=tuple(sorted({path.name for path in qa_paths()}))
    previous.historical._forbidden=forbidden
    try:
        yield
    finally:
        previous.ACTIVE_DIRS,previous.QA_NAMES=old_dirs,old_qa
        previous.historical._forbidden=old_forbidden


def dependency_violations(source,module,*,reader=False,old=None):
    with current_policy():
        return previous.dependency_violations(source,module,reader=reader,old=old)


def static_edges(source,module,known):
    """Resolve only static module identities; dynamic lint remains inherited."""
    try:tree=ast.parse(source)
    except SyntaxError:return []
    edges=[]
    for node in ast.walk(tree):
        names=[]
        if isinstance(node,ast.Import):
            names=[alias.name for alias in node.names]
        elif isinstance(node,ast.ImportFrom):
            imported=node.module or ''
            if node.level:
                try:imported=previous.historical._resolve_relative(module,imported,node.level)
                except ValueError:continue
            names=[imported,*(imported+'.'+alias.name for alias in node.names if alias.name!='*')]
        for name in names:
            parts=name.split('.')
            for length in range(len(parts),0,-1):
                target='.'.join(parts[:length])
                if target in known:
                    edges.append((target,node.lineno));break
    return sorted(set(edges))


def transitive_reader_violations(sources,readers):
    edges={module:static_edges(source,module,sources) for module,source in sources.items()}
    issues=[]
    for reader in sorted(readers):
        seen=set();pending=[(reader,[reader])]
        while pending:
            current,chain=pending.pop()
            if current in seen:continue
            seen.add(current)
            for target,line in edges.get(current,[]):
                parts=target.split('.')
                blocked=parts[:2] in (['pcg','gn'],['pcg','recipes']) or builder_entry(target)
                if blocked:
                    issues.append({'module':reader,'line':line,'import':target,
                                   'reason':'independent reader reaches a generator through a static import chain',
                                   'chain':chain+[target]})
                else:pending.append((target,chain+[target]))
            # A reached helper is also read under the reader policy. This
            # catches static imported-namespace attribute calls and constant
            # dynamic imports even when the statement's base is `pcg`.
            if current!=reader:
                for found in dependency_violations(sources[current],current,reader=True):
                    if any(row['module']==reader and row.get('chain')==chain+[found.get('import')]
                           for row in issues):continue
                    issues.append(found|{'module':reader,'reason':'independent reader reaches a forbidden helper import',
                                         'chain':chain+([found['import']] if 'import' in found else [])})
    return issues


def audit_current():
    paths={path for directory in ACTIVE_DIRS for path in (PCG/directory).rglob('*.py')}
    paths.update(qa_paths())
    files,issues,sources,readers=[],[],{},set()
    for path in sorted(paths):
        relative=path.relative_to(ROOT).as_posix()
        if not path.is_file():
            issues.append({'path':relative,'reason':'required current QA entry missing'});continue
        module='.'.join(path.relative_to(SCRIPTS).with_suffix('').parts)
        if module.endswith('.__init__'):module=module.removesuffix('.__init__')
        data=path.read_bytes();source=data.decode('utf-8')
        reader=path.is_relative_to(PCG/'qa') or path.name.startswith('preview_')
        found=dependency_violations(source,module,reader=reader)
        files.append(previous.source_record(path,data)|{'independent_reader':reader,'imports_valid':not found})
        sources[module]=source
        if reader:readers.add(module)
        issues.extend(found)
    issues.extend(transitive_reader_violations(sources,readers))
    for row in files:
        if previous.source_record(ROOT/row['path'])['sha256']!=row['sha256']:
            issues.append({'path':row['path'],'reason':'audited source changed during inspection'})
    return {'schema':'pcg.core.dependency-boundary/v3','passed':not issues,
            'files':files,'total':len(files),'violations':issues,
            'excluded_frozen_qa':sorted(FROZEN_QA),
            'scope':'All active core/GN/adapters/pipeline/recipes modules and QA readers; frozen baseline readers excluded. QA and preview imports reject GN/recipes/builders/orchestrators, including known static transitive helpers.',
            'limits':'Pure AST dependency lint, preserving previous alias/dynamic-import controls. Not a security sandbox for arbitrary runtime execution or processes.'}


class DependencyControls(previous.DependencyControls):
    def rejected(self,source,*,reader=False,module='pcg.core.fixture'):
        self.assertTrue(dependency_violations(source,module,reader=reader,
                       old={'pcg_type_style','pcg_structure_core','validate_building_pcg'}),source)

    def test_current_toolchain(self):
        report=audit_current()
        self.assertTrue(report['passed'],report['violations'])

    def test_new_native_stage_builder_is_allowed(self):
        source='from pcg.gn.native_stages_v2 import NativePlan\nfrom pcg.recipes.terrace import compile_recipe'
        self.assertEqual(dependency_violations(source,'pcg.pipeline.build_terrace_pilot',old=set()),[])

    def test_new_terrace_qa_is_allowed_to_read_quality(self):
        source='from pcg.qa.validate_terrace_pilot import close\nfrom pcg.core.mesh import Probe'
        self.assertEqual(dependency_violations(source,'pcg.pipeline.preview_terrace_pilot',reader=True,old=set()),[])

    def test_reader_rejects_new_native_stage_and_recipe(self):
        for source in ('from pcg.gn.native_stages_v2 import NativePlan',
                       'from pcg.recipes.terrace import compile_recipe',
                       'from pcg import gn as g\ng.native_stages_v2.compile_recipe()',
                       'from importlib import import_module as load\nload("pcg.recipes.terrace")'):
            self.rejected(source,reader=True,module='pcg.qa.validate_terrace_pilot')

    def test_reader_rejects_builder_and_develop_dispatch(self):
        for source in ('from pcg.pipeline.build_terrace_pilot import main',
                       'from pcg.pipeline.develop_v2 import main',
                       'from pcg.pipeline import runtime',
                       'import importlib as il\nload=il.import_module\nload("pcg.pipeline.develop_v2")'):
            self.rejected(source,reader=True,module='pcg.qa.validate_terrace_pilot')

    def test_preview_rejects_builder_same_as_qa(self):
        self.rejected('from pcg.pipeline.build_terrace_pilot import main',reader=True,
                      module='pcg.pipeline.preview_terrace_pilot')

    def test_develop_v2_can_orchestrate_builders(self):
        source='from pcg.pipeline.runtime import launch\nfrom pcg.pipeline.build_terrace_pilot import main'
        self.assertEqual(dependency_violations(source,'pcg.pipeline.develop_v2',old=set()),[])

    def test_frozen_qa_capture_tools_are_excluded(self):
        self.assertEqual(FROZEN_QA,{'capture_baseline.py','capture_cold_performance.py','verify_baseline.py'})
        names={path.name for path in qa_paths()}
        self.assertTrue(FROZEN_QA.isdisjoint(names))
        self.assertIn('validate_terrace_pilot.py',names)

    def test_static_helper_chain_cannot_hide_generator(self):
        sources={'pcg.qa.reader':'from pcg.pipeline.helper import close',
                 'pcg.pipeline.helper':'from pcg.gn.native_stages_v2 import NativePlan',
                 'pcg.gn.native_stages_v2':'import json'}
        rows=transitive_reader_violations(sources,{'pcg.qa.reader'})
        self.assertEqual(rows[0]['chain'],['pcg.qa.reader','pcg.pipeline.helper','pcg.gn.native_stages_v2'])

    def test_allowed_reader_helper_chain_and_cycles(self):
        sources={'pcg.qa.reader':'from pcg.core.mesh import Probe',
                 'pcg.core.mesh':'from pcg.core.rna import parameters',
                 'pcg.core.rna':'from pcg.core.mesh import Probe'}
        self.assertEqual(transitive_reader_violations(sources,{'pcg.qa.reader'}),[])

    def test_helper_alias_or_dynamic_call_cannot_hide_builder(self):
        for helper in ('from pcg import pipeline as p\np.build_terrace_pilot.main()',
                       'import importlib as il\nload=il.import_module\nload("pcg.pipeline.build_terrace_pilot")'):
            sources={'pcg.qa.reader':'from pcg.pipeline.helper import close',
                     'pcg.pipeline.helper':helper}
            rows=transitive_reader_violations(sources,{'pcg.qa.reader'})
            self.assertTrue(rows)
            self.assertEqual(rows[0]['chain'][:2],['pcg.qa.reader','pcg.pipeline.helper'])

    def test_all_historical_configuration_restored(self):
        before=(previous.ACTIVE_DIRS,previous.QA_NAMES,previous.historical.ACTIVE_DIRS,
                previous.historical.QA_NAMES,previous.historical._forbidden)
        dependency_violations('import json','pcg.qa.validate_terrace_pilot',reader=True)
        after=(previous.ACTIVE_DIRS,previous.QA_NAMES,previous.historical.ACTIVE_DIRS,
               previous.historical.QA_NAMES,previous.historical._forbidden)
        self.assertEqual(before,after)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--report',type=Path)
    p.add_argument('--controls-only',action='store_true',help='Run text controls before final source inventory stabilizes')
    args=p.parse_args()
    if args.controls_only and args.report:p.error('A controls-only run cannot issue a final dependency report')
    names=unittest.defaultTestLoader.getTestCaseNames(DependencyControls)
    suite=unittest.TestSuite(DependencyControls(name) for name in names
                            if not(args.controls_only and name=='test_current_toolchain'))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if args.controls_only:return 0 if result.wasSuccessful() else 1
    report=audit_current()
    report['controls']={'passed':result.wasSuccessful(),'total':result.testsRun,
                        'failed':[str(t) for t,_ in result.errors+result.failures]}
    report['validator_source']=previous.source_record(Path(__file__).resolve())
    report['historical_checkers']=[previous.source_record(Path(module.__file__).resolve())
                                   for module in (previous,previous.historical)]
    report['python']=list(sys.version_info[:3]);report['passed']&=result.wasSuccessful()
    if args.report:
        target=args.report.resolve()
        if not target.is_relative_to(ROOT/'Data/261006-PCG/reports/refactor-step4'):
            p.error('Final report must be a fresh path under refactor-step4 reports')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream:
            stream.write((json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
