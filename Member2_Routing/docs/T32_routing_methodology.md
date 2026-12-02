# T32 - Routing methodology (T30 corrected release, 2 Dec 2026)

Owner: Member 2 · Applies to: calculation_version **0.1.0**, searoute-py **1.6.0**, NetworkX 3.7, Python 3.12+. Routing revision **0.1.0-t30.2**.

## 1. Purpose and scope

The engine returns the maritime distance, route geometry, passages used, assumptions and warnings for:
port → port, vessel position → port, and multi-leg itineraries, optionally constrained to **require** or **exclude**
canals/straits/capes. It covers the 29 supplied ports, 6 passage reference points and 6 synthetic positions, and
returns results in the format of `API_SPECIFICATION.md`. It is an academic prototype, not for navigation.

## 2. Pipeline (one request)

```
request (dict)
  1  validate                      version, types, ids, coordinate ranges, passages          -> typed error or continue
  2  resolve locations             port (id / UN/LOCODE / name / alias), position id, or coordinates
  3  plan the leg                  [origin] + [explicit user waypoints] + [destination]
  4  route each segment            shortest permitted graph path, then state-aware search if required passages missing
  5  check                         path exists? required/excluded passage evidence? cape geometry? snap distances?
  6  aggregate                     segment distances rounded to 0.1 nm and summed; polylines joined
  7  describe                      passages_used, routing_points, assumptions, warnings, versions, deterministic id
```

## 3. Algorithms and rules

**Shortest path.** The engine uses the searoute 1.6.0 Marnet graph (9,708 nodes and 15,970 edges), spherical nearest-node snapping and its original distance weights (km). NetworkX bidirectional Dijkstra calculates the ordinary permitted path. The reported distance is measured from the returned geometry by searoute's distance function in nautical miles. No graph topology or original edge attributes are changed.

**Coordinates.** Everything is `[longitude, latitude]` when talking to searoute and in GeoJSON; the API objects use
`{"latitude", "longitude"}`. Ports are routed from their **approach point** (`approach_latitude/longitude`, currently
equal to the port coordinates), but displayed with their port coordinates.

**Snapping.** searoute moves each endpoint to the nearest graph node. The engine measures that gap and reports it; the gap
is not added to the distance (see §6). A warning is issued when the gap exceeds **10 nm** - Member 1's T03 review trigger, an
analyst's triage choice rather than a course tolerance. Eight of the 29 ports exceed it (§6.2).

**Required passage (T18/T30).** A passage is a traversal constraint, not a physical waypoint. If the shortest permitted path already uses all required passages, reuse it. Otherwise run Dijkstra on `(node, visited-passage-mask)` states. Traversing a tagged edge or encountering the corresponding cape gate sets its bit. Return only when the destination is reached with every required bit set (maximum four requirements). All requirements are verified from actual edge events. Unreachable combinations return `ROUTE_NOT_FOUND`.

**Excluded passage (T17).** Canals/straits (PANAMA, SUEZ, GIBRALTAR, MALACCA) are blocked by native edge tag; capes use the southward meridian gate (`gates.py`). The backend indexes crossing edges and hides them via request-local weights without modifying native tags or shared graph state. A gate encounter includes conservative boundary contact and is not an official maritime rule. Magellan and Beagle remain available under the Cape Horn definition.

A required/excluded overlap is `INVALID_REQUEST`. Every successful route verifies both constraints and checks that cape evidence agrees with geometry. The same gate definition governs detection, requirement and exclusion.

**Route comparison (spec §7, supports T20).** `compare()` takes one origin/destination and 2-6 *options*, each with its own
required/excluded passages. Every option is an ordinary `route()` calculation; the response gives each distance and the
longest-minus-shortest difference. Nothing is read from the benchmark table. The two T20 cases are in
`results/t20_comparisons.md`.

