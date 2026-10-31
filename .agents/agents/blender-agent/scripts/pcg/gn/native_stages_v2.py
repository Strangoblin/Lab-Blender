"""Recipe-independent native frontier extraction and clean domain transport.

The caller supplies accepted source captures, explicit selected node sets and
semantic socket names. No business generator, asset discovery or parameter
rules live here. Source RNA and mixed multi-input order remain extract.py's
responsibility; this layer supplies auditable typed cuts and dependencies.
"""
from collections import defaultdict

from pcg.gn.extract import InputCut, OutputCut, SocketRef, extract_stage
from pcg.gn.graph import Graph


def ops(tree):
    graph = Graph.__new__(Graph)
    graph.tree, graph.count = tree, len(tree.nodes)
    graph.input = next(node for node in tree.nodes if node.type == 'GROUP_INPUT')
    graph.output = next(node for node in tree.nodes if node.type == 'GROUP_OUTPUT')
    return graph


def interface(tree, name, direction, socket_type, default=None):
    socket_type = socket_type if socket_type.startswith('NodeSocket') else 'NodeSocket'+socket_type
    existing = [item for item in tree.interface.items_tree if item.item_type == 'SOCKET'
                and item.in_out == direction and item.name == name]
    if existing:
        if existing[0].socket_type != socket_type:
            raise ValueError('Conflicting socket type for '+name)
        return existing[0]
    item = tree.interface.new_socket(name=name, in_out=direction, socket_type=socket_type)
    if direction == 'INPUT' and socket_type in ('NodeSocketFloat','NodeSocketInt','NodeSocketBool','NodeSocketVector'):
        item.force_non_field = True
    if default is not None:
        item.default_value = default
    return item


def remove_interface(tree, name, direction):
    for item in list(tree.interface.items_tree):
        if item.item_type == 'SOCKET' and item.in_out == direction and item.name == name:
            tree.interface.remove(item)


def ref(source, index, direction='OUTPUT', socket=0):
    return SocketRef(source.nodes[index].name, direction, socket)


class NativePlan:
    def __init__(self, source, capture, address_plan, *, ports, public_names=None):
        graph = capture['graph']
        self.nodes, self.links = graph['nodes'], graph['links']
        if len(source.nodes) != len(self.nodes) or len(source.links) != len(self.links):
            raise ValueError('Accepted source graph size changed')
        for original, expected in zip(source.nodes, self.nodes):
            if original.name != expected['name'] or original.bl_idname != expected['bl_idname']:
                raise ValueError('Accepted source node address changed')
        self.selected = {name: set(value['selected_nodes']) for name,value in
                         address_plan['partition']['proposed_stages'].items()}
        self.ports = dict(ports)
        self.public_names = dict(public_names or {})
        self.lines = set(address_plan['partition']['source_mesh_lines'])
        self.domains = address_plan['partition']['domains']
        self.domain_ids, self.aliases = {}, {}
        for domain in self.domains:
            self.domain_ids[domain['canonical_source']] = domain['id']
            for index in domain['source_aliases']:
                self.aliases[index] = domain['canonical_source']

    def input_name(self, source, index, socket):
        if index == 0:
            original = source.nodes[0].outputs[socket].name
            return self.public_names.get(original, original)
        if (index,socket) in self.ports:
            return self.ports[index,socket]
        if index in self.lines and socket == 0:
            return f'Anchor {index:05d}'
        raise ValueError(f'Undeclared frontier address {index}/{socket}')


