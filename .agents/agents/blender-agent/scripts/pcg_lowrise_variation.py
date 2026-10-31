"""Constrained low-rise exterior variations on cloned accepted PCG grammars.

The mature low-rise groups, shell carrier meshes and reference assets are read
only.  Seed selects compatible complete window/entrance assemblies, supported
facade trim patterns and regional material palettes.  None of those decisions
changes the exposed body boundary, opening layout, storey count or footprint.
Every decision lives in editable Geometry Nodes; no runtime Python is needed.
"""
import json
import math

import bpy

from build_building_pcg import Graph
import pcg_lowrise_profiles as legacy


GROUP_NAMES = (
    "PCGV_Profile_00_VictorianTerrace", "PCGV_Profile_01_CotswoldCottage",
    "PCGV_Profile_02_KyotoMachiya", "PCGV_Profile_03_JapaneseSuburban",
)
FAMILY_KEYS = {
    "BR_SashWindow": ("BR_Sash_6over6", "BR_Sash_2over2", "BR_Sash_1over1"),
    "BR_PanelEntrance": ("BR_Entrance_Panel", "BR_Entrance_Glazed", "BR_Entrance_Fanlight"),
    "BR_StoneCasement": ("BR_Casement_Twin", "BR_Casement_Triple"),
    "BR_CottageEntrance": ("BR_CottageDoor_Plank", "BR_CottageDoor_Panel"),
    "BR_StoneHoodmould": ("BR_Hood_Stopped", "BR_Hood_Straight"),
    "EA_MachiyaLattice": ("EA_Koshi_Dense", "EA_Koshi_Grouped", "EA_Koshi_UpperLight"),
    "EA_MushikoWindow": ("EA_Mushiko_Close", "EA_Mushiko_Wide"),
    "EA_LatticeEntrance": ("EA_MachiyaDoor_Lattice", "EA_MachiyaDoor_Panel"),
    "EA_SlidingWindow": ("EA_Slider_Two", "EA_Slider_Three", "EA_Slider_Transom"),
    "EA_SlidingEntrance": ("EA_SuburbanDoor_Single", "EA_SuburbanDoor_Glazed"),
    "EA_Balcony": ("EA_Balcony_Picket", "EA_Balcony_Privacy", "EA_Balcony_Louvre"),
}
PROFILE_FAMILIES = {
    0: ("BR_SashWindow", "BR_PanelEntrance"),
    1: ("BR_StoneCasement", "BR_CottageEntrance"),
    2: ("EA_MachiyaLattice", "EA_MushikoWindow", "EA_LatticeEntrance"),
    3: ("EA_SlidingWindow", "EA_SlidingEntrance", "EA_Balcony"),
}

# Palettes are typological estimates, deliberately confined to each recipe.
# Appearance categories do not claim a colour belongs exclusively to a region.
PALETTE_COLOURS = {
    0: (
        {"wall": (.43, .17, .09), "roof": (.10, .12, .14), "trim": (.76, .68, .53), "door": (.055, .13, .12)},
        {"wall": (.69, .51, .31), "roof": (.18, .19, .19), "trim": (.76, .73, .63), "door": (.23, .055, .04)},
        {"wall": (.28, .20, .15), "roof": (.11, .13, .15), "trim": (.62, .56, .46), "door": (.12, .12, .14)},
    ),
    1: (
        {"wall": (.64, .48, .28), "roof": (.27, .25, .20), "trim": (.73, .62, .44), "wood": (.21, .12, .055), "door": (.22, .12, .055)},
        {"wall": (.73, .65, .48), "roof": (.35, .31, .24), "trim": (.80, .74, .58), "wood": (.15, .19, .15), "door": (.15, .19, .15)},
        {"wall": (.48, .47, .40), "roof": (.19, .21, .22), "trim": (.63, .61, .52), "wood": (.25, .11, .06), "door": (.25, .11, .06)},
    ),
    2: (
        {"wall": (.79, .75, .61), "secondarywall": (.68, .60, .44), "roof": (.12, .14, .14), "wood": (.15, .075, .035), "door": (.15, .075, .035)},
        {"wall": (.47, .49, .44), "secondarywall": (.36, .40, .37), "roof": (.16, .18, .19), "wood": (.25, .12, .045), "door": (.25, .12, .045)},
        {"wall": (.70, .58, .38), "secondarywall": (.56, .44, .28), "roof": (.12, .12, .13), "wood": (.08, .065, .045), "door": (.08, .065, .045)},
    ),
    3: (
        {"wall": (.76, .73, .63), "roof": (.14, .17, .18), "wood": (.28, .16, .075), "metal": (.20, .22, .23), "door": (.28, .16, .075)},
        {"wall": (.49, .57, .58), "roof": (.19, .22, .24), "wood": (.18, .12, .08), "metal": (.18, .20, .21), "door": (.18, .12, .08)},
        {"wall": (.70, .50, .34), "roof": (.33, .18, .12), "wood": (.33, .22, .13), "metal": (.38, .35, .28), "door": (.33, .22, .13)},
    ),
}


