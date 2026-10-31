"""Read-only native coefficient-table/domain diagnostics, without a blend save.

Points deliberately have distinct IDs and phases, exposing any accidental
per-point whole-tree random. Native derivative is checked against both the
recorded sample polynomial and independent native central differences.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np

SCRIPT=Path(__file__).resolve()
sys.dont_write_bytecode=True
sys.path.insert(0,str(SCRIPT.parent.parent))
from blender_runtime import PROJECT_ROOT
from pcg_plants.build import Graph
from pcg_plants.trunk_forms import context
from pcg_plants.trunk_prototypes import sample,read_library,bank_for,coefficients,evaluate_coefficients


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',required=True)
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError('Read-only background file with --disable-autoexec required')
    path=Path(bpy.data.filepath);before=hashlib.sha256(path.read_bytes()).hexdigest()
    registry=json.loads(bpy.data.texts['PGR_Registry.json'].as_string())
    library=read_library();records=[]
    for key,recipe in registry['recipes'].items():
        bank=bank_for(recipe,library)
        for choice,prototype in enumerate(bank):
            phases=np.asarray([u+d for u in np.linspace(-.12,1.2,133) for d in (-1e-4,0,1e-4)])
            mesh=bpy.data.meshes.new('Diagnostic_Prototype_Phases')
            mesh.from_pydata([(0.,0.,0.)]*len(phases),[],[])
            mesh.attributes.new('diag_phase','FLOAT','POINT').data.foreach_set('value',phases)
            obj=bpy.data.objects.new('Diagnostic_Prototype_Field',mesh)
            bpy.context.scene.collection.objects.link(obj)
            g=Graph('Diagnostic_Prototype_Field_'+key+'_'+str(choice))
            g.input('Geometry','NodeSocketGeometry')
            g.input('Resolved Trunk Form','NodeSocketInt',2)
            g.input('Resolved Trunk Prototype','NodeSocketInt',choice)
            g.input('Trunk Seed','NodeSocketInt',37)
            g.input('Trunk Variation','NodeSocketFloat',1.)
            g.output('Geometry')
            inp,out=g.node('NodeGroupInput'),g.node('NodeGroupOutput')
            form=context(g,inp,recipe);ctx=form['prototype']
            center,tangent,_,_=sample(g,g.attr('diag_phase'),ctx)
            geometry=inp.outputs['Geometry']
            values={'diag_center':(center,'FLOAT_VECTOR'),'diag_tangent':(tangent,'FLOAT_VECTOR'),
                    'diag_index':(ctx['index'],'INT'),'diag_azimuth':(ctx['azimuth'],'FLOAT'),
                    'diag_height':(ctx['height_scale'],'FLOAT'),'diag_lean':(ctx['lean_scale'],'FLOAT')}
            for name,(value,kind) in values.items(): geometry=g.store(geometry,name,value,kind)
            g.put(out.inputs['Geometry'],geometry)
            mod=obj.modifiers.new('Diagnostic','NODES');mod.node_group=g.tree
            bpy.context.view_layer.update();graph=bpy.context.evaluated_depsgraph_get();graph.update()
            evaluated=obj.evaluated_get(graph);result=evaluated.to_mesh(preserve_all_data_layers=True,depsgraph=graph)
            def attr(name):
                a=result.attributes[name]
                dim=3 if a.data_type=='FLOAT_VECTOR' else 1
                rows=np.empty((len(a.data),dim),dtype=np.float64)
                a.data.foreach_get('vector' if dim==3 else 'value',rows.ravel())
                return rows if dim==3 else rows[:,0]
            try:
                actual=attr('diag_center');tangent=attr('diag_tangent')
                index=attr('diag_index');angle=attr('diag_azimuth');height=attr('diag_height');lean=attr('diag_lean')
                if any(np.ptp(v)>1e-7 for v in (index,angle,height,lean)):
                    raise RuntimeError('Per-point whole-tree random identity leaked')
                table=[coefficients([s['position'][k] for s in prototype['samples']],monotone=k==2) for k in range(3)]
                expected=np.asarray([[evaluate_coefficients(rows,float(u))[0] for rows in table] for u in phases])
                derivative=np.asarray([[evaluate_coefficients(rows,float(u))[1] for rows in table] for u in phases])
                c,s=np.cos(angle[0]),np.sin(angle[0]);rotation=np.asarray([[c,-s,0],[s,c,0],[0,0,1]])
                norm=prototype['normalization']
                unit=float(norm.get('position_divisor_m',norm['vertical_span_m']))/float(norm['leader_arc_length_m'])
                scale=np.asarray([lean[0],lean[0],height[0]])*float(form['leader_total'])*unit
                expected=(expected*scale)@rotation.T;derivative=(derivative*scale)@rotation.T
                position_error=float(np.max(np.abs(actual-expected)))
                tangent_error=float(np.max(np.abs(tangent-derivative)))
                numeric=(actual[2::3]-actual[0::3])/.0002
                finite_error=float(np.max(np.linalg.norm(numeric-tangent[1::3],axis=1)))
                if position_error>2e-5 or tangent_error>4e-5 or finite_error>.015:
                    raise RuntimeError('Native interpolation/derivative mismatch '+str((key,prototype['id'],position_error,tangent_error,finite_error)))
                records.append({'key':key,'prototype':prototype['id'],'points':len(phases),
                                'position_max_abs_error':position_error,'analytic_tangent_max_abs_error':tangent_error,
                                'native_central_difference_max_error':finite_error,'global_parameters_single_value':True})
            finally: evaluated.to_mesh_clear()
            bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(mesh);bpy.data.node_groups.remove(g.tree)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=before: raise RuntimeError('Read-only source changed')
    report=(PROJECT_ROOT/args.report).resolve()
    if report.exists() or not report.is_relative_to(PROJECT_ROOT/'Data/261018-PCG-Plants/reports/prototype-random-v1'):
        raise ValueError('Fresh prototype report path required')
    report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps({'schema':'pcg-plants.native-prototype-diagnostic.v1','source':str(path),
                     'source_sha256':before,'library_sha256':library['_sha256'],'records':records,'passed':True},indent=2),encoding='utf-8')
    print('__NATIVE_DIAGNOSTIC_PASSED__ '+str(len(records))+' prototype/recipe pairs',flush=True)


if __name__=='__main__': main()
