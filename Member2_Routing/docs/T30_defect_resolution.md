# T30 — Defect resolution and integration handoff

Historical release: 0.1.0-t30.1 (superseded by T30.2; see ENGINE_AUDIT.md) (API calculation_version stays 0.1.0). This document supersedes the waypoint/permutation and 50 NM proximity descriptions in the previous release.

## Defects reproduced

1. **Required Cape of Good Hope:** the reference point (18.47°E, 34.36°S) snapped 29.9 NM north to (18.428192°, −33.862433°), in the Cape Town area. The old algorithm forced a visit to that node, returning 7,178.8 NM for Rotterdam → Durban rather than the already-compliant 7,018.4 NM route. The 160.4 NM difference is the unnecessary network detour, not merely the straight-line snapping gap.
2. **Cape labels:** a 50 NM radius produced false positives near Cape Town and false negatives farther south of Cape Horn. In the new regression test Rio → Cape Town comes within 16.53 NM of Good Hope without encountering its gate. A real Marnet edge from (−70, −60.0001) to (−63.040836, −60.00003) crosses the Cape Horn gate 243.96 NM from the reference point. The old proximity rule would miss it. The corrected engine reports it; exclusion still avoids the gate.
3. **Required labels:** the previous `if hit or pid in required` treated a request as proof of use. Required IDs are no longer injected into the result. If no compliant path exists the engine returns `ROUTE_NOT_FOUND`.

## Engineering changes

- `backend.py` accesses the pinned library's Marnet graph, KD-tree snapping, distance weights and geometry-length function. Ordinary paths use NetworkX bidirectional Dijkstra, as searoute does. Restrictions are request-local predicates; the original graph is not relabelled or modified. This also avoids losing a native passage tag when a gate intersects that edge.
- For required passages, first calculate the shortest permitted path. Check the actual traversed edges. If all required passages appear, return the existing path without adding any waypoint. Otherwise use Dijkstra on states `(node, mask)`, where each bit records a required passage already traversed. A transition crosses an eligible graph edge, adds its original weight and updates the mask based on edge tags and gate encounters. Stop only at the destination with every bit set. Up to four required passages means at most sixteen masks per node. This minimises graph weight among qualifying walks; reported nautical miles are calculated from the resulting geometry using searoute's distance function, not from benchmark targets. A requirement may necessitate a genuine detour or repeated edge.
- `gates.py` applies the same great-circle meridian predicate to required, excluded and detected capes. The gate extends south from the supplied reference point; touching or following it is conservatively counted, while zero-length segments are ignored. Longitude unwrapping supports antimeridian segments. These are geometric modelling rules, not officially defined cape-rounding boundaries.
- `engine.py` verifies required and excluded passages before returning success, verifies cape evidence against returned geometry, and emits actual first-traversal order with `passage_evidence`. Explicit user waypoints are still real snapped stops in user-specified order. All usual input validation, multi-leg aggregation, warnings, port aliases, and error responses remain available.
- The route, voyage and comparison IDs use the new revision in their hash so corrected outputs are distinguishable. The public API `calculation_version` is kept at 0.1.0 for compatibility; `routing_engine.revision` identifies the corrected code in route/voyage responses. No published reference or supplied benchmark was used to tune edge weights.

## Updated numerical findings

| Benchmark / comparison | Previous | Corrected |
|---|---:|---:|
| BM_008 — Cape of Good Hope required | 7,178.8 NM | 7,018.4 NM |
| BM_007 — Suez required | 7,943.3 NM | 7,943.3 NM |
| Cape excluded, Rotterdam → Durban | 7,943.3 NM | 7,943.3 NM |
| Suez versus Cape distance difference (T20) | 764.5 NM | 924.9 NM |
| BM_008 difference against supplied 7,179 NM baseline | −0.2 NM | −160.6 NM (still within ±250 NM) |
| All ten supplied benchmark tolerance checks | 10/10 | 10/10 |

BM_008's baseline includes the old waypoint method, so the increased difference from the model baseline is expected and is not an accuracy regression. The team's independent NGA discrepancy improvement (+3.2% → +0.9%) is a reported result; confirm the actual reference and route assumptions separately. The other nine model benchmark distances are unchanged at displayed precision. The supplied target values remain intact.

## Member 3 / Member 4 handoff

Replace the full `voyage_planner/` package atomically, not only `engine.py`. Install the pinned requirements and restart the service. The API still accepts `required_passage`/`excluded_passage` as single ID or list, and uses the original error schema. `routing_points` no longer fabricates a required waypoint; `distance_by_leg_nm` splits only at actual user waypoints or voyage legs. Read `passage_evidence` to show the actual crossing edge; do not expect a snapped cape reference point in this list. Fields on route/individual voyage legs and comparison options are additive. Check the Member 3 response models, final hosted API, UI and export integration before deployment; they were not available in this runtime. The bundled app defaults to local routing, and an explicit `VOYAGE_API_URL` can select the deployed API.

## Verification

`python scripts/run_t30_regression.py` reproduces the old waypoint calculation with searoute and asserts the new behavior. `python scripts/run_benchmarks.py`, `python scripts/run_comparisons.py`, `python scripts/t16_network_probe.py`, and `python scripts/demo.py` all ran successfully. `python -m pytest -q` gave 133 passed, 1 skipped (the Streamlit UI module), and 16 subtests passed; see `results/test_run.txt`. Tests include reverse traversal, near/far cape cases, unreachable required passage, gate longitude wrapping, combined requirements and exclusions, minimum-cost state search, existing regression tests, and Member 1's validation tests. This is engine-level evidence, not a deployed API sign-off. All independent T26 comparisons should be rerun against the final deployed version (the T26 archive was from an earlier revision).

## Remaining limitations

The network's actual route geometry and endpoint snapping can still differ from published operational maritime routes. Access distances are omitted by design; no port coordinates or network topology have been changed to fix unrelated discrepancies. Cape-gate geometry, native canal-edge tags and graph coverage remain approximations; no official navigational clearance or weather/draft constraints are checked. Report the model-derived nature of the baseline. Keep the original workbook and compare the final API's output against the fresh JSON results.
