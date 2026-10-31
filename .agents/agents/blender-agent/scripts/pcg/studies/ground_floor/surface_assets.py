"""Hosted, additive facade details for the six third-batch studies.

The accepted infill, roof and structure stay in place.  Variant zero adds
nothing; variants one and two add closed timber or metal strips to existing
door leaves and glazing.  Coordinates are local to the accepted opening host:
front is -Y and installation is translation only.  The narrow tower details
fit both the stone and glass base families, so all three base modes are legal.

Every new box overlaps a declared retained Surface face by 12 mm.  Its contact
probe is a finite geometric witness, to be cast against the *original* Study
Surface, excluding this new mesh.  One ray per box does not claim exhaustive
collision, contact-area or architectural engineering validation.

This module has no bpy dependency and does not modify the source studies.
"""
from __future__ import annotations

from .mesh import Mesh


SCHEMA = 'pcg.batch3-surface-assets/v2'
_PROJECTION = 0.045
_OVERLAP = 0.012
_PROBE_GAP = 0.020
_PROBE_OVERRUN = 0.020


def _rounded(value):
    return round(float(value), 9)


class _HostedPart:
    """Collect one local asset and an independent-source witness per box."""

    def __init__(self, slot, role):
        self.slot = slot
        self.role = role
        self.mesh = Mesh()
        self.probes = []

    def strip(self, x, z, width, height, back_y, material, *, probe_x=None,
              probe_z=None):
        # ``back_y`` is the front face of retained glazing/timber, not an
        # inferred AABB plane.  Extending past it creates actual overlap.
        front = back_y - _PROJECTION
        rear = back_y + _OVERLAP
        bounds = [[x-width/2, front, z-height/2],
                  [x+width/2, rear, z+height/2]]
        self.mesh.box((x, (front+rear)/2, z),
                      (width, rear-front, height), material)
        px = x if probe_x is None else probe_x
        pz = z if probe_z is None else probe_z
        if not (bounds[0][0] <= px <= bounds[1][0]
                and bounds[0][2] <= pz <= bounds[1][2]):
            raise ValueError('Contact witness must pass through its own box')
        origin_y = front - _PROBE_GAP
        self.probes.append({
            'box_index': len(self.probes),
            'origin': [_rounded(px), _rounded(origin_y), _rounded(pz)],
            'direction': [0.0, 1.0, 0.0],
            'distance': _rounded(back_y-origin_y+_PROBE_OVERRUN),
            'expected_back_y': _rounded(back_y),
            'box_bounds': [[_rounded(v) for v in row] for row in bounds],
        })
        return self

    def contract(self):
        return {
            'slot': self.slot,
            'role': self.role,
            'bounds': [[_rounded(min(v[axis] for v in self.mesh.vertices))
                        for axis in range(3)],
                       [_rounded(max(v[axis] for v in self.mesh.vertices))
                        for axis in range(3)]],
            'contact_probes': self.probes,
            'contact_sampling': 'One finite source-Surface ray per closed box; not an exhaustive contact-area proof.',
        }


def _terrace(variant, slot):
    detail = _HostedPart(slot, 'terrace-entry-panel-and-fanlight')
    if variant == 1:
        # Keep the six-panel Georgian door and give it two narrow stiles.
        # At the witness height the backing is the flat leaf, between panels.
        for x in (-0.26, 0.26):
            detail.strip(x, 1.74, 0.040, 1.86, -0.085, 'wood_light')
        # The existing upper-light bars are vertical: this adds a cross rail.
        detail.strip(0.0, 2.99, 0.98, 0.030, -0.0275, 'ivory', probe_x=0.17)
    else:
        # Horizontal rails produce a broader panel rhythm than variant one.
        for z in (0.84, 1.64, 2.62):
            detail.strip(0.0, z, 0.94, 0.055, -0.085, 'wood_light')
        for x in (-0.18, 0.18):
            detail.strip(x, 2.99, 0.030, 0.18, -0.0275, 'ivory')
    return detail


