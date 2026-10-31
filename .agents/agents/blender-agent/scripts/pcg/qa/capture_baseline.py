"""Freeze accepted PCG behavior and measure current evaluation, without saving blends.

Run with system Python; a factory-startup Blender worker opens exact disk sources.
The legacy fingerprint reader is reused only for this pre-extraction baseline.
It does not build expected geometry. Performance excludes fingerprint/audit work.
"""
import argparse
import ctypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import time

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
SCRIPTS = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / 'Data/261006-PCG'
DEFAULT_DEST = PACKAGE / 'baselines/refactor-step1'
MASTER = 'PCG_Building_Typologies'
OUTPUTS = ('Geometry', 'Shell', 'Details', 'Body Shell', 'Essential Structure',
           'Surface', 'Hosts', 'Resolved State')
ARTIFACTS = (
    ('batch1_reference', PACKAGE / 'references/261006-PCG-References.blend', 'PCG_Building_Variants'),
    ('batch2_reference', PACKAGE / 'references/261011-PCG-References.blend', 'PCG_Building_Batch2'),
    ('release', PACKAGE / '261006-PCG.blend', MASTER),
)
EXPECTED_HASHES = {
    'batch1_reference': '6cde41b1ad74c821e6ab81b3c8c877ec4b082e3a29da619c488a87fa92e9c92f',
    'batch2_reference': '0ebbc175c6694f9f5abceedc8f000133767cec07827e9b88eb89a185e27c9329',
    'release': '5d6c5c5731545df9685cda2eeb517c2cf765225de03e681b522b83b27271558d',
}
BATCH2_SEEDS = {0: (7, 0, 2), 1: (0, 3, 1), 2: (0, 5, 2),
                3: (1, 2, 0), 4: (1, 13, 0), 5: (0, 1, 2)}


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def relative(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(dest, name, data):
    dest.mkdir(parents=True, exist_ok=True)
    (dest / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def file_record(path):
    return dict(path=relative(path), sha256=sha(path), bytes=Path(path).stat().st_size)


def memory():
    """Process resident/private counters, not per-recipe incremental allocation."""
    if os.name != 'nt':
        return dict(available=False, reason='Windows GetProcessMemoryInfo required')
    from ctypes import wintypes
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
            (name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize',
             'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
             'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage', 'PrivateUsage')]
    record = Counters()
    record.cb = ctypes.sizeof(record)
    kernel = ctypes.WinDLL('kernel32')
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL('psapi')
    psapi.GetProcessMemoryInfo.argtypes = (wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD)
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(record), record.cb):
        raise ctypes.WinError()
    return dict(available=True, working_set_bytes=record.WorkingSetSize,
                peak_working_set_bytes=record.PeakWorkingSetSize, private_bytes=record.PrivateUsage)


def environment(bpy):
    return dict(captured_at=datetime.now(timezone.utc).isoformat(),
                blender_version=bpy.app.version_string, blender_build_hash=bpy.app.build_hash.decode(),
                python=sys.version, os=platform.platform(), cpu=platform.processor(),
                logical_cpu_count=os.cpu_count(), threads=bpy.context.scene.render.threads,
                threads_mode=bpy.context.scene.render.threads_mode,
                script=file_record(__file__))


def socket_map(tree):
    return {s.name: s for s in tree.interface.items_tree
            if s.item_type == 'SOCKET' and s.in_out == 'INPUT'}


def parameters(mod):
    result = {}
    for name, socket in socket_map(mod.node_group).items():
        if hasattr(mod, 'properties') and hasattr(mod.properties, 'inputs'):
            result[name] = getattr(mod.properties.inputs, socket.identifier).value
        else:
            result[name] = mod.get(socket.identifier, getattr(socket, 'default_value', None))
    return result


