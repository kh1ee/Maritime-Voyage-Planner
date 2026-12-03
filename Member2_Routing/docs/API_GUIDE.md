# Voyage Planner API guide (T33)

**Owner:** Member 3 · **Version:** 3 Dec 2026, calculation version 0.1.0, routing engine revision 0.1.0-t30.2

The Voyage Planner application programming interface (API) is a web service that returns maritime distances and routes. It follows the course `API_SPECIFICATION.md`. Every answer is calculated by the routing engine on the searoute-py 1.6.0 sea-lane network; nothing is estimated. Results are academic estimates and **not for navigation**.

## 1. Getting started

| Where | Address |
| --- | --- |
| Hosted | `https://maritime-voyage-planner.onrender.com` (may take up to a minute to wake after being idle) |
| On your computer | Run `uvicorn voyage_planner.api:app --port 8000` in the `Member2_Routing` folder, then use `http://127.0.0.1:8000` |
| Interactive documentation | Add `/docs` to either address: every endpoint with ready-made examples you can run |

Quick test:

```
curl https://maritime-voyage-planner.onrender.com/health
→ {"status": "ok", "calculation_version": "0.1.0"}
```

From Python:

```python
import requests

API = "http://127.0.0.1:8000"
result = requests.post(f"{API}/route", json={
    "origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"}, timeout=90).json()

if result["status"] == "success":
    print(result["distance_nm"], result["passages_used"], result["warnings"])
else:
    print(result["error_code"], result["message"])
```

## 2. Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Service running, calculation version |
| GET | `/ports` | All 29 ports, with approach points, aliases and data-review flags |
| GET | `/passages` | The 6 passages and whether each can be required or excluded |
| GET | `/positions` | The 6 synthetic vessel positions |
| POST | `/route` | One route: port or position to port, with optional passages or stops |
| POST | `/voyage` | Several legs: distance of each leg and the total |
| POST | `/compare` | 2 to 6 alternative routes between the same two points, and the difference |

## 3. Common rules

**Locations.** Each origin and destination is given in exactly one of three ways:

| Field | Example | Notes |
| --- | --- | --- |
| `origin_port_id` / `destination_port_id` | `"SGSIN"` | Port identifier, UN/LOCODE, name or alias, any case. Accepted aliases include `GIGIB` (Gibraltar), `CNSGH` (Shanghai) and `Manzanillo` (Panama, PAMIT) |
| `origin_coordinates` / `destination_coordinates` | `{"latitude": 10.0, "longitude": 114.0}` | Latitude −90 to 90, longitude −180 to 180 |
| `origin_position_id` / `destination_position_id` | `"POS_001"` | A synthetic position from `/positions` |

**Passages.** `required_passage` and `excluded_passage` take one identifier or a list: `PANAMA`, `SUEZ`, `GIBRALTAR`, `MALACCA`, `CAPE_HORN`, `CAPE_GOOD_HOPE`. Up to 4 required passages. A passage cannot be both required and excluded. The Arctic (Northwest) passage is always blocked.

**Stops.** `intermediate_stops` (or `waypoints`) is a list of ports, passages, positions or coordinate objects, visited in order. Use either stops or a required passage, not both.

**Units and shapes.** Distances are nautical miles, rounded to 0.1. `route_geometry` is a GeoJSON LineString with coordinates as **[longitude, latitude]** (swap them for most map libraries). Near the date line longitudes can go beyond ±180.

**Same request, same answer.** Identical requests return the same `route_id` / `voyage_id` / `comparison_id`, distance and route line.

**Unused fields.** Fields the service does not use (for example `vessel_profile`) do not cause an error, but are listed in a warning: `"Ignored unrecognised field(s): vessel_profile. They did not affect this result."`

**Version.** You may send `"calculation_version": "0.1.0"`. Any other version is refused with `INVALID_REQUEST`, so results never change silently.

## 4. `POST /route`

Request:

```json
{"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"}
```

Response (shortened):

