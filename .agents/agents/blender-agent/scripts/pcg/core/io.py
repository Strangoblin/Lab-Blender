"""Byte-bound evidence I/O. JSON hashes never substitute for file-byte hashes."""
import hashlib
import json
import os
from pathlib import Path
import tempfile


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def record_hash(value):
    """Accepted legacy record encoding, retained for exact semantic comparison."""
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')).encode('utf-8')).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def json_bytes(value):
    """Human-readable UTF-8, LF only, trailing newline, no nonfinite numbers."""
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode('utf-8')


def write_json(path, value, *, overwrite=False):
    """Write a report with exclusive creation or atomic explicit replacement.

    Output boundaries are checked by paths.output_path before calling this I/O
    primitive. Exclusive creation rejects a report that appeared meanwhile.
    """
    path = Path(path)
    payload = json_bytes(value)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not overwrite:
        with path.open('xb') as stream:
            try:
                stream.write(payload)
            except BaseException:
                stream.close()
                path.unlink(missing_ok=True)
                raise
    else:
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + '.',
                                             suffix='.tmp', delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
    return path


def file_record(path, *, root=None):
    from .paths import relative_path
    path = Path(path)
    return {'path': relative_path(path, root), 'sha256': sha256(path),
            'bytes': path.stat().st_size}


def verify_file(record, *, root=None):
    from .paths import project_root, repository_path
    root = project_root() if root is None else root
    path = repository_path(root, record['path'])
    return path.is_file() and sha256(path) == record['sha256'] and (
        'bytes' not in record or path.stat().st_size == record['bytes'])