class Probe:
    """One evaluated object. Other output holders cannot inflate update timings."""
    def __init__(self, bpy, tree):
        self.bpy, self.tree = bpy, tree
        self.scene = bpy.data.scenes.new('__PCG_BASELINE_SCENE')
        bpy.context.window.scene = self.scene
        self.mesh = bpy.data.meshes.new('__PCG_BASELINE_EMPTY')
        self.obj = bpy.data.objects.new('__PCG_BASELINE_HOLDER', self.mesh)
        self.scene.collection.objects.link(self.obj)
        self.mod = self.obj.modifiers.new('__PCG_BASELINE', 'NODES')
        self.mod.node_group = tree
        self.copies = {}

    def route(self, output):
        if output == 'Geometry':
            target = self.tree
        else:
            if output not in self.copies:
                target = self.tree.copy()
                target.name = '__PCG_BASELINE_' + output
                node = next(n for n in target.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output)
                source = node.inputs[output].links[0].from_socket
                for link in list(node.inputs['Geometry'].links):
                    target.links.remove(link)
                target.links.new(source, node.inputs['Geometry'])
                self.copies[output] = target
            target = self.copies[output]
        self.mod.node_group = target

    def assign(self, values):
        for name, socket in socket_map(self.mod.node_group).items():
            value = values.get(name, getattr(socket, 'default_value', None))
            if value is None:
                continue
            if hasattr(self.mod, 'properties') and hasattr(self.mod.properties, 'inputs'):
                getattr(self.mod.properties.inputs, socket.identifier).value = value
            else:
                self.mod[socket.identifier] = value
        self.obj.update_tag(refresh={'OBJECT', 'DATA'})

    def evaluate(self, invalidate=False):
        if invalidate:
            self.obj.update_tag(refresh={'OBJECT', 'DATA'})
        self.bpy.context.view_layer.update()
        dg = self.bpy.context.evaluated_depsgraph_get()
        dg.update()
        ev = self.obj.evaluated_get(dg)
        return dg, ev

    def capture(self, values, output, batch, audited=False):
        from validate_pcg_type_style import mesh_record, attribute_values
        self.route(output)
        self.assign(values)
        actual = parameters(self.mod)
        dg, ev = self.evaluate()
        mesh = self.bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
        try:
            result = mesh_record(mesh, audited=audited, single=output == 'Body Shell', batch=batch)
            if output in ('Hosts', 'Resolved State'):
                result['attributes'] = {a.name: dict(domain=a.domain, data_type=a.data_type,
                    values=attribute_values(a)) for a in mesh.attributes if not a.name.startswith('.')}
                result['positions'] = [list(v.co) for v in mesh.vertices]
            return actual, result
        finally:
            self.bpy.data.meshes.remove(mesh)

    def close(self):
        self.bpy.data.objects.remove(self.obj, do_unlink=True)
        self.bpy.data.meshes.remove(self.mesh)
        for tree in self.copies.values():
            self.bpy.data.node_groups.remove(tree)
        self.bpy.context.window.scene = next(s for s in self.bpy.data.scenes if s != self.scene)
        self.bpy.data.scenes.remove(self.scene)


def group_inventory(tree):
    from collections import Counter
    dependencies, objects, materials = [], [], []
    for node in tree.nodes:
        if node.type == 'GROUP':
            dependencies.append(node.node_tree.name if node.node_tree else None)
        if node.bl_idname == 'GeometryNodeObjectInfo':
            obj = node.inputs['Object'].default_value
            objects.append(dict(node=node.name, object=obj.name if obj else None,
                                linked=node.inputs['Object'].is_linked))
        if node.bl_idname == 'GeometryNodeSetMaterial':
            mat = node.inputs['Material'].default_value
            materials.append(dict(node=node.name, material=mat.name if mat else None,
                                  linked=node.inputs['Material'].is_linked))
    return dict(name=tree.name, nodes=len(tree.nodes), links=len(tree.links),
                node_types=dict(sorted(Counter(n.bl_idname for n in tree.nodes).items())),
                groups=sorted(set(dependencies), key=str), object_info=objects, set_material=materials)


