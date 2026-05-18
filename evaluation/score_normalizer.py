from __future__ import annotations


class ScoreNormalizer:
    @staticmethod
    def normalize(raw_score: float, max_score: float = 100.0) -> float:
        if max_score <= 0:
            raise ValueError("max_score must be positive")
        return max(0.0, min(1.0, raw_score / max_score))
