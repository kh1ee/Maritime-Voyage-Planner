# T30.2 — Extended routing-engine audit

**Revision 0.1.0-t30.2 | seed 20261202 | searoute 1.6.0 | NetworkX 3.7**

## Results

| Check category | Passed | Total |
|---|---:|---:|
| all directed ports | 812 | 812 |
| all synthetic port directions | 348 | 348 |
| arbitrary coordinates | 73 | 73 |
| concurrency repeatability | 24 | 24 |
| gate edge scan | 2 | 2 |
| graph immutability | 1 | 1 |
| invalid request | 8 | 8 |
| random comparison | 12 | 12 |
| random constraints | 48 | 48 |
| random multi leg | 24 | 24 |
| reverse pair | 406 | 406 |

**1758/1758 audit checks passed.** These are check records, not distinct independently validated voyages. The 406 reverse checks reuse the 812 directional results. The gate scan covers all 15,970 edges for each of two gates (31,940 predicate comparisons).

The final suite additionally returned 158 passed, 1 skipped (Streamlit UI module), and 16 passing subtests. All ten model baseline tolerance checks passed; T30 and comparison results were regenerated. The audit ran actual dependencies extracted from the earlier supplied Windows environment, under Python 3.13. No mocked routes were used.

## How the oracle works

For ordinary routes, calculate reference shortest costs on a separately constructed NetworkX graph without the default restricted edges, using single-source Dijkstra. For mixed constraints, construct an explicit directed state graph over (node, required-passage mask), with independent edge classification and standard NetworkX shortest-path length. Compare the engine path’s sum of graph weights against the oracle cost, including independently verified no-path cases. Recompute geometry length from spherical vectors, verify adjacency, endpoint snapping against a brute-force nearest-node search, constraints and evidence, valid JSON and dateline-cut geometry. Compare reverse distances, itinerary sums, comparison outputs and cold concurrent requests. Check that graph edge attributes are unchanged.

This independently tests algorithm implementation and internal model consistency, not the real-world maritime graph or physical navigability. The oracle uses the same graph and native edge labels. Graph weights are rounded kilometres; distance_nm uses geometry length and is rounded to 0.1 NM.

## Reproduced defects and fixes

| Problem | Correction |
|---|---|
| Planar KD-tree snap uses Euclidean degree distance | Nearest spherical node using 3D unit vectors; equivalent seam and polar inputs canonicalised. |
| Disconnected explicit voyage legs accepted | Validate both requested location and routing coordinates of consecutive legs. |
| Extreme integer coordinate raised OverflowError | Reject outside range without converting arbitrarily large integers to floats. |
| Falsey or oversized waypoint inputs silently accepted | Validate list types, mutually exclusive nonempty waypoint fields and segment limit. |
| Nested unsupported calculation version / non-text comparison name | Reject using existing typed errors. |
| Continuous longitudes can exceed ±180; not suited for strict GIS consumers | Retain map LineString and add route_geometry_geojson with dateline-cut LineString/MultiLineString; preserve passage evidence indexing. |
| Stable identifiers did not include resolved coordinates | Add resolved coordinates to route/itinerary identity and comparison option IDs. |
| Required edge can be visited on out-and-back walk | Warn when required-passage routing revisits graph nodes; clarify native tags establish edge usage, not full canal transit. This is a modelling limitation, not a verified full-transit fix. |

## Snap findings

Of the 73 arbitrary-coordinate queries, 14 selected different network nodes, including 13 with shorter spherical snap distances. All 29 supplied ports and six synthetic positions retain their original snapped node. Polar and random land points are stress tests, not valid voyage origins.

| Input (lon, lat) | Legacy snap NM | New snap NM |
|---|---:|---:|
| 0.0000, -90.0000 | 2401.622 | 600.405 |
| 123.3270, -75.7407 | 1547.596 | 723.486 |
| -147.4943, -70.5880 | 1238.112 | 651.154 |
| -140.1845, -69.3251 | 1160.299 | 817.025 |
| -106.6263, -68.5508 | 938.860 | 667.385 |

## Non-benchmark examples

Of 48 random passage cases, 46 returned successful oracle-optimal paths and 2 returned independently verified no-path errors.

| Route / constraints | Distance NM | Detected passages |
|---|---:|---|
| 0: INBOM->BRRIO require [] exclude ['PANAMA'] | 7896.1 | CAPE_GOOD_HOPE |
| 1: AUSYD->INBOM require ['MALACCA'] exclude [] | 6727.6 | MALACCA |
| 2: CNSHA->HKHKG require ['GIBRALTAR'] exclude ['CAPE_GOOD_HOPE'] | 17608.2 | MALACCA, SUEZ, GIBRALTAR |
| 3: EGPSD->USHOU require ['CAPE_HORN', 'SUEZ'] exclude ['GIBRALTAR'] | 15045.2 | SUEZ, CAPE_GOOD_HOPE, CAPE_HORN, PANAMA |
| 4: LKCMB->ZADUR require [] exclude ['PANAMA', 'CAPE_GOOD_HOPE', 'GIBRALTAR'] | 3794.3 |  |
| 5: AUSYD->LKCMB require ['PANAMA', 'MALACCA', 'CAPE_GOOD_HOPE'] exclude [] | 21113.0 | PANAMA, CAPE_GOOD_HOPE, MALACCA |
| 6: USHOU->PAMIT require ['CAPE_GOOD_HOPE', 'PANAMA', 'GIBRALTAR', 'CAPE_HORN'] exclude [] | 18296.7 | GIBRALTAR, CAPE_GOOD_HOPE, CAPE_HORN, PANAMA |
| 7: EGPSD->BRSSZ require [] exclude ['SUEZ', 'MALACCA', 'CAPE_GOOD_HOPE', 'GIBRALTAR', 'PANAMA', 'CAPE_HORN'] | No path |  |
| 8: PAMIT->EGSUZ require [] exclude ['GIBRALTAR'] | 11814.8 | PANAMA, CAPE_GOOD_HOPE, SUEZ |
| 9: PAPTY->ARBUE require ['SUEZ'] exclude [] | 13696.4 | PANAMA, GIBRALTAR, SUEZ |

## Remaining limitations / next integration checks

- No independently verified nautical chart, land-crossing, vessel-draft, traffic or operational clearance checks. Random geographic positions can be on land or extremely far from the network; warnings and omitted access distances still apply.
- Native canal/strait tags detect any eligible edge, not necessarily traversal of the entire canal. Required shortest walks can revisit nodes; full-transit semantics would require agreed entrance/exit boundaries and a separate model. Cape gates are project-defined and count encounters (including boundary contact), not official route boundaries.
- Supplied reference data and original graph weights/topology unchanged. Neither model regression nor oracle agreement constitutes independent distance validation. External T26 discrepancies remain subject to endpoint and graph review.
- Streamlit unavailable in this runtime; the hosted Member 3 API and UI integration were not tested. Update response models to expose the additive GIS geometry field and rerun deployment tests.

## Reproduce

Run `python scripts/run_engine_audit.py`, `python -m pytest -q`, `python scripts/run_benchmarks.py`, `python scripts/run_t30_regression.py`, and `python scripts/run_comparisons.py` in the project environment. See README for Windows commands. Detailed rows, summary, and snap comparisons are in results/.
