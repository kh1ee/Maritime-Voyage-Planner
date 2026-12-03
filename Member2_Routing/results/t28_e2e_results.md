# T28 End-to-end test results

**Owner:** Member 3 · **Date:** 3 Dec 2026 (rerun on the updated `main`) · **Tests:** `tests/test_e2e.py`

## What was tested

The whole chain a user goes through:

```
Member 4's Streamlit app (app.py at the repository root, main, 3 Dec)
   → HTTP request to the routing service (voyage_planner/api.py)
      → routing engine (Member2_Routing/voyage_planner, revision 0.1.0-t30.2)
         → searoute-py 1.6.0
```

The tests drive the real app the way a user would (choosing ports, clicking buttons, reading the numbers on screen). The app talks to a real copy of the routing service started for the test, through the app's own `VOYAGE_API_URL` setting. Nothing is mocked.

## Automated results: 11 of 11 passed

| User journey | Steps in the app | Expected | Result |
| --- | --- | --- | --- |
| App starts | Open the app | 5 tabs (Port-to-Port, Multi-Leg, Position-to-Port, Route Alternatives, Favourite Searches); all 29 ports in the drop-down | Pass |
| Port to port | Singapore → Rotterdam, Calculate Route | 8,368.2 nautical miles (BM_003); 23.25 days at 15 knots | Pass |
| Port to port with exclusions | Exclude Suez and Panama, same route | 11,856.3 nautical miles | Pass |
| Data warning reaches the user | Houston → Tocopilla | "Route notes" shows the 114.2 nautical-mile Tocopilla warning | Pass |
| Invalid input | Singapore → Singapore | Clear error, no crash | Pass |
| Multi-leg | Add Singapore, Hong Kong, Colombo, Durban; Calculate | 8,271.0 nautical miles (BM_010) | Pass |
| Multi-leg, too few ports | One port; Calculate | "Please add at least two ports" | Pass |
| Vessel position to port | 35°N 40°W → Rotterdam | 2,174.9 nautical miles | Pass |
| Route alternatives (required passages) | Houston → Tocopilla: Option A via Panama, Option B via Cape Horn excluding Panama | 3,594.3 and 9,972.6 nautical miles; difference 6,378.3 | Pass |
| Recent and favourite searches (new) | Calculate a route, check "Recent Route Searches", press the favourite button, open "Favourite Searches" | The search is listed in both | Pass |
| Routing service down | Point the app at an address with nothing running | "Could not reach the routing API" message, no crash | Pass |

Every distance shown in the app matched the routing service's own answer and the recorded benchmark to 0.1 nautical miles.

## Second app copy (`Member2_Routing/app.py`)

The repository also contains an older app in `Member2_Routing/app.py` (3 tabs, no route notes, no Route Alternatives). It defaults to `VOYAGE_API_URL = "local"`, which runs the engine inside the app instead of calling the routing service. Checked by hand in that mode on 3 Dec: Singapore → Rotterdam 8,368.20, the same avoiding Suez and Panama 11,856.30, Houston → Tocopilla 3,594.30 nautical miles, all correct. The automated tests target the root `app.py`, which is the one deployed. The team should keep one app (see `docs/ARCHITECTURE.md`, section 4).

## Manual check on the public app and hosted service

The hosted routing service (Render) and the public app (https://maritime-voyage-planner-sdd.streamlit.app) cannot be reached from the test environment, so they are checked by hand. Open the public app and record each result:

| # | Do this | Expect | Result / screenshot |
| --- | --- | --- | --- |
| 1 | Port-to-Port: Singapore → Rotterdam, Calculate Route | 8,368.20 NM | |
| 2 | Same, with Suez Canal and Panama Canal selected under Passage Restrictions | 11,856.30 NM | |
| 3 | Port-to-Port: Houston → Tocopilla; open "Route notes" | Note says Tocopilla is 114.2 nm from the network | |
| 4 | Multi-Leg: add Singapore, Hong Kong, Colombo, Durban; Calculate | Total 8,271.00 NM | |
| 5 | Position-to-Port: 35, −40 → Rotterdam | 2,174.90 NM | |
| 6 | Route Alternatives: Houston → Tocopilla; A = Panama Canal; B = Cape Horn with Panama Canal excluded | 3,594.30 and 9,972.60 NM; difference 6,378.30 NM | |
| 7 | Route Alternatives: Rotterdam → Durban; A = Suez Canal; B = Cape of Good Hope with Suez Canal excluded | Option B 7,018.40 NM (**not** 7,178.80); difference 924.90 NM | |
| 8 | Port-to-Port: same port as origin and destination | Error message, app keeps working | |
| 9 | Calculate any route, press the favourite button, open Favourite Searches | The route is listed | |

The first request after the hosted service has been idle can take up to a minute while it wakes up. **Check 7 tells you which engine the hosted service runs:** 7,178.80 means it still runs the engine from before the T30 fixes and must be redeployed from the current `main` (with `voyage_planner/api.py`).

## Observations (not failures)

1. **Map markers vs route start.** The app places port markers at the workbook coordinates, while the route line starts at the nearest network point. For most ports the gap is under 10 nautical miles, but for Tocopilla it is 114 nautical miles and visible on the map. The route note explains it; a dashed connector would make it clearer. Owner: Member 4.
2. **Cape of Good Hope as a required passage.** Resolved. On 2 Dec this added about 160 nautical miles (a detour into Table Bay). After Member 2's T30 fix, requiring the cape gives the same 7,018.4 nautical-mile route as the normal one (see `t27_geometry_results.md`, section 4).
3. **Hosted version.** Cannot be confirmed from here; use check 7 above.
