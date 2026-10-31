#!/usr/bin/env python3
"""Run the frozen architecture checks with Python's byte-source BOM handling.

Only a leading UTF-8 BOM that Python itself accepts can correct a legacy
``ast.parse(str)`` false positive. All other legacy checks and errors survive.
No Blender imports, network calls, subprocesses, or asset writes are used.
"""
from __future__ import annotations

import argparse
import ast
import codecs
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FROZEN_CHECKER = PROJECT_ROOT / '.agents/tests/verify_architecture.py'
FROZEN_SHA256 = 'add06523f5fa58f095fb5e7dde23720e4d74cede4d5b86635e745b74bc471294'
REPORT_ROOT = PROJECT_ROOT / 'Data/261006-PCG/reports/refactor-step5'


def file_record(path: Path, root: Path = PROJECT_ROOT) -> dict:
    data = path.read_bytes()
    return {'path': path.resolve().relative_to(root.resolve()).as_posix(),
            'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def require_digest(path: Path, expected: str) -> None:
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError('Frozen architecture checker bytes changed')


def legacy_syntax_error(path: Path, root: Path) -> str | None:
    """Reproduce exactly the frozen checker's source read and error string."""
    try:
        ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
    except (SyntaxError, UnicodeError) as exc:
        return f'{path.relative_to(root).as_posix()}: {exc}'
    return None


def accept_byte_source_boms(errors: list[str], python: list[Path],
                            root: Path) -> tuple[list[str], list[dict]]:
    """Correct only a matching false positive on independently valid BOM bytes."""
    remaining = list(errors)
    accepted = []
    for path in python:
        source = path.read_bytes()
        if not source.startswith(codecs.BOM_UTF8):
            continue
        try:
            # ast.parse(bytes) uses Python's real encoding-cookie/BOM decoder.
            ast.parse(source, filename=str(path))
        except (SyntaxError, UnicodeError):
            continue
        exact_error = legacy_syntax_error(path, root)
        if exact_error is None or exact_error not in remaining:
            continue
        remaining.remove(exact_error)
        accepted.append({'source': file_record(path, root),
                         'legacy_error': exact_error,
                         'validation': 'ast.parse(path.read_bytes()) succeeded'})
    return remaining, accepted


def check() -> dict:
    require_digest(FROZEN_CHECKER, FROZEN_SHA256)
    self_record = file_record(Path(__file__))
    frozen_record = file_record(FROZEN_CHECKER)
    spec = importlib.util.spec_from_file_location('_frozen_verify_architecture', FROZEN_CHECKER)
    if spec is None or spec.loader is None:
        raise RuntimeError('Cannot load frozen architecture checker')
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    result, errors = legacy.check()
    python = sorted(path for directory in ('.agents', '.claude')
                    for path in (PROJECT_ROOT / directory).rglob('*.py'))
    remaining, accepted = accept_byte_source_boms(errors, python, PROJECT_ROOT)
    require_digest(FROZEN_CHECKER, FROZEN_SHA256)
    if file_record(Path(__file__)) != self_record:
        raise ValueError('Architecture v2 source changed during verification')
    return {'schema': 'lab-b.architecture-verification/v2',
            'status': 'error' if remaining else 'ok',
            'scope': 'offline files only; all frozen checks retained',
            'sources': {'frozen_checker': frozen_record, 'wrapper': self_record},
            'legacy_result': result, 'legacy_error_count': len(errors),
            'accepted_utf8_bom_count': len(accepted),
            'accepted_utf8_bom': accepted, 'errors': remaining}


class BomControls(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='lab-b-architecture-bom-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def source(self, data: bytes, name: str = 'sample.py') -> Path:
        path = self.root / name
        path.write_bytes(data)
        return path

    def correct(self, path: Path, extra: list[str] | None = None):
        error = legacy_syntax_error(path, self.root)
        self.assertIsNotNone(error)
        return accept_byte_source_boms([error, *(extra or [])], [path], self.root)

    def test_valid_leading_bom_uses_python_byte_decoder(self):
        path = self.source(codecs.BOM_UTF8 + 'name = "建筑"\n'.encode('utf-8'))
        remaining, accepted = self.correct(path)
        self.assertEqual(remaining, [])
        self.assertEqual(len(accepted), 1)
        self.assertEqual(accepted[0]['source'], file_record(path, self.root))

    def test_invalid_bom_source_retains_syntax_error(self):
        path = self.source(codecs.BOM_UTF8 + b'if :\n')
        remaining, accepted = self.correct(path)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(accepted, [])

    def test_conflicting_cookie_is_not_accepted(self):
        path = self.source(codecs.BOM_UTF8 + b'# coding: latin-1\nname = 1\n')
        remaining, accepted = self.correct(path)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(accepted, [])

    def test_invalid_encoding_is_not_accepted(self):
        path = self.source(codecs.BOM_UTF8 + b'name = "\xff"\n')
        remaining, accepted = self.correct(path)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(accepted, [])

    def test_embedded_bom_is_not_accepted(self):
        path = self.source(b'name = 1\n' + codecs.BOM_UTF8 + b'other = 2\n')
        remaining, accepted = self.correct(path)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(accepted, [])

    def test_plain_invalid_python_is_not_accepted(self):
        path = self.source(b'if :\n')
        remaining, accepted = self.correct(path)
        self.assertEqual(len(remaining), 1)
        self.assertEqual(accepted, [])

    def test_valid_python_does_not_remove_unrelated_errors(self):
        path = self.source(b'name = 1\n')
        errors = ['sample.py: invented error', 'Missing required entry: absent.md']
        remaining, accepted = accept_byte_source_boms(errors, [path], self.root)
        self.assertEqual(remaining, errors)
        self.assertEqual(accepted, [])

    def test_only_exact_legacy_error_is_removed(self):
        path = self.source(codecs.BOM_UTF8 + b'name = 1\n')
        unrelated = ['sample.py: another error', 'docs.md: broken link: absent.md']
        remaining, accepted = self.correct(path, unrelated)
        self.assertEqual(remaining, unrelated)
        self.assertEqual(len(accepted), 1)

    def test_altered_error_message_is_not_suppressed(self):
        path = self.source(codecs.BOM_UTF8 + b'name = 1\n')
        errors = [legacy_syntax_error(path, self.root) + ' changed']
        remaining, accepted = accept_byte_source_boms(errors, [path], self.root)
        self.assertEqual(remaining, errors)
        self.assertEqual(accepted, [])

    def test_digest_guard_rejects_changed_frozen_source(self):
        path = self.source(b'name = 1\n')
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        require_digest(path, digest)
        path.write_bytes(b'name = 2\n')
        with self.assertRaises(ValueError):
            require_digest(path, digest)


def run_controls() -> dict:
    stream = io.StringIO()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(BomControls)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    return {'status': 'ok' if result.wasSuccessful() else 'error',
            'tests_run': result.testsRun, 'failures': len(result.failures),
            'errors': len(result.errors), 'details': stream.getvalue()}


def write_fresh_report(path: Path, result: dict) -> None:
    path = path.resolve()
    if not path.is_relative_to(REPORT_ROOT.resolve()) or path.suffix != '.json':
        raise ValueError('Report must be a fresh .json under Data/261006-PCG/reports/refactor-step5')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8', newline='\n') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write('\n')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--controls-only', action='store_true',
                        help='Run bounded BOM controls without the repository scan or report')
    parser.add_argument('--report', type=Path,
                        help='Write a fresh JSON report under the PCG step-5 reports directory')
    args = parser.parse_args(argv)
    if args.controls_only and args.report:
        parser.error('--controls-only does not write a repository verification report')
    controls = run_controls()
    if args.controls_only:
        print(json.dumps(controls, ensure_ascii=False, indent=2))
        return int(controls['status'] != 'ok')
    result = check()
    result['controls'] = controls
    if controls['status'] != 'ok':
        result['status'] = 'error'
        result['errors'].append('Architecture BOM controls failed')
    if args.report:
        write_fresh_report(args.report, result)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(result['status'] != 'ok')


if __name__ == '__main__':
    raise SystemExit(main())
