"""Benchmark one library preview render in an isolated Blender process."""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

import bpy


def option(name):
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    return args[args.index(name) + 1]


blend = Path(option("--blend")).resolve()
report_path = Path(option("--report")).resolve()
label = option("--label")
report_path.parent.mkdir(parents=True, exist_ok=True)
render_dir = report_path.parent / "benchmark-renders"
render_dir.mkdir(parents=True, exist_ok=True)

start = time.perf_counter()
bpy.ops.wm.open_mainfile(filepath=str(blend))
open_seconds = time.perf_counter() - start
scene = bpy.data.scenes["SDS_Texture_Template_v3_Preview"]
scene.render.resolution_x = 1800
scene.render.resolution_y = 760
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"

times = []
for index in range(4):
    scene.render.filepath = str(render_dir / f"{label}-{index}.png")
    started = time.perf_counter()
    bpy.ops.render.render(write_still=True, scene=scene.name)
    elapsed = time.perf_counter() - started
    if index:
        times.append(elapsed)
    print("__BENCH_RENDER__", label, index, round(elapsed, 6))

common = bpy.data.node_groups["SDS_IMG_Common"]
report = {
    "schema": "lab-b.sds-texture-library.render-benchmark.v1",
    "label": label,
    "blend": str(blend),
    "blender": bpy.app.version_string,
    "engine": scene.render.engine,
    "resolution": [scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage],
    "common_nodes": len(common.nodes),
    "common_links": len(common.links),
    "open_seconds": round(open_seconds, 6),
    "warm_renders_seconds": [round(value, 6) for value in times],
    "warm_median_seconds": round(statistics.median(times), 6),
    "warm_min_seconds": round(min(times), 6),
    "warm_max_seconds": round(max(times), 6),
}
report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("__BENCH_RESULT__", json.dumps(report, ensure_ascii=False))
