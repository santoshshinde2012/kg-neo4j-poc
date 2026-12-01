"""Louvain community detection in plain Python, the offline fallback for the Leiden detector.

Louvain modularity optimization in plain Python: move single nodes to the neighbor group that raises modularity
most, then treat each group as one node and repeat. Order is fixed and ties go to the smaller id, so a rebuild on
the same graph gives the same groups.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping

MAX_PASSES = 20
MIN_GAIN = 1e-9


class LouvainDetector:
    """Finds communities with the Louvain method."""

    def detect(self, edges: Mapping[tuple[str, str], float]) -> list[set[str]]:
        """Groups of node ids from weighted undirected edges. Every node appears in exactly one group."""
        adjacency: dict[str, dict[str, float]] = defaultdict(dict)
        for (a, b), w in edges.items():
            if a == b:
                continue
            adjacency[a][b] = adjacency[a].get(b, 0.0) + w
            adjacency[b][a] = adjacency[b].get(a, 0.0) + w
        groups: dict[str, set[str]] = {n: {n} for n in adjacency}  # supernode -> original nodes
        graph = {n: dict(nbrs) for n, nbrs in adjacency.items()}
        while True:
            moved, assignment = self._local_moves(graph)
            if not moved:
                break
            merged: dict[str, set[str]] = defaultdict(set)
            for node, community in assignment.items():
                merged[community] |= groups[node]
            graph = self._aggregate(graph, assignment)
            groups = dict(merged)
        return [set(g) for g in sorted(groups.values(), key=sorted)]

    def _local_moves(self, graph: dict[str, dict[str, float]]) -> tuple[bool, dict[str, str]]:
        """Move nodes to the neighboring community that gains the most."""
        community = {n: n for n in graph}
        degree = {n: sum(nbrs.values()) for n, nbrs in graph.items()}
        total = sum(degree.values()) / 2
        if total == 0:
            return False, community
        weight = dict(degree)  # total degree of each community
        moved_any = False
        for _ in range(MAX_PASSES):
            moved = False
            for node in sorted(graph):
                own = community[node]
                links: dict[str, float] = defaultdict(float)
                for other, w in graph[node].items():
                    links[community[other]] += w
                weight[own] -= degree[node]
                best, best_gain = own, links.get(own, 0.0) - weight[own] * degree[node] / (2 * total)
                for candidate in sorted(links):
                    gain = links[candidate] - weight[candidate] * degree[node] / (2 * total)
                    if gain > best_gain + MIN_GAIN:
                        best, best_gain = candidate, gain
                weight[best] += degree[node]
                if best != own:
                    community[node] = best
                    moved = moved_any = True
            if not moved:
                break
        return moved_any, community

    def _aggregate(self, graph: dict[str, dict[str, float]], community: dict[str, str]) -> dict[str, dict[str, float]]:
        """Collapse each community into one node for the next round."""
        out: dict[str, dict[str, float]] = defaultdict(dict)
        for node, nbrs in graph.items():
            for other, w in nbrs.items():
                a, b = community[node], community[other]
                out[a][b] = out[a].get(b, 0.0) + w
        return {k: dict(v) for k, v in out.items()}
