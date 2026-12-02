# Voyage Planner — Member 2 routing engine (T30 audited release)

**Routing revision `0.1.0-t30.2` · API calculation_version `0.1.0` · searoute-py 1.6.0 · NetworkX 3.7.**

This package supersedes `Member2_Routing_T30_Corrected.zip` and earlier versions. It keeps the supplied workbook, port-review data, core API methods and cape exclusion, but fixes required-passage routing and passage detection. No port coordinates or benchmark target values were changed. Python 3.12+ is required by the pinned NetworkX version; the original Windows environment used NetworkX 3.7. The corrected engine was tested here under Python 3.13 with the actual searoute, NetworkX and GeoJSON Python packages extracted from the supplied virtual environment (no mocked routes).

## Run on Windows / VS Code

Extract the ZIP, open `Member2_Routing` in VS Code and use PowerShell. If you have an existing compatible `.venv`, keep it and skip the creation command. Otherwise:

```powershell
py -3.13 -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts\run_t30_regression.py
.\.venv\Scripts\python.exe scripts\run_engine_audit.py
.\.venv\Scripts\python.exe scripts\run_benchmarks.py
.\.venv\Scripts\python.exe scripts\run_comparisons.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS/Linux, create a compatible environment (`python3.13 -m venv .venv`), then use `.venv/bin/python` in place of the Windows executable and forward slashes in paths. The UI now defaults to the **local corrected engine** to avoid silently calling an outdated hosted API. Set `VOYAGE_API_URL` to the final team API URL explicitly if using the deployed version. The hosted service must be updated separately.

## What changed and how to verify it

- Required passages are actual edge-traversal constraints, not visits to snapped reference coordinates. Reuse the ordinary permitted path if it already satisfies the request; otherwise search the graph with passage-visited states.
- Canals and straits: require, exclude and detect using the native edge tags. Capes: all three operations use the same geographic gate predicate. Original graph tags are preserved; exclusions do not mutate shared network state.
- `passages_used` is based on the first actual traversal of each passage in travel order. New additive `passage_evidence` contains the relevant edge, detection method and routing-segment index. `routing_points` now describes genuine snapped stops only, not artificial required-passage waypoints.
- BM_008 (Rotterdam–Durban required Cape of Good Hope) is now 7,018.4 NM instead of 7,178.8 NM. Excluding the cape still gives 7,943.3 NM via Suez. All 10 original cases are within supplied tolerances, including BM_008 (−160.6 NM relative to its unchanged 7,179 NM model baseline).
- Corrected route IDs incorporate the revision. Request fields and error codes remain unchanged; Member 3 should confirm that response models retain the new evidence fields and that no external consumer expects a fake required waypoint.

## Files

| Path | Purpose |
|---|---|
| `voyage_planner/` | Complete reusable routing package (T05–T08, T16–T18, T30) |
| `app.py` | Existing Streamlit UI with local mode and exclusion controls |
| `scripts/run_t30_regression.py` | Reproduce old detour and verify both detection defects |
| `scripts/run_benchmarks.py` / `run_comparisons.py` | Regenerate baseline and alternative-route results |
| `scripts/t16_network_probe.py` / `demo.py` | Network investigation and example requests |
| `results/t30_regression.md` / `.json` | Fresh T30 evidence, including full route geometries |
| `results/benchmark_results.*` / `t20_comparisons.*` | Fresh corrected benchmark and comparison results |
| `results/test_run.txt` | Test execution record |
| `docs/T30_defect_resolution.md` | Technical fix and integration instructions |
| `docs/T32_routing_methodology.md` | Current methodology and assumptions |
| `member1_review/` | Original Member 1 source and historical review evidence, preserved |
| `data/` | Unchanged supplied workbook and review flags |

## Verification and limitations

158 tests passed (plus 16 subtests); the Streamlit UI test module was skipped because Streamlit was not installed in the verification runtime. Ten supplied benchmarks passed; T30 reproduction and both route comparisons executed successfully. The hosted Member 3 API and final UI deployment were not available for testing. The independent NGA percentage improvement reported by the team (+3.2% to +0.9%) requires rechecking the published reference and endpoints; only the routing-distance correction is independently reproduced in this package.

Gate encounters are team-defined modelling rules, not official maritime navigation boundaries. Port-access snapping remains excluded from distance; no approved approach-point changes, navigational chart validation, vessel draft restrictions or independent external validation are implied. Shortest compliant graph walks may revisit nodes if the requested passage requires a detour. Original model-derived tolerances are unchanged; benchmark agreement is not proof of independent accuracy.

Use `VOYAGE_PLANNER_DATA` to select a compatible alternate workbook. Do not distribute the client data or deck publicly without approval. The ZIP omits virtual environments and cache directories.

## Extended audit (T30.2)

See `docs/ENGINE_AUDIT.md` and `results/engine_audit_summary.json`, `results/engine_audit_cases.csv`, `results/engine_audit_snap_comparison.json`. The audit uses separately constructed shortest-path reference graphs, vector-based spherical gate checks and reconstructed distances. Original model baselines are unchanged. Spherical nearest-node snapping replaces the planar KD-tree selection; no supplied port or synthetic position changed snapped node. Discontinuous voyages, malformed waypoint lists, oversized integer coordinates, invalid leg versions and comparison names are rejected. A new additive `route_geometry_geojson` is dateline-cut; the continuous `route_geometry` LineString remains compatible with existing maps and passage evidence. Route identifiers now include resolved coordinates. Repeated-node required-passage walks produce an explicit warning: tagged-edge or gate encounters are not certification of full physical transit. Member 3 and Member 4 must verify the updated response models and live deployment.
