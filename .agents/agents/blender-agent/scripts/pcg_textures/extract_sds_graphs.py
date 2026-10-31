"""Extract Substance Designer graph structure (top level + library dependencies).

Read-only. Writes JSON mirrors of the parsed graphs so the Blender rebuild can
follow the real node topology instead of guessing from baked maps.
"""
from __future__ import annotations
import json
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

SDS = Path(r"C:\Programs\Adobe\SDS")
LIB = Path(r"C:\Programs\Adobe\Adobe Substance 3D Designer\resources\packages")
OUT = Path(r"C:\Programs\Blender\Blender Project\Lab-B\Data\261018-PCG-Textures\SDS-Restoration-v1\reports\graphs")
OUT.mkdir(parents=True, exist_ok=True)


def vof(e):
    return None if e is None else e.attrib.get("v")


def pval(e):
    txt = e.attrib.get("v", (e.text or "").strip())
    tag = e.tag
    if tag == "constantValueBool":
        return txt in ("1", "true", "True")
    if tag.startswith("constantValueInt"):
        try:
            return int(float(txt))
        except Exception:
            return txt
    if tag.startswith("constantValueFloat"):
        try:
            return float(txt)
        except Exception:
            return txt
    return txt


def parse_params(container):
    params = {}
    if container is None:
        return params
    for p in container.findall("parameter"):
        name = vof(p.find("name"))
        pv = p.find("paramValue")
        rel = vof(p.find("relativeTo"))
        if pv is None:
            params[name] = None
            continue
        value = {c.tag: pval(c) for c in pv} if len(pv) else {pv.tag: pval(pv)}
        params[name] = value if rel in (None, "0") else {"value": value, "relativeTo": rel}
    return params


def parse_graph(path: Path, graph_name: str | None = None):
    root = ET.parse(path).getroot()
    graphs = root.findall("content/graph")
    if graph_name:
        cands = [g for g in graphs if vof(g.find("identifier")) == graph_name]
        if not cands:
            cands = [g for g in graphs if graph_name.lower() in (vof(g.find("identifier")) or "").lower()]
        if not cands:
            raise KeyError(f"graph {graph_name!r} not in {path.name}: {[vof(g.find('identifier')) for g in graphs]}")
        g = cands[0]
    else:
        g = graphs[0]

    deps = {}
    for d in root.findall("dependencies/dependency"):
        filename = vof(d.find("filename")) or ""
        deps[vof(d.find("uid"))] = {
            "filename": filename,
            "name": filename.split("://")[-1],
            "type": vof(d.find("type")),
        }

    nodes = []
    for cn in g.find("compNodes"):
        uid = vof(cn.find("uid"))
        impl = cn.find("compImplementation")
        kind = None
        params = {}
        instance = None
        if impl is not None:
            cf = impl.find("compFilter")
            if cf is not None:
                kind = vof(cf.find("filter"))
                params = parse_params(cf.find("parameters"))
            ci = impl.find("compInstance")
            if ci is not None:
                kind = "INSTANCE"
                path_v = vof(ci.find("path"))
                instance = {
                    "path": path_v,
                    "graph": path_v.split("/")[-1].split("?")[0] if path_v else None,
                    "dependency": (re.search(r"dependency=(\d+)", path_v or "") or [None, None])[1],
                    "parameters": parse_params(ci.find("parameters")),
                    "outputs": [
                        {"uid": vof(ob.find("uid")), "identifier": vof(ob.find("identifier"))}
                        for ob in ci.findall("outputBridgings/outputBridging")
                    ],
                    "inputs": [
                        {"identifier": vof(ib.find("identifier")), "uid": vof(ib.find("uid"))}
                        for ib in ci.findall("inputBridgings/inputBridging")
                    ],
                }
        outputs = [
            {"uid": vof(o.find("uid")), "components": vof(o.find("comptype"))}
            for o in cn.findall("compOutputs/compOutput")
        ]
        for o in cn.findall("compImplementation/compOutputBridge/output"):
            outputs.append({"uid": o.attrib.get("v"), "components": None, "bridge": True})
        connections = [
            {
                "input": vof(c.find("identifier")),
                "src": vof(c.find("connRef")),
                "srcOut": vof(c.find("connRefOutput")),
            }
            for c in cn.findall("connections/connection")
        ]
        nodes.append({
            "uid": uid,
            "kind": kind,
            "label": vof(cn.find("attributes/label")) or "",
            "position": vof(cn.find("GUILayout/gpos")),
            "params": params,
            "instance": instance,
            "outputs": outputs,
            "connections": connections,
        })

    outs = []
    for o in g.findall("graphOutputs/graphoutput"):
        outs.append({
            "name": vof(o.find("identifier")),
            "uid": vof(o.find("uid")),
            "label": vof(o.find("attributes/label")),
            "group": vof(o.find("group")),
            "usages": [vof(u.find("name")) for u in o.findall("usages/usage")],
        })
    inputs = []
    for i in g.findall("graphInputs/graphinput"):
        inputs.append({
            "name": vof(i.find("identifier")),
            "uid": vof(i.find("uid")),
            "label": vof(i.find("attributes/label")),
        })
    return {
        "source": str(path),
        "graph": vof(g.find("identifier")),
        "type": vof(g.find("graphtype")),
        "dependencies": deps,
        "inputs": inputs,
        "outputs": outs,
        "nodes": nodes,
    }


