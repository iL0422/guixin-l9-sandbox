from __future__ import annotations

from dataclasses import dataclass

from mocks.mock_rpc import build_vector


TAG_ALIASES = {
    "redis": "Redis",
    "Redis": "Redis",
    "分布式锁": "Distributed Locks",
    "死锁": "Distributed Locks",
    "高并发": "High Concurrency",
    "并发": "High Concurrency",
    "后端": "Backend",
    "FastAPI": "FastAPI",
    "Python": "Python",
    "Golang": "Go",
    "Go": "Go",
    "pgvector": "pgvector",
    "PostgreSQL": "PostgreSQL",
}


@dataclass(frozen=True)
class ParsedSearchIntent:
    query_text: str
    tags: tuple[str, ...]
    target_vec_32: tuple[float, ...]
    target_vec_128: tuple[float, ...]
    target_vec_1024: tuple[float, ...]


class HierarchicalVectorRouter:
    """Mock Query Parser：把 HR 自然语言拆成 tags 与 32/128/1024 目标向量。"""

    def parse(self, query: str) -> ParsedSearchIntent:
        tags = []
        for needle, tag in TAG_ALIASES.items():
            if needle.lower() in query.lower() and tag not in tags:
                tags.append(tag)
        if not tags:
            tags.append("Backend")

        return ParsedSearchIntent(
            query_text=query,
            tags=tuple(tags),
            target_vec_32=build_vector(32, {2: 0.9, 7: 0.55, 12: 0.45}),
            target_vec_128=build_vector(128, {18: 0.92, 33: 0.45, 77: 0.7}),
            target_vec_1024=build_vector(1024, {145: 0.95, 146: 0.72, 411: 0.62, 502: 0.8}),
        )
