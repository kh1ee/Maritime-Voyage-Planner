"""Routing on searoute 1.6.0's Marnet, with verified passage constraints.

Use the library's NetworkX graph, spherical nearest-node snapping, edge weights (km), and
geometry-length calculation (nautical miles). Ordinary routes use NetworkX's
bidirectional Dijkstra, the same search used by searoute. Required passages
are edge conditions, not snapped stops: a state-aware Dijkstra search finds
an optimum over (node, visited-required-passages) when the ordinary path
is not compliant. The graph and its original passage labels remain immutable.
"""
from __future__ import annotations

import heapq
import itertools
import math
import threading
from dataclasses import dataclass
from functools import lru_cache
from typing import Dict, List, Optional, Sequence, Tuple

import networkx as nx

from . import errors
from .config import DEFAULT_RESTRICTION_TAGS, ROUTING_REVISION, TAG_TO_PASSAGE
from .errors import VoyagePlannerError
from .gates import Gate
from .geo import haversine_nm

try:
    import searoute as _sr
    from searoute.searoute import get_graphs
    from searoute.utils import distance_length
    from searoute.classes.passages import Passage
except ImportError as exc:  # pragma: no cover
    raise ImportError("searoute-py is required: pip install searoute==1.6.0") from exc

LonLat = Tuple[float, float]
_GRAPH_LOCK = threading.RLock()


@dataclass(frozen=True)
class PassageEvent:
    passage_id: str
    method: str
    segment_index: int
    start_node: LonLat
    end_node: LonLat
    network_tag: Optional[str] = None


@dataclass(frozen=True)
class LegResult:
    distance_nm: float
    coordinates: Tuple[LonLat, ...]
    traversed_tags: Tuple[str, ...]
    origin_node: LonLat
    destination_node: LonLat
    origin_snap_nm: float
    destination_snap_nm: float
    passage_events: Tuple[PassageEvent, ...] = ()


def _installed_version() -> str:
    try:
        from importlib.metadata import version
        return version("searoute")
    except Exception:  # pragma: no cover
        return getattr(_sr, "__version__", "unknown")


def _continuous_coordinates(nodes: Sequence[LonLat]) -> Tuple[LonLat, ...]:
    """Keep adjacent longitudes continuous across the antimeridian."""
    coords: List[LonLat] = []
    for lon, lat in nodes:
        if coords:
            lon += 360 * round((coords[-1][0] - lon) / 360)
        coords.append((lon, lat))
    if len(coords) == 1:
        coords *= 2
    return tuple(coords)