def inventory(bpy, dest):
    records = []
    for key, path, master in ARTIFACTS:
        digest = sha(path)
        if digest != EXPECTED_HASHES[key]:
            raise RuntimeError('Source changed: ' + str(path))
        start = time.perf_counter()
        bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
        seconds = time.perf_counter() - start
        groups = [group_inventory(t) for t in bpy.data.node_groups if t.bl_idname == 'GeometryNodeTree']
        pending, seen = [master], set()
        by_name = {g['name']: g for g in groups}
        while pending:
            name = pending.pop()
            if name in seen:
                continue
            seen.add(name)
            pending.extend(d for d in by_name[name]['groups'] if d is not None)
        records.append(dict(id=key, source=file_record(path), master=master,
            open_seconds=seconds, active_scene=bpy.context.scene.name,
            scenes=[dict(name=s.name, objects=len(s.objects)) for s in bpy.data.scenes],
            node_groups_total=len(bpy.data.node_groups), geometry_node_groups=groups,
            master_reachable_groups=sorted(seen), static_reachable_nodes=sum(by_name[n]['nodes'] for n in seen),
            static_reachable_links=sum(by_name[n]['links'] for n in seen),
            objects=[dict(name=o.name, type=o.type,
                materials=[s.material.name if s.material else None for s in o.material_slots],
                modifiers=[dict(name=m.name, group=m.node_group.name, parameters=parameters(m))
                    for m in o.modifiers if m.type == 'NODES' and m.node_group]) for o in bpy.data.objects],
            materials=[m.name for m in bpy.data.materials], memory=memory(), source_unchanged=sha(path) == digest))
    data = dict(schema='pcg.refactor.inventory/v1', environment=environment(bpy), artifacts=records,
        first_middle_recovery=file_record(PACKAGE / 'backups/261006-PCG_before-type-style_29028bfa.blend'),
        protected_library=file_record(ROOT / 'Library.blend'), saved_blend=False,
        scope='Static dependency graph includes retained old branches; counts are not per-evaluation execution.')
    write(dest, 'inventory.json', data)


