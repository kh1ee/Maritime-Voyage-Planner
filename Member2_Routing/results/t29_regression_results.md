# T29 Regression test results

**Owner:** Member 3 · **Date:** 3 Dec 2026 (rerun on the updated `main`) · **Code tested:** routing engine (`Member2_Routing`, revision 0.1.0-t30.2, after Member 2's T30 fixes), routing service (`voyage_planner/api.py`), app (`app.py` at the repository root, main, 3 Dec)

## Summary

The full suite passes: **373 passed, 0 failures, 0 expected failures.** All 10 benchmarks are within tolerance. Every recorded result is unchanged to 0.1 nautical miles except the two that the T30 fix was meant to change (below).

| Test file | Owner | What it checks | 2 Dec | 3 Dec |
| --- | --- | --- | --- | --- |
| `tests/test_engine.py` | Member 2 | Routing engine: benchmarks, passages, errors | 117 passed | 126 passed |
| `tests/test_audit_regressions.py` | Member 2 | T30 fixes stay fixed | not present | 25 passed |
| `tests/test_ui.py` | Member 2 | Member 2's version of the app | 24 passed | 24 passed |
| `member1_review/test_validation.py` | Member 1 | Port and approach checks (T02, T03) | 7 passed | 7 passed |
| `tests/test_api.py` | Member 3 | Routing service contract and error codes (T14, T23) | 33 passed | 33 passed |
| `tests/test_geometry.py` | Member 3 | Route geometry and passage compliance (T19, T27) | 102 passed, 2 expected failures | 121 passed |
| `tests/test_e2e.py` | Member 3 | App → service → engine (T28) | 10 passed | 11 passed |
| `tests/test_regression.py` | Member 3 | Recorded results unchanged (T29) | 25 passed | 26 passed |
| `scripts/run_benchmarks.py` | Member 2 | 10 supplied benchmarks | 10 / 10 | 10 / 10 within tolerance |

## What the regression tests pin

The benchmark tests allow ±100 to ±300 nautical miles, which would not notice drift. `tests/test_regression.py` pins each recorded result to 0.1 nautical miles:

- Routing environment: searoute-py 1.6.0, network of 9,708 nodes and 15,970 edges, Arctic (Northwest) passage blocked, calculation version 0.1.0, engine revision 0.1.0-t30.2 (new).
- Reference data: 29 ports, 6 passages, 6 synthetic positions.
- All 10 benchmark routes at their recorded engine values (not the looser baselines).
- Recorded results from the tracker and midterm: Singapore → Rotterdam avoiding Suez and Panama (11,856.3), 35°N 40°W → Rotterdam (2,174.9), Shanghai → Rotterdam (10,575.9), Houston → Tocopilla avoiding Panama (9,773.2), Gibraltar found by its official code GIGIB.
- New: Singapore → Rotterdam requiring the Cape of Good Hope (11,856.3) and Rotterdam → Durban with no constraint (7,018.4).
- Voyages: BM_010 legs and total (8,271.0); the brief's example (3,594.3 + 7,057.9 = 10,652.2).
- T20 comparisons: Panama vs Cape Horn difference 6,378.3; Suez vs Cape of Good Hope difference 924.9.
- Behaviour: the same request gives the same route ID, distance and geometry; passages used; the snap warning and "not for navigation" warning still appear.

## Results changed by the T30 fix (intended)

| Result | 2 Dec | 3 Dec | Why |
| --- | --- | --- | --- |
| BM_008 Rotterdam → Durban requiring the Cape of Good Hope | 7,178.8 | 7,018.4 | The 160.4 nautical-mile detour into Table Bay is gone; the route is now the same as with no constraint. Against Publication 151 (6,954) this is +0.9% instead of +3.2% |
| T20 Suez vs Cape of Good Hope difference | 764.5 | 924.9 | Same cause |

Both new values are what the Member 3 report of 2 Dec predicted. BM_008 is still within its benchmark tolerance. The calculation version stayed at 0.1.0; the team should decide whether to raise it, because these two published numbers changed.

## The two known issues are fixed

| Test | Issue (2 Dec) | 3 Dec |
| --- | --- | --- |
| `test_cgh_required_route_has_no_table_bay_spur` (was `..._has_no_detour`) | Requiring the Cape of Good Hope added a 160.4 nautical-mile detour into Table Bay | Fixed by Member 2 (T30); now a normal test that passes |
| `test_rounding_a_cape_far_south_is_still_reported` | "Passages used" named a cape only within 50 nautical miles of it | Fixed by Member 2 (T30); now a normal test that passes |

When the fix arrived, both expected-failure markers turned into "unexpectedly passed" failures, and four geometry tests and two regression tests that recorded the old behaviour failed. This is the suite working as designed: it flagged the change so the tests and recorded values could be updated on purpose.

## Do the tests catch a regression?

1. **Real change caught (12 Nov).** Member 2 changed how port-code decisions appear in `/ports` (`proposed_un_locode` became `accepted_aliases`). The routing-service test failed immediately; the test was updated and now also checks the three decisions (GIGIB for Gibraltar, CNSGH for Shanghai, Panama known as Manzanillo).
2. **Deliberate break caught (2 Dec).** Unblocking the Arctic passage in the engine's settings made 3 regression tests fail at once. Restoring the setting made them pass again.
3. **Engine fix caught (3 Dec).** The T30 changes were flagged by 8 tests, as described above.

## How to rerun

From the `Member2_Routing` folder:

```
pip install -r requirements.txt
python -m pytest -q
python scripts/run_benchmarks.py
```

Run this before every merge to `main` and before the final demonstration.