class SearouteBackend:
    name = "searoute-py"

    def __init__(self) -> None:
        self.version = _installed_version()
        self._graph = None
        self._node_vectors = None

    def _network(self):
        with _GRAPH_LOCK:
            if self._graph is None:
                self._graph, _ = get_graphs(None, None, "networkx")
            return self._graph

    @staticmethod
    def _unit_vector(point):
        lon, lat = map(math.radians, point)
        return (math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat))

    @lru_cache(maxsize=8192)
    def _snap(self, point: LonLat) -> LonLat:
        """Nearest node by spherical distance, not Euclidean degrees.

        Keep exact graph coordinates where possible; stable sorted-node tie
        breaking makes equivalent longitudes and polar queries reproducible.
        """
        graph = self._network()
        if point in graph and abs(point[0]) != 180 and abs(point[1]) != 90:
            return point
        # Canonicalise the seam and poles before comparing vectors.
        lon, lat = point
        lon = 0.0 if abs(lat) == 90 else (lon + 180) % 360 - 180
        if (lon, lat) in graph:
            return (lon, lat)
        with _GRAPH_LOCK:
            if self._node_vectors is None:
                self._node_vectors = tuple((n, self._unit_vector(n)) for n in sorted(graph))
        x, y, z = self._unit_vector((lon, lat))
        # Squared chord distance avoids precision loss for nearby nodes.
        return min(self._node_vectors, key=lambda item: (item[1][0]-x)**2 +
                   (item[1][1]-y)**2 + (item[1][2]-z)**2)[0]

    @staticmethod
    def _ordered_gates(gates: Sequence[Gate]) -> Tuple[Gate, ...]:
        return tuple(sorted(set(gates), key=lambda g: (g.passage_id, g.meridian, g.lat_limit)))

    def shortest_leg(self, origin: LonLat, destination: LonLat,
                     exclude_tags: Sequence[str] = (), gates: Sequence[Gate] = (),
                     *, required: Sequence[str] = (),
                     passage_gates: Sequence[Gate] = ()) -> LegResult:
        """Shortest permitted path; each required passage must be traversed.

        ``gates`` are excluded cape gates. ``passage_gates`` are the reference
        gates for detection and required routing. No request mutates Marnet.
        """
        for lon, lat in (origin, destination):
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise VoyagePlannerError(errors.INVALID_COORDINATES,
                                         f"Coordinates out of range: lat={lat}, lon={lon}.")
        blocked = tuple(sorted(set(DEFAULT_RESTRICTION_TAGS) | set(exclude_tags)))
        gates = self._ordered_gates(gates)
        all_gates = self._ordered_gates(tuple(passage_gates) + gates)
        required = tuple(sorted(set(required)))
        known = set(TAG_TO_PASSAGE.values()) | {g.passage_id for g in all_gates}
        if set(required) - known:
            raise VoyagePlannerError(errors.INVALID_PASSAGE, "Unknown required passage in backend request.")
        return self._cached_leg(tuple(map(float, origin)), tuple(map(float, destination)),
                                blocked, gates, required, all_gates)

    def engine_info(self) -> Dict[str, object]:
        graph = self._network()
        return {"name": self.name, "version": self.version, "revision": ROUTING_REVISION,
                "units": "nautical miles", "default_restrictions": list(DEFAULT_RESTRICTION_TAGS),
                "append_orig_dest": False, "snapping_method": "nearest spherical network node", "network_nodes": graph.number_of_nodes(),
                "network_edges": graph.number_of_edges(),
                "required_passage_method": "verified edge traversal (state-aware Dijkstra)",
                "cape_detection_method": "same geographic gate predicate as exclusion"}

    @lru_cache(maxsize=32)
    def _gate_edges(self, gates: Tuple[Gate, ...]):
        """Index gate-crossing edges once; do not overwrite native passage tags."""
        graph = self._network()
        hits = {}
        for u, v in graph.edges():
            ids = tuple(g.passage_id for g in gates if g.blocks_segment(u, v))
            if ids:
                hits[u, v] = hits[v, u] = ids
        return hits

    @lru_cache(maxsize=8192)
    def _cached_leg(self, origin: LonLat, destination: LonLat, blocked: Tuple[str, ...],
                    gates: Tuple[Gate, ...], required: Tuple[str, ...],
                    all_gates: Tuple[Gate, ...]) -> LegResult:
        graph = self._network()
        source = self._snap(origin)
        target = self._snap(destination)
        gate_edges = self._gate_edges(all_gates)
        blocked_tags = set(blocked)
        blocked_capes = {g.passage_id for g in gates}

        def weight(u, v, attrs):
            # Returning None hides the edge from NetworkX; no global restriction
            # state or relabelling that could erase a canal tag is needed.
            if attrs.get("passage") in blocked_tags or blocked_capes.intersection(gate_edges.get((u, v), ())):
                return None
            return attrs["weight"]

        def events_on_edge(u, v):
            tag = graph[u][v].get("passage")
            pid = TAG_TO_PASSAGE.get(tag)
            return ((pid,) if pid else ()) + gate_edges.get((u, v), ())

        try:
            _, path = nx.bidirectional_dijkstra(graph, source, target, weight=weight)
        except nx.NetworkXNoPath:
            raise VoyagePlannerError(errors.ROUTE_NOT_FOUND,
                                     "No sea route exists with the current passage restrictions.") from None

        required_set = set(required)
        seen = {pid for u, v in zip(path, path[1:]) for pid in events_on_edge(u, v)}
        if not required_set.issubset(seen):
            path = self._required_path(graph, source, target, weight, events_on_edge, required)

        tags, events = [], []
        for i, (u, v) in enumerate(zip(path, path[1:])):
            tag = graph[u][v].get("passage")
            if tag and tag not in tags:
                tags.append(tag)
            pid = TAG_TO_PASSAGE.get(tag)
            if pid:
                events.append(PassageEvent(pid, "network_edge_tag", i, u, v, tag))
            for cape in gate_edges.get((u, v), ()):
                events.append(PassageEvent(cape, "cape_gate", i, u, v))

        # Fail closed rather than report a successful but noncompliant route.
        detected = {e.passage_id for e in events}
        if not required_set.issubset(detected) or detected.intersection(blocked_capes) or set(tags).intersection(blocked_tags):
            raise VoyagePlannerError(errors.ROUTE_NOT_FOUND, "Calculated path failed passage verification.")
        coords = _continuous_coordinates(path)
        for gate in gates:
            if gate.crossed_by(coords):
                raise VoyagePlannerError(errors.ROUTE_NOT_FOUND, "Calculated geometry crosses an excluded cape gate.")
        return LegResult(float(distance_length(coords, units="naut")), coords,
                         tuple(sorted(Passage.filter_valid_passages(tags))),
                         source, target, haversine_nm(origin, source), haversine_nm(destination, target),
                         tuple(events))

    @staticmethod
    def _required_path(graph, source, target, weight, edge_passages, required):
        """Dijkstra on (node, mask) states, using the original graph weights.

        A bit is set only when an eligible edge is traversed. Unlike forced
        waypoints this permits the globally least-weight qualifying walk, in
        any order. At most 2**4 masks per node (the engine's request limit).
        """
        bits = {pid: 1 << i for i, pid in enumerate(required)}
        goal_mask = (1 << len(bits)) - 1
        start = (source, 0)
        best = {start: 0.0}
        prev = {}
        counter = itertools.count()
        queue = [(0.0, next(counter), start)]
        while queue:
            cost, _, state = heapq.heappop(queue)
            if cost != best.get(state):
                continue
            node, mask = state
            if node == target and mask == goal_mask:
                path = [node]
                while state != start:
                    state = prev[state]
                    path.append(state[0])
                return path[::-1]
            for neighbour, attrs in graph.adj[node].items():
                w = weight(node, neighbour, attrs)
                if w is None or not math.isfinite(w):
                    continue
                new_mask = mask
                for pid in edge_passages(node, neighbour):
                    new_mask |= bits.get(pid, 0)
                next_state = (neighbour, new_mask)
                candidate = cost + w
                if candidate < best.get(next_state, math.inf):
                    best[next_state] = candidate
                    prev[next_state] = state
                    heapq.heappush(queue, (candidate, next(counter), next_state))
        raise VoyagePlannerError(errors.ROUTE_NOT_FOUND,
                                 "No sea route traverses all required passages with the current exclusions.")
