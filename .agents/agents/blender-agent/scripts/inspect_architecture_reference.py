"""Read-only mesh/texture audit and preview of a downloaded architecture asset.

External .blend files must be opened with --disable-autoexec. No asset is saved.
--import-glb supports inspecting a GLB in an isolated factory background scene.
"""
import argparse
from collections import Counter
import json
import math
import hashlib
from pathlib import Path
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT=next(p for p in Path(__file__).resolve().parents if (p/"AGENTS.md").is_file())
sys.path.insert(0,str(Path(__file__).resolve().parent))
from build_building_pcg import create_camera,fit_camera,material


def topology_summary(bm):
    """Position welding is diagnostic only, never written back to source mesh."""
    components=[];unseen=set(bm.verts)
    while unseen:
        stack=[unseen.pop()];verts=set(stack)
        while stack:
            vertex=stack.pop()
            for edge in vertex.link_edges:
                other=edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other);verts.add(other);stack.append(other)
        faces={f for v in verts for f in v.link_faces}
        edges={e for v in verts for e in v.link_edges}
        components.append({"vertices":len(verts),"faces":len(faces),
                           "closed":bool(faces) and all(e.is_manifold for e in edges)})
    return {"vertices":len(bm.verts),"edges":len(bm.edges),"faces":len(bm.faces),
            "boundary_edges":sum(e.is_boundary for e in bm.edges),
            "nonmanifold_edges":sum(not e.is_manifold for e in bm.edges),
            "components":len(components),"closed_components":sum(c["closed"] for c in components),
            "largest_components":sorted(components,key=lambda c:c["faces"],reverse=True)[:10]}


