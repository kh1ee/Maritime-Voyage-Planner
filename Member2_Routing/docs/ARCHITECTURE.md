# System architecture (T31)

**Owner:** Member 3 · **Reviewers:** Member 2 (routing engine), Member 4 (user interface) · **Version:** 3 Dec 2026, calculation version 0.1.0, routing engine revision 0.1.0-t30.2

The Voyage Planner calculates maritime distances and routes between ports, vessel positions and passages. It is built as four layers, each with one owner and one job, so that the user interface, the tests and a future artificial intelligence (AI) agent all get the same deterministic answer from the same routing engine.

## 1. Components

```mermaid
flowchart LR
    U["User interface<br/>app.py (Streamlit)<br/>Member 4"] -- "HTTP JSON<br/>POST /route, /voyage, /compare" --> S
    A["Future Orchestrator Agent<br/>(design only)"] -. "same endpoints" .-> S
    T["Automated tests<br/>tests/*.py"] --> S
    S["Routing service<br/>voyage_planner/api.py (FastAPI)<br/>Member 3"] -- "Python call<br/>VoyagePlanner.handle_*()" --> E
    E["Routing engine<br/>voyage_planner/engine.py + helpers<br/>Member 2"] --> R["searoute-py 1.6.0<br/>sea-lane network"]
    E --> D["Reference data<br/>data/voyage_planner_datasets.xlsx<br/>data/port_review.json<br/>Member 1"]
```

| Layer | Files | Owner | Responsible for | Never does |
| --- | --- | --- | --- | --- |
| Reference data | `data/voyage_planner_datasets.xlsx` (course workbook), `data/port_review.json` (team decisions from the port review) | Member 1 | Ports, passages, synthetic positions, benchmarks; review flags and accepted aliases | Contain routing logic; the workbook is never edited |
| Routing engine | `voyage_planner/engine.py` and helpers: `data.py` (loading and lookup), `backend.py` (searoute calls), `gates.py` (cape exclusion), `geo.py` (distance maths), `errors.py`, `config.py`, `benchmarks.py` | Member 2 | Validate requests, resolve ports and positions, route with passage constraints, add up legs, produce results, warnings and errors in the course format | Know about web requests or the user interface |
| Routing service | `voyage_planner/api.py` | Member 3 | Expose the engine over the web, choose the status code, report ignored request fields, serve interactive documentation at `/docs` | Calculate or check anything itself |
| User interface | `app.py` (repository root) | Member 4 | Inputs, maps, tables, sailing time, comparisons, recent and favourite searches | Call searoute directly |

The application programming interface (API) is the routing service's set of endpoints; the request and response formats are in `docs/API_GUIDE.md`.

## 2. How a request flows

Example: a user asks for Houston to Tocopilla via the Panama Canal.

1. **User interface.** The user picks the two ports and the passage. `app.py` sends `POST /route` with `{"origin_port_id": "USHOU", "destination_port_id": "CLTOQ", "required_passage": "PANAMA"}` to the address in `VOYAGE_API_URL`.
2. **Routing service.** `api.py` passes the request body unchanged to `VoyagePlanner.handle_route()`.
3. **Routing engine.**
   1. Checks the request (both ends present, coordinates in range, passages known, no passage both required and excluded).
   2. Looks up each port by identifier, UN/LOCODE, name or accepted alias, and uses its approach point.
   3. Finds the shortest path on the searoute network (9,708 points, 15,970 connections), with the Arctic (Northwest) passage always blocked. Excluded canals and straits are blocked by their network tag; excluded capes by a "gate" line south of the cape.
   4. Checks the required passage on the line itself: if the shortest path already uses a network section tagged "panama", it is kept. If not, a second shortest-path search that keeps track of which required passages have been passed finds the shortest route that does use them. No invented waypoint is added, so the route never detours to reach one.
   5. Reports the passages used from the same tests (network tag for canals and straits, gate crossing for capes) and records the proof in `passage_evidence`. Rounds to 0.1 nautical miles. (Independent checks that required passages are followed and excluded ones avoided are in `tests/test_geometry.py`.)
   6. Builds the response: distance, per-leg distances (split only at stops or voyage legs), route line, routing points with snap distances, passages used and their evidence, assumptions, warnings (here: Tocopilla is 114.2 nautical miles from the network), calculation version and engine revision.
4. **Routing service.** Returns the result with status 200, or the error body with 400, 404 or 422.
5. **User interface.** Shows the distance, sailing time (distance ÷ speed), the map and the route notes.

## 3. Rules between layers

