---
name: design-decisions
description: Chronological log of architectural and design decisions made in this project
type: log
tags: [decisions, changelog, architecture]
last_updated: 2026-09-06
source: initial-seed
---

# Design Decisions Log

## 2026-09-06 — Dense Voronoi Fill: Shipped (jittered-lattice cell centers + nearest-center/2 radius)
- **Decision**: Implemented and committed the Voronoi-cell approach (see entry below) as node group `Dense Voronoi Fill` on object `Voronoi Fill Container` in `Library.blend` (new object + group, existing shader groups untouched). One Index-of-Nearest pass, no iteration. Verified: 350 spheres @ cell 0.4/jitter 0.3, r ∈ [0.080, 0.217], ratio 2.7:1, zero overlaps, density 0.203; radius law err 0.000000 vs numpy recompute across seeds 1/7/13/42 (also jitter 0.45 / cell 0.6 / rscale 0.85 limit: 90 pts, ratio 11.2:1, still clean).
- **Design**: per-cell one sphere, center = jittered lattice site (jittered-lattice Worley — enumerable, exactly N unique centers); r_i = min_j|c_i−c_j|/2 clamped to wall distance, ×Radius Scale ⇒ r_i+r_j ≤ |c_i−c_j| for all pairs: overlap-free by construction (equality only at mutual-nearest tangency). Jitter opens r range: r_max/r_min ≈ (1+2j)/(1−2j) → ~4:1 at j=0.3.
- **Two builder bugs found & fixed (both are general 5.2 API traps)**:
  1. FunctionNodeInputVector stores its constant in node property `vector`, NOT the output socket `default_value` — socket default is only an unlinked fallback; jitter silently became zero.
  2. Vector Math LENGTH has two outputs (Vector + Value); `outputs[0]` (Vector) linked into a Math VALUE input silently evaluates to 0 — must link the VALUE-typed socket.
- **Next/known limit**: density 0.20 ≪ 0.64 close packing — cell radius ≤ s/2 is conservative (max inscribed-in-lattice-sphere). Ratio grows with jitter; jitter < 0.5 keeps radius ≥ 0.

## 2026-09-06 — Dense Fill: Abandon Repeat-Zone Relaxation; Pivot to Voronoi
- **Decision**: Drop the "Dense Fill Relax" route (Repeat Zone + Index of Nearest Jacobi relaxation + overlap deletion) for variable-size dense sphere packing. Scratch scripts removed (`build_dense_pack.py`, `dry_run_dense_pack.py`, `np_sim.py`, lattice probes). Nothing was written to `Library.blend`.
- **Rationale**: Numerical sweeps (numpy mirror of the exact GN graph + algorithm variants: K soft-repulsion, K-cooling, Lubachevsky–Stillinger growth, search dithering) all failed to converge to a clean pack — every variant plateaued with 300–4000 residual overlapping pairs, uncontrolled deletion (28–70%), density far below close-packing. Two root pathologies:
  1. **Nearest-only force = zero force at contact**: neighbors at exact tangent (gap 0) transmit no motion, so cages freeze and freed volume from deletions is never re-explored.
  2. **Hidden-overlap blindness of nearest-only deletion**: on an exact-tie lattice, Index of Nearest picks a deterministic lowest-index neighbor; if that neighbor is non-overlapping, an overlapping partner at equal distance is never flagged — pairs survive every saturation pass.
  Also cost/complexity too high for a library node group; unstable across seeds.
- **Next**: Voronoi-based framing — use Voronoi cells (texture or jittered-lattice cell centers) to delimit point subsets; derive sphere center + radius per subset from its points (center = cell feature point / centroid; radius from cell metric e.g. F1/F2 or nearest-center distance). Key advantage: spheres inscribed in disjoint convex Voronoi cells are overlap-free BY CONSTRUCTION — no iteration needed.
- **Transferable lesson (applies to any nested-instancing route)**: instancing a mesh whose local geometry is anchored at `bbox_min` adds that anchor again per nesting level — 3 levels of lines started at `3×bbox_min`. Anchor nested geometry at the origin; translate once after Realize.

## 2026-08-22 — GitHub Remote Integration
- **Decision**: Merge `github.com/Strangoblin/Lab-B` (macOS-side work: `Data/` blend experiments, `.mcp.json`, `.gitignore`) into local repo via `git merge origin/main --allow-unrelated-histories`; local `master` pushes to remote `main`
- **Rationale**: Two independent histories carried complementary content — remote held Data/ files, local held the full `.claude/` system and `Library.blend`; merging preserves both
- **Conflict resolution**: `.claude/settings.json` — keep local Windows config as base, absorbed remote generic rules only (`WebSearch`, `WebFetch(domain:github.com)`, `Bash(nc 127.0.0.1 9876)`); dropped macOS-specific entries (`/Users/xiaokangji`, `brew`, `mdfind`)
- **Note**: GitHub unreachable without proxy; git config `http(s).proxy = http://127.0.0.1:7890` required

## 2026-07-25 — CLI Bridge for Blender MCP
- **Decision**: Use direct TCP socket (`localhost:9876`) null-byte-delimited protocol for Blender communication in scripts, rather than relying solely on the VS Code MCP extension
- **Rationale**: The direct protocol is simpler for scripts, doesn't require the VS Code extension to be active, and works in background/headless mode
- **Alternatives considered**: ahujasid/blender-mcp PyPI package (community), but it uses a different protocol incompatible with the official addon

## 2026-07-25 — Official Blender MCP Server
- **Decision**: Install the official `blender-mcp` from `projects.blender.org/lab/blender_mcp.git` into Blender 5.2's Python, replacing the community `uvx blender-mcp` in VS Code settings
- **Rationale**: Same repository as the addon (`lab_blender_org/mcp`), protocol is naturally compatible
- **Alternatives considered**: Community PyPI package — incompatible protocol, not maintained by Blender Foundation

## 2026-07-25 — Node Group Porting Strategy
- **Decision**: Port shader node groups from Zelda source file incrementally, starting with `NormalCompressor` → `Style Normal Binary`
- **Rationale**: Incremental porting allows validation and renaming to fit the library naming convention
- **Next**: Port remaining groups (`Style Diffuse`, `Style Normal`, `Style Specular`)

## 2026-07-25 — .claude Closed Loop Architecture
- **Decision**: Adopt Hermes Agent-inspired memory-agent-platform-skill-script-memory loop for Claude Code
- **Rationale**: Ensures knowledge compounds across sessions; prevents re-discovery of known facts
- **Implementation**: `.claude/CLAUDE.md` + `MEMORY.md` + `memory/*.md` + `agents/` + `skills/` + `scripts/` + `settings.json` hooks
