from fastapi.testclient import TestClient

from retrieval.search_pipeline import app


def test_search_api_returns_ranked_candidates():
    client = TestClient(app)
    response = client.post(
        "/search",
        json={"query": "需要 Redis 分布式锁和高并发后端", "top_k": 3},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["parsed_query"]["tags"]
    assert body["recall_trace"]["l3_count"] > 0
    assert len(body["results"]) == 3
    assert body["results"][0]["final_score"] >= body["results"][-1]["final_score"]
