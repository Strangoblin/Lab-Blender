"""Serial, descriptive saved-release timing; no generation, save or speed gate.

Run with ordinary Python: compare --blender EXE --baseline BLEND --candidate
BLEND --report JSON. Four fresh Blender processes alternate AB/BA. The first
recipe evaluation is process-cold; later recipes may reuse shared GN caches.
Every warm sample changes a real seed or dimension. No image work is timed.
"""
import argparse
from datetime import datetime, timezone
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from pcg.core.io import file_record, read_json, verify_file, write_json
from pcg.core.paths import output_path, project_root, resolve_project_path
from pcg.core.mesh import Probe
from pcg.qa.release_validate import ACCEPTED, EVIDENCE, differences, select_cases

ROOT = project_root()
REPORTS = 'Data/261006-PCG/reports/refactor-step6'


def graph_census(root):
    """Unique recursive definitions, not execution counts or optimized kernels."""
    pending, seen, node_types, link_count = [root], set(), {}, 0
    while pending:
        tree = pending.pop()
        identity = tree.as_pointer()
        if identity in seen:
            continue
        seen.add(identity)
        link_count += len(tree.links)
        for node in tree.nodes:
            node_types[node.bl_idname] = node_types.get(node.bl_idname, 0) + 1
            nested = getattr(node, 'node_tree', None)
            if nested is not None:
                pending.append(nested)
    return {'root_group': root.name, 'unique_group_count': len(seen),
            'node_count': sum(node_types.values()), 'link_count': link_count,
            'realize_instances_count': node_types.get('GeometryNodeRealizeInstances', 0),
            'mesh_boolean_count': node_types.get('GeometryNodeMeshBoolean', 0),
            'nodes_by_type': dict(sorted(node_types.items())),
            'scope': 'Every node in each recursively referenced group definition, once per unique ID, including muted and unused nodes. Not evaluated branch or kernel counts.'}


