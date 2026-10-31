"""Independent offline controls for PCG utility boundaries and fingerprints.

The fixture mesh is an explicit triangle/point; expected relations do not call
any legacy generator. Real Blender RNA/probe coverage is recorded separately.
"""
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.agents/agents/blender-agent/scripts'))
from pcg.core import io, mesh, paths, rna, scene, signatures


class Collection(list):
    def foreach_get(self, field, target):
        values = []
        for item in self:
            value = getattr(item, field)
            values.extend(value if isinstance(value, (tuple, list)) else (value,))
        for index, value in enumerate(values):
            target[index] = value


def triangle():
    return NS(vertices=Collection([NS(co=position) for position in ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.))]),
              edges=Collection([NS(vertices=edge) for edge in ((0, 1), (1, 2), (2, 0))]),
              polygons=Collection([NS(loop_start=0, loop_total=3, use_smooth=False, material_index=0)]),
              loops=Collection([NS(vertex_index=index) for index in range(3)]),
              materials=[NS(name='Stone')], attributes=[])


def attribute(name, values, data_type='INT'):
    field = 'vector' if data_type == 'FLOAT_VECTOR' else 'value'
    return NS(name=name, domain='POINT', data_type=data_type,
              data=[NS(**{field: value}) for value in values])


def socket(name='Width', socket_type='NodeSocketFloat', default=3.2):
    return NS(item_type='SOCKET', in_out='INPUT', name=name, identifier='Socket_0',
              socket_type=socket_type, default_value=default, force_non_field=False)


class Typed:
    def __init__(self, value=3.2, enum=None):
        self.type, self.attribute_name, self.enum = 'VALUE', '', enum
        self.value = value

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, value):
        if getattr(self, 'enum', None) is not None:
            if value not in self.enum:
                raise ValueError('Unknown enum label')
            self._value = value
        elif isinstance(value, float):
            self._value = struct.unpack('<f', struct.pack('<f', value))[0]
        else:
            self._value = value


class Modifier(dict):
    def __init__(self, sock, typed=None):
        super().__init__()
        self.node_group = NS(interface=NS(items_tree=[sock]))
        if typed is not None:
            self.properties = NS(inputs=NS(**{sock.identifier: typed}))


