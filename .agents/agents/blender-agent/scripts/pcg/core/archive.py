"""Lossless evidence bundles; no Blender imports and no source deletion.

Filesystem operations assume no concurrent replacement of parent directories.
verify_archive attests the whole bundle. The record/read helpers validate the
index, member layout and requested bytes without repeatedly hashing the bundle.
"""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import shutil
import stat
import sys
import zipfile


SCHEMA = 'pcg.evidence-archive/v1'
CHUNK = 1024 * 1024
_RESERVED = {'CON', 'PRN', 'AUX', 'NUL',
             *(f'COM{i}' for i in range(1, 10)),
             *(f'LPT{i}' for i in range(1, 10))}


def _name(value):
    if not isinstance(value, str) or not value or '\\' in value:
        raise ValueError('Expected a canonical portable relative path')
    if value.startswith('/') or PureWindowsPath(value).drive:
        raise ValueError('Absolute or drive-relative archive path: ' + value)
    for part in value.split('/'):
        if (part in ('', '.', '..') or part.endswith((' ', '.'))
                or any(ord(c) < 32 or c in '<>:"|?*' for c in part)
                or part.split('.')[0].upper() in _RESERVED):
            raise ValueError('Nonportable archive path: ' + value)
    return value


def _root(value):
    root = Path(value).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('Archive root must be a directory')
    return root


def _path(root, value):
    path = root / _name(value)
    # Reject links even when they currently point inside root: extraction and
    # future restoration should not depend on mutable aliases.
    for component in (path, *path.parents):
        if component == root:
            break
        if component.is_symlink():
            raise ValueError('Symlink in archive path: ' + str(path))
    if not path.resolve().is_relative_to(root):
        raise ValueError('Archive path escapes root: ' + str(path))
    return path


def _digest(stream):
    digest = hashlib.sha256()
    size = 0
    while block := stream.read(CHUNK):
        digest.update(block)
        size += len(block)
    return size, digest.hexdigest()


def _file_record(path):
    with path.open('rb') as stream:
        size, digest = _digest(stream)
    return {'bytes': size, 'sha256': digest}


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key: ' + key)
        result[key] = value
    return result


def _record(record):
    if not isinstance(record, dict):
        raise ValueError('Archive record must be an object')
    _name(record.get('path'))
    size, digest = record.get('bytes'), record.get('sha256')
    if type(size) is not int or size < 0:
        raise ValueError('Invalid archive byte count')
    if (not isinstance(digest, str) or len(digest) != 64
            or any(c not in '0123456789abcdef' for c in digest)):
        raise ValueError('Invalid lowercase SHA256')


def _load(root, manifest_path):
    index_name = _name(manifest_path)
    index_path = _path(root, index_name)
    with index_path.open(encoding='utf-8') as stream:
        manifest = json.load(stream, object_pairs_hook=_unique_object)
    if (not isinstance(manifest, dict) or manifest.get('schema') != SCHEMA
            or not isinstance(manifest.get('anchor'), str)
            or not manifest['anchor'].strip()):
        raise ValueError('Invalid evidence archive schema or anchor')
    bundle = manifest.get('bundle')
    _record(bundle)
    entries = manifest.get('entries')
    if not isinstance(entries, list) or not entries:
        raise ValueError('Archive entries must be a nonempty list')
    seen = {index_name.casefold(), bundle['path'].casefold()}
    if len(seen) != 2:
        raise ValueError('Bundle and manifest paths collide')
    for entry in entries:
        _record(entry)
        if entry.get('member') != entry['path']:
            raise ValueError('Archive member must preserve original path')
        key = entry['path'].casefold()
        if key in seen:
            raise ValueError('Duplicate/colliding indexed path: ' + entry['path'])
        seen.add(key)
    # A file cannot also be a parent directory, including on Windows.
    files = {entry['path'].casefold() for entry in entries}
    for name in files:
        parts = name.split('/')
        if any('/'.join(parts[:i]) in files for i in range(1, len(parts))):
            raise ValueError('Indexed file/directory path collision: ' + name)
    return manifest, _path(root, bundle['path'])