def _graph_copy(tree, profile):
    g = Graph.__new__(Graph)
    g.tree = tree.copy()
    g.tree.name = GROUP_NAMES[profile]
    g.tree.use_fake_user = True
    g.tree.is_modifier = True
    g.index = len(g.tree.nodes)
    g.inp = next(n for n in g.tree.nodes if n.bl_idname == "NodeGroupInput")
    g.out = next(n for n in g.tree.nodes if n.bl_idname == "NodeGroupOutput" and n.is_active_output)
    if not any(s.item_type == "SOCKET" and s.in_out == "INPUT" and s.name == "Variation"
               for s in g.tree.interface.items_tree):
        socket = g.tree.interface.new_socket(name="Variation", in_out="INPUT", socket_type="NodeSocketBool")
        socket.default_value = True
        socket.description = "Seed chooses compatible exterior assemblies and palette; the body/opening layout remains fixed."
    # The old +/-6% equipment change obscured the intended categorical channels.
    # Freeze it in the clone; retain equipment anchors and mature groups intact.
    for n in g.tree.nodes:
        if n.bl_idname == "FunctionNodeRandomValue" and n.data_type == "FLOAT":
            if "equipment" in n.label.lower():
                n.inputs["Min"].default_value = 1.
                n.inputs["Max"].default_value = 1.
    return g


def _constant(g, value, label):
    return g.node("FunctionNodeInputInt", label, integer=int(value)).outputs[0]


def _category(g, profile, channel, count, name, metadata):
    identity = 10000 + profile * 1000 + channel * 37
    n = g.node("FunctionNodeRandomValue", name + " categorical seed", data_type="INT")
    g.put(n, "Min", 0)
    g.put(n, "Max", count - 1)
    g.put(n, "ID", _constant(g, identity, name + " stable decision ID"))
    g.put(n, "Seed", g.inp.outputs["Seed"])
    value = g.switch("INT", g.inp.outputs["Variation"], 0, n.outputs["Value"], name + " enabled")
    metadata.append({"channel": channel, "name": name, "categories": count, "seed_id": identity,
                     "scope": "coherent family per building, repeated on stable opening anchors"})
    return value


def _choose(g, values, category, kind, name):
    result = values[0]
    for index, value in enumerate(values[1:], 1):
        result = g.switch(kind, g.math("COMPARE", category, index, name + " = " + str(index)),
                          result, value, name + " select " + str(index))
    return result


def _attribute(g, geometry, name, value, label, domain="FACE"):
    n = g.node("GeometryNodeStoreNamedAttribute", label, data_type="INT", domain=domain)
    g.put(n, "Geometry", geometry)
    g.put(n, "Name", name)
    g.put(n, "Value", value)
    return n.outputs["Geometry"]


def _tag(g, geometry, category, channel, anchor):
    geometry = _attribute(g, geometry, "pcg_variant_id", category, "Selected categorical module ID")
    geometry = _attribute(g, geometry, "pcg_channel_id", channel, "Exterior variation channel")
    return _attribute(g, geometry, "pcg_anchor_id", anchor, "Stable exterior anchor ID")


def _families(standard_assets):
    raw = standard_assets.get("assets", standard_assets)
    families = standard_assets.get("families", {})
    result = {}
    for key, flatkeys in FAMILY_KEYS.items():
        members = families.get(key)
        if members is None:
            members = [raw[k] for k in flatkeys if k in raw]
        if isinstance(members, dict):
            members = list(members.values())
        resolved = []
        for item in members:
            if isinstance(item, str):
                item = raw.get(item) or bpy.data.objects.get(item)
            if not isinstance(item, bpy.types.Object) or item.type != "MESH":
                raise TypeError("Invalid standardized module in family " + key)
            resolved.append(item)
        result[key] = resolved
    return result


