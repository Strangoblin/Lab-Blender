"""Render the saved generated-atlas scene read-only into a new preview directory."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy

sys.dont_write_bytecode = True
SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))
from blender_runtime import PROJECT_ROOT


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    directory = (PROJECT_ROOT / args.output_dir).resolve()
    if (not bpy.app.background or not bpy.data.filepath
            or not directory.is_relative_to(PROJECT_ROOT / 'Data/261018-PCG-Plants/previews')
            or directory.exists()):
        raise ValueError('Open saved candidate in background; output must be a new plant previews directory')
    candidate = Path(bpy.data.filepath)
    before = sha(candidate)
    scene = bpy.data.scenes['PCGP_Leaf_Generator']
    bpy.context.window.scene = scene
    scene.eevee.taa_render_samples = 16
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    directory.mkdir(parents=True, exist_ok=False)
    path = directory / 'generated-atlases.png'
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True, scene=scene.name)
    if sha(candidate) != before:
        raise RuntimeError('Read-only preview changed the candidate')
    record = {'schema': 'pcg-plants.leaf-atlas-preview.v1', 'candidate_sha256': before,
              'script_sha256': sha(__file__), 'image': str(path.relative_to(PROJECT_ROOT)),
              'image_sha256': sha(path), 'saved_blend': False,
              'columns': ['oak: four procedural broadleaf short shoots', 'spruce: four procedural needle branches'],
              'display': 'constant green emission times generated mask Alpha; RGB wood ID is not displayed as albedo',
              'visual_status': 'pending_observation'}
    with (directory / 'views.json').open('x', encoding='utf-8') as stream:
        json.dump(record, stream, indent=2)


if __name__ == '__main__':
    main()
