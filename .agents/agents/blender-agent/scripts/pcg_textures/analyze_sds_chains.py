"""Resolve SDS graph outputs to readable channel chains.

Read-only. The extractor stores graph-output bridge nodes as ordinary nodes;
this script follows those bridges and writes one readable chain per channel.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


PROJECT = Path(r"C:\Programs\Blender\Blender Project\Lab-B")
GRAPH_DIR = PROJECT / "Data" / "261018-PCG-Textures" / "SDS-Procedural-v2" / "reports" / "graphs"
DEFAULT_CHANNELS = ("basecolor", "basecolor2", "height", "roughness", "ambientocclusion", "normal", "metallic")

BLEND_MODES = {
    0: "Copy",
    1: "Add",
    2: "Subtract",
    3: "Multiply",
    5: "Max",
    6: "Min",
    9: "Overlay",
    10: "Screen",
    11: "SoftLight",
}


def load_graph(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def scalar(value):
    if not isinstance(value, dict):
        return value
    if len(value) == 1:
        return next(iter(value.values()))
    return value


def format_params(params: dict, limit: int = 6) -> str:
    if not params:
        return ""
    parts = []
    for name, value in list(params.items())[:limit]:
        value = scalar(value)
        if isinstance(value, float):
            value = round(value, 5)
        parts.append(f"{name}={value}")
    if len(params) > limit:
        parts.append(f"... +{len(params) - limit}")
    return " ".join(parts)


def node_title(node: dict) -> str:
    kind = node.get("kind")
    instance = node.get("instance") or {}
    graph = instance.get("graph")
    title = graph or kind or "unknown"
    params = node.get("params") or {}
    if kind == "blend":
        mode = scalar(params.get("blendingmode"))
        opacity = scalar(params.get("opacitymult"))
        title = f"blend {BLEND_MODES.get(mode, mode)}"
        if opacity is not None:
            title += f" opacity={opacity}"
    elif kind == "normal":
        title = "normal"
    elif instance:
        title = f"{title} (instance)"
    return title


def node_params(node: dict) -> dict:
    instance = node.get("instance") or {}
    params = dict(instance.get("parameters") or {})
    params.update(node.get("params") or {})
    return params


def output_source(doc: dict, output_uid: str) -> str | None:
    for node in doc["nodes"]:
        if not any(item.get("uid") == output_uid for item in node.get("outputs", [])):
            continue
        for connection in node.get("connections", []):
            if connection.get("input") == "inputNodeOutput":
                return connection.get("src")
    return None


def chain_lines(doc: dict, root: str):
    by_uid = {node["uid"]: node for node in doc["nodes"]}
    seen = set()

    def walk(uid: str, depth: int, edge: str):
        node = by_uid.get(uid)
        if node is None:
            yield f"{'  ' * depth}{edge}? {uid}"
            return
        repeat = uid in seen
        seen.add(uid)
        label = f"{'*' if repeat else ''}{uid} {node_title(node)}"
        params = format_params(node_params(node))
        if params:
            label += f" | {params}"
        if edge:
            label = f"{edge} {label}"
        yield f"{'  ' * depth}{label}"
        if repeat:
            return
        for connection in node.get("connections", []):
            yield from walk(connection["src"], depth + 1, f"[{connection.get('input')}]")

    yield from walk(root, 0, "")


def build_document(path: Path, channels) -> dict:
    doc = load_graph(path)
    roots = {}
    for output in doc["outputs"]:
        if output["name"] not in channels:
            continue
        source = output_source(doc, output["uid"])
        roots[output["name"]] = {
            "bridge": output["uid"],
            "source": source,
            "lines": list(chain_lines(doc, source)) if source else [],
        }
    return {
        "source": doc.get("source"),
        "graph": doc.get("graph"),
        "nodes": len(doc.get("nodes", [])),
        "outputs": roots,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("graphs", nargs="*", help="Graph JSON names without .json")
    args = parser.parse_args()
    names = args.graphs or ["BlueBrick", "WoodSquareFloor"]
    out_dir = GRAPH_DIR / "chains"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    for name in names:
        result = build_document(GRAPH_DIR / f"{name}.json", DEFAULT_CHANNELS)
        summary[name] = result
        lines = [f"GRAPH {result['graph']} nodes={result['nodes']}", ""]
        for channel, data in result["outputs"].items():
            lines.append(f"===== {channel} bridge={data['bridge']} source={data['source']} =====")
            lines.extend(data["lines"])
            lines.append("")
        (out_dir / f"{name}.txt").write_text("\n".join(lines), encoding="utf-8")
        print(f"{name}: {len(result['outputs'])} channels -> {out_dir / (name + '.txt')}")
    (out_dir / "index.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