**Multi-leg (T08).** Each leg is routed independently (and may carry its own required/excluded passages);
`total_distance_nm` = sum of the leg distances. A voyage-level `excluded_passage` is a default for all legs.
Waypoints inside one `/route` call are visited in the order given and cannot be combined with `required_passage`
(use `/voyage` legs instead).

**Rounding.** Each segment is rounded to 0.1 nm, a leg is the sum of its rounded segments, a voyage is the sum of its
rounded legs, so displayed numbers always add up exactly.

**passages_used.** Report the actual first-traversal order from original tagged graph edges or cape-gate encounters. `passage_evidence` identifies the first traversed edge, method, routing segment and edge index for each passage. The old 50 NM proximity rule and automatic required-ID reporting have been removed.

**Determinism.** Same request + same dataset + same library/network + same revision yields the same result and identifier. Cache keys include endpoint coordinates, requirements, restrictions and gate definitions; the revision is included in route/voyage/comparison IDs.

## 3b. User-facing exclusion controls (T21/T22, `app.py`)

The app offers one multiselect covering all six passages (2 canals, 2 straits, 2 capes) read from the Passage Reference tab.
The selection becomes `excluded_passage` on every route request in all three modes. A route calculated with an explicit
exclusion is drawn as a thick red line over a yellow halo, the excluded passage points are marked in red, and a legend and
warning box name the exclusions and the passages actually used. In Compare, the restricted route is the highlighted one.
The engine, not the app, decides what is possible: impossible combinations come back as `ROUTE_NOT_FOUND` and are shown as a
message (Port Said → Rotterdam with Gibraltar and Suez excluded).

## 4. Inputs accepted (superset of the specification)

| Field | Form | Notes |
|---|---|---|
| `origin_port_id`, `destination_port_id` | port id, UN/LOCODE, name or alias | case-insensitive |
| `origin_coordinates`, `destination_coordinates` | `{"latitude": n, "longitude": n}` | −90..90, −180..180 |
| `origin_position_id` | `POS_001`… | extension: synthetic positions by id |
| `required_passage`, `excluded_passage` | id, or list of ids; `null`/`""`/`" "` = none | case-insensitive |
| `waypoints` / `intermediate_stops` | list of port / passage / position ids or coordinate objects | |
| `legs` (voyage) | list of route-like objects | per-leg passage fields allowed |
| `calculation_version` | must be `"0.1.0"` if given | otherwise `INVALID_REQUEST` |

## 5. Outputs and error codes

Success responses follow spec §5/§6, plus extra fields: `routing_points` (what was routed, with snapped node and
snap distance), `distance_by_leg_nm`, `required_passage`, `excluded_passage`, `unconstrained_distance_nm`,
`network_passages_traversed`, `routing_engine` (library name/version/revision/network size/config), and `passage_evidence`. Required passage IDs are no longer artificial `routing_points`; explicit user waypoints remain genuine stops.

| Code | When |
|---|---|
| `PORT_NOT_FOUND` | unknown origin/destination/waypoint |
| `INVALID_COORDINATES` | not an object, missing key, non-number/NaN/bool, out of range |
| `MISSING_ORIGIN` / `MISSING_DESTINATION` | location absent |
| `INVALID_PASSAGE` | unknown passage id |
| `ROUTE_NOT_FOUND` | restrictions leave no path (searoute would return 0 nm silently) |
| `INVALID_REQUEST` | wrong types, id **and** coordinates both given, required = excluded, unsupported version, unknown position id, waypoints + required, empty legs |

## 6. Assumptions and limitations (state these in the report)

1. **Circular baseline.** Benchmarks were produced by searoute-py 1.6.0; passing shows consistency, not accuracy.
   Spot-check with NGA Pub. 151 (Member 1, T13/T26).