def mesh_audit(obj):
    evalobj=obj.evaluated_get(bpy.context.evaluated_depsgraph_get());mesh=evalobj.to_mesh()
    bm=bmesh.new();bm.from_mesh(mesh)
    points=[obj.matrix_world@v.co for v in bm.verts]
    areas=[f.calc_area() for f in bm.faces]
    mesh.calc_loop_triangles()
    result={"name":obj.name,"vertices":len(mesh.vertices),"faces":len(mesh.polygons),"triangles":len(mesh.loop_triangles),
        "nonmanifold_edges":sum(not e.is_manifold for e in bm.edges),"loose_vertices":sum(not v.link_edges for v in bm.verts),
        "degenerate_faces":sum(a<=1e-10 for a in areas),"duplicate_index_faces":sum(n-1 for n in Counter(tuple(sorted(p.vertices)) for p in mesh.polygons).values() if n>1),
        "uv_layers":list(mesh.uv_layers.keys()),"materials":[m.name if m else None for m in mesh.materials],
        "bounds_min":[min(p[i] for p in points) for i in range(3)] if points else None,
        "bounds_max":[max(p[i] for p in points) for i in range(3)] if points else None,
        "modifiers":[{"name":m.name,"type":m.type} for m in obj.modifiers],
        "raw_topology":topology_summary(bm)}
    # glTF may split a vertex at normal/UV seams. Compare coincident positions
    # in a temporary BMesh, without treating that operation as an asset repair.
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-6)
    result["position_weld_diagnostic"]={"tolerance_native_units":1e-6,**topology_summary(bm)}
    bm.free();evalobj.to_mesh_clear();return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--report",required=True);p.add_argument("--import-glb")
    p.add_argument("--source-name",required=True);p.add_argument("--classification",required=True)
    p.add_argument("--render-dir",required=True);a=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not bpy.app.background:raise RuntimeError("Independent background process only")
    source=(ROOT/a.import_glb).resolve() if a.import_glb else Path(bpy.data.filepath)
    source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    if a.import_glb:
        if bpy.data.filepath:raise RuntimeError("GLB audit needs factory startup")
        for obj in list(bpy.context.scene.objects):bpy.data.objects.remove(obj,do_unlink=True)
        bpy.ops.import_scene.gltf(filepath=str((ROOT/a.import_glb).resolve()))
    objs=[o for o in bpy.context.scene.objects if o.type=="MESH"]
    audit={"source":a.source_name,"loaded_file":bpy.data.filepath,"imported_glb":a.import_glb,"blender":bpy.app.version_string,
           "read_only_source":True,"classification":a.classification,"units":{"system":bpy.context.scene.unit_settings.system,"scale":bpy.context.scene.unit_settings.scale_length},
           "source_sha256_before":source_hash,"coordinate_note":"Bounds are native Blender world coordinates; metres are not assumed for uncalibrated source assets",
           "objects":[mesh_audit(o) for o in objs],"images":[],"materials":[]}
    for mat in {m for obj in objs for m in obj.data.materials if m}:
        audit["materials"].append({"name":mat.name,"use_nodes":mat.use_nodes,"diffuse_color":list(mat.diffuse_color),
            "nodes":[{"type":n.bl_idname,"image":n.image.name if n.bl_idname=="ShaderNodeTexImage" and n.image else None}
                     for n in mat.node_tree.nodes] if mat.node_tree else []})
    for im in bpy.data.images:
        resolved=Path(bpy.path.abspath(im.filepath)) if im.filepath else None
        audit["images"].append({"name":im.name,"filepath":im.filepath,"exists":resolved.is_file() if resolved else False,
                                "packed":bool(im.packed_file),"size":list(im.size)})
    # Source assets are not repaired for the audit; missing textures stay visible.
    scene=bpy.context.scene;stage=bpy.data.collections.new("Audit_Preview");scene.collection.children.link(stage)
    for obj in list(scene.objects):
        if obj.type in ("CAMERA","LIGHT"):obj.hide_render=True
    for obj in objs:obj.hide_render=False;obj.hide_set(False)
    points=[o.matrix_world@Vector(v) for o in objs for v in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).bound_box]
    if not points:raise RuntimeError("No mesh to inspect")
    lo=Vector(tuple(min(p[i] for p in points) for i in range(3)));hi=Vector(tuple(max(p[i] for p in points) for i in range(3)))
    center=(lo+hi)*.5;size=max(hi-lo)
    scene.world=bpy.data.worlds.new("Audit_World");scene.world.use_nodes=True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.42,.48,.55,1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value=.75
    sun_data=bpy.data.lights.new("Audit_Sun","SUN");sun_data.energy=2.4;sun_data.angle=.15
    sun=bpy.data.objects.new("Audit_Sun",sun_data);stage.objects.link(sun);sun.rotation_euler=(.42,-.6,-.5)
    scene.render.engine="BLENDER_EEVEE";scene.render.resolution_x=scene.render.resolution_y=900
    scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG";scene.view_settings.view_transform="AgX"
    camera=create_camera("Audit_Camera",center+Vector((size*.9,-size*1.4,size*.95)),center,size*1.6,stage);scene.camera=camera
    bpy.context.view_layer.update();fit_camera(scene,camera,objs)
    out=(ROOT/a.render_dir).resolve();out.mkdir(parents=True,exist_ok=True)
    gray=material("Audit_Gray",(.48,.48,.48),.84)
    for mode in ("material","gray"):
        scene.view_layers[0].material_override=gray if mode=="gray" else None
        scene.render.filepath=str(out/(a.source_name+"_"+mode+".png"));bpy.ops.render.render(write_still=True)
    audit["source_sha256_after"]=hashlib.sha256(source.read_bytes()).hexdigest()
    audit["source_bytes_unchanged"]=audit["source_sha256_after"]==source_hash
    if not audit["source_bytes_unchanged"]:raise RuntimeError("Read-only source changed during audit")
    report=(ROOT/a.report).resolve();report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("__SOURCE_AUDIT__"+json.dumps({"source":a.source_name,"meshes":len(objs),"faces":sum(o['faces'] for o in audit['objects']),"report":str(report)}))

if __name__=="__main__":main()
