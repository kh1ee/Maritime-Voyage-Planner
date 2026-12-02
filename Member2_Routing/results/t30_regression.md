# T30 defect regression — corrected routing engine

All figures below were calculated using the supplied workbook and searoute 1.6.0 network.
The old forced-waypoint result was reproduced separately with the original library calls.

| Rotterdam → Durban case | Distance (NM) | Result |
|---|---:|---|
| Old mandatory cape waypoint | 7,178.8 | Historical detour; waypoint snapped 29.9 NM north to [18.428192, -33.862433] |
| Corrected unconstrained | 7,018.4 | Cape gate detected |
| Corrected required Cape of Good Hope | 7,018.4 | Identical geometry; requirement verified |
| Corrected excluded Cape of Good Hope | 7,943.3 | Suez alternative; no gate encounter |

**Removed unnecessary distance: 160.4 NM.**

| Passage detection case | Closest approach (NM) | Old proximity rule | Gate encounter | New result |
|---|---:|---|---|---|
| Rio → Cape Town | 16.53 | Detected | No | Cape not reported |
| Actual far-south network edge, Cape Horn | 243.96 | Missed | Yes | Cape reported |
| Same far-south endpoints, Cape Horn excluded | 99.36 | Diagnostic only | No | Cape not reported |

All assertions passed. These checks establish compliance with the team's modelled gate definition, not real-world navigational clearance.
The independently published NGA percentage discrepancy reported by the team (3.2% → 0.9%) has not been independently re-verified here.
See `t30_regression.json` for full route geometries and passage evidence.
