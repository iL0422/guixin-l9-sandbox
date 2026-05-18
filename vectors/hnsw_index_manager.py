from __future__ import annotations


class HNSWIndexManager:
    def ddl(self) -> list[str]:
        return [
            "create index if not exists idx_candidate_vectors_32_hnsw on public.candidate_vectors using hnsw (ability_vec_32 extensions.vector_cosine_ops) with (m = 16, ef_construction = 64);",
            "create index if not exists idx_candidate_vectors_128_hnsw on public.candidate_vectors using hnsw (ability_vec_128 extensions.vector_cosine_ops) with (m = 16, ef_construction = 80);",
            "create index if not exists idx_candidate_vectors_1024_hnsw on public.candidate_vectors using hnsw (ability_vec_1024 extensions.vector_cosine_ops) with (m = 32, ef_construction = 128);",
        ]
