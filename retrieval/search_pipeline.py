from __future__ import annotations

import json
import uuid

from fastapi import FastAPI
from pydantic import BaseModel, Field

from mocks.mock_rpc import CandidateProfile, rpc_filter_candidates
from retrieval.fusion import RRFMerger
from retrieval.recall import HierarchicalRecallService
from retrieval.rerank import CrossEncoderRerankMock
from retrieval.vector_router import HierarchicalVectorRouter


app = FastAPI(title="Guixin L9 Hybrid Search Pipeline", version="1.0.0")

DEFAULT_QUERY = "需要一个能在高并发下处理 Redis 分布式死锁的后端，不限语言"
RRF_TOP_N = 50
FINAL_RERANK_WEIGHT = 0.65
FINAL_RECALL_WEIGHT = 0.35
RRF_SCORE_NORMALIZER = 30
RECALL_WEIGHTS = {
    "l1_vec32": 0.15,
    "l2_vec128": 0.25,
    "l3_vec1024": 0.40,
    "sparse_jsonb_bm25": 0.20,
}


class SearchFilters(BaseModel):
    city: str | None = None
    remote: bool | None = None


class SearchRequest(BaseModel):
    query: str = Field(default=DEFAULT_QUERY, min_length=1)
    top_k: int = Field(default=3, ge=1, le=20)
    filters: SearchFilters = Field(default_factory=SearchFilters)


class CandidateResult(BaseModel):
    candidate_id: str
    name: str
    final_score: float
    rrf_score: float
    rerank_score: float
    score_breakdown: dict[str, float | dict[str, float]]
    verified_skills: list[str]
    radar: dict[str, float]
    explanation: str


class SearchResponse(BaseModel):
    trace_id: str
    search_session_id: str
    parsed_query: dict
    recall_trace: dict
    results: list[CandidateResult]


def radar_from_candidate(candidate: CandidateProfile) -> dict[str, float]:
    return {
        "concurrency": round(max(candidate.ability_vec_1024[145], candidate.ability_vec_1024[146]), 3),
        "data_modeling": round(candidate.ability_vec_1024[221], 3),
        "retrieval": round(candidate.ability_vec_1024[411], 3),
        "fault_tolerance": round(candidate.ability_vec_1024[502], 3),
        "delivery": round(candidate.ability_vec_1024[733], 3),
    }


