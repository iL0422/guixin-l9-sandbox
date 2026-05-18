from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class AssessmentEvent:
    event_id: str
    assessment_id: str
    candidate_id: str
    event_type: str
    payload: dict
    trace_id: str
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
