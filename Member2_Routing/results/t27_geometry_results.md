# T27 Route geometry test results

Generated 03 Dec 2026 13:36 · searoute-py 1.6.0 · checks in `tests/test_geometry.py` (independent of the engine's geometry code)

Re-run on 3 Dec 2026 against Member 2's corrected engine (T30) from main.

## 1. Continuity and joins

| Route | Points | Longest step (nm) | Line length vs reported | Ends at network points | Out-and-back spur |
| --- | --- | --- | --- | --- | --- |
| BM_001 Singapore-Hong Kong | 13 | 413 | 1,438.8 vs 1,438.8 (-0.00%) | Yes | None |
| BM_002 Rotterdam-Hamburg | 17 | 67 | 297.7 vs 297.7 (-0.01%) | Yes | None |
| BM_003 Singapore-Rotterdam | 118 | 347 | 8,368.1 vs 8,368.2 (-0.00%) | Yes | None |
| BM_004 Houston-Rotterdam | 129 | 225 | 5,041.2 vs 5,041.2 (-0.00%) | Yes | None |
| BM_005 Houston-Tocopilla via Panama | 52 | 330 | 3,594.3 vs 3,594.3 (-0.00%) | Yes | None |
| BM_006 Houston-Tocopilla via Cape Horn | 111 | 367 | 9,972.6 vs 9,972.6 (+0.00%) | Yes | None |
| BM_007 Rotterdam-Durban via Suez | 103 | 438 | 7,943.3 vs 7,943.3 (-0.00%) | Yes | None |
| BM_008 Rotterdam-Durban via Cape | 71 | 499 | 7,018.4 vs 7,018.4 (-0.00%) | Yes | None |
| BM_009 POS_001-Singapore | 6 | 495 | 720.8 vs 720.8 (+0.00%) | Yes | None |
| Position 35N 40W-Rotterdam | 48 | 167 | 2,174.9 vs 2,174.9 (-0.00%) | Yes | None |
| Shanghai-Rotterdam (Arctic stays blocked) | 151 | 489 | 10,575.9 vs 10,575.9 (-0.00%) | Yes | None |
| Sydney-Valparaiso (Pacific crossing) | 28 | 455 | 6,400.8 vs 6,400.8 (+0.00%) | Yes | None |
| Singapore-Rotterdam excl. Suez and Panama | 117 | 499 | 11,856.3 vs 11,856.3 (+0.00%) | Yes | None |

**Multi-leg joins**

| Voyage | Largest gap between legs (nm) | Total = sum of legs |
| --- | --- | --- |
| BM_010 Singapore-Hong Kong-Colombo-Durban | 0.00 | Yes (8,271.0 nm) |
| Brief: Houston-Tocopilla (Panama)-Durban (Cape Horn) | 0.00 | Yes (10,652.2 nm) |

## 2. Required passages followed

| Required | Route | Distance (nm) | Evidence from the line | In passages_used |
| --- | --- | --- | --- | --- |
| PANAMA | USHOU to CLTOQ | 3,594.3 | passes 1.7 nm from the passage point | Yes |
| SUEZ | NLRTM to SGSIN | 8,368.2 | passes 0.9 nm from the passage point | Yes |
| GIBRALTAR | NLRTM to EGPSD | 3,295.8 | passes 2.2 nm from the passage point | Yes |
| MALACCA | LKCMB to HKHKG | 3,037.9 | passes 39.1 nm from the passage point | Yes |
| CAPE_HORN | USHOU to CLTOQ (Panama excluded) | 9,972.6 | rounds the cape (1 crossing south of it) | Yes |
| CAPE_GOOD_HOPE | NLRTM to ZADUR | 7,018.4 | rounds the cape (1 crossing south of it) | Yes |

## 3. Excluded passages avoided

| Excluded | Route | Normal (nm) | Excluded (nm) | Normal route uses it | Excluded route | In passages_used |
| --- | --- | --- | --- | --- | --- | --- |
| SUEZ | NLRTM to SGSIN | 8,368.2 | 11,856.3 | Yes | closest approach 1,790 nm | NO (good) |
| PANAMA | USHOU to CLTOQ | 3,594.3 | 9,773.2 | Yes | closest approach 784 nm | NO (good) |
| GIBRALTAR | NLRTM to EGPSD | 3,295.8 | 11,663.6 | Yes | closest approach 327 nm | NO (good) |
| MALACCA | LKCMB to HKHKG | 3,037.9 | 3,677.6 | Yes | closest approach 440 nm | NO (good) |
| CAPE_GOOD_HOPE | NLRTM to ZADUR | 7,018.4 | 7,943.3 | Yes | 0 crossings south of the cape | NO (good) |
| CAPE_HORN | position 57S 72W to ARBUE | 1,864.4 | 2,030.1 | Yes | 0 crossings south of the cape | NO (good) |

Rotterdam to Durban with Suez **and** the Cape of Good Hope excluded: 17,865.9 nm via PANAMA, using neither excluded passage; the API warns the route is over 50% longer.

## 4. Cape of Good Hope waypoint case

**Found 2 Dec, fixed by Member 2 in T30 (engine revision 0.1.0-t30.2), confirmed 3 Dec.**

- The cape's reference point (34.36 S, 18.47 E) snaps 29.9 nm north to a network node near Cape Town. Before T30, requiring the cape forced the route through that node: round the cape, into Table Bay and back out, adding 160.4 nm (Rotterdam to Durban 7,178.8 nm).
- Now: Rotterdam to Durban with the cape required is 7,018.4 nm, identical to the normal route (7,018.4 nm, same line), with no out-and-back spur (none) and 1 crossing south of the cape.
- Where the normal route does not round the cape, requiring it still works: Singapore to Rotterdam via the cape is 11,856.3 nm, rounds it (1 crossing) and stays 1,790 nm from Suez.
- Effect: BM_008 is now 7,018.4 nm, +0.9% against Publication 151's 6,954 nm (was +3.2%); the T20 Suez vs Cape difference is now 924.9 nm (was 764.5).

## 5. Passages reported vs the line

| Route | Rounds Cape Horn (independent check) | Rounds Cape of Good Hope | passages_used | Agree |
| --- | --- | --- | --- | --- |
| BM_001 Singapore-Hong Kong | no | no | (none) | Yes |
| BM_002 Rotterdam-Hamburg | no | no | (none) | Yes |
| BM_003 Singapore-Rotterdam | no | no | MALACCA, SUEZ, GIBRALTAR | Yes |
| BM_004 Houston-Rotterdam | no | no | (none) | Yes |
| BM_005 Houston-Tocopilla via Panama | no | no | PANAMA | Yes |
| BM_006 Houston-Tocopilla via Cape Horn | Yes | no | CAPE_HORN | Yes |
| BM_007 Rotterdam-Durban via Suez | no | no | GIBRALTAR, SUEZ | Yes |
| BM_008 Rotterdam-Durban via Cape | no | Yes | CAPE_GOOD_HOPE | Yes |
| BM_009 POS_001-Singapore | no | no | (none) | Yes |
| Position 35N 40W-Rotterdam | no | no | (none) | Yes |
| Shanghai-Rotterdam (Arctic stays blocked) | no | no | MALACCA, SUEZ, GIBRALTAR | Yes |
| Sydney-Valparaiso (Pacific crossing) | no | no | (none) | Yes |
| Singapore-Rotterdam excl. Suez and Panama | no | Yes | CAPE_GOOD_HOPE | Yes |
| 58S 70W-Buenos Aires (far south of Cape Horn) | Yes | no | CAPE_HORN | Yes |
| Rio-Cape Town (passes near the Cape without rounding it) | no | no | (none) | Yes |

The second finding of 2 Dec (capes reported only within 50 nm of their point, so 58 S 70 W to Buenos Aires was not reported as rounding Cape Horn) is also fixed in T30: capes are now reported by the same gate test used for exclusion, and every row above agrees with the independent check, including Rio to Cape Town, which passes within 17 nm of the cape without rounding it.

Test-design note: no port-to-port route in the dataset rounds Cape Horn (the network uses the Strait of Magellan), so the Cape Horn exclusion test starts from a vessel position west of the cape.

