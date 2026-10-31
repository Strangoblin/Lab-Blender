"""Read-only Blender RNA socket audit for the four-control experiment."""
import json
from pathlib import Path
import bpy

tree=bpy.data.node_groups.new('PCE_Disposable_Cubic_Audit','GeometryNodeTree')
node=tree.nodes.new('GeometryNodeCurvePrimitiveBezierSegment')
record={'type':node.bl_idname,'mode_items':[x.identifier for x in node.bl_rna.properties['mode'].enum_items],
        'inputs':[{'name':s.name,'identifier':s.identifier,'type':s.type}for s in node.inputs]}
node.mode='POSITION'
record['position_mode_inputs']=[{'name':s.name,'identifier':s.identifier,'type':s.type}for s in node.inputs]
print(json.dumps(record,indent=2),flush=True)
root=next(p for p in Path(__file__).resolve().parents if(p/'AGENTS.md').is_file())
path=root/'Data/261018-PCG-Plants/experiments/bezier-cone-v1/reports/cubic-radii-v3/native-cubic-ports.json'
path.parent.mkdir(parents=True,exist_ok=True)
with path.open('x',encoding='utf-8')as stream:json.dump(record,stream,indent=2)
bpy.data.node_groups.remove(tree)
