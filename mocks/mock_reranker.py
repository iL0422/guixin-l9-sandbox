from __future__ import annotations

import re
from typing import Protocol


class RerankCandidate(Protocol):
    candidate_id: str
    verified_skills: tuple[str, ...]
    reranker_payload: str


def mock_bge_rerank(query: str, candidates: list[RerankCandidate]) -> dict[str, float]:
    """Mock Cross-Encoder/BGE reranker。

    该步骤只在 RRF Top-N 之后运行，不参与 recall 和 fusion，
    以满足 RRF 阶段禁止调用 LLM/模型的要求。
    """
    query_terms = set(re.findall(r"[A-Za-z]+|[\u4e00-\u9fff]{2,}", query.lower()))
    scores = {}
    for candidate in candidates:
        text = f"{' '.join(candidate.verified_skills)} {candidate.reranker_payload}".lower()
        overlap = sum(1 for term in query_terms if term in text)
        scores[candidate.candidate_id] = min(1.0, 0.45 + overlap * 0.08)
    return scores
