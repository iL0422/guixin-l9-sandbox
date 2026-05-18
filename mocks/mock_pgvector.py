from __future__ import annotations

import math
from typing import Iterable, Protocol


class VectorCandidate(Protocol):
    candidate_id: str


def cosine_similarity(left: Iterable[float], right: Iterable[float]) -> float:
    dot = 0.0
    left_norm = 0.0
    right_norm = 0.0
    for a, b in zip(left, right):
        dot += a * b
        left_norm += a * a
        right_norm += b * b
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return dot / (math.sqrt(left_norm) * math.sqrt(right_norm))


def mock_hnsw_cosine_search(
    candidates: list[VectorCandidate],
    vector_getter,
    target_vector: tuple[float, ...],
    limit: int,
) -> list[tuple[str, float]]:
    """本地 Mock pgvector/HNSW cosine recall。

    生产替换为：
    SELECT candidate_id, 1 - (ability_vec_N <=> :target) AS score
    FROM candidate_vectors
    ORDER BY ability_vec_N <=> :target
    LIMIT :limit;
    """
    ranked = [
        (candidate.candidate_id, cosine_similarity(target_vector, vector_getter(candidate)))
        for candidate in candidates
    ]
    return sorted(ranked, key=lambda item: item[1], reverse=True)[:limit]