def process_memory():
    """Bounded process snapshots; unavailable platforms stay explicitly unknown."""
    if os.name != 'nt':
        return {'supported': False, 'reason': 'Windows GetProcessMemoryInfo is unavailable'}
    try:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
                (name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize',
                    'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
                    'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]

        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        psapi = ctypes.WinDLL('psapi', use_last_error=True)
        kernel.GetCurrentProcess.argtypes = []
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = Counters()
        counters.cb = ctypes.sizeof(counters)
        if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError(ctypes.get_last_error())
        return {'supported': True, 'working_set_bytes': counters.WorkingSetSize,
                'peak_working_set_bytes': counters.PeakWorkingSetSize,
                'scope': 'Current process. Lifetime peak includes startup, accepted QA parsing, loading and evaluation; no attribution to a single GN operation.'}
    except (AttributeError, OSError) as error:
        return {'supported': False, 'reason': type(error).__name__ + ': ' + str(error)}


def environment_record(bpy, requested_threads):
    render = bpy.context.scene.render
    return {'os': {'system': platform.system(), 'release': platform.release(),
                   'version': platform.version(), 'machine': platform.machine()},
            'cpu': {'processor': platform.processor() or os.environ.get('PROCESSOR_IDENTIFIER', ''),
                    'logical_count': os.cpu_count()},
            'thread_settings': {'command_line_threads': requested_threads,
                'scene_threads_mode': render.threads_mode, 'scene_threads': render.threads,
                'effective_geometry_nodes_worker_count': None,
                'scope': 'Actual exposed scene settings and requested Blender command override. Effective GN worker count is not exposed through bpy; zero requests automatic scheduling.'}}


def timing_summary(values):
    values = list(values)
    if not values or any(type(value) not in (int, float) or not math.isfinite(value) or value < 0
                         for value in values):
        raise ValueError('Expected finite nonnegative timing samples')
    return {'count': len(values), 'minimum': min(values), 'median': statistics.median(values),
            'maximum': max(values), 'mean': statistics.mean(values)}


def summarize_runs(runs):
    if len(runs) != 4 or {(row['label'], row['round']) for row in runs} != {
            (label, round_id) for label in ('baseline', 'candidate') for round_id in (1, 2)}:
        raise ValueError('Expected two independent rounds for each file')
    summary = {}
    for label in ('baseline', 'candidate'):
        selected = [row for row in runs if row['label'] == label]
        for row in selected:
            if row.get('schema') != 'pcg.release-profile-process/v1' or row.get('passed') is not True:
                raise ValueError('Missing or failed process timing')
            if len(row.get('recipes', [])) != 12 or {r['recipe_id'] for r in row['recipes']} != set(range(12)):
                raise ValueError('Incomplete recipe timings')
            for recipe in row['recipes']:
                warm = recipe.get('warm_changes', [])
                if len(warm) != 5 or {sample['input'] for sample in warm} != {
                        'Surface Seed', 'Structure Seed', 'Width', 'Depth', 'Floors'}:
                    raise ValueError('Incomplete warm changes')
                if any(not sample.get('changed') for sample in warm):
                    raise ValueError('Warm sample did not change a typed input')
        summary[label] = {
            'file_open_seconds': timing_summary(row['file_open_seconds'] for row in selected),
            'first_process_evaluation_seconds': timing_summary(row['recipes'][0]['first_seconds'] for row in selected),
            'per_recipe_first_seconds': timing_summary(recipe['first_seconds'] for row in selected for recipe in row['recipes']),
            'warm_change_seconds': timing_summary(sample['seconds'] for row in selected
                for recipe in row['recipes'] for sample in recipe['warm_changes'])}
    ratios = {}
    for key in summary['baseline']:
        denominator = summary['candidate'][key]['median']
        ratios[key] = (summary['baseline'][key]['median'] / denominator) if denominator else None
    return {'by_file': summary, 'baseline_over_candidate_median_ratio': ratios,
            'interpretation': 'Descriptive samples from two rounds. Ratio above one means candidate was faster in these samples; no performance guarantee or significance claim. Later recipe first evaluations may reuse shared caches.'}


def accepted_defaults():
    expected_path, evidence_path = ROOT / ACCEPTED, ROOT / EVIDENCE
    evidence = read_json(evidence_path)
    binding = next((record for record in evidence['records'] if record['path'] == ACCEPTED), None)
    if evidence.get('passed') is not True or binding is None or not verify_file(binding):
        raise ValueError('Accepted defaults binding is missing or changed')
    return select_cases(read_json(expected_path), 'release', 'smoke')


def measure(probe, parameters):
    import bpy
    start = time.perf_counter()
    probe.route('Geometry')
    actual = probe.assign(parameters)
    graph, evaluated = probe.evaluate()
    mesh = bpy.data.meshes.new_from_object(evaluated, preserve_all_data_layers=True, depsgraph=graph)
    try:
        counts = [len(mesh.vertices), len(mesh.edges), len(mesh.polygons)]
        seconds = time.perf_counter() - start
    finally:
        bpy.data.meshes.remove(mesh)
    return actual, seconds, counts


def worker(args):
    import bpy
    if bpy.data.filepath:
        raise ValueError('Use factory startup in a fresh process')
    target = resolve_project_path(args.blend, ROOT)
    report = output_path(args.report, root=ROOT, allowed_root=REPORTS, protected=(target,))
    before = file_record(target)
    cases = accepted_defaults()
    memory = {'before_open': process_memory()}
    start = time.perf_counter()
    bpy.ops.wm.open_mainfile(filepath=str(target), load_ui=False)
    file_open = time.perf_counter() - start
    memory['after_open'] = process_memory()
    root_tree = bpy.data.node_groups.get(args.group)
    if root_tree is None:
        raise ValueError('Missing public route: ' + args.group)
    structure = graph_census(root_tree)
    environment = environment_record(bpy, args.threads)
    records = []
    for index, case in enumerate(cases):
        tree = bpy.data.node_groups.get(args.group)
        if tree is None:
            raise ValueError('Missing public route: ' + args.group)
        with Probe(tree) as probe:
            parameters = dict(case['actual_parameters'])
            actual, first_seconds, counts = measure(probe, parameters)
            if differences(parameters, actual):
                raise ValueError('Default typed parameters changed')
            warm = []
            for name in ('Surface Seed', 'Structure Seed', 'Width', 'Depth', 'Floors'):
                previous = dict(actual)
                parameters = dict(actual)
                parameters[name] += 1 if name in ('Surface Seed', 'Structure Seed', 'Floors') else max(0.25, parameters[name] * 0.1)
                actual, seconds, changed_counts = measure(probe, parameters)
                changed = bool(differences(previous[name], actual[name]))
                if not changed:
                    raise ValueError('Warm input change was clamped away: ' + name)
                warm.append({'input': name, 'before': previous[name], 'after': actual[name],
                             'changed': changed, 'seconds': seconds, 'mesh_counts': changed_counts})
            records.append({'recipe_id': case['recipe_id'], 'case': case['id'],
                'first_in_process': index == 0, 'first_seconds': first_seconds,
                'mesh_counts': counts, 'warm_changes': warm})
        print('__PROFILE_RECIPE__', case['recipe_id'], flush=True)
    memory['after_evaluations'] = process_memory()
    after = file_record(target)
    if differences(before, after):
        raise ValueError('Read-only profiling changed saved bytes')
    write_json(report, {'schema': 'pcg.release-profile-process/v1', 'passed': True,
        'label': args.label, 'round': args.round, 'candidate': before, 'group': args.group,
        'file_open_seconds': file_open, 'recipes': records,
        'environment': environment, 'structure': structure, 'process_memory': memory,
        'blender': {'version': bpy.app.version_string, 'build_hash': bpy.app.build_hash.decode('ascii'),
                    'threads': args.threads}, 'saved_blend': False,
        'accepted_qa': file_record(ROOT / ACCEPTED), 'reader': file_record(__file__),
        'reader_dependencies': [file_record(SCRIPTS / 'pcg' / relative) for relative in (
            'core/mesh.py', 'core/rna.py', 'core/io.py', 'core/paths.py', 'qa/release_validate.py')]})


def compare(args):
    baseline, candidate = [resolve_project_path(value, ROOT) for value in (args.baseline, args.candidate)]
    report = output_path(args.report, root=ROOT, allowed_root=REPORTS, protected=(baseline, candidate))
    source_records = {label: file_record(path) for label, path in (('baseline', baseline), ('candidate', candidate))}
    executable = Path(args.blender).resolve(strict=True)
    sequence = [('baseline', 1), ('candidate', 1), ('candidate', 2), ('baseline', 2)]
    # Preflight all fresh outputs before starting the first process.
    destinations = {}
    for label, round_id in sequence:
        name = report.stem + '-' + label + '-round' + str(round_id)
        child = output_path(report.with_name(name + '.json'), root=ROOT, allowed_root=REPORTS)
        log = output_path(report.with_name(name + '.log'), root=ROOT, allowed_root=REPORTS, suffixes=('.log',))
        destinations[label, round_id] = child, log
    runs, children = [], []
    for label, round_id in sequence:
        child, log = destinations[label, round_id]
        command = [str(executable), '--background', '--factory-startup', '--disable-autoexec',
            '--threads', str(args.threads), '--python-exit-code', '1', '--python', str(Path(__file__).resolve()),
            '--', 'worker', '--blend', source_records[label]['path'], '--report', str(child),
            '--label', label, '--round', str(round_id), '--threads', str(args.threads),
            '--group', args.baseline_group if label == 'baseline' else args.candidate_group]
        started = time.perf_counter()
        with log.open('xb') as stream:
            result = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                                    timeout=args.timeout, check=False)
        if result.returncode:
            raise RuntimeError('Profiling subprocess failed; see ' + str(log))
        row = read_json(child)
        if differences(source_records[label], row.get('candidate')):
            raise ValueError('Profiling result points to different saved bytes')
        runs.append(row)
        children.append({'label': label, 'round': round_id, 'report': file_record(child),
                         'log': file_record(log), 'process_wall_seconds': time.perf_counter() - started})
        print('__PROFILE_PROCESS_DONE__', label, round_id, flush=True)
    summary = summarize_runs(runs)
    for label, record in source_records.items():
        if not verify_file(record):
            raise ValueError('Protected profile file changed: ' + label)
    write_json(report, {'schema': 'pcg.release-profile/v1', 'passed': True,
        'checked_utc': datetime.now(timezone.utc).isoformat(), 'sources': source_records,
        'baseline': source_records['baseline'], 'candidate': source_records['candidate'],
        'baseline_group': args.baseline_group, 'candidate_group': args.candidate_group,
        'process_order': sequence, 'process_count': 4, 'round_count': 2,
        'serial': True, 'summary': summary, 'processes': children,
        'raw_timings_location': 'processes[].report: each independent worker stores its raw samples once',
        'structure': {label: next(row['structure'] for row in runs if row['label'] == label)
                      for label in ('baseline', 'candidate')},
        'orchestrator': file_record(__file__), 'blender_executable': str(executable),
        'scope': '12 defaults per fresh process; Geometry evaluation and mesh materialization only. Five real cumulative seed/dimension changes per recipe. File-open measured separately. No hashing, material inventory, rendering or save within evaluation timers. OS disk caches are uncontrolled; caller must ensure no competing Blender workers.'})


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    orchestrator = sub.add_parser('compare')
    orchestrator.add_argument('--blender', required=True)
    orchestrator.add_argument('--baseline', required=True)
    orchestrator.add_argument('--candidate', required=True)
    orchestrator.add_argument('--report', required=True)
    orchestrator.add_argument('--timeout', type=float, default=1200)
    orchestrator.add_argument('--baseline-group', default='PCG_Building_Typologies')
    orchestrator.add_argument('--candidate-group', default='PCG_Building_Modular_v2')
    child = sub.add_parser('worker')
    child.add_argument('--blend', required=True)
    child.add_argument('--report', required=True)
    child.add_argument('--label', choices=('baseline', 'candidate'), required=True)
    child.add_argument('--group', required=True)
    child.add_argument('--round', type=int, choices=(1, 2), required=True)
    for command in (orchestrator, child):
        command.add_argument('--threads', type=int, default=0)
    if argv is None:
        argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    args = parser.parse_args(argv)
    if args.threads < 0 or (args.action == 'compare' and args.timeout <= 0):
        parser.error('Invalid threads or timeout')
    (compare if args.action == 'compare' else worker)(args)


if __name__ == '__main__':
    main()
