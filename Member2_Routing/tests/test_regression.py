"""T29 - Regression tests (Member 3).

Pins known-good results so that a later change cannot alter them without someone noticing.
The benchmark tests in test_engine.py allow ±100 to ±300 nm (the course tolerance), which is
far too loose to catch drift; here every recorded result must match to 0.1 nm.

Recorded values come from earlier team runs: the midterm (12 Nov), the tracker notes for
T05-T08 and T18, and results/t20_comparisons.md. Two were changed on purpose on 3 Dec by
Member 2's T30 fix (BM_008 and the Suez vs Cape comparison); see results/t29_regression_results.md. If a change is intended, update the value
here AND note why in results/t29_regression_results.md.

Run:  python -m pytest tests/test_regression.py -v
"""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from voyage_planner.api import app

client = TestClient(app)
TOL = 0.1   # nautical miles


def post(path, body):
    r = client.post(path, json=body)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- environment
def test_routing_environment_unchanged():
    r = post("/route", {"origin_port_id": "SGSIN", "destination_port_id": "HKHKG"})
    e = r["routing_engine"]
    assert (e["name"], e["version"]) == ("searoute-py", "1.6.0")
    assert (e["network_nodes"], e["network_edges"]) == (9708, 15970)
    assert e["default_restrictions"] == ["northwest"]
    assert r["calculation_version"] == "0.1.0"
    assert e["revision"] == "0.1.0-t30.2"          # Member 2's corrected engine (T30), 3 Dec


def test_reference_data_unchanged():
    assert len(client.get("/ports").json()) == 29
    assert len(client.get("/passages").json()) == 6
    assert len(client.get("/positions").json()) == 6


# ---------------------------------------------------------------- single routes
ROUTES = [
    # (label, request, recorded distance_nm)
    ("BM_001", {"origin_port_id": "SGSIN", "destination_port_id": "HKHKG"}, 1438.8),
    ("BM_002", {"origin_port_id": "NLRTM", "destination_port_id": "DEHAM"}, 297.7),
    ("BM_003", {"origin_port_id": "SGSIN", "destination_port_id": "NLRTM"}, 8368.2),
    ("BM_004", {"origin_port_id": "USHOU", "destination_port_id": "NLRTM"}, 5041.2),
    ("BM_005", {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"}, 3594.3),
    ("BM_006", {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "CAPE_HORN",
                "excluded_passage": "PANAMA"}, 9972.6),
    ("BM_007", {"origin_port_id": "NLRTM", "destination_port_id": "ZADUR", "required_passage": "SUEZ"}, 7943.3),
    ("BM_008", {"origin_port_id": "NLRTM", "destination_port_id": "ZADUR",
                "required_passage": "CAPE_GOOD_HOPE"}, 7018.4),     # was 7,178.8 before the T30 fix (Table Bay detour)
    ("BM_009", {"origin_position_id": "POS_001", "destination_port_id": "SGSIN"}, 720.8),
    ("T06 Singapore-Rotterdam excl. Suez+Panama", {"origin_port_id": "SGSIN", "destination_port_id": "NLRTM",
                                                   "excluded_passage": ["SUEZ", "PANAMA"]}, 11856.3),
    ("T07 35N 40W-Rotterdam", {"origin_coordinates": {"latitude": 35.0, "longitude": -40.0},
                               "destination_port_id": "NLRTM"}, 2174.9),
    ("T07 35N 40W-Rotterdam excl. Suez+Panama", {"origin_coordinates": {"latitude": 35.0, "longitude": -40.0},
                                                 "destination_port_id": "NLRTM",
                                                 "excluded_passage": ["SUEZ", "PANAMA"]}, 2174.9),
    ("Arctic stays blocked: Shanghai-Rotterdam", {"origin_port_id": "CNSHA", "destination_port_id": "NLRTM"}, 10575.9),
    ("Rotterdam-Durban, no constraint", {"origin_port_id": "NLRTM", "destination_port_id": "ZADUR"}, 7018.4),
    ("Panama excluded: Houston-Tocopilla", {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ",
                                            "excluded_passage": "PANAMA"}, 9773.2),
    ("Cape of Good Hope forced: Singapore-Rotterdam", {"origin_port_id": "SGSIN", "destination_port_id": "NLRTM",
                                                       "required_passage": "CAPE_GOOD_HOPE"}, 11856.3),
    ("Alias: Gibraltar by GIGIB", {"origin_port_id": "GIGIB", "destination_port_id": "NLRTM"}, 1393.4),
]


@pytest.mark.parametrize("label, body, recorded", ROUTES, ids=[r[0] for r in ROUTES])
def test_route_distance_unchanged(label, body, recorded):
    assert post("/route", body)["distance_nm"] == pytest.approx(recorded, abs=TOL)


# ---------------------------------------------------------------- voyages and comparisons
def test_bm010_voyage_unchanged():
    v = post("/voyage", {"legs": [{"origin_port_id": "SGSIN", "destination_port_id": "HKHKG"},
                                  {"origin_port_id": "HKHKG", "destination_port_id": "LKCMB"},
                                  {"origin_port_id": "LKCMB", "destination_port_id": "ZADUR"}]})
    assert [l["distance_nm"] for l in v["legs"]] == pytest.approx([1438.8, 3037.9, 3794.3], abs=TOL)
    assert v["total_distance_nm"] == pytest.approx(8271.0, abs=TOL)


def test_brief_example_voyage_unchanged():
    v = post("/voyage", {"legs": [
        {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"},
        {"origin_port_id": "CLTOQ", "destination_port_id": "ZADUR", "required_passage": "CAPE_HORN"}]})
    assert [l["distance_nm"] for l in v["legs"]] == pytest.approx([3594.3, 7057.9], abs=TOL)
    assert v["total_distance_nm"] == pytest.approx(10652.2, abs=TOL)


@pytest.mark.parametrize("o, d, a, b, difference", [
    ("USHOU", "CLTOQ", {"required_passage": "PANAMA"},
     {"required_passage": "CAPE_HORN", "excluded_passage": "PANAMA"}, 6378.3),
    ("NLRTM", "ZADUR", {"required_passage": "SUEZ"}, {"required_passage": "CAPE_GOOD_HOPE"}, 924.9),   # was 764.5 before T30
], ids=["T20 Panama vs Cape Horn", "T20 Suez vs Cape of Good Hope"])
def test_t20_comparison_unchanged(o, d, a, b, difference):
    c = post("/compare", {"origin_port_id": o, "destination_port_id": d,
                          "options": [{"route_name": "A", **a}, {"route_name": "B", **b}]})
    assert c["distance_difference_nm"] == pytest.approx(difference, abs=TOL)


# ---------------------------------------------------------------- behaviour that must not change
def test_same_request_same_result():
    body = {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"}
    a, b = post("/route", body), post("/route", body)
    assert (a["route_id"], a["distance_nm"], a["route_geometry"]) == (b["route_id"], b["distance_nm"],
                                                                      b["route_geometry"])


def test_passages_used_unchanged():
    assert post("/route", {"origin_port_id": "SGSIN", "destination_port_id": "NLRTM"})["passages_used"] == \
        ["MALACCA", "SUEZ", "GIBRALTAR"]


def test_snap_warnings_still_shown():
    w = " ".join(post("/route", {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ"})["warnings"])
    assert "Academic estimate; not for navigation." in w and "114.2" in w