class HybridSearchPipeline:
    def __init__(self) -> None:
        self.vector_router = HierarchicalVectorRouter()
        self.recall_service = HierarchicalRecallService()
        self.rrf_merger = RRFMerger(RECALL_WEIGHTS)
        self.reranker = CrossEncoderRerankMock()

    def search(self, request: SearchRequest) -> SearchResponse:
        trace_id = str(uuid.uuid4())
        # Task 4-1：Mock Query Parser，将 HR 查询转成 tags 与 32/128/1024 三层目标向量。
        parsed = self.vector_router.parse(request.query)
        # Mock RPC：真实环境这里会走 Supabase filter gate。
        candidates = rpc_filter_candidates(city=request.filters.city, remote=request.filters.remote)
        # Task 4-2：L1 32D、L2 128D、L3 1024D 与 Sparse Sidecar 分层召回。
        recall_hits = self.recall_service.recall(parsed, candidates)
        channel_raw_scores = self._channel_raw_scores(recall_hits)
        # Task 4-3：手写 Weighted RRF，禁止在此阶段调用模型。
        fused = self.rrf_merger.merge(list(recall_hits.values()))

        top_fused_ids = [candidate_id for candidate_id, _, _ in fused[:RRF_TOP_N]]
        candidate_map = {candidate.candidate_id: candidate for candidate in candidates}
        fused_candidates = [candidate_map[candidate_id] for candidate_id in top_fused_ids if candidate_id in candidate_map]
        # Task 4-4：RRF Top-N 后再进入 Mock Cross-Encoder rerank。
        rerank_scores = self.reranker.score(request.query, fused_candidates)

        rows = []
        for candidate_id, rrf_score, source_trace in fused:
            candidate = candidate_map[candidate_id]
            rerank_score = rerank_scores.get(candidate_id, 0.0)
            normalized_rrf = min(1.0, rrf_score * RRF_SCORE_NORMALIZER)
            final_score = FINAL_RERANK_WEIGHT * rerank_score + FINAL_RECALL_WEIGHT * normalized_rrf
            rows.append((candidate, rrf_score, normalized_rrf, rerank_score, final_score, source_trace))

        rows.sort(key=lambda item: item[4], reverse=True)
        results = [
            CandidateResult(
                candidate_id=row[0].candidate_id,
                name=row[0].name,
                final_score=round(row[4], 6),
                rrf_score=round(row[1], 6),
                rerank_score=round(row[3], 6),
                # 面向评审的 score breakdown：能看到每个通道如何影响最终排序。
                score_breakdown={
                    "l1_vec32": channel_raw_scores.get(row[0].candidate_id, {}).get("l1_vec32", 0.0),
                    "l2_vec128": channel_raw_scores.get(row[0].candidate_id, {}).get("l2_vec128", 0.0),
                    "l3_vec1024": channel_raw_scores.get(row[0].candidate_id, {}).get("l3_vec1024", 0.0),
                    "sparse_jsonb_bm25": channel_raw_scores.get(row[0].candidate_id, {}).get("sparse_jsonb_bm25", 0.0),
                    "rrf_raw": round(row[1], 6),
                    "rrf_normalized": round(row[2], 6),
                    "rerank": round(row[3], 6),
                    "final_formula": {
                        "recall_weight": FINAL_RECALL_WEIGHT,
                        "rerank_weight": FINAL_RERANK_WEIGHT,
                    },
                },
                verified_skills=list(row[0].verified_skills),
                radar=radar_from_candidate(row[0]),
                explanation=f"RRF sources={row[5]}; reranker matched query against verified evidence payload.",
            )
            for row in rows[: request.top_k]
        ]

        return SearchResponse(
            trace_id=trace_id,
            search_session_id=str(uuid.uuid4()),
            parsed_query={
                "tags": list(parsed.tags),
                "target_vector_non_zero": {
                    "vec32": sum(1 for value in parsed.target_vec_32 if value > 0),
                    "vec128": sum(1 for value in parsed.target_vec_128 if value > 0),
                    "vec1024": sum(1 for value in parsed.target_vec_1024 if value > 0),
                },
            },
            recall_trace={
                "channels": {
                    "l1_vec32": "32D coarse pgvector recall",
                    "l2_vec128": "128D mid-level pgvector recall constrained by L1 IDs",
                    "l3_vec1024": "1024D fine pgvector recall constrained by L2 IDs",
                    "sparse_jsonb_bm25": "JSONB/GIN sparse sidecar recall",
                },
                "channel_weights": RECALL_WEIGHTS,
                "l1_count": len(recall_hits["l1_vec32"]),
                "l2_count": len(recall_hits["l2_vec128"]),
                "l3_count": len(recall_hits["l3_vec1024"]),
                "sparse_count": len(recall_hits["sparse_jsonb_bm25"]),
                "rrf_top50_count": len(top_fused_ids),
            },
            results=results,
        )

    def _channel_raw_scores(self, recall_hits) -> dict[str, dict[str, float]]:
        scores: dict[str, dict[str, float]] = {}
        for channel, hits in recall_hits.items():
            for hit in hits:
                scores.setdefault(hit.candidate_id, {})[channel] = round(hit.score, 6)
        return scores


pipeline = HybridSearchPipeline()


@app.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest) -> SearchResponse:
    return pipeline.search(request)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


if __name__ == "__main__":
    response = pipeline.search(SearchRequest())
    print(json.dumps(response.model_dump(), ensure_ascii=False, indent=2))
