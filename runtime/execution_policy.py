from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RuntimeExecutionPolicy:
    max_agent_retries: int = 2
    ingestion_timeout_seconds: int = 12
    battlefield_timeout_seconds: int = 15
    xrag_timeout_seconds: int = 8
    judge_timeout_seconds: int = 20
    xrag_debounce_seconds: int = 60
    xrag_cooldown_seconds: int = 180
