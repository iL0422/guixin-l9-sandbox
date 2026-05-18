from __future__ import annotations

import re
from dataclasses import dataclass

from mocks.mock_pgvector import mock_hnsw_cosine_search
from retrieval.rrf import RankedHit


def build_vector(dim: int, hot: dict[int, float]) -> tuple[float, ...]:
    values = [0.0] * dim
    for index, value in hot.items():
        if 0 <= index < dim:
            values[index] = value
    return tuple(values)


@dataclass(frozen=True)
class CandidateProfile:
    candidate_id: str
    name: str
    verified_skills: tuple[str, ...]
    city: str
    remote: bool
    ability_vec_32: tuple[float, ...]
    ability_vec_128: tuple[float, ...]
    ability_vec_1024: tuple[float, ...]
    reranker_payload: str


MOCK_CANDIDATES: tuple[CandidateProfile, ...] = (
    CandidateProfile(
        candidate_id="c001",
        name="Lin Chen",
        verified_skills=("Python", "FastAPI", "Redis", "PostgreSQL", "RRF", "pgvector"),
        city="武汉",
        remote=True,
        ability_vec_32=build_vector(32, {2: 0.84, 7: 0.78, 12: 0.81}),
        ability_vec_128=build_vector(128, {18: 0.82, 33: 0.74, 77: 0.88}),
        ability_vec_1024=build_vector(1024, {145: 0.87, 221: 0.71, 411: 0.86, 502: 0.73}),
        reranker_payload="候选人在 FastAPI 和 PostgreSQL 混合检索任务中实现三层召回、RRF 融合与 Redis 故障降级，代码边界清晰。",
    ),
    CandidateProfile(
        candidate_id="c002",
        name="Mo Zhang",
        verified_skills=("Go", "Redis", "Distributed Locks", "Kubernetes", "High Concurrency"),
        city="上海",
        remote=True,
        ability_vec_32=build_vector(32, {2: 0.91, 5: 0.66, 12: 0.74}),
        ability_vec_128=build_vector(128, {18: 0.94, 64: 0.7, 77: 0.69}),
        ability_vec_1024=build_vector(1024, {145: 0.96, 146: 0.83, 502: 0.78, 610: 0.69}),
        reranker_payload="候选人在 Go 微服务残卷中定位 Redis 分布式锁死锁，补充租约续期、幂等释放和节点宕机降级。",
    ),
    CandidateProfile(
        candidate_id="c003",
        name="Yi Wang",
        verified_skills=("React", "TypeScript", "Product Thinking", "PRD"),
        city="杭州",
        remote=False,
        ability_vec_32=build_vector(32, {4: 0.88, 9: 0.76}),
        ability_vec_128=build_vector(128, {45: 0.86, 91: 0.72}),
        ability_vec_1024=build_vector(1024, {310: 0.82, 733: 0.77}),
        reranker_payload="候选人擅长产品化表达和前端交互，但缺少 Redis 并发控制和后端故障恢复证据。",
    ),
    CandidateProfile(
        candidate_id="c004",
        name="Han Liu",
        verified_skills=("Python", "Celery", "PostgreSQL", "Observability", "High Concurrency"),
        city="武汉",
        remote=True,
        ability_vec_32=build_vector(32, {2: 0.76, 7: 0.82, 11: 0.68}),
        ability_vec_128=build_vector(128, {18: 0.73, 33: 0.83, 76: 0.72}),
        ability_vec_1024=build_vector(1024, {145: 0.72, 411: 0.74, 502: 0.81, 733: 0.85}),
        reranker_payload="候选人在任务队列和观测性方面表现稳定，能处理高并发下的超时、重试和告警闭环。",
    ),
    CandidateProfile(
        candidate_id="c005",
        name="Kai Xu",
        verified_skills=("Java", "MySQL", "Spring", "Caching"),
        city="成都",
        remote=True,
        ability_vec_32=build_vector(32, {2: 0.55, 6: 0.7}),
        ability_vec_128=build_vector(128, {18: 0.52, 52: 0.76}),
        ability_vec_1024=build_vector(1024, {145: 0.48, 250: 0.76}),
        reranker_payload="候选人有缓存经验，但缺少分布式锁异常注入和 PostgreSQL 向量检索证据。",
    ),
)


def rpc_filter_candidates(city: str | None = None, remote: bool | None = None) -> list[CandidateProfile]:
    candidates = list(MOCK_CANDIDATES)
    if city:
        candidates = [candidate for candidate in candidates if candidate.city == city]
    if remote is True:
        candidates = [candidate for candidate in candidates if candidate.remote]
    return candidates


def _ranked_hits(rows: list[tuple[str, float]], source: str) -> list[RankedHit]:
    return [
        RankedHit(candidate_id=candidate_id, rank=index + 1, score=score, source=source)
        for index, (candidate_id, score) in enumerate(rows)
        if score > 0
    ]


def rpc_recall_vec32(candidates: list[CandidateProfile], target_vector: tuple[float, ...], limit: int = 200) -> list[RankedHit]:
    rows = mock_hnsw_cosine_search(candidates, lambda c: c.ability_vec_32, target_vector, limit)
    return _ranked_hits(rows, "l1_vec32")


def rpc_recall_vec128(candidates: list[CandidateProfile], candidate_ids: set[str], target_vector: tuple[float, ...], limit: int = 80) -> list[RankedHit]:
    narrowed = [candidate for candidate in candidates if candidate.candidate_id in candidate_ids]
    rows = mock_hnsw_cosine_search(narrowed, lambda c: c.ability_vec_128, target_vector, limit)
    return _ranked_hits(rows, "l2_vec128")


def rpc_recall_vec1024(candidates: list[CandidateProfile], candidate_ids: set[str], target_vector: tuple[float, ...], limit: int = 40) -> list[RankedHit]:
    narrowed = [candidate for candidate in candidates if candidate.candidate_id in candidate_ids]
    rows = mock_hnsw_cosine_search(narrowed, lambda c: c.ability_vec_1024, target_vector, limit)
    return _ranked_hits(rows, "l3_vec1024")


def rpc_sparse_profile_recall(candidates: list[CandidateProfile], tags: tuple[str, ...], limit: int = 80) -> list[RankedHit]:
    rows = []
    for candidate in candidates:
        skills = set(candidate.verified_skills)
        exact_hits = len(set(tags) & skills)
        payload_hits = sum(1 for tag in tags if re.search(re.escape(tag), candidate.reranker_payload, re.IGNORECASE))
        rows.append((candidate.candidate_id, exact_hits * 1.0 + payload_hits * 0.35))
    rows.sort(key=lambda item: item[1], reverse=True)
    return _ranked_hits(rows[:limit], "sparse_jsonb_bm25")
