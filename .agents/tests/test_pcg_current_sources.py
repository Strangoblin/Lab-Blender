"""Bounded temporary-file controls for immutable source and rebuild planning."""
import copy
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'agents/blender-agent/scripts'
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, write_json
from pcg.pipeline.freeze_sources import freeze, MANIFEST
from pcg.pipeline.build_package import (package_paths, validate_preflight, accepted_reuse, reject_external_assets,
    EVIDENCE, ACCEPTED_QA, PREVIOUS_REGISTRY, COMPILERS)
from pcg.pipeline import current
from pcg.registry import runtime_v3
from pcg.registry.runtime_v3 import SOURCE_DIRECTORY, ROLES, validate_source_package


class CurrentSourceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        paths = ('Data/261006-PCG/261006-PCG.blend',
            'Data/261006-PCG/references/261006-PCG-References.blend',
            'Data/261006-PCG/references/261011-PCG-References.blend')
        self.originals = []
        for role, name in zip(ROLES, paths):
            path = self.root / name; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((role + '-exact-original').encode())
            self.originals.append({**file_record(path, root=self.root), 'role': role})
        self.preflight = {'schema': 'pcg.final-preflight/v1', 'passed': True,
            'targets': list(paths), 'checks': [{'target': name, 'exit_code': 0} for name in paths], 'processes': []}

    def create(self):
        return freeze(self.root, self.originals, self.preflight, {'path': 'preflight.json'})

    def test_exact_copies_and_production_independence(self):
        package = self.create()
        self.assertEqual(package, read_json(self.root / MANIFEST))
        for row in self.originals:
            (self.root / row['path']).write_bytes(b'promoted replacement')
        paths = validate_source_package(package, self.originals, root=self.root)
        self.assertEqual(set(paths), set(ROLES))
        self.assertEqual(paths['release'].read_bytes(), b'release-exact-original')

    def test_reject_missing_and_tampered_source(self):
        package = self.create(); frozen = self.root / package['sources'][0]['frozen']['path']
        frozen.write_bytes(b'tampered')
        with self.assertRaises(ValueError): validate_source_package(package, self.originals, root=self.root)
        frozen.unlink()
        with self.assertRaises(ValueError): validate_source_package(package, self.originals, root=self.root)

    def test_reject_false_original_identity_and_destination_escape(self):
        package = self.create()
        changed = copy.deepcopy(package); changed['sources'][0]['original']['sha256'] = '0' * 64
        with self.assertRaises(ValueError): validate_source_package(changed, self.originals, root=self.root)
        changed = copy.deepcopy(package); changed['sources'][0]['frozen']['path'] = '../escape.blend'
        with self.assertRaises(ValueError): validate_source_package(changed, self.originals, root=self.root)

    def test_reject_duplicate_roles_and_existing_destination(self):
        package = self.create()
        changed = copy.deepcopy(package); changed['sources'][0]['role'] = 'batch1-study'
        with self.assertRaises(ValueError): validate_source_package(changed, self.originals, root=self.root)
        with self.assertRaises(FileExistsError): self.create()

    def test_preflight_and_changed_original_reject_without_writes(self):
        self.preflight['processes'] = [{'ProcessId': 100}]
        with self.assertRaises(ValueError): self.create()
        self.preflight['processes'] = []
        (self.root / self.originals[0]['path']).write_bytes(b'unsaved or changed original')
        with self.assertRaises(ValueError): self.create()
        self.assertFalse((self.root / SOURCE_DIRECTORY).exists())

    def test_preflight_checks_must_match_exact_targets(self):
        for change in ('wrong-check', 'duplicate-check', 'duplicate-target', 'failed-check', 'boolean-exit'):
            with self.subTest(change=change):
                receipt = copy.deepcopy(self.preflight)
                if change == 'wrong-check': receipt['checks'][0]['target'] = 'other.blend'
                if change == 'duplicate-check': receipt['checks'][0] = receipt['checks'][1]
                if change == 'duplicate-target': receipt['targets'].append(receipt['targets'][0])
                if change == 'failed-check': receipt['checks'][0]['exit_code'] = 1
                if change == 'boolean-exit': receipt['checks'][0]['exit_code'] = False
                with self.assertRaises(ValueError):
                    freeze(self.root, self.originals, receipt, {'path': 'preflight.json'})
                self.assertFalse((self.root / SOURCE_DIRECTORY).exists())

    def test_copy_failure_rolls_back_only_its_new_files(self):
        unrelated = self.root / SOURCE_DIRECTORY / 'keep.json'
        unrelated.parent.mkdir(parents=True); unrelated.write_bytes(b'preserve')
        with patch('pcg.pipeline.freeze_sources.shutil.copyfileobj', side_effect=OSError('simulated disk error')):
            with self.assertRaises(OSError): self.create()
        self.assertEqual(list(unrelated.parent.iterdir()), [unrelated])
        self.assertEqual(unrelated.read_bytes(), b'preserve')

    def test_current_registry_resolves_after_production_replacement(self):
        self.create()
        registry = {'schema': 'pcg.runtime-registry/v3', 'source': self.originals[0],
            'source_package': file_record(self.root / MANIFEST, root=self.root)}
        registry_path = self.root / 'registry.json'; write_json(registry_path, registry)
        for row in self.originals:
            (self.root / row['path']).unlink()
        research = {'artifacts': self.originals}
        with patch.object(runtime_v3, 'ROOT', self.root), patch.object(runtime_v3.runtime_v2,
                'validate_registry', return_value=research), patch('pcg.registry.runtime_v3.verify_file',
                side_effect=lambda row, **_: __import__('pcg.core.io', fromlist=['verify_file']).verify_file(row, root=self.root)):
            loaded = runtime_v3.load_registry('registry.json')
            self.assertEqual(set(runtime_v3.source_paths(loaded)), set(ROLES))
            (self.root / MANIFEST).write_bytes(b'changed manifest')
            with self.assertRaises(ValueError): runtime_v3.load_registry('registry.json')

    def test_scope_version_and_fresh_output_boundaries(self):
        targets, recovery = package_paths('all', 'v3-smoke', root=self.root)
        self.assertEqual(set(targets), set(ROLES))
        self.assertEqual(len(set([*targets.values(), *recovery.values()])), 6)
        for bad in ('', '..', '../escape', 'v1/escape', 'v1.blend', 'a' * 65):
            with self.assertRaises(ValueError): package_paths('release', bad, root=self.root)
        only, _ = package_paths('batch2-study', 'v4', root=self.root)
        self.assertEqual(set(only), {'batch2-study'})
        path = targets['release']; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b'exists')
        with self.assertRaises(FileExistsError): package_paths('all', 'v3-smoke', root=self.root)

    def test_build_preflight_exact_targets_and_writer_resolution(self):
        targets, _ = package_paths('release', 'test', root=self.root)
        names = [path.relative_to(self.root).as_posix() for path in targets.values()]
        receipt = {'schema': 'pcg.fresh-write-preflight/v1', 'passed': True, 'targets': names,
            'checks': [{'target': name, 'exit_code': 0} for name in names], 'processes': []}
        validate_preflight(receipt, targets, root=self.root)
        receipt['checks'][0]['target'] = 'wrong.blend'
        with self.assertRaises(ValueError): validate_preflight(receipt, targets, root=self.root)
        receipt['checks'][0]['target'] = names[0]; receipt['checks'][0]['exit_code'] = 1
        with self.assertRaises(ValueError): validate_preflight(receipt, targets, root=self.root)
        receipt['background_only_resolution'] = True
        validate_preflight(receipt, targets, root=self.root)
        receipt['processes'] = [{'CommandLine': 'blender.exe user.blend'}]
        with self.assertRaises(ValueError): validate_preflight(receipt, targets, root=self.root)

    def test_current_launcher_routes_without_legacy_forwarding(self):
        with patch.object(current, 'run_worker', return_value=0) as blender, patch.object(
                current.subprocess, 'call', return_value=0) as ordinary:
            self.assertEqual(current.main(['validate', '--candidate', 'saved.blend', '--report', 'qa.json']), 0)
            self.assertEqual(blender.call_args.args[0].name, 'release_validate.py')
            self.assertEqual(blender.call_args.args[1], ['--candidate', 'saved.blend', '--report', 'qa.json'])
            self.assertEqual(current.main(['profile', 'compare', '--blender', 'blender.exe', '--report', 'perf.json']), 0)
            self.assertEqual(Path(ordinary.call_args.args[0][1]).name, 'profile_release.py')
            self.assertEqual(ordinary.call_args.args[0][2:], ['compare', '--blender', 'blender.exe', '--report', 'perf.json'])
        with patch.object(current, 'prepare_build') as preparation, patch.object(current, 'run_worker', return_value=0):
            self.assertEqual(current.main(['build', '--help']), 0)
            preparation.assert_not_called()


class AcceptedReuseTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.records = []
        def put(name, data, *, bound=True):
            path = self.root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(data)
            record = file_record(path, root=self.root)
            if bound: self.records.append(record)
            return record
        self.put = put
        prefix = '.agents/agents/blender-agent/scripts/'
        for name in COMPILERS:
            put(prefix + name, b'from pcg.core.common import VALUE\n')
        put(prefix + 'pcg/__init__.py', b'"""Accepted PCG package."""\n')
        self.helper = prefix + 'pcg/core/common.py'
        put(self.helper, b'VALUE = 1\n')
        original = put('Data/261006-PCG/sources/legacy-v1/release.blend', b'exact-frozen-original', bound=False)
        logical = {**original, 'path': 'Data/261006-PCG/261006-PCG.blend'}
        self.frozen = {'release': self.root / original['path']}
        carrier = put('Data/261006-PCG/candidates/refactor-step5/accepted.blend', b'accepted-native-definitions')
        behavior = put('Data/behavior.json', b'{"environment":{"blender_version":"5.2.0 LTS","blender_build_hash":"testhash"}}')
        rows = [{'id': i, 'root_group': 'Native' + str(i)} for i in range(12)]
        put(PREVIOUS_REGISTRY, __import__('json').dumps({'recipes': rows, 'source': logical}).encode())
        source_package = put('Data/261006-PCG/sources/legacy-v1/manifest.json', b'{"frozen":true}', bound=False)
        self.registry = {'recipes': rows, 'source': logical, 'source_package': source_package}
        self.research = {'artifacts': [logical]}
        self.identity = {'version': '5.2.0 LTS', 'build_hash': 'testhash'}
        put(ACCEPTED_QA, __import__('json').dumps({'passed': True, 'fail_count': 0,
            'accepted_behavior': behavior, 'candidates': {'release': {'candidate': carrier, 'case_count': 152}}}).encode())
        path = self.root / EVIDENCE
        write_json(path, {'schema': 'pcg.refactor.step5-evidence/v1', 'passed': True, 'records': self.records})

    def gate(self):
        return accepted_reuse(self.registry, self.research, self.frozen, self.identity, root=self.root)

    def test_exact_accepted_gate_binds_carrier_and_recursive_code(self):
        carrier, proof = self.gate()
        self.assertEqual(carrier.read_bytes(), b'accepted-native-definitions')
        self.assertEqual(proof['compiled_recipes'], 0)
        self.assertEqual(len(proof['compiler_import_closure']), 4)
        self.assertEqual(proof['blender'], self.identity)

    def test_missing_compiler_dependency_is_rejected(self):
        (self.root / self.helper).unlink()
        with self.assertRaises(ValueError): self.gate()

    def test_tampered_compiler_dependency_is_rejected(self):
        (self.root / self.helper).write_bytes(b'VALUE = 2\n')
        with self.assertRaises(ValueError): self.gate()

    def test_blender_identity_mismatch_or_missing_is_rejected(self):
        for identity in ({}, {'version': '5.2.0 LTS', 'build_hash': 'changed'},
                         {'version': '5.3.0', 'build_hash': 'testhash'}):
            with self.subTest(identity=identity), self.assertRaises(ValueError):
                accepted_reuse(self.registry, self.research, self.frozen, identity, root=self.root)

    def test_changed_recipe_rows_source_and_qa_are_rejected(self):
        original = copy.deepcopy(self.registry)
        self.registry['recipes'][0]['root_group'] = 'ChangedNative'
        with self.assertRaises(ValueError): self.gate()
        self.registry = original
        self.frozen['release'].write_bytes(b'changed-frozen-original')
        with self.assertRaises(ValueError): self.gate()

    def test_changed_accepted_expected_hash_is_rejected(self):
        (self.root / ACCEPTED_QA).write_bytes(b'{"passed":true}')
        with self.assertRaises(ValueError): self.gate()