- Each layer talks only to the next one. The user interface never imports searoute or the engine; it only uses the web endpoints.
- The engine never knows about web requests, so it can also be called directly from Python (scripts, tests).
- Only `data.py` reads the workbook and `port_review.json`.
- The routing service must not change a result. Its only additions are the HTTP status code and a warning for unrecognised request fields.
- The engine's method names `health`, `list_ports`, `list_passages`, `list_positions`, `handle_route`, `handle_voyage` and `handle_compare` are the contract between service and engine. Renaming one breaks the service.
- The response format follows the course `API_SPECIFICATION.md`; extra fields may be added, but existing fields are not renamed without agreeing it with Members 2 and 4 (the change on 12 Nov to `data_review` was caught by the tests).

## 4. Deployment and configuration

| Part | Where it runs | How to start | Settings |
| --- | --- | --- | --- |
| Routing service | Render (hosted) or locally | `uvicorn voyage_planner.api:app --port 8000` from `Member2_Routing` | `VOYAGE_PLANNER_DATA` (workbook path), `VOYAGE_PLANNER_REVIEW` (review file path) |
| User interface | Streamlit Community Cloud (https://maritime-voyage-planner-sdd.streamlit.app) or locally | `streamlit run app.py` from the repository root | `VOYAGE_API_URL` (default: the Render service) |

**Two copies of the app (to resolve).** The repository has `app.py` at the root (Member 4's current version: 5 tabs including Route Alternatives and Favourite Searches) and an older `Member2_Routing/app.py` (3 tabs). The older copy defaults to `VOYAGE_API_URL = "local"`, which runs the engine inside the app and skips the routing service, so it does not follow the layer rules above. The team should keep the root `app.py` as the only app and remove or rename the other copy.

**Hosted service must match the engine.** The Render service must be redeployed from the current `main` with `voyage_planner/api.py` included. Check it by sending any route request and reading `routing_engine.revision` (expected `0.1.0-t30.2`), or by requiring the Cape of Good Hope from Rotterdam to Durban (expected 7,018.4; the old engine gave 7,178.8).

- The hosted service sleeps when idle; the first request can take up to a minute. The app waits 90 seconds and caches each successful result for an hour.
- The app and the engine each read a copy of the workbook (`data/` at the root and in `Member2_Routing/data/`). Both copies are currently identical; if Member 1 changes the data, both must be updated.
- Everything uses searoute-py 1.6.0, the version the benchmarks were generated with. Upgrading it changes distances and must go through the regression tests first.

## 5. Determinism and versions

- The same request always returns the same route identifier, distance and route line (tested in `tests/test_regression.py`).
- Every response states `calculation_version` (now 0.1.0) and the routing engine details (searoute-py version, engine revision `0.1.0-t30.2`, network size, default restrictions, how required passages and capes are checked).
- The T30 fixes changed two recorded results (BM_008 from 7,178.8 to 7,018.4, and the Suez vs Cape of Good Hope difference from 764.5 to 924.9) while keeping calculation version 0.1.0; the engine revision records the change. The team should decide whether to raise the calculation version to 0.1.1 before the final submission.
- A request naming a different `calculation_version` is refused rather than answered with different rules.

## 6. Testing by layer

| Layer | Test file | Owner |
| --- | --- | --- |
| Reference data | `member1_review/test_validation.py` | Member 1 |
| Routing engine | `tests/test_engine.py`, `scripts/run_benchmarks.py` | Member 2 |
| Routing service | `tests/test_api.py` | Member 3 |
| Route geometry and passage compliance | `tests/test_geometry.py` | Member 3 |
| Whole chain (app → service → engine) | `tests/test_e2e.py` | Member 3 |
| Recorded results | `tests/test_regression.py` | Member 3 |
| Member 2's app version | `tests/test_ui.py` | Member 2 |
| T30 fixes | `tests/test_audit_regressions.py`, `scripts/run_t30_regression.py` | Member 2 |

On 3 Dec 2026: 373 passed, no failures and no expected failures.

## 7. Known limitations

- **Snap gap.** Each port connects to the nearest network point; that gap is not counted in the distance (Tocopilla 114.2 nautical miles). Affected results carry a warning. Approach points are not yet approved.
- **Passage labels.** A canal or strait counts as used when the route uses at least one network section tagged with it, and a cape when the route crosses its gate line. This describes the model's route, not an official transit. (The two issues found on 2 Dec, the Table Bay detour and capes rounded far south not being reported, were fixed by Member 2 in T30 and confirmed by the Member 3 tests on 3 Dec.)
- **No navigation checks.** There is no land, depth, draught or traffic-separation checking; results are academic estimates, not for navigation.
- **Accuracy.** Against NGA Publication 151 (2001), comparable routes are within −3.0% to +3.2%; a tolerance is still to be agreed.

## 8. Future Orchestrator Agent

The brief places the agent out of scope, but the design allows it: an agent would turn a request such as "Houston to Tocopilla via Panama, then on to Durban via Cape Horn" into a `POST /voyage` request, call the routing service and explain the returned result, repeating its assumptions and warnings. It must not estimate distances itself. Because the service reports unrecognised fields as warnings, an agent cannot mistake an ignored field (such as a vessel profile) for one that was used.
