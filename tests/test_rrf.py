from retrieval.rrf import RankedHit, weighted_rrf


def test_weighted_rrf_merges_ranked_lists():
    fused = weighted_rrf(
        [
            [RankedHit("a", 1, 0.9, "dense"), RankedHit("b", 2, 0.8, "dense")],
            [RankedHit("b", 1, 0.7, "sparse"), RankedHit("c", 2, 0.5, "sparse")],
        ],
        weights={"dense": 0.7, "sparse": 0.3},
        k=60,
    )

    assert fused[0][0] == "b"
    assert {row[0] for row in fused} == {"a", "b", "c"}
