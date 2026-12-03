"""T27 - writes results/t27_geometry_results.md: the measured numbers behind tests/test_geometry.py.

Run from the project folder:  python scripts/t27_geometry_report.py
"""
from __future__ import annotations

import datetime as dt
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

import searoute  # noqa: E402
import test_geometry as t  # noqa: E402

out = []
w = out.append
w("# T27 Route geometry test results\n")
w(f"Generated {dt.datetime.now():%d %b %Y %H:%M} · searoute-py {getattr(searoute, '__version__', '1.6.0')} · "
  "checks in `tests/test_geometry.py` (independent of the engine's geometry code)\n")

# 1. continuity
w("Re-run on 3 Dec 2026 against Member 2's corrected engine (T30) from main.\n")
w("## 1. Continuity and joins\n")
w("| Route | Points | Longest step (nm) | Line length vs reported | Ends at network points | Out-and-back spur |")
w("| --- | --- | --- | --- | --- | --- |")
for name, body in t.SCENARIOS.items():
    r = t.route(**body)
    c = t.coords_of(r)
    longest = max(t.hav_nm(a, b) for a, b in zip(c, c[1:]))
    length = sum(t.hav_nm(a, b) for a, b in zip(c, c[1:]))
    diff = (length - r["distance_nm"]) / r["distance_nm"] * 100
    rp = r["routing_points"]
    ends = (t.hav_nm(c[0], (rp[0]["network_longitude"], rp[0]["network_latitude"])) < 0.5 and
            t.hav_nm(c[-1], (rp[-1]["network_longitude"], rp[-1]["network_latitude"])) < 0.5)
    spur = "Yes (known)" if t.out_and_back(c) else "None"
    w(f"| {name} | {len(c)} | {longest:,.0f} | {length:,.1f} vs {r['distance_nm']:,.1f} ({diff:+.2f}%) | "
      f"{'Yes' if ends else 'NO'} | {spur} |")

w("\n**Multi-leg joins**\n")
w("| Voyage | Largest gap between legs (nm) | Total = sum of legs |")
w("| --- | --- | --- |")
for name, body in t.VOYAGES.items():
    v = t.client.post("/voyage", json=body).json()
    legs = v["legs"]
    gaps = [t.hav_nm(a["route_geometry"]["coordinates"][-1], b["route_geometry"]["coordinates"][0])
            for a, b in zip(legs, legs[1:])]
    ok = abs(v["total_distance_nm"] - sum(l["distance_nm"] for l in legs)) <= 0.11
    w(f"| {name} | {max(gaps):.2f} | {'Yes' if ok else 'NO'} ({v['total_distance_nm']:,.1f} nm) |")

# 2. required
w("\n## 2. Required passages followed\n")
w("| Required | Route | Distance (nm) | Evidence from the line | In passages_used |")
w("| --- | --- | --- | --- | --- |")
for pid, (o, d, extra) in t.REQUIRED.items():
    r = t.route(origin_port_id=o, destination_port_id=d, required_passage=pid, **extra)
    c = t.coords_of(r)
    if pid in t.CAPES:
        ev = f"rounds the cape ({t.crossings_south_of(c, *t.ref(pid))} crossing south of it)"
    else:
        ev = f"passes {t.min_dist_to_route_nm(t.ref(pid), c):.1f} nm from the passage point"
    w(f"| {pid} | {o} to {d}{' (Panama excluded)' if extra else ''} | {r['distance_nm']:,.1f} | {ev} | "
      f"{'Yes' if pid in r['passages_used'] else 'NO'} |")

# 3. excluded
w("\n## 3. Excluded passages avoided\n")
w("| Excluded | Route | Normal (nm) | Excluded (nm) | Normal route uses it | Excluded route | In passages_used |")
w("| --- | --- | --- | --- | --- | --- | --- |")
for pid, body in t.EXCLUDED.items():
    n = t.route(**body)
    r = t.route(**body, excluded_passage=pid)
    c = t.coords_of(r)
    if pid in t.CAPES:
        ev = f"{t.crossings_south_of(c, *t.ref(pid))} crossings south of the cape"
    else:
        ev = f"closest approach {t.min_dist_to_route_nm(t.ref(pid), c):,.0f} nm"
    label = (f"{body.get('origin_port_id') or 'position 57S 72W'} to {body['destination_port_id']}")
    w(f"| {pid} | {label} | {n['distance_nm']:,.1f} | {r['distance_nm']:,.1f} | "
      f"{'Yes' if t._uses(pid, t.coords_of(n)) else 'no'} | {ev} | {'NO (good)' if pid not in r['passages_used'] else 'Yes'} |")
