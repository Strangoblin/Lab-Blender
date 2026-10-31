"""Build two self-contained Blender Text Editor scripts without editing a blend."""
from pathlib import Path
import ast
import hashlib
import json

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'AGENTS.md').is_file())
OUTPUT = ROOT / 'Data/261018-PCG-Plants/experiments/unified-curves-v1/tools'


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def build():
    io = (HERE / 'curve_io.py').read_text(encoding='utf-8-sig')
    entry = (HERE / 'direct_scripts.py').read_text(encoding='utf-8-sig')
    OUTPUT.mkdir(parents=True, exist_ok=True)
    manifest_path = OUTPUT / 'manifest.json'
    previous = (json.loads(manifest_path.read_text(encoding='utf-8'))
                if manifest_path.exists() else {})
    records = {}
    for name, function in (('Apply_Editable_Curve.py', 'run_apply'),
                           ('Restore_Program_Curve.py', 'run_restore')):
        content = (
            '# PCG Curve: select its Curve or Surface, then Run Script (Alt+P).\n'
            '# Self-contained. No panel registration and no automatic file save.\n'
            '# Curve sampling is controlled in the Curve Generator modifier.\n'
            'import bpy\nimport types\n'
            '_pcgu_io = types.ModuleType("pcgu_direct_curve_io")\n'
            'exec(compile(' + repr(io) + ', "PCGU_Direct_CurveIO", "exec"), _pcgu_io.__dict__)\n'
            '_pcgu_entry = {"__name__": "pcgu_direct_entry", "_PCGU_IO": _pcgu_io}\n'
            'exec(compile(' + repr(entry) + ', "PCGU_Direct_Entry", "exec"), _pcgu_entry)\n'
            'PCGU_DIRECT_RESULT = _pcgu_entry[' + repr(function) + '](bpy.context)\n'
        )
        ast.parse(content)
        target = OUTPUT / name
        if target.exists() and target.read_text(encoding='utf-8') != content:
            recorded = previous.get('scripts', {}).get(name, {}).get('sha256')
            if recorded not in (hashlib.sha256(target.read_bytes()).hexdigest(),
                                sha(target.read_text(encoding='utf-8'))):
                raise RuntimeError('Existing script was edited; preserve it before rebuilding: ' + str(target))
        target.write_text(content, encoding='utf-8', newline='\n')
        records[name] = {'sha256': sha(content), 'function': function}
    manifest = {'schema': 'pcgu-direct-scripts.v3', 'curve_io_sha256': sha(io),
                'entry_sha256': sha(entry), 'scripts': records,
                'behavior': 'Apply current Curve Generator result only; no UI registration or automatic save',
                'curve_sampling': {'location': 'Curve Generator modifier',
                    'input': 'Curve Segments per Unit', 'default': 4.0,
                    'units': 'segments per world unit', 'surface_quality_linked': False,
                    'script_resamples': False}}
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    build()