class AppendedAssetTests(unittest.TestCase):
    def data(self, *, linked=False, images=()):
        # Append may retain an unused Library ID even when every actual
        # datablock is local. The dependency decision must follow those IDs.
        value = SimpleNamespace(library=object() if linked else None)
        return SimpleNamespace(data=SimpleNamespace(libraries=[object()],
            user_map=lambda: [value], images=list(images)))

    def test_unused_library_record_with_only_local_ids_is_allowed(self):
        with patch.dict(sys.modules, {'bpy': self.data()}):
            reject_external_assets()

    def test_actual_linked_id_is_rejected(self):
        with patch.dict(sys.modules, {'bpy': self.data(linked=True)}), self.assertRaisesRegex(
                ValueError, 'linked datablock'):
            reject_external_assets()

    def test_images_require_generated_or_completely_packed_content(self):
        allowed = [SimpleNamespace(source='GENERATED'), SimpleNamespace(source='VIEWER'),
            SimpleNamespace(name='Packed', source='FILE', packed_file=object(), packed_files=()),
            SimpleNamespace(name='Tiled', source='TILED', packed_file=None, packed_files=(1, 2), tiles=(1, 2))]
        with patch.dict(sys.modules, {'bpy': self.data(images=allowed)}):
            reject_external_assets()
        rejected = [SimpleNamespace(name='External', source='FILE', packed_file=None, packed_files=()),
            SimpleNamespace(name='PartialTiles', source='TILED', packed_file=None, packed_files=(1,), tiles=(1, 2)),
            SimpleNamespace(name='Movie', source='MOVIE', packed_file=object(), packed_files=())]
        for image in rejected:
            with self.subTest(image=image.name), patch.dict(sys.modules, {'bpy': self.data(images=[image])}), self.assertRaisesRegex(
                    ValueError, 'external image'):
                reject_external_assets()


if __name__ == '__main__':
    unittest.main()