def _members(archive, manifest):
    found = {}
    portable = set()
    for info in archive.infolist():
        name = _name(info.filename)
        if name in found or name.casefold() in portable:
            raise ValueError('Duplicate/colliding ZIP member: ' + name)
        mode = info.external_attr >> 16
        if info.is_dir() or stat.S_ISLNK(mode):
            raise ValueError('Archive members must be regular file contents')
        found[name] = info
        portable.add(name.casefold())
    expected = {entry['member'] for entry in manifest['entries']}
    if set(found) != expected:
        raise ValueError('ZIP member set differs from archive index')
    for entry in manifest['entries']:
        if found[entry['member']].file_size != entry['bytes']:
            raise ValueError('ZIP byte count differs: ' + entry['path'])
    return found


def _assert_bytes(record, size, digest):
    if size != record['bytes'] or digest != record['sha256']:
        raise ValueError('Archive byte identity mismatch: ' + record['path'])


def verify_archive(root, manifest_path):
    """Validate bundle SHA and every indexed member; return the parsed index."""
    root = _root(root)
    manifest, bundle_path = _load(root, manifest_path)
    actual = _file_record(bundle_path)
    _assert_bytes(manifest['bundle'], actual['bytes'], actual['sha256'])
    with zipfile.ZipFile(bundle_path) as archive:
        _members(archive, manifest)
        for entry in manifest['entries']:
            with archive.open(entry['member']) as stream:
                _assert_bytes(entry, *_digest(stream))
    return manifest


def create_archive(root, paths, bundle_path, manifest_path, anchor):
    """Exclusively create a bundle/index, then independently read and verify it."""
    root = _root(root)
    if not isinstance(paths, list) or not paths:
        raise ValueError('paths must be a nonempty list of relative file paths')
    names = sorted(_name(value) for value in paths)
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError('Duplicate/colliding source paths')
    bundle_name, index_name = _name(bundle_path), _name(manifest_path)
    if len({*map(str.casefold, names), bundle_name.casefold(), index_name.casefold()}) != len(names) + 2:
        raise ValueError('Archive outputs collide with inputs or each other')
    if not isinstance(anchor, str) or not anchor.strip():
        raise ValueError('A nonempty historical anchor is required')
    sources = [(name, _path(root, name)) for name in names]
    for name, source in sources:
        if not source.is_file():
            raise ValueError('Archive source is not a file: ' + name)
    bundle, index = _path(root, bundle_name), _path(root, index_name)
    for output in (bundle, index):
        if output.exists():
            raise FileExistsError(output)
    written = []
    try:
        bundle.parent.mkdir(parents=True, exist_ok=True)
        with bundle.open('xb') as stream:
            written.append(bundle)
            with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED,
                                 compresslevel=6, allowZip64=True) as archive:
                entries = []
                for name, source in sources:
                    before = source.stat()
                    digest, size = hashlib.sha256(), 0
                    info = zipfile.ZipInfo(name)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = (stat.S_IFREG | 0o644) << 16
                    with source.open('rb') as original, archive.open(info, 'w', force_zip64=True) as target:
                        while block := original.read(CHUNK):
                            target.write(block)
                            digest.update(block)
                            size += len(block)
                    after = source.stat()
                    if ((before.st_size, before.st_mtime_ns, before.st_ino)
                            != (after.st_size, after.st_mtime_ns, after.st_ino)):
                        raise ValueError('Source changed during archiving: ' + name)
                    entries.append({'path': name, 'member': name, 'bytes': size,
                                    'sha256': digest.hexdigest()})
        manifest = {'schema': SCHEMA, 'anchor': anchor,
                    'bundle': {'path': bundle_name, **_file_record(bundle)},
                    'entries': entries}
        index.parent.mkdir(parents=True, exist_ok=True)
        with index.open('x', encoding='utf-8', newline='\n') as stream:
            written.append(index)
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        return verify_archive(root, index_name)
    except BaseException:
        for output in reversed(written):
            output.unlink(missing_ok=True)
        raise


