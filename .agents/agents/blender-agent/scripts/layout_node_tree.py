"""layout_node_tree.py — auto-layout a node group: topological layering by
link depth, barycenter ordering per row to cut link crossings.

Reusable for any group (shader or geometry). Run where bpy is live
(GUI via MCP, or headless):

    import layout_node_tree as L; L.layout_tree(bpy.data.node_groups[name])

Level 0 sits at the bottom (sources: Group Input, constants, Input nodes);
outputs land at the top-right. x_step is generous so no node needs a custom
width; only node.location is written.
"""

X_STEP = 340.0      # level pitch (wide enough for default node widths)
Y_PAD = 36.0        # gap between rows in a level
HEADER = 44.0       # node title bar
ROW = 30.0          # vertical pitch per socket row


def _rows(node):
    io = [s for s in list(node.inputs) + list(node.outputs) if s.enabled]
    return max(len(io), 1)


def _height(node):
    return HEADER + _rows(node) * ROW


def layout_tree(ng, x_step=X_STEP, y_pad=Y_PAD, sweeps=3):
    """Levels by link depth; barycenter ordering. Returns (levels, max_rows)."""
    nodes = list(ng.nodes)
    if not nodes:
        return 0, 0

    # upstream/downstream node maps
    upstream, downstream = {}, {}
    for n in nodes:
        upstream[n] = []
        downstream[n] = []
    for n in nodes:
        for inp in n.inputs:
            for ln in inp.links:
                if ln.from_node not in upstream[n]:
                    upstream[n].append(ln.from_node)
                if n not in downstream[ln.from_node]:
                    downstream[ln.from_node].append(n)

    # fixpoint levels: source = 0, else 1 + max(upstream)
    level = {n: 0 for n in nodes}
    for _ in range(len(nodes)):
        changed = False
        for n in nodes:
            if upstream[n]:
                lv = max(level[u] for u in upstream[n]) + 1
                if lv > level[n]:
                    level[n] = lv
                    changed = True
        if not changed:
            break
    max_lv = max(level.values())

    by_level = {lv: [] for lv in range(max_lv + 1)}
    for n in nodes:
        by_level[level[n]].append(n)

    def lay(row):
        y = 0.0
        for n in row:
            n.location.y = y
            y += _height(n) + y_pad
        return y

    def mean_y_of(n, nbrs):
        if not nbrs[n]:
            return n.location.y
        return sum(m.location.y for m in nbrs[n]) / len(nbrs[n])

    lay(by_level[0])  # sources keep build order
    for lv in range(1, max_lv + 1):          # first guess, bottom-up
        lay(by_level[lv])
    for _ in range(sweeps):
        for lv in range(1, max_lv + 1):      # upward sweep: order by upstream barycenter
            by_level[lv].sort(key=lambda n: mean_y_of(n, upstream))
            lay(by_level[lv])
        for lv in range(max_lv - 1, -1, -1):  # downward sweep: order by downstream barycenter
            by_level[lv].sort(key=lambda n: mean_y_of(n, downstream))
            lay(by_level[lv])

    for lv in range(max_lv + 1):
        for n in by_level[lv]:
            n.location.x = lv * x_step
    max_rows = max(lay(r) for r in by_level.values())
    return max_lv + 1, max_rows


if __name__ == "__main__":
    import sys
    import bpy  # noqa: E402

    name = sys.argv[-1] if len(sys.argv) > 1 and not sys.argv[-1].endswith(".py") \
        else next((g.name for g in bpy.data.node_groups), None)
    ng = bpy.data.node_groups[name]
    lv, rows = layout_tree(ng)
    print(f"[layout] '{name}': {len(ng.nodes)} nodes over {lv} levels, "
          f"{rows:.0f}px tall")
