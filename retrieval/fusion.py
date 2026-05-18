from __future__ import annotations

from retrieval.rrf import RankedHit, weighted_rrf


class RRFMerger:
    def __init__(self, weights: dict[str, float], k: int = 60) -> None:
        self.weights = weights
        self.k = k

    def merge(self, hit_lists: list[list[RankedHit]]) -> list[tuple[str, float, dict[str, float]]]:
        return weighted_rrf(hit_lists, weights=self.weights, k=self.k)