def _kyoto(variant, slot):
    if slot == 0:
        detail = _HostedPart(slot, 'timber-sliding-entry-cross-rails')
        if variant == 1:
            # Existing strips are vertical; retain the timber leaf and add
            # cross rails, clear of the central pull at Z=1.10..1.46.
            for z in (0.70, 1.60, 2.12):
                detail.strip(0.0, z, 1.62, 0.055, -0.085, 'wood_light')
        else:
            detail.strip(0.0, 0.68, 1.58, 0.36, -0.085, 'wood')
            detail.strip(0.0, 1.38, 1.62, 0.040, -0.085, 'wood_light', probe_x=0.18)
            detail.strip(0.0, 1.95, 1.62, 0.040, -0.085, 'wood_light')
        return detail
    width = {1: 4.0, 2: 1.56, 3: 1.48}[slot]
    count = 29 if slot == 1 else 11
    # Cast between the original vertical koshi bars, directly onto glass.
    probe_x = -width/2 + width/(count-1)/2
    detail = _HostedPart(slot, 'koshi-cross-rails-and-lower-panel')
    if variant == 1:
        for z in (0.83, 1.94):
            detail.strip(0.0, z, width-0.12, 0.045, -0.0475, 'wood_light',
                         probe_x=probe_x)
    else:
        # A heavier low sash and two finer upper rails read differently from
        # the open two-rail grid; original vertical bars remain in front.
        detail.strip(0.0, 0.79, width-0.12, 0.20, -0.0475, 'wood', probe_x=probe_x)
        for z in (1.38, 2.04):
            detail.strip(0.0, z, width-0.12, 0.035, -0.0475, 'wood_light',
                         probe_x=probe_x)
    return detail


def _shop(detail, variant, width, sill, height, frame):
    """Subdivision inside the retained display pane, preserving its shop door."""
    door_width = min(0.96, width*0.3)
    left, split = -width/2, width/2-door_width
    display_width = split-left
    display_x = (left+split)/2
    if variant == 1:
        # Two extra display stiles, between the existing side/door frames.
        for fraction in (1/3, 2/3):
            detail.strip(left+display_width*fraction, sill+height/2, 0.045,
                         height, -0.0325, frame, probe_z=sill+height*.58)
    else:
        # Three cross rails create a horizontal shop-front rhythm.  Their
        # witnesses avoid the original rail at 44% and transom at 76%.
        for fraction in (0.20, 0.58, 0.90):
            detail.strip(display_x, sill+height*fraction, display_width,
                         0.050, -0.0325, frame)
    return detail


def _residential_door(detail, variant, width, *, fanlight_y, fanlight_z,
                      fanlight_width, fanlight_height):
    if variant == 1:
        for x in (-width*0.23, width*0.23):
            # Z=1.13 is between the existing raised wooden panels, and X
            # avoids the original handle.  The source flat leaf is Y=-.085.
            detail.strip(x, 1.13, 0.040, 1.86, -0.085, 'wood_light')
        for x in (-fanlight_width*0.23, fanlight_width*0.23):
            detail.strip(x, fanlight_z, 0.030, fanlight_height,
                         fanlight_y, 'ivory')
    else:
        for z in (0.24, 1.10, 2.20):
            detail.strip(0.0, z, width-0.16, 0.050, -0.085, 'wood_light')
        detail.strip(0.0, fanlight_z, fanlight_width, 0.035,
                     fanlight_y, 'ivory')
    return detail


def _british_apartment(variant, slot):
    if slot < 4:
        width = (2.95, 3.46, 3.46, 2.95)[slot]
        return _shop(_HostedPart(slot, 'british-shop-display-subdivision'),
                     variant, width, 0.18, 2.72, 'metal_light')
    return _residential_door(
        _HostedPart(slot, 'independent-residential-entry-and-upper-light'),
        variant, 1.52, fanlight_y=-0.13, fanlight_z=2.80,
        fanlight_width=1.30, fanlight_height=0.34)


def _arcade_apartment(variant, slot):
    if slot % 2 == 0:
        return _shop(_HostedPart(slot, 'arcade-timber-shop-display-subdivision'),
                     variant, 3.53, 0.17, 2.67, 'wood_light')
    return _residential_door(
        _HostedPart(slot, 'independent-arcade-residential-entry'),
        variant, 0.86, fanlight_y=-0.14, fanlight_z=2.62,
        fanlight_width=0.58, fanlight_height=0.16)


def _classic_tower(variant, slot, mode):
    detail = _HostedPart(slot, 'classic-office-entry' if slot == 2
                         else 'classic-office-window-subdivision')
    if slot == 2:
        top = 3.95 if mode == 0 else 4.55
        if variant == 1:
            for x in (-0.46, 0.46):
                detail.strip(x, (top*.76+.045)/2, 0.045, top*.76-.045,
                             -0.085, 'metal_light', probe_z=2.20)
        else:
            for x in (-0.51, 0.51):
                for z in (0.72, 2.12, 3.25):
                    detail.strip(x, z, 1.02, 0.050, -0.085, 'metal_light')
    elif variant == 1:
        width, bottom, top = (1.65, 1.08, 3.90) if mode == 0 else (3.45, .25, 4.60)
        for x in (-width/4, width/4):
            detail.strip(x, (bottom+top)/2, .045, top-bottom, -.0675,
                         'metal_light', probe_z=bottom+(top-bottom)*.32)
    else:
        width, bottom, top = (1.65, 1.08, 3.90) if mode == 0 else (3.45, .25, 4.60)
        for fraction in (.24, .43, .77):
            detail.strip(0, bottom+(top-bottom)*fraction, width, .050,
                         -.0675, 'metal_light', probe_x=.20)
    return detail


