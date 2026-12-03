"""T27 - Route geometry tests (Member 3).

Independent review of the routes the API returns. These tests only use:
  * the API's responses (through the real HTTP layer), and
  * the passage reference points in the course workbook,
with their own distance maths below. They do NOT import the engine's geometry
helpers (geo.py, gates.py), so a mistake there cannot hide a mistake here.

Covers:
  1. Route continuity and joins (no gaps, jumps or broken leg/waypoint joins)
  2. Required passages are actually followed
  3. Excluded passages are actually avoided
  4. The Cape of Good Hope waypoint case

Run:  python -m pytest tests/test_geometry.py -v
Report: python scripts/t27_geometry_report.py
"""
from __future__ import annotations

import math

import pytest
from fastapi.testclient import TestClient

from voyage_planner.api import app

client = TestClient(app)

# ---------------------------------------------------------------- independent geometry helpers
EARTH_NM = 3440.065


def hav_nm(a, b) -> float:
    """Great-circle distance in nautical miles between two [lon, lat] points."""
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_NM * math.asin(min(1.0, math.sqrt(h)))


def wrap(lon: float) -> float:
    return (lon + 180.0) % 360.0 - 180.0


def min_dist_to_route_nm(point, coords, step_nm: float = 5.0) -> float:
    """Closest approach of a route to a point, sampling each segment every few miles."""
    best = float("inf")
    for a, b in zip(coords, coords[1:]):
        n = max(1, int(hav_nm(a, b) / step_nm))
        dlon = wrap(b[0] - a[0])
        for i in range(n + 1):
            t = i / n
            p = (a[0] + dlon * t, a[1] + (b[1] - a[1]) * t)
            best = min(best, hav_nm(p, point))
    return best


def crossings_south_of(coords, meridian: float, cape_lat: float) -> int:
    """How many times the route crosses a cape's meridian south of the cape (i.e. rounds it)."""
    count = 0
    for a, b in zip(coords, coords[1:]):
        da, db = wrap(a[0] - meridian), wrap(b[0] - meridian)
        if da == 0 or db == 0 or (da > 0) != (db > 0):
            # A sign change far from the meridian is the opposite meridian (the date line side
            # of the globe), not a crossing of the cape's own meridian.
            if abs(da) > 90 or abs(db) > 90:
                continue
            t = da / (da - db) if da != db else 0.0
            lat = a[1] + (b[1] - a[1]) * t
            if lat < cape_lat:
                count += 1
    return count


def out_and_back(coords, tol_nm: float = 0.5):
    """Indexes k where the route goes A -> B -> A (a spur it immediately reverses out of)."""
    return [k for k in range(1, len(coords) - 1) if hav_nm(coords[k - 1], coords[k + 1]) <= tol_nm
            and hav_nm(coords[k - 1], coords[k]) > tol_nm]


# ---------------------------------------------------------------- reference data (workbook, via the API)
PASSAGES = {p["passage_id"]: p for p in client.get("/passages").json()}
CAPES = {"CAPE_HORN", "CAPE_GOOD_HOPE"}
NEAR_NM = 50      # a route "uses" a canal/strait if it passes within this distance of its point
FAR_NM = 100      # an excluded canal/strait must be at least this far from the route


def ref(pid):
    p = PASSAGES[pid]
    return (p["longitude"], p["latitude"])


