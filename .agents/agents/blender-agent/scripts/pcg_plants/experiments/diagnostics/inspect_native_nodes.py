import bpy
for kind in ['GeometryNodeSetShadeSmooth','GeometryNodeSubdivisionSurface','GeometryNodeCurveToMesh','GeometryNodeCurvePrimitiveLine','GeometryNodeResampleCurve','GeometryNodeCurveQuadraticBezier','GeometryNodeSetCurveNormal']:
 t=bpy.data.node_groups.new('x','GeometryNodeTree');n=t.nodes.new(kind);print(kind,[(x.name,x.identifier,x.type)for x in n.inputs],[(x.name,x.type)for x in n.outputs]);bpy.data.node_groups.remove(t)
