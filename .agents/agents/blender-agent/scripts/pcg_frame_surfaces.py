"""Conforming, native-GN facade replacement for the orthogonal frame grammar.

Every exposed rectangular carrier face is replaced by one planar Fill Curve
surface with actual opening loops.  Its four outside corners are unchanged;
native curve triangulation therefore avoids T junctions at roof/carrier edges.
Recess sides and sealed glass/door caps close each opening.  Surface assemblies
are installed on independent semantic hosts; only the body is welded.
"""
import json
import math

import bpy

import expand_building_pcg as ex
import pcg_structure_core as core
import pcg_lowrise_profiles as low
import pcg_lowrise_variation as old_surface


SCHEMA = 2
COEFFICIENTS = ('xw', 'xt', 'yd', 'yt', 'zmain', 'zwing', 'zpodium', 'zfixed', 'zroof')
FAMILIES = dict(old_surface.FAMILY_KEYS, Common_Curtain=(
    'Common_Curtain_Grid', 'Common_Curtain_Horizontal', 'Common_Curtain_Vertical'))
FAMILY_IDS = dict(core.FAMILY_IDS)
WINDOW_FAMILIES = ('BR_SashWindow', 'BR_StoneCasement', 'EA_MachiyaLattice',
                   'EA_SlidingWindow', 'BR_SashWindow', 'Common_Curtain',
                   'EA_SlidingWindow', 'BR_SashWindow')
ENTRY_FAMILIES = ('BR_PanelEntrance', 'BR_CottageEntrance', 'EA_LatticeEntrance',
                  'EA_SlidingEntrance', 'Common_GlazedEntrance',
                  'Common_GlazedEntrance', 'EA_SlidingEntrance', 'BR_PanelEntrance')
FAMILY_IDS['Common_GlazedEntrance'] = 15


def _named(g, name, kind='INT'):
    n = g.node('GeometryNodeInputNamedAttribute', 'Read ' + name, data_type=kind)
    g.put(n, 'Name', name)
    return n.outputs['Attribute']


def _store(g, geometry, name, value, kind='INT', domain='POINT'):
    return core.store(g, geometry, name, value, kind, domain)


def _coordinate(g, p, coefficients):
    c = tuple(coefficients)
    if len(c) != 9:
        raise ValueError('Expected nine semantic coordinate coefficients')
    def total(terms):
        out = 0.
        for factor, value in terms:
            if factor:
                out = ex.add(g, out, ex.mul(g, factor, value))
        return out
    x = total(((c[0], p['width']), (c[1], p['tx'])))
    y = total(((c[2], p['depth']), (c[3], p['ty'])))
    levels = total(((c[4], p['floors']), (c[5], p['wing_floors']),
                    (c[6], p['podium_floors']), (c[7], 1.)))
    z = ex.add(g, ex.mul(g, levels, p['fh']), ex.mul(g, c[8], p['rise']))
    return x, y, z


def _source_object(collection, key, vertices, edges=(), faces=(), attrs=None):
    name = 'PCGF_Surface_' + key
    obj = bpy.data.objects.get(name)
    if obj is not None:
        if obj.get('pcgf_surface_template_schema') != SCHEMA:
            raise ValueError('Refusing to reuse unrelated object ' + name)
        return obj
    mesh = bpy.data.meshes.new(name + '_Mesh')
    mesh.from_pydata(vertices, edges, faces)
    for key, (kind, domain, values) in (attrs or {}).items():
        attr = mesh.attributes.new(key, kind, domain)
        attr.data.foreach_set('value', values)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.hide_render = True
    obj.hide_set(True)
    obj['pcgf_surface_template_schema'] = SCHEMA
    return obj


