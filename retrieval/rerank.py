from __future__ import annotations

from mocks.mock_reranker import mock_bge_rerank


class CrossEncoderRerankMock:
    def score(self, query: str, candidates) -> dict[str, float]:
        return mock_bge_rerank(query, list(candidates))