def _partkey(node, assets):
    if node.bl_idname != "GeometryNodeObjectInfo":
        return None
    obj = node.inputs["Object"].default_value
    if obj is None:
        return None
    key = obj.get("pcg_part_key")
    if key:
        return key
    return next((k for k, value in assets.items() if value == obj), None)


def _source(g, obj, target, label):
    n = g.node("GeometryNodeObjectInfo", label, transform_space="ORIGINAL")
    g.put(n, "Object", obj)
    g.put(n, "As Instance", False)
    actual = legacy._asset_dimensions(obj)
    nominal = legacy._asset_dimensions(target)
    factors = tuple(nominal[i] / actual[i] for i in range(3))
    if any(abs(s - 1.) > 1e-6 for s in factors):
        return legacy._transform(g, n.outputs["Geometry"], scale=factors,
                                 label=label + " nominal host dimensions")
    return n.outputs["Geometry"]


def _replace_parts(g, profile, assets, families, categories):
    occurrences = {}
    original_nodes = list(g.tree.nodes)
    for n in original_nodes:
        key = _partkey(n, assets)
        if key not in PROFILE_FAMILIES[profile]:
            continue
        members = families[key]
        if len(members) < 2:
            raise ValueError("At least two standardized variants are required for " + key)
        category, channel = categories[key]
        target = n.inputs["Object"].default_value
        links = [link.to_socket for link in list(n.outputs["Geometry"].links)]
        slot = occurrences.get(key, 0)
        occurrences[key] = slot + 1
        alternatives = [_source(g, o, target, key + " standardized choice " + str(i))
                        for i, o in enumerate(members)]
        selected = _choose(g, alternatives, category, "GEOMETRY", key + " complete module")
        selected = _tag(g, selected, category, channel, profile * 1000000 + channel * 10000 + slot)
        for socket in links:
            g.tree.links.new(selected, socket)
    return occurrences


def _cube(g, size, center, material, label, angle=0.):
    n = g.node("GeometryNodeMeshCube", label + " sealed beam")
    g.put(n, "Size", size)
    geo = legacy._transform(g, n.outputs["Mesh"], translation=center,
                            rotation=g.vector(z=angle), label=label + " supported facade anchor")
    return g.material(geo, material, label + " material")


