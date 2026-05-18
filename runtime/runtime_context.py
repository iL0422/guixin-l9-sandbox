from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import uuid


@dataclass
class RuntimeContext:
    assessment_id: str
    candidate_id: str
    role_schema_id: str
    trace_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    token_budget: int = 12000
    metadata: dict = field(default_factory=dict)
