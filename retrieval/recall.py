from __future__ import annotations

from dataclasses import dataclass

from mocks.mock_rpc import (
    CandidateProfile,
    rpc_recall_vec1024,
    rpc_recall_vec128,
    rpc_recall_vec32,
    rpc_sparse_profile_recall,
)
from retrieval.rrf import RankedHit


@dataclass(frozen=True)
class RecallPlan:
    l1_limit: int = 200
    l2_limit: int = 80
    l3_limit: int = 40
    sparse_limit: int = 80


class HierarchicalRecallService:
    def __init__(self, plan: RecallPlan | None = None) -> None:
        self.plan = plan or RecallPlan()

    def recall(self, parsed_query, candidates: list[CandidateProfile]) -> dict[str, list[RankedHit]]:
        l1_hits = rpc_recall_vec32(candidates, parsed_query.target_vec_32, self.plan.l1_limit)
        l2_hits = rpc_recall_vec128(
            candidates,
            {hit.candidate_id for hit in l1_hits},
            parsed_query.target_vec_128,
            self.plan.l2_limit,
        )
        l3_hits = rpc_recall_vec1024(
            candidates,
            {hit.candidate_id for hit in l2_hits},
            parsed_query.target_vec_1024,
            self.plan.l3_limit,
        )
        sparse_hits = rpc_sparse_profile_recall(candidates, parsed_query.tags, self.plan.sparse_limit)
        return {
            "l1_vec32": l1_hits,
            "l2_vec128": l2_hits,
            "l3_vec1024": l3_hits,
            "sparse_jsonb_bm25": sparse_hits,
        }
