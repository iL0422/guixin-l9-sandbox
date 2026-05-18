from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RankedHit:
    candidate_id: str
    rank: int
    score: float
    source: str


def weighted_rrf(
    hit_lists: list[list[RankedHit]],
    weights: dict[str, float] | None = None,
    k: int = 60,
) -> list[tuple[str, float, dict[str, float]]]:
    """手写 Weighted RRF：score += weight / (k + rank)。"""
    weights = weights or {}
    fused: dict[str, float] = {}
    trace: dict[str, dict[str, float]] = {}

    for hits in hit_lists:
        for hit in hits:
            if hit.rank <= 0:
                continue
            contribution = weights.get(hit.source, 1.0) / (k + hit.rank)
            fused[hit.candidate_id] = fused.get(hit.candidate_id, 0.0) + contribution
            trace.setdefault(hit.candidate_id, {})[hit.source] = round(contribution, 6)

    return sorted(
        ((candidate_id, score, trace[candidate_id]) for candidate_id, score in fused.items()),
        key=lambda item: item[1],
        reverse=True,
    )