2. **Snapping gap not counted; approach points not yet approved.** Member 1's T03 (searoute 1.6.0, 29/29 ports route) finds eight
   ports whose supplied point is >10 nm from the network: Tocopilla 114.2, Richards Bay 51.0, Callao 32.4, Valparaiso 18.8,
   Buenos Aires 17.2, Shanghai 17.2, Suez 15.2, Hong Kong 14.1 nm; POS_001 is 124 nm. The engine warns on each route that uses
   them. The benchmark values match because the baseline ignores the gap too. No land mask, chart or draft check was done, so a
   short snap does not prove an approach is safe; `approach_approved` is false for every port. The earlier statement that all
   ports connect "without snapping errors" is withdrawn.
3. **Coarse network.** Ocean edges are straight great-circle chords between nodes; narrow channels and port approaches
   are generalised. Rotterdam–Hamburg 298 nm should be compared with Pub. 151 (T13).
4. **Cape handling.** Cape exclusion is a model (a meridian gate), not a navigational rule: a port on the far side of a
   cape is reached the long way round (Cape Town→Durban excluding the Cape of Good Hope = 11,794 nm via Suez).
   Detection, exclusion and requirements use the same gate predicate. Gate encounters do not prove navigational safety.
5. **Passage constraints are not transit models.** No canal transit times, tolls, draft/beam limits, piracy or
   weather. Requiring an unrelated passage (e.g. Panama for Singapore→Hong Kong) is allowed and just gives a long route;
   a warning appears when the constrained route is >50% longer.
6. **Order of several required passages** is chosen by minimum graph weight, not by real-world convention; a qualifying walk may revisit nodes.
7. **One engine, one network.** No bunkering/ETA/speed logic (duration is not exposed).
8. **Port identity (Member 1's T02, team decisions of 12 Nov).** 28/29 supplied identifiers are in the UN/LOCODE reference. For the
   three exceptions the team decided: GIIBZ and GIGIB are both accepted for Gibraltar; CNSGH is an alias of CNSHA (the reference
   lists CNSHA as the Shanghai airport record); PAMIT is treated as Manzanillo. These are implemented as lookup aliases and a note
   in the response assumptions. Supplied IDs, names and coordinates are unchanged and benchmarks use them. The UN/LOCODE CSV
   release/date is not recorded (Member 1 to supply).
9. **Exclusion is a model.** Excluding a cape can force substantial detours. Rotterdam–Durban already encounters the Good Hope gate, so requiring it or excluding Suez produces the same 7,018.4 NM route. Excluding Good Hope instead gives 7,943.3 NM via Suez.

## 7. Validation summary

All 10 supplied model benchmarks are within tolerance. Nine are unchanged at displayed precision; BM_008 is now 7,018.4 NM versus the unchanged 7,179 NM target (−160.6 NM, within ±250 NM). This removes the reproduced 160.4 NM forced-waypoint detour. BM_009 is a functional test. See `results/benchmark_results.md`, `results/t30_regression.md` and `docs/T30_defect_resolution.md`. Tests: 158 passed, 1 skipped (Streamlit UI module), 16 subtests passed in the verification environment. Final hosted API/UI and independent published distance comparisons still require integration review.

## 8. Reproducibility record

searoute-py 1.6.0 · network 9,708 nodes / 15,970 edges · units nm · default restriction `northwest` ·
`append_orig_dest=False` · workbook `voyage_planner_datasets.xlsx` (27 Oct 2026 copy, identical in both zips) ·
cape gates = coordinates in the Passage Reference tab · port points = Port Reference approach coordinates.

## T30.2 audit changes

See `ENGINE_AUDIT.md`. Spherical nearest-node selection uses unit-vector chord distance, including longitude wrap and polar canonicalisation. Voyages must have continuous requested and routing endpoints. `route_geometry` intentionally unwraps longitudes for map display; `route_geometry_geojson` supplies a canonical dateline-cut LineString or MultiLineString for GIS/export. Passage evidence indices refer to the original continuous geometry. The weighted objective uses the original graph edge weights (rounded kilometres), while distance_nm is calculated from the spherical path length in NM. Required-passage paths may revisit network nodes; native tag evidence establishes at least one tagged-edge traversal, not full physical canal transit.