def summarize(doc):
    kinds = Counter(n["kind"] for n in doc["nodes"])
    return {
        "graph": doc["graph"],
        "nodes": len(doc["nodes"]),
        "types": dict(sorted(kinds.items(), key=lambda kv: -kv[1])),
        "outputs": [o["name"] for o in doc["outputs"]],
        "dependencies": len(doc["dependencies"]),
    }


TOP = [
    ("Fur", SDS / "Fur" / "Fur.sbs"),
    ("BlanksInRow", SDS / "BlanksInRow" / "BlanksInRow.sbs"),
    ("WoodSquareFloor", SDS / "WoodSquareFloor" / "WoodSquareFloor.sbs"),
    ("BlueBrick", SDS / "BlueBrick" / "BlueBrick.sbs"),
]

# Cache of library docs by (filename, graph)
cache = {}
manifest = {"library_root": str(LIB), "materials": {}, "library_graphs": {}}


def load_dep(dep_uid, dep_name, graph_name, top_doc):
    key = (dep_name, graph_name)
    if key in cache:
        return cache[key]
    path = LIB / dep_name
    if not path.is_file():
        raise FileNotFoundError(path)
    doc = parse_graph(path, graph_name)
    cache[key] = doc
    summary = summarize(doc)
    manifest["library_graphs"][f"{dep_name}::{doc['graph']}"] = summary
    # recurse into this graph's instances
    for n in doc["nodes"]:
        inst = n["instance"]
        if not inst:
            continue
        sub_uid = inst["dependency"]
        sub = doc["dependencies"].get(sub_uid)
        if sub:
            load_dep(sub_uid, sub["name"], inst["graph"], doc)
    return doc


for name, path in TOP:
    doc = parse_graph(path)
    manifest["materials"][name] = summarize(doc)
    (OUT / f"{name}.json").write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    for n in doc["nodes"]:
        inst = n["instance"]
        if not inst:
            continue
        dep_uid = inst["dependency"]
        dep = doc["dependencies"].get(dep_uid)
        if dep:
            try:
                load_dep(dep_uid, dep["name"], inst["graph"], doc)
            except Exception as exc:
                print("DEP_FAIL", name, dep["name"], inst["graph"], exc)

for key, doc in cache.items():
    fname = f"{key[0]}__{doc['graph']}.json".replace("/", "_")
    (OUT / fname).write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")

(OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(manifest["materials"], ensure_ascii=False, indent=2))
print("LIBRARY_GRAPHS", len(manifest["library_graphs"]))
for k, v in sorted(manifest["library_graphs"].items(), key=lambda kv: -kv[1]["nodes"])[:15]:
    print(f"  {k}: {v['nodes']} nodes")