def _galleria_tower(variant, slot, mode):
    detail = _HostedPart(slot, 'galleria-office-entry' if slot == 2
                         else 'galleria-office-window-subdivision')
    if slot == 2:
        # The full three-metre door leaf is present in every base mode.  Keep
        # this decoration on that leaf, away from the east-west galleria.
        if variant == 1:
            for x in (-1.08, -0.62, 0.62, 1.08):
                detail.strip(x, 2.60, 0.040, 5.20, -0.145, 'metal_light')
        else:
            for x in (-0.76, 0.76):
                for z in (0.78, 2.65, 4.35):
                    detail.strip(x, z, 1.48, 0.065, -0.145, 'metal_light')
    elif variant == 1:
        width, bottom, top = (4.5, 1.0, 6.6) if mode == 0 else (6.18, .15, 8.15)
        for fraction in (-.375, -.125, .125, .375):
            detail.strip(width*fraction, (bottom+top)/2, .045, top-bottom,
                         -.0825, 'metal_light', probe_z=bottom+(top-bottom)*.32)
    else:
        width, bottom, top = (4.5, 1.0, 6.6) if mode == 0 else (6.18, .15, 8.15)
        for fraction in (.15, .35, .6, .85):
            detail.strip(0, bottom+(top-bottom)*fraction, width, .065,
                         -.0825, 'metal_light', probe_x=.2)
    return detail


_FAMILIES = {
    'BR-H': (_terrace, range(3), ('Retained Georgian entry',
                                'Narrow door stiles and fanlight cross rail',
                                'Broad door cross rails and finer fanlight')),
    'EA-H': (_kyoto, range(4), ('Retained Kyoto timber frontage',
                              'Open koshi cross-rail grid',
                              'Heavier low timber sash and fine upper rails')),
    'BR-A': (_british_apartment, range(5), ('Retained British shop frontage',
                                         'Vertical shop glazing and entry stiles',
                                         'Horizontal shop glazing and entry rails')),
    'EA-A': (_arcade_apartment, range(6), ('Retained Hong Kong arcade frontage',
                                        'Vertical timber shop glazing and entry stiles',
                                        'Horizontal timber shop glazing and entry rails')),
    'BR-T': (_classic_tower, range(5), ('Retained classic office glazing',
                                      'Slender vertical metal glazing strips',
                                      'Horizontal office panes and paired entry rails')),
    'EA-T': (_galleria_tower, range(5), ('Retained contemporary office glazing',
                                       'Grouped vertical metal glazing strips',
                                       'Horizontal lobby panes and paired door rails')),
}


def build_surface_assets(identity):
    """Return ``({1: {slot: Mesh}, 2: {slot: Mesh}}, JSON contract)``.

    Host indices and local backing planes come from the accepted deterministic
    studies.  This function generates attachment geometry only: it does not
    choose a random variant, evaluate a mode or instantiate a whole building.
    """
    if identity not in _FAMILIES:
        raise KeyError(f'Unknown third-batch building family: {identity!r}')
    factory, slots, titles = _FAMILIES[identity]
    parts = {1: {}, 2: {}}
    contract = {
        'schema': SCHEMA,
        'id': identity,
        'coordinates': 'Host-local metres; front -Y; translation only.',
        'base_modes': [0, 1, 2],
        'surface_variants': [0, 1, 2],
        'retained_source': 'Accepted original Study Surface; all infill and roof geometry retained.',
        'overlap_m': _OVERLAP,
        'variants': [{'index': 0, 'title': titles[0], 'hosts': []}],
    }
    for variant in (1, 2):
        hosts = []
        for slot in slots:
            if identity.endswith('T'):
                states = {mode: factory(variant, slot, mode) for mode in range(3)}
                parts[variant][slot] = {mode: detail.mesh for mode, detail in states.items()}
                hosts.append({'slot': slot, 'role': states[0].role,
                    'by_mode': {str(mode): detail.contract() for mode, detail in states.items()}})
            else:
                detail = factory(variant, slot)
                parts[variant][slot] = detail.mesh
                hosts.append(detail.contract())
        contract['variants'].append({'index': variant, 'title': titles[variant],
                                     'hosts': hosts})
    return parts, contract