def extract_configured_stage(source, plan, stage, name, outputs, *, dependencies=True):
    selected = plan.selected[stage]
    incoming = defaultdict(list)
    for edge in plan.links:
        if edge['to']['node'] in selected and edge['from']['node'] not in selected:
            incoming[edge['from']['node'],edge['from']['socket']].append(edge['to'])
    inputs = []
    for (index,socket),targets in sorted(incoming.items()):
        original = source.nodes[index].outputs[socket]
        inputs.append(InputCut(plan.input_name(source,index,socket),original.bl_idname,
                              ref(source,index,socket=socket),
                              tuple(ref(source,target['node'],'INPUT',target['socket']) for target in targets),
                              non_field=original.type != 'GEOMETRY'))
    dependency_targets, pointers, socket_types = defaultdict(list), {}, {}
    if dependencies:
        for index in sorted(selected):
            node = source.nodes[index]
            for socket in node.inputs:
                if socket.enabled and not socket.is_unavailable and not socket.is_linked and socket.type in ('OBJECT','MATERIAL'):
                    value = socket.default_value
                    if value is None:
                        continue
                    label = ('Object: ' if socket.type == 'OBJECT' else 'Material: ') + value.name
                    dependency_targets[label].append(SocketRef(node.name,'INPUT',socket.identifier))
                    pointers[label], socket_types[label] = value, socket.bl_idname
        for label,targets in sorted(dependency_targets.items()):
            inputs.append(InputCut(label,socket_types[label],None,tuple(targets),default=pointers[label]))
    wanted = dict(outputs)
    frontier = {(edge['from']['node'],edge['from']['socket']) for edge in plan.links
                if edge['from']['node'] in selected and edge['to']['node'] not in selected}
    for address in sorted(frontier-set(wanted)):
        wanted[address] = f'Audit {address[0]:05d}.{address[1]}'
    output_cuts = [OutputCut(label,source.nodes[index].outputs[socket].bl_idname,
                            ref(source,index,socket=socket))
                   for (index,socket),label in sorted(wanted.items())]
    result = extract_stage(source,name,{source.nodes[index].name for index in selected},inputs,output_cuts)
    retired = [label for label in wanted.values() if label.startswith('Audit ')]
    for label in retired:
        remove_interface(result.tree,label,'OUTPUT')
    result.boundaries['retired_outputs'] = retired
    result.boundaries['dependencies'] = {label: {'socket_type':socket_types[label], 'id_name':value.name}
                                          for label,value in sorted(pointers.items())}
    return result, pointers


def forward_spec(result, source, spec):
    graph = ops(result.tree)
    for index,label in spec.items():
        kind = source.nodes[index].outputs[0].bl_idname
        interface(result.tree,label,'INPUT',kind)
        interface(result.tree,label,'OUTPUT',kind)
        graph.out(label,graph.input.outputs[label])


def pack_domains(result, source, plan, tag, *, spec):
    graph = ops(result.tree)
    domains = []
    for domain in plan.domains:
        index = domain['canonical_source']
        original = result.tree.nodes[plan.nodes[index]['name']].outputs[0]
        domains.append(graph.store(original,tag,'INT',domain['id'],label=f'Installation domain {domain["id"]:02d}'))
        remove_interface(result.tree,f'Domain {domain["id"]:02d}','OUTPUT')
    interface(result.tree,'Installation Domains','OUTPUT','Geometry')
    graph.out('Installation Domains',graph.join(*domains,label=f'{len(domains)} clean deterministic installation domains'))
    forward_spec(result,source,spec)
    result.tree['pcg_core_descriptor_schema'] = tag
    result.tree['pcg_core_domain_count'] = len(domains)


def decode_domains(result, plan, tag):
    graph = ops(result.tree)
    interface(result.tree,'Installation Domains','INPUT','Geometry')
    decoded = {}
    field,_ = graph.named(tag,'INT')
    for item in list(result.tree.interface.items_tree):
        if item.item_type != 'SOCKET' or item.in_out != 'INPUT' or not item.name.startswith('Anchor '):
            continue
        index = int(item.name.split()[1])
        domain_id = plan.domain_ids[plan.aliases[index]]
        if domain_id not in decoded:
            separate = graph.node('GeometryNodeSeparateGeometry',f'Domain {domain_id:02d}: separate before local Index',domain='POINT')
            graph.put(separate.inputs['Geometry'],graph.input.outputs['Installation Domains'])
            graph.put(separate.inputs['Selection'],graph.compare('EQUAL',field,domain_id))
            clean = graph.node('GeometryNodeRemoveAttribute',f'Domain {domain_id:02d}: remove transport tag')
            graph.put(clean.inputs['Geometry'],separate.outputs['Selection'])
            clean.inputs['Name'].default_value = tag
            decoded[domain_id] = clean.outputs['Geometry']
        for edge in list(graph.input.outputs[item.name].links):
            target = edge.to_socket
            if target.is_multi_input:
                raise ValueError('Domain cut cannot directly feed multi-input aggregation')
            result.tree.links.remove(edge)
            graph.put(target,decoded[domain_id])
        remove_interface(result.tree,item.name,'INPUT')
    result.boundaries['decoded_domains'] = sorted(decoded)


def declared_sockets(tree, direction):
    return [item for item in tree.interface.items_tree
            if item.item_type == 'SOCKET' and item.in_out == direction]