def _requested(root, manifest_path, original_path, expected_sha256):
    root = _root(root)
    original_path = _name(original_path)
    manifest, bundle = _load(root, manifest_path)
    if bundle.stat().st_size != manifest['bundle']['bytes']:
        raise ValueError('Archive bundle byte count differs')
    entry = next((row for row in manifest['entries'] if row['path'] == original_path), None)
    if entry is None:
        raise KeyError(original_path)
    if expected_sha256 is not None and entry['sha256'] != expected_sha256:
        raise ValueError('Requested SHA differs from archived record: ' + original_path)
    return manifest, bundle, entry


def archived_record(root, manifest_path, original_path, expected_sha256=None):
    """Validate requested bytes and return their original-path evidence record."""
    manifest, bundle, entry = _requested(root, manifest_path, original_path, expected_sha256)
    with zipfile.ZipFile(bundle) as archive:
        _members(archive, manifest)
        with archive.open(entry['member']) as stream:
            _assert_bytes(entry, *_digest(stream))
    return dict(entry)


def read_archived(root, manifest_path, original_path, expected_sha256=None):
    """Return exact requested member bytes; use verify_archive for all members."""
    manifest, bundle, entry = _requested(root, manifest_path, original_path, expected_sha256)
    with zipfile.ZipFile(bundle) as archive:
        _members(archive, manifest)
        data = archive.read(entry['member'])
    _assert_bytes(entry, len(data), hashlib.sha256(data).hexdigest())
    return data


def restore_archive(root, manifest_path, destination):
    """Restore exact original layout into a new directory, never over sources."""
    root = _root(root)
    manifest = verify_archive(root, manifest_path)
    destination = Path(destination)
    if '..' in destination.parts:
        raise ValueError('Noncanonical restore destination: ' + str(destination))
    if not destination.is_absolute():
        destination = _path(root, destination.as_posix())
    destination = destination.absolute()
    for part in (destination, *destination.parents):
        if part.is_symlink():
            raise ValueError('Symlink in restore destination: ' + str(part))
    if destination.exists():
        raise FileExistsError(destination)
    # Require an existing parent so failed restoration does not create unrelated
    # directory trees. mkdir below exclusively claims the whole output boundary.
    destination.mkdir()
    try:
        bundle = _path(root, manifest['bundle']['path'])
        with zipfile.ZipFile(bundle) as archive:
            _members(archive, manifest)
            for entry in manifest['entries']:
                target = _path(destination, entry['path'])
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry['member']) as original, target.open('xb') as output:
                    shutil.copyfileobj(original, output, CHUNK)
                actual = _file_record(target)
                _assert_bytes(entry, actual['bytes'], actual['sha256'])
        return destination
    except BaseException:
        if destination.resolve() == destination:
            shutil.rmtree(destination)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[6])
    commands = parser.add_subparsers(dest='command', required=True)
    create = commands.add_parser('create')
    create.add_argument('--paths', type=Path, required=True, help='UTF-8 JSON array of original relative paths')
    create.add_argument('--bundle', required=True)
    create.add_argument('--index', required=True)
    create.add_argument('--anchor', required=True)
    verify = commands.add_parser('verify')
    verify.add_argument('--index', required=True)
    restore = commands.add_parser('restore')
    restore.add_argument('--index', required=True)
    restore.add_argument('--destination', type=Path, required=True)
    options = parser.parse_args(argv)
    if options.command == 'create':
        paths = json.loads(options.paths.read_text(encoding='utf-8'))
        result = create_archive(options.root, paths, options.bundle, options.index, options.anchor)
    elif options.command == 'verify':
        result = verify_archive(options.root, options.index)
    else:
        result = restore_archive(options.root, options.index, options.destination)
        print(result)
        return 0
    print(json.dumps({'schema': result['schema'], 'entries': len(result['entries']),
                      'bundle': result['bundle']}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
