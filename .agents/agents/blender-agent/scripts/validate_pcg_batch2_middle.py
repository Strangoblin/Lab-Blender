"""Read-only saved-file audit for the fixed-frame, two-seed second batch."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'AGENTS.md').is_file())
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pcg_batch2_core_v2 as C
import validate_pcg_batch2 as V
from integrate_pcg_batch2 import accepted_signature
from validate_building_pcg import audit_node_trees, interface_sockets, modifier_value

FRAME_FIELDS = dict(V.FRAME_FIELDS)
# Projection/entry geometry are legitimate local structural variations within
# the fixed paired-house base domain, not an independently randomized frame.
FRAME_FIELDS[3] = ('floors', 'main_height', 'households')
MIN_FOOTPRINTS={0:(9.,9.),1:(22.,20.),2:(26.,20.),3:(11.5,8.),4:(20.,15.),5:(24.,9.)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog',required=True);parser.add_argument('--report',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    source=Path(bpy.data.filepath).resolve();digest=hashlib.sha256(source.read_bytes()).hexdigest()
    catalog=json.loads((ROOT/args.catalog).read_text(encoding='utf-8'))
    tree=bpy.data.node_groups['PCG_Building_Batch2'];checks=V.Checks();samples=[]
    checks.add('exact saved candidate',digest==catalog['candidate_sha256'])
    checks.add('fixed reference meshes materials parents preserved',accepted_signature()==catalog['accepted_mesh_signature'])
    checks.add('seven basic inputs and exactly two seeds',list(interface_sockets(tree))==[s[0] for s in C.INPUTS])
    checks.add('eight semantic outputs',[s.name for s in tree.interface.items_tree if s.item_type=='SOCKET' and s.in_out=='OUTPUT']==list(C.OUTPUTS))
    graph,errors=audit_node_trees(tree);checks.add('native graph valid',not errors,graph)
    for rec in graph['trees']:
        group=bpy.data.node_groups[rec['name']]
        checks.add('no frame input '+group.name,'Frame Seed' not in interface_sockets(group))
    for path,sha in catalog['protected_hashes'].items():
        checks.add('protected asset '+path,hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha)
    probes={out:V.probe_tree(tree,out) for out in C.OUTPUTS}
    for rec in catalog['samples']:
        pid=rec['id'];bpy.context.window.scene=bpy.data.scenes[rec['scene']]
        obj=bpy.data.objects[rec['object']];mod=obj.modifiers['PCG Batch2'];params=rec['parameters']
        actual={name:modifier_value(mod,sock) for name,sock in interface_sockets(tree).items()}
        checks.add(C.IDS[pid]+' saved parameters preserved',actual==params,actual)
        V.setparams(obj,mod,params)
        baseline={out:V.capture(obj,mod,probes[out],out,audit=out in ('Geometry','Body Shell','Essential Structure','Surface')) for out in C.OUTPUTS}
        for out in ('Geometry','Body Shell','Essential Structure','Surface'):
            V.audit_checks(checks,C.IDS[pid]+' default '+out,baseline[out],single=out=='Body Shell')
        checks.add(C.IDS[pid]+' semantic hosts valid',all(baseline['Hosts'][key] for key in ('unique_ids','position_matches','metadata_finite','nominal_valid','role_valid')))
        state0=baseline['Resolved State']['state'];seen={};variants=[]
        seeds=sorted(set((0,1,7,19,37,99)+tuple(r['seed'] for r in rec['representatives'])))
        for seed in seeds:
            current=dict(params,**{'Surface Seed':7,'Structure Seed':seed});V.setparams(obj,mod,current)
            state=V.capture(obj,mod,probes['Resolved State'],'Resolved State')['state'];variant=int(state['pcg2_structure_variant'])
            geo=V.capture(obj,mod,probes['Geometry'],audit=True)
            V.audit_checks(checks,C.IDS[pid]+' structure '+str(seed),geo)
            keys=['pcg2_'+key for key in FRAME_FIELDS[pid]]
            checks.add(C.IDS[pid]+' fixed frame '+str(seed),all(key in state and key in state0 and abs(state[key]-state0[key])<1e-5 for key in keys),{key:state.get(key) for key in keys})
            if variant not in seen:
                outputs={out:V.capture(obj,mod,probes[out],out,audit=out in ('Body Shell','Essential Structure','Surface')) for out in ('Body Shell','Essential Structure','Surface','Hosts')}
                for out in ('Body Shell','Essential Structure','Surface'):
                    V.audit_checks(checks,C.IDS[pid]+' variant '+str(variant)+' '+out,outputs[out],single=out=='Body Shell')
                checks.add(C.IDS[pid]+' variant '+str(variant)+' hosts valid',all(outputs['Hosts'][key] for key in ('unique_ids','position_matches','metadata_finite','nominal_valid','role_valid')))
                V.spatial_checks(checks,obj,mod,probes['Geometry'],pid,current,state,probes['Body Shell'],outputs['Hosts'],prefix='variant '+str(variant)+' ')
                for surface in (0,1):
                    V.setparams(obj,mod,dict(current,**{'Surface Seed':surface}))
                    changed=V.capture(obj,mod,probes['Geometry'],audit=True)
                    V.audit_checks(checks,C.IDS[pid]+' variant '+str(variant)+' surface '+str(surface),changed)
                    for out in ('Body Shell','Essential Structure','Hosts'):
                        stable=V.capture(obj,mod,probes[out],out)
                        checks.add(C.IDS[pid]+' variant '+str(variant)+' surface preserves '+out+' '+str(surface),stable.get('contract_hash',stable['hash'])==outputs[out].get('contract_hash',outputs[out]['hash']))
                V.setparams(obj,mod,current)
                varied=dict(current,**{'Footprint Width':current['Footprint Width']*1.12,'Footprint Depth':current['Footprint Depth']*1.07,'Floors':current['Floors']+1})
                V.setparams(obj,mod,varied);dimensioned=V.capture(obj,mod,probes['Geometry'],audit=True)
                V.audit_checks(checks,C.IDS[pid]+' variant '+str(variant)+' dimension/floor',dimensioned)
                checks.add(C.IDS[pid]+' variant '+str(variant)+' dimension response',dimensioned['hash']!=geo['hash'])
                loww,lowd=MIN_FOOTPRINTS[pid]
                minimum=dict(current,**{'Footprint Width':loww,'Footprint Depth':lowd,'Floors':current['Floors']+1})
                V.setparams(obj,mod,minimum)
                minimumgeo=V.capture(obj,mod,probes['Geometry'],audit=True)
                V.audit_checks(checks,C.IDS[pid]+' variant '+str(variant)+' minimum footprint',minimumgeo)
                minimumbody=V.capture(obj,mod,probes['Body Shell'],audit=True)
                V.audit_checks(checks,C.IDS[pid]+' variant '+str(variant)+' minimum single body',minimumbody,single=True)
                V.setparams(obj,mod,current)
                restored=V.capture(obj,mod,probes['Geometry'])
                checks.add(C.IDS[pid]+' variant '+str(variant)+' repeatable',restored['hash']==geo['hash'])
                seen[variant]=geo['hash'];variants.append(dict(seed=seed,variant=variant,state=state,geometry=geo,outputs=outputs))
        checks.add(C.IDS[pid]+' three distinct complete structural geometries',set(seen)=={0,1,2} and len(set(seen.values()))==3,seen)
        V.setparams(obj,mod,params)
        checks.add(C.IDS[pid]+' original parameters restored',V.capture(obj,mod,probes['Geometry'])['hash']==baseline['Geometry']['hash'])
        samples.append(dict(id=pid,baseline=baseline,variants=variants,seeds=seeds))
        print('__MIDDLE_V2_TYPE__'+json.dumps(dict(id=pid,checks=len(checks.rows),failures=sum(not x['passed'] for x in checks.rows))),flush=True)
    for scene_name,layer in (('PCG_Batch2_Structure_Comparison','structure'),('PCG_Batch2_Surface_Comparison','surface')):
        scene=bpy.data.scenes[scene_name];bpy.context.window.scene=scene;grouped={}
        for obj in scene.objects:
            if 'pcg2_id' not in obj:continue
            mod=obj.modifiers['PCG Batch2'];params=json.loads(obj['pcg2_parameters_json'])
            actual={name:modifier_value(mod,sock) for name,sock in interface_sockets(tree).items()}
            checks.add(obj.name+' saved comparison inputs',actual==params)
            fixed='Surface Seed' if layer=='structure' else 'Structure Seed'
            checks.add(obj.name+' isolated '+layer,actual[fixed]==7)
            geo=V.capture(obj,mod,probes['Geometry'],audit=True);V.audit_checks(checks,obj.name+' display',geo)
            grouped.setdefault(obj['pcg2_id'],[]).append((obj,params))
        for pid,items in grouped.items():
            checks.add(scene_name+' shared per-type display scale '+str(pid),len({tuple(o.scale) for o,p in items})==1)
    checks.add('saved blend read-only',hashlib.sha256(source.read_bytes()).hexdigest()==digest)
    failures=[row for row in checks.rows if not row['passed']]
    result=dict(source=source.relative_to(ROOT).as_posix(),source_sha256=digest,passed=not failures,total=len(checks.rows),pass_count=len(checks.rows)-len(failures),fail_count=len(failures),
                coverage='Six defaults; all 18 structural states with surface combinations, dimension/floor changes, minimum footprints; finite additional seeds; isolated saved display rows; native graph and protected assets. Not exhaustive arbitrary dimensions or collision testing.',
                samples=samples,checks=checks.rows,failures=failures,saved_blend=False)
    (ROOT/args.report).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('__MIDDLE_V2_AUDIT__'+json.dumps(dict(total=result['total'],failures=len(failures))),flush=True)
    if failures:raise RuntimeError('Middle-layer audit failed; inspect saved report')


if __name__=='__main__':main()