def behavior(bpy, dest):
    path = PACKAGE / '261006-PCG.blend'
    digest = sha(path)
    if digest != EXPECTED_HASHES['release']:
        raise RuntimeError('Release source changed')
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
    catalog = read(PACKAGE / 'catalogs/261006-PCG.type-style.catalog.json')
    fixtures = []
    probes = {}
    def capture(r, scope, values, suffix, tree_name=MASTER, state_id=None):
        if tree_name not in probes:
            probes[tree_name] = Probe(bpy, bpy.data.node_groups[tree_name])
        probe = probes[tree_name]
        bpy.context.window.scene = probe.scene
        outputs, actual = {}, None
        for out in OUTPUTS:
            current, outputs[out] = probe.capture(values, out, r['batch'],
                audited=scope == 'public_default' and out in ('Body Shell', 'Essential Structure', 'Surface'))
            if actual is None:
                actual = current
            elif actual != current:
                raise RuntimeError('Output probes did not receive the same typed inputs')
        fixture = dict(id=str(r['id']) + '/' + suffix, recipe_id=r['id'], batch=r['batch'],
            source_id=r['source_id'], scope=scope, tree=tree_name,
            requested_parameters=values, actual_parameters=actual, outputs=outputs)
        if state_id is not None:
            fixture['legal_state_id'] = state_id
        fixtures.append(fixture)
        print('__BASELINE_FIXTURE__ ' + fixture['id'], flush=True)
    try:
        for r in catalog['recipes']:
            sample = next(s for s in catalog['samples'] if s['id'] == r['id'])
            params = sample['parameters']
            capture(r, 'public_default', params, 'default')
            for layer, scope in (('Surface Seed', 'public_surface_seed'), ('Structure Seed', 'public_structure_seed')):
                for seed in (0, 19):
                    capture(r, scope, dict(params, **{layer: seed}), layer.replace(' ', '_') + '/' + str(seed))
            varied = dict(params, Width=params['Width'] * 1.12, Depth=params['Depth'] * 1.07, Floors=params['Floors'] + 1)
            capture(r, 'public_dimensions', varied, 'dimensions')
            if r['batch'] == 2:
                for variant, seed in enumerate(BATCH2_SEEDS[r['source_id']]):
                    capture(r, 'batch2_legal_state', dict(params, **{'Surface Seed': 7, 'Structure Seed': seed}),
                            'legal/' + str(variant), state_id=variant)
        struct_catalog = read(PACKAGE / 'catalogs/261006-PCG.structure.catalog.json')
        for r in catalog['recipes']:
            if r['batch'] != 1:
                continue
            profile = struct_catalog['profiles'][r['source_id']]
            group = bpy.data.node_groups[profile['group']]
            grammar = json.loads(group['pcgs_grammar_json'])
            if grammar != profile['grammar']:
                raise RuntimeError('Frozen grammar catalog differs from actual saved tree')
            for row in grammar:
                locks = {'Roof Mode': row['roof'], 'Bay Mode': row['bay'] + 1,
                    'Balcony Mode': row['balcony'] + 1, 'Wing Mode': row['wing'] + 2,
                    'Gables Mode': row['gables'] + 1, 'Eaves Mode': row['eaves'] + 1,
                    'Setback Mode': row['setback'] + 1, 'Mechanical Mode': row['mechanical'] + 1,
                    'Density Mode': row['density'] + 1, 'Structure Variation': True}
                capture(r, 'batch1_forced_grammar', dict(profile['preset'], **locks),
                        'forced/' + str(row['id']), tree_name='PCG_Building_Structures', state_id=row['id'])
    finally:
        for probe in probes.values():
            probe.close()
    from collections import Counter
    data = dict(schema='pcg.refactor.behavior-baseline/v1', environment=environment(bpy), source=file_record(path),
        fixtures=fixtures, coverage=dict(Counter(f['scope'] for f in fixtures)),
        evidence_sources=[file_record(PACKAGE / s) for s in ('catalogs/261006-PCG.type-style.catalog.json',
            'catalogs/261006-PCG.structure.catalog.json', 'manifests/261006-PCG.type-style.source-snapshot.json')],
        fingerprint_reader=file_record(SCRIPTS / 'validate_pcg_type_style.py'),
        source_unchanged=sha(path) == digest, saved_blend=False,
        scope='12 public defaults, finite isolated seed and dimension cases, 18 public second-batch states, 50 first-batch states forced through hidden source locks. Forced source states are not additional public wrapper settings. Existing accepted topology gates reused for default components only; no new visual or exhaustive geometric certification.')
    write(dest, 'behavior.json', data)


def quantiles(values):
    ordered = sorted(values)
    return dict(samples_seconds=values, sample_count=len(values), minimum=min(values),
                median=statistics.median(values), p95_nearest_rank=ordered[max(0, int(len(values) * .95 + .999999) - 1)],
                maximum=max(values))


