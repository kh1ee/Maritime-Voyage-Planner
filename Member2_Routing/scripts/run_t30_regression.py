"""Reproduce the two T30 defects and verify corrected engine behavior.

The old required-waypoint result is calculated with the original library
configuration, not hard-coded. The proximity rule is simulated only as
historical diagnostic evidence, never used in the corrected engine.
"""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import searoute as sr
from voyage_planner import VoyagePlanner
from voyage_planner.gates import gate_for
from voyage_planner.geo import haversine_nm, distance_to_path_nm


def main():
    planner = VoyagePlanner()
    origin = planner.data.ports['NLRTM']
    destination = planner.data.ports['ZADUR']
    cape = planner.data.passages['CAPE_GOOD_HOPE']
    o = (origin.approach_longitude, origin.approach_latitude)
    d = (destination.approach_longitude, destination.approach_latitude)
    c = (cape.longitude, cape.latitude)
    parts = [sr.searoute(a, b, units='naut', restrictions=['northwest'], append_orig_dest=False)
             for a, b in ((o, c), (c, d))]
    old = round(sum(round(float(f['properties']['length']), 1) for f in parts), 1)
    node = parts[0]['geometry']['coordinates'][-1]
    snap = round(haversine_nm(c, tuple(node)), 1)
    base = planner.port_to_port('NLRTM', 'ZADUR')
    required = planner.port_to_port('NLRTM', 'ZADUR', required_passage='CAPE_GOOD_HOPE')
    excluded = planner.port_to_port('NLRTM', 'ZADUR', excluded_passage='CAPE_GOOD_HOPE')
    assert required['distance_nm'] == base['distance_nm']
    assert required['route_geometry'] == base['route_geometry']
    assert required['distance_nm'] < old
    assert gate_for(cape).crossed_by(required['route_geometry']['coordinates'])
    assert not gate_for(cape).crossed_by(excluded['route_geometry']['coordinates'])
    assert 'SUEZ' in excluded['passages_used']

    def diagnostic(response, passage_id):
        gate = gate_for(planner.data.passages[passage_id])
        coords = response['route_geometry']['coordinates']
        gap, _ = distance_to_path_nm((gate.meridian, gate.lat_limit), coords)
        return {'closest_approach_nm': round(gap, 2), 'old_proximity_label': gap <= 50,
                'gate_encounter': gate.crossed_by(coords), 'new_passages_used': response['passages_used'],
                'route': response}

    near = diagnostic(planner.port_to_port('BRRIO', 'ZACPT'), 'CAPE_GOOD_HOPE')
    far_req = {'origin_coordinates': {'longitude': -70, 'latitude': -60.0001},
               'destination_coordinates': {'longitude': -63.040836, 'latitude': -60.00003}}
    far = diagnostic(planner.route(far_req), 'CAPE_HORN')
    far_excluded = diagnostic(planner.route(dict(far_req, excluded_passage='CAPE_HORN')), 'CAPE_HORN')
    assert near['old_proximity_label'] and not near['gate_encounter']
    assert 'CAPE_GOOD_HOPE' not in near['new_passages_used']
    assert not far['old_proximity_label'] and far['gate_encounter']
    assert 'CAPE_HORN' in far['new_passages_used']
    assert not far_excluded['gate_encounter'] and 'CAPE_HORN' not in far_excluded['new_passages_used']
    results = {'engine': planner.backend.engine_info(), 'old_waypoint_distance_nm': old,
               'old_waypoint_snap_nm': snap, 'old_waypoint_node': list(node),
               'removed_detour_nm': round(old - required['distance_nm'], 1),
               'unconstrained': base, 'required_good_hope': required, 'excluded_good_hope': excluded,
               'near_cape_false_positive': near, 'far_south_false_negative': far,
               'far_south_excluded': far_excluded}
    folder = ROOT / 'results'
    folder.mkdir(exist_ok=True)
    (folder / 't30_regression.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
    text = f'''# T30 defect regression — corrected routing engine

All figures below were calculated using the supplied workbook and searoute 1.6.0 network.
The old forced-waypoint result was reproduced separately with the original library calls.

| Rotterdam → Durban case | Distance (NM) | Result |
|---|---:|---|
| Old mandatory cape waypoint | {old:,.1f} | Historical detour; waypoint snapped {snap:.1f} NM north to {list(node)} |
| Corrected unconstrained | {base['distance_nm']:,.1f} | Cape gate detected |
| Corrected required Cape of Good Hope | {required['distance_nm']:,.1f} | Identical geometry; requirement verified |
| Corrected excluded Cape of Good Hope | {excluded['distance_nm']:,.1f} | Suez alternative; no gate encounter |

**Removed unnecessary distance: {results['removed_detour_nm']:.1f} NM.**

| Passage detection case | Closest approach (NM) | Old proximity rule | Gate encounter | New result |
|---|---:|---|---|---|
| Rio → Cape Town | {near['closest_approach_nm']:.2f} | Detected | No | Cape not reported |
| Actual far-south network edge, Cape Horn | {far['closest_approach_nm']:.2f} | Missed | Yes | Cape reported |
| Same far-south endpoints, Cape Horn excluded | {far_excluded['closest_approach_nm']:.2f} | Diagnostic only | No | Cape not reported |

All assertions passed. These checks establish compliance with the team's modelled gate definition, not real-world navigational clearance.
The independently published NGA percentage discrepancy reported by the team (3.2% → 0.9%) has not been independently re-verified here.
See `t30_regression.json` for full route geometries and passage evidence.
'''
    (folder / 't30_regression.md').write_text(text, encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