def _terrace_trim(g, p, material, category):
    # Segments follow the actual exposed canted footprint; a wall-spanning
    # rectangular overlay would float in front of the setback entrance bay.
    outline = ((0., -.5), (.076, -.5), (.196, -.595), (.524, -.595),
               (.644, -.5), (1., -.5), (1., .5), (0., .5))
    bands = []
    friezes = []
    dentils = []
    for edge in (0, 1, 2, 3, 4, 6):
        a, b = outline[edge], outline[(edge + 1) % len(outline)]
        tx = g.math("MULTIPLY", p["unitw"], b[0] - a[0])
        ty = g.math("MULTIPLY", p["depth"], b[1] - a[1])
        length = g.math("SQRT", g.math("ADD", g.math("MULTIPLY", tx, tx), g.math("MULTIPLY", ty, ty)))
        angle = g.math("ARCTAN2", ty, tx)
        midx = g.math("MULTIPLY", p["unitw"], (a[0] + b[0]) / 2)
        midy = g.math("MULTIPLY", p["depth"], (a[1] + b[1]) / 2)
        normalx = g.math("DIVIDE", ty, length)
        normaly = g.math("DIVIDE", g.math("MULTIPLY", tx, -1), length)
        x = g.math("ADD", midx, g.math("MULTIPLY", normalx, .035))
        y = g.math("ADD", midy, g.math("MULTIPLY", normaly, .035))
        # This lower line is below the .275 floor-height window sills.  Across
        # the entrance edge it would cross the door, so omit that one segment.
        if edge != 4:
            bands.append(_cube(g, g.vector(length, .085, .085),
                               g.vector(x, y, g.math("MULTIPLY", p["fh"], .17)),
                               material, "Terrace lower sill belt " + str(edge), angle))
        friezes.append(_cube(g, g.vector(length, .095, .13),
                            g.vector(x, y, g.math("MULTIPLY", p["fh"], .985)),
                            material, "Terrace upper frieze " + str(edge), angle))
        # Four tightly bounded supported corbels per exposed segment: density
        # is an architectural category rather than random unsupported clutter.
        # The entrance edge contains a ground-floor overlight at fractions
        # .24–.77. Corbels belong on its solid side piers, never on the glass.
        fractions = (.15, .85) if edge == 4 else (.15, .38, .62, .85)
        for fraction in fractions:
            dx = g.math("ADD", g.math("MULTIPLY", p["unitw"], a[0] + fraction * (b[0] - a[0])),
                        g.math("MULTIPLY", normalx, .047))
            dy = g.math("ADD", g.math("MULTIPLY", p["depth"], a[1] + fraction * (b[1] - a[1])),
                        g.math("MULTIPLY", normaly, .047))
            dentils.append(_cube(g, (.10, .115, .11),
                                 g.vector(dx, dy, g.math("MULTIPLY", p["fh"], .94)),
                                 material, "Terrace supported corbel " + str(edge) + "/" + str(fraction), angle))
    single = g.join(bands, "Plain sill belt")
    double = g.join([single, *friezes], "Sill belt and continuous upper frieze")
    decorated = g.join([double, *dentils], "Frieze with repeated supported corbels")
    selected = _choose(g, [single, double, decorated], category, "GEOMETRY", "Terrace facade trim density")
    selected = _tag(g, selected, category, 3, 30000)
    selected = legacy._repeat(g, selected, p["units"], g.vector(x=p["unitw"]),
                              g.vector(x=g.math("MULTIPLY", p["width"], -.5)), "PCGV trim logical units")
    selected = legacy._repeat(g, selected, p["floors"], g.vector(z=p["fh"]), label="PCGV trim storeys")
    return g.switch("GEOMETRY", p["details"], None, selected, "Optional supported terrace trim")


def _cottage_hoods(g, p, assets, families, category):
    members = families.get("BR_StoneHoodmould", [])
    if len(members) < 2:
        raise ValueError("Cottage requires two standardized BR_StoneHoodmould choices")
    windows = ((-2.5, -2.75, 1.6, 1.2, 1.32), (1.7, -2.75, 1.57, 1.45, 1.36))
    alternatives = []
    for member in members[:2]:
        hood = _source(g, member, assets["BR_StoneHoodmould"], member.name + " window head")
        assembly = []
        nominal = legacy._asset_dimensions(assets["BR_StoneHoodmould"])
        for x, y, z, width, height in windows:
            assembly.append(legacy._transform(g, hood,
                g.vector(g.math("MULTIPLY", p["width"], x / 9),
                         g.math("MULTIPLY", p["depth"], y / 5.5),
                         g.math("MULTIPLY", p["fh"], (z + height / 2) / 3.25)),
                g.vector(g.math("DIVIDE", g.math("MULTIPLY", p["width"], (width + .32) / 9), nominal[0]),
                         1., g.math("DIVIDE", p["fh"], 3.25)),
                label="Ground casement supported stone hood"))
        alternatives.append(g.join(assembly, member.name + " aligned casement hoods"))
    # Plain heads are a valid complete window: their separate sealed casement
    # frame remains present. Hood omission therefore opens no missing surface.
    selected = g.switch("GEOMETRY", g.math("GREATER_THAN", category, .5), None, alternatives[0], "Plain / hooded casements")
    selected = g.switch("GEOMETRY", g.math("COMPARE", category, 2), selected, alternatives[1], "Stopped / straight hood")
    selected = _tag(g, selected, category, 3, 1030000)
    return g.switch("GEOMETRY", p["details"], None, selected, "Optional supported cottage window heads")


def _role(material):
    value = material.get("pcg_material_role") or material.get("reference_material_role")
    if value:
        return value
    return next((key for key in legacy.KEYS if material.name.lower().endswith("_" + key)), None)


