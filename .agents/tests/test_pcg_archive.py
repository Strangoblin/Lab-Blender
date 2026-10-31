"""Temporary-directory evidence archive round trips and failure controls."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
import warnings
import zipfile
from contextlib import redirect_stdout


SOURCE = Path(__file__).resolve().parents[1] / 'agents/blender-agent/scripts/pcg/core/archive.py'
SPEC = importlib.util.spec_from_file_location('pcg_archive', SOURCE)
archive = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(archive)


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.files = {'old/report.json': b'{"accepted":true}\n',
                      'old/images/preview.bin': bytes(range(256)) * 8192,
                      '旧档/报告.txt': '验收\n'.encode('utf-8')}
        for name, data in self.files.items():
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        self.bundle = 'archives/history.zip'
        self.index = 'archives/index.json'

    def create(self):
        return archive.create_archive(self.root, list(self.files), self.bundle,
                                      self.index, 'accepted-git-anchor')

    def edit_index(self, change):
        target = self.root / self.index
        index = json.loads(target.read_text(encoding='utf-8'))
        change(index)
        target.write_text(json.dumps(index), encoding='utf-8')

    def replace_zip(self, members):
        with zipfile.ZipFile(self.root / self.bundle, 'w') as bundle:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', UserWarning)
                for name, content in members:
                    bundle.writestr(name, content)
        data = (self.root / self.bundle).read_bytes()
        self.edit_index(lambda index: index['bundle'].update(
            bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))

    def test_roundtrip_exact_layout_and_requested_identity(self):
        original = self.create()
        self.assertEqual(original, archive.verify_archive(self.root, self.index))
        for entry in original['entries']:
            name = entry['path']
            self.assertEqual(archive.read_archived(self.root, self.index, name,
                                                  entry['sha256']), self.files[name])
            self.assertEqual(archive.archived_record(self.root, self.index, name), entry)
        restored = archive.restore_archive(self.root, self.index, self.root / 'restored')
        self.assertEqual({path.relative_to(restored).as_posix(): path.read_bytes()
                          for path in restored.rglob('*') if path.is_file()}, self.files)
        for name, data in self.files.items():
            self.assertEqual((self.root / name).read_bytes(), data)
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(archive.main(['--root', str(self.root), 'verify',
                                           '--index', self.index]), 0)
        self.assertEqual(json.loads(output.getvalue())['entries'], len(self.files))

    def test_source_and_output_overwrites_refused(self):
        self.create()
        saved = (self.root / self.bundle).read_bytes()
        with self.assertRaises(FileExistsError):
            self.create()
        with self.assertRaises(FileExistsError):
            archive.restore_archive(self.root, self.index, self.root / 'old')
        with self.assertRaises(ValueError):
            archive.create_archive(self.root, list(self.files), 'old/report.json',
                                   'new.json', 'anchor')
        self.assertEqual((self.root / self.bundle).read_bytes(), saved)

    def test_preexisting_index_preserved(self):
        target = self.root / self.index
        target.parent.mkdir()
        target.write_bytes(b'preexisting-index')
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertFalse((self.root / self.bundle).exists())
        self.assertEqual(target.read_bytes(), b'preexisting-index')

    def test_corrupt_bundle_and_false_member_sha_rejected(self):
        self.create()
        path = self.root / self.bundle
        good = path.read_bytes()
        path.write_bytes(good[:-1] + bytes([good[-1] ^ 1]))
        with self.assertRaises(ValueError):
            archive.verify_archive(self.root, self.index)
        path.write_bytes(good)
        self.edit_index(lambda index: index['entries'][0].update(sha256='0' * 64))
        with self.assertRaises(ValueError):
            archive.verify_archive(self.root, self.index)
        with self.assertRaises(ValueError):
            archive.read_archived(self.root, self.index, 'old/images/preview.bin')

    def test_missing_extra_and_duplicate_members_rejected(self):
        self.create()
        members = list(self.files.items())
        for bad in (members[:-1], members + [('extra.txt', b'x')], members + [members[0]]):
            with self.subTest(members=[name for name, _ in bad]):
                self.replace_zip(bad)
                with self.assertRaises(ValueError):
                    archive.verify_archive(self.root, self.index)

    def test_unsafe_source_names_and_case_collisions_rejected(self):
        unsafe = ('', '.', '../outside', 'old/../old/report.json', 'old//report.json',
                  'old/./report.json', '/absolute', 'C:/drive', 'C:relative',
                  'old\\report.json', 'old/CON.txt', 'old/trailing.', 'old/a:b')
        for name in unsafe:
            with self.subTest(path=name), self.assertRaises(ValueError):
                archive.create_archive(self.root, [name], self.bundle, self.index, 'anchor')
        with self.assertRaises(ValueError):
            archive.create_archive(self.root, ['old/report.json', 'OLD/report.json'],
                                   self.bundle, self.index, 'anchor')
        self.assertFalse((self.root / self.bundle).exists())

    def test_index_traversal_aliases_and_duplicate_rows_rejected(self):
        self.create()
        good = (self.root / self.index).read_bytes()
        for name in ('../outside', 'old/../outside', 'old//outside', 'old/./outside'):
            (self.root / self.index).write_bytes(good)
            def mutate(index):
                index['entries'][0].update(path=name, member=name)
            self.edit_index(mutate)
            with self.subTest(path=name), self.assertRaises(ValueError):
                archive.verify_archive(self.root, self.index)
        (self.root / self.index).write_bytes(good)
        self.edit_index(lambda index: index['entries'].append(dict(index['entries'][0])))
        with self.assertRaises(ValueError):
            archive.verify_archive(self.root, self.index)

    def test_zip_traversal_case_collision_and_symlink_rejected(self):
        self.create()
        members = list(self.files.items())
        for extra in ('../outside', 'old/../outside', 'OLD/REPORT.JSON'):
            self.replace_zip(members + [(extra, b'x')])
            with self.subTest(member=extra), self.assertRaises(ValueError):
                archive.verify_archive(self.root, self.index)
        link = zipfile.ZipInfo(members[0][0])
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        self.replace_zip([(link, members[0][1]), members[1]])
        with self.assertRaises(ValueError):
            archive.verify_archive(self.root, self.index)

    def test_source_and_restore_symlink_escape_rejected(self):
        with tempfile.TemporaryDirectory() as outside:
            link = self.root / 'escape'
            try:
                link.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest('Symlink creation unavailable to this user')
            (Path(outside) / 'source.txt').write_bytes(b'outside')
            with self.assertRaises(ValueError):
                archive.create_archive(self.root, ['escape/source.txt'], self.bundle,
                                       self.index, 'anchor')
            self.create()
            with self.assertRaises(ValueError):
                archive.restore_archive(self.root, self.index, link / 'restored')
            self.assertFalse((Path(outside) / 'restored').exists())

    def test_requested_expected_sha_and_missing_record_rejected(self):
        self.create()
        with self.assertRaises(ValueError):
            archive.archived_record(self.root, self.index, 'old/report.json', '0' * 64)
        with self.assertRaises(KeyError):
            archive.read_archived(self.root, self.index, 'missing.json')

    def test_restore_rejects_corruption_before_creating_destination(self):
        self.create()
        self.edit_index(lambda index: index['entries'][0].update(bytes=999))
        target = self.root / 'restored'
        with self.assertRaises(ValueError):
            archive.restore_archive(self.root, self.index, target)
        self.assertFalse(target.exists())

    def test_json_duplicate_keys_and_file_directory_collision_rejected(self):
        self.create()
        original = (self.root / self.index).read_text(encoding='utf-8')
        (self.root / self.index).write_text(original.replace(
            '"schema":', '"schema": "ignored", "schema":', 1), encoding='utf-8')
        with self.assertRaises(ValueError):
            archive.verify_archive(self.root, self.index)
        (self.root / self.index).write_text(original, encoding='utf-8')
        self.edit_index(lambda index: index['entries'].append({
            **index['entries'][0], 'path': 'old/report.json/child',
            'member': 'old/report.json/child'}))
        with self.assertRaises(ValueError):
            archive.verify_archive(self.root, self.index)


if __name__ == '__main__':
    unittest.main()
