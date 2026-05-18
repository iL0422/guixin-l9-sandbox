from __future__ import annotations


class CandidateVectorWriter:
    def __init__(self) -> None:
        self.storage: dict[str, dict[str, tuple[float, ...]]] = {}

    def upsert_candidate_vectors(self, candidate_id: str, vectors: dict[str, tuple[float, ...]]) -> None:
        required = {"ability_vec_32", "ability_vec_128", "ability_vec_1024"}
        if set(vectors) != required:
            raise ValueError(f"vectors must contain {required}")
        self.storage[candidate_id] = vectors
