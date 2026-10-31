# Macro leader random experiment

This experiment adds seven controls to the existing fitted-Bezier tree study.
The saved generator evaluates with native Geometry Nodes; Python is only used
to build the new working file and collect evidence.

| Control | Default | Meaning |
|---|---:|---|
| Macro Family | Auto | One whole-tree choice among Upright, Swept and S-Curve. |
| Macro Seed | 7 | Stable recipe-level shape draw, independent of branch and surface seeds. |
| Macro Variation | 0 | Zero bypasses the complete macro path and preserves the original geometry exactly. |
| Trunk Height Scale | 1 | Main-leader height scale, 0.65–1.5. It does not promise exact crown height. |
| Lean Limit | 25 | Maximum artistic endpoint lean in degrees, 0–35. |
| Bend Amount | 0.15 | Correlated whole-leader C/S bend amplitude, 0–0.3 of chord. |
| First Branch Height | 0.35 | Requested first-primary-branch position along the whole interpreted leader. |

The semantic leader chains are Mondstadt 0→3, Fontaine_Pine 0, Ginkgo 0→3 and
Chenyu_B 0→21. One cubic covers the complete leader and is divided by physical
arc length. The recovered root axis can continue past its leader cut as a side
tail: this tail is retained and transported from the new cut frame. It is not
projected back onto the main leader. Original SourceCurve samples and topology
stay unchanged.

With positive Macro Variation, one simplified fitted reference replaces the
original piecewise leader before the macro form is applied. This can produce a
finite transition between exact zero and a very small positive value. The
embedded fitting residuals and source-origin transition gaps describe that
approximation. Macro Variation 0 uses an exact original-path bypass, including
any existing nonzero local control and surface random settings.

Leader segments share one master shape draw. Nonleader branches keep their
existing local Control Seed/Variation and follow the final parent curves.
Surface Seed/Variation/Scale remain independent: the smooth radius factor is
evaluated at final axis arc coordinates. Source radii retain their source-arc
lookup coordinates. All nonroot axes still use the existing recursive parent
radius cap before the unit-circle sweep; no radius floor is added after it.
Smooth Normal, subdivision, old root offsets and existing debug outputs remain
available. Master Curve and Master Control Points expose the actual global
master, with four real controls; active control debugging uses this master.

First Branch Height moves existing primary/scaffold groups on the first leader
prefix only. It preserves source parents, branch counts, group order and
equal-u whorls. An endpoint-fixed monotone map has a minimum slope of 0.25;
requests outside the root-prefix capacity clamp and are exposed through
requested/effective/clamped diagnostics. Tail attachments keep their source
positions. Every child samples the final parent position, tangent and radius.

The new PCGM_<asset>_MacroLab scenes contain editable seeds 7, 19 and 53 at
Macro Variation 0.8, with local control and surface random set to zero and fixed
65/32 preview sampling. Cameras include the evaluated tree and label bounds.
The original Live objects keep Macro Variation 0 and all their saved inputs,
including Mondstadt's 6/8 sampling. The ranges are artistic, not measured tree
population distributions. Separate capped tube junctions and crown topology
are inherited from the experiment.

`helpers.py` compiles the read-only source reference. `nodes.py` builds named
native stages. `build.py` stages only
`working/PCG-Macro-Random-Working.blend` and an exclusive build receipt under
`reports/macro-handdrawn-v1/`. It requires an exact accepted-source SHA and
checks coordinate/topology identities for all 60 original meshes at Macro 0.
`validate.py` and `preview.py` are independent read-only review tools. A build
receipt does not replace independent saved-file QA or actual visual inspection.
