# Handdrawn Curves — three world-space layers

The current saved file uses `world_nodes.py` (`SourceWorld` and `ParentRadius`)
and `world_assembly.py` (three sources, two radius stages, world sweep and the
final inverse-host boundary). It accepts `Trunk Curve`, `Scaffold Curve` and
`Branch Curve`; each object contains any number of open splines. Editing the
sources requires no Python refresh. There is no fixed branch-slot interface.

`upgrade_world.py` is the one-time migration from the protected 708838af
template-version snapshot, not a general rebuild command for future user edits.
It stages a fresh Working candidate only. `validate_world.py` independently
checks saved candidates; `preview_world.py` renders world source/surface/host-TRS
comparisons. Both run with `--background --factory-startup --disable-autoexec`.
Current usage and evidence are in `Data/261018-PCG-Plants/experiments/handdrawn-curves-v1/README.md`.

## Historical template-slot builder

The following commands describe the previous template/8-slot version. Its code
and byte identities are preserved in `archives/template-slots-before-world-levels/`.

Builds `Data/261018-PCG-Plants/experiments/handdrawn-curves-v1/PCG-Handdrawn-Curves.blend`
plus a byte-identical `recovery/PCG-Handdrawn-Curves.blend`, a `reports/build.json`
receipt, and the in-file `PCH_Manifest.json` / `PCH_README.txt` texts.

## Build

Run from the repository root in a new background process with autoexec disabled:

```
blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python .agents/agents/blender-agent/scripts/pcg_plants/experiments/handdrawn_curves/build.py
```

The builder refuses to run outside background mode and refuses to overwrite an
existing output or recovery file. It never opens the protected source for edit:
the source and Smooth Normal reference are only read (append), and their SHA-256
values are checked before and after the build.

## Contents

- `PCH_Trunk_Source` — open 3D Bezier trunk, 4 auto-handle points, object offset.
- `PCH_Branch_Template` — shared branch template used by slots without an override.
- `PCH_Secondary_A` / `PCH_Secondary_B` — per-slot curve overrides.
- `PCH_Spare_POLY` — editable POLY curve exposed as the swap/template source.
- `PCH_Tree` — empty mesh host with the `Handdrawn Tree` Geometry Nodes modifier.

The node group `PCH_HanddrawnTree` exposes `Trunk Curve`, `Branch Curve`,
`Branch Count` (0–8), per-slot curve/parent/U/radius/tip-ratio/angle ports,
sampling and surface controls. Source curves are shown as wireframes in front
and hidden from render; edit them in Edit Mode — no refresh script is needed.

## Limitations

- Binding poses (`restParentTangents`) are computed once, at build time. They
  are stored as static data, not as runtime Python, handlers or drivers.
- Cap: eight branch slots. Parent ports may only target the trunk or an earlier
  slot; deeper hierarchies require extending the node graph.
- Branches are separate capped tubes; joints are not fused into a watertight
  mesh.
- The personal Smooth Normal group is retained as a reference only and is not
  invoked on the wood surface.
- `Use Curve Radius` is opt-in: adjust native point radii (Alt+S) first.
