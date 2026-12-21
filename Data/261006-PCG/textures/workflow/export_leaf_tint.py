"""Export the saved UV Cycle materials as linear tint weights + coverage in Blender 5.2."""
import argparse
from pathlib import Path
import sys
import tempfile

import bpy

FAMILIES = ("Mondstadt", "Fontaine_Pine", "Ginkgo", "Chenyu_B")


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path(bpy.data.filepath).parent / "leaf-tint")
    parser.add_argument("--size", type=int, default=1024, choices=(256, 512, 1024, 2048, 4096))
    parser.add_argument("--samples", type=int, default=64, choices=(8, 16, 32, 64, 128))
    parser.add_argument("--replace", action="store_true", help="Replace only the four named tint PNGs")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def tint_material(family):
    # Copy both group levels. The actual material instance owns Count, Size, Seed, etc.
    material = bpy.data.materials["PCGL_" + family].copy()
    tree = material.node_tree
    cycle = next(n for n in tree.nodes if n.type == "GROUP" and
                 n.node_tree.name == "PCGL • UV Cycle • " + family)
    cycle.node_tree = cycle.node_tree.copy()
    leaf = cycle.node_tree.nodes["Leaf RGBA • " + family]
    leaf.node_tree = leaf.node_tree.copy()
    group = leaf.node_tree
    palette = group.nodes["叶片配色"]
    if palette.blend_type != "MIX" or not palette.inputs[0].is_linked:
        raise RuntimeError(f"{family}: expected a driven Shade/Light mix")
    weight = palette.inputs[0].links[0].from_socket
    output = next(n for n in group.nodes if n.type == "GROUP_OUTPUT" and n.is_active_output)
    # Replace the single-leaf RGB before compositing. The existing alpha-over and
    # unpremultiply steps then give the straight, visible weight even at overlaps.
    group.links.new(weight, output.inputs["RGB"])
    return material


def setup(scene, args):
    # Use a dedicated UV card so the display objects can be rearranged freely.
    for obj in scene.objects:
        obj.hide_render = True
    mesh = bpy.data.meshes.new("Tint UV")
    mesh.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
    mesh.update()
    uv = mesh.uv_layers.new()
    for loop, xy in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = xy
    scene.collection.objects.link(bpy.data.objects.new("Tint card", mesh))
    scene.camera = bpy.data.objects.new("Tint camera", bpy.data.cameras.new("Tint camera"))
    scene.collection.objects.link(scene.camera)
    scene.camera.location = (0, 0, 3)
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = 2
    render = scene.render
    render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = args.samples
    render.resolution_percentage = 100
    render.resolution_x = render.resolution_y = args.size
    render.pixel_aspect_x = render.pixel_aspect_y = 1
    render.use_border = render.use_compositing = render.use_sequencer = False
    render.film_transparent = True
    render.dither_intensity = 0
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGBA"
    render.image_settings.color_depth = "8"
    render.image_settings.color_management = "FOLLOW_SCENE"
    scene.view_settings.view_transform = "Raw"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.view_settings.use_curve_mapping = False
    return mesh


def main():
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("Use blender -b PCG-Textures-Leaves.blend with this script.")
    args = arguments()
    out = args.out.resolve()
    names = {family: f"{family}-Tint.png" for family in FAMILIES}
    for name in names.values():
        if (out / name).exists() and not args.replace:
            raise FileExistsError(f"{out / name} exists. Use --out or --replace.")
    out.mkdir(exist_ok=True, parents=True)
    scene = bpy.context.scene
    mesh = setup(scene, args)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        for family, name in names.items():
            material = tint_material(family)
            if not mesh.materials:
                mesh.materials.append(material)
            else:
                mesh.materials[0] = material
            scene.render.filepath = str(Path(tmp) / name)
            if "FINISHED" not in bpy.ops.render.render(write_still=True):
                raise RuntimeError(f"Failed to render {family}")
        for name in names.values():
            (Path(tmp) / name).replace(out / name)
    print(f"Saved four {args.size}px linear RGBA masks in {out}")


if __name__ == "__main__":
    main()
