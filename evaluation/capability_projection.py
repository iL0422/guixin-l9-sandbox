from __future__ import annotations

from collections import defaultdict

from evaluation.contribution_ledger import AbilityContributionEvent


class CapabilityProjector:
    """把可 replay 的 contribution events 投影成 32/128/1024 三层能力向量。"""

    def project_1024(self, events: list[AbilityContributionEvent]) -> tuple[float, ...]:
        buckets: dict[int, list[float]] = defaultdict(list)
        for event in events:
            buckets[event.atom_id].append(event.contribution_score)

        vector = [0.0] * 1024
        for atom_id, scores in buckets.items():
            vector[atom_id - 1] = sum(scores) / len(scores)
        return tuple(vector)

    def rollup(self, vector_1024: tuple[float, ...], target_dim: int) -> tuple[float, ...]:
        if target_dim not in (32, 128):
            raise ValueError("target_dim must be 32 or 128")
        bucket_size = 1024 // target_dim
        rolled = []
        for start in range(0, 1024, bucket_size):
            bucket = vector_1024[start:start + bucket_size]
            rolled.append(sum(bucket) / len(bucket))
        return tuple(rolled)

    def project_all(self, events: list[AbilityContributionEvent]) -> dict[str, tuple[float, ...]]:
        vec1024 = self.project_1024(events)
        return {
            "ability_vec_32": self.rollup(vec1024, 32),
            "ability_vec_128": self.rollup(vec1024, 128),
            "ability_vec_1024": vec1024,
        }