def route(**body):
    r = client.post("/route", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def coords_of(result):
    g = result["route_geometry"]
    assert g["type"] == "LineString"
    return g["coordinates"]


# ---------------------------------------------------------------- scenarios
SCENARIOS = {
    "BM_001 Singapore-Hong Kong": dict(origin_port_id="SGSIN", destination_port_id="HKHKG"),
    "BM_002 Rotterdam-Hamburg": dict(origin_port_id="NLRTM", destination_port_id="DEHAM"),
    "BM_003 Singapore-Rotterdam": dict(origin_port_id="SGSIN", destination_port_id="NLRTM"),
    "BM_004 Houston-Rotterdam": dict(origin_port_id="USHOU", destination_port_id="NLRTM"),
    "BM_005 Houston-Tocopilla via Panama": dict(origin_port_id="USHOU", destination_port_id="CLTOQ",
                                                required_passage="PANAMA"),
    "BM_006 Houston-Tocopilla via Cape Horn": dict(origin_port_id="USHOU", destination_port_id="CLTOQ",
                                                   required_passage="CAPE_HORN", excluded_passage="PANAMA"),
    "BM_007 Rotterdam-Durban via Suez": dict(origin_port_id="NLRTM", destination_port_id="ZADUR",
                                             required_passage="SUEZ"),
    "BM_008 Rotterdam-Durban via Cape": dict(origin_port_id="NLRTM", destination_port_id="ZADUR",
                                             required_passage="CAPE_GOOD_HOPE"),
    "BM_009 POS_001-Singapore": dict(origin_position_id="POS_001", destination_port_id="SGSIN"),
    "Position 35N 40W-Rotterdam": dict(origin_coordinates={"latitude": 35.0, "longitude": -40.0},
                                       destination_port_id="NLRTM"),
    "Shanghai-Rotterdam (Arctic stays blocked)": dict(origin_port_id="CNSHA", destination_port_id="NLRTM"),
    "Sydney-Valparaiso (Pacific crossing)": dict(origin_port_id="AUSYD", destination_port_id="CLVAP"),
    "Singapore-Rotterdam excl. Suez and Panama": dict(origin_port_id="SGSIN", destination_port_id="NLRTM",
                                                      excluded_passage=["SUEZ", "PANAMA"]),
}


@pytest.fixture(scope="module")
def results():
    return {name: route(**body) for name, body in SCENARIOS.items()}


# ================================================================ 1. continuity and joins
@pytest.mark.parametrize("name", SCENARIOS)
def test_geometry_is_valid_linestring(results, name):
    c = coords_of(results[name])
    assert len(c) >= 2
    for lon, lat in c:
        assert math.isfinite(lon) and math.isfinite(lat)
        assert -90 <= lat <= 90
        assert -540 <= lon <= 540          # searoute may leave longitudes unwrapped at the date line


@pytest.mark.parametrize("name", SCENARIOS)
def test_no_gaps_or_jumps(results, name):
    """No two consecutive points further apart than the longest open-ocean network edge allows."""
    c = coords_of(results[name])
    longest = max(hav_nm(a, b) for a, b in zip(c, c[1:]))
    assert longest < 1500, f"{name}: a {longest:.0f} nm jump between consecutive points"


@pytest.mark.parametrize("name", SCENARIOS)
def test_geometry_length_matches_reported_distance(results, name):
    r = results[name]
    length = sum(hav_nm(a, b) for a, b in zip(coords_of(r), coords_of(r)[1:]))
    assert length == pytest.approx(r["distance_nm"], rel=0.01), \
        f"{name}: line length {length:.1f} nm vs reported {r['distance_nm']} nm"


@pytest.mark.parametrize("name", SCENARIOS)
def test_line_starts_and_ends_at_reported_network_points(results, name):
    r = results[name]
    c = coords_of(r)
    rp = r["routing_points"]
    start = (rp[0]["network_longitude"], rp[0]["network_latitude"])
    end = (rp[-1]["network_longitude"], rp[-1]["network_latitude"])
    assert hav_nm(c[0], start) < 0.5 and hav_nm(c[-1], end) < 0.5


@pytest.mark.parametrize("name", SCENARIOS)
def test_reported_snap_distance_is_correct(results, name):
    """The snap distance the API reports matches the real gap between requested and network point."""
    for p in results[name]["routing_points"]:
        gap = hav_nm((p["requested_longitude"], p["requested_latitude"]),
                     (p["network_longitude"], p["network_latitude"]))
        assert gap == pytest.approx(p["snap_distance_nm"], abs=0.15)


@pytest.mark.parametrize("name", SCENARIOS)
def test_no_out_and_back_spurs(results, name):
    assert not out_and_back(coords_of(results[name])), f"{name} reverses back along itself"


@pytest.mark.parametrize("name", [n for n, b in SCENARIOS.items() if b.get("required_passage")])
def test_required_passage_adds_no_artificial_stop(results, name):
    """Since T30 a required passage is met by the route itself, not by forcing a waypoint:
    no invented routing point, and the route is one piece whose leg distances add up."""
    r = results[name]
    assert [p["role"] for p in r["routing_points"]] == ["origin", "destination"]
    assert sum(r["distance_by_leg_nm"]) == pytest.approx(r["distance_nm"], abs=0.11)


@pytest.mark.parametrize("stops", [["LKCMB"], ["LKCMB", "ZADUR"]])
def test_user_stops_join_on_the_line(stops):
    """Stops the user asks for are real joins: the line passes through each stop's network point,
    and the per-stop distances add up to the total."""
    r = route(origin_port_id="SGSIN", destination_port_id="NLRTM", intermediate_stops=stops)
    c = coords_of(r)
    for p in r["routing_points"][1:-1]:
        node = (p["network_longitude"], p["network_latitude"])
        assert min(hav_nm(node, x) for x in c) < 0.5, f"line misses stop {p['id']}"
    assert len(r["distance_by_leg_nm"]) == len(stops) + 1
    assert sum(r["distance_by_leg_nm"]) == pytest.approx(r["distance_nm"], abs=0.11)


VOYAGES = {
    "BM_010 Singapore-Hong Kong-Colombo-Durban": {"legs": [
        {"origin_port_id": "SGSIN", "destination_port_id": "HKHKG"},
        {"origin_port_id": "HKHKG", "destination_port_id": "LKCMB"},
        {"origin_port_id": "LKCMB", "destination_port_id": "ZADUR"}]},
    "Brief: Houston-Tocopilla (Panama)-Durban (Cape Horn)": {"legs": [
        {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"},
        {"origin_port_id": "CLTOQ", "destination_port_id": "ZADUR", "required_passage": "CAPE_HORN"}]},
}


@pytest.mark.parametrize("name", VOYAGES)
def test_voyage_legs_join_end_to_start(name):
    r = client.post("/voyage", json=VOYAGES[name])
    assert r.status_code == 200, r.text
    legs = r.json()["legs"]
    for prev, nxt in zip(legs, legs[1:]):
        gap = hav_nm(prev["route_geometry"]["coordinates"][-1], nxt["route_geometry"]["coordinates"][0])
        assert gap < 0.5, f"leg {prev['leg_number']} ends {gap:.1f} nm from where leg {nxt['leg_number']} starts"
    assert r.json()["total_distance_nm"] == pytest.approx(sum(l["distance_nm"] for l in legs), abs=0.11)


# ================================================================ 2. required passages followed
REQUIRED = {
    "PANAMA": ("USHOU", "CLTOQ", {}),
    "SUEZ": ("NLRTM", "SGSIN", {}),
    "GIBRALTAR": ("NLRTM", "EGPSD", {}),
    "MALACCA": ("LKCMB", "HKHKG", {}),
    "CAPE_HORN": ("USHOU", "CLTOQ", {"excluded_passage": "PANAMA"}),
    "CAPE_GOOD_HOPE": ("NLRTM", "ZADUR", {}),
}


@pytest.mark.parametrize("pid", REQUIRED)
def test_required_passage_is_followed(pid):
    o, d, extra = REQUIRED[pid]
    r = route(origin_port_id=o, destination_port_id=d, required_passage=pid, **extra)
    c = coords_of(r)
    if pid in CAPES:
        lon, lat = ref(pid)
        assert crossings_south_of(c, lon, lat) >= 1, f"route never rounds {pid}"
    else:
        near = min_dist_to_route_nm(ref(pid), c)
        assert near <= NEAR_NM, f"route passes {near:.0f} nm from {pid}"
    assert pid in r["passages_used"]


def test_required_passage_on_a_route_that_would_not_use_it():
    """Singapore-Rotterdam normally goes via Suez; requiring the Cape must really go round Africa."""
    r = route(origin_port_id="SGSIN", destination_port_id="NLRTM", required_passage="CAPE_GOOD_HOPE")
    lon, lat = ref("CAPE_GOOD_HOPE")
    assert crossings_south_of(coords_of(r), lon, lat) >= 1
    assert min_dist_to_route_nm(ref("SUEZ"), coords_of(r)) > FAR_NM


# ================================================================ 3. excluded passages avoided
# Each route below uses the passage when nothing is excluded (checked first), so the
# exclusion test cannot pass by accident. No port-to-port route in the dataset rounds
# Cape Horn (the network uses the Strait of Magellan), so that case starts from a vessel
# position in the Pacific just west of the cape.
WEST_OF_HORN = {"latitude": -57.0, "longitude": -72.0}
EXCLUDED = {
    "SUEZ": dict(origin_port_id="NLRTM", destination_port_id="SGSIN"),
    "PANAMA": dict(origin_port_id="USHOU", destination_port_id="CLTOQ"),
    "GIBRALTAR": dict(origin_port_id="NLRTM", destination_port_id="EGPSD"),
    "MALACCA": dict(origin_port_id="LKCMB", destination_port_id="HKHKG"),
    "CAPE_GOOD_HOPE": dict(origin_port_id="NLRTM", destination_port_id="ZADUR"),
    "CAPE_HORN": dict(origin_coordinates=WEST_OF_HORN, destination_port_id="ARBUE"),
}


def _uses(pid, coords) -> bool:
    if pid in CAPES:
        return crossings_south_of(coords, *ref(pid)) >= 1
    return min_dist_to_route_nm(ref(pid), coords) <= NEAR_NM


@pytest.mark.parametrize("pid", EXCLUDED)
def test_excluded_passage_is_avoided(pid):
    normal = route(**EXCLUDED[pid])
    assert _uses(pid, coords_of(normal)), f"test route does not use {pid} even when nothing is excluded"
    r = route(**EXCLUDED[pid], excluded_passage=pid)
    c = coords_of(r)
    if pid in CAPES:
        lon, lat = ref(pid)
        assert crossings_south_of(c, lon, lat) == 0, f"route still rounds {pid}"
    else:
        far = min_dist_to_route_nm(ref(pid), c)
        assert far > FAR_NM, f"route passes {far:.0f} nm from excluded {pid}"
    assert pid not in r["passages_used"]
    assert r["distance_nm"] >= normal["distance_nm"] - 0.1      # avoiding something never shortens it


def test_rounding_a_cape_far_south_is_still_reported():
    """Fixed in T30: capes used to be reported only within 50 nm of their point."""
    r = route(origin_coordinates={"latitude": -58.0, "longitude": -70.0}, destination_port_id="ARBUE")
    assert crossings_south_of(coords_of(r), *ref("CAPE_HORN")) >= 1
    assert "CAPE_HORN" in r["passages_used"]


CAPE_CHECKS = {
    **SCENARIOS,
    "58S 70W-Buenos Aires (far south of Cape Horn)": dict(
        origin_coordinates={"latitude": -58.0, "longitude": -70.0}, destination_port_id="ARBUE"),
    "Rio-Cape Town (passes near the Cape without rounding it)": dict(
        origin_port_id="BRRIO", destination_port_id="ZACPT"),
}


@pytest.mark.parametrize("name", CAPE_CHECKS)
def test_reported_capes_agree_with_the_line(name):
    """passages_used names a cape exactly when this independent check sees the line round it."""
    r = route(**CAPE_CHECKS[name])
    for cape in CAPES:
        rounds = crossings_south_of(coords_of(r), *ref(cape)) >= 1
        assert (cape in r["passages_used"]) == rounds, f"{name}: {cape} rounded={rounds}, " \
                                                       f"reported={cape in r['passages_used']}"


def test_excluding_both_ways_round_africa_never_uses_either():
    """Suez and the Cape both excluded: either a clear error or a route that uses neither."""
    r = client.post("/route", json={"origin_port_id": "NLRTM", "destination_port_id": "ZADUR",
                                    "excluded_passage": ["SUEZ", "CAPE_GOOD_HOPE"]})
    if r.status_code != 200:
        assert r.json()["error_code"] == "ROUTE_NOT_FOUND"
        return
    c = coords_of(r.json())
    lon, lat = ref("CAPE_GOOD_HOPE")
    assert crossings_south_of(c, lon, lat) == 0
    assert min_dist_to_route_nm(ref("SUEZ"), c) > FAR_NM


def test_same_passage_required_and_excluded_is_an_error():
    r = client.post("/route", json={"origin_port_id": "USHOU", "destination_port_id": "CLTOQ",
                                    "required_passage": "PANAMA", "excluded_passage": "PANAMA"})
    assert r.status_code == 400 and r.json()["status"] == "error"


# ================================================================ 4. Cape of Good Hope waypoint case
#
# The Cape of Good Hope reference point (34.36 S, 18.47 E) is 29.9 nm from the nearest network
# node, which lies near Cape Town (33.86 S, 18.43 E), north of the cape. Until T30, requiring the
# cape forced the route through that node: it rounded the cape, turned into Table Bay and came
# back out, adding 160.4 nm (found by these tests on 2 Dec). Since T30 the engine checks whether
# the route rounds the cape instead of forcing a waypoint. These tests keep the fix in place.

def _cgh_routes():
    normal = route(origin_port_id="NLRTM", destination_port_id="ZADUR")
    required = route(origin_port_id="NLRTM", destination_port_id="ZADUR", required_passage="CAPE_GOOD_HOPE")
    return normal, required


def test_cgh_normal_route_already_rounds_the_cape():
    normal, _ = _cgh_routes()
    assert crossings_south_of(coords_of(normal), *ref("CAPE_GOOD_HOPE")) >= 1
    assert "CAPE_GOOD_HOPE" in normal["passages_used"]


def test_cgh_required_route_is_the_normal_route():
    """No detour: when the normal route already rounds the cape, requiring it changes nothing."""
    normal, req = _cgh_routes()
    assert req["distance_nm"] == normal["distance_nm"] == pytest.approx(7018.4, abs=0.1)
    assert coords_of(req) == coords_of(normal)
    assert crossings_south_of(coords_of(req), *ref("CAPE_GOOD_HOPE")) >= 1


def test_cgh_required_route_has_no_table_bay_spur():
    _, req = _cgh_routes()
    assert not out_and_back(coords_of(req))
    cape_town_node = (18.428192, -33.862433)
    assert min(hav_nm(cape_town_node, x) for x in coords_of(req)) > 20     # no longer visits Table Bay


def test_cgh_snap_no_longer_affects_the_route():
    """The 29.9 nm snap of the cape's reference point is no longer a routing point or a warning."""
    _, req = _cgh_routes()
    assert all(p["role"] != "required_passage" for p in req["routing_points"])
    assert not any("29.9" in w for w in req["warnings"])
