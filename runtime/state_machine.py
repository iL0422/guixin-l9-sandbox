from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from runtime.breaker import CircuitBreaker


class State(str, Enum):
    CREATED = "CREATED"
    INIT = "INIT"
    INGESTING = "INGESTING"
    DNA_VALIDATED = "DNA_VALIDATED"
    PROVISIONING = "PROVISIONING"
    BATTLEFIELD_GENERATED = "BATTLEFIELD_GENERATED"
    COMBAT_ACTIVE = "COMBAT_ACTIVE"
    XRAG_OBSERVING = "XRAG_OBSERVING"
    XRAG_PROBING = "XRAG_PROBING"
    EVALUATING = "EVALUATING"
    VECTOR_PERSISTING = "VECTOR_PERSISTING"
    CERTIFIED = "CERTIFIED"
    FAILED = "FAILED"
    FUSED = "FUSED"
    DEGRADED = "DEGRADED"
    INVALID = "INVALID"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"


@dataclass
class L9Session:
    assessment_id: str
    candidate_id: str
    role_schema_id: str
    state: State = State.CREATED
    evidence: list[dict] = field(default_factory=list)
    last_probe_at: float = 0.0
    ingestion_breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    battlefield_breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    xrag_breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
    judge_breaker: CircuitBreaker = field(default_factory=CircuitBreaker)
