"""Read-only fresh-process confirmation of the exact promoted frame asset."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import bpy
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_building_pcg as base
import pcg_frame_core as core
from integrate_modular_pcg import legacy_snapshot
from validate_building_pcg import interface_sockets, modifier_value, audit_node_trees
from validate_pcg_structures import read_mesh, point_records, topology
from validate_pcg_frames import Router, opening_rays, courtyard_passage_rays


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', default='Data/261006-PCG/reports/261006-PCG.frames.formal-confirmation.json')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    source = Path(bpy.data.filepath).resolve()
    if not bpy.app.background or source != (base.PCG_ROOT / '261006-PCG.blend').resolve():
        raise RuntimeError('Fresh background process on the formal asset required')
    receipt = json.loads((base.PCG_ROOT / 'manifests/261006-PCG.frames.integration.json').read_text(encoding='utf-8'))
    digest = sha(source)
    tests = []
    def check(name, passed, detail=None):
        tests.append(dict(name=name, passed=bool(passed), detail=detail))
    check('exact_promoted_bytes', digest == receipt['after_sha256'])
    for key, path in (('Library', base.ROOT / 'Library.blend'),
                      ('References', base.PCG_ROOT / 'references/261006-PCG-References.blend')):
        check('protected/' + key, sha(path) == receipt['protected_assets_sha256'][key])
    baseline = json.loads((base.PCG_ROOT / 'manifests/baselines/261006-PCG.frame.legacy-baseline.json').read_text(encoding='utf-8'))
    check('all_accepted_functional_state_preserved', legacy_snapshot(baseline['names']) == baseline)
    tree = bpy.data.node_groups['PCG_Building_Frames']
    outputs = {s.name for s in tree.interface.items_tree if s.item_type == 'SOCKET' and s.in_out == 'OUTPUT'}
    check('all_thirteen_outputs', outputs == set(core.OUTPUTS))
    _, errors = audit_node_trees(tree)
    check('native_graph_links', not errors, errors)
    for name in ('PCG_Frame_Lab', 'PCG_Frame_Comparison', 'PCG_Frame_Cluster'):
        check('scene/' + name, name in bpy.data.scenes)
    scene = bpy.data.scenes['PCG_Frame_Lab']; bpy.context.window.scene = scene
    catalog = json.loads(scene['pcgf_manifest_json'])
    check('complete_catalog', catalog['stage'] == 3 and len(catalog['profiles']) == 8)
    check('exact_catalog', catalog == json.loads((base.PCG_ROOT / 'catalogs/261006-PCG.frames.catalog.json').read_text(encoding='utf-8')))
    router = Router(tree); samples = []
    try:
        for profile in catalog['profiles']:
            obj = scene.objects[profile['object']]; modifier = obj.modifiers['PCG Frames']
            parameters = {name: modifier_value(modifier, socket) for name, socket in interface_sockets(tree).items()}
            meshes = {}
            for output in ('Resolved State', 'Hosts', 'Frame Specification', 'Body Shell', 'Geometry'):
                with router.use(obj, modifier, output, parameters):
                    meshes[output] = read_mesh(obj)
            try:
                state = point_records(meshes['Resolved State'])
                hosts = point_records(meshes['Hosts'])
                check(obj.name + '/valid', len(state) == 1 and state[0].get('pcg_valid'), state)
                audit = topology(meshes['Body Shell'], single=True)
                check(obj.name + '/continuous_closed_body', not audit['errors'], audit['errors'])
                rays = opening_rays(meshes['Geometry'], hosts)
                check(obj.name + '/actual_doors', rays['passed'], rays)
                court = courtyard_passage_rays(meshes['Geometry'], state[0])
                check(obj.name + '/actual_court_passage', court['passed'], court)
                cells = point_records(meshes['Frame Specification'])
                check(obj.name + '/nonempty_occupied_frame', bool(cells))
                samples.append(dict(name=obj.name, parameters=parameters, resolved=state[0],
                                    host_count=len(hosts), cell_count=len(cells)))
            finally:
                for mesh in meshes.values(): bpy.data.meshes.remove(mesh)
    finally:
        router.close()
    check('read_only_input_unchanged', sha(source) == digest)
    report = dict(source=str(source), source_sha256=digest, read_only=True, file_unchanged=sha(source)==digest,
                  checked_at_utc=datetime.now(timezone.utc).isoformat(), tests=tests, samples=samples,
                  total_checks=len(tests), passed_checks=sum(t['passed'] for t in tests),
                  passed=all(t['passed'] for t in tests))
    target = (base.ROOT / args.report).resolve(); target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('__PCGF_FORMAL__'+json.dumps({k:v for k,v in report.items() if k not in ('tests','samples')}))
    if not report['passed']: raise RuntimeError('Formal frame confirmation failed')


if __name__ == '__main__': main()
