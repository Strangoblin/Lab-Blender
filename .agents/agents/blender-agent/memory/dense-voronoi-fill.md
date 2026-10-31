---
name: dense-voronoi-fill
description: Dense Voronoi Fill geometry node group in Library.blend — architecture, verified metrics, and Blender 5.2 API pitfalls it exposed
type: project
tags: [geometry-nodes, dense-pack, voronoi, blender-5.2]
last_updated: 2026-10-06
source: dense-pack route 2 build session
---

# Dense Voronoi Fill (Library.blend)

Object `Voronoi Fill Container` (mesh `VoronoiBox`, 4×3×2, 350 points at
defaults) + node group `Dense Voronoi Fill` (70 nodes) in Library.blend,
written 2026-09-06. Overlap-free variable-size sphere pack via Voronoi-cell
inscription — no iteration, one Index of Nearest pass. See
[[design-decisions]] for the route history (relaxation abandoned).

## Design
1. lattice of cell sites at spacing `cell`, inset half a cell from the
   container walls: sites at `bbox_min + (k+0.5)*cell`, counts per axis =
   clamp(floor(span/cell), 1, 512)
2. jitter each site by ±Jitter·cell per axis (seed) — jittered-lattice
   Worley, the exact equivalent of Blender's Voronoi texture but *enumerable*:
   one unique center per site, count = site count
3. r_i = min_j |c_i − c_j| / 2 (nearest-other center), clamped to the nearest
   wall distance per axis, × Radius Scale ⇒ **r_i + r_j ≤ |c_i − c_j| for
   every pair: never overlapping by construction** (equality only at exact
   mutual-nearest tangency)

## Verified metrics (dry-run + in-Library readback of the realized UV spheres)
- 350 spheres @ cell 0.4 / jitter 0.3: r ∈ [0.080, 0.217], mean 0.144, ratio
  2.7:1; zero real overlaps (min gap −1.6e-6 = tangency float noise);
  density 0.203 (sphere volume / box); seeds 1/7/13/42 all clean
- radius law (min(nearest/2, wall)·scale) matches numpy recompute with max
  abs err 0.000000

## Interface
Inputs (via object modifier / group): Cell Size (0.05–10), Jitter (0–0.5),
Radius Scale (0.01–2; >1 intentionally overlaps), Seed. Outputs: realized
instances on Geometry, points (with `radius` float attr) on Points.
UV sphere 24 seg × 12 rings = 266 verts/sphere (readback block size).

## Blender 5.2 API pitfalls (found the hard way — all apply elsewhere)
1. **FunctionNodeInputVector value lives in node prop `vector`, not the
   output socket `default_value`** — setting the socket default yields
   (0,0,0) through links (silent zero jitter).
2. **Vector Math LENGTH has TWO outputs** — a VECTOR one and the scalar on
   the VALUE-typed socket. `outputs[0]` links silently and evaluates to 0.
3. **Index of Nearest (5.2, field-based)** self-exclusion is index-based and
   *works* when evaluated over the same domain it searches (store it, don't
   assume). SampleIndex's Index field evaluated over the sample geometry —
   nearest OTHER is returned correctly.
4. **Point→mesh attribute readback**: POINT-domain attrs don't survive
   IOP→Realize→to_mesh, and `radius` is stripped by to_mesh (built-in name);
   but **PointsToVertices + to_mesh preserves custom attrs** — the cheap
   direct readback path. Generic helpers: find sockets by TYPE not name
   (Bilingual localizes display names); import doesn't run `__main__` — use
   runpy.run_path for MODE=LIB entry.

## Files
`.agents/agents/blender-agent/scripts/build_voronoi_fill.py` (builder; env V_CELL/V_JITTER/
V_FACTOR/V_SEED/V_BOX, MODE=LIB writes+ saves Library.blend),
`.agents/agents/blender-agent/scripts/dry_run_voronoi_fill.py` (headless validator: radius law,
overlap matrix, density, histogram).

## Post-mortem (2026-09-06): first LIB save silently missed the open file
The initial background `--background Library.blend` LIB run *appeared* to
verify (readback ran in the SAME process right after save_mainfile — a blind
spot: content was in memory regardless of whether the file write landed).
GUI kept running from its older in-memory state; disk + GUI both showed NO
new object. Rebuilt via MCP in the live GUI session instead
(`import bpy` is NOT preloaded in the addon exec namespace — always import
it; use forward-slash paths through the MCP JSON hop). Save + independent
separate-process readback confirmed. **Rule: post-save verification must be
a NEW blender process opening the file — never the saving process.**