```json
{
  "route_id": "route-5619dd7e65",
  "status": "success",
  "distance_nm": 3594.3,
  "origin":      {"port_id": "USHOU", "port_name": "Houston",   "latitude": 29.73,  "longitude": -95.0, "location_type": "port"},
  "destination": {"port_id": "CLTOQ", "port_name": "Tocopilla", "latitude": -22.09, "longitude": -70.2, "location_type": "port"},
  "routing_points": [
    {"sequence": 1, "role": "origin", "id": "USHOU", "network_latitude": 29.700952, "network_longitude": -95.001354, "snap_distance_nm": 1.7},
    {"sequence": 2, "role": "destination", "id": "CLTOQ", "network_latitude": -20.231275, "network_longitude": -70.631104, "snap_distance_nm": 114.2}
  ],
  "passages_used": ["PANAMA"],
  "passage_evidence": [{"passage_id": "PANAMA", "method": "network_edge_tag", "routing_segment": 1, "edge_index": 27, "network_tag": "panama"}],
  "distance_by_leg_nm": [3594.3],
  "unconstrained_distance_nm": 3594.3,
  "route_geometry": {"type": "LineString", "coordinates": [[-95.001354, 29.700952], [-94.9823, 29.6835], "…"]},
  "route_geometry_geojson": {"type": "LineString", "coordinates": ["…"]},
  "assumptions": ["Distances are shortest paths on the searoute-py maritime network, in nautical miles.", "…"],
  "warnings": ["Academic estimate; not for navigation.",
               "Tocopilla is 114.2 nm from the nearest routing-network node; that access distance is not included in distance_nm. …"],
  "calculation_version": "0.1.0",
  "routing_engine": {"name": "searoute-py", "version": "1.6.0", "revision": "0.1.0-t30.2", "network_nodes": 9708, "network_edges": 15970, "default_restrictions": ["northwest"],
                     "required_passage_method": "verified edge traversal (state-aware Dijkstra)", "cape_detection_method": "same geographic gate predicate as exclusion", "…": "…"}
}
```

| Field | Meaning |
| --- | --- |
| `distance_nm` | Total route distance |
| `distance_by_leg_nm` | The route split at each intermediate stop. A required passage does not split the route, so here there is one leg (3,594.3) |
| `unconstrained_distance_nm` | The same trip with no passage constraints (shown when constraints are given), to see what the constraint costs |
| `routing_points` | Every requested point (origin, stops, destination), where it joined the network, and the gap (`snap_distance_nm`). The gap is **not** included in the distance. Required passages are not listed here, because the route is not forced through an invented point |
| `passages_used` | Passages the route line actually goes through: canals and straits when it uses a network section tagged with that passage; capes when it crosses the cape's "gate" line south of the cape (the same test used to exclude a cape) |
| `passage_evidence` | For each passage in `passages_used`, the proof: `network_edge_tag` (canal or strait, with the network section used) or `cape_gate` (cape, with the section that crosses the gate) |
| `route_geometry_geojson` | The same line cut at the date line, for standard mapping tools. `route_geometry` keeps one continuous line |
| `routing_engine.revision` | The exact engine version. Use it to check the hosted service runs the current code (now `0.1.0-t30.2`) |
| `assumptions` | How this result was calculated |
| `warnings` | Things to check: snap gaps over 10 nautical miles, constrained routes over 50% longer than normal, ignored fields |

## 5. `POST /voyage`

Either a list of legs:

```json
{"legs": [
  {"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"},
  {"origin_port_id": "CLTOQ", "destination_port_id": "ZADUR", "required_passage": "CAPE_HORN"}
]}
```

or one origin, one destination and stops: `{"origin_port_id": "SGSIN", "destination_port_id": "ZADUR", "intermediate_stops": ["HKHKG", "LKCMB"]}`.

A top-level `excluded_passage` applies to every leg. Response (shortened):

