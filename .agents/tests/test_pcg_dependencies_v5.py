"""Current native-package dependency audit without changing frozen checkers.

Registry runtime modules and both preview naming conventions are active. The
old registry capture is excluded only when its exact accepted bytes match.
QA/preview readers cannot reach GN, recipes or builders through static helpers,
import aliases or known dynamic imports. This remains AST lint, not a sandbox.
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import unittest

import test_pcg_dependencies_v4 as controls_v4
import test_pcg_dependencies_v3 as policy_v3

ROOT=policy_v3.ROOT
SCRIPTS=policy_v3.SCRIPTS
PCG=policy_v3.PCG
ACTIVE_DIRS=(*policy_v3.ACTIVE_DIRS,'registry')
FROZEN_REGISTRY={
    'path':'.agents/agents/blender-agent/scripts/pcg/registry/capture_registry.py',
    'sha256':'05cd8dd666b5b5a34fddf1515238154b03a614b6dacd7b1979f00ed168ea1605',
    'bytes':28301,
}
PIL_REVIEW_MODULE='pcg.pipeline.houses_contact_sheet'


def source_record(path,data=None):
    return policy_v3.previous.source_record(path,data)


def is_reader(path):
    return path.is_relative_to(PCG/'qa') or path.name.startswith('preview_') or path.name.endswith('_preview.py')


def builder_entry(imported):
    parts=imported.split('.')
    if len(parts)<3 or parts[:2]!=['pcg','pipeline']:
        return False
    name=parts[2]
    return (name.startswith(('build_','compile_','generate_','develop'))
            or name.endswith(('_build','_builder','_compile','_factory'))
            or name in ('pcg','runtime','register_runtime_v2'))


@contextmanager
def current_policy(module):
    """Extend policy only in memory; restore every historical global on exit."""
    base=policy_v3.previous.historical
    old_dirs,old_entry,old_forbidden=policy_v3.ACTIVE_DIRS,policy_v3.builder_entry,base._forbidden

    def forbidden(imported,*,qa,old):
        # This one offline contact-sheet utility imports the installed Pillow
        # bitmap reader. Builders/QA and all other external modules stay under
        # the same existing allowlist; this does not grant generator access.
        if module==PIL_REVIEW_MODULE and (imported=='PIL' or imported.startswith('PIL.')):
            return None
        return old_forbidden(imported,qa=qa,old=old)

    policy_v3.ACTIVE_DIRS=ACTIVE_DIRS
    policy_v3.builder_entry=builder_entry
    base._forbidden=forbidden
    try:
        yield
    finally:
        policy_v3.ACTIVE_DIRS,policy_v3.builder_entry,base._forbidden=old_dirs,old_entry,old_forbidden


def dependency_violations(source,module,*,reader=False,old=None):
    with current_policy(module):
        return policy_v3.dependency_violations(source.removeprefix('\ufeff'),module,reader=reader,old=old)


def transitive_reader_violations(sources,readers):
    edges={module:policy_v3.static_edges(source.removeprefix('\ufeff'),module,sources) for module,source in sources.items()}
    issues=[]
    for reader in sorted(readers):
        seen=set();pending=[(reader,[reader])]
        while pending:
            current,chain=pending.pop()
            if current in seen:
                continue
            seen.add(current)
            for target,line in edges.get(current,[]):
                blocked=target.split('.')[:2] in (['pcg','gn'],['pcg','recipes']) or builder_entry(target)
                if blocked:
                    issues.append({'module':reader,'line':line,'import':target,
                        'reason':'independent reader reaches a generator through a static import chain','chain':chain+[target]})
                else:
                    pending.append((target,chain+[target]))
            if current!=reader:
                for found in dependency_violations(sources[current],current,reader=True):
                    identity=chain+([found['import']] if 'import' in found else [])
                    if any(row['module']==reader and row.get('chain')==identity for row in issues):
                        continue
                    issues.append(found|{'module':reader,'reason':'independent reader reaches a forbidden helper import','chain':identity})
    return issues


def frozen_registry_matches(record):
    return record==FROZEN_REGISTRY


def audit_current():
    paths={path for directory in ACTIVE_DIRS for path in (PCG/directory).rglob('*.py')}
    paths.update(policy_v3.qa_paths())
    paths.add(PCG/'registry/runtime_v2.py')
    files,issues,sources,readers,excluded=[],[],{},set(),[]
    for path in sorted(paths):
        relative=path.relative_to(ROOT).as_posix()
        if not path.is_file():
            issues.append({'path':relative,'reason':'required current module missing'})
            continue
        data=path.read_bytes();record=source_record(path,data)
        if relative==FROZEN_REGISTRY['path']:
            if frozen_registry_matches(record):
                excluded.append(record)
                continue
            issues.append({'path':relative,'reason':'frozen registry capture exclusion has stale or altered bytes'})
        module='.'.join(path.relative_to(SCRIPTS).with_suffix('').parts)
        if module.endswith('.__init__'):
            module=module.removesuffix('.__init__')
        source=data.decode('utf-8');reader=is_reader(path)
        found=dependency_violations(source,module,reader=reader)
        files.append(record|{'independent_reader':reader,'imports_valid':not found})
        sources[module]=source
        if reader:
            readers.add(module)
        issues.extend(found)
    issues.extend(transitive_reader_violations(sources,readers))
    if excluded!=[FROZEN_REGISTRY]:
        issues.append({'path':FROZEN_REGISTRY['path'],'reason':'accepted frozen registry capture exclusion is missing'})
    for record in files:
        if source_record(ROOT/record['path'])['sha256']!=record['sha256']:
            issues.append({'path':record['path'],'reason':'audited source changed during inspection'})
    return {'schema':'pcg.core.dependency-boundary/v5','passed':not issues,'files':files,'total':len(files),
        'violations':issues,'independent_readers':sorted(readers),'active_directories':list(ACTIVE_DIRS),
        'excluded_frozen_sources':excluded,'excluded_frozen_qa':sorted(policy_v3.FROZEN_QA),
        'bounded_external_reader':{'module':PIL_REVIEW_MODULE,'allowed_namespace':'PIL','purpose':'offline immutable PNG contact sheets'},
        'scope':'All active core/GN/adapters/pipeline/recipes/registry Python modules and current QA readers. Both preview_*.py and *_preview.py are readers. Frozen capture_registry is excluded by exact hash and byte count; no business generators execute.',
        'limits':'Static known-import/alias/dynamic-identity and transitive-helper lint. Arbitrary runtime code, subprocesses or plugins are not sandboxed.'}


class NativePackageDependencyControls(controls_v4.PilotDependencyControls):
    def rejected(self,source,*,reader=False,module='pcg.core.fixture'):
        self.assertTrue(dependency_violations(source,module,reader=reader,
            old={'pcg_type_style','pcg_structure_core','validate_building_pcg'}),source)

    def test_current_toolchain(self):
        report=audit_current()
        self.assertTrue(report['passed'],report['violations'])

    def test_registry_runtime_allowed_for_reader_and_builder(self):
        source='from pcg.registry.runtime_v2 import load_registry\nfrom pcg.core.mesh import Probe'
        for module,reader in (('pcg.qa.package_validation',True),('pcg.pipeline.build_modular_package',False)):
            self.assertEqual(dependency_violations(source,module,reader=reader,old=set()),[])

    def test_both_preview_naming_conventions_are_readers(self):
        for name in ('preview_package.py','houses_preview.py','b2_remaining_preview.py','towers_preview.py'):
            path=PCG/'pipeline'/name
            self.assertTrue(is_reader(path))
            module='pcg.pipeline.'+path.stem
            self.rejected('from pcg.gn.graph import Graph',reader=is_reader(path),module=module)
            self.rejected('from pcg.recipes.batch1_houses import compile_recipe',reader=is_reader(path),module=module)

    def test_suffix_builder_imports_are_forbidden_in_readers(self):
        for name in ('houses_build','b2_remaining_build','towers_build','build_modular_package'):
            self.rejected('from pcg.pipeline.'+name+' import main',reader=True,module='pcg.qa.package_validation')

    def test_registry_cannot_hide_transitive_generator_from_reader(self):
        sources={'pcg.qa.reader':'from pcg.registry.helper import read',
                 'pcg.registry.helper':'from pcg.recipes.batch1_houses import compile_recipe',
                 'pcg.recipes.batch1_houses':'import json'}
        rows=transitive_reader_violations(sources,{'pcg.qa.reader'})
        self.assertTrue(rows)
        self.assertEqual(rows[0]['chain'],['pcg.qa.reader','pcg.registry.helper','pcg.recipes.batch1_houses'])

    def test_frozen_registry_exclusion_requires_all_exact_fields(self):
        self.assertTrue(frozen_registry_matches(dict(FROZEN_REGISTRY)))
        for key,value in (('sha256','0'*64),('bytes',0),('path','pcg/registry/capture_registry.py')):
            self.assertFalse(frozen_registry_matches(dict(FROZEN_REGISTRY,**{key:value})))

    def test_frozen_capture_registry_is_never_runtime_dependency(self):
        for source in ('from pcg.registry.capture_registry import main',
                       'from pcg.registry import capture_registry',
                       'import importlib as il\nil.import_module("pcg.registry.capture_registry")'):
            self.rejected(source,reader=True,module='pcg.qa.package_validation')

    def test_pillow_allowance_is_bound_to_only_contact_sheet_module(self):
        source='from PIL import Image, ImageDraw'
        self.assertEqual(dependency_violations(source,PIL_REVIEW_MODULE,old=set()),[])
        for module in ('pcg.qa.package_validation','pcg.pipeline.houses_build','pcg.pipeline.houses_preview'):
            self.rejected(source,module=module,reader=module.startswith('pcg.qa.'))
        self.rejected('from pcg.recipes.batch1_houses import compile_recipe',module=PIL_REVIEW_MODULE,reader=True)

    def test_v5_preserves_all_historical_policy_globals(self):
        base=policy_v3.previous.historical
        before=(policy_v3.ACTIVE_DIRS,policy_v3.builder_entry,base._forbidden,
                policy_v3.previous.ACTIVE_DIRS,policy_v3.previous.QA_NAMES,base.ACTIVE_DIRS,base.QA_NAMES)
        dependency_violations('import json','pcg.registry.runtime_v2',reader=True)
        after=(policy_v3.ACTIVE_DIRS,policy_v3.builder_entry,base._forbidden,
               policy_v3.previous.ACTIVE_DIRS,policy_v3.previous.QA_NAMES,base.ACTIVE_DIRS,base.QA_NAMES)
        self.assertEqual(before,after)

    def test_valid_utf8_bom_does_not_hide_generator_import(self):
        self.assertEqual(dependency_violations('\ufeffimport json','pcg.core.fixture',old=set()),[])
        self.rejected('\ufefffrom pcg.gn.graph import Graph',reader=True,module='pcg.pipeline.houses_preview')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path)
    parser.add_argument('--controls-only',action='store_true')
    args=parser.parse_args()
    if args.controls_only and args.report:
        parser.error('Controls-only execution cannot issue a final dependency inventory report')
    names=unittest.defaultTestLoader.getTestCaseNames(NativePackageDependencyControls)
    suite=unittest.TestSuite(NativePackageDependencyControls(name) for name in names
        if not(args.controls_only and name=='test_current_toolchain'))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    if args.controls_only:
        return 0 if result.wasSuccessful() else 1
    report=audit_current()
    report['controls']={'passed':result.wasSuccessful(),'total':result.testsRun,
        'failed':[str(test) for test,_ in result.errors+result.failures]}
    report['validator_source']=source_record(Path(__file__).resolve())
    report['historical_checkers']=[source_record(ROOT/'.agents/tests'/name) for name in
        ('test_pcg_dependencies.py','test_pcg_dependencies_v2.py','test_pcg_dependencies_v3.py','test_pcg_dependencies_v4.py')]
    report['python']=list(sys.version_info[:3]);report['passed']&=result.wasSuccessful()
    if args.report:
        target=args.report.resolve()
        if not target.is_relative_to(ROOT/'Data/261006-PCG/reports') or not any(part.startswith('refactor-step5') for part in target.relative_to(ROOT/'Data/261006-PCG/reports').parts[:-1]):
            parser.error('A new v5 report must remain under a refactor-step5 PCG reports directory')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x',encoding='utf-8',newline='\n') as stream:
            json.dump(report,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print('Current package dependency audit: '+str(report['total'])+' modules; '+str(len(report['violations']))+' violations')
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
