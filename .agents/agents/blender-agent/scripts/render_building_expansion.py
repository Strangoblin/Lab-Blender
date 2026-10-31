"""Read-only Eevee six-style and fixed-scale architecture previews."""
import argparse
import json
from pathlib import Path
import sys
import bpy

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",default="Data/261006-PCG/previews/architecture")
    parser.add_argument("--quick",action="store_true")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if not bpy.app.background or not bpy.data.filepath:raise RuntimeError("Fresh background process only")
    root=next(p for p in Path(__file__).resolve().parents if (p/"AGENTS.md").is_file())
    dest=Path(args.output_dir);dest=dest.resolve() if dest.is_absolute() else (root/dest).resolve();dest.mkdir(parents=True,exist_ok=True)
    scene=bpy.data.scenes["PCG_Architecture_Lab"];bpy.context.window.scene=scene
    scene.render.engine="BLENDER_EEVEE";scene.render.image_settings.file_format="PNG"
    scene.render.resolution_percentage=100
    if hasattr(scene,"eevee"):scene.eevee.taa_render_samples=32
    objects=[bpy.data.objects[f"PCG_{r}_{t}"] for r in ("BR","EA") for t in ("Tower","Urban","Cottage")]
    jobs=[("overview","PCGA_Camera_Overview",None,1100)]
    for obj in objects:
        jobs.append((obj.name,"PCGA_Camera_"+obj.name[4:],obj.name,800 if args.quick else 1100))
        if not args.quick:
            jobs.append((obj.name+"_detail32pxm","PCGA_Roof_"+obj.name[4:],obj.name,768))
    results=[]
    for label,camera,only,res in jobs:
        for obj in objects:obj.hide_render=only is not None and obj.name!=only
        scene.camera=bpy.data.objects[camera]
        scene.render.resolution_x=scene.render.resolution_y=res
        scene.render.filepath=str(dest/(label+".png"));bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        results.append({"view":label,"file":scene.render.filepath,"ortho_scale_m":scene.camera.data.ortho_scale})
        print("__PCGA_RENDER__"+json.dumps(results[-1]),flush=True)
    (dest/"views.json").write_text(json.dumps(results,indent=2),encoding="utf-8")

if __name__=="__main__":main()