```json
{
  "voyage_id": "voyage-0d44c4acd4",
  "status": "success",
  "legs": [
    {"leg_number": 1, "origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "distance_nm": 3594.3, "passages_used": ["PANAMA"], "route_geometry": {"…": "…"}},
    {"leg_number": 2, "origin_port_id": "CLTOQ", "destination_port_id": "ZADUR", "distance_nm": 7057.9, "passages_used": ["CAPE_HORN", "CAPE_GOOD_HOPE"], "route_geometry": {"…": "…"}}
  ],
  "distance_by_leg_nm": [3594.3, 7057.9],
  "total_distance_nm": 10652.2,
  "passages_used": ["PANAMA", "CAPE_HORN", "CAPE_GOOD_HOPE"],
  "warnings": ["Academic estimate; not for navigation.", "Leg 1: Tocopilla is 114.2 nm from …"],
  "calculation_version": "0.1.0"
}
```

Warnings and errors name the leg they belong to ("Leg 2: …").

## 6. `POST /compare`

```json
{"origin_port_id": "USHOU", "destination_port_id": "CLTOQ",
 "options": [
   {"route_name": "Via Panama", "required_passage": "PANAMA"},
   {"route_name": "Via Cape Horn", "required_passage": "CAPE_HORN", "excluded_passage": "PANAMA"}
 ]}
```

Response (shortened):

```json
{
  "comparison_id": "comparison-866642d633",
  "status": "success",
  "options": [
    {"route_name": "Via Panama", "required_passage": "PANAMA", "distance_nm": 3594.3, "passages_used": ["PANAMA"], "extra_distance_vs_shortest_nm": 0.0, "route_geometry": {"…": "…"}},
    {"route_name": "Via Cape Horn", "required_passage": "CAPE_HORN", "excluded_passage": "PANAMA", "distance_nm": 9972.6, "passages_used": ["CAPE_HORN"], "extra_distance_vs_shortest_nm": 6378.3, "route_geometry": {"…": "…"}}
  ],
  "distance_difference_nm": 6378.3,
  "shortest_option": "Via Panama",
  "warnings": ["Academic estimate; not for navigation.", "…"],
  "calculation_version": "0.1.0"
}
```

Each option takes `route_name` and optionally `required_passage`, `excluded_passage` or stops. `distance_difference_nm` is longest minus shortest.

## 7. Errors

The service never guesses. A problem returns this body, with a matching status code:

```json
{"status": "error", "error_code": "PORT_NOT_FOUND", "message": "The supplied origin port ID was not found: 'XXXXX'.", "warnings": []}
```

| Status | `error_code` | When |
| --- | --- | --- |
| 404 | `PORT_NOT_FOUND` | A port, stop or waypoint is not in the reference data |
| 400 | `MISSING_ORIGIN` / `MISSING_DESTINATION` | No origin or destination given |
| 400 | `INVALID_COORDINATES` | Latitude or longitude out of range, or not a number |
| 400 | `INVALID_PASSAGE` | Passage identifier not recognised |
| 400 | `INVALID_REQUEST` | Body not a JSON object; empty `legs`; fewer than 2 or more than 6 comparison options; a passage both required and excluded; stops and a required passage together; more than 4 required passages; unsupported `calculation_version` |
| 422 | `ROUTE_NOT_FOUND` | No sea route meets the constraints (for example Singapore to Suez with the Suez Canal excluded) |

## 8. Tips

- **Check `status` first**, then read `warnings`: they explain gaps and assumptions the user should see.
- **Large snap gaps** (Tocopilla 114.2, Richards Bay 51.0, Callao 32.4 nautical miles) mean the real distance to the berth is longer than `distance_nm`.
- **Required passages are checked, not forced.** If the shortest route already goes through the required passage, that route is returned unchanged (for example Rotterdam to Durban requiring the Cape of Good Hope: 7,018.4, the same as with no constraint). `passage_evidence` shows how each passage was confirmed.
- **Check the version.** `routing_engine.revision` in any route response should read `0.1.0-t30.2`. An older value means the service is running old code.
- **Sailing time** is not returned; calculate it as `distance_nm ÷ speed in knots` hours.
- **First request after idle** on the hosted service can take up to a minute; use a timeout of at least 90 seconds.
