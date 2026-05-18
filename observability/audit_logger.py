from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass(frozen=True)
class AuditRecord:
    trace_id: str
    action: str
    payload: dict
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class AuditLogger:
    def __init__(self) -> None:
        self.records: list[AuditRecord] = []

    def write(self, trace_id: str, action: str, payload: dict) -> None:
        self.records.append(AuditRecord(trace_id=trace_id, action=action, payload=payload))