def _templates(collection):
    outline = _source_object(collection, 'RectangleCurve',
        [(-.5, 0, 0), (.5, 0, 0), (.5, 1, 0), (-.5, 1, 0)],
        [(0, 1), (1, 2), (2, 3), (3, 0)])
    vertices = [(x, layer, z) for layer in (0., 1., 2.)
                for x, z in ((-.5, 0), (.5, 0), (.5, 1), (-.5, 1))]
    faces = [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    faces += [(i + 4, (i + 1) % 4 + 4, (i + 1) % 4 + 8, i + 8) for i in range(4)]
    faces += [(8, 9, 10, 11)]
    opening = _source_object(collection, 'SealedOpening', vertices, faces=faces,
        attrs={'pcgf_opening_layer': ('INT', 'POINT', [i // 4 for i in range(12)]),
               'pcgv_material_role': ('INT', 'FACE', [2] * 8 + [5])})
    return dict(outline=outline, opening=opening)


def _curve(g, geometry, label):
    n = g.node('GeometryNodeMeshToCurve', label)
    g.put(n, 'Mesh', geometry)
    return n.outputs['Curve']


def _delete(g, geometry, selection, domain='POINT', label='Remove incompatible points'):
    n = g.node('GeometryNodeDeleteGeometry', label, domain=domain)
    g.put(n, 'Geometry', geometry)
    g.put(n, 'Selection', selection)
    return n.outputs['Geometry']


def _selection(g, geometry, selection, label):
    return _delete(g, geometry, g.boolean('NOT', selection), label=label)


def _world(g, geometry, center, angle, flat=False, label='Local facade coordinates'):
    return ex.transform(g, geometry, center,
                        rotation=(math.pi / 2 if flat else 0., 0., angle), label=label)


def _opening_body(g, template, width, height, projection, door, palette):
    geo = ex.source(g, template)
    xyz = g.split(g.node('GeometryNodeInputPosition', 'Opening local coordinates').outputs['Position'])
    layer = _named(g, 'pcgf_opening_layer')
    front = g.math('GREATER_THAN', layer, .5)
    bay = g.math('GREATER_THAN', projection, .01)
    taper = g.switch('FLOAT', g.boolean('AND', front, bay), 1., .84)
    y = core.choose(g, [0., ex.neg(g, projection), ex.add(g, ex.neg(g, projection), .235)],
                    layer, kind='FLOAT', label='Opening facade/recess plane')
    pos = g.node('GeometryNodeSetPosition', 'True sealed wall opening')
    g.put(pos, 'Geometry', geo)
    g.put(pos, 'Position', g.vector(ex.mul(g, ex.mul(g, xyz['X'], width), taper),
                                  y, ex.mul(g, xyz['Z'], height)))
    geo = g.material(pos.outputs['Geometry'], palette['trim'], 'Fixed opening reveal material')
    cap = g.node('GeometryNodeSetMaterial', 'Required door or glazing closing face')
    g.put(cap, 'Geometry', geo)
    g.put(cap, 'Selection', g.math('COMPARE', _named(g, 'pcgv_material_role'), 5))
    # The mandatory standardized entrance supplies its real opaque door leaf.
    # A full-height opaque cap would wrongly back its overlight / side lights
    # and glazed lobby leaves. Glass keeps this exterior-only body closed.
    g.put(cap, 'Material', palette['glass'])
    geo = cap.outputs['Geometry']
    return _store(g, geo, 'host_role', 2 if door else 1, domain='FACE')


def _glazed_entry(collection, palette):
    """Original ordinary common lobby door, not an office window cassette."""
    from building_detail_assets import MeshBuilder
    key = 'PCGF_CommonGlazedEntrance'
    obj = bpy.data.objects.get(key)
    if obj is not None:
        return obj
    mats = [palette[k] for k in ('wall', 'roof', 'trim', 'wood', 'metal', 'glass', 'door', 'base')]
    m = MeshBuilder(mats)
    w, h = 2.1, 2.8
    m.box((0, .18, h / 2), (w, .03, h), 5)
    for x in (-w / 2, 0., w / 2):
        m.box((x, -.04, h / 2), (.075, .16, h), 4)
    for z in (0., h):
        m.box((0, -.04, z), (w + .075, .16, .075), 4)
    for x in (-.105, .105):
        m.box((x, -.145, 1.14), (.04, .065, .35), 4)
    obj = m.object(key, collection, mats)
    attr = obj.data.attributes.new('pcgv_material_role', 'INT', 'FACE')
    for datum, face in zip(attr.data, obj.data.polygons):
        datum.value = face.material_index
    obj.hide_render = True; obj.hide_set(True)
    obj['pcg_part_dimensions'] = json.dumps([w, .36, h])
    obj['pcgf_surface_template_schema'] = SCHEMA
    obj['pcg_part_key'] = 'Common_GlazedEntrance'
    obj['pcg_source_policy'] = 'Original generalized two-leaf common lobby entrance; no downloaded mesh'
    return obj


class Parts:
    def __init__(self, g, typ, standard, collection, palette):
        self.g, self.typ = g, typ
        self.assets = standard.get('assets', standard)
        self.categories, self.sources = {}, {}
        self.collection, self.palette = collection, palette

    def library(self, family):
        if family in self.sources:
            return self.sources[family]
        keys = FAMILIES.get(family)
        objects = ([_glazed_entry(self.collection, self.palette)] if family == 'Common_GlazedEntrance'
                   else [self.assets[key] for key in keys])
        g = self.g
        category = core.surface_category(g, self.typ, FAMILY_IDS[family], len(objects))
        library = g.node('GeometryNodeGeometryToInstance', family + ' compatible variants')
        dims = low._asset_dimensions(objects[0])
        for index, obj in reversed(list(enumerate(objects))):
            geo = ex.source(g, obj)
            geo = _store(g, geo, 'pcg_variant_id', index, domain='FACE')
            geo = _store(g, geo, 'pcg_channel_id', FAMILY_IDS[family], domain='FACE')
            g.put(library, 'Geometry', geo)
        self.sources[family] = (library.outputs['Instances'], category, dims)
        return self.sources[family]

    def install(self, family, points, width, height, angle, projection=0., freeze=False):
        g = self.g
        source, category, dims = self.library(family)
        if freeze:
            # Instance Index otherwise uses Blender's implicit Index field,
            # even when its unlinked default is zero. Essential assemblies
            # must use an explicit constant to keep one published member.
            category = g.node('FunctionNodeInputInt',
                family + ' fixed essential member', integer=0).outputs[0]
        # The selected standardized assembly always keeps its nominal host plane.
        source = ex.transform(g, source, (0., ex.neg(g, projection), 0.), label='Structural opening projection')
        n = g.node('GeometryNodeInstanceOnPoints', family + ' on independent hosts')
        g.put(n, 'Points', points); g.put(n, 'Instance', source)
        g.put(n, 'Pick Instance', True); g.put(n, 'Instance Index', category)
        g.put(n, 'Rotation', g.vector(0., 0., angle))
        g.put(n, 'Scale', g.vector(g.math('DIVIDE', width, dims[0]), 1.,
                                 g.math('DIVIDE', height, dims[2])))
        geo = ex.realize(g, n.outputs['Instances'])
        return _store(g, geo, 'pcg_host_id', _named(g, 'host_id'), domain='FACE')


def _host(g, points, typ, segment, width, height, angle, role, family, projection=0., access=-1):
    sid = segment.get('facade_segment_id', segment['id'])
    # A separately validated integer segment address is not an evaluated Index.
    code = segment['_host_code']
    floor, slot = _named(g, 'floor_id'), _named(g, 'declared_slot')
    identity = ex.add(g, code * 16384, ex.add(g, ex.mul(g, floor, 128.), slot))
    dwelling = g.math('FLOOR', ex.mul(g, slot, .5)) if typ in (0, 7) else slot
    local_slot = g.math('MODULO', slot, 2.) if typ in (0, 7) else slot
    values = dict(schema_version=SCHEMA, host_id=identity, pcg_host_id=identity,
                  pcg_anchor_id=identity, host_role=role, unit_id=dwelling, floor_id=floor,
                  facade_id=sid, facade_segment_id=sid, semantic_slot=local_slot,
                  mass_id=segment.get('mass_id', 0), arm_id=segment.get('arm_id', 0),
                  typology_id=typ, level_segment_id=segment.get('level_segment_id', sid),
                  roof_patch_id=-1, roof_plane_id=-1, junction_id=-1,
                  access_id=access, support_id=sid, opening_id=_named(g, 'host_id'),
                  access_responsibility_id=(segment.get('access_ids') or [-1])[0],
                  allowed_family=FAMILY_IDS[family])
    for name, value in values.items():
        points = _store(g, points, name, value)
    points = _store(g, points, 'nominal_size', g.vector(width, .36, height), 'FLOAT_VECTOR')
    points = _store(g, points, 'orientation', g.vector(0., 0., angle), 'FLOAT_VECTOR')
    points = _store(g, points, 'normal', segment.get('normal',(0.,0.,1.)), 'FLOAT_VECTOR')
    points = _store(g, points, 'clearance', .18, 'FLOAT')
    points = _store(g, points, 'projection', projection, 'FLOAT')
    pos = g.node('GeometryNodeInputPosition', 'Actual resolved host coordinates').outputs['Position']
    return _store(g, points, 'position', pos, 'FLOAT_VECTOR')


def _segment(g, typ, segment, p, state, templates, parts, palette):
    a = _coordinate(g, p, segment['a']); b = _coordinate(g, p, segment['b'])
    ztop = _coordinate(g, p, segment['a_top'])[2]
    dx, dy = ex.add(g, b[0], ex.neg(g, a[0])), ex.add(g, b[1], ex.neg(g, a[1]))
    # The orientation is fixed by the authored orthogonal tangent; span varies.
    # Carrier orientation is an integer side enum; its normal is authoritative.
    angle = math.atan2(segment['normal'][0], -segment['normal'][1])
    span = ex.add(g, ex.mul(g, dx, math.cos(angle)), ex.mul(g, dy, math.sin(angle)))
    height = ex.add(g, ztop, ex.neg(g, a[2]))
    center = (ex.mul(g, ex.add(g, a[0], b[0]), .5),
              ex.mul(g, ex.add(g, a[1], b[1]), .5), a[2])
    pitch = (2.5, 2.7, 3.6, 3.4, 3.2, 3.0, 3.4, 3.0)[typ]
    if typ in (0, 7):
        # One dwelling owns a door/window pair. Its declared slot capacity is a
        # frame responsibility, so Structure Seed never changes dwelling IDs.
        pitch = g.math('MINIMUM', 7., g.math('MAXIMUM', 4.6,
                            g.math('DIVIDE', p['width'], g.inp.outputs['Units'])))
        capacity = g.math('FLOOR', g.math('DIVIDE', span, pitch))
        bays = ex.mul(g, g.math('MAXIMUM', 1., capacity), 2.)
    else:
        pitch = core.choose(g, [ex.mul(g,pitch,1.22),pitch,ex.mul(g,pitch,.84)], state.get('density', 1),
                            kind='FLOAT', label='Compatible facade density')
        capacity = g.math('FLOOR', g.math('DIVIDE', span, pitch))
        bays = g.math('MAXIMUM', 1., capacity)
    cell = g.math('DIVIDE', span, bays)
    floor_count = g.math('MAXIMUM', 1., g.math('ROUND', g.math('DIVIDE', height, p['fh'])))
    row = ex.line(g, bays, (ex.add(g, ex.mul(g, span, -.5), ex.mul(g, cell, .5)), 0., 0.),
                  (cell, 0., 0.), 'Declared segment column addresses')
    row = _store(g, row, 'semantic_slot', g.node('GeometryNodeInputIndex', 'Declared local slot ordinal').outputs['Index'])
    row = _store(g, row, 'declared_slot', _named(g, 'semantic_slot'))
    levels = ex.line(g, floor_count, (0., 0., 0.), (0., p['fh'], 0.), 'Declared level addresses')
    level = ex.add(g, g.node('GeometryNodeInputIndex', 'Declared local level ordinal').outputs['Index'],
                   g.math('ROUND', g.math('DIVIDE', a[2], p['fh'])))
    levels = _store(g, levels, 'floor_id', level)
    points = ex.realize(g, ex.repeat(g, row, levels, 'Cartesian declared opening slots'))
    slot, floor = _named(g, 'declared_slot'), _named(g, 'floor_id')
    has_entry = bool(segment.get('access_ids'))
    entry_slot = g.math('FLOOR', ex.mul(g, bays, .5))
    if typ in (0, 7):
        second_street = typ == 0 and segment.get('_topology') == 3 and tuple(segment['normal']) == (-1, 0, 0)
        dwelling_face = segment.get('role') == 'street' or second_street or (typ == 7 and segment.get('role') == 'courtyard')
        entry_test = ex.allof(g, g.math('COMPARE', floor, 0),
                             g.math('COMPARE', g.math('MODULO', slot, 2.), 0),
                             g.math('GREATER_THAN', capacity, .5)) if dwelling_face else False
    else:
        entry_test = ex.allof(g, g.math('COMPARE', floor, 0), g.math('COMPARE', slot, entry_slot)) if has_entry else False
    clear_end = g.math('GREATER_THAN', cell, 1.65 if typ != 5 else 1.25)
    window_test=ex.allof(g,g.boolean('NOT',entry_test),clear_end)
    balcony_test=False
    if typ in (3,6):
        balcony_test=ex.allof(g,window_test,g.math('COMPARE',state.get('balcony',0),1),g.math('GREATER_THAN',floor,.5),
            g.math('GREATER_THAN',slot,.5) if segment.get('concave_start') else True,
            g.math('LESS_THAN',slot,ex.add(g,bays,-1.5)) if segment.get('concave_end') else True)
    windows = _selection(g, points, ex.allof(g,window_test,g.boolean('NOT',balcony_test)), 'Compatible real window domain')
    balcony_doors=_selection(g,points,balcony_test,'Real balcony-access door replacement')
    entries = _selection(g, points, entry_test, 'Actual first-floor entrance replacement')
    # Relatively narrow ordinary openings leave genuine end/corner clearance.
    if typ in (0, 7):
        # Density varies the real apertures on the fixed dwelling frame. It
        # never reallocates a household or shifts its door / logical slots.
        ww = ex.mul(g, cell, core.choose(g, [.54, .58, .66], state.get('density', 1),
                                        kind='FLOAT', label='Dwelling opening width'))
        wh = ex.mul(g, p['fh'], core.choose(g, [.48, .56, .64], state.get('density', 1),
                                           kind='FLOAT', label='Dwelling opening height'))
    else:
        # Preserve each typology's regular opening while varying apertures even
        # when all three pitches round to the same declared column capacity.
        regular_w = .58 if typ in (1, 4) else .72 if typ != 5 else .92
        regular_h = .56 if typ in (1, 4) else .68 if typ != 5 else .86
        ratios_w = [regular_w * .54 / .58, regular_w,
                    min(.94, regular_w * .66 / .58)]
        ratios_h = [regular_h * .48 / .56, regular_h,
                    min(.90 if typ == 5 else .72, regular_h * .64 / .56)]
        ww = ex.mul(g, cell, core.choose(g, ratios_w, state.get('density', 1),
                                        kind='FLOAT', label='Compatible opening width'))
        wh = ex.mul(g, p['fh'], core.choose(g, ratios_h, state.get('density', 1),
                                           kind='FLOAT', label='Compatible opening height'))
    wsill = ex.mul(g, p['fh'], .25 if typ != 5 else .08)
    dw, dh, dsill = ex.mul(g, cell, .70), ex.mul(g, p['fh'], .84), ex.mul(g, p['fh'], .035)
    windows = ex.transform(g, windows, (0., wsill, 0.), label='Window lower-edge datum')
    entries = ex.transform(g, entries, (0., dsill, 0.), label='Entrance lower-edge datum')
    balcony_doors=ex.transform(g,balcony_doors,(0.,dsill,0.),label='Balcony floor-access datum')
    outline = _curve(g, ex.transform(g, ex.source(g, templates['outline']),
                                    scale=(span, height, 1.)), 'Unchanged four-corner carrier boundary')
    wloop = _curve(g, ex.transform(g, ex.source(g, templates['outline']), scale=(ww, wh, 1.)), 'Actual rectangular window holes')
    dloop = _curve(g, ex.transform(g, ex.source(g, templates['outline']), scale=(dw, dh, 1.)), 'Actual rectangular entrance holes')
    holes = [outline, ex.realize(g, ex.repeat(g, wloop, windows, 'Window cutting loops')),
             ex.realize(g, ex.repeat(g, dloop, entries, 'Entrance cutting loops'))]
    bloop=_curve(g,ex.transform(g,ex.source(g,templates['outline']),scale=(ww,dh,1.)),'Actual balcony access openings')
    holes.append(ex.realize(g,ex.repeat(g,bloop,balcony_doors,'Balcony access cutting loops')))
    fill = g.node('GeometryNodeFillCurve', 'One conforming wall with real holes')
    g.put(fill, 'Mode', 'Triangles')
    g.put(fill, 'Fill Rule', 'Even-Odd')
    g.put(fill, 'Curve', g.join(holes))
    wall = _world(g, fill.outputs['Mesh'], center, angle, True)
    wall = g.material(wall, palette['wall'], 'Fixed exposed wall material')
    projection = g.switch('FLOAT', g.math('COMPARE', state.get('bay', 0), 1), 0., .65) if typ in (0, 7) else 0.
    # Concave facade endpoints disallow projecting bays on the nearest cell.
    # Courtyard doors can sit beside another orthogonal return. A projected
    # window there can consume that door's approach even away from the vertex.
    # This revision certifies canted bays only on the outward street facade.
    bay_role = segment.get('role') == 'street'
    if segment.get('concave_start') or segment.get('concave_end') or not bay_role:
        projection = 0.
    window_body = _opening_body(g, templates['opening'], ww, wh, projection, False, palette)
    entry_body = _opening_body(g, templates['opening'], dw, dh, 0., True, palette)
    wpoints = _world(g, windows, center, angle, True, 'Exposed window host world positions')
    dpoints = _world(g, entries, center, angle, True, 'Exposed entrance host world positions')
    bpoints = _world(g, balcony_doors, center, angle, True, 'Supported balcony access positions')
    family = WINDOW_FAMILIES[typ]
    hostww = ex.mul(g, ww, g.switch('FLOAT', g.math('GREATER_THAN', projection, .01), 1., .84))
    wpoints = _host(g, wpoints, typ, segment, hostww, wh, angle, 1, family, projection)
    # Dwelling doors have their own deterministic access addresses, while the
    # original frame entry obligation remains a separate responsibility field.
    access_id = (ex.add(g, 2000000 + segment['id'] * 128, slot) if typ in (0, 7)
                 else segment['access_ids'][0] if has_entry else -1)
    dpoints = _host(g, dpoints, typ, segment, dw, dh, angle, 2, ENTRY_FAMILIES[typ], access=access_id)
    if typ in (3,6):bpoints=_host(g,bpoints,typ,segment,ww,dh,angle,3,'EA_SlidingEntrance')
    def install_body(geo, points):
        n = g.node('GeometryNodeInstanceOnPoints', 'Close each real opening')
        g.put(n, 'Points', points); g.put(n, 'Instance', geo)
        g.put(n, 'Rotation', g.vector(0., 0., angle))
        geo = ex.realize(g, n.outputs['Instances'])
        return _store(g, geo, 'pcg_host_id', _named(g, 'host_id'), domain='FACE')
    sealed=[wall,install_body(window_body,wpoints),install_body(entry_body,dpoints)]
    if typ in (3,6):sealed.append(install_body(_opening_body(g,templates['opening'],ww,dh,0.,False,palette),bpoints))
    body=g.join(sealed)
    wpoints = ex.transform(g, wpoints, (ex.mul(g, segment['normal'][0], projection),
                                      ex.mul(g, segment['normal'][1], projection), 0.),
                           label='True projected window installation datum')
    wpoints = _store(g, wpoints, 'position',
                     g.node('GeometryNodeInputPosition', 'Projected window datum position').outputs['Position'], 'FLOAT_VECTOR')
    required = [parts.install(family, wpoints, hostww, wh, angle),
                parts.install(ENTRY_FAMILIES[typ], dpoints, dw, dh, angle)]
    optional, added_hosts, essential = [], [], []
    if typ in (3, 6):
        required.append(parts.install('EA_SlidingEntrance',bpoints,ww,dh,angle))
        added_hosts.append(bpoints)
        balcony_points=bpoints
        balcony_points = _store(g, balcony_points, 'parent_host_id', _named(g, 'host_id'))
        balcony_points = _store(g, balcony_points, 'host_role', 4)
        balcony_points = _store(g, balcony_points, 'allowed_family', 11)
        balcony_points = _store(g, balcony_points, 'host_id', ex.add(g, _named(g, 'host_id'), 8000000))
        balcony_points = _store(g, balcony_points, 'pcg_host_id', _named(g,'host_id'))
        balcony_points = _store(g, balcony_points, 'pcg_anchor_id', _named(g,'host_id'))
        balcony_points = _store(g, balcony_points, 'nominal_size',g.vector(ex.mul(g,cell,.82),1.70,1.03),'FLOAT_VECTOR')
        balcony_points = _store(g, balcony_points, 'clearance', .30, 'FLOAT')
        fullwidth = ex.mul(g, ex.mul(g, cell, .82), 6.86 / 6.72)
        balcony_points = _store(g, balcony_points, 'attachment_bounds_min',
                               g.vector(ex.mul(g, fullwidth, -.5), -1.70, -.70), 'FLOAT_VECTOR')
        balcony_points = _store(g, balcony_points, 'attachment_bounds_max',
                               g.vector(ex.mul(g, fullwidth, .5), .08, 1.03), 'FLOAT_VECTOR')
        essential.append(parts.install('EA_Balcony', balcony_points, ex.mul(g, cell, .82), 1.03, angle,freeze=True))
        added_hosts.append(balcony_points)
    # Roof-edge parapets use only exposed top edges, including courtyard edges.
    if segment.get('roof_edge') and int(state.get('_roof_static', 3)) == 3:
        topcenter = (center[0], center[1], ex.add(g, ztop, .21))
        essential.append(ex.box(g, topcenter, (span, .18, .42), palette['trim'],
                                'Required exposed roof parapet', rotation=(0., 0., angle)))
    elif segment.get('roof_edge'):
        eavecenter=(ex.add(g,center[0],segment['normal'][0]*.06),
                    ex.add(g,center[1],segment['normal'][1]*.06),ex.add(g,ztop,-.035))
        essential.append(ex.box(g,eavecenter,(span,.23,.11),palette['wood' if typ in (2,3) else 'trim'],
                                'Connected pitched-roof eave fascia',rotation=(0.,0.,angle)))
    facade = ex.line(g, 1, center, (0., 0., 0.), 'Facade segment diagnostic')
    for name, value in (('schema_version', SCHEMA), ('facade_segment_id', segment['id']),
                        ('mass_id', segment.get('mass_id', 0)), ('arm_id', segment.get('arm_id', 0))):
        facade = _store(g, facade, name, value)
    facade = _store(g, facade, 'span', span, 'FLOAT')
    facade = _store(g, facade, 'normal', segment['normal'], 'FLOAT_VECTOR')
    return dict(body=body, required=g.join(required), optional=g.join(optional),
                essential=g.join(essential), hosts=g.join([wpoints, dpoints] + added_hosts), facade=facade)


def build(g, typ, carrier, p, state, assets, palette, standard, collection):
    """Build exterior streams on one finite frame/roof topology, all live GN.

    p keys: width,depth,tx,ty,floors,wing_floors,podium_floors,fh,rise.
    carrier is pcg_frame_carriers.build_carrier(); its original source object
    may be passed as carrier['object']. New group caller manages output gating.
    """
    import pcg_frame_core as frame
    templates = _templates(collection)
    segments = [dict(s, _topology=carrier['topology']) for s in carrier['facade_segments'] if s.get('role') != 'tunnel']
    keys = [int(s.get('facade_segment_id', s['id'])) for s in segments]
    codes = keys
    if not all(0 < code <= 512 for code in codes):
        raise ValueError('Frame semantic segment address outside its certified integer range')
    if len(codes) != len(set(codes)):
        # A collision fails construction; do not silently alias installation IDs.
        raise ValueError('Frame semantic segment address collision: ' + str(keys))
    for segment, code in zip(segments, codes):
        segment['_host_code'] = code
    state = dict(state, _roof_static=carrier['roof_mode'])
    records = []
    for segment in segments:
        # Keep native subgraphs small: Blender updates sockets/links after each
        # edit, so one huge graph has avoidable quadratic construction cost.
        from build_building_pcg import Graph
        sg=Graph(g.tree.name+'_Segment_'+str(segment['id']), frame.INPUTS+frame.DERIVED,
                 [(key,'Geometry') for key in ('body','required','optional','essential','hosts','facade')])
        sp={key:sg.inp.outputs['Frame '+key] for key in p}
        ss={key:sg.inp.outputs['Resolved '+key] for key in ('bay','balcony','mechanical','density','roof')}
        ss['_roof_static']=carrier['roof_mode']
        parts=Parts(sg,typ,standard,collection,palette)
        sg.finish(_segment(sg,typ,segment,sp,ss,templates,parts,palette))
        node=g.node('GeometryNodeGroup','Exposed semantic segment '+str(segment['id']),node_tree=sg.tree)
        for spec in frame.INPUTS:g.put(node,spec[0],g.inp.outputs[spec[0]])
        for key,value in p.items():g.put(node,'Frame '+key,value)
        for key in ('bay','balcony','mechanical','density','roof'):g.put(node,'Resolved '+key,state[key])
        records.append({key:node.outputs[key] for key in ('body','required','optional','essential','hosts','facade')})
    # Retain horizontal cap faces, nonrectangular roof gables and visible tunnel
    # walls. No original complete facade remains behind a door or glazed hole.
    deleted = {s['face_index'] for s in segments}
    faces = [face for index, face in enumerate(carrier['faces']) if index not in deleted]
    remaining=[dict(r,pcgf_is_roof=int(r['kind']=='roof')) for index,r in enumerate(carrier['face_records']) if index not in deleted]
    obj = frame.carrier_object(g.tree.name + '_Caps', carrier['vertices'], faces, collection,remaining)
    caps = frame.deform(g, ex.source(g, obj), p)
    caps = g.material(caps, palette['wall'], 'Fixed remaining boundary material')
    roofmat=g.node('GeometryNodeSetMaterial','Roof construction material')
    g.put(roofmat,'Geometry',caps);g.put(roofmat,'Selection',_named(g,'pcgf_is_roof'))
    g.put(roofmat,'Material',palette['roof']);caps=roofmat.outputs['Geometry']
    body = g.join([caps] + [r['body'] for r in records], 'One conforming exterior boundary')
    weld = g.node('GeometryNodeMergeByDistance', 'Weld only the conforming body boundary')
    g.put(weld, 'Geometry', body); g.put(weld, 'Distance', .0002)
    body = weld.outputs['Geometry']
    g.tree['pcgf_surface_schema'] = SCHEMA
    g.tree['pcgf_surface_policy'] = 'Native FillCurve exterior faces with real openings; unchanged four-corner carrier boundaries; welded body only; independent source-derived complete surface assemblies'
    g.tree['pcgf_surface_family_ids_json'] = json.dumps(FAMILY_IDS)
    equipment=[];equipment_hosts=[]
    if typ in (4,5,6) and carrier['roof_mode']==3:
        patches=[patch for patch in carrier['roof_patches'] if patch['level']==(1.,0.,0.,0.)]
        if patches:
            patch=max(patches,key=lambda r:r['roof_patch_id'])
            center=tuple(sum(v[k] for v in patch['points'])/len(patch['points']) for k in range(9))
            x,y,z=_coordinate(g,p,center)
            obj=assets['Common_RoofHVAC'];dims=low._asset_dimensions(obj)
            # One registered service on a known exposed roof patch, kept clear
            # of the courtyard and lower podium. It never changes occupied arms.
            pts=ex.line(g,1,(x,y,z),(0,0,0),'Certified roof service responsibility')
            pts=_store(g,pts,'semantic_slot',0);pts=_store(g,pts,'declared_slot',0);pts=_store(g,pts,'floor_id',p['floors'])
            seg=dict(id=511,facade_segment_id=511,_host_code=1015,mass_id=patch['mass_id'],arm_id=patch['arm_id'])
            pts=_host(g,pts,typ,seg,dims[0],dims[2],0.,6,'Common_RoofHVAC')
            pts=_store(g,pts,'nominal_size',g.vector(*dims),'FLOAT_VECTOR')
            pts=_store(g,pts,'clearance',.30,'FLOAT')
            pts=_store(g,pts,'roof_patch_id',patch['roof_patch_id']);pts=_store(g,pts,'roof_plane_id',patch['roof_patch_id'])
            active=ex.allof(g,g.math('COMPARE',state['mechanical'],1),g.inp.outputs['Details'])
            pts=g.switch('GEOMETRY',active,None,pts)
            equipment_hosts.append(pts)
            geo=ex.realize(g,ex.repeat(g,ex.source(g,obj),pts,'Installed roof service'))
            geo=_store(g,geo,'pcg_host_id',_named(g,'host_id'),domain='FACE')
            equipment.append(geo)
    return dict(body=body, essential=g.join([r['essential'] for r in records]),
                required=g.join([r['required'] for r in records]),
                optional=g.join([r['optional'] for r in records]+equipment),
                hosts=g.join([r['hosts'] for r in records]+equipment_hosts),
                facades=g.join([r['facade'] for r in records]))
