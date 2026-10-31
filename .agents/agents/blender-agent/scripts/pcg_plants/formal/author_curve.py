"""Optional native resampling of an editable author curve; no program growth."""
from __future__ import annotations

import bpy
from pcg_plants.build import Graph


def build_author_curve_group(name='PCGP_AuthorCurve'):
    """Return a modifier root that preserves author input unless requested.

    A transformed copy is used solely to measure world length. Actual output
    samples the original local curves, avoiding a matrix round trip and leaving
    native Radius as the author's multiplier. There is no geometry self-read.
    """
    g=Graph(name)
    tree=g.tree
    tree.is_modifier=True
    tree['pcgp_role']='author-curve-root'
    tree.description=('Editable curve input. Optional world-length point density; '
                      'no random, program hierarchy, parent cap or radius profile.')
    g.input('Geometry','NodeSocketGeometry')
    flag=g.input('Resample','NodeSocketBool',False,
                 description='Off preserves the original author geometry; on samples each spline independently.')
    flag.force_non_field=True
    density=g.input('Curve Segments per Unit','NodeSocketFloat',4.,0.,128.,
                    description='Independent curve segments per WORLD unit. Used only when Resample is enabled.')
    density.force_non_field=True
    g.output('Geometry');g.output('Curves')
    inp=g.node('NodeGroupInput')
    out=g.node('NodeGroupOutput')
    self_object=g.node('GeometryNodeSelfObject','Source object transform only')
    info=g.node('GeometryNodeObjectInfo','Read self MATRIX only; never self geometry',transform_space='ORIGINAL')
    g.put(info.inputs['Object'],self_object.outputs['Self Object'])
    world=g.node('GeometryNodeTransform','Measurement copy: local to world')
    world.inputs['Mode'].default_value='Matrix'
    g.put(world.inputs['Geometry'],inp.outputs['Geometry'])
    g.put(world.inputs['Transform'],info.outputs['Transform'])
    sample=g.node('GeometryNodeSampleIndex','World length by matching spline index',data_type='FLOAT',domain='CURVE')
    g.put(sample.inputs['Geometry'],world.outputs['Geometry'])
    g.put(sample.inputs['Value'],g.node('GeometryNodeSplineLength').outputs['Length'])
    g.put(sample.inputs['Index'],g.node('GeometryNodeInputIndex').outputs['Index'])
    density_value=g.math('MINIMUM',g.math('MAXIMUM',inp.outputs['Curve Segments per Unit'],0.),128.)
    count=g.math('ADD',g.math('CEIL',g.math('MULTIPLY',sample.outputs['Value'],density_value)),1.)
    count=g.math('MINIMUM',g.math('MAXIMUM',count,2.),65537.)
    resample=g.node('GeometryNodeResampleCurve','Resample local geometry using world-length Count')
    resample.inputs['Mode'].default_value='Count'
    g.put(resample.inputs['Curve'],inp.outputs['Geometry'])
    g.put(resample.inputs['Count'],count)
    # Resample the original local curve itself. Its built-in radius retains
    # native interpolation; a captured generic attribute can interpolate
    # differently for Cardinal/B-spline radius modes.
    switch=g.node('GeometryNodeSwitch','Author input passes through by default',input_type='GEOMETRY')
    g.put(switch.inputs['Switch'],inp.outputs['Resample'])
    g.put(switch.inputs['False'],inp.outputs['Geometry'])
    g.put(switch.inputs['True'],resample.outputs['Curve'])
    g.put(out.inputs['Geometry'],switch.outputs['Output'])
    g.put(out.inputs['Curves'],switch.outputs['Output'])
    inp.location=(-800.,0.);out.location=(1100.,0.)
    for node,location in ((self_object,(-800.,-350.)),(info,(-570.,-350.)),
                          (world,(-320.,-350.)),(sample,(-70.,-350.)),
                          (resample,(580.,100.)),(switch,(850.,0.))):
        node.location=location
    return tree


