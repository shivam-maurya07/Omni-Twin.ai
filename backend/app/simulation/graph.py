"""
Spatio-temporal assembly-line graph.

The physical layout described in the pitch doc is a serpentine line of 30
stations (5 per row, 6 rows). Materially, a vehicle always advances to
"the next station in sequence" -- so the flow graph is a simple directed
path -- but we keep it as an explicit NetworkX graph (rather than a plain
list) so:

  * the causal / propagation engines can reason about hop-distance and
    neighbourhoods generically,
  * it is straightforward to extend later with parallel branches, rework
    loops, or multiple lines feeding a shared final-assembly station.

We label this the "Spatio-Temporal Graph Prediction Engine" in the UI and
docs. It is an honest, CPU-friendly graph + temporal-propagation
implementation -- NOT a trained graph neural network (STGNN/GLTC). See
README "Limitations" for the distinction.
"""
from __future__ import annotations

import networkx as nx

from app.config import NUM_STATIONS, STATIONS_PER_ROW, STATION_TYPE_CYCLE


def station_id(index: int) -> str:
    """1-indexed station index -> display id, e.g. 1 -> 'S01'."""
    return f"S{index:02d}"


def build_line_graph() -> nx.DiGraph:
    g = nx.DiGraph()
    for i in range(1, NUM_STATIONS + 1):
        row = (i - 1) // STATIONS_PER_ROW
        col_in_row = (i - 1) % STATIONS_PER_ROW
        # serpentine layout: even rows left->right, odd rows right->left
        col = col_in_row if row % 2 == 0 else (STATIONS_PER_ROW - 1 - col_in_row)
        station_type = STATION_TYPE_CYCLE[(i - 1) % len(STATION_TYPE_CYCLE)]
        g.add_node(
            i,
            sid=station_id(i),
            name=f"{station_type} {station_id(i)}",
            type=station_type,
            row=row,
            col=col,
        )
    for i in range(1, NUM_STATIONS):
        g.add_edge(i, i + 1, hop_delay=1)
    return g


LINE_GRAPH = build_line_graph()


def downstream_of(index: int, max_hops: int = 6):
    """Ordered list of (hop_distance, station_index) reachable downstream."""
    out = []
    frontier = [index]
    seen = {index}
    hop = 0
    while frontier and hop < max_hops:
        hop += 1
        nxt = []
        for n in frontier:
            for succ in LINE_GRAPH.successors(n):
                if succ not in seen:
                    seen.add(succ)
                    nxt.append(succ)
                    out.append((hop, succ))
        frontier = nxt
    return out


def upstream_of(index: int, max_hops: int = 6):
    out = []
    frontier = [index]
    seen = {index}
    hop = 0
    while frontier and hop < max_hops:
        hop += 1
        nxt = []
        for n in frontier:
            for pred in LINE_GRAPH.predecessors(n):
                if pred not in seen:
                    seen.add(pred)
                    nxt.append(pred)
                    out.append((hop, pred))
        frontier = nxt
    return out