class PathsAndIO(unittest.TestCase):
    def test_imports_do_not_load_blender_or_old_business_modules(self):
        for name in ('paths', 'io', 'rna', 'mesh', 'signatures', 'scene'):
            importlib.import_module('pcg.core.' + name)
        self.assertNotIn('bpy', sys.modules)
        self.assertNotIn('pcg_type_style', sys.modules)
        self.assertNotIn('validate_pcg_type_style', sys.modules)

    def test_project_root_does_not_depend_on_cwd(self):
        self.assertEqual(paths.project_root(__file__), ROOT)

    def test_repository_escape_and_foreign_drive_rejected(self):
        for value in ('../escape', '/absolute', 'C:/foreign', 'C:relative', 'a\\b'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                paths.repository_path(ROOT, value)

    def test_explicit_output_scope_and_protected_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            dest = root / 'evidence'
            self.assertEqual(paths.output_path('evidence/check.json', root=root, allowed_root=dest), dest / 'check.json')
            for value in ('different/check.json', 'evidence/check.blend', 'evidence'):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    paths.output_path(value, root=root, allowed_root=dest)
            with self.assertRaises(ValueError):
                paths.output_path('evidence/source.json', root=root, allowed_root=dest,
                                  protected=('evidence/source.json',))

    def test_existing_output_is_not_implicitly_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'evidence/check.json'
            path.parent.mkdir()
            path.write_bytes(b'old')
            with self.assertRaises(FileExistsError):
                paths.output_path(path, root=root, allowed_root=path.parent)
            self.assertEqual(path.read_bytes(), b'old')

    def test_symlink_parent_escape_if_supported(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            root = Path(directory)
            (root / 'evidence').mkdir()
            try:
                (root / 'evidence/link').symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest('Creating local symbolic links is unavailable')
            with self.assertRaises(ValueError):
                paths.output_path('evidence/link/check.json', root=root, allowed_root=root / 'evidence')

    def test_json_exact_bytes_unicode_lf_and_replacement(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'result.json'
            io.write_json(path, {'note': '院落', 'float': 1.5})
            self.assertEqual(path.read_bytes(), '{\n  "note": "院落",\n  "float": 1.5\n}\n'.encode('utf-8'))
            self.assertEqual(io.sha256(path), hashlib.sha256(path.read_bytes()).hexdigest())
            with self.assertRaises(FileExistsError):
                io.write_json(path, {'replacement': True})
            io.write_json(path, {'replacement': True}, overwrite=True)
            self.assertEqual(io.read_json(path), {'replacement': True})
            self.assertEqual(list(path.parent.glob('*.tmp')), [])

    def test_json_rejects_nonfinite_evidence(self):
        with self.assertRaises(ValueError):
            io.json_bytes({'value': float('nan')})

    def test_receipt_detects_changed_file_and_wrong_size(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'a.json'
            path.write_bytes(b'{}\n')
            receipt = io.file_record(path, root=root)
            self.assertTrue(io.verify_file(receipt, root=root))
            self.assertFalse(io.verify_file(receipt | {'bytes': 99}, root=root))
            path.write_bytes(b'{ }\n')
            self.assertFalse(io.verify_file(receipt, root=root))


class RNAAccess(unittest.TestCase):
    def test_geometry_input_without_typed_value_is_explicit_none(self):
        sock = socket('Geometry', 'NodeSocketGeometry', None)
        mod = Modifier(sock, NS(type='GEOMETRY'))
        self.assertEqual(rna.parameters(mod), {'Geometry': None})
        self.assertEqual(rna.assign_parameters(mod, {'Geometry': None}), {'Geometry': None})
        self.assertFalse(rna.modifier_uses_attribute(mod, sock))
        self.assertEqual(rna.parameter_inventory(mod)['Geometry']['attribute_name'], None)
        with self.assertRaises(ValueError):
            rna.set_modifier_value(mod, sock, 5.)
        with self.assertRaises(ValueError):
            rna.set_modifier_attribute(mod, sock, 'position')
        self.assertEqual(mod, {})

    def test_typed_float_readback_is_actual_float32(self):
        sock = socket()
        mod = Modifier(sock, Typed())
        actual = rna.set_modifier_value(mod, sock, 3.2)
        self.assertEqual(actual, 3.200000047683716)
        self.assertNotIn(sock.identifier, mod)

    def test_typed_enum_label_validation(self):
        sock = socket('Style', 'NodeSocketMenu', 'British')
        mod = Modifier(sock, Typed('British', ('British', 'East Asian')))
        self.assertEqual(rna.set_modifier_value(mod, sock, 'East Asian'), 'East Asian')
        with self.assertRaises(ValueError):
            rna.set_modifier_value(mod, sock, 'Unknown')

    def test_legacy_value_and_attribute_mask(self):
        sock = socket()
        mod = Modifier(sock)
        rna.set_modifier_attribute(mod, sock, 'pcg_width')
        self.assertTrue(rna.modifier_uses_attribute(mod, sock))
        self.assertEqual(rna.modifier_attribute_name(mod, sock), 'pcg_width')
        rna.set_modifier_value(mod, sock, 4.5)
        self.assertEqual(mod[sock.identifier], 4.5)
        self.assertFalse(rna.modifier_uses_attribute(mod, sock))

    def test_typed_attribute_mode_returns_to_constant(self):
        sock = socket()
        typed = Typed()
        mod = Modifier(sock, typed)
        rna.set_modifier_attribute(mod, sock, 'pcg_width')
        self.assertEqual(typed.type, 'ATTRIBUTE')
        self.assertEqual(rna.parameter_inventory(mod)['Width']['attribute_name'], 'pcg_width')
        rna.set_modifier_value(mod, sock, 8.)
        self.assertEqual(typed.type, 'VALUE')
        self.assertFalse(rna.modifier_uses_attribute(mod, sock))

    def test_constant_only_and_empty_attribute_rejected(self):
        sock = socket()
        mod = Modifier(sock)
        with self.assertRaises(ValueError):
            rna.set_modifier_attribute(mod, sock, '')
        sock.force_non_field = True
        with self.assertRaises(ValueError):
            rna.set_modifier_attribute(mod, sock, 'pcg_width')
        self.assertEqual(mod, {})

    def test_corrupt_typed_input_does_not_fall_back(self):
        sock = socket()
        mod = Modifier(sock)
        mod.properties = NS(inputs=NS())
        with self.assertRaises(ValueError):
            rna.set_modifier_value(mod, sock, 4.)
        self.assertEqual(mod, {})

    def test_unknown_parameters_and_duplicate_sockets_rejected(self):
        sock = socket()
        mod = Modifier(sock)
        with self.assertRaises(ValueError):
            rna.assign_parameters(mod, {'Unknown': 5})
        mod.node_group.interface.items_tree.append(socket())
        with self.assertRaises(ValueError):
            rna.interface_sockets(mod.node_group)


class Fingerprints(unittest.TestCase):
    def test_geometry_nonmaterial_and_semantics_change_independently(self):
        source = triangle()
        original = mesh.mesh_record(source)
        source.materials[0].name = 'Brick'
        material = mesh.mesh_record(source)
        self.assertNotEqual(original['geometry_sha256'], material['geometry_sha256'])
        self.assertEqual(original['nonmaterial_sha256'], material['nonmaterial_sha256'])
        self.assertEqual(original['semantic_sha256'], material['semantic_sha256'])
        source.attributes.append(attribute('pcg_host_id', [7, 8, 9]))
        semantics = mesh.mesh_record(source)
        self.assertEqual(material['geometry_sha256'], semantics['geometry_sha256'])
        self.assertNotEqual(material['semantic_sha256'], semantics['semantic_sha256'])
        source.vertices[1].co = (2., 0., 0.)
        changed = mesh.mesh_record(source)
        self.assertNotEqual(semantics['geometry_sha256'], changed['geometry_sha256'])
        self.assertNotEqual(semantics['nonmaterial_sha256'], changed['nonmaterial_sha256'])

    def test_new_namespace_does_not_hide_old_semantic_changes(self):
        source = triangle()
        source.attributes.append(attribute('pcg2_host_role', [1, 2, 3]))
        original = mesh.mesh_record(source)
        source.attributes.append(attribute('pcg_core_schema_version', [1, 1, 1]))
        new = mesh.mesh_record(source)
        self.assertEqual(original['semantic_sha256'], new['semantic_sha256'])
        self.assertNotEqual(original['core_semantic_sha256'], new['core_semantic_sha256'])
        source.attributes[0].data[0].value = 99
        self.assertNotEqual(original['semantic_sha256'], mesh.mesh_record(source)['semantic_sha256'])

    def test_full_non_dot_attribute_records_preserve_unknown_hosts(self):
        source = triangle()
        source.attributes = [attribute('host_role', [1, 2, 3]),
                             attribute('position', [(0., 0., 0.)] * 3, 'FLOAT_VECTOR'),
                             attribute('.selection', [0, 0, 0]),
                             attribute('pcg2_host_id', [5, 6, 7])]
        records = mesh.named_attributes(source)
        self.assertEqual(set(records), {'host_role', 'position', 'pcg2_host_id'})
        self.assertEqual(records['host_role']['values'], [1, 2, 3])
        self.assertEqual(records['position']['values'], [[0., 0., 0.]] * 3)

    def test_missing_material_slot_is_retained_as_debt(self):
        source = triangle()
        source.materials[0] = None
        self.assertFalse(mesh.mesh_record(source)['materials_valid'])
        self.assertEqual(mesh.mesh_record(source)['material_slots'], [None])

    def test_state_carrier_retains_legacy_and_catalogue_separately(self):
        source = triangle()
        source.vertices = Collection([NS(co=(0., 0., 0.))])
        source.edges, source.polygons, source.loops = Collection(), Collection(), Collection()
        source.attributes = [attribute('pcg2_state', [2]), attribute('pcg_catalog_recipe_id', [7])]
        record = mesh.mesh_record(source)
        self.assertEqual(record['state'], {'pcg2_state': 2})
        self.assertEqual(record['catalogue'], {'pcg_catalog_recipe_id': 7})
        self.assertTrue(record['materials_valid'])

    def test_exact_float_signature_and_box_validation(self):
        self.assertEqual(signatures.plain_exact(0.1), {'float_hex': '0x1.999999999999ap-4'})
        self.assertEqual(scene.union_bounds([[[0, 1, 2], [1, 2, 3]], [[-2, 0, 1], [3, 4, 5]]]),
                         [[-2, 0, 1], [3, 4, 5]])
        for records in ([], [[[1, 0, 0], [0, 1, 1]]], [[[0, 0, 0], [float('inf'), 1, 1]]]):
            with self.assertRaises(ValueError):
                scene.union_bounds(records)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__])
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    report = {'schema': 'pcg.core.offline-controls/v1', 'passed': result.wasSuccessful(),
              'total': result.testsRun, 'skipped': len(result.skipped),
              'failed': [str(test) for test, _ in result.failures + result.errors],
              'sources': [io.file_record(path) for path in [Path(__file__),
                    *sorted((ROOT / '.agents/agents/blender-agent/scripts/pcg/core').glob('*.py'))]],
              'scope': 'Offline path/byte/RNA fallback/fingerprint controls; actual Blender coverage is separate.'}
    if args.report:
        io.write_json(args.report, report)
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
