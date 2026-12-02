"""Cape exclusion by 'gates' (T17 extension).

Problem: the searoute network has no edges tagged for Cape Horn or the Cape of
Good Hope, so there is nothing to block by name (see docs/T16_network_findings.md).

Solution: a cape is a *point where a ship rounds the southern tip of a
continent*.  To forbid rounding it we draw a **gate**: the cape's meridian,
running from the cape's reference point south to the pole.  The model treats encounters with this gate as cape traversal.
The routing backend indexes each gate-crossing edge without changing its original tag. Exclusion blocks those edges; detection and requirements
use the same predicate. Touching or following the gate is conservatively
counted as a gate encounter; the definition is a team modelling rule.

* Cape Horn gate        : meridian of the Cape Horn reference point, latitudes south of it.
  The Strait of Magellan and Beagle Channel lie north of the point, so they stay open
  under this project definition.
* Cape of Good Hope gate: same construction at the Cape of Good Hope reference point.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Sequence, Tuple

from .config import CAPE_GATE_PASSAGES

LonLat = Tuple[float, float]


def _norm_lon(lon: float) -> float:
    return ((lon + 180.0) % 360.0) - 180.0


def crossing_latitude(a: Sequence[float], b: Sequence[float], meridian: float) -> Optional[float]:
    """Latitude where the great-circle segment a-b crosses ``meridian`` (None if it does not)."""
    lon1, lat1 = _norm_lon(a[0]), a[1]
    lon2, lat2 = _norm_lon(b[0]), b[1]
    # Unwrap the short great-circle arc, then use the equivalent gate longitude
    # nearest its midpoint. Works for already-unwrapped paths as well.
    lon2 += 360 * round((lon1 - lon2) / 360)
    m = _norm_lon(meridian)
    m += 360 * round(((lon1 + lon2) / 2 - m) / 360)
    if abs(lon1 - lon2) < 1e-10 and abs(lat1 - lat2) < 1e-10:
        return None                     # stationary/duplicate point is not traversal
    d1, d2 = lon1 - m, lon2 - m
    if abs(d1) < 1e-10:
        d1 = 0.0
    if abs(d2) < 1e-10:
        d2 = 0.0
    if d1 * d2 > 0:
        return None
    if d1 == 0 and d2 == 0:
        return min(lat1, lat2)
    if d1 == 0:
        return lat1
    if d2 == 0:
        return lat2
    p1, p2 = math.radians(lat1), math.radians(lat2)
    l1, l2, lm = math.radians(lon1), math.radians(lon2), math.radians(m)
    num = math.sin(p1) * math.cos(p2) * math.sin(lm - l2) - math.sin(p2) * math.cos(p1) * math.sin(lm - l1)
    den = math.cos(p1) * math.cos(p2) * math.sin(l1 - l2)
    return math.degrees(math.atan(num / den)) if den else None


@dataclass(frozen=True)
class Gate:
    """A line along ``meridian`` from ``lat_limit`` southwards to the pole."""
    passage_id: str
    meridian: float
    lat_limit: float

    def blocks_segment(self, a: Sequence[float], b: Sequence[float]) -> bool:
        lat = crossing_latitude(a, b, self.meridian)
        return lat is not None and lat <= self.lat_limit + 1e-9

    def crossed_by(self, path: Sequence[Sequence[float]]) -> bool:
        return any(self.blocks_segment(path[i], path[i + 1]) for i in range(len(path) - 1))


def gate_for(passage) -> Gate:
    """Build the gate for a Passage object (longitude/latitude from the Passage Reference tab)."""
    if passage.passage_id not in CAPE_GATE_PASSAGES:
        raise ValueError(f"{passage.passage_id} has no gate definition")
    return Gate(passage.passage_id, passage.longitude, passage.latitude)


