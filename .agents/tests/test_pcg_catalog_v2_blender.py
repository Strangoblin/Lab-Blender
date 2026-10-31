"""Exercise actual GN menu routing and metadata with cheap labelled probes."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.agents/agents/blender-agent/scripts'))
from pcg.core.io import read_json
from pcg.core.mesh import Probe, named_attributes
from pcg.gn.graph import Graph
from pcg.gn.catalog_v2 import build_catalog
from pcg.registry.runtime_v2 import BASE, DAILY, OUTPUTS, resolve_recipe


def main():
    import bpy
    research = read_json(ROOT / BASE)
    rows, trees = [], {}
    for row in research['recipes']:
        rows.append({**row, 'input_map': {name:name for name in DAILY}})
        g = Graph('RoutingProbe' + str(row['id']),
            [(name, 'Int' if name in ('Floors', 'Units', 'Surface Seed', 'Structure Seed') else 'Float', 1) for name in DAILY],
            [(name, 'Geometry') for name in OUTPUTS], description='Independent classification label probe')
        point = g.one_point((float(row['id']), 0., 0.))
        for name in OUTPUTS: g.out(name, point)
        trees[row['id']] = g.tree
    master = build_catalog({'recipes':rows}, research, trees)
    cases = 0
    with Probe(master) as probe:
        for type_id, style_id in sorted({(r['type'], r['style']) for r in rows}):
            sample = next(r for r in research['recipes'] if (r['type'], r['style']) == (type_id,style_id))
            for requested in (-99, 0, 1, 2, 99):
                expected, fallback = resolve_recipe(rows, type_id, style_id, requested)
                params = {'Building Type':sample['type_label'], 'Style':sample['style_label'], 'Typology':requested}
                for output in ('Geometry','Resolved State'):
                    probe.route(output); probe.assign(params)
                    graph, obj = probe.evaluate()
                    mesh = bpy.data.meshes.new_from_object(obj, preserve_all_data_layers=True, depsgraph=graph)
                    try:
                        assert len(mesh.vertices) == 1 and mesh.vertices[0].co.x == expected['id'], (params,output,expected)
                        if output == 'Resolved State':
                            attrs = named_attributes(mesh)
                            for key,value in (('recipe_id',expected['id']),('requested_typology',requested),('typology',expected['typology']),('fallback',int(fallback)),('valid',1)):
                                assert attrs['pcg_catalog_' + key]['values'] == [value], (key,attrs)
                    finally: bpy.data.meshes.remove(mesh)
                    cases += 1
    print('__CATALOG_ROUTING_OK__', cases, flush=True)


if __name__ == '__main__': main()