def performance(bpy, dest):
    openings = []
    for key, path, master in ARTIFACTS:
        samples = []
        for repeat in range(2):
            start = time.perf_counter()
            bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False)
            samples.append(time.perf_counter() - start)
        openings.append(dict(id=key, source=file_record(path), timing=quantiles(samples), memory=memory()))
    catalog = read(PACKAGE / 'catalogs/261006-PCG.type-style.catalog.json')
    cases = []
    probe = Probe(bpy, bpy.data.node_groups[MASTER])
    try:
        for r in catalog['recipes']:
            params = next(s['parameters'] for s in catalog['samples'] if s['id'] == r['id'])
            probe.assign(params)
            start = time.perf_counter()
            dg, ev = probe.evaluate()
            first = time.perf_counter() - start
            mesh = ev.to_mesh()
            counts = dict(vertices=len(mesh.vertices), edges=len(mesh.edges), faces=len(mesh.polygons))
            ev.to_mesh_clear()
            timings = {'first_recipe_evaluation_seconds': first}
            for name, count in (('cached_read', 5), ('forced_same_parameters', 5),
                                ('surface_seed_response', 3), ('structure_seed_response', 3), ('dimension_response', 3)):
                samples = []
                for i in range(count):
                    changed = dict(params)
                    if name == 'surface_seed_response':
                        changed['Surface Seed'] = (0, 19, 7)[i]
                    elif name == 'structure_seed_response':
                        changed['Structure Seed'] = (0, 19, 7)[i]
                    elif name == 'dimension_response':
                        changed.update(Width=params['Width'] * (1.12, 1.07, 1.)[i],
                                       Depth=params['Depth'] * (1.07, 1.12, 1.)[i])
                    start = time.perf_counter()
                    if name != 'cached_read':
                        probe.assign(changed)
                    probe.evaluate(invalidate=name == 'forced_same_parameters')
                    samples.append(time.perf_counter() - start)
                timings[name] = quantiles(samples)
                probe.assign(params)
                probe.evaluate()
            cases.append(dict(recipe_id=r['id'], actual_parameters=parameters(probe.mod),
                              requested_parameters=params, timings=timings, mesh=counts, memory=memory()))
            print('__BASELINE_PERF__ ' + str(r['id']), flush=True)
    finally:
        probe.close()
    data = dict(schema='pcg.refactor.performance-baseline/v1', environment=environment(bpy),
        source=file_record(PACKAGE / '261006-PCG.blend'), open_samples=openings, recipes=cases,
        saved_blend=False, source_unchanged=all(sha(path) == EXPECTED_HASHES[key] for key, path, _ in ARTIFACTS),
        scope='Single active holder, unified master Geometry output, serial measurements; no geometry hash/audit or copying in timed intervals. Open wall time includes open_mainfile scene initialization; repeats share OS file cache. First recipe evaluation shares loaded Blender graph caches and is not a cold process. Cached reads do not regenerate geometry. Forced/seed/dimension timings include RNA assignment, tagging and depsgraph evaluation. Process memory includes loaded historical assets and retained allocator caches, not isolated per-recipe allocation. Three response samples report raw values and nearest-rank p95; no regression threshold inferred from this small single-session sample. Graph construction/build time is deliberately deferred to step2 rather than rebuilding accepted sources here.')
    write(dest, 'performance.json', data)


def main():
    worker = '--capture-worker' in sys.argv
    args = sys.argv[sys.argv.index('--') + 1:] if worker else sys.argv[1:]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('inventory', 'behavior', 'performance', 'all'), default='all')
    parser.add_argument('--output-dir', default=str(DEFAULT_DEST))
    parser.add_argument('--blender-exe', default=os.environ.get('BLENDER_EXE'))
    parser.add_argument('--capture-worker', action='store_true')
    options = parser.parse_args(args)
    dest = Path(options.output_dir).resolve()
    if not dest.is_relative_to((PACKAGE / 'baselines').resolve()):
        raise ValueError('Baseline output must stay inside Data/261006-PCG/baselines')
    if not worker:
        sys.path.insert(0, str(SCRIPTS))
        from blender_runtime import blender_executable
        exe = blender_executable(options.blender_exe)
        command = [exe, '--background', '--factory-startup', '--python-exit-code', '1', '--python', str(Path(__file__).resolve()),
                   '--', '--capture-worker', '--mode', options.mode, '--output-dir', str(dest)]
        raise SystemExit(subprocess.call(command))
    import bpy
    sys.path.insert(0, str(SCRIPTS))
    for name in ('inventory', 'behavior', 'performance'):
        if options.mode in ('all', name):
            globals()[name](bpy, dest)
    print('__BASELINE_DONE__ ' + options.mode, flush=True)


if __name__ == '__main__':
    main()