def _referenced_materials(tree, families):
    result = {}
    for n in tree.nodes:
        if n.bl_idname == "GeometryNodeObjectInfo":
            obj = n.inputs["Object"].default_value
            if obj and obj.type == "MESH":
                for mat in obj.data.materials:
                    if mat and _role(mat):
                        result[mat.name] = mat
    for members in families.values():
        for obj in members:
            for mat in obj.data.materials:
                if mat and _role(mat):
                    result[mat.name] = mat
    return list(result.values())


def _palette_copy(source, profile, variant, role, colour):
    mat = source.copy()
    mat.name = "PCGV_Palette_" + str(profile) + "_" + str(variant) + "_" + source.name
    mat["pcg_material_role"] = role
    mat["pcg_palette_id"] = variant
    mat["pcg_palette_source"] = source.name
    mat.diffuse_color = (*colour, 1.)
    if mat.use_nodes and mat.node_tree:
        bsdf = next((n for n in mat.node_tree.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"), None)
        if bsdf:
            base = bsdf.inputs["Base Color"]
            # Tint the clone's existing procedural wood instead of destroying
            # its grain; plain surfaces can use their diffuse colour directly.
            if base.is_linked:
                old = base.links[0].from_socket
                tint = mat.node_tree.nodes.new("ShaderNodeMixRGB")
                tint.name = "PCGV regional palette tint"
                tint.blend_type = "MULTIPLY"
                tint.inputs[0].default_value = .82
                tint.inputs[2].default_value = (*colour, 1.)
                mat.node_tree.links.new(old, tint.inputs[1])
                mat.node_tree.links.new(tint.outputs[0], base)
            else:
                base.default_value = (*colour, 1.)
    return mat


def _palette(g, profile, geometry, category, materials, cache, output):
    for source in materials:
        role = _role(source)
        colours = [variant.get(role) for variant in PALETTE_COLOURS[profile]]
        if not any(colours):
            continue
        clones = []
        for variant, colour in enumerate(colours):
            if colour is None:
                colour = tuple(source.diffuse_color[:3])
            key = (source.name, variant)
            if key not in cache:
                cache[key] = _palette_copy(source, profile, variant, role, colour)
            clones.append(cache[key])
        choice = _choose(g, clones, category, "MATERIAL", output + " coherent " + role)
        selection = g.node("GeometryNodeMaterialSelection", output + " original " + source.name)
        g.put(selection, "Material", source)
        n = g.node("GeometryNodeSetMaterial", output + " replace regional " + role)
        g.put(n, "Geometry", geometry)
        g.put(n, "Selection", selection.outputs["Selection"])
        g.put(n, "Material", choice)
        geometry = n.outputs["Geometry"]
    return _attribute(g, geometry, "pcg_palette_id", category, output + " coherent palette ID")


def _repeat_ids(g):
    """Realize per-unit/storey instance IDs without relying on vertex indices."""
    for n in list(g.tree.nodes):
        if n.bl_idname != "GeometryNodeInstanceOnPoints":
            continue
        name = n.label.lower()
        if any(word in name for word in ("storey", "storeys", "floor", "layers")):
            attribute = "pcg_floor_id"
        elif any(word in name for word in ("unit", "entrance", "chimney anchors")):
            attribute = "pcg_unit_id"
        else:
            continue
        targets = [link.to_socket for link in list(n.outputs["Instances"].links)]
        if not targets:
            continue
        index = g.node("GeometryNodeInputIndex", n.label + " stable repetition index")
        tagged = _attribute(g, n.outputs["Instances"], attribute, index.outputs["Index"],
                            n.label + " repetition ID", domain="INSTANCE")
        for target in targets:
            g.tree.links.new(tagged, target)


def _host_ids(g, details):
    values = {}
    for name in ("pcg_anchor_id", "pcg_unit_id", "pcg_floor_id"):
        n = g.node("GeometryNodeInputNamedAttribute", "Read " + name, data_type="INT")
        g.put(n, "Name", name)
        values[name] = n.outputs["Attribute"]
    host = g.math("ADD", values["pcg_anchor_id"],
                  g.math("ADD", g.math("MULTIPLY", values["pcg_unit_id"], 100),
                         g.math("MULTIPLY", values["pcg_floor_id"], 1000)), "Stable host identity")
    return _attribute(g, details, "pcg_host_id", host, "Final persistent exterior host ID")


def build_profiles(assets, palettes, standard_assets):
    """Return 0..3 cloned regional profiles with categorical Seed behaviour.

    `standard_assets` accepts the standard-part builder result (`assets` and
    `families`) or a flat Object dictionary with FAMILY_KEYS. `palettes` matches
    the mature builder API. If mature groups are already loaded, their actual
    source materials are used rather than changing their mesh material slots.
    """
    assets = assets.get("assets", assets)
    families = _families(standard_assets)
    mature = {i: bpy.data.node_groups.get("PCG_Prototype_" + legacy.LABELS[i]) for i in range(4)}
    if not all(mature.values()):
        built = legacy.build_profiles(assets, palettes)
        mature = {i: mature[i] or built[i] for i in range(4)}
    result = {}
    for profile in range(4):
        g = _graph_copy(mature[profile], profile)
        p = legacy._parameters(g, profile)
        metadata = []
        categories = {}
        for channel, key in enumerate(PROFILE_FAMILIES[profile], 1):
            if len(families[key]) < 2:
                raise ValueError("Missing standardized choices for " + key)
            categories[key] = (_category(g, profile, channel, len(families[key]), key, metadata), channel)
        original_shell = g.out.inputs["Shell"].links[0].from_socket
        original_details = g.out.inputs["Details"].links[0].from_socket
        occurrences = _replace_parts(g, profile, assets, families, categories)
        material_sources = _referenced_materials(g.tree, families)
        extra = None
        if profile == 0:
            trim = _category(g, profile, 3, 3, "Sill belt / frieze / corbels", metadata)
            trim_material = next((m for m in material_sources if _role(m) == "trim"), None)
            if trim_material is None:
                raise ValueError("Terrace trim needs a compatible trim material")
            extra = _terrace_trim(g, p, trim_material, trim)
        elif profile == 1:
            hood = _category(g, profile, 3, 3, "Plain / stopped / straight window heads", metadata)
            extra = _cottage_hoods(g, p, assets, families, hood)
        details = g.join([original_details, extra], "Accepted essentials and varied supported exterior parts") if extra else original_details
        _repeat_ids(g)
        details = _host_ids(g, details)
        palette_category = _category(g, profile, 8, 3, "Regional facade / roof palette", metadata)
        cache = {}
        shell = _palette(g, profile, original_shell, palette_category, material_sources, cache, "Body")
        details = _palette(g, profile, details, palette_category, material_sources, cache, "Parts")
        final = g.join([shell, details], "Continuous unchanged body and seeded exterior expression")
        g.tree.description = "Seeded compatible regional exterior assemblies; unchanged continuous body/opening boundary."
        g.tree["PCG recipe version"] = "2026-10-07 constrained exterior categories v2"
        g.tree["pcg_variation_channels_json"] = json.dumps(metadata, ensure_ascii=False)
        g.tree["pcg_variant_families_json"] = json.dumps({key: [o.name for o in families[key]] for key in PROFILE_FAMILIES[profile]})
        g.tree["pcg_replaced_host_slots_json"] = json.dumps(occurrences)
        g.tree["pcg_seed_policy"] = "Independent stable categorical channels. Geometry-only Shell hash is identical for all Seed values. Material assignment can vary."
        g.tree["pcg_host_policy"] = "Opening anchors retained; pcg_host_id = anchor + 100*unit + 1000*storey, independent of Seed. Channels are coherent per building."
        supported = json.loads(g.tree.get("supported_inputs", "{}"))
        supported["Seed"] = "Complete compatible windows, entrances, trim/railing schemes and regional material palette; the body/opening topology remains invariant."
        supported["Variation"] = "False selects category zero in every exterior channel; deterministic independently of Seed."
        g.tree["supported_inputs"] = json.dumps(supported, ensure_ascii=False)
        old_limits = json.loads(g.tree.get("limitations", "[]"))
        old_limits = [value for value in old_limits if "Seed" not in value]
        old_limits.append("Seed changes assemblies and materials within this regional type; it does not choose a different footprint or move/create/remove structural openings.")
        old_limits.append("Window/door choices remain coherent across repeated units; host/repetition IDs are independent of Seed.")
        g.tree["limitations"] = json.dumps(old_limits, ensure_ascii=False)
        result[profile] = g.finish({"Geometry": final, "Shell": shell, "Details": details})
    return result
