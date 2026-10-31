"""Deliberately contrasting correct and incorrect native field contexts."""

from .graph import Graph


PROBE_GROUP = "PCG_Core_Contract_Probe_v1"


def build_contract_probe():
    graph = Graph(
        PROBE_GROUP,
        [("Geometry", "Geometry"), ("State", "Geometry"),
         ("Constant Float", "Float", 2.25), ("Field Float", "Float", 1.5)],
        [("Geometry", "Geometry"), ("Sampled Width", "Float")],
        description=("Laboratory field-context probe; two expected failure cases "
                     "are reported as zero, not silently treated as valid state."),
    )
    for socket in graph.tree.interface.items_tree:
        if socket.item_type == "SOCKET" and socket.in_out == "INPUT" and socket.name == "Field Float":
            socket.force_non_field = False
            socket.description = "Explicit field socket; evaluated on target POINT domain."
    width, exists = graph.named("pcg_core_requested_width", "FLOAT")
    correct = graph.sample(graph.input.outputs["State"], width, "FLOAT", index=0,
                           label="Correct: source State / POINT / index 0")
    incorrect = graph.sample(graph.input.outputs["State"], width, "FLOAT", index=0,
                             domain="FACE", label="Expected failure: State has no FACE domain")
    geometry = graph.input.outputs["Geometry"]
    for name, kind, value in (
        ("pcg_core_probe_width_sampled", "FLOAT", correct),
        ("pcg_core_probe_width_implicit", "FLOAT", width),
        ("pcg_core_probe_width_wrong_domain", "FLOAT", incorrect),
        ("pcg_core_probe_width_exists", "BOOLEAN", exists),
        ("pcg_core_probe_constant", "FLOAT", graph.input.outputs["Constant Float"]),
        ("pcg_core_probe_field", "FLOAT", graph.input.outputs["Field Float"]),
    ):
        geometry = graph.store(geometry, name, kind, value)
    graph.out("Geometry", geometry)
    graph.out("Sampled Width", correct)
    graph.tree["pcg_core_probe_scope"] = "POINT State explicit index0; absent-target and wrong-FACE failures"
    return graph.tree