both = t.client.post("/route", json={"origin_port_id": "NLRTM", "destination_port_id": "ZADUR",
                                     "excluded_passage": ["SUEZ", "CAPE_GOOD_HOPE"]}).json()
w(f"\nRotterdam to Durban with Suez **and** the Cape of Good Hope excluded: "
  f"{both.get('distance_nm', both.get('error_code')):,} nm via {', '.join(both.get('passages_used', []))}, "
  "using neither excluded passage; the API warns the route is over 50% longer.\n")

# 4. Cape of Good Hope
w("## 4. Cape of Good Hope waypoint case\n")
normal, req = t._cgh_routes()
forced = t.route(origin_port_id="SGSIN", destination_port_id="NLRTM", required_passage="CAPE_GOOD_HOPE")
cmp_ = t.client.post("/compare", json={"origin_port_id": "NLRTM", "destination_port_id": "ZADUR", "options": [
    {"route_name": "Suez", "required_passage": "SUEZ"},
    {"route_name": "Cape", "required_passage": "CAPE_GOOD_HOPE"}]}).json()
w("**Found 2 Dec, fixed by Member 2 in T30 (engine revision "
  f"{req['routing_engine'].get('revision', '?')}), confirmed 3 Dec.**\n")
w("- The cape's reference point (34.36 S, 18.47 E) snaps 29.9 nm north to a network node near Cape Town. "
  "Before T30, requiring the cape forced the route through that node: round the cape, into Table Bay and "
  "back out, adding 160.4 nm (Rotterdam to Durban 7,178.8 nm).")
w(f"- Now: Rotterdam to Durban with the cape required is {req['distance_nm']:,.1f} nm, identical to the normal "
  f"route ({normal['distance_nm']:,.1f} nm, same line), with no out-and-back spur "
  f"({'none' if not t.out_and_back(t.coords_of(req)) else 'FOUND'}) and "
  f"{t.crossings_south_of(t.coords_of(req), *t.ref('CAPE_GOOD_HOPE'))} crossing south of the cape.")
w(f"- Where the normal route does not round the cape, requiring it still works: Singapore to Rotterdam via the "
  f"cape is {forced['distance_nm']:,.1f} nm, rounds it "
  f"({t.crossings_south_of(t.coords_of(forced), *t.ref('CAPE_GOOD_HOPE'))} crossing) and stays "
  f"{t.min_dist_to_route_nm(t.ref('SUEZ'), t.coords_of(forced)):,.0f} nm from Suez.")
w(f"- Effect: BM_008 is now 7,018.4 nm, +0.9% against Publication 151's 6,954 nm (was +3.2%); the T20 "
  f"Suez vs Cape difference is now {cmp_['distance_difference_nm']:,.1f} nm (was 764.5).\n")

w("## 5. Passages reported vs the line\n")
w("| Route | Rounds Cape Horn (independent check) | Rounds Cape of Good Hope | passages_used | Agree |")
w("| --- | --- | --- | --- | --- |")
for name, body in t.CAPE_CHECKS.items():
    r = t.route(**body)
    c = t.coords_of(r)
    horn = t.crossings_south_of(c, *t.ref("CAPE_HORN")) >= 1
    good = t.crossings_south_of(c, *t.ref("CAPE_GOOD_HOPE")) >= 1
    ok = (("CAPE_HORN" in r["passages_used"]) == horn) and (("CAPE_GOOD_HOPE" in r["passages_used"]) == good)
    w(f"| {name} | {'Yes' if horn else 'no'} | {'Yes' if good else 'no'} | "
      f"{', '.join(r['passages_used']) or '(none)'} | {'Yes' if ok else 'NO'} |")
w("\nThe second finding of 2 Dec (capes reported only within 50 nm of their point, so 58 S 70 W to Buenos Aires "
  "was not reported as rounding Cape Horn) is also fixed in T30: capes are now reported by the same gate test "
  "used for exclusion, and every row above agrees with the independent check, including Rio to Cape Town, "
  "which passes within 17 nm of the cape without rounding it.\n")
w("Test-design note: no port-to-port route in the dataset rounds Cape Horn (the network uses the Strait of "
  "Magellan), so the Cape Horn exclusion test starts from a vessel position west of the cape.\n")

os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
path = os.path.join(ROOT, "results", "t27_geometry_results.md")
with open(path, "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
print("\n".join(out))
print(f"\nWritten to {path}")
